import streamlit as st

from frontend.auth import require_proxy_login
from frontend.theme import configure_page

configure_page()
current_user = require_proxy_login()

# Load application services and screens only after the identity gate passes.
from core.orchestrator import Orchestrator

from frontend.common import load_history, load_automation_requests
from frontend.screens.home import render_home_page
from frontend.screens.designer import render_mello_ai_page
from frontend.screens.history import render_history_page
from frontend.screens.requests import render_requests_page
from frontend.screens.projects import render_projects_page
from frontend.screens.outputs import render_outputs_page
from frontend.screens.admin import render_admin_page
from frontend.screens.health import render_health_center_page, render_health_page
from frontend.screens.executions import render_executions_page
from frontend.screens.certificates import render_execution_replay_page

pending_navigation = st.session_state.pop("pending_navigation", None)
if pending_navigation == "Certificados":
    pending_navigation = "Execution Replay"
if st.session_state.get("navigation") == "Certificados":
    st.session_state["navigation"] = "Execution Replay"
if pending_navigation is not None:
    st.session_state["navigation"] = pending_navigation

with st.sidebar:
    st.markdown(
        """
        <div class="va-brand">
            <div class="va-mark">V<span>A</span></div>
            <div><div class="va-brand-name">Valida<span>AI</span></div><div class="va-brand-subtitle">Inteligência que valida</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    navigation_icons = {
        "Visão geral": "space_dashboard",
        "MELLO AI": "auto_awesome",
        "Projetos": "account_tree",
        "Execuções": "play_circle",
        "Histórico": "history",
        "Execution Replay": "history",
        "Health Center": "monitor_heart",
        "Solicitações": "inbox",
        "Outputs": "download",
        "Administração": "tune",
        "Diagnóstico": "monitor_heart",
    }
    navigation_labels = {"MELLO AI": "ValidaAI Studio"}
    navigation = st.radio(
        "Workspace",
        [
            "Visão geral",
            "MELLO AI",
            "Projetos",
            "Execuções",
            "Histórico",
            "Execution Replay",
            "Health Center",
            "Solicitações",
            "Outputs",
            "Administração",
            "Diagnóstico",
        ],
        key="navigation",
        format_func=lambda item: (
            f":material/{navigation_icons[item]}:  "
            f"{navigation_labels.get(item, item)}"
        ),
    )
    st.markdown("---")
    st.markdown('<div class="va-sidebar-foot">PLATAFORMA DE INTELIGÊNCIA</div>', unsafe_allow_html=True)
    st.caption(f"Sessão: {current_user} · Feche o navegador para sair.")

history = load_history()

# =============================================================================
# MAIN
# =============================================================================

projects = {
    project.id: project
    for project in Orchestrator.list_projects()
}

if navigation == "MELLO AI":
    render_mello_ai_page(list(projects.values()))
    st.stop()

if navigation == "Visão geral":
    render_home_page(history, projects)
    st.stop()

if navigation == "Histórico":
    render_history_page(history)
    st.stop()

if navigation == "Execution Replay":
    render_execution_replay_page(history)
    st.stop()

if navigation == "Health Center":
    render_health_center_page(list(projects.values()))
    st.stop()

if navigation == "Solicitações":
    render_requests_page(load_automation_requests())
    st.stop()

if navigation == "Projetos":
    render_projects_page(projects)
    st.stop()

if navigation == "Outputs":
    render_outputs_page(projects)
    st.stop()

if navigation == "Administração":
    render_admin_page()
    st.stop()

if navigation == "Diagnóstico":
    render_health_page()
    st.stop()

render_executions_page(projects)
