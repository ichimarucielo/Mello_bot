import logging
from datetime import datetime

import streamlit as st

from core.health_service import HealthService
from core.orchestrator import Orchestrator

from frontend.common import render_page_header

logger = logging.getLogger(__name__)


def _metric_value(value: float | int | None, suffix: str = "") -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.1f}{suffix}"
    return f"{value}{suffix}"


def _timestamp_label(timestamp: str | None) -> str:
    if not timestamp:
        return "Data não registrada"
    try:
        return datetime.fromisoformat(timestamp).strftime("%d/%m/%Y · %H:%M:%S")
    except (TypeError, ValueError):
        return str(timestamp)


def _status_label(status: str | None) -> str:
    return {
        "success": "Sucesso",
        "partial": "Parcial",
        "partial_success": "Parcial",
        "failed": "Falha",
        "error": "Falha",
        "running": "Em andamento",
        "pending": "Pendente",
    }.get(str(status).lower(), status or "Não registrado")


def render_health_center_page(projects: list) -> None:
    render_page_header(
        "Observabilidade operacional",
        "Health Center",
        "Confiabilidade, performance, qualidade e volume consolidados do histórico real.",
    )
    try:
        project_metrics = HealthService.project_metrics(projects)
    except Exception as error:
        logger.exception("Não foi possível consolidar os indicadores do Health Center.")
        st.error(f"Não foi possível carregar os indicadores históricos: {error}")
        return

    if not project_metrics:
        st.info("Nenhum projeto ou execução foi encontrado no histórico.")
        return

    overview = [
        {
            "Projeto": item["project_name"],
            "Execuções": item["executions_total"],
            "Taxa de sucesso": _metric_value(item["success_rate"], "%"),
            "Tempo médio": _metric_value(item["average_duration_seconds"], " s"),
            "Quality Score médio": _metric_value(item["average_quality_score"]),
            "Último status": _status_label(
                (item.get("latest_execution") or {}).get("status")
            ),
        }
        for item in project_metrics
    ]
    with st.container(border=True):
        st.markdown("**Visão por projeto**")
        st.dataframe(overview, hide_index=True, width="stretch")

    project_index = st.selectbox(
        "Projeto",
        options=range(len(project_metrics)),
        format_func=lambda index: (
            f"{project_metrics[index]['project_name']} · "
            f"{project_metrics[index]['project_id']}"
        ),
    )
    metrics = project_metrics[project_index]

    st.subheader("Confiabilidade", divider="blue")
    reliability_columns = st.columns(4)
    reliability_columns[0].metric(
        "Execuções totais", metrics["executions_total"], border=True
    )
    reliability_columns[1].metric(
        "Com sucesso", metrics["successful_executions"], border=True
    )
    reliability_columns[2].metric(
        "Com falha", metrics["failed_executions"], border=True
    )
    reliability_columns[3].metric(
        "Taxa de sucesso",
        _metric_value(metrics["success_rate"], "%"),
        border=True,
    )
    st.caption(
        "Taxa calculada como sucessos ÷ todas as execuções registradas; "
        "status parcial ou em andamento permanece no total."
    )

    st.subheader("Performance", divider="blue")
    performance_columns = st.columns(3)
    performance_columns[0].metric(
        "Tempo médio",
        _metric_value(metrics["average_duration_seconds"], " s"),
        border=True,
    )
    performance_columns[1].metric(
        "Tempo mínimo",
        _metric_value(metrics["minimum_duration_seconds"], " s"),
        border=True,
    )
    performance_columns[2].metric(
        "Tempo máximo",
        _metric_value(metrics["maximum_duration_seconds"], " s"),
        border=True,
    )
    st.caption("Tempos calculados somente a partir de duration_seconds disponível no histórico.")

    st.subheader("Qualidade", divider="blue")
    quality_columns = st.columns(5)
    quality_columns[0].metric(
        "Score médio",
        _metric_value(metrics["average_quality_score"]),
        border=True,
    )
    quality_columns[1].metric(
        "Último score",
        _metric_value(metrics["last_quality_score"]),
        border=True,
    )
    quality_columns[2].metric("Aprovações", metrics["approvals"], border=True)
    quality_columns[3].metric("Reprovações", metrics["rejections"], border=True)
    quality_columns[4].metric("Em revisão", metrics["reviews"], border=True)
    st.caption("Scores e status de certificado contam somente evidências disponíveis e válidas.")

    st.subheader("Volume operacional", divider="blue")
    volume_columns = st.columns(2)
    volume_columns[0].metric(
        "Inputs processados", metrics["inputs_processed"], border=True
    )
    volume_columns[1].metric(
        "Outputs gerados", metrics["outputs_generated"], border=True
    )
    st.caption(
        "Contagem de arquivos registrados; não representa linhas ou registros de negócio."
    )

    st.subheader("Última execução", divider="blue")
    latest = metrics.get("latest_execution")
    if latest is None:
        st.info("Este projeto ainda não possui execuções no histórico.")
        return

    with st.container(border=True):
        latest_columns = st.columns([1.2, 1.2, 2, 1])
        latest_columns[0].markdown("**Data**")
        latest_columns[0].write(_timestamp_label(latest.get("timestamp")))
        latest_columns[1].markdown("**Status**")
        latest_columns[1].write(_status_label(latest.get("status")))
        latest_columns[2].markdown("**Execution ID**")
        latest_columns[2].code(latest.get("execution_id") or "Não registrado")
        with latest_columns[3]:
            if latest.get("execution_id") and st.button(
                "Abrir Replay",
                icon=":material/history:",
                key=f"health_replay_{latest['execution_id']}",
            ):
                st.session_state["certificate_execution_id"] = latest["execution_id"]
                st.session_state["pending_navigation"] = "Execution Replay"
                st.rerun()


def render_health_page() -> None:
    render_page_header(
        "Observabilidade",
        "Saúde da plataforma",
        "Acompanhe a integridade dos contratos, projetos e entregas.",
    )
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
