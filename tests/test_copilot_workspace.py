import io
from pathlib import Path
from unittest.mock import patch

import pytest
from openpyxl import Workbook
from streamlit.testing.v1 import AppTest

from core.manifest_loader import load_manifest
from frontend.copilot import (assistant_reply, input_signature, reconciliation_facts,
                              result_message, sync_input_context, validation_message, workbook_preview)


class Upload:
    def __init__(self, name="documento.csv", content=b"id;valor\n1;2\n"):
        self.name, self.content = name, content

    def getvalue(self):
        return self.content

    def getbuffer(self):
        return self.content


def workbook_bytes():
    book = Workbook()
    ws = book.active
    ws.title = "SAP x Prefeitura"
    for row in [("Indicador", "Valor", "Unidade"), ("Qtd Exceções", 1, "Quantidade"),
                ("Diferença Prefeitura ativa - FS10N", 450, "R$"), ("Qtd Não Conciliadas", None, "Quantidade")]:
        ws.append(row)
    hidden = book.create_sheet("Interna")
    hidden.sheet_state = "hidden"
    stream = io.BytesIO(); book.save(stream)
    return stream.getvalue()


def test_changed_content_or_project_invalidates_outputs_and_conversation():
    first = input_signature("demo", {"a": Upload()})
    state = {"copilot_input_signature": first, "output_result": {"valid": True},
             "execution_evidence": {"old": True}, "copilot_messages": [{"old": True}]}
    assert not sync_input_context(state, first)
    same_name_new_content = input_signature("demo", {"a": Upload(content=b"changed")})
    assert sync_input_context(state, same_name_new_content)
    assert "output_result" not in state and "execution_evidence" not in state
    assert "copilot_messages" not in state
    assert same_name_new_content != input_signature("other", {"a": Upload(content=b"changed")})


def test_summary_reads_published_metrics_and_does_not_assume_zero_for_missing_values():
    facts = reconciliation_facts(workbook_bytes())
    assert facts == {"unmatched": 1, "difference": 450.0}
    text = result_message({"valid": True, "found": [{"name": "Check_Faturamento.xlsx"}]}, {"Check_Faturamento.xlsx": facts})
    assert "1 NF(s)" in text and "R$ 450,00" in text
    assert "NF(s)" not in result_message({"valid": True, "found": []}, {})
    assert "não foi concluído" in result_message({"valid": False}, facts)


def test_preview_uses_visible_sheets_and_keeps_missing_values():
    names, frame = workbook_preview(workbook_bytes())
    assert names == ["SAP x Prefeitura"]
    assert list(frame.columns) == ["Indicador", "Valor", "Unidade"]
    assert len(frame) == 3
    assert frame.iloc[2]["Valor"] != 0


def test_guidance_explains_exact_validation_failure_without_inventing_results():
    project = load_manifest("ia_quarteto")
    failure = {"display_name": "Prefeitura", "valid": False, "missing_columns": ["Valor Serviço"]}
    assert "Valor Serviço" in validation_message(failure)
    assert "substitua" in assistant_reply("Como corrigir o erro?", project, [failure])
    assert "Ainda não há resultado" in assistant_reply("Explique a divergência", project, [])
    assert "Ainda não há documentos validados" in assistant_reply("Tem erro?", project, [])
    assert "diagnóstico da execução" in assistant_reply("Como corrigir o erro?", project,
                                                       [{"valid": True}], {"valid": False})


def test_catalog_has_only_the_complete_sap_prefeitura_automation():
    from core.registry import load_projects

    projects = load_projects()
    sap_prefeitura = [project for project in projects.values()
                     if "prefeitura" in project.name.casefold()]
    assert [project.id for project in sap_prefeitura] == ["ia_quarteto"]
    project = sap_prefeitura[0]
    assert {source.id for source in project.required_files} == {"prefeitura", "fs10n", "zsd008"}
    assert project.outputs == ["Check_Faturamento.xlsx", "Report_Faturamento.xlsx",
                               "Painel_Geral_Faturamento.xlsx"]


def test_home_shortcut_opens_correct_automation_without_executing():
    project = load_manifest("ia_quarteto")
    app = AppTest.from_file(Path(__file__).resolve().parents[1]/"frontend/app.py", default_timeout=30)
    with patch("core.history_service.HistoryService.get_history", return_value=[]), \
         patch("core.orchestrator.Orchestrator.list_projects", return_value=[project]):
        app.run()
        next(button for button in app.button if button.label == "Conciliar SAP × Prefeitura").click().run()
    assert not app.exception
    assert app.session_state["navigation"] == "Execuções"
    assert app.session_state["execution_project_id"] == "ia_quarteto"
    execute = next(button for button in app.button if button.label == "Executar análise")
    assert execute.disabled


def test_invalid_upload_blocks_execution_and_names_the_missing_column():
    project = load_manifest("ia_quarteto")
    app = AppTest.from_file(Path(__file__).resolve().parents[1]/"frontend/app.py", default_timeout=30)
    app.session_state["navigation"] = "Execuções"
    app.session_state["execution_project_id"] = project.id
    profile = {"rows": 1, "columns": 2, "null_cells": 0, "null_percent": 0,
               "duplicate_rows": 0, "duplicate_percent": 0, "column_profiles": []}
    failure = {"display_name": "Prefeitura", "valid": False, "missing_columns": ["Valor Serviço"]}
    with patch("core.history_service.HistoryService.get_history", return_value=[]), \
         patch("core.orchestrator.Orchestrator.list_projects", return_value=[project]), \
         patch("frontend.screens.executions.st.file_uploader", return_value=Upload()), \
         patch("frontend.screens.executions.profile_tabular_file", return_value=profile), \
         patch("frontend.screens.executions.validate_uploaded_files", return_value=([failure], False)), \
         patch("frontend.screens.executions.ExecutionService.execute") as execute:
        app.run()
        assert not app.exception
        assert any("Valor Serviço" in item.value for item in app.error)
        assert next(button for button in app.button if button.label == "Executar análise").disabled
        execute.assert_not_called()
