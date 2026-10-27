"""Create and retrieve local, hash-based execution evidence."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from core.quality_service import finalize_quality_report
from core.settings import LOGS_DIR


EVIDENCE_DIR = LOGS_DIR / "evidence"
_EXECUTION_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def _file_record(name: str, content: bytes) -> dict[str, Any]:
    return {
        "name": name,
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


def _path_record(name: str, path: Path) -> dict[str, Any]:
    digest = hashlib.sha256()
    size_bytes = 0
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
            size_bytes += len(chunk)
    return {
        "name": name,
        "size_bytes": size_bytes,
        "sha256": digest.hexdigest(),
    }


def _fingerprint(evidence: dict[str, Any]) -> str:
    payload = {
        key: value
        for key, value in evidence.items()
        if key != "fingerprint"
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def create_evidence(
    *,
    execution_id: str,
    project_id: str,
    project_name: str,
    status: str,
    started_at: str | None,
    finished_at: str | None,
    duration_seconds: float,
    user: str,
    input_files: list[tuple[str, bytes]],
    output_files: list[tuple[str, Path]],
    quality_report: dict[str, Any] | None = None,
    timeline: list[dict[str, Any]] | None = None,
    logs: dict[str, Any] | None = None,
    metrics: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if not _EXECUTION_ID_PATTERN.fullmatch(execution_id):
        raise ValueError("ID de execução inválido para registro de evidência.")

    input_records = [
        _file_record(name, content)
        for name, content in input_files
    ]
    output_records = [
        _path_record(name, path)
        for name, path in output_files
    ]
    finalized_quality = _finalize_quality_report(
        quality_report,
        input_records,
        output_records,
    )
    quality_checks = finalized_quality.get("checks", []) if finalized_quality else []
    if status != "success" or any(
        check["status"] == "failed" for check in quality_checks
    ):
        certificate_status = "rejected"
    elif (
        finalized_quality
        and finalized_quality["score"] == 100
        and quality_checks
        and all(check["status"] == "passed" for check in quality_checks)
    ):
        certificate_status = "approved"
    else:
        certificate_status = "review"
    issued_at = datetime.now(timezone.utc).isoformat()
    timeline_records = [
        *(timeline or []),
        {
            "id": "evidence",
            "label": "Evidence Center",
            "timestamp": issued_at,
            "status": "completed",
            "detail": "Hashes e metadados registrados no pacote de evidências.",
        },
        {
            "id": "certificate",
            "label": "Certified Execution",
            "timestamp": issued_at,
            "status": (
                "completed"
                if certificate_status == "approved"
                else "warning"
                if certificate_status == "review"
                else "failed"
            ),
            "detail": f"Certificado emitido: {certificate_status}.",
        },
    ]
    evidence = {
        "schema_version": 4,
        "execution_id": execution_id,
        "project_id": project_id,
        "project_name": project_name,
        "status": status,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_seconds": duration_seconds,
        "user": user,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "generated_at": issued_at,
        "inputs": input_records,
        "outputs": output_records,
        "quality": finalized_quality,
        "certificate_status": certificate_status,
        "timeline": timeline_records,
        "logs": logs or {},
        "metrics": metrics or [],
    }
    evidence["fingerprint"] = _fingerprint(evidence)

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    target = EVIDENCE_DIR / f"{execution_id}.json"
    temporary = EVIDENCE_DIR / f".{execution_id}.{uuid4().hex}.tmp"
    try:
        temporary.write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return evidence


def read_evidence(execution_id: str) -> dict[str, Any] | None:
    if not _EXECUTION_ID_PATTERN.fullmatch(execution_id):
        raise ValueError("ID de execução inválido.")
    path = EVIDENCE_DIR / f"{execution_id}.json"
    if not path.exists():
        return None
    try:
        evidence = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(evidence, dict)
            or evidence.get("schema_version") not in {1, 2, 3, 4}
            or not isinstance(evidence.get("recorded_at"), str)
            or not isinstance(evidence.get("inputs"), list)
            or not isinstance(evidence.get("outputs"), list)
        ):
            raise ValueError("Estrutura de evidência inválida.")
        for file in evidence["inputs"] + evidence["outputs"]:
            if (
                not isinstance(file, dict)
                or not isinstance(file.get("name"), str)
                or not isinstance(file.get("size_bytes"), int)
                or file["size_bytes"] < 0
                or not isinstance(file.get("sha256"), str)
                or not re.fullmatch(r"[a-f0-9]{64}", file["sha256"])
            ):
                raise ValueError("Metadados de arquivo inválidos.")
        if evidence["schema_version"] in {2, 3, 4}:
            fingerprint = evidence.get("fingerprint")
            if (
                not isinstance(evidence.get("generated_at"), str)
                or (
                    evidence.get("quality") is not None
                    and not isinstance(evidence.get("quality"), dict)
                )
                or not isinstance(fingerprint, str)
                or not re.fullmatch(r"[a-f0-9]{64}", fingerprint)
                or fingerprint != _fingerprint(evidence)
                or (
                    evidence["schema_version"] == 3
                    and evidence.get("certificate_status")
                    not in {"approved", "review", "rejected"}
                )
                or (
                    evidence["schema_version"] == 4
                    and (
                        evidence.get("certificate_status")
                        not in {"approved", "review", "rejected"}
                        or not isinstance(evidence.get("timeline"), list)
                        or not isinstance(evidence.get("logs"), dict)
                        or not isinstance(evidence.get("metrics"), list)
                    )
                )
            ):
                raise ValueError("Fingerprint ou Quality Center inválido.")
        return evidence
    except (OSError, json.JSONDecodeError, ValueError) as error:
        raise RuntimeError(
            f"Não foi possível ler as evidências da execução {execution_id}."
        ) from error


def _finalize_quality_report(
    report: dict[str, Any] | None,
    inputs: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
) -> dict[str, Any] | None:
    if report is None:
        return None
    complete_hashes = bool(inputs) and all(
        re.fullmatch(r"[a-f0-9]{64}", item["sha256"])
        for item in inputs + outputs
    )
    return finalize_quality_report(
        report,
        evidence_integrity=complete_hashes,
    )
