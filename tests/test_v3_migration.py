import copy
import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core.automation_designer import AutomationDesigner
from core.contract_library import load_contract, operation_rows, apply_operation_rows, list_contracts
from core.execution_lock import project_lease
from core.manifest_generator import ManifestGenerator
from core.pipeline_engine import PipelineEngine


def run_example(id, frames, tmp_path):
    manifest = ManifestGenerator.validate(load_contract(id))
    files = {}
    for source, frame in frames.items():
        definition = next(item for item in manifest.required_files if item.id == source)
        path = tmp_path / f"{source}.{definition.accepted_extensions[0]}"
        if path.suffix == ".xlsx":
            frame.to_excel(path, index=False)
        else:
            opts = definition.read_options
            frame.to_csv(path, sep=opts.get("sep", ";"), encoding=opts.get("encoding", "utf-8-sig"), decimal=opts.get("decimal", "."), index=False)
        files[source] = str(path)
    result = PipelineEngine().run(manifest, files, tmp_path)
    return result, tmp_path / "data/output"


def test_library_models_are_valid_and_round_trip_every_stage():
    assert len(list_contracts()) == 6
    for entry in list_contracts():
        data = load_contract(entry["id"])
        assert apply_operation_rows(data, operation_rows(data))["pipeline"] == data["pipeline"]
        ManifestGenerator.validate(data)
    with pytest.raises(ValueError):
        load_contract("../../secret")


def test_pending_rule_cannot_be_published_until_explicit_confirmation():
    data = load_contract("saldo_clientes")
    data["pipeline"]["operations"][0]["pending_confirmation"] = ["formula"]
    rows = operation_rows(data)
    assert apply_operation_rows(data, rows)["pipeline"]["operations"][0]["pending_confirmation"] == ["formula"]
    with pytest.raises(ValueError, match="pendentes"):
        ManifestGenerator.validate(apply_operation_rows(data, rows))
    rows[0]["confirmed"] = True
    ManifestGenerator.validate(apply_operation_rows(data, rows))


def test_aging_boundaries_and_missing_dates(tmp_path):
    frame = pd.DataFrame({"cliente": ["a"] * 7, "data_referencia": ["2026-10-10"] * 7,
                          "vencimento": ["2026-10-10", "2026-10-09", "2026-09-10", "2026-09-09", "2026-08-11", "2026-07-12", "2026-07-11"], "valor": [10] * 7})
    _, folder = run_example("aging", {"titulos": frame}, tmp_path)
    assert pd.read_csv(folder / "aging_detalhe.csv", sep=";")["faixa"].tolist() == ["nao_vencido", "1_30", "1_30", "31_60", "31_60", "61_90", "mais_90"]
    frame.loc[0, "vencimento"] = None
    with pytest.raises(ValueError, match="qualidade"):
        run_example("aging", {"titulos": frame}, tmp_path)


def test_consolidation_preserves_duplicates_and_rejects_schema_drift(tmp_path):
    frames = {"base_a": pd.DataFrame({"cliente": ["a", "a"], "valor": [1, 2]}), "base_b": pd.DataFrame({"cliente": ["a", "b"], "valor": [3, 4]})}
    _, folder = run_example("consolidacao", frames, tmp_path)
    assert pd.read_csv(folder / "resumo.csv", sep=";")["valor_total"].tolist() == [6, 4]
    assert len(pd.read_csv(folder / "consolidada.csv", sep=";")) == 4
    frames["base_b"]["extra"] = 1
    with pytest.raises(ValueError, match="schemas"):
        run_example("consolidacao", frames, tmp_path)


def test_registration_flags_all_duplicate_ids_and_empty_values(tmp_path):
    frame = pd.DataFrame({"cliente_id": ["a", "b", "b", "", "c"], "cnpj": ["01234567890123"] * 5, "email": ["a@b", "b@c", "c@d", "d@e", None]})
    _, folder = run_example("validacao_cadastral", {"cadastro": frame}, tmp_path)
    assert pd.read_csv(folder / "cadastro.csv", sep=";")["cadastro_apto"].tolist() == [True, False, False, False, False]


def test_pilot_sums_duplicates_includes_cancelled_and_separates_value_differences(tmp_path):
    frames = {"prefeitura": pd.DataFrame({"Numero NF": ["1", "2", "3", "0", None], "Tomador": ["a", "b", "c", "d", "e"], "Valor Serviço": [10, 20, 30, 40, 50], "Nf Ativa": ["SIM", "NAO", "SIM", "SIM", "SIM"]}),
              "sap": pd.DataFrame({"Nº Nota Fiscal": [1, 1, 4], "Razão Social": ["a", "a", "d"], "Valor Bruto": [3, 6, 7]})}
    _, folder = run_example("sap_prefeitura_piloto", frames, tmp_path)
    exceptions = pd.read_csv(folder / "nao_conciliadas.csv", sep=";")
    assert len(exceptions) == 3
    assert sorted(exceptions["Diferença"].tolist()) == [-7, 20, 30]
    assert "NAO" in exceptions["Status NF Prefeitura"].tolist()
    diagnostics = pd.read_csv(folder / "diagnostico_valores.csv", sep=";")
    assert diagnostics.loc[diagnostics["_nf"] == 1, "Valor Billing"].iloc[0] == 9
    assert diagnostics.loc[diagnostics["_nf"] == 1, "reconciliation_status"].iloc[0] == "different_values"


def test_multi_sheet_export_retains_branch_datasets(tmp_path):
    data = load_contract("consolidacao")
    data["outputs"] = ["relatorio.xlsx"]
    data["pipeline"]["operations"] = data["pipeline"]["operations"][:2] + [{"operation": "export", "source": "resumo", "parameters": {"file": "relatorio.xlsx", "sheets": {"Detalhe": "consolidada", "Resumo": "resumo"}}}]
    manifest = ManifestGenerator.validate(data)
    files = {}
    for id in ["base_a", "base_b"]:
        file = tmp_path / f"{id}.csv"
        file.write_text("cliente;valor\na;1\n", encoding="utf-8")
        files[id] = str(file)
    PipelineEngine().run(manifest, files, tmp_path)
    sheets = pd.read_excel(tmp_path / "data/output/relatorio.xlsx", sheet_name=None)
    assert len(sheets["Detalhe"]) == 2 and sheets["Resumo"]["valor_total"].iloc[0] == 2
    data["pipeline"]["operations"][-1]["parameters"]["sheets"] = {1: "resumo"}
    with pytest.raises(ValueError, match="abas"):
        ManifestGenerator.validate(data)


def test_same_project_lease_rejects_overlap_and_releases_after_error(tmp_path):
    with project_lease(tmp_path):
        with pytest.raises(ValueError, match="execução ativa"):
            with project_lease(tmp_path):
                pass
    with pytest.raises(RuntimeError):
        with project_lease(tmp_path):
            raise RuntimeError("crash")
    with project_lease(tmp_path):
        pass


def test_language_draft_preserves_workbook_names_and_requires_review():
    analysis = AutomationDesigner().analyze("Recebo FS10N e Billing em um único workbook com as abas: Resumo Executivo, Conciliados, Divergências, Apenas FS10N e Apenas Billing.", runtime="declarative")
    data = analysis.manifest_data
    assert data["runtime"] == "declarative" and "steps" not in data
    assert list(data["pipeline"]["operations"][-1]["parameters"]["sheets"]) == ["Resumo Executivo", "Conciliados", "Divergências", "Apenas FS10N", "Apenas Billing"]
    assert not analysis.pipeline_validation["valid"]
    assert "pendentes" in str(analysis.pipeline_validation["errors"])
    assert analysis.execution_plan.transformations[0]["source"] == data["pipeline"]["operations"][0]["source"]


def test_api_v3_analysis_requires_review_before_yaml_generation():
    from fastapi.testclient import TestClient
    from api.app import app

    client = TestClient(app)
    payload = {"prompt": "Recebo FS10N e Billing e preciso conciliar documentos.", "runtime": "declarative"}
    analyzed = client.post("/ai/analyze", json=payload)
    assert analyzed.status_code == 200
    assert analyzed.json()["manifest_data"]["runtime"] == "declarative"
    assert not analyzed.json()["pipeline_validation"]["valid"]
    generated = client.post("/ai/manifest", json=payload)
    assert generated.status_code == 422 and "pendentes" in generated.json()["detail"]


def test_v3_ui_requires_approval_and_publishes_the_reviewed_payload():
    app = AppTest.from_string('''
import streamlit as st
from core.contract_library import load_contract
from frontend.v3_designer import render_v3_designer
if "mello_ai_manifest_data" not in st.session_state:
    st.session_state["mello_ai_manifest_data"] = load_contract("saldo_clientes")
def publish(path, prompt, payload):
    st.session_state["published_payload"] = payload
    return {"project_id": payload["manifest_data"]["id"], "project_path": "projects/test"}
render_v3_designer(publish)
''', default_timeout=30)
    app.run()
    next(button for button in app.button if button.label == "Aprovar e gerar projeto").click().run()
    assert "published_payload" not in app.session_state
    assert any("aprovação" in error.value for error in app.error)
    next(checkbox for checkbox in app.checkbox if "Conferi e aprovo" in checkbox.label).check()
    next(button for button in app.button if button.label == "Aprovar e gerar projeto").click().run()
    assert not app.exception and not app.error
    payload = app.session_state["published_payload"]
    assert payload["approved"] is True
    assert payload["manifest_data"]["pipeline"] == load_contract("saldo_clientes")["pipeline"]


def test_v3_ui_validates_without_losing_nested_rules_or_locale():
    data = load_contract("sap_prefeitura_piloto")
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/app.py", default_timeout=30)
    app.session_state["navigation"] = "MELLO AI"
    app.session_state["mello_ai_manifest_data"] = copy.deepcopy(data)
    app.session_state["mello_ai_prompt"] = data["description"]
    with patch("core.history_service.HistoryService.get_history", return_value=[]), patch("core.orchestrator.Orchestrator.list_projects", return_value=[]):
        app.run()
        next(button for button in app.button if button.label == "Validar alterações").click().run()
    assert not app.exception, [str(error) for error in app.exception]
    assert not app.error, [error.value for error in app.error]
    updated = app.session_state["mello_ai_manifest_data"]
    assert updated["pipeline"] == data["pipeline"]
    assert updated["required_files"] == data["required_files"]
    assert "steps" not in updated or not updated["steps"]
