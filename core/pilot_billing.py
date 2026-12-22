"""Only the approved manifest can enter this worker. No discovery of old publications."""
import hashlib
import json
import logging
import os
from pathlib import Path
import subprocess
from zipfile import ZipFile

from openpyxl import load_workbook

from core.manifest_loader import load_manifest

CONTRACT = load_manifest("ia_quarteto")
if CONTRACT.result_protocol != "python_return_paths_v1":
    raise RuntimeError("Protocolo incompatível")
OUTPUTS = CONTRACT.outputs
INPUTS = {f.id: f.id + "." + f.accepted_extensions[0] for f in CONTRACT.required_files}
RUNNER = Path(__file__).with_name("external_runner.py").resolve()
LIMIT = 40 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def screen(path):
    if not 0 < path.stat().st_size <= LIMIT:
        raise ValueError
    if path.suffix == ".xlsx":
        with ZipFile(path) as z:
            if (len(z.infolist()) > 4000 or sum(i.file_size for i in z.infolist()) > 300 * 1024**2
                    or "xl/workbook.xml" not in z.namelist()
                    or any(i.lower().endswith("vbaproject.bin") for i in z.namelist())):
                raise ValueError


def publication(folder, params):
    record = json.loads((folder / "manifest.json").read_bytes())
    rules = record["inputs_and_rules"]
    sources = {k.lower(): v["sha256"] for k, v in rules["sources"].items()}
    if (record["schema_version"] != 1 or record["run_id"] != folder.name
            or record["status"] != "generated" or record["business_approval"] != "pending"
            or set(record["outputs"]) != set(OUTPUTS) or sources != params["inputs"]
            or rules["competence"] != params["month"] or rules["date_basis"] != params["basis"]
            or rules["operational"]["account_mapping"]["sha256"] != params["mapping"]):
        raise ValueError("Publicação incompatível")
    hashes = {"manifest.json": sha(folder / "manifest.json")}
    for name in OUTPUTS:
        path = folder / name
        hashes[name] = sha(path)
        if hashes[name] != record["outputs"][name]["sha256"]:
            raise ValueError("Hash divergente")
        with ZipFile(path) as z:
            if z.testzip():
                raise ValueError("XLSX corrompido")
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            if set(book.sheetnames) != set(record["outputs"][name]["sheets"]):
                raise ValueError("Abas divergentes")
            if name == "Painel_Geral_Faturamento.xlsx":
                metrics = [[label, count, value] for group, label, count, value, *_ in
                           book["Insights"].values if group == "Conciliação"]
                if not metrics:
                    raise ValueError("Sem indicadores")
        finally:
            book.close()
    return {"folder": folder.name, "hashes": hashes, "metrics": metrics}


class Billing:
    def __init__(self, store, engine, python, mapping):
        self.store = store
        self.engine = engine.resolve(strict=True)
        self.script = self.engine / CONTRACT.entrypoint.script
        self.python = python.absolute()
        self.mapping = mapping.resolve(strict=True)
        if not self.script.is_file() or not self.python.is_file() or not self.mapping.is_file():
            raise RuntimeError("Confira o motor, o Python e o mapeamento.")

    def submit(self, owner, staging, month, basis):
        params = {"month": month, "basis": basis, "revision": CONTRACT.source_revision,
                  "mapping": sha(self.mapping),
                  "inputs": {k: sha(staging / name) for k, name in INPUTS.items()}}
        return self.store.submit(owner, digest(json.dumps(params, sort_keys=True).encode()), params, staging)

    def run(self, stop):
        while not stop.is_set():
            try:
                if self.tick():
                    continue
            except Exception as exc:
                logging.error("Fila indisponível (%s)", type(exc).__name__)
            stop.wait(0.7)

    def tick(self):
        job = self.store.claim()
        if not job:
            return False
        jid = job["id"]
        try:
            self.process(jid, json.loads(job["params"]), job["state"] == "recebido")
        except Exception as exc:
            self.store.finish(jid, "falhou", error=f"Processamento bloqueado ({type(exc).__name__}). Consulte o suporte com o ID.")
        return True

    def process(self, jid, params, validate):
        work = self.store.root / jid
        root = work / "publicacao"
        if params["revision"] != CONTRACT.source_revision or sha(self.mapping) != params["mapping"]:
            raise ValueError("Configuração alterada")
        args = [*CONTRACT.entrypoint.arguments, "--competencia", params["month"], "--criterio-data", params["basis"]]
        for source in CONTRACT.required_files:
            path = work / INPUTS[source.id]
            if sha(path) != params["inputs"][source.id]:
                raise ValueError("Entrada alterada")
            args.extend([source.cli_argument, str(path)])
        env = {**os.environ, "QUARTETO_MAPPING": str(self.mapping), "QUARTETO_PRIVATE": "1",
               "PYTHONUTF8": "1", "TMP": str(work), "TEMP": str(work)}
        env.pop("PYTHONPATH", None)
        env.pop("MELLO_PROXY_KEY", None)
        if validate:
            command = [self.python, self.script, *args, "--validar-json"]
        else:
            root.mkdir()
            command = [self.python, RUNNER, "--script", self.script, "--output-root", root,
                       "--expected", json.dumps(OUTPUTS), "--", *args, "--output-dir", root]
        proc = subprocess.run(command, cwd=self.engine, env=env, timeout=1800, encoding="utf-8",
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if validate and proc.returncode != 0:
            msg = json.loads(proc.stdout)["error"] if proc.stdout.strip() else "Confira o conteúdo e o formato dos documentos."
            self.store.finish(jid, "inválido", error=msg.replace(str(work), "").split("; amostra:")[0])
            return
        proc.check_returncode()
        data = json.loads(proc.stdout)
        if validate:
            self.store.finish(jid, "aguardando confirmação", controls=json.dumps(data["controls"]))
        else:
            self.store.finish(jid, "verificando")
            folder = Path(data["output_folder"]).resolve(strict=True)
            if folder.parent != root.resolve():
                raise ValueError("Destino inesperado")
            result = publication(folder, params)
            self.store.finish(jid, "concluído", result=json.dumps(result))
