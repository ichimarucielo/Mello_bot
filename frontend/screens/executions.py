import logging
from pathlib import Path

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================

from core.orchestrator import Orchestrator
from core.execution_service import ExecutionService


logger = logging.getLogger(__name__)

from frontend.common import validate_uploaded_files

def render_executions_page(projects):
    if not projects:
        st.info("Nenhum projeto cadastrado. Abra AdministraÃ§Ã£o para criar ou importar um contrato.")
        return

    selected_project_id = st.selectbox(
        "Selecione um ETL",
        options=list(projects.keys()),
        format_func=lambda x: projects[x].name,
    )

    project = projects[selected_project_id]

    st.subheader(project.name)
    st.write(project.description)

    st.divider()

    # =============================================================================
    # UPLOADS
    # =============================================================================

    st.subheader(
        "Arquivos obrigatÃ³rios"
    )

    uploaded_files = {}

    for file_definition in project.required_files:

        uploaded_files[
            file_definition.id
        ] = st.file_uploader(
            label=file_definition.display_name,
            type=file_definition.accepted_extensions,
            key=file_definition.id,
        )

    st.divider()

    all_files_uploaded = all(
        uploaded_files.values()
    )

    validation_results = []
    all_files_valid = False

    # =============================================================================
    # VALIDATION
    # =============================================================================

    if not all_files_uploaded:

        st.warning(
            "Envie todos os arquivos obrigatÃ³rios."
        )

    else:

        validation_results, all_files_valid = validate_uploaded_files(
            project_id=selected_project_id,
            project=project,
            uploaded_files=uploaded_files,
        )

        st.subheader("ValidaÃ§Ã£o")

        for result in validation_results:

            display_name = result.get(
                "display_name",
                "Arquivo",
            )

            score = result.get(
                "score",
                0,
            )

            if result.get(
                "valid",
                False,
            ):

                st.success(
                    f"{result['display_name']} - Score: {result['score']}%"
                )

            else:

                st.error(
                    f"{display_name} - Score: {score}%"
                )

                missing_columns = result.get(
                    "missing_columns",
                    [],
                )

                if missing_columns:

                    st.write(
                        "Colunas ausentes:"
                    )

                    for column in missing_columns:

                        st.write(
                            f"â€¢ {column}"
                        )

        if all_files_valid:

            st.success(
                "Todos os arquivos foram validados."
            )

        else:

            st.error(
                "Existem erros de validaÃ§Ã£o."
            )

    # =============================================================================
    # EXECUÃ‡ÃƒO
    # =============================================================================

    st.divider()

    if st.button(
        "Executar ETL",
        disabled=not all_files_valid,
        use_container_width=True,
    ):

        try:

            with st.spinner(
                "Executando ETL..."
            ):

                run_result = ExecutionService.execute(
                    project_id=selected_project_id,
                    uploaded_files=list(uploaded_files.values()),
                )

            output_result = Orchestrator.validate_outputs(project)

            st.session_state[
                "output_result"
            ] = output_result

            st.session_state[
                "output_project_id"
            ] = selected_project_id

            found = output_result.get(
                "found",
                [],
            )

            missing = output_result.get(
                "missing",
                [],
            )

            st.success(
                "ETL executado com sucesso!"
            )

        except Exception as error:

            logger.exception(
                "Erro executando ETL"
            )

            st.error(
                f"Erro ao executar ETL: {error}"
            )

    # =============================================================================
    # OUTPUTS
    # =============================================================================

    if (
        "output_result"
        in st.session_state
    ):

        if (
            st.session_state.get(
                "output_project_id"
            )
            == selected_project_id
        ):

            output_result = (
                st.session_state[
                    "output_result"
                ]
            )

            st.divider()

            st.subheader(
                "Arquivos Gerados"
            )

            for file_info in output_result.get(
                "found",
                [],
            ):

                file_path = Path(
                    file_info["path"]
                )

                if not file_path.exists():

                    st.error(
                        f"Arquivo nÃ£o encontrado: {file_info['name']}"
                    )

                    continue

                st.success(
                    file_info["name"]
                )

                try:

                    file_data = (
                        file_path.read_bytes()
                    )

                except OSError:

                    logger.exception(
                        "Erro lendo arquivo %s",
                        file_path,
                    )

                    st.error(
                        f"Erro ao ler {file_info['name']}"
                    )

                    continue

                st.download_button(
                    label=f"ðŸ“¥ Baixar {file_info['name']}",
                    data=file_data,
                    file_name=file_info[
                        "name"
                    ],
                    key=f"download_{file_info['name']}",
                )

            missing = output_result.get(
                "missing",
                [],
            )

            if missing:

                st.error(
                    "Arquivos nÃ£o encontrados:"
                )

                for file_name in missing:

                    st.write(
                        f"â€¢ {file_name}"
                    )
