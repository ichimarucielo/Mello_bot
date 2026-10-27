import logging
import json
import os
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import streamlit as st
import streamlit.components.v1 as components



# =============================================================================
# IMPORTS
# =============================================================================

from core.history_service import HistoryService
from core.orchestrator import Orchestrator
from core.automation_request_service import AutomationRequestService


logger = logging.getLogger(__name__)

AI_API_URL = os.getenv("MELLO_BOT_API_URL", "http://localhost:8000")

def validate_uploaded_files(
    project_id: str,
    project: object,
    uploaded_files: dict,
) -> tuple[list[dict], bool]:
    return Orchestrator.validate_uploaded_files(
        project_id=project_id,
        project=project,
        uploaded_files=uploaded_files,
    )


def load_history() -> list[dict]:
    try:
        return HistoryService.get_history(limit=100)
    except Exception:
        logger.exception("Erro carregando histórico")
        return []


def load_automation_requests() -> list[dict]:
    try:
        return AutomationRequestService.list()
    except Exception:
        logger.exception("Erro carregando solicitações")
        return []


def call_ai_api(
    endpoint: str,
    prompt: str,
    payload: dict | None = None,
) -> dict:
    request = Request(
        f"{AI_API_URL.rstrip('/')}{endpoint}",
        data=json.dumps(payload or {"prompt": prompt}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        try:
            payload = json.loads(error.read().decode("utf-8"))
            detail = payload.get("detail", "A API recusou a solicitação.")
        except (ValueError, UnicodeDecodeError):
            detail = "A API recusou a solicitação."
        raise RuntimeError(f"{detail} (HTTP {error.code})") from error
    except (URLError, TimeoutError, OSError) as error:
        raise RuntimeError(
            "Não foi possível conectar à API. Inicie scripts\\start_mello_bot_api.bat."
        ) from error


def read_artifact(path_value: str, fallback: str = "") -> str:
    try:
        return Path(path_value).read_text(encoding="utf-8")
    except (OSError, TypeError):
        return fallback


def render_copy_button(content: str) -> None:
    encoded_content = json.dumps(content)
    components.html(
        f"""
        <button id="copy-manifest" style="padding: .45rem .8rem; cursor: pointer;">
            📋 Copiar Manifesto
        </button>
        <span id="copy-status" style="margin-left: .5rem;"></span>
        <script>
        const content = {encoded_content};
        const button = document.getElementById("copy-manifest");
        const status = document.getElementById("copy-status");
        button.addEventListener("click", async () => {{
            try {{
                await navigator.clipboard.writeText(content);
                status.textContent = "Copiado";
            }} catch (error) {{
                status.textContent = "Selecione e copie o conteúdo acima";
            }}
        }});
        </script>
        """,
        height=42,
    )


def render_metric_card(label: str, value: str, note: str) -> None:
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{escape(label)}</div>
            <div class="metric-value">{escape(value)}</div>
            <div class="metric-note">{escape(note)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(eyebrow: str, title: str, description: str) -> None:
    st.markdown(
        f"""
        <div class="va-page-hero">
            <div class="va-eyebrow">{escape(eyebrow)}</div>
            <h1>{escape(title)}</h1>
            <p>{escape(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
