import hashlib
import json

import pytest

import core.evidence_service as evidence_service
from core.evidence_service import create_evidence, read_evidence
from core.quality_service import build_quality_report


def test_create_and_read_evidence_persists_only_file_metadata(tmp_path, monkeypatch):
    input_content = b"account;amount\n001;12.50\n"
    output_content = b"status\nreconciled\n"
    output_path = tmp_path / "result.csv"
    output_path.write_bytes(output_content)
    evidence_dir = tmp_path / "evidence"
    monkeypatch.setattr(evidence_service, "EVIDENCE_DIR", evidence_dir)
    quality_report = build_quality_report(
        validation_results=[{"valid": True}],
        profiles={
            "input": {
                "filename": "source.csv",
                "profile": {
                    "rows": 1,
                    "columns": 2,
                    "null_cells": 0,
                    "null_percent": 0.0,
                    "duplicate_rows": 0,
                    "duplicate_percent": 0.0,
                    "column_profiles": [],
                },
                "error": None,
            }
        },
        output_result={"valid": True, "missing": []},
    )

    evidence = create_evidence(
        execution_id="20261027_101530_a1b2c3",
        project_id="reconciliation",
        project_name="Reconciliation",
        status="success",
        started_at="2026-10-27T10:15:30",
        finished_at="2026-10-27T10:15:33",
        duration_seconds=3.0,
        user="Local User",
        input_files=[("source.csv", input_content)],
        output_files=[("result.csv", output_path)],
        quality_report=quality_report,
    )

    assert evidence["inputs"][0]["sha256"] == hashlib.sha256(input_content).hexdigest()
    assert evidence["outputs"][0]["sha256"] == hashlib.sha256(output_content).hexdigest()
    assert evidence["outputs"][0]["size_bytes"] == len(output_content)
    persisted = json.loads(
        (evidence_dir / f"{evidence['execution_id']}.json").read_text(
            encoding="utf-8"
        )
    )
    assert persisted == evidence
    assert evidence["schema_version"] == 4
    assert evidence["timeline"][-1]["id"] == "certificate"
    assert evidence["timeline"][-1]["timestamp"] == evidence["generated_at"]
    assert evidence["logs"] == {}
    assert evidence["metrics"] == []
    assert "account;amount" not in json.dumps(persisted)
    assert evidence["quality"]["score"] == 100
    assert evidence["fingerprint"] == hashlib.sha256(
        json.dumps(
            {key: value for key, value in evidence.items() if key != "fingerprint"},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    assert read_evidence(evidence["execution_id"]) == evidence
    persisted["quality"]["score"] = 0
    (evidence_dir / f"{evidence['execution_id']}.json").write_text(
        json.dumps(persisted),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="Não foi possível ler"):
        read_evidence(evidence["execution_id"])


def test_evidence_lookup_validates_execution_id_and_reports_corrupt_record(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(evidence_service, "EVIDENCE_DIR", tmp_path)

    with pytest.raises(ValueError, match="ID de execução inválido"):
        read_evidence("../outside")

    (tmp_path / "bad-id.json").write_text("{invalid", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Não foi possível ler"):
        read_evidence("bad-id")

    (tmp_path / "bad-id.json").write_text(
        json.dumps({"schema_version": 1}),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="Não foi possível ler"):
        read_evidence("bad-id")


def test_quality_failure_rejects_certificate_even_if_execution_completed(
    tmp_path,
    monkeypatch,
):
    evidence_dir = tmp_path / "evidence"
    monkeypatch.setattr(evidence_service, "EVIDENCE_DIR", evidence_dir)
    quality_report = build_quality_report(
        validation_results=[{"valid": True}],
        profiles={
            "input": {
                "filename": "empty.csv",
                "profile": {
                    "rows": 0,
                    "columns": 2,
                    "null_cells": 0,
                    "null_percent": 0.0,
                    "duplicate_rows": 0,
                    "duplicate_percent": 0.0,
                    "column_profiles": [],
                },
                "error": None,
            }
        },
        output_result={"valid": True, "missing": []},
    )

    evidence = create_evidence(
        execution_id="quality-failed",
        project_id="reconciliation",
        project_name="Reconciliation",
        status="success",
        started_at=None,
        finished_at=None,
        duration_seconds=1.0,
        user="Local User",
        input_files=[("empty.csv", b"account;amount\n")],
        output_files=[],
        quality_report=quality_report,
    )

    assert evidence["quality"]["score"] == 80
    assert evidence["certificate_status"] == "rejected"


def test_evidence_service_reads_legacy_certificate_schema(tmp_path, monkeypatch):
    evidence_dir = tmp_path / "evidence"
    monkeypatch.setattr(evidence_service, "EVIDENCE_DIR", evidence_dir)
    evidence_dir.mkdir()
    legacy_evidence = {
        "schema_version": 3,
        "execution_id": "legacy-execution",
        "project_id": "reconciliation",
        "project_name": "Reconciliation",
        "status": "success",
        "certificate_status": "approved",
        "generated_at": "2026-10-27T10:15:33+00:00",
        "recorded_at": "2026-10-27T10:15:33+00:00",
        "inputs": [],
        "outputs": [],
        "quality": None,
    }
    legacy_evidence["fingerprint"] = evidence_service._fingerprint(legacy_evidence)
    (evidence_dir / "legacy-execution.json").write_text(
        json.dumps(legacy_evidence),
        encoding="utf-8",
    )

    assert read_evidence("legacy-execution") == legacy_evidence
