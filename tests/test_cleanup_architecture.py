from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from core.enums import ExecutionStatus
from core.models import ExecutionResult, Manifest
from core.orchestrator import Orchestrator
from core.pattern_runtime import compile_pattern
from core.pipeline_engine import PipelineEngine
from core.request_parser import explicit_keys
from core.ai_service import RuleBasedAIService
from core.document_resolver import DocumentResolver


@pytest.mark.parametrize("prompt,expected", [
    ("Conciliar usando Conta e Nº documento e remover nulos.", ["Conta", "Nº documento"]),
    ("Cruzar pela chave CNPJ e exportar resultado.", ["CNPJ"]),
    ("Conciliar por cliente, região e validar.", ["cliente", "região"]),
    ("Conciliar duas bases.", None),
])
def test_one_parser_resolves_keys_for_both_entrypoints(prompt, expected):
    assert explicit_keys(prompt) == expected
    assert RuleBasedAIService._explicit_key_columns(prompt, []) == (expected or [])
    if expected is not None:
        assert DocumentResolver().infer_keys(prompt) == expected


def test_partial_delivery_is_failure_and_saved_in_history():
    result = ExecutionResult(execution_id="", project_id="ia_quarteto",
                             status=ExecutionStatus.SUCCESS, duration_seconds=0.1)
    with patch("core.orchestrator.Executor.run", return_value=result), \
         patch("core.orchestrator.OutputValidator.validate", return_value={"found": [], "missing": ["Check.xlsx"]}), \
         patch("core.orchestrator.ExecutionLogger.save") as save:
        with pytest.raises(RuntimeError, match="Check.xlsx"):
            Orchestrator.run_files("ia_quarteto", {})
    assert result.status == ExecutionStatus.FAILED
    assert save.call_args.args[0].error_message.endswith("Check.xlsx")


def test_empty_catalog_execution_screen_has_a_useful_message():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_string("from frontend.screens.executions import render_executions_page\nrender_executions_page({})")
    app.run()
    assert not app.exception
    assert "Nenhuma automação" in app.info[0].value


def manifest(pattern, sources=1, outputs=None):
    return Manifest.model_validate({
        "id": "migration", "name": "Migration", "category": "test", "description": "test",
        "project_path": "projects/migration", "entrypoint": {"script": "src/main.py"},
        "required_files": [{"id": f"input_{i}", "display_name": "Input", "accepted_extensions": ["csv"],
                            "required_columns": [], "cli_argument": f"--input-{i}"} for i in range(sources)],
        "outputs": outputs or ["result.xlsx"], "pattern": pattern,
    })


def test_consolidation_does_not_duplicate_first_input_and_preserves_union(tmp_path):
    paths = {}
    for i, frame in enumerate([pd.DataFrame({"Cliente": ["A"], "Valor": [10]}), pd.DataFrame({"Cliente": ["B"], "Extra": [20]})]):
        path = tmp_path / f"input_{i}.csv"
        frame.to_csv(path, sep=";", index=False)
        paths[f"input_{i}"] = str(path)
    contract = compile_pattern(manifest("consolidation", 2), "consolidation")
    PipelineEngine().run(contract, paths, tmp_path)
    result = pd.read_excel(tmp_path / "data/output/result.xlsx")
    assert result["cliente"].tolist() == ["A", "B"]
    assert result.columns.tolist() == ["cliente", "valor", "extra"]


@pytest.mark.parametrize("pattern", ["antifraud", "validation"])
def test_rule_based_patterns_do_not_silently_publish_noop_rules(pattern):
    with pytest.raises(ValueError, match="regras explícitas"):
        compile_pattern(manifest(pattern), pattern)


def test_legacy_xls_format_remains_supported():
    data = manifest("generic").model_dump(mode="json")
    data["required_files"][0]["accepted_extensions"] = ["xls"]
    assert compile_pattern(data).required_files[0].accepted_extensions == ["xls"]


def test_upload_api_calls_the_shared_service_with_staged_bytes(monkeypatch):
    import asyncio
    from io import BytesIO
    from fastapi import UploadFile
    from api.app import run_project
    captured = {}
    def execute(**kwargs):
        captured.update(kwargs)
        return {"status": "success", "mapped_files": [], "outputs": []}
    monkeypatch.setattr("api.app.ExecutionService.execute", execute)
    result = asyncio.run(run_project("demo", [UploadFile(filename="input.csv", file=BytesIO(b"a;valor\n1;2\n"))]))
    assert result["status"] == "success"
    assert captured["uploaded_files"][0].content == b"a;valor\n1;2\n"
