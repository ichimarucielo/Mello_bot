"""Local data-quality profiling for tabular input files."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import chardet
import pandas as pd


def _read_csv(content: bytes, filename: str) -> pd.DataFrame:
    detected_encoding = chardet.detect(content[:100_000]).get("encoding")
    encodings = list(
        dict.fromkeys(
            [detected_encoding, "utf-8", "utf-8-sig", "cp1252", "latin1"]
        )
    )
    last_error: Exception | None = None

    for encoding in encodings:
        if not encoding:
            continue
        for separator in (";", ",", "|", "\t"):
            try:
                frame = pd.read_csv(
                    BytesIO(content),
                    encoding=encoding,
                    sep=separator,
                    engine="python",
                )
                if len(frame.columns) == 1 and len(content) > 100:
                    continue
                return frame
            except pd.errors.EmptyDataError as error:
                raise ValueError(f"O arquivo está vazio: {filename}") from error
            except (UnicodeDecodeError, pd.errors.ParserError, ValueError) as error:
                last_error = error

    raise ValueError(
        f"Não foi possível gerar o perfil de '{filename}'. "
        "Verifique se o CSV tem cabeçalho, separador reconhecível e conteúdo válido."
    ) from last_error


def profile_tabular_file(content: bytes, filename: str) -> dict[str, Any]:
    """Return exact row, null, duplicate, and per-column counts for a file."""
    extension = Path(filename).suffix.lower()
    if extension == ".csv":
        frame = _read_csv(content, filename)
    elif extension in {".xlsx", ".xls"}:
        try:
            frame = pd.read_excel(BytesIO(content))
        except (ValueError, OSError, ImportError) as error:
            raise ValueError(
                f"Não foi possível ler o arquivo Excel '{filename}' para gerar o perfil."
            ) from error
    else:
        raise ValueError(
            f"Formato não suportado para perfil: {extension or 'sem extensão'}."
        )

    row_count, column_count = frame.shape
    cell_count = row_count * column_count
    null_count = int(frame.isna().sum().sum())
    duplicate_count = int(frame.duplicated().sum()) if row_count else 0
    column_profiles = [
        {
            "Coluna": str(column),
            "Tipo detectado": str(frame[column].dtype),
            "Valores nulos": int(frame[column].isna().sum()),
            "Nulos (%)": (
                round(float(frame[column].isna().mean() * 100), 2)
                if row_count
                else 0.0
            ),
            "Valores distintos": int(frame[column].nunique(dropna=True)),
        }
        for column in frame.columns
    ]

    return {
        "rows": row_count,
        "columns": column_count,
        "null_cells": null_count,
        "null_percent": round(null_count / cell_count * 100, 2) if cell_count else 0.0,
        "duplicate_rows": duplicate_count,
        "duplicate_percent": (
            round(duplicate_count / row_count * 100, 2) if row_count else 0.0
        ),
        "column_profiles": column_profiles,
    }
