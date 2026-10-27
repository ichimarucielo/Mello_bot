import logging
from html import escape

import streamlit as st

from frontend.common import render_page_header


# =============================================================================
# IMPORTS
# =============================================================================



logger = logging.getLogger(__name__)


def render_projects_page(projects: dict) -> None:
    render_page_header(
        "Governança inteligente",
        "Projetos",
        "O catálogo central das automações da sua organização.",
    )
    if not projects:
        st.info("Nenhum projeto cadastrado. Crie uma automação no ValidaAI Studio para começar.")
        return

    project_columns = st.columns(2)
    for index, project in enumerate(projects.values()):
        with project_columns[index % 2]:
            st.markdown(
                f"""
                <div class="project-card">
                    <div class="project-title">{escape(project.name)}</div>
                    <div class="project-meta"><span class="status-dot">●</span> Ativo &nbsp; · &nbsp; {escape(project.category.title())}</div>
                    <div class="project-meta">{escape(project.description)}</div>
                    <div class="project-meta">{len(project.required_files)} inputs &nbsp; · &nbsp; {len(project.outputs)} outputs</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            action_col, manifest_col = st.columns(2)
            with action_col:
                if st.button("Executar", key=f"project_run_{project.id}", width="stretch"):
                    st.session_state["pending_navigation"] = "Execuções"
                    st.rerun()
            with manifest_col:
                if st.button("Manifesto", key=f"project_manifest_{project.id}", width="stretch"):
                    st.session_state["pending_navigation"] = "Administração"
                    st.rerun()
