"""Compatibility boundary: compile old pattern settings into the shared V3 engine.

Only this adapter knows legacy pattern names. Transformations and exports run
through PipelineEngine; generated projects contain no transformation code.
"""
import argparse
import copy
import json
import re
from pathlib import Path

from core.models import Manifest
from core.pipeline_engine import PipelineEngine


def compile_pattern(manifest, pattern="generic", options=None):
    data = copy.deepcopy(manifest.model_dump(mode="json") if isinstance(manifest, Manifest) else manifest)
    options = options or {}
    if data.get("runtime") == "declarative":
        return Manifest.model_validate(data)
    old_steps = data.pop("steps", [])
    data.pop("pipeline", None)
    workbook_mode = data.pop("output_mode", "separate")
    sheets = data.pop("workbook_sheets", [])
    data.pop("workbook_name", None)
    data.update(runtime="declarative", contract_version=3, output_mode="separate")
    # Old templates did not enforce declared schemas; preserve that behavior.
    # Actual operation columns are checked by the shared runtime.
    for item in data["required_files"]:
        item["required_columns"] = []
        item["critical_columns"] = []
    sources = [item["id"] for item in data["required_files"]]
    if not sources:
        raise ValueError("O padrão requer pelo menos uma entrada.")
    operations = []

    def stage(operation, source, parameters=None):
        target = f"stage_{len(operations) + 1}"
        operations.append({"operation": operation, "source": source, "target": target,
                           "parameters": parameters or {}})
        return target

    def export(source, file, parameters=None):
        operations.append({"operation": "export", "source": source,
                           "parameters": {"file": file, **(parameters or {})}})

    current = sources[0]
    if pattern in {"consolidation", "powerbi", "antifraud", "validation"}:
        sources = [stage("standardize_columns", source) for source in sources]
        current = sources[0]
    if pattern in {"generic", "consolidation", "powerbi"} and len(sources) > 1:
        current = stage("consolidate", current, {"sources": sources[1:], "schema": "union"})
    if pattern == "reconciliation":
        if len(sources) != 2:
            raise ValueError("A reconciliação requer exatamente duas entradas.")
        key = next((step.get("parameters", {}).get("key", step.get("key"))
                    for step in old_steps if step.get("operation", step.get("type")) in {"join", "reconcile"}), None)
        if not key and not options.get("common_columns"):
            raise ValueError("Revise a chave de conciliação antes de executar.")
        current = stage("legacy_reconcile", current, {"right": sources[1], "key": key,
                                                      "common_columns": options.get("common_columns", False)})
        if workbook_mode == "workbook" and len(data["outputs"]) == 1:
            mapping = {}
            only_index = 0
            for index, requested in enumerate(sheets or ["conciliados", "divergencias"]):
                name = re.sub(r"[\\/*?:\[\]]", "_", Path(requested).stem.strip())[:31] or f"Aba {index + 1}"
                view = requested
                if options.get("common_columns"):
                    view = "divergencias" if "perd" in name.lower() else "conciliados"
                mapping[name] = stage("reconciliation_view", current, {
                    "view": view, "index": index, "only_index": only_index,
                    "inputs": data["required_files"], "drop_status": options.get("common_columns", False),
                })
                if ("apenas" in requested.lower() or "somente" in requested.lower()) and not any(
                    item["id"].replace("_", " ").lower() in requested.lower() for item in data["required_files"][:2]
                ):
                    only_index += 1
            export(current, data["outputs"][0], {"sheets": mapping})
        else:
            for file in data["outputs"]:
                if "diverg" in file.lower():
                    view = "divergencias"
                elif "concil" in file.lower():
                    view = "conciliados"
                else:
                    export(current, file)
                    continue
                target = stage("reconciliation_view", current, {"view": view, "drop_status": options.get("common_columns", False)})
                export(target, file)
    else:
        if pattern in {"antifraud", "validation"}:
            rules = options.get("rules")
            if not rules or not rules.get("rules"):
                raise ValueError("Declare regras explícitas antes de executar antifraude ou validação.")
            current = stage("antifraud_rules" if pattern == "antifraud" else "validation_report", current, {"rules": rules})
        if pattern == "powerbi" and options.get("date_columns"):
            current = stage("format_dates", current, {"columns": options["date_columns"]})
        for file in data["outputs"]:
            extra = {}
            if pattern == "powerbi" and Path(file).suffix.lower() == ".xlsx":
                mapping = {options.get("sheet_name", "Dados"): current}
                metadata = options.get("metadata", {})
                for name, key in [("Descrição", "description"), ("Dicionário", "columns")]:
                    if key in metadata:
                        rows = [{"description": metadata[key]}] if key == "description" else metadata[key]
                        mapping[name] = stage("metadata_rows", current, {"rows": rows})
                extra = {"sheets": mapping, "autosize": True}
            export(current, file, extra)
    data["pipeline"] = {"operations": operations}
    return Manifest.model_validate(data)


def run_pattern_cli(manifest_data, pattern="generic"):
    parser = argparse.ArgumentParser(description=manifest_data["name"])
    for item in manifest_data["required_files"]:
        parser.add_argument(item["cli_argument"] or f"--{item['id'].replace('_', '-')}", dest=item["id"], required=True)
    if pattern in {"antifraud", "validation"}:
        parser.add_argument("--rules", required=True)
    if pattern == "powerbi":
        parser.add_argument("--sheet_name", default="Dados")
        parser.add_argument("--metadata")
        parser.add_argument("--date_columns", nargs="+")
    args = parser.parse_args()
    options = vars(args).copy()
    for key in ("rules", "metadata"):
        if options.get(key):
            options[key] = json.loads(Path(options[key]).read_text(encoding="utf-8"))
    manifest = compile_pattern(manifest_data, pattern, options)
    files = {item.id: getattr(args, item.id) for item in manifest.required_files}
    result = PipelineEngine().run(manifest, files, Path.cwd())
    print(json.dumps({"status": "success", **result}))
    print("Projeto executado com sucesso")
