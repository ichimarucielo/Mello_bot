import logging

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================



logger = logging.getLogger(__name__)

from frontend.common import render_metric_card
from frontend.screens.history import render_execution_status

def render_home_page(history: list[dict], projects: dict) -> None:
    st.markdown(
        """
        <div class="hero">
            <div class="eyebrow">Automation intelligence platform</div>
            <h1>Transforme processos em automações.</h1>
            <p>Descreva um problema em linguagem natural. O MELLO AI estrutura a solução, cria o projeto e deixa sua equipe pronta para publicar.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        st.markdown("**Comece com uma ideia**")
        home_prompt = st.text_area(
            "Descreva o processo",
            placeholder="Recebo diariamente um relatório FS10N exportado do SAP e um relatório de Billing. Preciso identificar divergências.",
            height=120,
            key="home_prompt",
            label_visibility="collapsed",
        )
        action_col, example_col = st.columns([1, 1])
        with action_col:
            if st.button("🚀 Criar automação", type="primary", width="stretch"):
                if home_prompt.strip():
                    st.session_state["mello_ai_prompt"] = home_prompt
                    st.session_state["pending_navigation"] = "MELLO AI"
                    st.rerun()
                st.warning("Descreva o processo para começar.")
        with example_col:
            if st.button("📋 Ver exemplos", width="stretch"):
                st.session_state["pending_navigation"] = "MELLO AI"
                st.session_state["mello_ai_prompt"] = (
                    "Recebo diariamente um relatório FS10N exportado do SAP e um relatório de Billing. "
                    "Preciso conciliar os documentos e identificar divergências."
                )
                st.rerun()

    st.space("large")
    st.markdown('<div class="section-kicker">Visão executiva</div>', unsafe_allow_html=True)
    successful = sum(item.get("status") == "success" for item in history)
    success_rate = f"{round(successful / len(history) * 100)}%" if history else "—"
    metric_columns = st.columns(4)
    with metric_columns[0]:
        render_metric_card("Projetos criados", str(len(projects)), "Catálogo ativo")
    with metric_columns[1]:
        render_metric_card("Automações monitoradas", str(len(history)), "Histórico rastreável")
    with metric_columns[2]:
        render_metric_card("Taxa de sucesso", success_rate, "Execuções concluídas")
    with metric_columns[3]:
        render_metric_card("Outputs entregues", str(sum(len(item.get("outputs", [])) for item in history)), "Artefatos gerados")

    render_execution_status(history)

    st.space("large")
    st.markdown('<div class="section-kicker">Como funciona</div>', unsafe_allow_html=True)
    steps = [
        ("01", "Descreva o processo", "Conte o que acontece hoje, com suas palavras."),
        ("02", "MELLO AI analisa", "Entradas, saídas, viabilidade e complexidade."),
        ("03", "Projeto gerado", "Manifesto, README e ETL base prontos para evoluir."),
        ("04", "Monitore a automação", "Execuções, outputs e histórico em um só lugar."),
    ]
    step_columns = st.columns(4)
    for column, (number, title, copy) in zip(step_columns, steps):
        with column:
            st.markdown(
                f'<div class="step-card"><div class="step-number">{number}</div><div class="step-title">{title}</div><div class="step-copy">{copy}</div></div>',
                unsafe_allow_html=True,
            )
