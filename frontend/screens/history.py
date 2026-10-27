import json
import logging
from datetime import datetime

import streamlit as st

from core.evidence_service import read_evidence
from frontend.common import render_page_header
from frontend.quality_ui import render_quality_report


# =============================================================================
# IMPORTS
# =============================================================================



logger = logging.getLogger(__name__)


def render_execution_status(history: list[dict]) -> None:
    successful = sum(execution.get("status") == "success" for execution in history)
    failed = [
        execution
        for execution in history
        if execution.get("status") in {"failed", "error"}
    ]
    running = sum(execution.get("status") == "running" for execution in history)

    st.subheader("Execuções")
    st.caption("Contagens das últimas 100 execuções registradas.")
    status_columns = st.columns(3)
    status_columns[0].metric("Sucesso", successful)
    status_columns[1].metric("Falha", len(failed))
    status_columns[2].metric("Em andamento", running)

    if failed:
        latest_failure = max(
            failed,
            key=lambda execution: str(
                execution.get("finished_at")
                or execution.get("started_at")
                or execution.get("end_time")
                or ""
            ),
        )
        st.warning(
            f"Última falha: {latest_failure.get('project_id', '-')} · "
            f"{format_execution_date(latest_failure)}"
        )
        if latest_failure.get("error_message"):
            st.caption(latest_failure["error_message"])
    else:
        st.caption("Nenhuma falha registrada no histórico.")


def format_execution_status(status: str) -> str:
    return {
        "success": "✅ Sucesso",
        "partial_success": "⚠ Parcial",
        "partial": "⚠ Parcial",
        "failed": "❌ Falha",
        "error": "❌ Falha",
    }.get(status, f"⚠ {status}")


def format_execution_date(execution: dict) -> str:
    raw_date = execution.get(
        "finished_at",
        execution.get("end_time", ""),
    )

    if not raw_date:
        return "-"

    try:
        return datetime.fromisoformat(raw_date).strftime(
            "%d/%m/%Y %H:%M"
        )
    except (TypeError, ValueError):
        return str(raw_date)


def render_history_page(history: list[dict]) -> None:
    render_page_header(
        "Rastreabilidade",
        "Histórico de execuções",
        "Uma visão clara de cada execução, resultado e arquivo entregue.",
    )

    if not history:
        st.info("Nenhuma execução encontrada.")
        return

    rows = []
    for execution in history:
        status = execution.get("status", "-")
        rows.append(
            {
                "Projeto": execution.get("project_id", "-"),
                "Status": format_execution_status(status),
                "Tempo (s)": execution.get("duration_seconds", "-"),
                "Data": format_execution_date(execution),
                "Execução": execution.get("execution_id", "-"),
            }
        )

    st.dataframe(rows, width="stretch", hide_index=True)

    selected_index = st.selectbox(
        "Ver detalhes da execução",
        options=range(len(history)),
        format_func=lambda index: (
            f"{history[index].get('project_id', '-')} · "
            f"{format_execution_date(history[index])} · "
            f"{format_execution_status(history[index].get('status', '-'))}"
        ),
    )
    selected_execution = history[selected_index]

    st.subheader("Detalhes da execução")
    detail_project, detail_status, detail_duration = st.columns(3)
    detail_project.metric(
        "Projeto",
        selected_execution.get("project_id", "-"),
    )
    detail_status.metric(
        "Status",
        format_execution_status(selected_execution.get("status", "-")),
    )
    detail_duration.metric(
        "Duração",
        f"{selected_execution.get('duration_seconds', '-')}s",
    )
    st.write(
        f"**Execution ID:** `{selected_execution.get('execution_id', '-')}`"
    )

    outputs = selected_execution.get("outputs", [])
    st.write("**Outputs:**")
    if outputs:
        for output in outputs:
            st.write(f"- {output}")
    else:
        st.caption("Nenhum output registrado.")

    execution_id = selected_execution.get("execution_id")
    if not execution_id:
        return

    st.subheader("Evidence Center")
    try:
        evidence = read_evidence(execution_id)
    except (OSError, RuntimeError, ValueError) as error:
        logger.exception("Erro carregando evidências da execução %s", execution_id)
        st.error(f"Não foi possível carregar as evidências: {error}")
        return

    if evidence is None:
        st.caption(
            "Não há pacote de evidências para esta execução. "
            "Execuções anteriores ao Evidence Center não possuem hashes registrados."
        )
        return

    if st.button(
        "Abrir Execution Replay",
        icon=":material/verified_user:",
    ):
        st.session_state["certificate_execution_id"] = execution_id
        st.session_state["pending_navigation"] = "Execution Replay"
        st.rerun()

    st.caption(
        f"Registro local criado em {evidence['recorded_at']}. "
        "Os hashes SHA-256 permitem conferir a integridade dos arquivos."
    )
    if evidence.get("fingerprint"):
        st.caption("Execution fingerprint")
        st.code(evidence["fingerprint"], language=None)
    if evidence.get("quality"):
        render_quality_report(evidence["quality"])

    evidence_columns = st.columns(2)
    for column, title, files in (
        (evidence_columns[0], "Entradas", evidence["inputs"]),
        (evidence_columns[1], "Saídas", evidence["outputs"]),
    ):
        column.markdown(f"**{title} · {len(files)} arquivo(s)**")
        for file in files:
            column.caption(
                f"{file['name']} · {file['size_bytes']:,} bytes".replace(",", ".")
            )
            column.code(file["sha256"], language=None)

    st.download_button(
        "Exportar evidências (JSON)",
        data=json.dumps(evidence, ensure_ascii=False, indent=2),
        file_name=f"evidencias_{execution_id}.json",
        mime="application/json",
        icon=":material/verified:",
        key=f"history_evidence_{execution_id}",
    )
