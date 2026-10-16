"""Compare migrated operations with frozen repository code before deleting templates.

The reference commit is immutable; input cases are synthetic and contain no
customer records. This checks cells and workbook sheets, not binary XLSX bytes.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.pattern_runtime import compile_pattern
from core.pipeline_engine import PipelineEngine
from core.pipeline_operations import OPERATIONS
from core.models import Manifest

REFERENCE = "63782fc"


def reference(pattern, data=None):
    text = subprocess.run(["git", "show", f"{REFERENCE}:templates/{pattern}_main.py.j2"],
                          cwd=ROOT, check=True, capture_output=True).stdout.decode("utf-8")
    data = data or {}
    inputs = [{"id": item["id"], "cli_argument": item["cli_argument"],
               "argument_name": item["cli_argument"].lstrip("-").replace("-", "_")}
              for item in data.get("required_files", [])]
    values = {"RUNTIME_ROOT": str(ROOT), "REQUIRED_FILES": inputs,
              "OUTPUTS": data.get("outputs", []), "OUTPUT_FOLDER": "data/output",
              "PROJECT_NAME": "Migration", "PROJECT_ID": "migration",
              "STEPS": data.get("steps", []), "OUTPUT_MODE": data.get("output_mode", "separate"),
              "WORKBOOK_SHEETS": data.get("workbook_sheets", [])}
    for key, value in values.items():
        text = text.replace("{{ " + key + " }}", repr(value))
    namespace = {"__name__": "migration_reference"}
    exec(compile(text, f"{REFERENCE}/{pattern}", "exec"), namespace)
    return namespace


def sheet_names(path):
    with pd.ExcelFile(path) as book:
        return book.sheet_names


def main():
    checks = []

    def compare(name, actual, expected):
        assert_frame_equal(actual.reset_index(drop=True), expected.reset_index(drop=True), check_dtype=False)
        checks.append({"case": name, "passed": True, "rows": len(actual), "columns": list(actual.columns)})

    left = pd.DataFrame({"CNPJ": ["00.000.000/0001-00", "00000000000100", None, "00000000000200"], "valor": [10, 12, 0, 20]})
    right = pd.DataFrame({"CNPJ": ["00000000000100", "00000000000300", None], "valor": [10, 30, 0]})
    legacy = reference("reconciliation")
    actual = OPERATIONS["legacy_reconcile"].execute(left, {"right": "right", "key": "CNPJ"}, {"right": right})
    expected = legacy["reconcile"](left, right, "CNPJ")
    compare("reconcile_duplicate_and_null_keys", actual, expected)
    for index, view in enumerate(["Resumo Executivo", "Conciliados", "Divergências", "Apenas esquerda", "Apenas direita"]):
        frame = OPERATIONS["reconciliation_view"].execute(actual, {"view": view, "index": index, "only_index": max(index - 3, 0)}, {})
        _, oracle, _ = legacy["workbook_sheet_data"](expected, view, index, max(index - 3, 0))
        compare("reconciliation_sheet_" + str(index), frame, oracle)

    for pattern, operation, method in [("antifraud", "antifraud_rules", "apply_rules"), ("validation", "validation_report", "apply_validation_rules")]:
        legacy = reference(pattern)
        frame = pd.DataFrame({"cliente": ["A", "A", "B", None], "valor": [10, 300, -1, None]})
        rules = {"rules": ([{"type": "value", "columns": ["valor"], "threshold": 100, "weight": 2},
                             {"type": "frequency", "columns": ["cliente"], "threshold": 1}]
                            if pattern == "antifraud" else
                            [{"type": "required", "columns": ["cliente"]},
                             {"type": "range", "columns": ["valor"], "min": 0, "max": 100}])}
        legacy["validate_inputs"](frame, rules)
        old = legacy[method](frame, rules)
        if pattern == "antifraud":
            old["report"] = str(legacy["generate_report"](old))
        else:
            old = legacy["generate_report"](frame, old)
        compare(pattern + "_rules", OPERATIONS[operation].execute(frame, {"rules": rules}, {}), old)

    # Three former standalone templates are now represented by explicit operations.
    legacy = reference("join")
    l = pd.DataFrame({"id": ["A", "B"], "valor": [10, 20]})
    r = pd.DataFrame({"id": ["A", "C"], "valor": [11, 30]})
    actual = OPERATIONS["join"].execute(l, {"right": "right", "left_on": "id", "right_on": "id", "how": "outer", "suffixes": ["_x", "_y"]}, {"right": r}).drop(columns="_merge")
    compare("join_outer", actual, legacy["execute_join"](l, r, "id", "outer"))
    legacy = reference("filter")
    args = argparse.Namespace(column=None, values=None, condition="valor > 10")
    compare("filter_condition", OPERATIONS["filter"].execute(l, {"condition": "valor > 10"}, {}), legacy["apply_filter"](l, args))
    legacy = reference("aggregate")
    frame = pd.DataFrame({"cliente": ["A", "A", "B"], "valor": [10, 12, 20]})
    compare("aggregate_sum", OPERATIONS["aggregate"].execute(frame, {"group_by": ["cliente"], "aggregations": {"valor": {"column": "valor", "function": "sum"}}}, {}),
            legacy["execute_aggregation"](frame.copy(), ["cliente"], {"sum": ["valor"]}))

    # Compare full output contents for legacy runnable profiles, including named sheets.
    import os
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as directory:
        work = Path(directory)
        for pattern in ["generic", "consolidation", "powerbi", "reconciliation"]:
            data = {"id": "migration", "name": "Migration", "category": "test", "description": "test",
                    "project_path": "projects/migration", "entrypoint": {"script": "src/main.py"},
                    "required_files": [{"id": f"input_{i}", "display_name": "Input", "accepted_extensions": ["csv"], "required_columns": [], "cli_argument": f"--input-{i}"} for i in range(2)],
                    "outputs": ["result.xlsx"], "steps": [{"operation": "reconcile", "parameters": {"key": "id"}}]}
            if pattern == "reconciliation":
                data.update(output_mode="workbook", workbook_sheets=["Resumo", "Conciliados", "Divergências", "Apenas input 0", "Apenas input 1"])
            paths = {}
            for i, frame in enumerate([l, r]):
                path = work / f"{pattern}_{i}.csv"
                frame.to_csv(path, sep=";", index=False)
                paths[f"input_{i}"] = str(path)
            old_dir = work / f"{pattern}_old"; old_dir.mkdir()
            new_dir = work / f"{pattern}_new"; new_dir.mkdir()
            namespace = reference(pattern, data)
            saved_cwd, saved_argv = Path.cwd(), sys.argv
            try:
                os.chdir(old_dir)
                sys.argv = ["reference", "--input-0", paths["input_0"], "--input-1", paths["input_1"]]
                namespace["main"]()
            finally:
                os.chdir(saved_cwd); sys.argv = saved_argv
            PipelineEngine().run(compile_pattern(data, pattern), paths, new_dir)
            old_file = old_dir / "data/output/result.xlsx"
            new_file = new_dir / "data/output/result.xlsx"
            assert sheet_names(old_file) == sheet_names(new_file)
            for sheet in sheet_names(old_file):
                compare(pattern + "_output_" + sheet, pd.read_excel(new_file, sheet_name=sheet), pd.read_excel(old_file, sheet_name=sheet))

        import yaml
        for project_id in ["antifraude", "comparacao_zsd008_periodos"]:
            path = f"projects/{project_id}"
            def baseline(file):
                return subprocess.run(["git", "show", f"{REFERENCE}:{path}/{file}"], cwd=ROOT,
                                      check=True, capture_output=True).stdout.decode("utf-8")
            data = yaml.safe_load(baseline("manifest.yaml"))
            namespace = {"__name__": "project_reference"}
            exec(compile(baseline("src/main.py"), f"{REFERENCE}/{path}", "exec"), namespace)
            paths = {}
            # Duplicate records and same key with changed amount exercise the old all-column match.
            frames = [pd.DataFrame({"id": [1, 1, 2, 3], "valor": [10, 10, 20, 30]}),
                      pd.DataFrame({"id": [1, 2, 4], "valor": [10, 21, 40]})]
            for item, frame in zip(data["required_files"], frames):
                file = work / f"{project_id}_{item['id']}.{item['accepted_extensions'][0]}"
                frame.to_csv(file, sep=";", index=False) if file.suffix == ".csv" else frame.to_excel(file, index=False)
                paths[item["id"]] = str(file)
            old_dir = work / f"{project_id}_old"; old_dir.mkdir()
            new_dir = work / f"{project_id}_new"; new_dir.mkdir()
            saved_cwd, saved_argv = Path.cwd(), sys.argv
            try:
                os.chdir(old_dir)
                sys.argv = ["reference", *[value for item in data["required_files"] for value in (item["cli_argument"], paths[item["id"]])]]
                namespace["main"]()
            finally:
                os.chdir(saved_cwd); sys.argv = saved_argv
            contract = compile_pattern(data, "reconciliation", {"common_columns": True})
            PipelineEngine().run(contract, paths, new_dir)
            for file in data["outputs"]:
                old_file, new_file = old_dir / "data/output" / file, new_dir / "data/output" / file
                assert sheet_names(old_file) == sheet_names(new_file)
                for sheet in sheet_names(old_file):
                    compare(project_id + "_" + sheet, pd.read_excel(new_file, sheet_name=sheet), pd.read_excel(old_file, sheet_name=sheet))

    report = {"reference_commit": REFERENCE, "passed": True, "case_count": len(checks), "checks": checks,
              "limitations": ["Synthetic regression cases; no business acceptance implied.",
                              "Legacy antifraud/validation CLI was broken; their business functions are the reference.",
                              "Aggregate equivalence covers non-null sums; V3 preserves null groups and missing amounts by design."]}
    output = ROOT / "reports/cleanup/pattern_equivalence.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"passed": True, "case_count": len(checks)}))


if __name__ == "__main__":
    (ROOT / "tmp").mkdir(exist_ok=True)
    main()
