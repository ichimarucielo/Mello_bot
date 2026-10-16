from pathlib import Path

import yaml

from core.models import Manifest


class TemplateEngine:

    @classmethod
    def render_pattern_main(cls, manifest: Manifest, pattern: str = "generic") -> str:
        if manifest.runtime == "declarative":
            return cls.render_declarative_main(manifest)
        runtime_root = str(Path(__file__).resolve().parents[1])
        data = manifest.model_dump(mode="json")
        return f'''import sys
sys.path.insert(0, {runtime_root!r})
from core.pattern_runtime import run_pattern_cli

if __name__ == "__main__":
    run_pattern_cli({data!r}, {pattern!r})
'''

    @staticmethod
    def render_manifest(manifest: Manifest) -> str:
        return yaml.safe_dump(
            manifest.model_dump(mode="json"),
            allow_unicode=True,
            sort_keys=False,
        )

    @staticmethod
    def render_main(manifest: Manifest) -> str:
        return TemplateEngine.render_pattern_main(manifest, "generic")

    @staticmethod
    def render_declarative_main(manifest: Manifest) -> str:
        """Thin launcher: transformation code stays in the installed MELLO runtime."""
        runtime_root = str(Path(__file__).resolve().parents[1])
        return f'''from pathlib import Path
import sys

sys.path.insert(0, {runtime_root!r})
from core.pipeline_engine import run_manifest_cli

if __name__ == "__main__":
    run_manifest_cli(str(Path.cwd() / "manifest.yaml"))
'''

    @staticmethod
    def render_readme(manifest: Manifest) -> str:
        inputs = "\n".join(f"- `{item.id}`: {item.display_name} ({', '.join(item.accepted_extensions)})" for item in manifest.required_files)
        outputs = "\n".join(f"- `{name}`" for name in manifest.outputs)
        runtime = "motor declarativo V3" if manifest.runtime == "declarative" else "adaptador de padrões para o motor V3"
        return f"""# {manifest.name}

{manifest.description}

## Entradas

{inputs}

## Saídas

{outputs}

## Execução

```bash
python {manifest.entrypoint.script} --help
```

Esta rotina utiliza o {runtime}. O entrypoint apenas chama o runtime
MELLO BOT; mantenha as regras no contrato ou nas operações compartilhadas.
A plataforma utiliza o contrato publicado em `manifests/`. Mantenha-o
sincronizado com `manifest.yaml` ao editar manualmente.

Padrões legados de antifraude e validação exigem `--rules` com regras JSON
explícitas. Para publicar uma rotina nova, prefira um contrato V3 revisado.

Valide chaves, duplicidades, valores e saídas com arquivos reais antes de uso.
A geração dos arquivos não representa aceite de negócio.
"""
