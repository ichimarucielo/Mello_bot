"""Business rules preserved during migration; no file I/O or CLI."""
import logging
from typing import Any, Dict
import pandas as pd
from core.utils import detect_key_type, validate_key_format

logger = logging.getLogger(__name__)

def validate_inputs(df: pd.DataFrame, rules: Dict[str, Any]) -> None:
    """Valida se as colunas necessárias existem"""
    for rule in rules.get('rules', []):
        for column in rule.get('columns', []):
            if column not in df.columns:
                raise ValueError(f"Coluna '{column}' não encontrada nos dados")

def apply_validation_rules(df: pd.DataFrame, rules: Dict[str, Any]) -> Dict[str, Any]:
    """Aplica regras de validação e retorna estatísticas"""
    validation_stats = {'total_records': len(df), 'valid_records': 0, 'invalid_records': 0, 'rule_results': [], 'error_details': []}
    for rule in rules.get('rules', []):
        rule_type = rule.get('type')
        columns = rule.get('columns', [])
        rule_name = rule.get('name', 'Regra sem nome')
        if rule_type == 'required':
            mask = df[columns].notna().all(axis=1)
            invalid_count = (~mask).sum()
            validation_stats['rule_results'].append({'rule': rule_name, 'type': 'required', 'valid': invalid_count == 0, 'invalid_count': invalid_count})
            if invalid_count > 0:
                validation_stats['error_details'].extend(df[~mask].index.tolist())
        elif rule_type == 'format':
            key_type = detect_key_type(columns[0])
            if key_type:
                mask = df[columns[0]].apply(lambda x: validate_key_format(str(x), key_type))
                invalid_count = (~mask).sum()
                validation_stats['rule_results'].append({'rule': rule_name, 'type': 'format', 'valid': invalid_count == 0, 'invalid_count': invalid_count})
                if invalid_count > 0:
                    validation_stats['error_details'].extend(df[~mask].index.tolist())
        elif rule_type == 'range':
            min_val = rule.get('min')
            max_val = rule.get('max')
            if min_val is not None and max_val is not None:
                mask = (df[columns[0]] >= min_val) & (df[columns[0]] <= max_val)
                invalid_count = (~mask).sum()
            elif min_val is not None:
                mask = df[columns[0]] >= min_val
                invalid_count = (~mask).sum()
            elif max_val is not None:
                mask = df[columns[0]] <= max_val
                invalid_count = (~mask).sum()
            else:
                invalid_count = 0
            validation_stats['rule_results'].append({'rule': rule_name, 'type': 'range', 'valid': invalid_count == 0, 'invalid_count': invalid_count})
            if invalid_count > 0:
                validation_stats['error_details'].extend(df[~mask].index.tolist())
    validation_stats['invalid_records'] = len(set(validation_stats['error_details']))
    validation_stats['valid_records'] = validation_stats['total_records'] - validation_stats['invalid_records']
    return validation_stats

def generate_report(df: pd.DataFrame, validation_stats: Dict[str, Any]) -> pd.DataFrame:
    """Gera relatório de validação"""
    report_df = df.copy()
    report_df['is_valid'] = True
    if validation_stats['error_details']:
        report_df.loc[validation_stats['error_details'], 'is_valid'] = False
    report_df['validation_stats'] = str(validation_stats)
    return report_df
