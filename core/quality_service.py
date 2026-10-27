"""Transparent, contract-oriented quality checks for one execution."""

from __future__ import annotations

from typing import Any


_CHECK_WEIGHTS = {
    "schema": 40,
    "non_empty_inputs": 20,
    "outputs": 30,
    "evidence_integrity": 10,
}


def build_quality_report(
    *,
    validation_results: list[dict[str, Any]],
    profiles: dict[str, dict[str, Any]],
    output_result: dict[str, Any],
    evidence_integrity: bool | None = None,
) -> dict[str, Any]:
    checks = [
        {
            "id": "schema",
            "label": "Colunas obrigatórias",
            "weight": _CHECK_WEIGHTS["schema"],
            "status": (
                "passed"
                if validation_results and all(
                    result.get("valid", False) for result in validation_results
                )
                else "failed"
            ),
            "details": (
                "Todos os arquivos passaram pela validação do contrato."
                if validation_results and all(
                    result.get("valid", False) for result in validation_results
                )
                else "Um ou mais arquivos não passaram pela validação do contrato."
            ),
        },
        _non_empty_check(profiles),
        {
            "id": "outputs",
            "label": "Outputs esperados",
            "weight": _CHECK_WEIGHTS["outputs"],
            "status": "passed" if output_result.get("valid", False) else "failed",
            "details": (
                "Todos os outputs esperados foram encontrados."
                if output_result.get("valid", False)
                else "Outputs ausentes: "
                + ", ".join(output_result.get("missing", []))
            ),
        },
        {
            "id": "evidence_integrity",
            "label": "Integridade da evidência",
            "weight": _CHECK_WEIGHTS["evidence_integrity"],
            "status": (
                "not_assessed"
                if evidence_integrity is None
                else "passed"
                if evidence_integrity
                else "failed"
            ),
            "details": (
                "A evidência contém hashes válidos para entradas e saídas."
                if evidence_integrity
                else "A evidência ainda não foi gerada."
                if evidence_integrity is None
                else "A evidência não contém hashes completos."
            ),
        },
    ]
    profile_summaries = [
        {
            "file_id": file_id,
            "filename": item["filename"],
            **item["profile"],
        }
        for file_id, item in profiles.items()
        if item.get("profile") is not None
    ]

    return _with_score({
        "score_label": "Score de conformidade",
        "scoring": (
            "Checks objetivos: esquema (40), dataset não vazio (20), "
            "outputs (30) e integridade da evidência (10). "
            "Checks não avaliáveis são excluídos do denominador."
        ),
        "checks": checks,
        "profiles": profile_summaries,
    })


def finalize_quality_report(
    report: dict[str, Any],
    *,
    evidence_integrity: bool,
) -> dict[str, Any]:
    checks = [
        dict(check)
        for check in report["checks"]
        if check["id"] != "evidence_integrity"
    ]
    checks.append(
        {
            "id": "evidence_integrity",
            "label": "Integridade da evidência",
            "weight": _CHECK_WEIGHTS["evidence_integrity"],
            "status": "passed" if evidence_integrity else "failed",
            "details": (
                "A evidência contém hashes válidos para entradas e saídas."
                if evidence_integrity
                else "A evidência não contém hashes completos."
            ),
        }
    )
    return _with_score({**report, "checks": checks})


def _with_score(report: dict[str, Any]) -> dict[str, Any]:
    checks = report["checks"]
    applicable_weight = sum(
        check["weight"] for check in checks if check["status"] != "not_assessed"
    )
    earned_weight = sum(
        check["weight"] for check in checks if check["status"] == "passed"
    )
    return {
        **report,
        "scored_checks": sum(
            check["status"] != "not_assessed" for check in checks
        ),
        "total_checks": len(checks),
        "score": (
            round(earned_weight / applicable_weight * 100)
            if applicable_weight
            else 0
        ),
    }


def _non_empty_check(profiles: dict[str, dict[str, Any]]) -> dict[str, Any]:
    available = [
        item for item in profiles.values() if item.get("profile") is not None
    ]
    errors = [
        item["filename"]
        for item in profiles.values()
        if item.get("error")
    ]
    if not available:
        return {
            "id": "non_empty_inputs",
            "label": "Datasets não vazios",
            "weight": _CHECK_WEIGHTS["non_empty_inputs"],
            "status": "not_assessed",
            "details": "Não foi possível perfilar os arquivos tabulares enviados.",
        }

    empty_files = [
        item["filename"]
        for item in available
        if item["profile"]["rows"] == 0
    ]
    if empty_files:
        details = "Datasets sem linhas: " + ", ".join(empty_files)
        status = "failed"
    elif errors:
        details = "Perfil indisponível para: " + ", ".join(errors)
        status = "not_assessed"
    else:
        details = "Todos os datasets perfilados têm ao menos uma linha."
        status = "passed"
    return {
        "id": "non_empty_inputs",
        "label": "Datasets não vazios",
        "weight": _CHECK_WEIGHTS["non_empty_inputs"],
        "status": status,
        "details": details,
    }
