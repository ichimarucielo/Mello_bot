"""Loopback-only demo. Temporary Basic password and a separate synthetic store."""
import base64
from pathlib import Path
import secrets
import sys

import uvicorn
from starlette.responses import Response

from api.pilot import create, LOCAL
from core.pilot_billing import Billing
from core.pilot_store import Store
from scripts.pilot_sample import generate


def demo(folder, engine, password):
    sample = folder / "sample"
    folder.mkdir(exist_ok=True, parents=True)
    if not sample.exists():
        generate(sample)
    key = secrets.token_urlsafe(36)
    billing = Billing(Store(folder / "state"), engine, engine / ".venv/Scripts/python.exe", sample / "mapping.csv")
    app = create(billing, LOCAL, key)
    auth = b"Basic " + base64.b64encode(("demo:" + password).encode())

    async def local(scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            if not secrets.compare_digest(headers.get(b"authorization", b""), auth):
                return await Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Demo"'})(scope, receive, send)
            headers[b"x-authenticated-user"] = b"demo"
            headers[b"x-mello-proxy"] = key.encode()
            scope = {**scope, "headers": list(headers.items())}
        await app(scope, receive, send)
    return local


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    engine = Path(sys.argv[2]).resolve()
    password = secrets.token_urlsafe(18)
    app = demo(root, engine, password)
    print("Somente dados sintéticos. Use competência 2026-06.", root / "sample")
    print(LOCAL, "usuário demo / senha temporária", password)
    uvicorn.run(app, host="127.0.0.1", port=8765, proxy_headers=False, access_log=False)
