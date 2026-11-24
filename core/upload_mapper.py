from pathlib import Path
from uuid import uuid4

from core.file_manager import FileManager
from core.identifier import Identifier
from core.validator import Validator
from core.column_normalizer import normalize_column


class UploadMapper:

    @classmethod
    def map_uploaded_files(
        cls,
        project_id: str,
        uploaded_files: list,
        project=None,
    ) -> dict:

        mapped_files = {}
        upload_token = uuid4().hex

        for index, uploaded_file in enumerate(uploaded_files):

            file_name = getattr(
                uploaded_file,
                "name",
                None,
            )

            if file_name is None:

                file_name = getattr(
                    uploaded_file,
                    "filename",
                    None,
                )

            if file_name is None:

                raise ValueError(
                    "Nome do arquivo não encontrado."
                )

            if hasattr(uploaded_file, "content"):
                content = uploaded_file.content
            elif hasattr(
                uploaded_file,
                "getbuffer",
            ):

                content = (
                    uploaded_file
                    .getbuffer()
                )

            else:

                content = (
                    uploaded_file
                    .file
                    .read()
                )

            temp_path = (
                FileManager.save_uploaded_file(
                    project_id=project_id,
                    file_id=f"temp_{upload_token}_{index}",
                    file_name=file_name,
                    content=content,
                )
            )

            try:
                if project is not None and (project.project_origin == "existing" or project.runtime == "declarative"):
                    candidates = [item for item in project.required_files
                                  if Path(file_name).suffix.lower().lstrip(".") in item.accepted_extensions
                                  and {normalize_column(name) for name in item.required_columns} <=
                                  {normalize_column(name) for name in Validator.get_columns(temp_path, item)}]
                    named = [item for item in candidates if Path(file_name).stem.lower() == item.id.lower()]
                    candidates = named or candidates
                    if len(candidates) != 1:
                        raise ValueError("Arquivo não corresponde a uma entrada única deste projeto. Revise colunas ou use o ID da entrada como nome do arquivo.")
                    selected = candidates[0]
                    identification = {"best_match": {"project_id": project_id, "file_id": selected.id, "confidence": 100}, "candidates": []}
                else:
                    identification = Identifier.identify(temp_path)
            finally:
                temp_path.unlink(missing_ok=True)

            best_match = (
                identification[
                    "best_match"
                ]
            )

            if not best_match:
                continue

            file_id = (
                best_match[
                    "file_id"
                ]
            )
            if project is not None and project.project_origin == "existing" and file_id in mapped_files:
                raise ValueError(f"Mais de um arquivo enviado para a entrada {file_id}.")

            saved_path = FileManager.save_uploaded_file(
                project_id=project_id,
                file_id=f"{upload_token}_{file_id}",
                file_name=file_name,
                content=content,
            )

            mapped_files[
                file_id
            ] = {
                "file_name": file_name,
                "identification": identification,
                "path": str(saved_path),
                "execution_scoped": True,
            }

        return mapped_files
