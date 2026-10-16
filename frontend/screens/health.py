import logging

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================

from core.orchestrator import Orchestrator


logger = logging.getLogger(__name__)


def render_health_page() -> None:
    st.header("Diagnóstico")
    diagnosis = Orchestrator.diagnose()
    metrics = st.columns(5)
    metrics[0].metric("Manifestos", diagnosis["manifest_count"])
    metrics[1].metric("YAMLs válidos", diagnosis["valid_manifests"])
    metrics[2].metric("Projetos saudáveis", diagnosis["healthy_projects"])
    metrics[3].metric("Precisam de atenção", diagnosis["unhealthy_projects"])
    metrics[4].metric("Outputs já gerados", diagnosis["accessible_outputs"])

    for item in diagnosis["details"]:
        if item["error"]:
            st.error(f"✗ {item['id']}: {item['error']}")
        else:
            icon = "✓" if item["healthy"] else "⚠"
            st.write(
                f"{icon} **{item['id']}** · YAML {'✓' if item['valid'] else '✗'} · "
                f"caminho {'✓' if item['project_path'] else '✗'} · "
                f"entrypoint {'✓' if item['entrypoint'] else '✗'} · "
                f"outputs configurados {'✓' if item['outputs_configured'] else '✗'}"
            )
            if item["outputs_configured"] and not item["outputs"]:
                st.caption("Outputs declarados, mas ainda não gerados.")
