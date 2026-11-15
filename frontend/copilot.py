"""Contexto do copiloto: respostas ligadas ao contrato e às evidências locais."""
import hashlib
import io
import json
import unicodedata

import pandas as pd
from openpyxl import load_workbook


RESULT_STATE_KEYS = ("output_result", "output_project_id", "execution_evidence",
                     "execution_quality", "execution_error", "copilot_messages", "copilot_facts")


def input_signature(project_id, uploads):
    parts = [(key, file.name, hashlib.sha256(file.getvalue()).hexdigest()) if file else (key, None, None)
             for key, file in sorted(uploads.items())]
    return hashlib.sha256(json.dumps([project_id, parts]).encode()).hexdigest()


def sync_input_context(state, signature):
    """Nunca apresenta evidência de outro conjunto de documentos como resultado atual."""
    changed = state.get("copilot_input_signature") != signature
    if changed:
        for key in RESULT_STATE_KEYS:
            state.pop(key, None)
        state["copilot_input_signature"] = signature
    return changed


def validation_message(result):
    name = result.get("display_name", "Documento")
    missing = list(dict.fromkeys([*result.get("missing_columns", []),
                                  *result.get("missing_critical_columns", [])]))
    if missing:
        return f"{name} está sem {', '.join(missing)}. Confira os cabeçalhos e substitua esse arquivo."
    return f"Não consegui validar {name}. Confira o formato e se o arquivo pode ser aberto; depois envie novamente."


def execution_plan(project):
    sources = ", ".join(item.display_name for item in project.required_files)
    scope = ("Cruzar somente NFs ativas da Prefeitura, por referência exata no SAP. "
             "Preservar canceladas e registros sem Prefeitura em abas separadas."
             if project.id == "ia_quarteto" else
             "Executar as regras cadastradas nesta automação e conferir as saídas esperadas.")
    return [f"Receber e validar {sources}.", scope,
            f"Preparar {len(project.outputs)} arquivo(s): {', '.join(project.outputs)}.",
            "Registrar execução, qualidade e evidências para consulta no histórico."]


def workbook_preview(content, sheet_name=None, limit=12):
    book = load_workbook(io.BytesIO(content), read_only=True, data_only=True, keep_links=False)
    try:
        sheets = [sheet.title for sheet in book if sheet.sheet_state == "visible"]
        selected = sheet_name if sheet_name in sheets else sheets[0]
        rows = list(book[selected].iter_rows(min_row=1, max_row=limit + 1,
                                             max_col=min(30, book[selected].max_column), values_only=True))
        while rows and all(value is None for value in rows[-1]):
            rows.pop()
        if not rows:
            return sheets, pd.DataFrame()
        headers = [str(value) if value is not None else f"Coluna {i+1}" for i, value in enumerate(rows[0])]
        # Cabeçalhos repetidos continuam distinguíveis na prévia.
        headers = [f"{value} ({i+1})" if headers.count(value) > 1 else value for i, value in enumerate(headers)]
        return sheets, pd.DataFrame(rows[1:], columns=headers)
    finally:
        book.close()


def reconciliation_facts(content):
    """Lê indicadores publicados; não substitui nem recalcula a regra financeira."""
    book = load_workbook(io.BytesIO(content), read_only=True, data_only=True, keep_links=False)
    try:
        if "SAP x Prefeitura" not in book.sheetnames:
            return {}
        facts = {}
        for row in book["SAP x Prefeitura"].iter_rows(min_row=2, max_row=30, max_col=3, values_only=True):
            label, value = row[:2]
            if not isinstance(label, str) or not isinstance(value, (int, float)) or isinstance(value, bool):
                continue
            if label.startswith("Diferença"):
                facts["difference"] = float(value)
            if label in {"Qtd Exceções", "Qtd Não Conciliadas"}:
                facts["unmatched"] = int(value)
        return facts
    finally:
        book.close()


def money(value):
    return f"R$ {value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def result_message(output_result, facts):
    if not output_result.get("valid"):
        return "O processamento não foi concluído com todas as saídas esperadas. Confira o diagnóstico abaixo antes de tentar novamente."
    text = f"Concluí o processamento e conferi {len(output_result.get('found', []))} arquivo(s)."
    for name, info in facts.items():
        label = "Check" if name.startswith("Check") else "Report"
        text += f"\n\n{label}:"
        if "unmatched" in info:
            text += f" {info['unmatched']} NF(s) sem correspondência."
        if "difference" in info:
            text += f" Diferença entre saldos: {money(info['difference'])}."
    return text + "\n\nVocê pode conferir as prévias e baixar os resultados."


def assistant_reply(question, project, validations, output_result=None, facts=None):
    query = ''.join(c for c in unicodedata.normalize('NFKD', question.casefold()) if not unicodedata.combining(c))
    if any(term in query for term in ("erro", "corrigir", "coluna", "validacao")):
        failures = [result for result in validations if not result.get("valid")]
        if failures:
            return " ".join(validation_message(item) for item in failures)
        if output_result and not output_result.get("valid"):
            return "O processamento não foi concluído. Abra o diagnóstico da execução acima para conferir o problema identificado pelo motor antes de reenviar os arquivos."
        if not validations:
            return "Ainda não há documentos validados nesta conversa. Envie todas as fontes para eu conferir os cabeçalhos."
        return "Nenhum erro de colunas foi apontado nos documentos validados. A execução ainda pode identificar problemas nos dados; confira o plano antes de rodar."
    if any(term in query for term in ("resultado", "diverg", "diferenc", "encontr", "resumo")):
        if output_result:
            return result_message(output_result, facts or {}) + " Diferenças entre saldos não são perdas apuradas; consulte o detalhe por NF."
        return "Ainda não há resultado para estes documentos. Valide os arquivos, revise o plano e execute a análise."
    if any(term in query for term in ("enviar", "arquivo", "document", "precis", "plano", "como")):
        return " ".join(execution_plan(project))
    return "Posso orientar quais documentos enviar, explicar o plano, os erros de validação e os indicadores publicados desta execução. O que você quer conferir?"
