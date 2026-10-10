"""Execute the V3 pilot and compare every exception field to the frozen reference."""
import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from core.manifest_generator import ManifestGenerator
from core.pipeline_engine import PipelineEngine
from core.project_scaffolder import ProjectScaffolder


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(frame):
    frame = frame.copy()
    numeric = ["Valor Prefeitura", "Valor Billing", "Diferença"]
    for column in set(frame.columns) - set(numeric):
        frame[column] = frame[column].fillna("").astype(str)
        if column.startswith("NF "):
            frame[column] = frame[column].str.replace(r"\.0$", "", regex=True)
    for column in numeric:
        frame[column] = pd.to_numeric(frame[column]).round(8)
    return frame.sort_values(["Tipo Exceção", "NF Prefeitura", "NF Billing"]).reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-root", required=True)
    args = parser.parse_args()
    workspace = Path(__file__).resolve().parents[1]
    root = Path(args.reference_root).resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("quarteto_reference", root / "main.py")
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    baseline_path = root / "tests/fixtures/baseline.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    paths = [root / name for name in baseline["inputs"]]
    input_checks = {name: digest(root / name) == expected for name, expected in baseline["inputs"].items()}
    if not all(input_checks.values()):
        raise ValueError("Entradas diferem do baseline; revise a referência antes de migrar.")
    workbooks = reference.build_workbooks(*paths)
    expected = workbooks["Report_Faturamento.xlsx"]["Nao_Conciliadas"]
    reference_json = expected.to_json(orient="split", date_format="iso", double_precision=15, force_ascii=False)
    if hashlib.sha256(reference_json.encode()).hexdigest() != baseline["workbooks"]["Report_Faturamento.xlsx"]["Nao_Conciliadas"]["dataframe"]["sha256"]:
        raise ValueError("A referência de exceções mudou desde o baseline.")
    manifest_path = workspace / "examples/contracts/sap_prefeitura_piloto.yaml"
    manifest = ManifestGenerator.validate_yaml(manifest_path.read_text(encoding="utf-8"))
    artifacts = ProjectScaffolder.create_automation_project(manifest)
    result = PipelineEngine().run(manifest, {"prefeitura": str(paths[0]), "sap": str(paths[2])}, artifacts["project_path"])
    output = artifacts["project_path"] / "data/output/nao_conciliadas.csv"
    actual = pd.read_csv(output, sep=";", encoding="utf-8-sig", dtype={"NF Prefeitura": "string", "NF Billing": "string"})
    left, right = canonical(expected), canonical(actual)
    pd.testing.assert_frame_equal(left, right, check_dtype=False, check_exact=False, atol=1e-8, rtol=0)
    check = {"passed": True, "rule": manifest.description, "rows": len(actual), "columns": list(actual.columns),
             "comparison": "Todos os 11 campos, ordenação canônica por tipo e NF; tolerância absoluta 1e-8 nos valores; nenhuma linha ignorada.",
             "input_checks": input_checks, "baseline_sha256": digest(baseline_path), "baseline_commit": baseline["baseline_commit"],
             "contract_sha256": digest(manifest_path), "output_sha256": digest(output),
             "runtime": result, "pandas": pd.__version__, "limitations": ["A referência é o baseline existente, ainda não um novo aceite contábil humano.", "Migração restrita à conciliação de presença; FS10N e as demais abas não foram migrados."]}
    destination = workspace / "reports/pilot/comparison.json"
    destination.write_text(json.dumps(check, indent=2, ensure_ascii=False), encoding="utf-8")
    published = workspace / "manifests" / f"{manifest.id}.yaml"
    published.write_text(ManifestGenerator.to_yaml(manifest), encoding="utf-8")
    print(json.dumps({"passed": True, "rows": len(actual), "timing": result["timing"]}))


if __name__ == "__main__":
    main()
