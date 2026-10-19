"""Run a registered automation with the files of one external request folder."""

import argparse
import json
from pathlib import Path

from core.column_normalizer import normalize_column
from core.orchestrator import Orchestrator
from core.validator import Validator


def resolve_inputs(project, input_dir):
    folder = Path(input_dir).resolve(strict=True)

    if not folder.is_dir():
        raise ValueError(
            "A entrada precisa ser uma pasta de arquivos da solicitação."
        )

    mapped = {}
    definitions = project.required_files

    for path in sorted(folder.iterdir()):

        if not path.is_file():
            raise ValueError(
                f"A pasta da solicitação contém uma subpasta: {path.name}"
            )

        if path.is_symlink() or not path.resolve().is_relative_to(folder):
            raise ValueError(
                f"Entrada fora da pasta da solicitação: {path.name}"
            )

        extension = path.suffix.lower().lstrip(".")

        candidates = [
            item
            for item in definitions
            if extension in item.accepted_extensions
        ]

        if not candidates:
            raise ValueError(
                f"Formato não declarado no projeto: {path.name}"
            )

        columns = {
            normalize_column(name)
            for name in Validator.get_columns(path)
        }

        candidates = [
            item
            for item in candidates
            if {
                normalize_column(name)
                for name in [
                    *item.required_columns,
                    *item.critical_columns
                ]
            } <= columns
        ]

        if len(candidates) != 1:
            raise ValueError(
                f"Arquivo sem correspondência única pelas colunas: {path.name}"
            )

        definition = candidates[0]

        if definition.id in mapped:
            raise ValueError(
                f"Mais de um arquivo para a entrada {definition.id}."
            )

        mapped[definition.id] = str(path.resolve())

    missing = {
        item.id
        for item in definitions
    } - mapped.keys()

    if missing:
        raise ValueError(
            "Entradas ausentes: " + ", ".join(sorted(missing))
        )

    return mapped


def save_execution_result(
    input_dir: str,
    payload: dict
) -> None:

    result_file = (
        Path(input_dir)
        / "execution_result.json"
    )

    result_file.write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def main(argv=None):

    parser = argparse.ArgumentParser(
        description="Executar automação com os anexos de uma solicitação"
    )

    parser.add_argument(
        "--project",
        required=True
    )

    parser.add_argument(
        "--input-dir",
        required=True
    )

    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Conferir entradas sem executar o projeto"
    )

    args = parser.parse_args(argv)

    try:

        project = Orchestrator.get_project(
            args.project
        )

        files = resolve_inputs(
            project,
            args.input_dir
        )

        if args.check_only:

            payload = {
                "status": "validated",
                "project_id": project.id,
                "files": files
            }

        else:

            result = Orchestrator.run_files(
                project.id,
                files
            )

            payload = {
                **result.model_dump(mode="json"),
                "project_id": project.id,
                "files": files,
                "output_folder": str(
                    Orchestrator.get_project_output_folder(
                        project
                    )
                )
            }

        save_execution_result(
            args.input_dir,
            payload
        )

        print(
            json.dumps(
                payload,
                ensure_ascii=False
            )
        )

        return 0

    except Exception as error:

        payload = {
            "status": "failed",
            "error": str(error)
        }

        try:
            save_execution_result(
                args.input_dir,
                payload
            )
        except Exception:
            pass

        print(
            json.dumps(
                payload,
                ensure_ascii=False
            )
        )

        return 1


if __name__ == "__main__":
    raise SystemExit(main())