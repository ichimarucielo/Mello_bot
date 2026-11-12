import hashlib
import json
import logging
from html import escape
from datetime import datetime
from pathlib import Path

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================

from core.orchestrator import Orchestrator
from core.execution_service import ExecutionService
from core.data_profiler import profile_tabular_file
from core.evidence_service import create_evidence
from core.enums import ExecutionStatus
from core.execution_logger import ExecutionLogger
from core.history_service import HistoryService
from core.models import ExecutionResult
from core.quality_service import build_quality_report


logger = logging.getLogger(__name__)

from frontend.common import render_page_header, validate_uploaded_files
from frontend.quality_ui import render_quality_report


def _timeline_event(
    event_id: str,
    label: str,
    timestamp: str | None,
    status: str,
    detail: str,
) -> dict:
    return {
        "id": event_id,
        "label": label,
        "timestamp": timestamp,
        "status": status,
        "detail": detail,
    }


def create_execution_certificate(
    *,
    execution_id: str,
    project_id: str,
    project_name: str,
    uploaded_files: dict,
    file_profiles: dict[str, dict],
    validation_results: list[dict],
    output_result: dict,
    started_at: datetime,
    validation_completed_at: str | None = None,
    error_message: str | None = None,
) -> dict:
    execution = HistoryService.get_execution(execution_id)
    if execution is None:
        finished_at = datetime.now()
        execution = ExecutionResult(
            execution_id=execution_id,
            project_id=project_id,
            status=ExecutionStatus.FAILED,
            duration_seconds=(finished_at - started_at).total_seconds(),
            started_at=started_at,
            finished_at=finished_at,
            error_message=error_message or "A execução não foi registrada no histórico.",
            uploaded_files=[
                uploaded_file.name for uploaded_file in uploaded_files.values()
            ],
        ).model_dump(mode="json")
        ExecutionLogger.save(execution)

    quality_report = build_quality_report(
        validation_results=validation_results,
        profiles=file_profiles,
        output_result=output_result,
    )
    finished_at = execution.get("finished_at") or datetime.now().astimezone().isoformat()
    timeline = []
    upload_timestamps = [
        profile.get("uploaded_at")
        for profile in file_profiles.values()
        if profile.get("uploaded_at")
    ]
    if upload_timestamps:
        timeline.append(
            _timeline_event(
                "inputs_received",
                "Inputs recebidos",
                min(upload_timestamps),
                "completed",
                f"{len(uploaded_files)} arquivo(s) disponibilizado(s) para a execução.",
            )
        )
    profile_timestamps = [
        profile.get("profiled_at")
        for profile in file_profiles.values()
        if profile.get("profiled_at")
    ]
    if profile_timestamps:
        profile_errors = [
            profile["filename"]
            for profile in file_profiles.values()
            if profile.get("error")
        ]
        timeline.append(
            _timeline_event(
                "profiling",
                "Data profiling",
                max(profile_timestamps),
                "warning" if profile_errors else "completed",
                (
                    "Perfil indisponível para: " + ", ".join(profile_errors)
                    if profile_errors
                    else f"{len(file_profiles)} arquivo(s) analisado(s) localmente."
                ),
            )
        )
    validation_passed = bool(validation_results) and all(
        result.get("valid", False) for result in validation_results
    )
    timeline.append(
        _timeline_event(
            "validation",
            "Validação do contrato",
            validation_completed_at or started_at.astimezone().isoformat(),
            "completed" if validation_passed else "failed",
            (
                "Todos os arquivos passaram pelas regras declaradas."
                if validation_passed
                else "Um ou mais arquivos não passaram pelas regras declaradas."
            ),
        )
    )
    execution_status = execution.get("status", ExecutionStatus.FAILED.value)
    if execution_status == ExecutionStatus.SUCCESS.value:
        execution_event_status = "completed"
        execution_detail = "Processamento concluído."
    elif execution_status == ExecutionStatus.PARTIAL.value:
        execution_event_status = "warning"
        execution_detail = "Processamento registrado com status parcial."
    else:
        execution_event_status = "failed"
        execution_detail = (
            execution.get("error_message")
            or error_message
            or "Processamento reprovado."
        )
    timeline.extend(
        [
            _timeline_event(
                "execution",
                "Execução",
                execution.get("started_at") or started_at.astimezone().isoformat(),
                execution_event_status,
                execution_detail,
            ),
            _timeline_event(
                "outputs",
                "Outputs",
                finished_at,
                "completed" if output_result.get("valid", False) else "failed",
                (
                    f"{len(output_result.get('found', []))} output(s) esperado(s) encontrado(s)."
                    if output_result.get("valid", False)
                    else "Ausentes: " + ", ".join(output_result.get("missing", []))
                ),
            ),
        ]
    )
    output_files = [
        (item["name"], Path(item["path"]))
        for item in output_result.get("found", [])
    ]
    return create_evidence(
        execution_id=execution_id,
        project_id=project_id,
        project_name=project_name,
        status=execution.get("status", ExecutionStatus.FAILED.value),
        started_at=execution.get("started_at"),
        finished_at=execution.get("finished_at"),
        duration_seconds=float(execution.get("duration_seconds") or 0.0),
        user=execution.get("user", "Usuário Local"),
        input_files=[
            (uploaded_file.name, uploaded_file.getvalue())
            for uploaded_file in uploaded_files.values()
        ],
        output_files=output_files,
        quality_report=quality_report,
        timeline=timeline,
        logs={
            "status": execution_status,
            "error_message": execution.get("error_message") or error_message,
            "detail": "stdout/stderr não são persistidos pelo runtime atual.",
            "streams_available": False,
        },
        metrics=execution.get("step_metrics", []),
    )


def render_uploaded_file_profiles(
    project_id: str,
    uploaded_files: dict,
) -> dict[str, dict]:
    st.subheader("Data profiling", divider="blue")
    st.caption(
        "O perfil é gerado automaticamente ao receber arquivos tabulares, "
        "localmente e sem alterar os dados. No Excel, cobre a primeira aba."
    )

    profile_state = st.session_state.setdefault("uploaded_file_profiles", {})
    current_uploads = {}
    profiles = {}
    for file_id, uploaded_file in uploaded_files.items():
        if uploaded_file is None:
            continue
        fingerprint = hashlib.sha256(uploaded_file.getbuffer()).hexdigest()
        state_key = f"{project_id}:{file_id}"
        current_uploads[state_key] = {
            "filename": uploaded_file.name,
            "uploaded_file": uploaded_file,
            "fingerprint": fingerprint,
        }
        cached_profile = profile_state.get(state_key)
        if cached_profile and cached_profile["fingerprint"] != fingerprint:
            profile_state.pop(state_key)

        cached_profile = profile_state.get(state_key)
        if not cached_profile or cached_profile["fingerprint"] != fingerprint:
            uploaded_at = datetime.now().astimezone().isoformat()
            try:
                with st.spinner(f"Perfilando {uploaded_file.name}..."):
                    profile = profile_tabular_file(
                        uploaded_file.getvalue(),
                        uploaded_file.name,
                    )
                cached_profile = {
                    "fingerprint": fingerprint,
                    "filename": uploaded_file.name,
                    "profile": profile,
                    "error": None,
                    "uploaded_at": uploaded_at,
                    "profiled_at": datetime.now().astimezone().isoformat(),
                }
            except (ValueError, OSError) as error:
                cached_profile = {
                    "fingerprint": fingerprint,
                    "filename": uploaded_file.name,
                    "profile": None,
                    "error": str(error),
                    "uploaded_at": uploaded_at,
                    "profiled_at": datetime.now().astimezone().isoformat(),
                }
            profile_state[state_key] = cached_profile
        profiles[file_id] = cached_profile

    for state_key, upload in current_uploads.items():
        result = profile_state.get(state_key)
        if not result or result["fingerprint"] != upload["fingerprint"]:
            continue
        if result["error"]:
            st.error(f"{upload['filename']}: {result['error']}")
            continue

        profile = result["profile"]
        with st.expander(
            f"{upload['filename']} · {profile['rows']:,} linhas × "
            f"{profile['columns']} colunas".replace(",", ".")
        ):
            metrics = st.columns(4)
            metrics[0].metric("Linhas", f"{profile['rows']:,}".replace(",", "."))
            metrics[1].metric("Colunas", profile["columns"])
            metrics[2].metric(
                "Células nulas",
                f"{profile['null_cells']:,}".replace(",", "."),
                f"{profile['null_percent']:.2f}% do total",
            )
            metrics[3].metric(
                "Linhas duplicadas",
                f"{profile['duplicate_rows']:,}".replace(",", "."),
                f"{profile['duplicate_percent']:.2f}% das linhas",
            )
            st.dataframe(
                profile["column_profiles"],
                hide_index=True,
                width="stretch",
            )
    return profiles


def render_executions_page(projects):
    render_page_header(
        "Execução assistida",
        "Validar e executar",
        "Envie os arquivos de entrada, confira as validações e acompanhe o resultado.",
    )
    if not projects:
        st.info("Nenhum projeto cadastrado. Abra Administração para criar ou importar um contrato.")
        return

    if st.session_state.get("execution_project_id") not in projects:
        st.session_state.pop("execution_project_id", None)

    selected_project_id = st.selectbox(
        "Selecione um ETL",
        options=list(projects.keys()),
        format_func=lambda x: projects[x].name,
        key="execution_project_id",
    )
    if selected_project_id is None:
        st.error("Selecione um projeto para continuar.")
        return

    project = projects[selected_project_id]

    st.subheader(project.name, divider="blue")
    st.caption(project.description)

    st.divider()

    # =============================================================================
    # UPLOADS
    # =============================================================================

    st.subheader(
        "Arquivos obrigatórios"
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
    validation_completed_at = None

    # =============================================================================
    # VALIDATION
    # =============================================================================

    if not all_files_uploaded:

        st.warning(
            "Envie todos os arquivos obrigatórios."
        )

    else:

        validation_results, all_files_valid = validate_uploaded_files(
            project_id=selected_project_id,
            project=project,
            uploaded_files=uploaded_files,
        )
        validation_completed_at = datetime.now().astimezone().isoformat()

        st.subheader("Validação")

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
                "Existem erros de validação."
            )

    file_profiles = render_uploaded_file_profiles(
        selected_project_id,
        uploaded_files,
    )

    # =============================================================================
    # EXECUÃ‡ÃƒO
    # =============================================================================

    st.divider()

    if st.button(
        "Executar ETL",
        disabled=not all_files_valid,
        width="stretch",
    ):
        st.session_state.pop("execution_evidence", None)
        st.session_state.pop("execution_quality", None)
        st.session_state.pop("output_result", None)
        st.session_state.pop("output_project_id", None)
        execution_id = ExecutionLogger.create_execution_id()
        execution_started_at = datetime.now()
        execution_error = None
        try:
            with st.spinner(
                "Executando ETL..."
            ):
                ExecutionService.execute(
                    project_id=selected_project_id,
                    uploaded_files=list(uploaded_files.values()),
                    execution_id=execution_id,
                )

            output_result = Orchestrator.validate_outputs(project, execution_id)
            st.success(
                "ETL executado com sucesso!"
            )
        except Exception as error:
            execution_error = error
            logger.exception(
                "Erro executando ETL"
            )
            st.error(
                f"Erro ao executar ETL: {error}"
            )
            output_result = {
                "valid": False,
                "found": [],
                "missing": list(project.outputs),
            }

        st.session_state["output_result"] = output_result
        st.session_state["output_project_id"] = selected_project_id

        try:
            evidence = create_execution_certificate(
                execution_id=execution_id,
                project_id=selected_project_id,
                project_name=project.name,
                uploaded_files=uploaded_files,
                file_profiles=file_profiles,
                validation_results=validation_results,
                output_result=output_result,
                started_at=execution_started_at,
                validation_completed_at=(
                    validation_completed_at or execution_started_at.astimezone().isoformat()
                ),
                error_message=str(execution_error) if execution_error else None,
            )
            st.session_state["execution_evidence"] = evidence
            st.session_state["execution_quality"] = evidence["quality"]
            st.session_state["certificate_execution_id"] = execution_id
            st.session_state["pending_navigation"] = "Execution Replay"
            st.rerun()
        except Exception as error:
            logger.exception(
                "A execução terminou, mas não foi possível emitir o certificado."
            )
            st.error(
                "Não foi possível emitir o certificado desta execução: "
                f"{error}"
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
            execution_evidence = st.session_state.get("execution_evidence")
            quality_report = (
                execution_evidence.get("quality")
                if execution_evidence
                else st.session_state.get("execution_quality")
            )

            st.divider()

            if quality_report:
                render_quality_report(quality_report)

            if execution_evidence:
                with st.container(border=True):
                    st.subheader(
                        "Evidence Center",
                        divider="blue",
                    )
                    st.caption(
                        f"Execução {execution_evidence['execution_id']} · "
                        f"SHA-256 de entradas e saídas · registro local"
                    )
                    st.caption("Execution fingerprint")
                    st.code(execution_evidence["fingerprint"], language=None)
                    evidence_json = json.dumps(
                        execution_evidence,
                        ensure_ascii=False,
                        indent=2,
                    )
                    st.download_button(
                        "Exportar evidências (JSON)",
                        data=evidence_json,
                        file_name=(
                            f"evidencias_{execution_evidence['execution_id']}.json"
                        ),
                        mime="application/json",
                        icon=":material/verified:",
                        key=f"download_evidence_{execution_evidence['execution_id']}",
                    )

            found_files = output_result.get("found", [])
            st.subheader("Arquivos gerados", divider="blue")
            if found_files:
                st.caption(
                    f"{len(found_files)} arquivo(s) pronto(s) para baixar."
                )

            for file_info in found_files:

                file_path = Path(
                    file_info["path"]
                )

                if not file_path.exists():

                    st.error(f"Arquivo não encontrado: {file_info['name']}")

                    continue

                try:
                    file_data = file_path.read_bytes()
                except OSError:
                    logger.exception("Erro lendo arquivo %s", file_path)
                    st.error(f"Erro ao ler {file_info['name']}")
                    continue

                with st.container(border=True):
                    details, action = st.columns([3, 1])
                    details.markdown(
                        f":material/description: **{escape(file_info['name'])}**"
                    )
                    details.caption(
                        f"{len(file_data) / 1024:.1f} KB · "
                        "Arquivo validado e disponível"
                    )
                    action.download_button(
                        "Baixar",
                        data=file_data,
                        file_name=file_info["name"],
                        icon=":material/download:",
                        key=f"download_{file_info['name']}",
                        width="stretch",
                    )

            missing = output_result.get(
                "missing",
                [],
            )

            if missing:

                st.error("Arquivos não encontrados:")

                for file_name in missing:

                    st.write(f"• {file_name}")
