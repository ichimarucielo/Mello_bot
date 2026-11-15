import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from core.models import Manifest, RunProjectResult
from core.run_automation import main, resolve_inputs


@pytest.fixture
def request_files(tmp_path):
    manifest = Manifest.model_validate(yaml.safe_load(
        (Path(__file__).resolve().parents[1] / "manifests/ia_quarteto.yaml").read_text(encoding="utf-8")))
    for index, definition in enumerate(manifest.required_files):
        frame = pd.DataFrame(columns=definition.required_columns)
        file = tmp_path / f"17-arquivo_sem_nome_conhecido_{index}.{definition.accepted_extensions[0]}"
        if file.suffix == ".csv":
            frame.to_csv(file, sep=";", index=False)
        else:
            frame.to_excel(file, index=False)
    return manifest, tmp_path


def test_identifies_three_roles_by_columns_with_arbitrary_names(request_files):
    project, folder = request_files
    result = resolve_inputs(project, folder)
    assert set(result) == {"prefeitura", "fs10n", "zsd008"}
    assert Path(result["fs10n"]).name.endswith("_1.xlsx")
    assert Path(result["zsd008"]).name.endswith("_2.xlsx")


def test_identifies_zsd008_with_legacy_invoice_header(request_files):
    project, folder = request_files
    source = next(path for path in folder.glob("*.xlsx") if path.name.endswith("_2.xlsx"))
    frame = pd.read_excel(source).rename(columns={"Fatura SAP": "Fatura Billing"})
    frame.to_excel(source, index=False)
    result = resolve_inputs(project, folder)
    assert Path(result["zsd008"]) == source
    assert "Fatura Billing" in pd.read_excel(source, nrows=0).columns


def test_rejects_two_files_for_same_role(request_files):
    project, folder = request_files
    source = next(folder.glob("*.csv"))
    (folder / "outro.csv").write_bytes(source.read_bytes())
    with pytest.raises(ValueError, match="Mais de um arquivo"):
        resolve_inputs(project, folder)


def test_rejects_missing_input(request_files):
    project, folder = request_files
    next(folder.glob("*.csv")).unlink()
    with pytest.raises(ValueError, match="Entradas ausentes: prefeitura"):
        resolve_inputs(project, folder)


def test_does_not_infer_role_from_filename(request_files):
    project, folder = request_files
    next(folder.glob("*.csv")).unlink()
    (folder / "prefeitura.csv").write_text("coluna_errada;outra\n1;2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="sem correspondência única"):
        resolve_inputs(project, folder)


def test_rejects_ambiguous_contract(request_files):
    project, folder = request_files
    project.required_files[2].required_columns = []
    with pytest.raises(ValueError, match="sem correspondência única"):
        resolve_inputs(project, folder)


def test_check_only_does_not_execute(request_files, monkeypatch, capsys):
    project, folder = request_files
    monkeypatch.setattr("core.run_automation.Orchestrator.get_project", lambda _: project)
    def forbidden(*args):
        pytest.fail("check-only must not execute the project")
    monkeypatch.setattr("core.run_automation.Orchestrator.run_files", forbidden)
    assert main(["--project", project.id, "--input-dir", str(folder), "--check-only"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "validated"


def test_dispatches_current_request_to_orchestrator(request_files, monkeypatch, capsys):
    project, folder = request_files
    captured = {}
    monkeypatch.setattr("core.run_automation.Orchestrator.get_project", lambda _: project)
    def run(project_id, files):
        captured.update(project_id=project_id, files=files)
        return RunProjectResult(status="success", mapped_files=list(files), outputs=project.outputs)
    monkeypatch.setattr("core.run_automation.Orchestrator.run_files", run)
    assert main(["--project", project.id, "--input-dir", str(folder)]) == 0
    assert captured["project_id"] == project.id
    assert all(Path(path).parent == folder for path in captured["files"].values())
    assert json.loads(capsys.readouterr().out)["outputs"] == project.outputs


def test_invalid_request_does_not_execute(request_files, monkeypatch, capsys):
    project, folder = request_files
    next(folder.glob("*.csv")).unlink()
    monkeypatch.setattr("core.run_automation.Orchestrator.get_project", lambda _: project)
    def forbidden(*args):
        pytest.fail("invalid inputs must not execute the project")
    monkeypatch.setattr("core.run_automation.Orchestrator.run_files", forbidden)
    assert main(["--project", project.id, "--input-dir", str(folder)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "failed"
