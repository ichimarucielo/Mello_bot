"""Reusable, validated starting points for the declarative designer."""

from pathlib import Path

from core.manifest_generator import ManifestGenerator

LIBRARY_DIR = Path(__file__).resolve().parents[1] / "examples/contracts"


def list_contracts():
    return [{"id": path.stem, "name": load_contract(path.stem)["name"]}
            for path in sorted(LIBRARY_DIR.glob("*.yaml"))]


def load_contract(contract_id):
    paths = {path.stem: path for path in LIBRARY_DIR.glob("*.yaml")}
    if contract_id not in paths:
        raise ValueError("Modelo de contrato não encontrado.")
    manifest = ManifestGenerator.validate_yaml(paths[contract_id].read_text(encoding="utf-8"))
    return manifest.model_dump(mode="json")


def operation_rows(manifest):
    import json

    return [{"operation": step["operation"], "source": step.get("source") or "",
             "target": step.get("target") or "", "parameters": json.dumps(step.get("parameters", {}), ensure_ascii=False),
             "description": step.get("description", ""), "confidence": step.get("confidence", "alta"),
             "confirmed": not bool(step.get("pending_confirmation"))}
            for step in (manifest.get("pipeline") or {}).get("operations", [])]


def apply_operation_rows(manifest, rows):
    """Round-trip nested parameters without the dataframe editor discarding them."""
    import copy
    import json

    updated = copy.deepcopy(manifest)
    operations = []
    for number, row in enumerate(rows, 1):
        try:
            parameters = json.loads(row.get("parameters") or "{}")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Etapa {number}: parâmetros precisam de um objeto JSON válido.") from error
        if not isinstance(parameters, dict):
            raise ValueError(f"Etapa {number}: parâmetros precisam de um objeto JSON.")
        original = (manifest.get("pipeline") or {}).get("operations", [])
        pending = original[number - 1].get("pending_confirmation", []) if number <= len(original) else []
        operations.append({"operation": row.get("operation") or "", "source": row.get("source") or None,
                           "target": row.get("target") or None, "parameters": parameters,
                           "description": row.get("description") or "", "confidence": row.get("confidence") or "baixa",
                           "pending_confirmation": [] if row.get("confirmed") else pending or ["revisao_humana"]})
    updated["pipeline"] = {"operations": operations}
    updated.pop("steps", None)
    return updated
