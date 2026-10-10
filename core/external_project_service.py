"""Register existing Python CLI projects without generating or changing their code."""
import ast
import hashlib
import re
import sys
from pathlib import Path, PureWindowsPath

from core.manifest_generator import ManifestGenerator
from core.settings import BASE_DIR, MANIFESTS_DIR


class ExternalProjectService:
    @staticmethod
    def inspect(data):
        manifest = ManifestGenerator.validate(data)
        if manifest.runtime != "external":
            raise ValueError("Projetos existentes devem usar runtime external.")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", manifest.id) or not manifest.name.strip():
            raise ValueError("Preencha nome e ID; ID aceita letras minúsculas, números e underscore.")
        project = (BASE_DIR / manifest.project_path).resolve()
        if not project.is_dir():
            raise ValueError("A pasta do projeto precisa existir no computador que executa o MELLO.")
        script_name = manifest.entrypoint.script
        if Path(script_name).is_absolute() or PureWindowsPath(script_name).is_absolute():
            raise ValueError("O entrypoint deve ser relativo à pasta do projeto.")
        script = (project / script_name).resolve()
        try:
            script.relative_to(project)
        except ValueError as error:
            raise ValueError("O entrypoint precisa estar dentro do projeto.") from error
        if not script.is_file() or script.suffix.lower() != ".py":
            raise ValueError("O MVP registra entrypoints Python .py existentes.")
        try:
            import tokenize
            with tokenize.open(script) as stream:
                ast.parse(stream.read(), filename=str(script))
        except (SyntaxError, UnicodeError) as error:
            raise ValueError(f"Entrypoint Python inválido: {error}") from error
        if any(not item or "\x00" in item for item in manifest.entrypoint.arguments):
            raise ValueError("Argumentos fixos devem ser textos não vazios.")
        ids = [item.id for item in manifest.required_files]
        arguments = [item.cli_argument for item in manifest.required_files]
        if len(ids) != len(set(ids)) or len(arguments) != len(set(arguments)):
            raise ValueError("Entradas e argumentos CLI devem ser únicos.")
        for item in manifest.required_files:
            if not re.fullmatch(r"[a-z][a-z0-9_]*", item.id) or not item.cli_argument or not re.fullmatch(r"--[a-z][a-z0-9-]*", item.cli_argument) or item.cli_argument == "--help":
                raise ValueError("Cada entrada precisa de ID e argumento CLI, por exemplo --billing.")
            if not item.accepted_extensions or set(item.accepted_extensions) - {"csv", "xlsx"}:
                raise ValueError("Entradas do MVP aceitam csv e xlsx.")
        if not manifest.outputs or len(manifest.outputs) != len(set(manifest.outputs)):
            raise ValueError("Declare arquivos de saída únicos.")
        for name in manifest.outputs:
            if not name or Path(name).name != name or PureWindowsPath(name).name != name or PureWindowsPath(name).is_reserved() or any(char in name for char in ':<>"|?*'):
                raise ValueError("Saídas devem ser nomes de arquivos, sem caminhos ou caracteres reservados.")
        folder_name = getattr(manifest, "output_folder", "data/output")
        if not isinstance(folder_name, str) or not folder_name or Path(folder_name).is_absolute() or PureWindowsPath(folder_name).is_absolute():
            raise ValueError("output_folder deve ser relativo ao projeto.")
        output = (project / folder_name).resolve()
        try:
            output.relative_to(project)
        except ValueError as error:
            raise ValueError("output_folder precisa estar dentro do projeto.") from error
        for name in manifest.outputs:
            try:
                (output / name).resolve().relative_to(project)
            except ValueError as error:
                raise ValueError("Uma saída aponta para fora do projeto.") from error
        interpreter = Path(manifest.python_executable).resolve() if manifest.python_executable else Path(sys.executable)
        if not interpreter.is_file() or not re.fullmatch(r"python(?:\d+(?:\.\d+)*)?(?:\.exe)?", interpreter.name, re.IGNORECASE):
            raise ValueError("python_executable precisa apontar para um executável Python existente.")
        manifest.project_path = str(project)
        manifest.project_origin = "existing"
        if manifest.python_executable:
            manifest.python_executable = str(interpreter)
        return {"manifest_data": manifest.model_dump(mode="json"), "project_path": str(project),
                "entrypoint_path": str(script), "entrypoint_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
                "python_executable": str(interpreter), "output_folder": str(output),
                "dependency_files": [name for name in ["requirements.txt", "pyproject.toml", "Pipfile"] if (project / name).is_file()],
                "checks": ["Pasta e script encontrados", "Sintaxe Python válida", "Contrato de entradas e saídas validado"],
                "limitations": ["O script não foi executado nem importado nesta inspeção.", "Dependências e compatibilidade dos argumentos precisam estar preparadas pelo responsável pelo projeto."]}

    @staticmethod
    def register(data):
        inspection = ExternalProjectService.inspect(data)
        manifest = ManifestGenerator.validate(inspection["manifest_data"])
        MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)
        path = MANIFESTS_DIR / f"{manifest.id}.yaml"
        # Exclusive creation also prevents two registrations from overwriting one another.
        with path.open("x", encoding="utf-8") as stream:
            stream.write(ManifestGenerator.to_yaml(manifest))
        return {"status": "registered", "project_id": manifest.id, "manifest_path": str(path), **inspection}
