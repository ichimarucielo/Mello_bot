"""Business rules preserved during migration; no file I/O or CLI."""
import logging
import re
import unicodedata
from pathlib import Path
import pandas as pd
from core.utils import detect_key_type, validate_key_format, normalize_key, reconcile_dataframes

logger = logging.getLogger(__name__)

def detect_key_type(key: str) -> str | None:
    key_lower = str(key).lower()
    if 'cnpj' in key_lower or 'inscricao' in key_lower:
        return 'cnpj'
    if 'cpf' in key_lower:
        return 'cpf'
    return None

def validate_key_format(key: object, key_type: str) -> bool:
    expected_length = {'cnpj': 14, 'cpf': 11}[key_type]
    return len(str(key)) == expected_length and str(key).isdigit()

def validate_inputs(left_df: pd.DataFrame, right_df: pd.DataFrame, key: str) -> None:
    """Valida formatos fiscais para as colunas configuradas que existem."""
    key_columns = [key] if isinstance(key, str) else list(key or [])
    for column in key_columns:
        if column not in left_df.columns or column not in right_df.columns:
            continue
        key_type = detect_key_type(column)
        if not key_type:
            continue
        for label, frame in (('esquerda', left_df), ('direita', right_df)):
            normalized = normalize_key(frame[column], key_type)
            invalid = ~normalized.map(lambda value: validate_key_format(value, key_type) if pd.notna(value) else False)
            if invalid.any():
                logger.warning("Base %s tem %s registros com chave '%s' inválida", label, int(invalid.sum()), column)

def reconcile(left_df: pd.DataFrame, right_df: pd.DataFrame, key: str) -> pd.DataFrame:
    """Executa a reconciliação e classifica cada registro pelo merge."""
    logger.info("Preparando bases para reconciliação com chave '%s'", key)
    result = reconcile_dataframes(left_df, right_df, key)
    logger.info(f'Reconciliação concluída:')
    logger.info(f"- Registros combinados: {len(result[result['status'] == 'match'])}")
    logger.info(f"- Registros apenas na esquerda: {len(result[result['status'] == 'left_only'])}")
    logger.info(f"- Registros apenas na direita: {len(result[result['status'] == 'right_only'])}")
    return result

def execute_reconciliation(left_df: pd.DataFrame, right_df: pd.DataFrame, key: str) -> pd.DataFrame:
    return reconcile(left_df, right_df, key)

def workbook_summary(result: pd.DataFrame) -> pd.DataFrame:
    status_counts = result['status'].value_counts()
    return pd.DataFrame([{'Indicador': 'Total de registros', 'Quantidade': len(result)}, {'Indicador': 'Conciliados', 'Quantidade': int(status_counts.get('match', 0))}, {'Indicador': 'Divergentes', 'Quantidade': int(len(result) - status_counts.get('match', 0))}, {'Indicador': 'Apenas base esquerda', 'Quantidade': int(status_counts.get('left_only', 0))}, {'Indicador': 'Apenas base direita', 'Quantidade': int(status_counts.get('right_only', 0))}])

def workbook_sheet_data(result: pd.DataFrame, requested_name: str, sheet_index: int, only_index: int, required_files=()) -> tuple[str, pd.DataFrame, int]:
    sheet_name = Path(requested_name).stem.strip() or f'Aba {sheet_index + 1}'
    normalized_name = ''.join((character for character in unicodedata.normalize('NFKD', sheet_name.casefold()) if not unicodedata.combining(character)))
    if 'resumo' in normalized_name or 'executivo' in normalized_name:
        output_df = workbook_summary(result)
    elif 'diverg' in normalized_name:
        output_df = result[result['status'] != 'match']
    elif 'concili' in normalized_name or 'match' in normalized_name:
        output_df = result[result['status'] == 'match']
    elif 'apenas' in normalized_name or 'somente' in normalized_name:
        source_index = next((index for index, required_file in enumerate(required_files[:2]) if required_file['id'].replace('_', ' ').casefold() in normalized_name), None)
        if source_index is None:
            source_index = only_index % 2
            only_index += 1
        status = 'left_only' if source_index == 0 else 'right_only'
        output_df = result[result['status'] == status]
    else:
        default_frames = [workbook_summary(result), result[result['status'] == 'match'], result[result['status'] != 'match'], result[result['status'] == 'left_only'], result[result['status'] == 'right_only']]
        output_df = default_frames[sheet_index] if sheet_index < len(default_frames) else result
    safe_sheet_name = re.sub('[\\\\/*?:\\[\\]]', '_', sheet_name)[:31]
    return (safe_sheet_name, output_df, only_index)
