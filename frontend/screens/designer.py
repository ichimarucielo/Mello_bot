import logging
import json
import re

import streamlit as st



# =============================================================================
# IMPORTS
# =============================================================================

from core.logger import log_automation_event
from core.models import Manifest, OperationStep
from core.orchestrator import Orchestrator
from core.pipeline_validator import PipelineValidator
from core.project_search import search_projects


logger = logging.getLogger(__name__)

from frontend.common import (
    call_ai_api,
    read_artifact,
    render_copy_button,
    render_page_header,
)

def render_project_discovery(projects: list[Manifest]) -> None:
    with st.container(border=True):
        st.subheader("Encontre automações parecidas", divider="blue")
        st.caption(
            "Busca local e gratuita em nomes, descrições, arquivos, colunas e entregas. "
            "Usa correspondência lexical e equivalências de termos, sem modelo de IA."
        )
        with st.form("project_discovery_form", border=False):
            query = st.text_input(
                "O que você quer automatizar?",
                placeholder="Ex.: comparar relatórios do SAP e da Prefeitura",
                key="project_discovery_query",
            )
            search_clicked = st.form_submit_button(
                "Buscar no catálogo",
                icon=":material/search:",
                type="primary",
            )

        if search_clicked:
            matches = search_projects(query, projects)
            st.session_state["project_discovery_results"] = [
                {
                    "project_id": match.project.id,
                    "matched_terms": match.matched_terms,
                }
                for match in matches
            ]
            st.session_state["project_discovery_has_searched"] = True

        if not st.session_state.get("project_discovery_has_searched"):
            return

        projects_by_id = {project.id: project for project in projects}
        results = st.session_state.get("project_discovery_results", [])
        if not results:
            st.info(
                "Nenhuma automação encontrada com esses termos. "
                "Tente descrever outros arquivos ou operações."
            )
            return

        st.caption(f"{len(results)} automação(ões) relacionada(s) encontrada(s).")
        for result in results:
            project = projects_by_id.get(result["project_id"])
            if project is None:
                continue
            with st.container(border=True):
                details, action = st.columns([3, 1])
                details.markdown(f"**{project.name}**")
                details.caption(
                    f"{project.category.title()} · {project.runtime}"
                )
                details.write(project.description[:240].strip())
                details.caption(
                    "Termos relacionados: "
                    + ", ".join(result["matched_terms"])
                )
                if action.button(
                    "Executar projeto",
                    icon=":material/play_arrow:",
                    width="stretch",
                    key=f"discover_project_{project.id}",
                ):
                    st.session_state["execution_project_id"] = project.id
                    st.session_state["pending_navigation"] = "Execuções"
                    st.rerun()


def render_mello_ai_page(projects: list[Manifest]) -> None:
    render_page_header(
        "Copiloto de automação",
        "ValidaAI Studio",
        "Descreva um processo. Receba uma automação estruturada para revisar, validar e publicar.",
    )
    render_project_discovery(projects)
    from frontend.v3_designer import render_library, render_v3_designer
    render_library()
    if st.session_state.get("mello_ai_manifest_data", {}).get("runtime") == "declarative":
        render_v3_designer(call_ai_api)
        return

    examples = {
        "SAP x Billing": (
            "Recebo diariamente um relatório FS10N exportado do SAP e um relatório "
            "de Billing. Preciso conciliar os documentos e gerar um Excel contendo "
            "conciliados, divergentes, apenas SAP e apenas Billing."
        ),
        "SAP x Prefeitura": (
            "Recebo relatórios do SAP e da Prefeitura. Preciso conciliar notas "
            "fiscais e gerar um relatório de divergências."
        ),
        "Antifraude": (
            "Recebo uma base de transações e preciso classificar registros "
            "suspeitos para análise antifraude."
        ),
        "Power BI Dataset": (
            "Recebo uma base operacional e preciso preparar um dataset para "
            "consumo no Power BI."
        ),
    }
    st.write("**Exemplos rápidos**")
    example_columns = st.columns(len(examples))
    for column, (label, example) in zip(example_columns, examples.items()):
        if column.button(label, width="stretch", key=f"ai_example_{label}"):
            st.session_state["mello_ai_prompt"] = example

    prompt = st.text_area(
        "Descreva o processo",
        key="mello_ai_prompt",
        height=180,
        placeholder=(
            "Recebo diariamente um relatório FS10N exportado do SAP e um relatório "
            "de Billing.\n\nPreciso conciliar os documentos e gerar um Excel "
            "contendo conciliados, divergentes, apenas SAP e apenas Billing."
        ),
    )
    if not prompt.strip():
        st.info("Descreva o processo ou escolha um exemplo rápido para começar.")
        return

    use_v3 = st.checkbox("Usar motor V3", value=True, key="mello_ai_use_v3")

    analysis_col, manifest_col, project_col = st.columns(3)
    with analysis_col:
        analyze_clicked = st.button(
            "🔍 Analisar Processo",
            type="primary",
            width="stretch",
        )
    with manifest_col:
        manifest_clicked = st.button(
            "📄 Gerar Manifesto",
            disabled=not bool(st.session_state.get("mello_ai_analysis")),
            width="stretch",
        )
    with project_col:
        validation = st.session_state.get("mello_ai_pipeline_validation", {})
        project_clicked = st.button(
            "🚀 Aprovar e gerar projeto",
            disabled=(
                not bool(st.session_state.get("mello_ai_approved"))
                or not validation.get("valid", False)
            ),
            width="stretch",
        )

    if analyze_clicked:
        log_automation_event("ai_analysis_requested")
        try:
            st.session_state["mello_ai_analysis"] = call_ai_api(
                "/ai/analyze", prompt, payload={"prompt": prompt, "runtime": "declarative" if use_v3 else "external"}
            )
            st.session_state["mello_ai_manifest_data"] = st.session_state[
                "mello_ai_analysis"
            ].get("manifest_data", {})
            st.session_state["mello_ai_pipeline_validation"] = st.session_state[
                "mello_ai_analysis"
            ].get("pipeline_validation", {})
            st.session_state["mello_ai_reviewed_inputs"] = [
                dict(item)
                for item in st.session_state["mello_ai_manifest_data"].get(
                    "required_files", []
                )
            ]
            st.session_state["mello_ai_approved"] = False
            st.session_state.pop("mello_ai_project", None)
            st.session_state.pop("mello_ai_manifest", None)
            for key in list(st.session_state):
                if key.startswith("mello_ai_input_"):
                    st.session_state.pop(key)
            st.success("Processo analisado com sucesso.")
            if use_v3:
                st.rerun()
        except RuntimeError as error:
            st.error(str(error))

    if manifest_clicked:
        log_automation_event("ai_manifest_requested")
        try:
            response = call_ai_api(
                "/ai/manifest",
                prompt,
                payload={
                    "prompt": prompt,
                    "manifest_data": st.session_state.get(
                        "mello_ai_manifest_data"
                    ),
                },
            )
            st.session_state["mello_ai_manifest"] = response["manifest"]
            st.success("Manifesto gerado com sucesso.")
        except (RuntimeError, KeyError) as error:
            st.error(f"Não foi possível gerar o manifesto: {error}")

    if project_clicked:
        log_automation_event("ai_project_creation_requested")
        try:
            response = call_ai_api(
                "/ai/create-project",
                prompt,
                payload={
                    "prompt": prompt,
                    "manifest_data": st.session_state.get(
                        "mello_ai_manifest_data"
                    ),
                    "approved": bool(
                        st.session_state.get("mello_ai_approved")
                    ),
                },
            )
            st.session_state["mello_ai_project"] = response
            st.success("✅ Projeto criado com sucesso")
        except RuntimeError as error:
            st.error(f"Não foi possível criar o projeto: {error}")

    analysis = st.session_state.get("mello_ai_analysis")
    if analysis:
        st.divider()
        st.subheader("Revisão do rascunho")
        st.caption(
            "Confira os documentos, colunas críticas e outputs antes de aprovar a geração."
        )
        project_review_col, category_review_col = st.columns(2)
        project_review_col.write(
            f"**Projeto sugerido**\n\n`{analysis.get('project_id', '-')}`"
        )
        category_review_col.write(
            f"**Nome**\n\n{analysis.get('project_name', '-')} · "
            f"{analysis.get('category', '-')}"
        )
        understanding = analysis.get("understanding", {})
        st.info(
            f"Entendimento: {understanding.get('document_count', len(analysis.get('inputs', [])))} documentos · "
            f"{understanding.get('operation_count', len(analysis.get('steps', [])))} operações · "
            f"{understanding.get('output_count', len(analysis.get('outputs', [])))} outputs"
        )
        manifest_data = st.session_state.get("mello_ai_manifest_data", {})
        execution_plan = analysis.get("execution_plan", {})
        if execution_plan:
            st.subheader("Execution Plan")
            st.caption(execution_plan.get("summary", "Plano de execução sugerido."))
            detected_pattern = execution_plan.get(
                "pattern",
                analysis.get("pattern", "generic"),
            )
            st.write(f"**Padrão detectado:** `{detected_pattern}`")
            pattern_reason = execution_plan.get("pattern_reason")
            if pattern_reason:
                st.caption(f"Motivo: {pattern_reason}")
            try:
                reviewed_manifest = Orchestrator.validate_manifest(manifest_data)
                manifest_yaml = Orchestrator.manifest_to_yaml(reviewed_manifest)
                manifest_error = None
            except Exception as error:
                manifest_yaml = ""
                manifest_error = str(error)
            export_plan_col, export_manifest_col = st.columns(2)
            export_plan_col.download_button(
                "Baixar Execution Plan (JSON)",
                data=json.dumps(execution_plan, ensure_ascii=False, indent=2),
                file_name=f"{analysis.get('project_id', 'mello')}_execution_plan.json",
                mime="application/json",
                key=f"execution_plan_download_{analysis.get('project_id', 'mello')}",
            )
            export_manifest_col.download_button(
                "Baixar Manifesto (YAML)",
                data=manifest_yaml,
                file_name=f"{analysis.get('project_id', 'mello')}_manifest.yaml",
                mime="application/yaml",
                disabled=manifest_error is not None,
                key=f"execution_manifest_download_{analysis.get('project_id', 'mello')}",
            )
            if manifest_error:
                st.caption(f"Manifesto ainda não exportável: {manifest_error}")
            intent_col, confidence_col, source_col = st.columns(3)
            intent_col.metric(
                "Intenção",
                execution_plan.get("intent", "Não identificada"),
            )
            confidence_col.metric(
                "Confiança",
                execution_plan.get("intent_confidence", "baixa").capitalize(),
            )
            source_col.metric(
                "Origem",
                ", ".join(execution_plan.get("intent_source", [])) or "nenhuma",
            )
            st.write(
                "**Resumo para aprovação**: "
                + execution_plan.get(
                    "intent_summary",
                    "O MELLO preparou um plano com base nas informações disponíveis.",
                )
            )
            plan_documents, plan_transformations = st.columns(2)
            with plan_documents:
                st.write("**Documentos identificados**")
                for document in execution_plan.get("documents", []):
                    st.write(
                        f"- `{document.get('id', '-')}`: "
                        f"{document.get('name', '-')} "
                        f"({document.get('source', '-')}, {document.get('format', '-')})"
                    )
            with plan_transformations:
                st.write("**Transformações**")
                decisions = execution_plan.get("decisions", [])
                transformations = decisions or execution_plan.get("transformations", [])
                source_labels = {
                    "prompt": "PROMPT",
                    "regra_da_plataforma": "PLATFORM",
                    "perfil": "PROFILE",
                    "confirmacao_humana": "HUMAN CONFIRMATION",
                }
                quality_rules = [
                    transformation
                    for transformation in transformations
                    if transformation.get("operation") in {"remove_nulls", "drop_nulls", "validate"}
                ]
                for transformation in transformations:
                    if transformation in quality_rules:
                        continue
                    parameters = transformation.get(
                        "parameters",
                        transformation.get("details", {}),
                    )
                    suffix = f" — {parameters}" if parameters else ""
                    sources = transformation.get("source", [])
                    origin = " + ".join(
                        source_labels.get(source, str(source).upper())
                        for source in sources
                    ) or "PENDING"
                    st.write(
                        f"`[{origin}]` "
                        f"{transformation.get('description', transformation.get('label', transformation.get('operation', '-')))}"
                        f"{suffix}"
                    )
                    st.caption(
                        f"Motivo: {transformation.get('reason', 'operação prevista no plano')} · "
                        f"Confiança: {transformation.get('confidence', 'baixa')}"
                    )
                    pending = transformation.get("pending_confirmation", [])
                    if pending:
                        st.warning("Pendente: " + ", ".join(pending))
                if quality_rules:
                    st.write("**Regras de qualidade**")
                    for rule in quality_rules:
                        parameters = rule.get("parameters", rule.get("details", {}))
                        if rule.get("operation") in {"remove_nulls", "drop_nulls"}:
                            st.write(
                                "- Remover registros com "
                                f"**{parameters.get('column', 'valor não informado')}** vazio"
                            )
                        else:
                            st.write("- Validar a qualidade dos dados")
            suggestions = execution_plan.get("suggestions", [])
            if suggestions:
                st.write("**Sugestões**")
                for suggestion_index, suggestion in enumerate(suggestions):
                    with st.container(border=True):
                        st.warning(
                            suggestion.get(
                                "message",
                                "O MELLO identificou uma possível operação opcional.",
                            )
                        )
                        st.caption(suggestion.get("reason", "Confirme antes de adicionar."))
                        parameters = suggestion.get("parameters", {})
                        candidate_columns = suggestion.get("candidate_columns", [])
                        candidate = parameters.get("group_by")
                        widget_key = (
                            f"mello_ai_group_suggestion_"
                            f"{analysis.get('project_id', 'project')}_{suggestion_index}"
                        )
                        if candidate_columns:
                            options = [""] + candidate_columns
                            selected_index = (
                                options.index(candidate)
                                if candidate in options
                                else 0
                            )
                            selected_column = st.selectbox(
                                "Coluna para agrupamento",
                                options,
                                index=selected_index,
                                format_func=lambda value: value or "Escolha uma coluna",
                                key=f"{widget_key}_column",
                            )
                        else:
                            selected_column = st.text_input(
                                "Coluna para agrupamento",
                                placeholder="Ex.: cliente",
                                key=f"{widget_key}_column",
                            ).strip()

                        if st.button(
                            "Confirmar e adicionar agrupamento",
                            disabled=not selected_column,
                            key=f"{widget_key}_confirm",
                        ):
                            steps = list(
                                manifest_data.get("steps")
                                or analysis.get("steps", [])
                            )
                            steps.append(
                                {
                                    "type": "aggregate",
                                    "description": "Agrupamento confirmado pelo usuário.",
                                    "group_by": selected_column,
                                    "confidence": "alta",
                                    "pending_confirmation": [],
                                }
                            )
                            canonical_steps = [
                                OperationStep.model_validate(step).model_dump(
                                    mode="json"
                                )
                                for step in steps
                            ]
                            manifest_data["steps"] = steps
                            manifest_data["pipeline"] = {
                                "operations": canonical_steps
                            }
                            analysis["steps"] = canonical_steps
                            analysis["manifest_data"] = manifest_data
                            understanding = dict(analysis.get("understanding", {}))
                            understanding["operations"] = [
                                OperationStep.model_validate(step).operation
                                for step in steps
                            ]
                            understanding["operation_count"] = len(steps)
                            analysis["understanding"] = understanding
                            execution_plan["suggestions"] = [
                                item
                                for index, item in enumerate(suggestions)
                                if index != suggestion_index
                            ]
                            decisions = list(execution_plan.get("decisions", []))
                            decisions.append(
                                {
                                    "operation": "aggregate",
                                    "parameters": {"group_by": selected_column},
                                    "confidence": "alta",
                                    "source": ["confirmacao_humana"],
                                    "reason": "Adicionado após confirmação humana.",
                                    "pending_confirmation": [],
                                }
                            )
                            execution_plan["decisions"] = decisions
                            execution_plan["summary"] = (
                                f"{analysis.get('project_name', 'Projeto')}: "
                                f"{len(execution_plan.get('documents', []))} documento(s), "
                                f"{len(steps)} transformação(ões) e "
                                f"{len(analysis.get('outputs', []))} output(s)."
                            )
                            analysis["execution_plan"] = execution_plan
                            st.session_state["mello_ai_analysis"] = analysis
                            st.session_state["mello_ai_manifest_data"] = manifest_data
                            st.session_state["mello_ai_approved"] = False
                            st.rerun()
            pending_questions = execution_plan.get("open_questions", [])
            if pending_questions:
                st.warning("**Pendências**\n\n" + "\n".join(f"- {item}" for item in pending_questions))
            risks = execution_plan.get("risks", [])
            if risks:
                st.error("**Riscos**\n\n" + "\n".join(f"- {item}" for item in risks))
            st.write("**Outputs**")
            workbook_sheets = manifest_data.get("workbook_sheets", [])
            if manifest_data.get("output_mode") == "workbook" and workbook_sheets:
                st.write(f"**Workbook:** `{manifest_data.get('workbook_name', 'resultado.xlsx')}`")
                st.write("**Abas**")
                for sheet in workbook_sheets:
                    st.write(f"- {sheet.rsplit('.', 1)[0].replace('_', ' ').title()}")
            else:
                output_details = execution_plan.get("output_details", [])
                if output_details:
                    for output in output_details:
                        st.write(f"- **{output.get('name', '-')}**: {output.get('reason', 'output previsto')}")
                else:
                    st.write(", ".join(execution_plan.get("outputs", [])) or "Nenhum output definido.")
        edited_project_name = st.text_input(
            "Nome do projeto",
            value=manifest_data.get("name", analysis.get("project_name", "")),
            key="mello_ai_project_name_editor",
        )
        manifest_data["name"] = edited_project_name
        diagnostic_col, viability_col, complexity_col = st.columns(3)
        diagnostic_col.info(analysis.get("diagnostic", "Sem diagnóstico."))
        viability_col.success(analysis.get("viability", "Viabilidade não informada."))
        complexity_col.warning(
            f"Complexidade: {analysis.get('complexity', 'não informada')}"
        )
        input_col, output_col = st.columns(2)
        with input_col:
            st.write("**Confirmar inputs**")
            st.caption(
                "Edite cada documento, remova sugestões incorretas ou adicione o que faltou."
            )
            reviewed_inputs = st.session_state.setdefault(
                "mello_ai_reviewed_inputs",
                [dict(item) for item in manifest_data.get("required_files", [])],
            )
            updated_inputs = []
            input_errors = []
            input_formats = ["xlsx", "csv", "xls", "json"]
            for index, input_file in enumerate(reviewed_inputs):
                input_key = re.sub(
                    r"[^a-z0-9]+",
                    "_",
                    str(input_file.get("id", f"input_{index}")).lower(),
                ).strip("_") or f"input_{index}"
                with st.container(border=True):
                    title_col, remove_col = st.columns([5, 1])
                    title_col.write(
                        f"**Documento {index + 1}:** "
                        f"{input_file.get('display_name', 'Sem nome')}"
                    )
                    remove_clicked = remove_col.button(
                        "Remover",
                        icon=":material/delete:",
                        key=f"mello_ai_input_remove_{input_key}",
                        width="stretch",
                    )
                    if remove_clicked:
                        reviewed_inputs.pop(index)
                        for key in list(st.session_state):
                            if key.startswith("mello_ai_input_"):
                                st.session_state.pop(key)
                        st.session_state["mello_ai_approved"] = False
                        st.rerun()
                    id_col, name_col, format_col = st.columns([2, 3, 2])
                    raw_id = id_col.text_input(
                        "ID",
                        value=input_file.get("id", ""),
                        key=f"mello_ai_input_id_{input_key}",
                    )
                    display_name = name_col.text_input(
                        "Nome",
                        value=input_file.get("display_name", ""),
                        key=f"mello_ai_input_name_{input_key}",
                    )
                    current_format = next(
                        iter(input_file.get("accepted_extensions", [])),
                        "xlsx",
                    )
                    format_index = (
                        input_formats.index(current_format)
                        if current_format in input_formats
                        else 0
                    )
                    extension = format_col.selectbox(
                        "Formato",
                        options=input_formats,
                        index=format_index,
                        key=f"mello_ai_input_format_{input_key}",
                    )
                    critical_columns = st.text_input(
                        "Colunas críticas",
                        value=", ".join(input_file.get("critical_columns", [])),
                        placeholder="Ex.: cnpj, valor",
                        key=f"mello_ai_input_columns_{input_key}",
                    )
                    input_id = re.sub(
                        r"[^a-z0-9]+", "_", raw_id.lower()
                    ).strip("_")
                    if not input_id or not display_name.strip():
                        input_errors.append("Cada input precisa de ID e nome.")
                        continue
                    updated_inputs.append(
                        {
                            "id": input_id,
                            "display_name": display_name.strip(),
                            "cli_argument": f"--{input_id.replace('_', '-')}",
                            "accepted_extensions": [extension],
                            "critical_columns": [
                                column.strip()
                                for column in critical_columns.split(",")
                                if column.strip()
                            ],
                            "required_columns": input_file.get(
                                "required_columns", []
                            ),
                        }
                    )
            st.write("**Adicionar documento**")
            with st.form("mello_ai_add_input", border=False, clear_on_submit=True):
                new_id_col, new_name_col, new_format_col = st.columns([2, 3, 2])
                new_id = new_id_col.text_input(
                    "ID do documento",
                    placeholder="metas_comerciais",
                )
                new_name = new_name_col.text_input(
                    "Nome do documento",
                    placeholder="Metas Comerciais",
                )
                new_extension = new_format_col.selectbox(
                    "Formato do documento",
                    options=input_formats,
                )
                new_critical_columns = st.text_input(
                    "Colunas críticas do documento",
                    placeholder="Ex.: regiao, meta",
                )
                add_document = st.form_submit_button(
                    "Adicionar documento",
                    icon=":material/add:",
                    width="stretch",
                )
            if add_document:
                new_input_id = re.sub(
                    r"[^a-z0-9]+", "_", new_id.lower()
                ).strip("_")
                existing_ids = {item["id"] for item in updated_inputs}
                if not new_input_id or not new_name.strip():
                    st.error("Informe o ID e o nome do documento para adicioná-lo.")
                elif new_input_id in existing_ids:
                    st.error("Já existe um documento com esse ID.")
                else:
                    reviewed_inputs.append(
                        {
                            "id": new_input_id,
                            "display_name": new_name.strip(),
                            "cli_argument": f"--{new_input_id.replace('_', '-')}",
                            "accepted_extensions": [new_extension],
                            "critical_columns": [
                                column.strip()
                                for column in new_critical_columns.split(",")
                                if column.strip()
                            ],
                            "required_columns": [],
                        }
                    )
                    st.session_state["mello_ai_approved"] = False
                    st.rerun()
            if updated_inputs != reviewed_inputs:
                st.session_state["mello_ai_approved"] = False
                st.session_state["mello_ai_reviewed_inputs"] = updated_inputs
            if not updated_inputs:
                input_errors.append("Confirme pelo menos um input para criar o projeto.")
            if len({item["id"] for item in updated_inputs}) != len(updated_inputs):
                input_errors.append("Os IDs dos inputs precisam ser únicos.")
            manifest_data["required_files"] = updated_inputs
        with output_col:
            output_mode = st.radio(
                "Formato de entrega",
                options=["separate", "workbook"],
                format_func=lambda value: (
                    "Outputs separados"
                    if value == "separate"
                    else "Workbook único com abas"
                ),
                index=(
                    1
                    if manifest_data.get("output_mode") == "workbook"
                    else 0
                ),
                key="mello_ai_output_mode",
                horizontal=True,
            )
            manifest_data["output_mode"] = output_mode
            if output_mode == "separate":
                st.write("**Arquivos de saída editáveis**")
                edited_outputs = st.data_editor(
                    [
                        {"output": output}
                        for output in manifest_data.get(
                            "outputs", analysis.get("outputs", [])
                        )
                    ],
                    num_rows="dynamic",
                    width="stretch",
                    hide_index=True,
                    key="mello_ai_outputs_editor",
                )
                output_rows = (
                    edited_outputs.to_dict(orient="records")
                    if hasattr(edited_outputs, "to_dict")
                    else edited_outputs
                )
                manifest_data["outputs"] = [
                    row["output"].strip()
                    for row in output_rows
                    if row.get("output") and row["output"].strip()
                ]
                manifest_data.pop("workbook_sheets", None)
                manifest_data.pop("workbook_name", None)
            else:
                st.write("**Workbook e abas**")
                workbook_name = st.text_input(
                    "Nome do workbook",
                    value=manifest_data.get(
                        "workbook_name",
                        "relatorio_analitico.xlsx",
                    ),
                    key="mello_ai_workbook_name",
                )
                manifest_data["workbook_name"] = (workbook_name or "").strip()
                st.write("**Nomes das abas**")
                st.caption(
                    "Renomeie, remova ou adicione abas. Cada nome deve ser único e ter até 31 caracteres."
                )
                sheet_rows = st.data_editor(
                    [
                        {"aba": sheet}
                        for sheet in (
                            manifest_data.get("workbook_sheets")
                            or analysis.get("outputs", [])
                        )
                    ],
                    num_rows="dynamic",
                    width="stretch",
                    hide_index=True,
                    key="mello_ai_workbook_sheets_editor",
                )
                if isinstance(sheet_rows, list):
                    sheet_records = sheet_rows
                else:
                    sheet_records = sheet_rows.to_dict(orient="records")
                workbook_sheets = [
                    row["aba"].strip()
                    for row in sheet_records
                    if row.get("aba") and row["aba"].strip()
                ]
                invalid_sheet_names = [
                    name
                    for name in workbook_sheets
                    if len(name) > 31 or re.search(r"[\\/*?:\[\]]", name)
                ]
                duplicate_sheet_names = len(
                    {name.casefold() for name in workbook_sheets}
                ) != len(workbook_sheets)
                if invalid_sheet_names:
                    input_errors.append(
                        "Nomes de abas devem ter até 31 caracteres e não podem "
                        "conter \\, /, ?, *, :, [ ou ]."
                    )
                if duplicate_sheet_names:
                    input_errors.append("Os nomes das abas precisam ser únicos.")
                if not workbook_sheets:
                    input_errors.append("O workbook precisa ter pelo menos uma aba.")
                if not manifest_data["workbook_name"]:
                    input_errors.append("Informe o nome do arquivo workbook.")
                manifest_data["workbook_sheets"] = workbook_sheets
                manifest_data["outputs"] = (
                    [manifest_data["workbook_name"]]
                    if manifest_data["workbook_name"]
                    else []
                )
        pipeline_validation = PipelineValidator.validate(manifest_data)
        if input_errors:
            pipeline_validation = {
                **pipeline_validation,
                "valid": False,
                "errors": pipeline_validation["errors"] + input_errors,
            }
        st.session_state["mello_ai_pipeline_validation"] = pipeline_validation
        st.write("**Validação do pipeline**")
        if pipeline_validation["valid"]:
            st.success(
                f"Pipeline consistente: {pipeline_validation['input_count']} documentos, "
                f"{pipeline_validation['step_count']} operações e "
                f"{pipeline_validation['output_count']} outputs."
            )
        else:
            for error in pipeline_validation["errors"]:
                st.error(error)
        st.write("**Pipeline draft**")
        edited_steps = st.data_editor(
            manifest_data.get("steps", analysis.get("steps", [])),
            num_rows="dynamic",
            width="stretch",
            hide_index=True,
            key="mello_ai_steps_editor",
        )
        manifest_data["steps"] = (
            edited_steps.to_dict(orient="records")
            if hasattr(edited_steps, "to_dict")
            else edited_steps
        )
        pipeline_validation = PipelineValidator.validate(manifest_data)
        if input_errors:
            pipeline_validation = {
                **pipeline_validation,
                "valid": False,
                "errors": pipeline_validation["errors"] + input_errors,
            }
        st.session_state["mello_ai_pipeline_validation"] = pipeline_validation
        st.session_state["mello_ai_manifest_data"] = manifest_data
        st.divider()
        approved = st.checkbox(
            "Aprovo este rascunho para gerar o projeto",
            disabled=not pipeline_validation["valid"],
            key="mello_ai_approved",
        )
        if approved:
            st.success("Rascunho aprovado. A geração do projeto está liberada.")

    manifest = st.session_state.get("mello_ai_manifest")
    if manifest:
        st.divider()
        st.subheader("Manifesto gerado")
        st.code(manifest, language="yaml")
        render_copy_button(manifest)

    project = st.session_state.get("mello_ai_project")
    if project:
        st.divider()
        st.subheader("Artefatos do projeto")
        st.success("✅ Projeto criado com sucesso")
        details = st.columns(3)
        details[0].write(f"**Project ID**\n\n`{project.get('project_id', '-')}`")
        details[1].write(f"**Project Path**\n\n`{project.get('project_path', '-')}`")
        details[2].write(f"**Status**\n\n`{project.get('status', '-')}`")

        manifest_content = read_artifact(
            project.get("manifest_path"),
            manifest or "Manifesto não disponível.",
        )
        readme_content = read_artifact(
            project.get("readme_path"),
            "README não disponível.",
        )
        main_content = read_artifact(
            project.get("entrypoint_path"),
            "Entrypoint não disponível.",
        )
        manifest_tab, readme_tab, main_tab = st.tabs(
            ["manifest.yaml", "README.md", "main.py"]
        )
        with manifest_tab:
            st.code(manifest_content, language="yaml")
        with readme_tab:
            st.code(readme_content, language="markdown")
        with main_tab:
            st.code(main_content, language="python")
