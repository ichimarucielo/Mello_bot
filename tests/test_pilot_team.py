"""One worker and five distinct identities sharing one service."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import time

import pytest
from fastapi.testclient import TestClient

from api.pilot import LOCAL, create
from core.pilot_billing import Billing, INPUTS, OUTPUTS
from core.pilot_store import Store
from scripts.pilot_sample import generate


@pytest.mark.skipif(not os.getenv("QUARTETO_HOME"), reason="Needs external installation")
def test_five_individual_users(tmp_path):
    sample = tmp_path / "synthetic"
    generate(sample)
    store = Store(tmp_path / "state")
    engine = Billing(store, Path(os.environ["QUARTETO_HOME"]), Path(os.environ["QUARTETO_PYTHON"]),
                     sample / "mapping.csv")
    app = create(engine, LOCAL, "s"*40)
    with TestClient(app, base_url=LOCAL, follow_redirects=False) as client:
        def execute(i):
            user = f"demo{i}"
            headers = {"x-mello-proxy": "s"*40, "x-authenticated-user": user, "origin": LOCAL}
            files = {k: (n, (sample/n).read_bytes()) for k,n in INPUTS.items()}
            files["prefeitura"] = ("p.csv", files["prefeitura"][1].replace(b"100,00", f"{100+i},00".encode()))
            res = client.post("/jobs", files=files, headers=headers,
                              data={"month":"2026-06","basis":"competencia","project":"ia_quarteto"})
            url = res.headers["location"]
            jid = url.split("/")[-1]
            confirmed = False
            for _ in range(600):
                job = store.get(user, jid)
                assert not job["error"], job["error"]
                if job["state"] == "aguardando confirmação" and not confirmed:
                    assert client.post(url+"/confirm", headers=headers).status_code == 303
                    confirmed = True
                if job["state"] == "concluído":
                    assert job["result"]["metrics"][1][-1] == 100+i
                    for name in OUTPUTS:
                        assert client.get(url+"/files/"+name, headers=headers).status_code == 200
                    return jid
                time.sleep(.3)
            pytest.fail("Timeout")
        with ThreadPoolExecutor(5) as pool:
            assert len(set(pool.map(execute, range(5)))) == 5
