from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from core.health_service import HealthService
from streamlit.testing.v1 import AppTest


def _evidence(
    execution_id: str,
    score: int,
    certificate_status: str,
    inputs: int,
    outputs: int,
) -> dict:
    return {
        "execution_id": execution_id,
        "quality": {"score": score},
        "certificate_status": certificate_status,
        "inputs": [{} for _ in range(inputs)],
        "outputs": [{} for _ in range(outputs)],
    }


def test_project_metrics_aggregates_mixed_execution_history():
    history = [
        {
            "execution_id": "new-success",
            "project_id": "demo",
            "status": "success",
            "started_at": "2026-10-27T12:00:00",
            "finished_at": "2026-10-27T12:00:30",
            "duration_seconds": 30,
            "quality_score": 0,
        },
        {
            "execution_id": "failed",
            "project_id": "demo",
            "status": "failed",
            "started_at": "2026-10-26T12:00:00",
            "duration_seconds": 10,
        },
        {
            "execution_id": "older-success",
            "project_id": "demo",
            "status": "success",
            "started_at": "2026-10-25T12:00:00",
            "duration_seconds": 20,
        },
    ]
    evidence = {
        "new-success": _evidence("new-success", 98, "approved", 2, 1),
        "failed": _evidence("failed", 70, "rejected", 1, 0),
        "older-success": _evidence("older-success", 90, "review", 2, 2),
    }

    with patch(
        "core.health_service.read_evidence",
        side_effect=lambda execution_id: evidence[execution_id],
    ):
        results = HealthService.project_metrics(
            [SimpleNamespace(id="demo", name="Demo")],
            history=history,
        )

    metrics = results[0]
    assert metrics["executions_total"] == 3
    assert metrics["successful_executions"] == 2
    assert metrics["failed_executions"] == 1
    assert metrics["success_rate"] == pytest.approx(200 / 3)
    assert metrics["average_duration_seconds"] == 20
    assert metrics["minimum_duration_seconds"] == 10
    assert metrics["maximum_duration_seconds"] == 30
    assert metrics["average_quality_score"] == 86
    assert metrics["last_quality_score"] == 98
    assert metrics["approvals"] == 1
    assert metrics["rejections"] == 1
    assert metrics["reviews"] == 1
    assert metrics["inputs_processed"] == 5
    assert metrics["outputs_generated"] == 3
    assert metrics["latest_execution"] == {
        "execution_id": "new-success",
        "status": "success",
        "timestamp": "2026-10-27T12:00:30",
    }


def test_project_metrics_includes_projects_without_executions():
    result = HealthService.project_metrics(
        [{"id": "empty", "name": "Empty project"}],
        history=[],
    )

    assert result == [
        {
            "project_id": "empty",
            "project_name": "Empty project",
            "executions_total": 0,
            "successful_executions": 0,
            "failed_executions": 0,
            "inputs_processed": 0,
            "outputs_generated": 0,
            "approvals": 0,
            "rejections": 0,
            "reviews": 0,
            "latest_execution": None,
            "success_rate": None,
            "average_duration_seconds": None,
            "minimum_duration_seconds": None,
            "maximum_duration_seconds": None,
            "average_quality_score": None,
            "last_quality_score": None,
        }
    ]


def test_project_metrics_reads_all_history_and_falls_back_to_legacy_file_lists():
    history = [
        {
            "execution_id": "legacy",
            "project_id": "demo",
            "status": "partial",
            "duration_seconds": None,
            "uploaded_files": ["one.csv", "two.csv"],
            "outputs": ["result.xlsx"],
        }
    ]
    with patch(
        "core.health_service.HistoryService.get_history",
        return_value=history,
    ) as get_history, patch(
        "core.health_service.read_evidence",
        return_value=None,
    ):
        result = HealthService.project_metrics([])

    get_history.assert_called_once_with(limit=None)
    assert result[0]["executions_total"] == 1
    assert result[0]["successful_executions"] == 0
    assert result[0]["failed_executions"] == 0
    assert result[0]["success_rate"] == 0
    assert result[0]["average_duration_seconds"] is None
    assert result[0]["inputs_processed"] == 2
    assert result[0]["outputs_generated"] == 1


def test_health_center_opens_replay_for_latest_execution():
    project = SimpleNamespace(id="demo", name="Demo")
    metrics = [
        {
            "project_id": "demo",
            "project_name": "Demo",
            "executions_total": 1,
            "successful_executions": 1,
            "failed_executions": 0,
            "success_rate": 100,
            "average_duration_seconds": 2.0,
            "minimum_duration_seconds": 2.0,
            "maximum_duration_seconds": 2.0,
            "average_quality_score": 100.0,
            "last_quality_score": 100.0,
            "approvals": 1,
            "rejections": 0,
            "reviews": 0,
            "inputs_processed": 1,
            "outputs_generated": 1,
            "latest_execution": {
                "execution_id": "latest-run",
                "status": "success",
                "timestamp": "2026-10-27T12:00:00",
            },
        }
    ]
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "Health Center"

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[],
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[project],
    ), patch(
        "frontend.screens.health.HealthService.project_metrics",
        return_value=metrics,
    ):
        app.run()
        next(button for button in app.button if button.label == "Abrir Replay").click().run()

    assert not app.exception, [str(error) for error in app.exception]
    assert app.session_state["navigation"] == "Execution Replay"
    assert app.session_state["certificate_execution_id"] == "latest-run"
