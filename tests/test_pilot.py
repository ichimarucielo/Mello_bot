from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
from zipfile import BadZipFile

from fastapi.testclient import TestClient
from openpyxl import load_workbook
import pytest

from api.pilot import create, LOCAL
from core.pilot_billing import Billing, INPUTS, OUTPUTS, screen
from core.pilot_store import Store
from scripts.pilot_sample import generate


def headers(user="ana"):
    return {"x-mello-proxy": "x"*40, "x-authenticated-user": user, "origin": LOCAL}


def client_for(billing):
    return TestClient(create(billing, LOCAL, "x"*40, worker=False), base_url=LOCAL, follow_redirects=False)


def test_recovery_queue_and_single_worker(tmp_path):
    store = Store(tmp_path)
    with store.exclusive():
        with pytest.raises(OSError), Store(tmp_path).exclusive():
            pass
        def send(_):
            return store.submit("ana", "same", {}, Path(tempfile.mkdtemp(dir=tmp_path)))
        with ThreadPoolExecutor(5) as pool:
            jobs = list(pool.map(send, range(5)))
        assert len(set(jobs)) == 1
        assert store.claim()["id"] == jobs[0]
        other = store.submit("bob", "same", {}, Path(tempfile.mkdtemp(dir=tmp_path)))
    with Store(tmp_path).exclusive():
        assert store.get("ana", jobs[0])["state"] == "interrompido"
        assert store.claim()["id"] == other
        assert store.claim() is None


def test_invalid_excel(tmp_path):
    path = tmp_path / "sample.xlsx"
    path.write_bytes(b"invalid")
    with pytest.raises(BadZipFile):
        screen(path)


def cells(path):
    workbook = load_workbook(path, read_only=True)
    try:
        return {sheet.title: list(sheet.values) for sheet in workbook}
    finally:
        workbook.close()


def test_real_engine_via_browser_routes(tmp_path):
    if not os.getenv("QUARTETO_HOME"):
        pytest.skip("Integration requires QUARTETO_HOME and QUARTETO_PYTHON")
    engine = Path(os.environ["QUARTETO_HOME"])
    python = Path(os.environ["QUARTETO_PYTHON"])
    store = Store(tmp_path / "private")
    sample = tmp_path / "sample"
    generate(sample)
    billing = Billing(store, engine, python, sample / "mapping.csv")
    data = {"month": "2026-06", "basis": "competencia", "project": "ia_quarteto"}
    files = {key: (name, (sample/name).read_bytes()) for key, name in INPUTS.items()}
    with client_for(billing) as client:
        assert client.get("/").status_code == 403
        assert client.get("/", headers={"x-authenticated-user": "ana"}).status_code == 403
        assert client.get("/", headers=headers()).status_code == 200
        assert client.post("/jobs", headers={**headers(), "origin": "https://invalid"}).status_code == 403
        assert client.post("/jobs", headers=headers(), data=data, files={"fs10n": files["fs10n"]}).status_code == 422
        invalid = {**files, "prefeitura": ("a.csv", b"wrong;format\n1;2\n")}
        bad = client.post("/jobs", headers=headers(), data=data, files=invalid).headers["location"]
        assert billing.tick()
        assert "colunas obrigatórias" in client.get(bad, headers=headers()).text
        def post(user):
            return client.post("/jobs", headers=headers(user), files=files, data=data).headers["location"]
        with ThreadPoolExecutor(5) as pool:
            urls = list(pool.map(post, ["ana", "bob", "ana", "bob", "ana"]))
        a, b = urls[:2]
        assert a != b and urls == [a,b,a,b,a]
        for _ in range(2):
            assert billing.tick()
        for user, url in zip(("ana","bob"), (a,b)):
            response = client.get(url, headers=headers(user))
            assert "Confirmar parâmetros" in response.text, response.text[-1600:]
            for _ in range(2):
                assert client.post(url+"/confirm", headers=headers(user)).status_code == 303
        assert client.post(a+"/confirm", headers=headers("bob")).status_code == 404
        assert client.get(a, headers=headers("bob")).status_code == 404
        assert a not in client.get("/", headers=headers("bob")).text
        jid = a.split("/")[-1]
        other = b.split("/")[-1]
        (store.root/other/"prefeitura.csv").write_bytes(b"changed")
        assert billing.tick() and billing.tick() and not billing.tick()
        assert store.get("bob", other)["state"] == "falhou"
        assert client.get(b+"/files/"+OUTPUTS[0], headers=headers("bob")).status_code == 404
        job = store.get("ana", jid)
        assert job["state"] == "concluído", job["error"]
        assert "R$ -10,00" in client.get(a, headers=headers()).text
        values = [val for label, count, val in job["result"]["metrics"]]
        assert values[:5] == [110,100,95,-10,5]
        folder = store.root/jid/"publicacao"/job["result"]["folder"]
        direct = tmp_path/"direct"
        cmd = [python, engine/"main.py", "--output-dir", direct, "--layout", "dados",
               "--competencia", "2026-06", "--criterio-data", "competencia"]
        for key, name in INPUTS.items():
            cmd.extend(["--"+key, sample/name])
        subprocess.run(cmd, cwd=engine, check=True, env={**os.environ, "QUARTETO_PRIVATE":"1",
                       "QUARTETO_MAPPING":str(sample/"mapping.csv")}, timeout=120)
        [publication] = direct.iterdir()
        for name in OUTPUTS:
            assert cells(publication/name) == cells(folder/name)
        for name in [*OUTPUTS, "manifest.json"]:
            assert client.get(a+"/files/"+name, headers=headers("bob")).status_code == 404
            assert client.get(a+"/files/"+name, headers=headers()).content == (folder/name).read_bytes()
            (folder/name).write_bytes(b"corrupt")
            assert client.get(a+"/files/"+name, headers=headers()).status_code == 409
