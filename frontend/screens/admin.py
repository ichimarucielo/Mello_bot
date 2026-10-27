import logging
from datetime import datetime

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================

from core.orchestrator import Orchestrator

from frontend.common import render_page_header

logger = logging.getLogger(__name__)


def render_admin_page() -> None:
    render_page_header(
        "Configuração",
        "Administração",
        "Gerencie contratos, projetos existentes e versões com segurança.",
    )
    from frontend.external_projects import render_external_projects
    render_external_projects()

    manifest_files = Orchestrator.list_manifest_files()
    if not manifest_files:
        st.info("Nenhum manifesto encontrado.")
        return

    for manifest_path in manifest_files:
        with st.expander(manifest_path.stem):
            manifest_yaml = Orchestrator.read_manifest_yaml(manifest_path)

            try:
                manifest = Orchestrator.validate_manifest_yaml(manifest_yaml)
                st.success("Manifesto válido")
                card_col, action_col = st.columns([3, 1])
                card_col.write(f"**Projeto:** {manifest.name}")
                card_col.write(
                    f"**Arquivos:** {len(manifest.required_files)} · "
                    f"**Outputs:** {len(manifest.outputs)}"
                )
                card_col.write(
                    f"**Última alteração:** "
                    f"{datetime.fromtimestamp(manifest_path.stat().st_mtime):%d/%m/%Y}"
                )
                action_col.download_button(
                    "Download YAML",
                    data=manifest_yaml,
                    file_name=manifest_path.name,
                    key=f"manifest_download_{manifest_path.stem}",
                )
                if st.button(
                    "Validar YAML",
                    key=f"manifest_validate_{manifest_path.stem}",
                    width="stretch",
                ):
                    st.success("Manifesto válido")
                edited_yaml = st.text_area(
                    "YAML",
                    value=manifest_yaml,
                    height=220,
                    key=f"manifest_copy_{manifest_path.stem}",
                )
                if st.button(
                    "Salvar edição como nova versão",
                    key=f"manifest_edit_{manifest_path.stem}",
                    width="stretch",
                ):
                    try:
                        edited_manifest = Orchestrator.validate_manifest_yaml(
                            edited_yaml
                        )
                        saved_path = Orchestrator.save_versioned_manifest(
                            edited_manifest
                        )
                        st.success(f"Manifesto atualizado em {saved_path}")
                    except Exception as error:
                        st.error(f"Não foi possível salvar: {error}")
                confirm_delete = st.checkbox(
                    "Confirmo a remoção deste cadastro" if manifest.project_origin == "existing" else "Confirmo a exclusão deste projeto",
                    key=f"manifest_delete_confirm_{manifest_path.stem}",
                )
                if st.button(
                    "Remover do catálogo" if manifest.project_origin == "existing" else "Apagar projeto",
                    key=f"manifest_delete_{manifest_path.stem}",
                    disabled=not confirm_delete,
                    width="stretch",
                ):
                    try:
                        deleted_path = Orchestrator.delete_project(manifest.id)
                        st.success(f"Cadastro removido; pasta preservada: {deleted_path}" if manifest.project_origin == "existing" else f"Projeto apagado: {deleted_path}")
                        st.rerun()
                    except Exception as error:
                        st.error(f"Não foi possível apagar: {error}")
                versions = Orchestrator.list_manifest_versions(manifest.id)
                if versions:
                    st.write("**Versões anteriores**")
                    for version in versions:
                        st.caption(version.name)
            except Exception as error:
                st.error(f"Manifesto inválido: {error}")
