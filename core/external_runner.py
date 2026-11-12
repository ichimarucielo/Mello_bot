"""Opt-in bridge for existing Python CLIs whose main(argv) returns published paths."""
import argparse
import hashlib
import json
import runpy
import sys
from pathlib import Path


def run_returned_outputs(script, output_root, expected, arguments):
    script = Path(script).resolve(strict=True)
    root = Path(output_root).resolve()
    sys.path.insert(0, str(script.parent))
    namespace = runpy.run_path(str(script), run_name="_mello_external")
    main = namespace.get("main")
    if not callable(main):
        raise ValueError("O protocolo exige uma função main(argv).")
    paths = [Path(item).resolve(strict=True) for item in main(arguments)]
    if not paths or len({path.parent for path in paths}) != 1:
        raise ValueError("O projeto deve retornar arquivos de uma única publicação.")
    folder = paths[0].parent
    folder.relative_to(root)
    if folder == root or set(expected) != {path.name for path in paths}:
        raise ValueError("Saídas retornadas não correspondem ao contrato ou não têm pasta exclusiva.")
    publication = folder / "manifest.json"
    audit = json.loads(publication.read_text(encoding="utf-8"))
    if audit.get("status") != "generated" or audit.get("run_id") != folder.name:
        raise ValueError("Manifesto da publicação inválido.")
    for path in paths:
        if not path.is_file() or audit.get("outputs", {}).get(path.name, {}).get("sha256") != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(f"Saída divergente do manifesto: {path.name}")
    return {"status": "success", "outputs": [path.name for path in paths],
            "output_folder": str(folder), "publication_manifest": str(publication)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--expected", required=True, help="Lista JSON dos arquivos esperados")
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    arguments = args.arguments[1:] if args.arguments[:1] == ["--"] else args.arguments
    result = run_returned_outputs(args.script, args.output_root, json.loads(args.expected), arguments)
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
