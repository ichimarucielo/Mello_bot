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
    from frontend.copilot import (assistant_reply, execution_plan, input_signature,
                                  reconciliation_facts, result_message, sync_input_context,
                                  validation_message, workbook_preview)

    st.markdown('<div class="cp-kicker">Copiloto financeiro</div>', unsafe_allow_html=True)
    st.title("Vamos conferir seus documentos.")
    st.caption("Anexe as fontes, revise o plano e acompanhe cada entrega na mesma conversa.")
    if not projects:
        st.info("Nenhuma automação cadastrada. Abra o Studio para preparar a primeira.")
        return
    if st.session_state.get("execution_project_id") not in projects:
        st.session_state.pop("execution_project_id", None)
    selected_id = st.selectbox("Automação para esta conversa", options=list(projects), index=None,
                               format_func=lambda key: projects[key].name,
                               placeholder="Escolha uma automação do catálogo…", key="execution_project_id")
    if selected_id is None:
        with st.chat_message("assistant", avatar=":material/auto_awesome:"):
            st.write("Escolha a automação que vamos usar. Depois eu mostro os documentos necessários e o plano para você revisar.")
        return
    project = projects[selected_id]
    st.markdown(f'<div class="cp-context">{escape(project.name)} · conversa orientada pelo contrato</div>', unsafe_allow_html=True)
    request = st.session_state.get("copilot_request")
    if request:
        with st.chat_message("user"):
            st.write(request)
    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        names = ", ".join(item.display_name for item in project.required_files)
        st.write(f"Vamos trabalhar com {project.name}. Preciso de {names}. Vou conferir os cabeçalhos antes de liberar o processamento.")

    st.markdown('<div class="cp-section">01 · Documentos da conversa</div>', unsafe_allow_html=True)
    uploaded_files = {}
    columns = st.columns(max(1, min(3, len(project.required_files))))
    for index, definition in enumerate(project.required_files):
        with columns[index % len(columns)], st.container(border=True):
            st.markdown(f":material/description: **{definition.display_name}**")
            st.caption(" / ".join(extension.upper() for extension in definition.accepted_extensions))
            file = st.file_uploader(f"Anexar {definition.display_name}", type=definition.accepted_extensions,
                                    key=f"copilot_upload_{selected_id}_{definition.id}")
            uploaded_files[definition.id] = file
            if file:
                st.markdown(f'<div class="cp-file"><div class="cp-file-name">{escape(file.name)}</div>'
                            f'<div class="cp-file-meta">{len(file.getvalue()) / 1024:.1f} KB · recebido nesta conversa</div></div>',
                            unsafe_allow_html=True)
    signature = input_signature(selected_id, uploaded_files)
    sync_input_context(st.session_state, signature)
    all_uploaded = all(uploaded_files.values())
    validations, valid = [], False
    validation_completed_at = None
    if all_uploaded:
        validations, valid = validate_uploaded_files(selected_id, project, uploaded_files)
        validation_completed_at = datetime.now().astimezone().isoformat()
    complete = bool(st.session_state.get("output_result", {}).get("valid"))
    steps = [("1. Documentos", "done" if all_uploaded else "active"),
             ("2. Validação", "done" if valid else "active" if all_uploaded else ""),
             ("3. Plano e execução", "done" if complete else "active" if valid else ""),
             ("4. Resultados", "done" if complete else "")]
    st.markdown('<div class="cp-steps">' + ''.join(f'<span class="cp-step {status}">{label}</span>' for label, status in steps) + '</div>', unsafe_allow_html=True)
    if not all_uploaded:
        missing = [item.display_name for item in project.required_files if not uploaded_files[item.id]]
        with st.chat_message("assistant", avatar=":material/auto_awesome:"):
            st.write("Estou aguardando: " + ", ".join(missing) + ". Assim que os documentos chegarem, confiro o contrato.")
    elif not valid:
        with st.chat_message("assistant", avatar=":material/auto_awesome:"):
            st.markdown("**Encontrei um ajuste antes de continuar.**")
            for result in validations:
                if not result.get("valid"):
                    st.error(validation_message(result))
                    if result.get("error"):
                        with st.expander("Detalhe da leitura do arquivo"):
                            st.text(result["error"])
            st.caption("Use o campo de anexo acima para substituir o documento. A execução fica bloqueada até a validação passar.")
    else:
        with st.chat_message("assistant", avatar=":material/auto_awesome:"):
            st.markdown("**Documentos recebidos e cabeçalhos validados.**")
            for result in validations:
                st.write(f":material/check_circle: {result.get('display_name', 'Documento')} · {result.get('score', 0)}% das colunas obrigatórias")
            st.caption("Essa validação confere a estrutura. Regras de dados e conciliação são verificadas pelo motor ao executar.")

    with st.expander("Conhecer os documentos · linhas, colunas e qualidade", expanded=False):
        file_profiles = render_uploaded_file_profiles(selected_id, uploaded_files)
    st.markdown('<div class="cp-section">02 · Plano para revisar</div>', unsafe_allow_html=True)
    with st.chat_message("assistant", avatar=":material/auto_awesome:"):
        st.markdown("**É isso que vou fazer com seus documentos.**")
        for index, item in enumerate(execution_plan(project), 1):
            st.write(f"{index}. {item}")
        if selected_id == "ia_quarteto":
            st.caption("O mês não é presumido pelo nome do arquivo. O resultado sinaliza o recorte recebido e as pendências de revisão.")
        approved = st.checkbox("Revisei o plano e quero executar esta análise", disabled=not valid,
                               key=f"approve_plan_{signature}")
    execute = st.button("Executar análise", type="primary", icon=":material/play_arrow:",
                        disabled=not (valid and approved), width="stretch")
    if execute and valid and approved:
        for key in ("execution_evidence", "execution_quality", "output_result", "copilot_facts", "execution_error"):
            st.session_state.pop(key, None)
        execution_id = ExecutionLogger.create_execution_id()
        started = datetime.now()
        execution_error = None
        with st.status("Processando os documentos…", expanded=True) as progress:
            st.write("Contrato validado. Iniciando o motor da automação.")
            try:
                ExecutionService.execute(project_id=selected_id, uploaded_files=list(uploaded_files.values()), execution_id=execution_id)
                st.write("O motor retornou. Conferindo os arquivos desta execução.")
                output_result = Orchestrator.validate_outputs(project, execution_id)
                if not output_result.get("valid"):
                    raise ValueError("O motor terminou, mas há saídas esperadas ausentes.")
                st.write(f"{len(output_result.get('found', []))} saída(s) conferida(s). Registrando as evidências.")
            except Exception as error:
                execution_error = error
                logger.exception("Erro executando análise")
                output_result = {"valid": False, "found": [], "missing": list(project.outputs)}
                st.session_state["execution_error"] = str(error)
                progress.update(label="A análise precisa de atenção", state="error", expanded=True)
            st.session_state["output_result"] = output_result
            st.session_state["output_project_id"] = selected_id
            try:
                evidence = create_execution_certificate(
                    execution_id=execution_id, project_id=selected_id, project_name=project.name,
                    uploaded_files=uploaded_files, file_profiles=file_profiles, validation_results=validations,
                    output_result=output_result, started_at=started,
                    validation_completed_at=validation_completed_at or started.astimezone().isoformat(),
                    error_message=str(execution_error) if execution_error else None)
                st.session_state["execution_evidence"] = evidence
                st.session_state["execution_quality"] = evidence["quality"]
                st.session_state["certificate_execution_id"] = execution_id
                st.write("Certificado registrado. O histórico está disponível para consulta.")
                if not execution_error:
                    progress.update(label="Análise concluída · resultados disponíveis", state="complete", expanded=False)
            except Exception:
                logger.exception("Não foi possível emitir o certificado")
                st.warning("Os resultados do processamento estão abaixo; o certificado não pôde ser registrado.")
                progress.update(label="Processamento encerrado · certificado pendente", state="error", expanded=True)

    output_result = st.session_state.get("output_result")
    if output_result and st.session_state.get("output_project_id") == selected_id:
        st.markdown('<div class="cp-section">03 · O que encontrei</div>', unsafe_allow_html=True)
        if "copilot_facts" not in st.session_state:
            facts = {}
            if selected_id == "ia_quarteto" and output_result.get("valid"):
                for info in output_result.get("found", []):
                    if info["name"] in {"Check_Faturamento.xlsx", "Report_Faturamento.xlsx"}:
                        try:
                            facts[info["name"]] = reconciliation_facts(Path(info["path"]).read_bytes())
                        except Exception:
                            logger.exception("Prévia dos indicadores indisponível")
            st.session_state["copilot_facts"] = facts
        facts = st.session_state["copilot_facts"]
        with st.chat_message("assistant", avatar=":material/auto_awesome:"):
            st.markdown(result_message(output_result, facts).replace("$", r"\$"))
            if output_result.get("valid"):
                st.caption("Processamento concluído não representa aceite do fechamento. Confira as diferenças e o recorte nas planilhas.")
            elif st.session_state.get("execution_error"):
                st.error("Não consegui concluir esta análise. Confira os dados e o diagnóstico abaixo antes de reenviar.")
                with st.expander("Diagnóstico da execução", expanded=True):
                    st.text(st.session_state["execution_error"])
        for info in output_result.get("found", []):
            path = Path(info["path"])
            try:
                content = path.read_bytes()
            except OSError:
                st.error(f"Não foi possível abrir {info['name']}. Consulte a execução no histórico.")
                continue
            with st.container(border=True):
                details, action = st.columns([3, 1])
                details.markdown(f":material/description: **{escape(info['name'])}**")
                details.caption(f"{len(content) / 1024:.1f} KB · resultado desta execução")
                action.download_button("Baixar", data=content, file_name=info["name"],
                                       key=f"download_{info['name']}", icon=":material/download:", width="stretch")
                if path.suffix.casefold() == ".xlsx":
                    with st.expander("Conferir a planilha antes de baixar"):
                        try:
                            sheets, _ = workbook_preview(content)
                            sheet = st.selectbox("Aba da planilha", sheets, key=f"preview_{signature}_{info['name']}")
                            _, frame = workbook_preview(content, sheet)
                            st.dataframe(frame, hide_index=True, width="stretch")
                            st.caption("Prévia das primeiras 12 linhas e até 30 colunas. Baixe o arquivo para consultar todos os registros.")
                        except Exception:
                            st.info("A prévia não está disponível para este arquivo. O download continua disponível.")
        evidence = st.session_state.get("execution_evidence")
        if evidence:
            if st.button("Ver certificado e histórico desta execução", icon=":material/verified:"):
                st.session_state["certificate_execution_id"] = evidence["execution_id"]
                st.session_state["pending_navigation"] = "Execution Replay"
                st.rerun()
            with st.expander("Qualidade e evidências da análise"):
                render_quality_report(evidence["quality"])
                st.caption(f"Execução {evidence['execution_id']}")
                st.code(evidence["fingerprint"], language=None)
                st.download_button("Baixar evidências (JSON)", json.dumps(evidence, ensure_ascii=False, indent=2),
                                   file_name=f"evidencias_{evidence['execution_id']}.json", mime="application/json",
                                   key=f"evidence_{evidence['execution_id']}")
    st.markdown('<div class="cp-section">Continue a conversa</div>', unsafe_allow_html=True)
    for message in st.session_state.get("copilot_messages", []):
        with st.chat_message(message["role"], avatar=":material/auto_awesome:" if message["role"] == "assistant" else None):
            st.markdown(message["content"].replace("$", r"\$"))
    question = st.chat_input("Pergunte sobre os documentos, a validação ou o resultado…", key=f"execution_chat_{selected_id}")
    if question:
        reply = assistant_reply(question, project, validations, output_result, st.session_state.get("copilot_facts"))
        messages = st.session_state.setdefault("copilot_messages", [])
        messages.extend([{"role": "user", "content": question}, {"role": "assistant", "content": reply}])
        st.session_state["copilot_messages"] = messages[-12:]
        st.rerun()
    st.caption("Orientações baseadas no contrato e nas evidências desta conversa. Os cálculos são executados pelo motor cadastrado.")
