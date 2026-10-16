"""Strict preflight for version 3 contracts, isolated from legacy inference."""

import math
import re
from pathlib import Path, PureWindowsPath

from core.formula_engine import FormulaEngine
from core.pipeline_operations import OPERATIONS, references


def validate_contract_shape(value, manifest_fields):
    """Reject typos before Pydantic's legacy-compatible models discard extras."""
    unknown = set(value) - manifest_fields - {"pattern", "output_folder", "output_mode"}
    if unknown:
        raise ValueError(f"Campos desconhecidos no contrato V3: {', '.join(sorted(unknown))}")
    pipeline = value.get("pipeline")
    if isinstance(pipeline, dict):
        if set(pipeline) - {"operations"}:
            raise ValueError("Pipeline V3 aceita somente operations.")
        for step in pipeline.get("operations", []) or []:
            if isinstance(step, dict) and set(step) - {"operation", "source", "target", "parameters", "description", "confidence", "pending_confirmation"}:
                raise ValueError("Etapa V3 contém campos desconhecidos; use operation, source, target e parameters.")
    for item in value.get("required_files", []) or []:
        if isinstance(item, dict) and set(item) - {"id", "display_name", "accepted_extensions", "critical_columns", "required_columns", "cli_argument", "dtypes", "read_options"}:
            raise ValueError("Entrada V3 contém campos desconhecidos.")


def output_name(value):
    if not isinstance(value, str) or not value or Path(value).name != value or PureWindowsPath(value).name != value or PureWindowsPath(value).is_reserved() or any(char in value for char in ':<>"|?*'):
        raise ValueError("Saída deve ser um nome de arquivo, sem caminho ou caracteres reservados.")
    if Path(value).suffix.lower() not in {".csv", ".xlsx"}:
        raise ValueError("Saída deve usar extensão .csv ou .xlsx.")


def validate_contract(manifest):
    if manifest.python_executable or manifest.entrypoint.arguments:
        raise ValueError("V3 usa o runtime compartilhado; argumentos fixos e Python próprio pertencem ao runtime external.")
    if manifest.contract_version != 3:
        raise ValueError("runtime declarative requer contract_version: 3.")
    if manifest.steps:
        raise ValueError("Contrato V3 usa somente pipeline.operations; remova steps.")
    if getattr(manifest, "output_mode", "separate") != "separate":
        raise ValueError("Contrato V3 suporta output_mode separate; use exports explícitos.")
    if not manifest.pipeline or not manifest.pipeline.operations:
        raise ValueError("Contrato V3 requer pipeline.operations.")
    ids = [item.id for item in manifest.required_files]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Contrato V3 requer entradas com ids únicos.")
    if any(not re.fullmatch(r"[a-z][a-z0-9_]*", name) for name in ids):
        raise ValueError("Ids de entrada V3 devem usar letras minúsculas, números e underscore.")
    if len(manifest.outputs) != len({name.casefold() for name in manifest.outputs}) or not manifest.outputs:
        raise ValueError("Contrato V3 requer saídas únicas.")
    for name in manifest.outputs:
        output_name(name)
    folder = getattr(manifest, "output_folder", "data/output")
    if not isinstance(folder, str) or Path(folder).is_absolute() or PureWindowsPath(folder).drive or ".." in PureWindowsPath(folder).parts or PureWindowsPath(folder).root:
        raise ValueError("output_folder deve ser relativo e permanecer dentro do projeto.")
    arguments = [item.cli_argument or f"--{item.id.replace('_', '-')}" for item in manifest.required_files]
    if len(arguments) != len(set(arguments)) or any(not re.fullmatch(r"--[a-z][a-z0-9-]*", arg) or arg in {"--manifest", "--help"} for arg in arguments) or "manifest" in ids:
        raise ValueError("Entradas precisam de argumentos CLI únicos e não reservados.")
    for item in manifest.required_files:
        if set(item.accepted_extensions) - {"csv", "xlsx", "xls"}:
            raise ValueError(f"Entrada {item.id}: formato não suportado pelo motor.")
        if not item.accepted_extensions:
            raise ValueError(f"Entrada {item.id}: declare accepted_extensions.")
        if set(item.read_options) - {"sep", "encoding", "decimal", "thousands", "sheet_name"}:
            raise ValueError(f"Entrada {item.id}: opção de leitura desconhecida.")
        if set(item.dtypes.values()) - {"string", "Int64", "Float64", "boolean"}:
            raise ValueError(f"Entrada {item.id}: tipo não suportado.")
        for option in ("sep", "decimal", "thousands"):
            if option in item.read_options and (not isinstance(item.read_options[option], str) or len(item.read_options[option]) != 1):
                raise ValueError(f"Entrada {item.id}: {option} requer um caractere.")
        if "encoding" in item.read_options:
            import codecs

            encoding = item.read_options["encoding"]
            if not isinstance(encoding, str):
                raise ValueError(f"Entrada {item.id}: encoding deve ser texto.")
            try:
                codecs.lookup(encoding)
            except LookupError as error:
                raise ValueError(f"Entrada {item.id}: encoding desconhecido.") from error
        sheet = item.read_options.get("sheet_name", 0)
        if not isinstance(sheet, (str, int)) or isinstance(sheet, bool):
            raise ValueError("sheet_name deve identificar uma única aba.")
    available = set(ids)
    exports = []
    for number, step in enumerate(manifest.pipeline.operations, start=1):
        prefix = f"Etapa {number} ({step.operation})"
        definition = OPERATIONS.get(step.operation)
        if definition is None:
            raise ValueError(f"{prefix}: operação sem implementação no motor.")
        if step.pending_confirmation:
            raise ValueError(f"{prefix}: há confirmações pendentes.")
        if not step.source or step.source not in available:
            raise ValueError(f"{prefix}: source desconhecido: {step.source}")
        parameters = step.parameters
        missing = [key for key in definition.required if parameters.get(key) is None or parameters.get(key) == "" or parameters.get(key) == [] or parameters.get(key) == {}]
        if missing:
            raise ValueError(f"{prefix}: requer {', '.join(missing)}.")
        unknown = set(parameters) - set(definition.required) - set(definition.optional)
        if unknown:
            raise ValueError(f"{prefix}: parâmetros desconhecidos: {', '.join(sorted(unknown))}")
        if step.operation in {"antifraud_rules", "validation_report"}:
            rules = parameters["rules"]
            allowed = {"frequency", "pattern", "value"} if step.operation == "antifraud_rules" else {"required", "format", "range"}
            if not isinstance(rules, dict) or not isinstance(rules.get("rules"), list) or not rules["rules"]:
                raise ValueError(f"{prefix}: declare uma lista não vazia de regras.")
            for rule in rules["rules"]:
                if not isinstance(rule, dict) or rule.get("type") not in allowed:
                    raise ValueError(f"{prefix}: tipo de regra não suportado.")
                if not isinstance(rule.get("columns"), list) or not rule["columns"] or any(not isinstance(column, str) for column in rule["columns"]):
                    raise ValueError(f"{prefix}: cada regra requer columns.")
                if rule["type"] == "value" and rule.get("operator", ">") not in {">", "<", "=="}:
                    raise ValueError(f"{prefix}: operador de regra não suportado.")
        if step.operation == "legacy_reconcile" and not parameters.get("common_columns") and not parameters.get("key"):
            raise ValueError(f"{prefix}: declare a chave do contrato legado.")
        if step.operation == "metadata_rows" and (not isinstance(parameters["rows"], list) or any(not isinstance(row, dict) for row in parameters["rows"])):
            raise ValueError(f"{prefix}: rows requer lista de objetos.")
        for parameter in definition.dataset_parameters:
            value = parameters.get(parameter)
            if parameter == "right" and not isinstance(value, str):
                raise ValueError(f"{prefix}: right deve identificar um dataset.")
            if parameter == "sources" and (not isinstance(value, list) or not value or any(not isinstance(item, str) for item in value)):
                raise ValueError(f"{prefix}: sources requer lista de datasets.")
            if parameter == "sheets" and value is not None and (not isinstance(value, dict) or not value or any(not isinstance(item, str) for item in value.values())):
                raise ValueError(f"{prefix}: sheets requer mapa de abas para datasets.")
        if any(reference not in available for reference in references(step)):
            raise ValueError(f"{prefix}: referência a dataset desconhecido ou futuro.")
        if step.operation == "export":
            if step.target:
                raise ValueError(f"{prefix}: export não define target.")
            output_name(parameters["file"])
            if "sheets" in parameters:
                sheets = parameters["sheets"]
                if Path(parameters["file"]).suffix.lower() != ".xlsx":
                    raise ValueError(f"{prefix}: sheets requer arquivo .xlsx.")
                if any(not isinstance(name, str) or not name.strip() or len(name) > 31 or re.search(r"[\\/*?:\[\]]", name) for name in sheets) or len({name.casefold() for name in sheets}) != len(sheets):
                    raise ValueError(f"{prefix}: nomes de abas devem ser válidos e únicos.")
            exports.append(parameters["file"])
        elif not step.target or not re.fullmatch(r"[a-z][a-z0-9_]*", step.target) or step.target in available:
            raise ValueError(f"{prefix}: target deve ser novo e único.")
        else:
            available.add(step.target)
        for key in ("formula", "condition"):
            if key in parameters:
                FormulaEngine.parse(parameters[key])
        for key in ("columns", "group_by", "left_on", "right_on"):
            if key in parameters:
                value = parameters[key]
                if not isinstance(value, (str, list)) or not value or (isinstance(value, list) and any(not isinstance(name, str) or not name for name in value)):
                    raise ValueError(f"{prefix}: {key} requer nome(s) de coluna.")
        if step.operation in {"join", "reconcile"}:
            if not isinstance(parameters["right"], str) or parameters["right"] not in available - {step.target}:
                raise ValueError(f"{prefix}: right desconhecido.")
            if parameters.get("cardinality", "one_to_one") not in {"one_to_one", "one_to_many", "many_to_one", "many_to_many"}:
                raise ValueError(f"{prefix}: cardinalidade inválida.")
            if parameters.get("how", "left") not in {"left", "right", "inner", "outer"}:
                raise ValueError(f"{prefix}: how inválido.")
            if "suffixes" in parameters:
                suffixes = parameters["suffixes"]
                if not isinstance(suffixes, list) or len(suffixes) != 2 or any(not isinstance(value, str) or not value for value in suffixes) or suffixes[0] == suffixes[1]:
                    raise ValueError(f"{prefix}: suffixes requer dois textos distintos.")
            left, right = parameters["left_on"], parameters["right_on"]
            if (1 if isinstance(left, str) else len(left)) != (1 if isinstance(right, str) else len(right)):
                raise ValueError(f"{prefix}: chaves devem ter a mesma quantidade de colunas.")
        if step.operation == "reconcile":
            tolerance = parameters.get("tolerance", 0)
            if not isinstance(tolerance, (float, int)) or isinstance(tolerance, bool) or not math.isfinite(tolerance) or tolerance < 0:
                raise ValueError(f"{prefix}: tolerance deve ser um número finito não negativo.")
            comparisons = parameters.get("compare", [])
            if not isinstance(comparisons, list) or any(not isinstance(rule, dict) or set(rule) != {"left", "right"} or any(not isinstance(value, str) or not value for value in rule.values()) for rule in comparisons):
                raise ValueError(f"{prefix}: compare requer pares left/right de colunas numéricas.")
        if step.operation == "aggregate":
            aggregations = parameters["aggregations"]
            if not isinstance(aggregations, dict) or not aggregations:
                raise ValueError(f"{prefix}: aggregations requer um mapa.")
            for name, rule in aggregations.items():
                if not isinstance(name, str) or not isinstance(rule, dict) or set(rule) != {"column", "function"} or not isinstance(rule["column"], str) or rule["function"] not in {"sum", "mean", "min", "max", "count", "nunique", "first", "last"}:
                    raise ValueError(f"{prefix}: agregação inválida.")
                if name in (parameters["group_by"] if isinstance(parameters["group_by"], list) else [parameters["group_by"]]):
                    raise ValueError(f"{prefix}: agregação sobrescreve coluna de agrupamento.")
        if step.operation == "normalize" and parameters.get("case") not in {None, "upper", "lower"}:
            raise ValueError(f"{prefix}: case deve ser upper ou lower.")
        if step.operation == "normalize_key" and parameters.get("key_type") not in {None, "cnpj", "cpf"}:
            raise ValueError(f"{prefix}: key_type deve ser cnpj ou cpf.")
        if step.operation in {"rename_columns", "fill_nulls"}:
            mapping = parameters["mapping" if step.operation == "rename_columns" else "values"]
            if not isinstance(mapping, dict) or any(not isinstance(key, str) for key in mapping):
                raise ValueError(f"{prefix}: requer mapa de colunas.")
            if step.operation == "rename_columns" and any(not isinstance(value, str) or not value for value in mapping.values()):
                raise ValueError(f"{prefix}: novos nomes devem ser textos não vazios.")
        if step.operation == "calculate" and (not isinstance(parameters["column"], str) or not parameters["column"]):
            raise ValueError(f"{prefix}: column requer um nome não vazio.")
        if step.operation == "deduplicate" and parameters.get("keep", "first") not in {"first", "last", False}:
            raise ValueError(f"{prefix}: keep deve ser first, last ou false.")
        if step.operation == "consolidate" and parameters.get("schema", "strict") not in {"strict", "union"}:
            raise ValueError(f"{prefix}: schema deve ser strict ou union.")
        for flag in ("strip", "ascending", "autosize", "common_columns", "drop_status"):
            if flag in parameters and not isinstance(parameters[flag], bool):
                raise ValueError(f"{prefix}: {flag} requer booleano.")
    if len(exports) != len(set(exports)) or set(exports) != set(manifest.outputs):
        raise ValueError("Cada saída declarada precisa de exatamente uma operação export.")
