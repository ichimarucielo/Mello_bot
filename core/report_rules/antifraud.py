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
        if 'key' in rule:
            key_type = detect_key_type(rule['key'])
            if key_type:
                invalid = df[~df[rule['key']].apply(lambda x: validate_key_format(str(x), key_type))]
                if not invalid.empty:
                    logger.warning(f"Chave '{rule['key']}' tem {len(invalid)} registros inválidos")

def apply_rules(df: pd.DataFrame, rules: Dict[str, Any]) -> pd.DataFrame:
    """Aplica regras de detecção de fraudes"""
    df = df.copy()
    df['is_fraud'] = False
    df['fraud_score'] = 0.0
    for rule in rules.get('rules', []):
        rule_type = rule.get('type')
        columns = rule.get('columns', [])
        threshold = rule.get('threshold', 0)
        weight = rule.get('weight', 1.0)
        if rule_type == 'frequency':
            counts = df[columns[0]].value_counts()
            mask = df[columns[0]].map(counts) > threshold
            df.loc[mask, 'is_fraud'] = True
            df.loc[mask, 'fraud_score'] += weight
        elif rule_type == 'pattern':
            pattern = rule.get('pattern')
            mask = df[columns[0]].str.contains(pattern, case=False, na=False)
            df.loc[mask, 'is_fraud'] = True
            df.loc[mask, 'fraud_score'] += weight
        elif rule_type == 'value':
            operator = rule.get('operator', '>')
            mask = False
            if operator == '>':
                mask = df[columns[0]] > threshold
            elif operator == '<':
                mask = df[columns[0]] < threshold
            elif operator == '==':
                mask = df[columns[0]] == threshold
            df.loc[mask, 'is_fraud'] = True
            df.loc[mask, 'fraud_score'] += weight
    return df

def generate_report(df: pd.DataFrame) -> Dict[str, Any]:
    """Gera estatísticas da detecção"""
    total = len(df)
    frauds = df['is_fraud'].sum()
    score_stats = df['fraud_score'].describe()
    return {'total_records': total, 'fraud_records': frauds, 'fraud_percentage': frauds / total * 100 if total > 0 else 0, 'score_stats': score_stats.to_dict()}
