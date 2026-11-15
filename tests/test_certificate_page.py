from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core.evidence_service import read_evidence
from core.models import EntryPoint, Manifest, RequiredFile, RunProjectResult
from frontend.screens.executions import create_execution_certificate


def _certificate(execution_id: str) -> dict:
    return {
        "schema_version": 4,
        "execution_id": execution_id,
        "project_id": "sap_prefeitura",
        "project_name": "SAP x Prefeitura",
        "status": "success",
        "certificate_status": "approved",
        "started_at": "2026-10-27T11:28:00",
        "finished_at": "2026-10-27T11:28:03",
        "generated_at": "2026-10-27T11:28:03+00:00",
        "recorded_at": "2026-10-27T11:28:03+00:00",
        "duration_seconds": 3.0,
        "user": "Local User",
        "inputs": [
            {"name": "sap.csv", "size_bytes": 64, "sha256": "a" * 64},
            {"name": "prefeitura.csv", "size_bytes": 32, "sha256": "b" * 64},
        ],
        "outputs": [
            {"name": "resultado.xlsx", "size_bytes": 128, "sha256": "c" * 64}
        ],
        "quality": {
            "score": 100,
            "scored_checks": 4,
            "total_checks": 4,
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
        "timeline": [
            {
                "id": "execution",
                "label": "Execução",
                "timestamp": "2026-10-27T11:28:01+00:00",
                "status": "completed",
                "detail": "Processamento concluído.",
            },
            {
                "id": "certificate",
                "label": "Certified Execution",
                "timestamp": "2026-10-27T11:28:03+00:00",
                "status": "completed",
                "detail": "Certificado emitido: approved.",
            },
        ],
        "logs": {
            "status": "success",
            "detail": "stdout/stderr não são persistidos pelo runtime atual.",
        },
        "metrics": [{"step": "compare", "rows_out": 4}],
        "fingerprint": "d" * 64,
    }


def test_certificate_page_displays_execution_summary_and_download():
    execution_id = "20261027_112800_a1b2c3"
    evidence = _certificate(execution_id)
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "Execution Replay"

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[{"execution_id": execution_id}],
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[],
    ), patch(
        "frontend.screens.certificates.read_evidence",
        return_value=evidence,
    ):
        app.run()

    assert not app.exception, [str(error) for error in app.exception]
    assert any("Execution Replay" in item.value for item in app.markdown)
    assert any(item.value == "Timeline" for item in app.subheader)
    assert any("Métricas por etapa" in item.value for item in app.markdown)
    assert any("stdout/stderr não são persistidos" in item.value for item in app.caption)
    assert any("Processamento concluído." in item.value for item in app.success)
    assert any("Certified Execution" in item.value for item in app.markdown)
    assert any("SAP x Prefeitura" in item.value for item in app.markdown)
    assert any("Aprovado" in item.value for item in app.markdown)
    assert any(item.value == "100/100" for item in app.metric)
    assert any(item.value == "3.0s" for item in app.metric)
    assert any(item.value == "2" for item in app.metric)
    assert any(item.value == "1" for item in app.metric)
    assert any(
        item.label == "Baixar certificado (JSON)"
        for item in app.get("download_button")
    )


def test_failed_execution_also_gets_a_rejected_certificate(tmp_path, monkeypatch):
    class Upload:
        name = "input.csv"

        @staticmethod
        def getvalue() -> bytes:
            return b"id;value\n1;2\n"

    monkeypatch.setattr("core.evidence_service.EVIDENCE_DIR", tmp_path / "evidence")
    execution_id = "20261027_112801_failed"

    with patch(
        "frontend.screens.executions.HistoryService.get_execution",
        return_value=None,
    ), patch(
        "frontend.screens.executions.ExecutionLogger.save"
    ) as save_execution:
        evidence = create_execution_certificate(
            execution_id=execution_id,
            project_id="sap_prefeitura",
            project_name="SAP x Prefeitura",
            uploaded_files={"input": Upload()},
            file_profiles={},
            validation_results=[{"valid": True}],
            output_result={"valid": False, "found": [], "missing": ["result.xlsx"]},
            started_at=datetime(2026, 10, 27, 11, 28, 1),
            validation_completed_at="2026-10-27T11:28:00+00:00",
            error_message="Falha simulada",
        )

    save_execution.assert_called_once()
    assert evidence["status"] == "failed"
    assert evidence["certificate_status"] == "rejected"
    assert evidence["inputs"][0]["name"] == "input.csv"
    assert evidence["outputs"] == []
    assert read_evidence(execution_id)["fingerprint"] == evidence["fingerprint"]


def test_execution_generates_certificate_and_opens_replay_on_request(
    tmp_path,
    monkeypatch,
):
    class Upload:
        name = "input.csv"

        @staticmethod
        def getbuffer() -> bytes:
            return b"id;value\n1;2\n"

        @staticmethod
        def getvalue() -> bytes:
            return b"id;value\n1;2\n"

    execution_id = "20261027_112802_success"
    output_path = tmp_path / "result.csv"
    output_path.write_bytes(b"id;value\n1;2\n")
    project = Manifest(
        id="certificate_test",
        name="Certificate Test",
        category="test",
        description="Project for certificate flow.",
        project_path="projects/certificate_test",
        entrypoint=EntryPoint(script="main.py"),
        required_files=[
            RequiredFile(
                id="input",
                display_name="Input CSV",
                accepted_extensions=["csv"],
                required_columns=["id", "value"],
            )
        ],
        outputs=["result.csv"],
    )
    history_record = {
        "execution_id": execution_id,
        "project_id": project.id,
        "status": "success",
        "duration_seconds": 1.0,
        "started_at": "2026-10-27T11:28:02",
        "finished_at": "2026-10-27T11:28:03",
        "outputs": ["result.csv"],
    }
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "Execuções"
    app.session_state["execution_project_id"] = project.id
    monkeypatch.setattr("core.evidence_service.EVIDENCE_DIR", tmp_path / "evidence")

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[history_record],
    ), patch(
        "core.history_service.HistoryService.get_execution",
        return_value=history_record,
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[project],
    ), patch(
        "frontend.screens.executions.st.file_uploader",
        return_value=Upload(),
    ), patch(
        "frontend.screens.executions.validate_uploaded_files",
        return_value=([{"valid": True, "score": 100, "display_name": "Input"}], True),
    ), patch(
        "frontend.screens.executions.profile_tabular_file",
        return_value={
            "rows": 1,
            "columns": 2,
            "null_cells": 0,
            "null_percent": 0.0,
            "duplicate_rows": 0,
            "duplicate_percent": 0.0,
            "column_profiles": [],
        },
    ), patch(
        "frontend.screens.executions.ExecutionLogger.create_execution_id",
        return_value=execution_id,
    ), patch(
        "frontend.screens.executions.ExecutionService.execute",
        return_value=RunProjectResult(
            status="success",
            mapped_files=["input"],
            outputs=["result.csv"],
            execution_id=execution_id,
        ),
    ), patch(
        "frontend.screens.executions.Orchestrator.validate_outputs",
        return_value={
            "valid": True,
            "found": [{"name": "result.csv", "path": output_path}],
            "missing": [],
        },
    ):
        app.run()
        assert next(button for button in app.button if button.label == "Executar análise").disabled
        app.checkbox[0].check().run()
        execution_button = next(
            button for button in app.button if button.label == "Executar análise"
        )
        execution_button.click().run()
        assert app.session_state["navigation"] == "Execuções"
        assert app.session_state["output_result"]["valid"]
        next(button for button in app.button if button.label == "Ver certificado e histórico desta execução").click().run()

    assert not app.exception, [str(error) for error in app.exception]
    assert app.session_state["navigation"] == "Execution Replay"
    certificate = read_evidence(execution_id)
    assert certificate is not None
    assert certificate["certificate_status"] == "approved"
    assert certificate["quality"]["score"] == 100
    assert certificate["schema_version"] == 4
    timeline_ids = [event["id"] for event in certificate["timeline"]]
    assert timeline_ids.index("validation") < timeline_ids.index("execution")
    assert timeline_ids.index("execution") < timeline_ids.index("evidence")
    assert certificate["logs"]["streams_available"] is False
    assert certificate["metrics"] == []
    assert certificate["timeline"][-1]["id"] == "certificate"
    assert certificate["timeline"][-1]["timestamp"] == certificate["generated_at"]


def test_legacy_certificate_navigation_is_migrated():
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "Certificados"

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[],
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[],
    ):
        app.run()

    assert not app.exception, [str(error) for error in app.exception]
    assert app.session_state["navigation"] == "Execution Replay"


def test_execution_replay_shows_history_when_evidence_is_unavailable():
    execution_id = "legacy-run"
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "frontend" / "app.py",
        default_timeout=30,
    )
    app.session_state["navigation"] = "Execution Replay"
    app.session_state["certificate_execution_id"] = execution_id

    with patch(
        "core.history_service.HistoryService.get_history",
        return_value=[
            {
                "execution_id": execution_id,
                "project_id": "legacy",
                "status": "success",
                "started_at": "2026-10-27T11:28:00",
                "finished_at": "2026-10-27T11:28:03",
                "duration_seconds": 3.0,
                "uploaded_files": ["source.csv"],
                "outputs": ["result.xlsx"],
            }
        ],
    ), patch(
        "core.orchestrator.Orchestrator.list_projects",
        return_value=[],
    ), patch(
        "frontend.screens.certificates.read_evidence",
        return_value=None,
    ):
        app.run()

    assert not app.exception, [str(error) for error in app.exception]
    assert any(item.value == "Execução histórica" for item in app.subheader)
    assert any("não possui pacote de evidências" in item.value for item in app.info)
    assert any("source.csv" in item.value for item in app.markdown)
    assert any("result.xlsx" in item.value for item in app.markdown)
