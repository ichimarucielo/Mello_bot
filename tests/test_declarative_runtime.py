import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
import yaml

from core.formula_engine import FormulaEngine
from core.manifest_generator import ManifestGenerator
from core.models import Manifest
from core.pipeline_engine import PipelineEngine
from core.pipeline_operations import OPERATIONS
from core.pipeline_validator import PipelineValidator
from core.project_scaffolder import ProjectScaffolder


def contract(operations=None, outputs=None):
    return {
        "contract_version": 3, "runtime": "declarative",
        "id": "balance", "name": "Saldo por cliente", "category": "financeiro",
        "description": "Calcula saldo e consolida por cliente.",
        "project_path": "projects/balance", "entrypoint": {"script": "src/main.py"},
        "required_files": [{"id": "billing", "display_name": "Billing",
                            "accepted_extensions": ["csv"],
                            "required_columns": ["cliente", "aberto", "recebido"],
                            "dtypes": {"cliente": "string"}}],
        "pipeline": {"operations": operations or [
            {"operation": "calculate", "source": "billing", "target": "saldos",
             "parameters": {"column": "saldo", "formula": "aberto - coalesce(recebido, 0)"}},
            {"operation": "aggregate", "source": "saldos", "target": "resumo",
             "parameters": {"group_by": "cliente", "aggregations": {"saldo_total": {"column": "saldo", "function": "sum"}}}},
            {"operation": "export", "source": "resumo", "parameters": {"file": "resumo.csv"}},
        ]}, "outputs": outputs or ["resumo.csv"],
    }


@pytest.mark.parametrize("expression, expected", [
    ("a - b", [8, 10]),
    ("abs(a - b)", [8, 10]),
    ("round(safe_divide(b, a) * 100, 1)", [20, 50]),
    ('col("Valor Bruto") + 1', [31, 41]),
    ('where(a > 10, "alto", "baixo")', ["baixo", "alto"]),
    ("a > 5 and b < 5", [True, False]),
])
def test_vectorized_formulas(expression, expected):
    frame = pd.DataFrame({"a": [10, 20], "b": [2, 10], "Valor Bruto": [30, 40]})
    assert FormulaEngine.evaluate(expression, frame).tolist() == expected


def test_zero_and_null_denominators_never_become_infinity():
    frame = pd.DataFrame({"a": [10, 20, 30], "b": [0, None, 2]})
    result = FormulaEngine.evaluate("a / b", frame)
    assert result.isna().tolist() == [True, True, False]
    assert result.iloc[2] == 15
    assert FormulaEngine.evaluate("coalesce(a / b, 0)", frame).tolist() == [0, 0, 15]


def test_date_difference_and_null_detection():
    frame = pd.DataFrame({"current": ["2026-10-10", None], "due": ["2026-10-01", "2026-10-02"]})
    result = FormulaEngine.evaluate("days_between(current, due)", frame)
    assert result.iloc[0] == 9
    assert pd.isna(result.iloc[1])
    assert FormulaEngine.evaluate("is_null(current)", frame).tolist() == [False, True]


@pytest.mark.parametrize("expression", ["not amount", "amount and True"])
def test_logical_operators_reject_numeric_operands(expression):
    with pytest.raises(ValueError, match="boolean"):
        FormulaEngine.evaluate(expression, pd.DataFrame({"amount": [1, 2]}))


@pytest.mark.parametrize("expression", [
    '__import__("os")', 'a.__class__', 'a[0]', '[x for x in a]',
    'open("secrets")', 'a ** 100', 'col(a)', 'round(a, ndigits=2)',
    'safe_divide(a)', 'lambda: a',
])
def test_formulas_reject_python_execution(expression):
    with pytest.raises(ValueError):
        FormulaEngine.parse(expression)


def test_pipeline_executes_calculation_then_aggregation(tmp_path):
    manifest = ManifestGenerator.validate(contract())
    input_path = tmp_path / "billing.csv"
    pd.DataFrame({"cliente": ["001", "001", "002"], "aberto": [10, 20, 5], "recebido": [2, None, 1]}).to_csv(input_path, sep=";", index=False)
    result = PipelineEngine().run(manifest, {"billing": str(input_path)}, tmp_path)
    output = pd.read_csv(tmp_path / "data/output/resumo.csv", sep=";", dtype={"cliente": "string"})
    assert output.to_dict("list") == {"cliente": ["001", "002"], "saldo_total": [28, 4]}
    assert result["steps"][1]["rows_in"] == 3
    assert result["steps"][1]["rows_out"] == 2


@pytest.mark.parametrize("mutation", [
    lambda data: data.update(contract_version=2),
    lambda data: data.update(steps=[{"operation": "normalize"}]),
    lambda data: data["pipeline"]["operations"][0].update(source="missing"),
    lambda data: data["pipeline"]["operations"][0].update(target="billing"),
    lambda data: data["pipeline"]["operations"][0].update(operation="unimplemented"),
    lambda data: data["pipeline"]["operations"][0]["parameters"].update(formula='__import__("os")'),
    lambda data: data["pipeline"]["operations"][0]["parameters"].update(formulla="aberto"),
    lambda data: data.update(outputs=["missing.csv"]),
    lambda data: data.update(output_folder="../outside"),
    lambda data: data["pipeline"]["operations"][0].update(pending_confirmation=["formula"]),
    lambda data: data["required_files"][0].update(cli_argument="--manifest"),
    lambda data: data.update(contrat_version=3),
    lambda data: data["required_files"][0].update(dtype={}),
])
def test_contract_rejects_ambiguity_before_execution(mutation):
    data = contract()
    mutation(data)
    with pytest.raises(ValueError):
        ManifestGenerator.validate(data)
    assert not PipelineValidator.validate(data)["valid"]


@pytest.mark.parametrize("name", ["../out.csv", r"..\out.csv", "C:out.csv", "NUL.xlsx", "output.txt"])
def test_export_paths_are_validated(name):
    data = contract()
    data["outputs"] = [name]
    data["pipeline"]["operations"][-1]["parameters"]["file"] = name
    with pytest.raises(ValueError):
        Manifest.model_validate(data)


def test_failed_quality_rule_preserves_previous_outputs(tmp_path):
    operations = [
        {"operation": "export", "source": "billing", "parameters": {"file": "resumo.csv"}},
        {"operation": "validate", "source": "billing", "target": "valid",
         "parameters": {"condition": "aberto < 0"}},
    ]
    manifest = Manifest.model_validate(contract(operations))
    output = tmp_path / "data/output/resumo.csv"
    output.parent.mkdir(parents=True)
    output.write_text("previous", encoding="utf-8")
    source = tmp_path / "billing.csv"
    pd.DataFrame({"cliente": ["A"], "aberto": [10], "recebido": [2]}).to_csv(source, sep=";", index=False)
    with pytest.raises(ValueError, match="Etapa 2.*rejeitou 1"):
        PipelineEngine().run(manifest, {"billing": str(source)}, tmp_path)
    assert output.read_text(encoding="utf-8") == "previous"


def test_filter_branches_do_not_modify_source():
    frame = pd.DataFrame({"value": [1, 2, 3]})
    filtered = OPERATIONS["filter"].execute(frame, {"condition": "value >= 2"}, {})
    assert filtered["value"].tolist() == [2, 3]
    assert frame["value"].tolist() == [1, 2, 3]


def test_reconciliation_uses_explicit_columns_and_tolerance():
    left = pd.DataFrame({"nf": [1, 2, 4], "value": [10, 20, 40]})
    right = pd.DataFrame({"nota": [1, 3, 4], "value": [10.004, 30, 42]})
    result = OPERATIONS["reconcile"].execute(left, {
        "right": "prefeitura", "left_on": "nf", "right_on": "nota",
        "compare": [{"left": "value", "right": "value"}], "tolerance": 0.01,
    }, {"prefeitura": right})
    assert sorted(result["reconciliation_status"].tolist()) == ["different_values", "left_only", "matched", "right_only"]


@pytest.mark.parametrize("keys", [[None, 1], [1, 1]])
def test_join_rejects_nulls_and_unexpected_duplicate_keys(keys):
    left = pd.DataFrame({"nf": keys})
    right = pd.DataFrame({"nf": [1, 2]})
    with pytest.raises((ValueError, pd.errors.MergeError)):
        OPERATIONS["join"].execute(left, {"right": "right", "left_on": "nf", "right_on": "nf"}, {"right": right})


def test_fiscal_key_normalization_preserves_missing_values():
    frame = pd.DataFrame({"cnpj": ["00.000.000/0001-00", None, "100", ""]})
    result = OPERATIONS["normalize_key"].execute(frame, {"columns": ["cnpj"], "key_type": "cnpj"}, {})
    assert result["cnpj"].iloc[0] == "00000000000100"
    assert result["cnpj"].iloc[2] == "00000000000100"
    assert result["cnpj"].isna().tolist() == [False, True, False, True]


def test_generated_launcher_reads_contract_updates_without_regeneration(tmp_path, monkeypatch):
    monkeypatch.setattr("core.project_scaffolder.BASE_DIR", tmp_path)
    manifest = Manifest.model_validate(contract())
    artifacts = ProjectScaffolder.create_automation_project(manifest)
    input_path = tmp_path / "billing.csv"
    pd.DataFrame({"cliente": ["001"], "aberto": [10], "recebido": [2]}).to_csv(input_path, sep=";", index=False)
    updated = contract()
    updated["pipeline"]["operations"][0]["parameters"]["formula"] = "aberto + recebido"
    artifacts["manifest_path"].write_text(yaml.safe_dump(updated), encoding="utf-8")
    result = subprocess.run([sys.executable, str(artifacts["entrypoint_path"]), "--billing", str(input_path)],
                            cwd=artifacts["project_path"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    output = pd.read_csv(artifacts["project_path"] / "data/output/resumo.csv", sep=";")
    assert output["saldo_total"].tolist() == [12]
    assert "success" in result.stdout


def test_executor_runs_published_contract_without_generated_entrypoint(tmp_path, monkeypatch):
    from core.executor import Executor

    manifests = tmp_path / "manifests"
    manifests.mkdir()
    (manifests / "balance.yaml").write_text(yaml.safe_dump(contract()), encoding="utf-8")
    monkeypatch.setattr("core.manifest_loader.MANIFESTS_PATH", manifests)
    monkeypatch.setattr("core.executor.BASE_DIR", tmp_path)
    source = tmp_path / "billing.csv"
    pd.DataFrame({"cliente": ["001"], "aberto": [10], "recebido": [2]}).to_csv(source, sep=";", index=False)
    result = Executor.run("balance", {"billing": str(source)})
    assert result.status.value == "success", result.error_message
    assert pd.read_csv(tmp_path / "projects/balance/data/output/resumo.csv", sep=";")["saldo_total"].tolist() == [8]
    assert result.outputs == ["resumo.csv"]
    assert result.step_metrics[1]["rows_out"] == 1


def test_example_reconciliation_contract_runs_with_real_file_formats(tmp_path):
    path = Path(__file__).resolve().parents[1] / "examples/contracts/conciliacao_notas.yaml"
    manifest = ManifestGenerator.validate_yaml(path.read_text(encoding="utf-8"))
    sap = tmp_path / "sap.xlsx"
    prefeitura = tmp_path / "prefeitura.csv"
    pd.DataFrame({"Nº Nota Fiscal": ["001", "002", "004"], "Valor Bruto": [10, 20, 40]}).to_excel(sap, index=False)
    pd.DataFrame({"Numero NF": ["001", "003", "004"], "Valor Serviço": [10.004, 30, 42]}).to_csv(prefeitura, sep=";", index=False)
    result = PipelineEngine().run(manifest, {"sap": str(sap), "prefeitura": str(prefeitura)}, tmp_path)
    assert result["outputs"] == ["conciliadas.xlsx", "divergentes.xlsx"]
    matched = pd.read_excel(tmp_path / "data/output/conciliadas.xlsx", dtype={"Nº Nota Fiscal": "string"})
    divergent = pd.read_excel(tmp_path / "data/output/divergentes.xlsx")
    assert matched["Nº Nota Fiscal"].tolist() == ["001"]
    assert set(divergent["reconciliation_status"]) == {"left_only", "right_only", "different_values"}


def test_example_balance_contract_exports_details_and_summary(tmp_path):
    path = Path(__file__).resolve().parents[1] / "examples/contracts/saldo_clientes.yaml"
    manifest = ManifestGenerator.validate_yaml(path.read_text(encoding="utf-8"))
    billing = tmp_path / "billing.csv"
    pd.DataFrame({"cliente": ["001", "001"], "valor_aberto": [10, 0], "valor_recebido": [2, 0]}).to_csv(billing, sep=";", index=False)
    PipelineEngine().run(manifest, {"billing": str(billing)}, tmp_path)
    details = pd.read_excel(tmp_path / "data/output/saldos.xlsx")
    summary = pd.read_csv(tmp_path / "data/output/resumo.csv", sep=";")
    assert details["percentual_recebido"].iloc[0] == 20
    assert pd.isna(details["percentual_recebido"].iloc[1])
    assert summary["saldo_total"].tolist() == [8]


def test_v3_roundtrip_does_not_duplicate_pipeline_in_legacy_steps():
    manifest = ManifestGenerator.validate(contract())
    reloaded = ManifestGenerator.validate_yaml(ManifestGenerator.to_yaml(manifest))
    assert reloaded.steps == []
    assert reloaded.pipeline == manifest.pipeline


def test_legacy_manifest_stays_external():
    data = contract()
    data.pop("contract_version")
    data.pop("runtime")
    data["pipeline"] = {"operations": [{"operation": "normalize"}]}
    manifest = ManifestGenerator.validate(data)
    assert manifest.runtime == "external"
    assert manifest.steps[0].operation == "normalize"


def test_api_creates_v3_project_from_reviewed_contract(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from api.app import app

    monkeypatch.setattr("core.project_scaffolder.BASE_DIR", tmp_path)
    monkeypatch.setattr("core.automation_designer.MANIFESTS_DIR", tmp_path / "manifests")
    result = TestClient(app).post("/ai/create-project", json={
        "prompt": "Saldo por cliente", "manifest_data": contract(), "approved": True,
    })
    assert result.status_code == 201, result.text
    published = tmp_path / "manifests/balance.yaml"
    assert published.is_file()
    reloaded = ManifestGenerator.validate_yaml(published.read_text(encoding="utf-8"))
    assert reloaded.runtime == "declarative"
    assert len(reloaded.pipeline.operations) == 3
