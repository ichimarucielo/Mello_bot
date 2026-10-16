"""Manifest-driven runtime, shared by CLI, generated entrypoints and Executor."""

import argparse
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pandas as pd
import yaml

from core.models import Manifest
from core.pipeline_contract import validate_contract
from core.pipeline_operations import OPERATIONS, require_columns, references
from core.execution_lock import project_lease

logger = logging.getLogger(__name__)


class PipelineEngine:
    @staticmethod
    def read_input(path: Path, definition):
        extension = path.suffix.lower().lstrip(".")
        if extension not in definition.accepted_extensions:
            raise ValueError(f"Entrada {definition.id}: extensão não permitida: {extension}")
        options = definition.read_options
        if extension == "csv":
            frame = pd.read_csv(
                path, sep=options.get("sep", ";"),
                encoding=options.get("encoding", "utf-8-sig"),
                decimal=options.get("decimal", "."), dtype=definition.dtypes or None,
                thousands=options.get("thousands"),
            )
        elif extension in {"xlsx", "xls"}:
            frame = pd.read_excel(path, sheet_name=options.get("sheet_name", 0), decimal=options.get("decimal", "."), thousands=options.get("thousands"), dtype=definition.dtypes or None)
        else:
            raise ValueError(f"Formato não suportado: {extension}")
        require_columns(frame, set(definition.required_columns) | set(definition.critical_columns) | set(definition.dtypes))
        return frame

    def run(self, manifest: Manifest, files: dict[str, str], project_path: Path):
        with project_lease(project_path):
            return self._run(manifest, files, project_path)

    def _run(self, manifest: Manifest, files: dict[str, str], project_path: Path):
        if manifest.runtime != "declarative":
            raise ValueError("PipelineEngine requer runtime declarative.")
        validate_contract(manifest)
        started_run = perf_counter()
        datasets = {}
        for definition in manifest.required_files:
            if definition.id not in files:
                raise ValueError(f"Entrada obrigatória não enviada: {definition.id}")
            datasets[definition.id] = self.read_input(Path(files[definition.id]), definition)
        read_seconds = perf_counter() - started_run
        exports = []
        export_options = {}
        metrics = []
        # Reference counts release intermediate frames after their last consumer.
        uses = {}
        for step in manifest.pipeline.operations:
            for reference in references(step):
                if reference:
                    uses[reference] = uses.get(reference, 0) + 1
        for number, step in enumerate(manifest.pipeline.operations, start=1):
            started = perf_counter()
            frame = datasets[step.source]
            try:
                result = OPERATIONS[step.operation].execute(frame, step.parameters, datasets)
                if step.operation == "export":
                    export_options[step.parameters["file"]] = step.parameters
                    sheets = step.parameters.get("sheets")
                    exports.append((step.parameters["file"], {name: datasets[source] for name, source in sheets.items()} if sheets else result))
                else:
                    if result.columns.duplicated().any():
                        raise ValueError("Operação produziu colunas duplicadas.")
                    datasets[step.target] = result
            except Exception as error:
                raise ValueError(f"Etapa {number} ({step.operation}, source={step.source}): {error}") from error
            metric = {"step": number, "operation": step.operation, "source": step.source,
                      "target": step.target, "rows_in": len(frame), "rows_out": len(result),
                      "duration_seconds": round(perf_counter() - started, 6)}
            metrics.append(metric)
            logger.info("pipeline_step %s", json.dumps(metric))
            for reference in references(step):
                if reference:
                    uses[reference] -= 1
                    if uses[reference] == 0:
                        datasets.pop(reference, None)
            if step.target and uses.get(step.target, 0) == 0:
                datasets.pop(step.target, None)
        output_folder = (Path(project_path) / getattr(manifest, "output_folder", "data/output")).resolve()
        output_folder.relative_to(Path(project_path).resolve())
        output_folder.mkdir(parents=True, exist_ok=True)
        started_export = perf_counter()
        # Stage every file before publishing: transformation/write failures leave prior outputs intact.
        with TemporaryDirectory(prefix=".pipeline-", dir=output_folder) as temporary:
            for name, frame in exports:
                destination = Path(temporary) / name
                if destination.suffix.lower() == ".csv":
                    frame.to_csv(destination, sep=";", encoding="utf-8-sig", index=False)
                else:
                    if isinstance(frame, dict) or export_options[name].get("autosize"):
                        if not isinstance(frame, dict):
                            frame = {"Sheet1": frame}
                        with pd.ExcelWriter(destination, engine="openpyxl") as writer:
                            for sheet, sheet_frame in frame.items():
                                sheet_frame.to_excel(writer, sheet_name=sheet, index=False)
                            if export_options[name].get("autosize"):
                                for sheet in writer.book.worksheets:
                                    for column in sheet.columns:
                                        width = max(len(str(cell.value)) for cell in column) + 2
                                        sheet.column_dimensions[column[0].column_letter].width = min(width, 50)
                    else:
                        frame.to_excel(destination, index=False)
            for name, _ in exports:
                (Path(temporary) / name).replace(output_folder / name)
        return {"outputs": [name for name, _ in exports], "steps": metrics,
                "timing": {"read_seconds": round(read_seconds, 6),
                           "export_seconds": round(perf_counter() - started_export, 6),
                           "total_seconds": round(perf_counter() - started_run, 6)}}


def run_manifest_cli(manifest_path=None):
    parser = argparse.ArgumentParser(description="MELLO BOT — motor declarativo")
    parser.add_argument("--manifest", default=manifest_path, required=manifest_path is None)
    known, _ = parser.parse_known_args()
    path = Path(known.manifest).resolve()
    manifest = Manifest.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    for definition in manifest.required_files:
        parser.add_argument(definition.cli_argument or f"--{definition.id.replace('_', '-')}", dest=definition.id, required=True)
    arguments = parser.parse_args()
    files = {definition.id: str(Path(getattr(arguments, definition.id)).resolve()) for definition in manifest.required_files}
    result = PipelineEngine().run(manifest, files, Path.cwd())
    print(json.dumps({"status": "success", **result}))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_manifest_cli()
