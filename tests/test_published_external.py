import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from core.enums import ExecutionStatus
from core.models import Manifest
from core.orchestrator import Orchestrator
from core.run_automation import main, resolve_inputs
from core.validator import Validator


@pytest.fixture
def published_project(tmp_path, monkeypatch):
    root = tmp_path / "external"
    root.mkdir()
    script = root / "main.py"
    script.write_text('''import argparse, hashlib, json
from pathlib import Path
from uuid import uuid4
def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    args = parser.parse_args(argv)
    folder = Path(__file__).parent / 'data/output' / uuid4().hex
    folder.mkdir(parents=True)
    output = folder / 'report.xlsx'
    output.write_bytes(Path(args.input).read_bytes())
    audit = {'run_id': folder.name, 'status': 'generated', 'outputs': {
        output.name: {'sha256': hashlib.sha256(output.read_bytes()).hexdigest()}}}
    (folder / 'manifest.json').write_text(json.dumps(audit), encoding='utf-8')
    return [output]
''', encoding="utf-8")
    project = Manifest.model_validate({
        "id": "published_test", "name": "Published", "category": "test", "description": "test",
        "project_path": str(root), "runtime": "external", "project_origin": "existing",
        "result_protocol": "python_return_paths_v1", "entrypoint": {"script": "main.py"},
        "required_files": [{"id": "input", "display_name": "Input", "accepted_extensions": ["csv"],
                            "required_columns": ["cliente", "valor"], "cli_argument": "--input"}],
        "outputs": ["report.xlsx"],
    })
    monkeypatch.setattr("core.executor.load_manifest", lambda _: project)
    monkeypatch.setattr(Orchestrator, "get_project", lambda _: project)
    source = tmp_path / "input.csv"
    source.write_text("cliente;valor\nnovo;123\n", encoding="utf-8")
    old = root / "data/output/report.xlsx"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"OLD - must never be accepted")
    return project, source, script, old


def test_orchestrator_uses_returned_publication_and_records_audit(published_project):
    project, source, _, old = published_project
    with patch("core.orchestrator.ExecutionLogger.save") as save:
        result = Orchestrator.run_files(project.id, {"input": str(source)})
    folder = Path(result.output_folder)
    assert folder != old.parent
    assert (folder / "report.xlsx").read_bytes() == source.read_bytes()
    assert old.read_bytes() == b"OLD - must never be accepted"
    assert Path(result.publication_manifest).parent == folder
    saved = save.call_args.args[0]
    assert saved.output_folder == str(folder)
    assert saved.status == ExecutionStatus.SUCCESS


@pytest.mark.parametrize("failure", ["raise ValueError('blocked')", "return []"])
def test_failure_never_accepts_historical_root_outputs(published_project, failure):
    project, source, script, old = published_project
    script.write_text(f"def main(argv):\n    {failure}\n", encoding="utf-8")
    with patch("core.orchestrator.ExecutionLogger.save") as save:
        with pytest.raises(RuntimeError):
            Orchestrator.run_files(project.id, {"input": str(source)})
    assert save.call_args.args[0].status == ExecutionStatus.FAILED
    assert save.call_args.args[0].outputs == []
    if "blocked" in failure:
        assert save.call_args.args[0].error_message == "blocked"
    assert old.exists()


def test_bridge_rejects_content_different_from_audit(published_project):
    project, source, script, _ = published_project
    script.write_text(script.read_text(encoding="utf-8").replace(
        "return [output]", "output.write_bytes(b'changed after manifest')\n    return [output]"), encoding="utf-8")
    with patch("core.orchestrator.ExecutionLogger.save"):
        with pytest.raises(RuntimeError):
            Orchestrator.run_files(project.id, {"input": str(source)})


def test_historical_folder_resolution_does_not_select_latest(published_project):
    project, _, _, old = published_project
    historic = old.parent / "historic"
    historic.mkdir()
    assert Orchestrator.get_project_output_folder(project, {"output_folder": str(historic)}) == historic
    assert Orchestrator.get_project_output_folder(project, {}) != old.parent
    with pytest.raises(ValueError):
        Orchestrator.get_project_output_folder(project, {"output_folder": str(old.parent.parent.parent)})


def test_execution_api_lists_the_recorded_publication(published_project, monkeypatch):
    from api.app import get_execution_outputs, download_execution_output
    project, _, _, old = published_project
    historic = old.parent / "historic"
    historic.mkdir()
    (historic / "report.xlsx").write_bytes(b"historic")
    monkeypatch.setattr("api.app.HistoryService.get_execution", lambda _: {
        "project_id": project.id, "outputs": ["report.xlsx"], "output_folder": str(historic)})
    assert get_execution_outputs("past") == [{"name": "report.xlsx", "size_bytes": 8}]
    assert Path(download_execution_output("past", "report.xlsx").path) == historic / "report.xlsx"


def test_header_search_recognizes_fs10n_after_metadata(tmp_path):
    project = Orchestrator.get_project("ia_quarteto")
    definition = next(item for item in project.required_files if item.id == "fs10n")
    file = tmp_path / "anything.xlsx"
    pd.DataFrame([["SAP report", None, None], [None, None, None],
                  definition.required_columns, ["123", "RV", -10]]).to_excel(file, header=False, index=False)
    assert Validator.validate_file(file, definition)["valid"]
    # An input folder can resolve it without any known filename.
    one_source = project.model_copy(deep=True)
    one_source.required_files = [definition]
    assert resolve_inputs(one_source, tmp_path) == {"fs10n": str(file.resolve())}


def test_check_only_can_repeat_after_result_json_was_written(tmp_path, monkeypatch, capsys):
    project = Orchestrator.get_project("ia_quarteto").model_copy(deep=True)
    project.required_files = [project.required_files[0]]
    source = tmp_path / "different.csv"
    pd.DataFrame(columns=project.required_files[0].required_columns).to_csv(source, sep=";", index=False)
    monkeypatch.setattr(Orchestrator, "get_project", lambda _: project)
    args = ["--project", project.id, "--input-dir", str(tmp_path), "--check-only"]
    assert main(args) == 0
    assert main(args) == 0
    assert json.loads((tmp_path / "execution_result.json").read_text(encoding="utf-8"))["status"] == "validated"
