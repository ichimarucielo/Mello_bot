from pathlib import Path
from typing import Any, Optional
import logging
from core.executor import Executor
from core.models import Manifest, RunProjectResult, ExecutionContext
from core.output_validator import OutputValidator
from core.registry import load_projects
from core.settings import BASE_DIR, INPUTS_DIR
from core.upload_mapper import UploadMapper
from core.exceptions import ProjectNotFoundError, FileProcessingError
from core.enums import ExecutionStatus
from core.execution_logger import ExecutionLogger
from core.file_manager import FileManager
from core.validator import Validator
from core.manifest_generator import ManifestGenerator
from core.project_scaffolder import ProjectScaffolder
from core.health_service import HealthService
from core.storage_provider import get_storage_provider
from datetime import datetime
from uuid import uuid4



logger = logging.getLogger(__name__)

class Orchestrator:

    @staticmethod
    def extract_columns(file_path: Path) -> list[str]:
        return ManifestGenerator.extract_columns(file_path)

    @staticmethod
    def suggest_manifest(file_name: str, columns: list[str]) -> dict[str, str]:
        return ManifestGenerator.suggest(file_name, columns)

    @staticmethod
    def build_manifest_data(**kwargs: Any) -> dict[str, Any]:
        return ManifestGenerator.build_manifest_data(**kwargs)

    @staticmethod
    def validate_manifest(data: dict[str, Any]) -> Manifest:
        return ManifestGenerator.validate(data)

    @staticmethod
    def validate_manifest_yaml(manifest_yaml: str) -> Manifest:
        return ManifestGenerator.validate_yaml(manifest_yaml)

    @staticmethod
    def manifest_to_yaml(manifest: Manifest) -> str:
        return ManifestGenerator.to_yaml(manifest)

    @staticmethod
    def save_manifest(manifest: Manifest) -> Path:
        return ManifestGenerator.save(manifest)

    @staticmethod
    def save_versioned_manifest(manifest: Manifest) -> Path:
        return ManifestGenerator.save_versioned(manifest)

    @staticmethod
    def list_manifest_versions(manifest_id: str) -> list[Path]:
        return ManifestGenerator.list_versions(manifest_id)

    @staticmethod
    def diagnose() -> dict[str, Any]:
        return HealthService.diagnose()

    @staticmethod
    def list_manifest_files() -> list[Path]:
        return ManifestGenerator.list_manifest_files()

    @staticmethod
    def read_manifest_yaml(manifest_path: Path) -> str:
        return ManifestGenerator.read_manifest_yaml(manifest_path)

    @staticmethod
    def create_project_structure(manifest: Manifest) -> Path:
        return ProjectScaffolder.create(manifest)

    @staticmethod
    def create_project(manifest: Manifest) -> tuple[Path, Path]:
        manifest_path = ManifestGenerator.save(manifest)
        project_path = ProjectScaffolder.create(manifest)
        return manifest_path, project_path

    @classmethod
    def delete_project(cls, project_id: str) -> Path:
        project = cls.get_project(project_id)
        project_path = (BASE_DIR / project.project_path).resolve() if project.project_origin == "existing" else ProjectScaffolder.delete(project)
        ManifestGenerator.delete(project)
        return project_path

    @staticmethod
    def list_projects() -> list[Manifest]:
        return list(load_projects().values())

    @staticmethod
    def get_project(project_id: str) -> Manifest:
        project = load_projects().get(project_id)
        if not project:
            raise ProjectNotFoundError(f"Projeto não encontrado: {project_id}")
        return project

    @staticmethod
    def build_project_files(project_id: str, project: Manifest) -> dict[str, str]:
        inputs_folder = INPUTS_DIR / project_id
        return {
            required_file.id: str(
                inputs_folder / f"{required_file.id}.{required_file.accepted_extensions[0]}"
            )
            for required_file in project.required_files
        }

    @staticmethod
    def get_project_output_root(project: Manifest) -> Path:
        output_folder = getattr(project, "output_folder", "data/output")
        return BASE_DIR / project.project_path / output_folder

    @staticmethod
    def get_project_output_folder(project: Manifest, execution: dict | None = None) -> Path:
        root = Orchestrator.get_project_output_root(project).resolve()
        if getattr(project, "result_protocol", None) != "python_return_paths_v1":
            return root
        if execution is None:
            from core.history_service import HistoryService
            execution = next((item for item in HistoryService.get_history(limit=None)
                              if item.get("project_id") == project.id and item.get("status") == "success"
                              and item.get("output_folder")), {})
        if not execution.get("output_folder"):
            return root / "__no_published_run__"
        folder = Path(execution["output_folder"]).resolve()
        folder.relative_to(root)
        if folder == root:
            raise ValueError("A execução precisa apontar para uma publicação exclusiva.")
        return folder

    @staticmethod
    def validate_uploaded_files(
        project_id: str,
        project: Manifest,
        uploaded_files: dict[str, Any],
    ) -> tuple[list[dict[str, Any]], bool]:

        validation_results = []
        all_valid = True

        for file_definition in project.required_files:
            file_id = file_definition.id
            uploaded_file = uploaded_files.get(file_id)

            if uploaded_file is None:
                all_valid = False
                continue

            saved_file = None
            try:
                file_name = getattr(
                    uploaded_file,
                    "name",
                    None,
                ) or getattr(
                    uploaded_file,
                    "filename",
                    None,
                )

                if file_name is None:
                    raise ValueError("Nome do arquivo não encontrado.")

                content = (
                    uploaded_file.getbuffer()
                    if hasattr(uploaded_file, "getbuffer")
                    else uploaded_file.file.read()
                )

                saved_file = FileManager.save_uploaded_file(
                    project_id=project_id,
                    file_id=f"{file_id}_{uuid4().hex}",
                    file_name=file_name,
                    content=content,
                )

                result = Validator.validate_file(
                    file_path=saved_file,
                    file_definition=file_definition,
                )
                validation_results.append(result)

                if not result["valid"]:
                    all_valid = False

            except FileProcessingError as e:
                logger.error(f"Erro ao processar arquivo {file_id}: {str(e)}")
                validation_results.append({
                    "file_id": file_id,
                    "display_name": file_definition.display_name,
                    "valid": False,
                    "score": 0,
                    "missing_columns": [],
                    "error": str(e),
                })
                all_valid = False

            except Exception as e:
                logger.error(f"Erro inesperado ao processar arquivo {file_id}: {str(e)}")
                validation_results.append({
                    "file_id": file_id,
                    "display_name": file_definition.display_name,
                    "valid": False,
                    "score": 0,
                    "missing_columns": [],
                    "error": f"Erro inesperado: {str(e)}",
                })
                all_valid = False

            finally:
                if saved_file is not None:
                    try:
                        saved_file.unlink(missing_ok=True)
                    except OSError:
                        logger.exception(
                            "Não foi possível remover o arquivo temporário de validação %s",
                            saved_file,
                        )

        return validation_results, all_valid

    @staticmethod
    def validate_outputs(project: Manifest, execution_id: str | None = None) -> dict[str, Any]:
        execution = None
        if execution_id is not None:
            from core.history_service import HistoryService
            execution = HistoryService.get_execution(execution_id) or {}
        return OutputValidator.validate(
            output_folder=Orchestrator.get_project_output_folder(project, execution),
            expected_outputs=project.outputs,
        )

    @classmethod
    def run_project(
        cls,
        project_id: str,
        uploaded_files: list[Any],
        execution_id: Optional[str] = None,
    ) -> RunProjectResult:
        project = cls.get_project(project_id)
        
        mapped_files = UploadMapper.map_uploaded_files(
            project_id=project_id,
            uploaded_files=uploaded_files,
            project=project,
        )

        try:
            project_files = cls.build_project_files(
                project_id=project_id,
                project=project,
            )
            if project.project_origin == "existing" or project.runtime == "declarative":
                missing = set(project_files) - set(mapped_files)
                if missing:
                    raise ValueError(f"Arquivos obrigatórios não enviados: {', '.join(sorted(missing))}")
                project_files = {key: item["path"] for key, item in mapped_files.items()}

            return cls.run_files(
                project_id,
                project_files,
                uploaded_files,
                list(mapped_files),
                execution_id,
            )
        finally:
            for item in mapped_files.values():
                if not item.get("execution_scoped"):
                    continue
                try:
                    Path(item["path"]).unlink(missing_ok=True)
                except OSError:
                    logger.exception(
                        "Não foi possível remover o upload temporário da execução %s",
                        project_id,
                    )

    @classmethod
    def run_files(cls, project_id, project_files, uploaded_files=(), mapped_files=None, execution_id=None):
        """One execution path for mapped uploads and previously stored inputs."""
        project = cls.get_project(project_id)
        execution_id = execution_id or ExecutionLogger.create_execution_id()

        context = ExecutionContext(
            execution_id=execution_id,
            project_id=project_id,
            started_at=datetime.now(),
            manifest=project,
            inputs=project_files,
            storage_provider=get_storage_provider().name,
            working_directory=str(
                (BASE_DIR / project.project_path).resolve()
            ),
        )

        execution_result = Executor.run(
            project_id=project_id,
            files=project_files,
        )

        execution_result.execution_id = execution_id
        execution_result.started_at = context.started_at
        execution_result.finished_at = datetime.now()
        execution_result.user = "Usuário Local"
        execution_result.uploaded_files = [
            getattr(uploaded_file, "name", "arquivo")
            for uploaded_file in uploaded_files
        ]

        output_result = OutputValidator.validate(
            output_folder=cls.get_project_output_folder(project, execution_result.model_dump(mode="json")),
            expected_outputs=project.outputs,
        )

        execution_result.outputs = [
            output["name"]
            for output in output_result["found"]
        ]

        if output_result.get("missing") and execution_result.status == ExecutionStatus.SUCCESS:
            execution_result.status = ExecutionStatus.FAILED
            execution_result.error_message = "Saídas obrigatórias não geradas: " + ", ".join(output_result["missing"])
        ExecutionLogger.save(execution_result)

        if execution_result.status == ExecutionStatus.FAILED:
            raw_error = execution_result.error_message or "Erro desconhecido na execução do ETL."
            if "merge on int64 and str" in raw_error:
                raw_error += "\n\n[DICA MELLO BOT]: Você está tentando cruzar dados com tipos diferentes (int e texto) na chave de merge. Normalize a coluna para string e remada formatação antes do merge usando astype(str)."
            logger.error(f"Execução falhou para projeto {project_id}: {raw_error}")
            raise RuntimeError(raw_error)

        return RunProjectResult(
            status=execution_result.status.value,
            mapped_files=list(mapped_files or project_files),
            outputs=[output["name"] for output in output_result["found"]],
            execution_id=execution_id,
            output_folder=execution_result.output_folder,
            publication_manifest=execution_result.publication_manifest,
        )
