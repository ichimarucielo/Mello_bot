"""Review and register an existing automation from its local folder."""
import json

import streamlit as st

from core.external_project_service import ExternalProjectService
from core.manifest_generator import ManifestGenerator


def render_external_projects():
    with st.expander("Cadastrar automação existente"):
        st.caption("Informe a pasta disponível neste computador, o script Python e o contrato de entradas e saídas.")
        uploaded = st.file_uploader("Importar manifesto de projeto existente", type=["yaml", "yml"], key="external_manifest_upload")
        if uploaded and st.button("Carregar manifesto", key="external_load"):
            try:
                data = ManifestGenerator.validate_yaml(uploaded.getvalue().decode("utf-8-sig")).model_dump(mode="json")
                if data["runtime"] != "external":
                    raise ValueError("Use um manifesto com runtime external.")
                st.session_state["external_project_draft"] = data
                st.session_state["external_project_epoch"] = st.session_state.get("external_project_epoch", 0) + 1
                st.rerun()
            except (ValueError, TypeError, UnicodeError) as error:
                st.error(str(error))
        data = st.session_state.get("external_project_draft", {})
        prefix = f"external_{st.session_state.get('external_project_epoch', 0)}"
        with st.form(f"{prefix}_form"):
            project_id = st.text_input("ID da automação existente", value=data.get("id", ""))
            name = st.text_input("Nome da automação existente", value=data.get("name", ""))
            category = st.text_input("Categoria", value=data.get("category", "geral"))
            description = st.text_area("Descrição", value=data.get("description", ""))
            path = st.text_input("Pasta do projeto existente", value=data.get("project_path", ""))
            script = st.text_input("Script relativo à pasta", value=data.get("entrypoint", {}).get("script", "main.py"))
            interpreter = st.text_input("Python do projeto (caminho absoluto, opcional)", value=data.get("python_executable") or "")
            arguments = st.text_input("Argumentos fixos (lista JSON)", value=json.dumps(data.get("entrypoint", {}).get("arguments", []), ensure_ascii=False))
            st.caption('Exemplo: ["--modo", "mensal"]. Arquivos enviados são associados aos argumentos definidos nas entradas.')
            inputs = st.text_area("Entradas (lista JSON)", value=json.dumps(data.get("required_files", [{"id": "entrada", "display_name": "Entrada", "cli_argument": "--input-file", "accepted_extensions": ["csv", "xlsx"], "required_columns": []}]), ensure_ascii=False, indent=2), height=200)
            st.caption("Use [] quando o projeto não recebe arquivos por upload. Declare os nomes de argumentos aceitos pelo script.")
            outputs = st.text_area("Saídas (um nome por linha)", value="\n".join(data.get("outputs", [])))
            folder = st.text_input("Pasta de saída relativa ao projeto", value=data.get("output_folder", "data/output"))
            timeout = st.number_input("Timeout em segundos", min_value=1, value=data.get("timeout_seconds", 1800))
            approved = st.checkbox("Revisei o contrato e autorizo o cadastro desta automação", key=f"{prefix}_approval")
            inspect_clicked = st.form_submit_button("Inspecionar projeto")
            register_clicked = st.form_submit_button("Cadastrar projeto existente", type="primary")
        if inspect_clicked or register_clicked:
            try:
                proposed = {**data, "id": project_id.strip(), "name": name.strip(), "category": category,
                            "description": description, "project_path": path.strip(), "runtime": "external",
                            "entrypoint": {"script": script.strip(), "arguments": json.loads(arguments)},
                            "python_executable": interpreter.strip() or None, "required_files": json.loads(inputs),
                            "outputs": [line.strip() for line in outputs.splitlines() if line.strip()],
                            "output_folder": folder.strip(), "timeout_seconds": int(timeout)}
                inspection = ExternalProjectService.inspect(proposed)
                st.code(ManifestGenerator.to_yaml(ManifestGenerator.validate(inspection["manifest_data"])), language="yaml")
                for check in inspection["checks"]:
                    st.write(f"✓ {check}")
                st.caption("Inspeção sem execução. Dependências e argumentos precisam ser compatíveis com o script.")
                if inspection["dependency_files"]:
                    st.write("Arquivos de dependências: " + ", ".join(inspection["dependency_files"]))
                if register_clicked:
                    if not approved:
                        raise ValueError("Revise e marque a aprovação antes de cadastrar.")
                    result = ExternalProjectService.register(inspection["manifest_data"])
                    st.success(f"Automação {result['project_id']} cadastrada. Abra Projetos para executá-la.")
                else:
                    st.success("Contrato inspecionado. Confira o YAML e aprove para cadastrar.")
            except FileExistsError:
                st.error("Já existe um projeto com este ID. Escolha um ID diferente.")
            except (TypeError, ValueError, OSError) as error:
                st.error(str(error))
