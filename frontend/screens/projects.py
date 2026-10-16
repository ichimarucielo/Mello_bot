import logging

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================



logger = logging.getLogger(__name__)


def render_projects_page(projects: dict) -> None:
    st.header("Projetos")
    st.markdown('<div class="eyebrow">Governança</div>', unsafe_allow_html=True)
    st.title("Projetos", anchor=False)
    st.caption("O catálogo central das automações da sua organização.")

    project_columns = st.columns(2)
    for index, project in enumerate(projects.values()):
        with project_columns[index % 2]:
            st.markdown(
                f"""
                <div class="project-card">
                    <div class="project-title">{project.name}</div>
                    <div class="project-meta"><span class="status-dot">●</span> Ativo &nbsp; · &nbsp; {project.category.title()}</div>
                    <div class="project-meta">{project.description}</div>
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
