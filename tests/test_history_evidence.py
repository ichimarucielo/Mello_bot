from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


def test_history_page_displays_and_exports_execution_evidence():
    execution_id = "20261027_101530_a1b2c3"
    evidence = {
        "execution_id": execution_id,
        "recorded_at": "2026-10-27T10:15:33+00:00",
        "fingerprint": "c" * 64,
        "quality": {
            "score": 100,
            "scored_checks": 1,
            "total_checks": 1,
            "score_label": "Score de conformidade",
            "scoring": "Checks objetivos.",
            "checks": [
                {
                    "id": "schema",
                    "label": "Colunas obrigatórias",
                    "weight": 40,
                    "status": "passed",
                    "details": "Validação aprovada.",
                }
            ],
            "profiles": [],
        },
        "inputs": [
            {
                "name": "source.csv",
                "size_bytes": 64,
                "sha256": "a" * 64,
            }
        ],
        "outputs": [
            {
                "name": "result.csv",
                "size_bytes": 32,
                "sha256": "b" * 64,
            }
        ],
    }
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "Histórico"

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[
            {
                "execution_id": execution_id,
                "project_id": "reconciliation",
                "status": "success",
                "duration_seconds": 3.0,
                "finished_at": "2026-10-27T10:15:33",
                "outputs": ["result.csv"],
            }
        ],
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[],
    ), patch(
        "frontend.screens.history.read_evidence",
        return_value=evidence,
    ) as read_saved_evidence:
        app.run()

    assert not app.exception, [str(error) for error in app.exception]
    assert any(item.value == "Evidence Center" for item in app.subheader)
    assert any(item.value == "Quality Center" for item in app.subheader)
    assert any(item.value == "a" * 64 for item in app.code)
    assert any(item.value == "c" * 64 for item in app.code)
    assert any(item.value == "100/100" for item in app.metric)
    assert any(
        item.label == "Exportar evidências (JSON)"
        for item in app.get("download_button")
    )
    read_saved_evidence.assert_called_once_with(execution_id)
