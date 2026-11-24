from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from core.models import Manifest
from core.orchestrator import Orchestrator
from core.upload_mapper import UploadMapper


class UploadedFile:
    def __init__(self, name: str, content: bytes):
        self.name = name
        self.content = content


def _workbook(invoice_number: str) -> bytes:
    buffer = BytesIO()
    pd.DataFrame({"Invoice Number": [invoice_number]}).to_excel(
        buffer,
        index=False,
    )
    return buffer.getvalue()


def test_upload_mapper_isolates_concurrent_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr("core.storage_provider.INPUTS_DIR", tmp_path / "inputs")
    project = Manifest.model_validate({
        "id": "antifraude_etl",
        "name": "Antifraude",
        "category": "financeiro",
        "description": "Teste",
        "project_path": str(tmp_path),
        "runtime": "external",
        "project_origin": "existing",
        "entrypoint": {"script": "main.py"},
        "required_files": [{
            "id": "base_antifraude",
            "display_name": "Base antifraude",
            "accepted_extensions": ["xlsx"],
            "required_columns": ["Invoice Number"],
            "cli_argument": "--input-file",
        }],
        "outputs": ["resultado.xlsx"],
    })

    first = UploadMapper.map_uploaded_files(
        project.id,
        [UploadedFile("base.xlsx", _workbook("INV-1"))],
        project,
    )["base_antifraude"]
    second = UploadMapper.map_uploaded_files(
        project.id,
        [UploadedFile("base.xlsx", _workbook("INV-2"))],
        project,
    )["base_antifraude"]

    first_path = Path(first["path"])
    second_path = Path(second["path"])
    assert first_path != second_path
    assert pd.read_excel(first_path)["Invoice Number"].tolist() == ["INV-1"]
    assert pd.read_excel(second_path)["Invoice Number"].tolist() == ["INV-2"]
    assert first["execution_scoped"] and second["execution_scoped"]
    assert not list((tmp_path / "inputs" / project.id).glob("temp_*"))


def test_run_project_removes_execution_upload_after_processing(tmp_path):
    project = Manifest.model_validate({
        "id": "antifraude_etl",
        "name": "Antifraude",
        "category": "financeiro",
        "description": "Teste",
        "project_path": str(tmp_path),
        "runtime": "external",
        "project_origin": "existing",
        "entrypoint": {"script": "main.py"},
        "required_files": [{
            "id": "base_antifraude",
            "display_name": "Base antifraude",
            "accepted_extensions": ["xlsx"],
            "required_columns": ["Invoice Number"],
            "cli_argument": "--input-file",
        }],
        "outputs": ["resultado.xlsx"],
    })
    staged = tmp_path / "staged.xlsx"
    staged.write_bytes(b"synthetic upload")
    mapped_files = {
        "base_antifraude": {
            "path": str(staged),
            "execution_scoped": True,
        },
    }

    with (
        patch.object(Orchestrator, "get_project", return_value=project),
        patch.object(
            Orchestrator,
            "build_project_files",
            return_value={"base_antifraude": str(staged)},
        ),
        patch("core.orchestrator.UploadMapper.map_uploaded_files", return_value=mapped_files),
        patch.object(Orchestrator, "run_files", return_value="completed"),
    ):
        result = Orchestrator.run_project(
            project.id,
            [UploadedFile("base.xlsx", b"synthetic upload")],
            execution_id="execution-1",
        )

    assert result == "completed"
    assert not staged.exists()
