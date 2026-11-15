"""Entrada conversacional do workspace, apoiada no catálogo local."""
import streamlit as st

from core.project_search import search_projects
from frontend.common import render_metric_card


def _open_project(project_id=None, request=None):
    if project_id:
        st.session_state["execution_project_id"] = project_id
    if request:
        st.session_state["copilot_request"] = request
    st.session_state["pending_navigation"] = "Execuções"
    st.rerun()


def render_home_page(history, projects):
    st.markdown('''<div class="cp-welcome"><div class="cp-orb">VA</div>
        <div class="cp-kicker">Seu copiloto financeiro</div>
        <h1>O que vamos<br>conferir hoje?</h1>
        <p>Do primeiro documento ao último detalhe.<br>Escolha uma análise ou conte o que precisa conferir.</p></div>''', unsafe_allow_html=True)
    _, center, _ = st.columns([1, 9, 1])
    with center:
        with st.container(border=True):
            query = st.chat_input("Ex.: quero conciliar SAP e Prefeitura…", key="home_copilot_prompt")
            st.caption("Encontre uma automação no catálogo ou leve uma nova ideia ao Studio.")
        shortcuts = st.columns(3)
        if shortcuts[0].button("Conciliar SAP × Prefeitura", icon=":material/compare_arrows:", width="stretch"):
            preferred = next((key for key in ("ia_quarteto", "sap_prefeitura_piloto") if key in projects), None)
            _open_project(preferred, "Quero conciliar os documentos do SAP e da Prefeitura.")
        if shortcuts[1].button("Analisar documentos", icon=":material/attach_file:", width="stretch"):
            _open_project(request="Quais documentos preciso enviar?")
        if shortcuts[2].button("Entender uma divergência", icon=":material/manage_search:", width="stretch"):
            _open_project("ia_quarteto" if "ia_quarteto" in projects else None,
                          "Quero entender as divergências da conciliação.")
        if query:
            st.session_state["home_copilot_query"] = query
        query = st.session_state.get("home_copilot_query")
        if query:
            with st.chat_message("user"):
                st.write(query)
            matches = search_projects(query, list(projects.values()), limit=3)
            with st.chat_message("assistant", avatar=":material/auto_awesome:"):
                if matches:
                    st.write("Encontrei estas automações no catálogo. Escolha uma para revisar as entradas e o plano.")
                    for match in matches:
                        if st.button(match.project.name, key=f"home_match_{match.project.id}", icon=":material/arrow_forward:", width="stretch"):
                            _open_project(match.project.id, query)
                else:
                    st.write("Não encontrei uma automação correspondente no catálogo. Podemos estruturar essa ideia no Studio.")
                if st.button("Desenhar uma nova automação", icon=":material/auto_awesome:"):
                    st.session_state["mello_ai_prompt"] = query
                    st.session_state["pending_navigation"] = "MELLO AI"
                    st.rerun()
        st.markdown('<div class="cp-section">Seu workspace em movimento</div>', unsafe_allow_html=True)
        success = sum(item.get("status") == "success" for item in history)
        metrics = st.columns(3)
        with metrics[0]:
            render_metric_card("Automações disponíveis", str(len(projects)), "Catálogo do workspace")
        with metrics[1]:
            render_metric_card("Execuções concluídas", str(success), "Últimos registros carregados")
        with metrics[2]:
            render_metric_card("Taxa de sucesso", f"{success / len(history):.0%}" if history else "—", "Sobre o histórico carregado")
        st.caption("O assistente orienta a partir do catálogo e das evidências locais. Os cálculos seguem as regras de cada automação.")
