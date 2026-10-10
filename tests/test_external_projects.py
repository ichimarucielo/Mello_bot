import copy
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from api.app import app
from core.external_project_service import ExternalProjectService
from core.executor import Executor
from core.manifest_generator import ManifestGenerator
from core.orchestrator import Orchestrator


@pytest.fixture
def existing(tmp_path, monkeypatch):
    project = tmp_path / "ready"
    project.mkdir()
    (project / "main.py").write_text('''import argparse
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("--input-file", required=True)
parser.add_argument("--modo", required=True)
args = parser.parse_args()
folder = Path("results")
folder.mkdir(exist_ok=True)
(folder / "result.txt").write_text(Path(args.input_file).read_text() + args.modo)
''', encoding="utf-8")
    (project / "requirements.txt").write_text("", encoding="utf-8")
    manifests = tmp_path / "manifests"
    monkeypatch.setattr("core.external_project_service.MANIFESTS_DIR", manifests)
    monkeypatch.setattr("core.manifest_generator.MANIFESTS_DIR", manifests)
    monkeypatch.setattr("core.manifest_loader.MANIFESTS_PATH", manifests)
    monkeypatch.setattr("core.executor.BASE_DIR", tmp_path)
    monkeypatch.setattr("core.orchestrator.BASE_DIR", tmp_path)
    monkeypatch.setattr("core.project_scaffolder.BASE_DIR", tmp_path)
    data = {"id": "ready", "name": "Pronto", "category": "test", "description": "Existing project",
            "project_path": str(project), "entrypoint": {"script": "main.py", "arguments": ["--modo", "mensal"]},
            "required_files": [{"id": "input", "display_name": "Input", "accepted_extensions": ["csv"], "required_columns": [], "cli_argument": "--input-file"}],
            "outputs": ["result.txt"], "output_folder": "results"}
    return data, project, manifests


def test_inspection_does_not_import_execute_or_write_to_original(existing):
    data, project, manifests = existing
    script = project / "main.py"
    script.write_text('raise RuntimeError("must never import this")', encoding="utf-8")
    before = {str(file.relative_to(project)): file.read_bytes() for file in project.rglob("*") if file.is_file()}
    inspection = ExternalProjectService.inspect(data)
    assert inspection["manifest_data"]["project_origin"] == "existing"
    assert inspection["dependency_files"] == ["requirements.txt"]
    assert not manifests.exists()
    ExternalProjectService.register(data)
    assert before == {str(file.relative_to(project)): file.read_bytes() for file in project.rglob("*") if file.is_file()}
    assert (manifests / "ready.yaml").is_file()
    with pytest.raises(FileExistsError):
        ExternalProjectService.register(data)


def test_registered_project_executes_with_fixed_arguments_and_own_python(existing, tmp_path):
    data, project, _ = existing
    data["python_executable"] = sys.executable
    ExternalProjectService.register(data)
    file = tmp_path / "source.csv"
    file.write_text("hello", encoding="utf-8")
    result = Executor.run("ready", {"input": str(file)})
    assert result.status.value == "success", result.error_message
    assert (project / "results/result.txt").read_text() == "hellomensal"


def test_registered_project_runs_through_orchestrator_with_actual_upload_extension(existing, tmp_path, monkeypatch):
    from core.execution_service import StagedUpload

    data, project, _ = existing
    data["required_files"][0]["accepted_extensions"] = ["xlsx", "csv"]
    data["required_files"][0]["required_columns"] = ["cliente", "valor"]
    registered = ExternalProjectService.register(data)
    manifest = ManifestGenerator.validate(registered["manifest_data"])
    monkeypatch.setattr("core.orchestrator.load_projects", lambda: {"ready": manifest})
    monkeypatch.setattr("core.storage_provider.INPUTS_DIR", tmp_path / "inputs")
    monkeypatch.setattr("core.orchestrator.INPUTS_DIR", tmp_path / "inputs")
    with patch("core.orchestrator.ExecutionLogger.save"):
        result = Orchestrator.run_project("ready", [StagedUpload("input.csv", b"cliente;valor\na;1\n")])
    assert result.status == "success" and result.outputs == ["result.txt"]
    assert (project / "results/result.txt").read_text().endswith("mensal")
    with pytest.raises(ValueError, match="não enviados"):
        Orchestrator.run_project("ready", [])


def test_unregister_preserves_external_code_and_data(existing, monkeypatch):
    data, project, manifests = existing
    result = ExternalProjectService.register(data)
    manifest = ManifestGenerator.validate(result["manifest_data"])
    monkeypatch.setattr("core.orchestrator.load_projects", lambda: {"ready": manifest})
    output = project / "original.csv"
    output.write_text("retain", encoding="utf-8")
    assert Orchestrator.delete_project("ready") == project
    assert project.is_dir() and output.read_text() == "retain"
    assert not (manifests / "ready.yaml").exists()


@pytest.mark.parametrize("change", [
    {"id": "../escape"}, {"project_path": "missing_folder"},
    {"entrypoint": {"script": "../outside.py"}}, {"entrypoint": {"script": "missing.py"}},
    {"outputs": ["../outside.csv"]}, {"output_folder": "../outside"},
    {"python_executable": "missing-python.exe"}, {"runtime": "declarative"},
    {"required_files": [{"id": "input", "display_name": "Input", "accepted_extensions": ["csv"], "required_columns": []}]},
])
def test_invalid_registration_is_rejected_without_publication(existing, change):
    data, _, manifests = existing
    with pytest.raises(ValueError):
        ExternalProjectService.register({**data, **change})
    assert not manifests.exists()


def test_syntax_error_and_duplicate_arguments_are_rejected(existing):
    data, project, _ = existing
    data["required_files"] *= 2
    with pytest.raises(ValueError, match="únicos"):
        ExternalProjectService.inspect(data)
    data["required_files"] = data["required_files"][:1]
    (project / "main.py").write_text("def broken(:", encoding="utf-8")
    with pytest.raises(ValueError, match="inválido"):
        ExternalProjectService.inspect(data)


def test_api_registration_requires_review_and_rejects_duplicates(existing):
    data, _, _ = existing
    client = TestClient(app)
    payload = {"manifest_data": data}
    assert client.post("/projects/external/inspect", json=payload).status_code == 200
    assert client.post("/projects/external", json=payload).status_code == 409
    payload["approved"] = True
    created = client.post("/projects/external", json=payload)
    assert created.status_code == 201, created.text
    assert client.post("/projects/external", json=payload).status_code == 409


def test_ui_registers_an_existing_project_after_review(existing):
    data, project, manifests = existing
    ui = AppTest.from_string('''
from frontend.external_projects import render_external_projects
render_external_projects()
''', default_timeout=30)
    ui.session_state["external_project_draft"] = copy.deepcopy(data)
    ui.run()
    next(button for button in ui.button if button.label == "Inspecionar projeto").click().run()
    assert not ui.exception and not ui.error
    assert not manifests.exists()
    next(checkbox for checkbox in ui.checkbox if "Revisei o contrato" in checkbox.label).check()
    next(button for button in ui.button if button.label == "Cadastrar projeto existente").click().run()
    assert not ui.exception and not ui.error
    assert (manifests / "ready.yaml").is_file() and (project / "main.py").is_file()
