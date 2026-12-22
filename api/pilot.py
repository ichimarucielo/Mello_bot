"""Minimal browser surface. Never mount api.app or the administrative UI here."""
import json
import os
import re
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import compare_digest
from threading import Event, Thread
from urllib.parse import urlsplit
from zipfile import BadZipFile

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.templating import Jinja2Templates

from core.pilot_billing import Billing, INPUTS, LIMIT, OUTPUTS, digest, screen
from core.pilot_store import Store

TEMPLATES = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "frontend" / "pilot")
LOCAL = "http://127.0.0.1:8765"


def create(billing, origin, secret, *, worker=True):
    store = billing.store
    if (not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?", origin) and origin != LOCAL
            or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", secret)):
        raise RuntimeError("Origem ou chave do proxy inválida")

    @asynccontextmanager
    async def lifetime(app):
        with store.exclusive():
            stop = Event()
            thread = Thread(target=billing.run, args=(stop,), daemon=True)
            if worker:
                thread.start()
            try:
                yield
            finally:
                stop.set()
                if worker:
                    await run_in_threadpool(thread.join)

    app = FastAPI(lifespan=lifetime, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def protect(req, call_next):
        user = req.headers.get("x-authenticated-user", "")
        key = req.headers.get("x-mello-proxy", "")
        if (req.client is None or req.client.host not in {"127.0.0.1", "testclient"}
                or req.headers.get("host") != urlsplit(origin).netloc
                or not compare_digest(key.encode(), secret.encode())
                or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", user)):
            return Response(status_code=403)
        if req.method == "POST":
            if req.headers.get("origin") != origin:
                return Response(status_code=403)
            length = req.headers.get("content-length", "")
            if not re.fullmatch(r"\d{1,10}", length) or int(length) > 3 * LIMIT + 65536:
                return Response(status_code=413)
        req.state.user = user
        response = await call_next(req)
        response.headers.update({"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                                 "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'",
                                 "Referrer-Policy": "no-referrer"})
        return response

    @app.exception_handler(KeyError)
    async def hidden(req, exc):
        return Response(status_code=404)

    def page(req, job=None, error=None):
        user = req.state.user
        return TEMPLATES.TemplateResponse(request=req, name="home.html", status_code=422 if error else 200,
                                          context=dict(user=user, history=store.history(user), job=job,
                                                       error=error, files=INPUTS))

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return page(request)

    @app.get("/jobs/{jid}", response_class=HTMLResponse)
    def status(request: Request, jid: str):
        return page(request, store.get(request.state.user, jid))

    def stage(req, form):
        month, basis = form.get("month"), form.get("basis")
        if (not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(month))
                or basis not in ("competencia", "emissao") or form.get("project") != "ia_quarteto"):
            return page(req, error="Informe a automação, o mês e o critério de data.")
        folder = Path(tempfile.mkdtemp(dir=store.root, prefix="upload-"))
        try:
            for key, name in INPUTS.items():
                upload = form.get(key)
                if not getattr(upload, "filename", "") or Path(upload.filename).suffix.lower() != Path(name).suffix:
                    return page(req, error=f"Envie {key.upper()} em {Path(name).suffix}.")
                path = folder / name
                with path.open("wb") as dest:
                    shutil.copyfileobj(upload.file, dest)
                try:
                    screen(path)
                except (BadZipFile, ValueError):
                    return page(req, error=f"Confira formato, conteúdo e tamanho de {key.upper()}.")
            jid = billing.submit(req.state.user, folder, month, basis)
            return RedirectResponse(f"/jobs/{jid}", 303)
        finally:
            if folder.exists():
                shutil.rmtree(folder)

    @app.post("/jobs")
    async def submit(request: Request):
        async with request.form(max_files=3, max_fields=3, max_part_size=1024) as form:
            return await run_in_threadpool(stage, request, form)

    @app.post("/jobs/{jid}/confirm")
    def confirm(request: Request, jid: str):
        store.confirm(request.state.user, jid)
        return RedirectResponse(f"/jobs/{jid}", 303)

    @app.get("/jobs/{jid}/files/{name}")
    def download(request: Request, jid: str, name: str):
        job = store.get(request.state.user, jid)
        if name not in [*OUTPUTS, "manifest.json"] or job["state"] != "concluído":
            raise HTTPException(404)
        result = job["result"]
        path = store.root / jid / "publicacao" / result["folder"] / name
        if not path.is_file() or digest(data := path.read_bytes()) != result["hashes"][name]:
            with store.tx() as db:
                store.log(db, jid, "integridade rejeitada " + name)
            raise HTTPException(409, "Integridade comprometida. Acione o suporte.")
        with store.tx() as db:
            store.log(db, jid, "download " + name)
        return Response(data, media_type="application/octet-stream",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    return app


def factory():
    root = Path(os.environ["MELLO_STATE"]).resolve()
    engine = Path(os.environ["QUARTETO_HOME"]).resolve()
    billing = Billing(Store(root), engine, engine / ".venv/Scripts/python.exe", Path(os.environ["QUARTETO_MAPPING"]))
    return create(billing, os.environ["MELLO_ORIGIN"], os.environ["MELLO_PROXY_KEY"])
