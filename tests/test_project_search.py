from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core.models import EntryPoint, Manifest, RequiredFile
from core.project_search import search_projects


def build_project(
    project_id: str,
    name: str,
    description: str,
    *,
    display_name: str,
    extension: str,
    columns: list[str],
) -> Manifest:
    return Manifest(
        id=project_id,
        name=name,
        category="financeiro",
        description=description,
        project_path=f"projects/{project_id}",
        entrypoint=EntryPoint(script="main.py"),
        required_files=[
            RequiredFile(
                id=display_name.casefold().replace(" ", "_"),
                display_name=display_name,
                accepted_extensions=[extension],
                required_columns=columns,
            )
        ],
        outputs=["resultado.xlsx"],
    )


def test_search_ranks_projects_using_portuguese_synonyms_and_manifest_fields():
    reconciliation = build_project(
        "sap_prefeitura",
        "Conciliação SAP x Prefeitura",
        "Cruza relatórios de faturamento e identifica divergências.",
        display_name="Relatório SAP",
        extension="xlsx",
        columns=["Número da nota", "Valor bruto"],
    )
    consolidation = build_project(
        "sales_summary",
        "Consolidação de vendas",
        "Agrupa planilhas de vendas por mês.",
        display_name="Vendas mensais",
        extension="csv",
        columns=["Mês", "Total"],
    )

    results = search_projects(
        "Quero comparar dois arquivos Excel da Prefeitura com SAP",
        [consolidation, reconciliation],
    )

    assert results
    assert results[0].project.id == "sap_prefeitura"
    assert {"comparar", "excel", "prefeitura", "sap"}.issubset(
        results[0].matched_terms
    )


def test_search_returns_no_results_for_unmatched_query_and_respects_limit():
    projects = [
        build_project(
            f"project_{index}",
            f"Projeto {index}",
            "Conciliação de relatórios de faturamento.",
            display_name="Relatório",
            extension="xlsx",
            columns=["Número"],
        )
        for index in range(3)
    ]

    assert search_projects("transcrever áudio", projects) == []
    assert len(search_projects("conciliação faturamento", projects, limit=2)) == 2


def test_studio_search_can_open_a_matching_project_for_execution():
    project = build_project(
        "sap_prefeitura",
        "Conciliação SAP x Prefeitura",
        "Cruza relatórios de faturamento e identifica divergências.",
        display_name="Relatório SAP",
        extension="xlsx",
        columns=["Número da nota", "Valor bruto"],
    )
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "MELLO AI"
    app.session_state["project_discovery_query"] = "comparar Excel Prefeitura SAP"

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[],
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[project],
    ):
        app.run()
        search_button = next(
            button for button in app.button if button.label == "Buscar no catálogo"
        )
        search_button.click().run()

        assert not app.exception, [str(error) for error in app.exception]
        assert any("Conciliação SAP x Prefeitura" in item.value for item in app.markdown)

        execute_button = next(
            button for button in app.button if button.label == "Executar projeto"
        )
        execute_button.click().run()

    assert not app.exception, [str(error) for error in app.exception]
    assert app.session_state["navigation"] == "Execuções"
    assert app.session_state["execution_project_id"] == "sap_prefeitura"
