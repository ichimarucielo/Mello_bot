import logging
from datetime import datetime

import streamlit as st

from frontend.common import render_page_header


# =============================================================================
# IMPORTS
# =============================================================================



logger = logging.getLogger(__name__)


def format_request_date(created_at: str | None) -> str:
    if not created_at:
        return "-"

    try:
        return datetime.fromisoformat(created_at).strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return str(created_at)


def render_requests_page(requests: list[dict]) -> None:
    render_page_header(
        "Central de entrada",
        "Solicitações",
        "Pedidos recebidos e organizados para virar automações de alto impacto.",
    )

    if not requests:
        st.info("Nenhuma solicitação encontrada.")
        return

    rows = [
        {
            "ID": request["id"],
            "Solicitante": request["title"],
            "Pedido": request["request"],
            "Projeto sugerido": request["suggested_project_id"] or "-",
            "Status": request["status"] or "-",
            "Data": format_request_date(request["created_at"]),
        }
        for request in requests
    ]
    st.caption(f"Mostrando {len(rows)} solicitação(ões).")
    st.dataframe(
        rows,
        hide_index=True,
        height=min(600, max(180, 38 * (len(rows) + 1))),
        column_config={
            "ID": st.column_config.NumberColumn("ID", width="small"),
            "Solicitante": st.column_config.TextColumn("Solicitante", width="medium"),
            "Pedido": st.column_config.TextColumn("Pedido", width="large"),
            "Projeto sugerido": st.column_config.TextColumn(
                "Projeto sugerido",
                width="medium",
            ),
            "Status": st.column_config.TextColumn("Status", width="small"),
            "Data": st.column_config.TextColumn("Data", width="medium"),
        },
    )
