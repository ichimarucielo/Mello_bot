"""Business rules preserved during migration; no file I/O or CLI."""
import logging
from typing import List
import pandas as pd

logger = logging.getLogger(__name__)

def format_dates(df: pd.DataFrame, date_columns: List[str]) -> pd.DataFrame:
    """Formata colunas de data"""
    df = df.copy()
    for col in date_columns:
        if col in df.columns:
            logger.info(f'Formatando coluna de data: {col}')
            df[col] = pd.to_datetime(df[col], errors='coerce')
    return df
