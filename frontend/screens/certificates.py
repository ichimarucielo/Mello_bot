import json
import logging
from datetime import datetime
from html import escape

import streamlit as st

from core.evidence_service import read_evidence
from frontend.common import render_page_header
from frontend.quality_ui import render_quality_report


logger = logging.getLogger(__name__)


_CERTIFICATE_STATUS = {
    "approved": ("Aprovado", "approved"),
    "review": ("Revisão necessária", "review"),
    "rejected": ("Reprovado", "rejected"),
}


def _execution_timestamp(evidence: dict) -> str:
    raw_timestamp = evidence.get("finished_at") or evidence.get("generated_at")
    if not raw_timestamp:
        return "Data não informada"
    try:
        return datetime.fromisoformat(raw_timestamp).strftime("%d/%m/%Y · %H:%M:%S")
    except (TypeError, ValueError):
        return str(raw_timestamp)


def _certificate_status(evidence: dict) -> tuple[str, str]:
    explicit_status = evidence.get("certificate_status")
    if explicit_status in _CERTIFICATE_STATUS:
        return _CERTIFICATE_STATUS[explicit_status]
    quality = evidence.get("quality")
    if evidence.get("status") != "success" or any(
        check.get("status") == "failed"
        for check in (quality or {}).get("checks", [])
    ):
        return _CERTIFICATE_STATUS["rejected"]
    if (
        quality
        and quality.get("score") == 100
        and quality.get("checks")
        and all(check.get("status") == "passed" for check in quality.get("checks", []))
    ):
        return _CERTIFICATE_STATUS["approved"]
    return _CERTIFICATE_STATUS["review"]


def render_certificate(evidence: dict) -> None:
    status_label, status_class = _certificate_status(evidence)
    execution_id = evidence["execution_id"]
    project_name = evidence.get("project_name") or evidence.get("project_id", "-")
    quality = evidence.get("quality") or {}
    score = quality.get("score", "—")

    st.markdown(
        f"""
        <section class="va-cert-hero va-cert-{status_class}">
          <div class="va-cert-orbit"></div>
          <div class="va-cert-kicker">VALIDAAI · EXECUTION CERTIFICATE</div>
          <div class="va-cert-title">Certified Execution</div>
          <div class="va-cert-project">{escape(str(project_name))}</div>
          <div class="va-cert-status"><span></span>{escape(status_label)}</div>
        </section>
        """,
        unsafe_allow_html=True,
    )

    execution_column, date_column, score_column = st.columns([1.5, 1.5, 1])
    execution_column.metric("Execution ID", execution_id[-12:])
    execution_column.caption(execution_id)
    date_column.metric("Executado em", _execution_timestamp(evidence))
    score_column.metric(
        "Quality Score",
        f"{score}/100" if isinstance(score, int) else score,
    )
    input_column, output_column, duration_column = st.columns(3)
    input_column.metric("Inputs", len(evidence.get("inputs", [])))
    output_column.metric("Outputs", len(evidence.get("outputs", [])))
    duration = evidence.get("duration_seconds")
    duration_column.metric(
        "Duração",
        f"{duration:.1f}s" if isinstance(duration, (int, float)) else "—",
    )

    st.markdown("**Execution fingerprint · SHA-256**")
    st.code(evidence.get("fingerprint", "Fingerprint indisponível"), language=None)

    st.divider()
    if quality:
        render_quality_report(quality)

    input_files = evidence.get("inputs", [])
    output_files = evidence.get("outputs", [])
    input_files_column, output_files_column = st.columns(2)
    for column, title, files in (
        (input_files_column, "Inputs certificados", input_files),
        (output_files_column, "Outputs certificados", output_files),
    ):
        with column.container(border=True):
            st.markdown(f"**{title} · {len(files)} arquivo(s)**")
            if not files:
                st.caption("Nenhum arquivo registrado.")
            for file in files:
                st.markdown(f"**{escape(str(file['name']))}**")
                st.caption(f"{file['size_bytes']:,} bytes".replace(",", "."))
                st.code(file["sha256"], language=None)

    st.caption(
        "Certificado local · Os arquivos não são incorporados ao documento; "
        "sua integridade pode ser conferida pelos hashes SHA-256."
    )
    st.download_button(
        "Baixar certificado (JSON)",
        data=json.dumps(evidence, ensure_ascii=False, indent=2),
        file_name=f"validaai_certificate_{execution_id}.json",
        mime="application/json",
        icon=":material/download:",
        key=f"certificate_download_{execution_id}",
    )


def _format_timeline_timestamp(timestamp: str | None) -> str:
    if not timestamp:
        return "Horário não registrado"
    try:
        return datetime.fromisoformat(timestamp).strftime("%d/%m/%Y · %H:%M:%S")
    except (TypeError, ValueError):
        return timestamp


def _render_replay_details(evidence: dict) -> None:
    st.subheader("Timeline")
    timeline = evidence.get("timeline", [])
    if not timeline:
        st.info("Esta execução não possui eventos de timeline registrados.")
    for event in timeline:
        with st.container(border=True):
            event_column, detail_column = st.columns([1.2, 3])
            event_column.markdown(
                f"**{_format_timeline_timestamp(event.get('timestamp'))}**"
            )
            status = event.get("status", "unknown")
            label = event.get("label", event.get("id", "Evento"))
            if status == "completed":
                detail_column.success(f"{label} · {event.get('detail', '')}")
            elif status == "failed":
                detail_column.error(f"{label} · {event.get('detail', '')}")
            else:
                detail_column.warning(f"{label} · {event.get('detail', '')}")

    st.subheader("Logs e métricas")
    logs = evidence.get("logs") or {}
    metrics = evidence.get("metrics", [])
    log_column, metrics_column = st.columns(2)
    with log_column.container(border=True):
        st.markdown("**Resumo de logs**")
        status = logs.get("status")
        st.caption(f"Status persistido: {status or 'não disponível'}")
        if logs.get("detail"):
            st.caption(logs["detail"])
        if logs.get("error_message"):
            st.error(logs["error_message"])
        else:
            st.caption("Nenhuma mensagem de erro persistida.")
    with metrics_column.container(border=True):
        st.markdown("**Métricas por etapa**")
        if metrics:
            st.dataframe(metrics, hide_index=True, width="stretch")
        else:
            st.caption(
                "O runtime não forneceu métricas por etapa para esta execução."
            )


def _render_history_only_replay(execution: dict) -> None:
    execution_id = execution.get("execution_id", "Não registrado")
    st.subheader("Execução histórica")
    st.info(
        "Esta execução não possui pacote de evidências. O Replay mostra somente "
        "os campos existentes no histórico; hashes, qualidade e timeline não estão disponíveis."
    )
    status_column, date_column, duration_column = st.columns(3)
    status_column.metric("Status", execution.get("status", "Não registrado"))
    date_column.metric(
        "Data",
        _format_timeline_timestamp(
            execution.get("finished_at")
            or execution.get("end_time")
            or execution.get("started_at")
            or execution.get("start_time")
        ),
    )
    duration = execution.get("duration_seconds")
    duration_column.metric(
        "Duração",
        f"{duration:.1f}s"
        if isinstance(duration, (int, float)) and not isinstance(duration, bool)
        else "—",
    )
    st.markdown("**Execution ID**")
    st.code(execution_id, language=None)
    input_files = execution.get("uploaded_files", [])
    output_files = execution.get("outputs", [])
    inputs_column, outputs_column = st.columns(2)
    with inputs_column.container(border=True):
        st.markdown("**Inputs registrados**")
        if input_files:
            for file_name in input_files:
                st.write(f"- {file_name}")
        else:
            st.caption("Nenhum input registrado no histórico.")
    with outputs_column.container(border=True):
        st.markdown("**Outputs registrados**")
        if output_files:
            for file_name in output_files:
                st.write(f"- {file_name}")
        else:
            st.caption("Nenhum output registrado no histórico.")
    if execution.get("error_message"):
        st.error(execution["error_message"])


def render_execution_replay_page(history: list[dict]) -> None:
    render_page_header(
        "Governança e rastreabilidade",
        "Execution Replay",
        "Reviva cada execução com certificado, timeline, qualidade, arquivos, métricas e evidências.",
    )
    available_certificates = []
    unavailable = []
    missing_evidence = set()
    for execution in history:
        execution_id = execution.get("execution_id")
        if not execution_id:
            continue
        try:
            evidence = read_evidence(execution_id)
        except (OSError, RuntimeError, ValueError):
            logger.exception(
                "Erro carregando certificado da execução %s",
                execution_id,
            )
            unavailable.append(execution_id)
            continue
        if evidence is not None:
            available_certificates.append(evidence)
        else:
            missing_evidence.add(execution_id)

    preferred_id = st.session_state.get("certificate_execution_id")
    if preferred_id in missing_evidence:
        historical_execution = next(
            (
                execution
                for execution in history
                if execution.get("execution_id") == preferred_id
            ),
            None,
        )
        if historical_execution is not None:
            _render_history_only_replay(historical_execution)
            return
    if unavailable:
        st.warning(
            f"Não foi possível verificar {len(unavailable)} certificado(s). "
            "Consulte os logs locais para detalhes."
        )
    if not available_certificates:
        st.info(
            "Ainda não há certificados disponíveis. Gere um certificado ao "
            "executar um projeto pela tela Execuções."
        )
        return

    selected_index = next(
        (
            index
            for index, evidence in enumerate(available_certificates)
            if evidence["execution_id"] == preferred_id
        ),
        0,
    )
    selected_execution_id = st.selectbox(
        "Selecionar execução certificada",
        options=[
            evidence["execution_id"] for evidence in available_certificates
        ],
        index=selected_index,
        format_func=lambda execution_id: next(
            (
                f"{evidence.get('project_name') or evidence.get('project_id', '-')} · "
                f"{_execution_timestamp(evidence)} · "
                f"{_certificate_status(evidence)[0]}"
                for evidence in available_certificates
                if evidence["execution_id"] == execution_id
            ),
            execution_id,
        ),
    )
    st.session_state["certificate_execution_id"] = selected_execution_id
    selected_evidence = next(
        evidence
        for evidence in available_certificates
        if evidence["execution_id"] == selected_execution_id
    )
    render_certificate(selected_evidence)
    _render_replay_details(selected_evidence)

    if st.button("Abrir histórico de execuções", icon=":material/history:"):
        st.session_state["pending_navigation"] = "Histórico"
        st.rerun()
