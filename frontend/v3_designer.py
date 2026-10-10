"""Streamlit review flow for V3 contracts; legacy editing stays isolated."""

import copy
import json

import streamlit as st

from core.contract_library import list_contracts, load_contract, operation_rows, apply_operation_rows
from core.manifest_generator import ManifestGenerator
from core.pipeline_operations import OPERATIONS
from core.pipeline_validator import PipelineValidator


def use_contract(data):
    st.session_state["mello_ai_manifest_data"] = copy.deepcopy(data)
    st.session_state["mello_ai_prompt"] = data.get("description", "Revisar contrato V3")
    st.session_state["mello_ai_analysis"] = {"manifest_data": data, "project_id": data["id"]}
    st.session_state["mello_ai_pipeline_validation"] = PipelineValidator.validate(data)
    st.session_state["mello_ai_approved"] = False
    st.session_state["mello_v3_epoch"] = st.session_state.get("mello_v3_epoch", 0) + 1
    st.session_state.pop("mello_ai_project", None)


def render_library():
    with st.expander("Biblioteca de automações e importação de YAML"):
        contracts = list_contracts()
        labels = {item["id"]: item["name"] for item in contracts}
        selected = st.selectbox("Modelo de automação", options=list(labels), format_func=labels.get, key="mello_v3_library")
        st.caption("O modelo é um ponto de partida. Revise colunas, chaves, fórmulas e arquivos de saída.")
        if st.button("Usar modelo", key="mello_v3_use_model"):
            use_contract(load_contract(selected))
            st.rerun()
        uploaded = st.file_uploader("Importar contrato V3", type=["yaml", "yml"], key="mello_v3_upload")
        if uploaded and st.button("Abrir contrato", key="mello_v3_open_upload"):
            try:
                manifest = ManifestGenerator.validate_yaml(uploaded.getvalue().decode("utf-8-sig"))
                if manifest.runtime != "declarative":
                    raise ValueError("Importe um contrato com runtime declarative.")
                use_contract(manifest.model_dump(mode="json"))
                st.rerun()
            except (ValueError, UnicodeError) as error:
                st.error(str(error))


def records(value):
    return value.to_dict(orient="records") if hasattr(value, "to_dict") else value


def render_v3_designer(call_api):
    data = copy.deepcopy(st.session_state["mello_ai_manifest_data"])
    epoch = st.session_state.get("mello_v3_epoch", 0)
    prefix = f"mello_v3_{epoch}"
    st.subheader("Revisar automação")
    st.caption("Edite as entradas e cada etapa. Origem e destino identificam os dados que a etapa recebe e produz. Valide as alterações antes de publicar.")
    with st.form(f"{prefix}_review"):
        id_col, name_col = st.columns(2)
        project_id = id_col.text_input("ID do projeto", value=data["id"])
        name = name_col.text_input("Nome do projeto", value=data["name"])
        st.write("**Entradas**")
        input_rows = [{"id": item["id"], "name": item["display_name"],
                       "formats": ",".join(item["accepted_extensions"]),
                       "required_columns": json.dumps(item["required_columns"], ensure_ascii=False),
                       "critical_columns": json.dumps(item.get("critical_columns", []), ensure_ascii=False),
                       "dtypes": json.dumps(item.get("dtypes", {}), ensure_ascii=False),
                       "read_options": json.dumps(item.get("read_options", {}), ensure_ascii=False),
                       "cli_argument": item.get("cli_argument") or ""}
                      for item in data["required_files"]]
        inputs = st.data_editor(input_rows, num_rows="dynamic", hide_index=True, width="stretch", key=f"{prefix}_inputs")
        st.write("**Etapas e destinos**")
        st.caption('Parâmetros aceitam JSON, por exemplo {"column":"saldo","formula":"aberto - recebido"}. Confirme as etapas sugeridas depois de revisar suas regras.')
        stages = st.data_editor(operation_rows(data), num_rows="dynamic", hide_index=True, width="stretch", key=f"{prefix}_operations",
                                column_config={"operation": st.column_config.SelectboxColumn("Operação", options=sorted(OPERATIONS)),
                                               "source": "Origem", "target": "Destino", "parameters": "Parâmetros (JSON)",
                                               "confirmed": st.column_config.CheckboxColumn("Regra conferida")})
        st.write("**Arquivos de saída**")
        outputs = st.data_editor([{"file": item} for item in data["outputs"]], num_rows="dynamic", hide_index=True, key=f"{prefix}_outputs")
        approved = st.checkbox("Conferi e aprovo este contrato para criar o projeto", value=False, key=f"{prefix}_approval")
        validate_col, create_col = st.columns(2)
        validate_clicked = validate_col.form_submit_button("Validar alterações", width="stretch")
        create_clicked = create_col.form_submit_button("Aprovar e gerar projeto", type="primary", width="stretch")
    if validate_clicked or create_clicked:
        try:
            data = apply_operation_rows(data, records(stages))
            data["id"], data["name"] = project_id.strip(), name.strip()
            if not data["id"] or not data["name"]:
                raise ValueError("Preencha ID e nome do projeto.")
            # Renaming a project creates a new local project, never redirects an existing contract silently.
            if data["id"] != st.session_state["mello_ai_manifest_data"]["id"]:
                data["project_path"] = f"projects/{data['id']}"
            data["required_files"] = [{"id": row["id"], "display_name": row["name"],
                                       "accepted_extensions": [item.strip() for item in row["formats"].split(",") if item.strip()],
                                       "required_columns": json.loads(row["required_columns"] or "[]"),
                                       "critical_columns": json.loads(row["critical_columns"] or "[]"),
                                       "dtypes": json.loads(row["dtypes"] or "{}"),
                                       "read_options": json.loads(row["read_options"] or "{}"),
                                       "cli_argument": row.get("cli_argument") or None}
                                      for row in records(inputs)]
            data["outputs"] = [row["file"].strip() for row in records(outputs) if row.get("file")]
            manifest = ManifestGenerator.validate(data)
            data = manifest.model_dump(mode="json")
            st.session_state["mello_ai_manifest_data"] = data
            st.session_state["mello_ai_pipeline_validation"] = PipelineValidator.validate(data)
            st.success("Contrato validado. Etapas, fórmulas e destinos foram preservados.")
            if create_clicked:
                if not approved:
                    raise ValueError("Marque a aprovação após conferir o contrato.")
                result = call_api("/ai/create-project", data["description"], payload={"prompt": data["description"], "manifest_data": data, "approved": True})
                st.session_state["mello_ai_project"] = result
                st.success("Projeto criado e publicado.")
        except (TypeError, ValueError, KeyError, RuntimeError) as error:
            st.error(str(error))
            return
    validation = PipelineValidator.validate(data)
    st.session_state["mello_ai_pipeline_validation"] = validation
    if not validation["valid"]:
        for error in validation["errors"]:
            st.error(error)
    else:
        exported = ManifestGenerator.to_yaml(ManifestGenerator.validate(data))
        st.download_button("Baixar contrato revisado", exported, file_name=f"{data['id']}.yaml", mime="application/yaml", key=f"{prefix}_download")
        with st.expander("Ver contrato YAML"):
            st.code(exported, language="yaml")
    project = st.session_state.get("mello_ai_project")
    if project:
        st.write(f"Projeto: **{project['project_id']}**")
        st.code(project["project_path"])
    if st.button("Voltar à descrição do processo", key=f"{prefix}_back"):
        for key in ("mello_ai_manifest_data", "mello_ai_analysis", "mello_ai_project"):
            st.session_state.pop(key, None)
        st.rerun()
