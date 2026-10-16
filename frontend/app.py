import logging

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================

from core.orchestrator import Orchestrator


logger = logging.getLogger(__name__)

from frontend.common import load_history, load_automation_requests
from frontend.theme import configure_page
from frontend.screens.home import render_home_page
from frontend.screens.designer import render_mello_ai_page
from frontend.screens.history import render_history_page
from frontend.screens.requests import render_requests_page
from frontend.screens.projects import render_projects_page
from frontend.screens.outputs import render_outputs_page
from frontend.screens.admin import render_admin_page
from frontend.screens.health import render_health_page
from frontend.screens.executions import render_executions_page

configure_page()

pending_navigation = st.session_state.pop("pending_navigation", None)
if pending_navigation is not None:
    st.session_state["navigation"] = pending_navigation

with st.sidebar:

    st.markdown(
        """
        <div class="mello-mark">
            <div class="mello-mark-icon">M</div>
            <div><div class="mello-mark-title">MELLO BOT</div><div class="mello-mark-subtitle">Automation intelligence</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    navigation = st.radio(
        "Workspace",
        [
            "Visão geral",
            "MELLO AI",
            "Projetos",
            "Execuções",
            "Histórico",
            "Solicitações",
            "Outputs",
            "Administração",
            "Diagnóstico",
        ],
        key="navigation",
    )
    st.markdown("---")
    st.caption("MELLO BOT · V1")

history = load_history()

# =============================================================================
# MAIN
# =============================================================================

projects = {
    project.id: project
    for project in Orchestrator.list_projects()
}

if navigation == "MELLO AI":
    render_mello_ai_page()
    st.stop()

if navigation == "Visão geral":
    render_home_page(history, projects)
    st.stop()

if navigation == "Histórico":
    render_history_page(history)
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
