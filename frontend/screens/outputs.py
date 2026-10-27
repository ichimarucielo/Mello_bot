import logging
from datetime import datetime

import streamlit as st

from frontend.common import render_page_header


# =============================================================================
# IMPORTS
# =============================================================================

from core.orchestrator import Orchestrator


logger = logging.getLogger(__name__)


def render_outputs_page(projects: dict) -> None:
    render_page_header(
        "Entregas",
        "Arquivos gerados",
        "Resultados prontos para conferir e compartilhar com sua equipe.",
    )

    output_rows = []
    for project in projects.values():
        output_folder = Orchestrator.get_project_output_folder(project)
        for output_name in project.outputs:
            output_path = output_folder / output_name
            if output_path.exists():
                output_rows.append((project, output_name, output_path))

    if not output_rows:
        st.info("Nenhum output gerado ainda.")
        return

    for project, output_name, output_path in output_rows:
        with st.container(border=True):
            details, action = st.columns([4, 1])
            details.write(f"**{output_name}**")
            details.caption(
                f"{project.name} · "
                f"{output_path.stat().st_size / 1024:.1f} KB · "
                f"{datetime.fromtimestamp(output_path.stat().st_mtime):%d/%m/%Y %H:%M}"
            )
            action.download_button(
                "Download",
                data=output_path.read_bytes(),
                file_name=output_name,
                key=f"output_{project.id}_{output_name}",
            )
