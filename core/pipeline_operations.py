"""Reusable dataframe operations and their executable contracts."""

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from core.formula_engine import FormulaEngine


@dataclass(frozen=True)
class Operation:
    execute: Callable
    required: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()

    dataset_parameters: tuple[str, ...] = ()


OPERATIONS: dict[str, Operation] = {}


def operation(name, required=(), optional=(), dataset_parameters=()):
    def register(function):
        OPERATIONS[name] = Operation(function, required, optional, dataset_parameters)
        return function
    return register


def require_columns(frame, columns):
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"Colunas não encontradas: {', '.join(sorted(missing))}")


def columns(value):
    return [value] if isinstance(value, str) else list(value)


def references(step):
    result = [step.source]
    for name in OPERATIONS[step.operation].dataset_parameters:
        value = step.parameters.get(name)
        if isinstance(value, str):
            result.append(value)
        elif isinstance(value, dict):
            result.extend(value.values())
        elif value:
            result.extend(value)
    return result


@operation("calculate", ("column", "formula"))
def calculate(frame, parameters, datasets):
    result = frame.copy(deep=False)
    result[parameters["column"]] = FormulaEngine.evaluate(parameters["formula"], frame)
    return result


@operation("filter", ("condition",))
def filter_rows(frame, parameters, datasets):
    mask = FormulaEngine._series(FormulaEngine.evaluate(parameters["condition"], frame), frame.index)
    if not pd.api.types.is_bool_dtype(mask.dtype):
        raise ValueError("Filtro requer uma condição booleana.")
    return frame.loc[mask.fillna(False)].copy()


@operation("rename_columns", ("mapping",))
def rename_columns(frame, parameters, datasets):
    require_columns(frame, parameters["mapping"])
    result = frame.rename(columns=parameters["mapping"])
    if result.columns.duplicated().any():
        raise ValueError("Renomeação produz colunas duplicadas.")
    return result


@operation("drop_columns", ("columns",))
def drop_columns(frame, parameters, datasets):
    return frame.drop(columns=columns(parameters["columns"]))


@operation("drop_nulls", optional=("columns",))
def drop_nulls(frame, parameters, datasets):
    return frame.dropna(subset=columns(parameters["columns"]) if parameters.get("columns") else None)


@operation("fill_nulls", ("values",))
def fill_nulls(frame, parameters, datasets):
    require_columns(frame, parameters["values"])
    return frame.fillna(parameters["values"])


@operation("deduplicate", ("columns",), ("keep",))
def deduplicate(frame, parameters, datasets):
    return frame.drop_duplicates(subset=columns(parameters["columns"]), keep=parameters.get("keep", "first"))


@operation("sort", ("columns",), ("ascending",))
def sort(frame, parameters, datasets):
    return frame.sort_values(columns(parameters["columns"]), ascending=parameters.get("ascending", True), kind="stable")


@operation("normalize", optional=("columns", "strip", "case"))
def normalize(frame, parameters, datasets):
    result = frame.copy()
    selected = columns(parameters["columns"]) if parameters.get("columns") else list(frame.select_dtypes(include=["object", "string"]).columns)
    require_columns(frame, selected)
    for name in selected:
        values = result[name].astype("string")
        if parameters.get("strip", True):
            values = values.str.strip()
        if parameters.get("case") == "lower":
            values = values.str.lower()
        elif parameters.get("case") == "upper":
            values = values.str.upper()
        result[name] = values
    return result


@operation("normalize_key", ("columns",), ("key_type",))
def normalize_key(frame, parameters, datasets):
    result = frame.copy()
    selected = columns(parameters["columns"])
    require_columns(frame, selected)
    length = {"cnpj": 14, "cpf": 11}.get(parameters.get("key_type"))
    for name in selected:
        values = result[name].astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
        if length:
            values = values.str.replace(r"\D", "", regex=True).replace("", pd.NA)
            if values.dropna().str.len().gt(length).any():
                raise ValueError(f"Chave {name} excede {length} dígitos.")
            values = values.str.zfill(length)
        result[name] = values.replace("", pd.NA)
    return result


@operation("aggregate", ("group_by", "aggregations"))
def aggregate(frame, parameters, datasets):
    group_by = columns(parameters["group_by"])
    grouped = frame.groupby(group_by, dropna=False, sort=True)
    results = []
    for output, rule in parameters["aggregations"].items():
        name, function = rule["column"], rule["function"]
        require_columns(frame, [name])
        values = grouped[name]
        # Native groupby avoids one Python callback per group while preserving missing amounts.
        result = values.sum(min_count=1) if function == "sum" else getattr(values, function)()
        results.append(result.rename(output))
    require_columns(frame, group_by)
    return pd.concat(results, axis=1).reset_index()


@operation("join", ("right", "left_on", "right_on"), ("how", "cardinality", "suffixes"), ("right",))
def join(frame, parameters, datasets):
    right = datasets[parameters["right"]]
    left_on, right_on = columns(parameters["left_on"]), columns(parameters["right_on"])
    require_columns(frame, left_on)
    require_columns(right, right_on)
    if frame[left_on].isna().any().any() or right[right_on].isna().any().any():
        raise ValueError("Junção contém chaves nulas; trate-as antes de cruzar as bases.")
    if "_merge" in frame or "_merge" in right:
        raise ValueError("A coluna _merge é reservada para junções.")
    return frame.merge(
        right, left_on=left_on, right_on=right_on,
        how=parameters.get("how", "left"),
        validate=parameters.get("cardinality", "one_to_one"),
        suffixes=tuple(parameters.get("suffixes", ["_left", "_right"])),
        indicator=True,
    )


@operation("reconcile", ("right", "left_on", "right_on"), ("cardinality", "compare", "tolerance"), ("right",))
def reconcile(frame, parameters, datasets):
    if "reconciliation_status" in frame or "reconciliation_status" in datasets[parameters["right"]]:
        raise ValueError("A coluna reconciliation_status é reservada para conciliação.")
    result = join(frame, {**parameters, "how": "outer"}, datasets)
    status = result["_merge"].astype("string").replace({"both": "matched", "left_only": "left_only", "right_only": "right_only"})
    for rule in parameters.get("compare", []):
        left_name, right_name = rule["left"], rule["right"]
        require_columns(frame, [left_name])
        require_columns(datasets[parameters["right"]], [right_name])
        overlap = set(frame.columns) & set(datasets[parameters["right"]].columns)
        shared_key = left_name == right_name and left_name in columns(parameters["left_on"]) and right_name in columns(parameters["right_on"])
        left_column = left_name + "_left" if left_name in overlap and not shared_key else left_name
        right_column = right_name + "_right" if right_name in overlap and not shared_key else right_name
        left = pd.to_numeric(result[left_column], errors="raise")
        right = pd.to_numeric(result[right_column], errors="raise")
        equal = left.notna() & right.notna() & (left - right).abs().le(parameters.get("tolerance", 0))
        status = status.mask(result["_merge"].eq("both") & ~equal.fillna(False), "different_values")
    result["reconciliation_status"] = status
    return result


@operation("validate", ("condition",))
def validate(frame, parameters, datasets):
    mask = FormulaEngine._series(FormulaEngine.evaluate(parameters["condition"], frame), frame.index)
    if not pd.api.types.is_bool_dtype(mask.dtype):
        raise ValueError("Validação requer uma condição booleana.")
    invalid = int((~mask.fillna(False)).sum())
    if invalid:
        raise ValueError(f"Regra de qualidade rejeitou {invalid} registro(s).")
    return frame


# Export is deferred by the engine until all transformations have succeeded.
OPERATIONS["export"] = Operation(lambda frame, parameters, datasets: frame, ("file",), ("sheets", "autosize"), ("sheets",))


@operation("metadata_rows", ("rows",))
def metadata_rows(frame, parameters, datasets):
    return pd.DataFrame(parameters["rows"])


@operation("standardize_columns")
def standardize_columns(frame, parameters, datasets):
    result = frame.copy()
    result.columns = [str(column).strip().lower().replace(" ", "_").replace("-", "_") for column in frame.columns]
    return result


@operation("legacy_reconcile", ("right",), ("key", "common_columns"), ("right",))
def legacy_reconcile(frame, parameters, datasets):
    """Preserve legacy matching semantics without changing existing accounting rules."""
    right = datasets[parameters["right"]]
    if parameters.get("common_columns"):
        common = [name for name in frame.columns if name in right.columns]
        if not common:
            raise ValueError("Nenhuma coluna comum encontrada para a conciliacao.")
        result = frame.merge(right, on=common, how="outer", indicator=True, suffixes=("_left", "_right"))
        result["status"] = result.pop("_merge").astype("string").replace({"both": "match"})
        return result
    from core.report_rules.reconciliation import validate_inputs, reconcile
    validate_inputs(frame, right, parameters.get("key"))
    return reconcile(frame, right, parameters.get("key"))


@operation("reconciliation_view", ("view",), ("index", "only_index", "inputs", "drop_status"))
def reconciliation_view(frame, parameters, datasets):
    from core.report_rules.reconciliation import workbook_sheet_data
    _, result, _ = workbook_sheet_data(frame, parameters["view"], parameters.get("index", 0),
                                     parameters.get("only_index", 0), parameters.get("inputs", []))
    return result.drop(columns="status") if parameters.get("drop_status") else result


@operation("antifraud_rules", ("rules",))
def antifraud_rules(frame, parameters, datasets):
    from core.report_rules.antifraud import validate_inputs, apply_rules, generate_report
    validate_inputs(frame, parameters["rules"])
    result = apply_rules(frame, parameters["rules"])
    result["report"] = str(generate_report(result))
    return result


@operation("validation_report", ("rules",))
def validation_report(frame, parameters, datasets):
    from core.report_rules.validation import validate_inputs, apply_validation_rules, generate_report
    validate_inputs(frame, parameters["rules"])
    return generate_report(frame, apply_validation_rules(frame, parameters["rules"]))


@operation("format_dates", ("columns",))
def format_dates(frame, parameters, datasets):
    from core.report_rules.powerbi import format_dates as apply_dates
    return apply_dates(frame, parameters["columns"])


@operation("select_columns", ("columns",))
def select_columns(frame, parameters, datasets):
    selected = columns(parameters["columns"])
    require_columns(frame, selected)
    return frame.loc[:, selected]


@operation("mark_duplicates", ("columns", "column"))
def mark_duplicates(frame, parameters, datasets):
    selected = columns(parameters["columns"])
    require_columns(frame, selected)
    result = frame.copy(deep=False)
    result[parameters["column"]] = frame.duplicated(subset=selected, keep=False)
    return result


@operation("consolidate", ("sources",), ("schema",), ("sources",))
def consolidate(frame, parameters, datasets):
    frames = [frame, *[datasets[name] for name in parameters["sources"]]]
    if parameters.get("schema", "strict") == "strict" and any(set(item.columns) != set(frame.columns) for item in frames[1:]):
        raise ValueError("Consolidação encontrou schemas diferentes; revise ou use schema union explicitamente.")
    return pd.concat(frames, ignore_index=True, sort=False)
