from pathlib import Path
from io import BytesIO
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core.data_profiler import profile_tabular_file
from core.models import EntryPoint, Manifest, RequiredFile


def build_project() -> Manifest:
    return Manifest(
        id="profiling_test",
        name="Projeto de perfil",
        category="teste",
        description="Projeto para validar a tela de perfil.",
        project_path="projects/profiling_test",
        entrypoint=EntryPoint(script="main.py"),
        required_files=[
            RequiredFile(
                id="entrada",
                display_name="Arquivo de entrada",
                accepted_extensions=["csv"],
                required_columns=["ID"],
            )
        ],
        outputs=["resultado.csv"],
    )


def test_profile_csv_reports_exact_shape_nulls_duplicates_and_column_types():
    content = (
        "Cliente;Valor;Observacao\n"
        "Ana;10;ok\n"
        "Ana;10;ok\n"
        "Beto;;\n"
    ).encode("utf-8")

    profile = profile_tabular_file(content, "clientes.csv")

    assert profile["rows"] == 3
    assert profile["columns"] == 3
    assert profile["null_cells"] == 2
    assert profile["null_percent"] == pytest.approx(22.22)
    assert profile["duplicate_rows"] == 1
    assert profile["duplicate_percent"] == pytest.approx(33.33)
    assert profile["column_profiles"][1] == {
        "Coluna": "Valor",
        "Tipo detectado": "float64",
        "Valores nulos": 1,
        "Nulos (%)": 33.33,
        "Valores distintos": 1,
    }


def test_profile_excel_and_empty_table_have_stable_counts():
    buffer = BytesIO()
    pd.DataFrame({"ID": [1, 2, 2], "Status": ["ok", None, "ok"]}).to_excel(
        buffer,
        index=False,
    )

    profile = profile_tabular_file(buffer.getvalue(), "resultado.xlsx")

    assert profile["rows"] == 3
    assert profile["columns"] == 2
    assert profile["null_cells"] == 1
    assert profile["duplicate_rows"] == 0

    empty_profile = profile_tabular_file(b"ID;Status\n", "vazio.csv")
    assert empty_profile["rows"] == 0
    assert empty_profile["columns"] == 2
    assert empty_profile["duplicate_rows"] == 0


def test_profile_rejects_unknown_file_types_and_invalid_csv():
    with pytest.raises(ValueError, match="Formato não suportado"):
        profile_tabular_file(b"data", "entrada.json")

    with pytest.raises(ValueError, match="O arquivo está vazio"):
        profile_tabular_file(b"", "entrada.csv")


def test_execution_page_renders_automatic_local_profiling():
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "Execuções"
    app.session_state["execution_project_id"] = build_project().id

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[],
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[build_project()],
    ):
        app.run()

    assert not app.exception, [str(error) for error in app.exception]
    assert any(item.value == "Data profiling" for item in app.subheader)
    assert any(
        "automaticamente" in item.value
        for item in app.caption
    )
