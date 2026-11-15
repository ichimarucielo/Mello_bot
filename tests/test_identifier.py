from pathlib import Path

import pandas as pd

from core.identifier import Identifier
from core.manifest_loader import load_manifest


def test_identify_legacy_zsd008_header_with_full_confidence(tmp_path):
    definition = next(item for item in load_manifest("ia_quarteto").required_files if item.id == "zsd008")
    columns = ["Fatura Billing" if name == "Fatura SAP" else name for name in definition.required_columns]
    path = tmp_path / "anexo.xlsx"
    pd.DataFrame(columns=columns).to_excel(path, index=False)
    result = Identifier.identify(path)["best_match"]
    assert result["project_id"] == "ia_quarteto"
    assert result["file_id"] == "zsd008"
    assert result["confidence"] == 100.0


def test_identify_matches_file_definition(tmp_path: Path):
    file_path = tmp_path / "prefeitura.csv"
    pd.DataFrame(
        columns=["Numero NF", "Tomador", "Valor Serviço", "Nf Ativa"]
    ).to_csv(file_path, sep=";", index=False)

    result = Identifier.identify(file_path)

    assert result["best_match"] is not None
    assert result["best_match"]["project_id"] == "ia_quarteto"
    assert result["best_match"]["file_id"] == "prefeitura"
    assert result["best_match"]["confidence"] == 100.0


def test_identify_returns_no_match_when_no_projects_have_columns(tmp_path: Path):
    file_path = tmp_path / "unknown.csv"
    pd.DataFrame(columns=["unknown_column"]).to_csv(
        file_path,
        sep=";",
        index=False,
    )

    result = Identifier.identify(file_path)

    assert result["best_match"]["confidence"] == 0.0
    assert result["candidates"]
