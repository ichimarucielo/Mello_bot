"""Convert language analysis to an explicit, unapproved V3 draft."""

import copy
import json
from pathlib import Path

from core.pipeline_operations import OPERATIONS
from core.models import OperationStep


def declarative_draft(data):
    draft = copy.deepcopy(data)
    workbook_sheets = draft.get("workbook_sheets", []) if draft.get("output_mode") == "workbook" else []
    draft.pop("workbook_name", None)
    draft.pop("workbook_sheets", None)
    draft.update(contract_version=3, runtime="declarative", output_mode="separate")
    sources = [item["id"] for item in draft["required_files"]]
    current = sources[0]
    stages = []
    for step in draft.pop("steps", []):
        operation = step.get("operation", step.get("type", ""))
        if operation == "export":
            continue
        original = OperationStep.model_validate(step).parameters
        definition = OPERATIONS.get(operation)
        parameters = {key: value for key, value in original.items()
                      if definition and key in (*definition.required, *definition.optional)}
        if operation in {"join", "reconcile"}:
            parameters.update(right=sources[1] if len(sources) > 1 else "",
                              left_on=original.get("left_key") or original.get("key") or "",
                              right_on=original.get("right_key") or original.get("key") or "")
        target = f"etapa_{len(stages) + 1}"
        stages.append({"operation": operation, "source": current, "target": target,
                       "parameters": parameters, "confidence": "baixa",
                       "description": (step.get("description") or "") + " Sugestão original: " + json.dumps(original, ensure_ascii=False),
                       "pending_confirmation": ["fontes_e_parametros"]})
        current = target
    for file in draft["outputs"]:
        parameters = {"file": file}
        if workbook_sheets:
            parameters["sheets"] = {Path(sheet).stem: current for sheet in workbook_sheets}
        stages.append({"operation": "export", "source": current, "parameters": parameters,
                       "description": "Revise o dataset e o destino de saída.",
                       "pending_confirmation": ["dataset_de_saida"]})
    draft["pipeline"] = {"operations": stages}
    return draft
