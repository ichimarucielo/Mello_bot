import logging
from datetime import datetime

import streamlit as st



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
    st.header("Histórico de execuções")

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

    st.dataframe(rows, use_container_width=True, hide_index=True)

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
