"""Read-only profiling and verification of the supplied Quarteto baseline."""

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd


def digest(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def fingerprint(frame):
    values = frame.to_json(orient="split", date_format="iso", double_precision=15, force_ascii=False)
    return {"rows": len(frame), "columns": list(frame.columns),
            "dtypes": [str(dtype) for dtype in frame.dtypes],
            "sha256": hashlib.sha256(values.encode("utf-8")).hexdigest()}


def profile(frame, key, amount):
    keys = frame[key].fillna("").astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    invalid = keys.str.lower().isin(["", "nan", "none", "0"])
    valid = keys[~invalid]
    return {"rows": len(frame), "columns": list(frame.columns),
            "key": key, "invalid_keys": int(invalid.sum()),
            "unique_valid_keys": int(valid.nunique()),
            "duplicate_key_rows": int(valid.duplicated(keep=False).sum()),
            "duplicate_key_groups": int(valid[valid.duplicated(keep=False)].nunique()),
            "total_amount": float(frame[amount].sum()),
            "null_amounts": int(frame[amount].isna().sum())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.reference_root).resolve()
    # Imported reference code must not create bytecode in the external checkout.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    from src.ingestion import read_prefeitura, read_zsd008, read_fs10n
    from src.normalization import normalize_prefeitura, normalize_fs10n

    spec = importlib.util.spec_from_file_location("quarteto_reference", root / "main.py")
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    baseline_path = root / "tests/fixtures/baseline.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    paths = [root / name for name in baseline["inputs"]]
    input_checks = {name: digest(root / name) == expected for name, expected in baseline["inputs"].items()}
    if not all(input_checks.values()):
        raise ValueError("As entradas fornecidas diferem da referência de regressão.")
    pref = normalize_prefeitura(read_prefeitura(paths[0]))
    sap = read_zsd008(paths[2])
    fs10n = normalize_fs10n(read_fs10n(paths[1]))
    workbooks = reference.build_workbooks(*paths)
    checks = {f"{file}/{sheet}": fingerprint(frame) == baseline["workbooks"][file][sheet]["dataframe"]
              for file, sheets in workbooks.items() for sheet, frame in sheets.items()}
    raw = paths[0].read_bytes()
    try:
        raw.decode("utf-8")
        encoding = "utf-8-sig"
    except UnicodeDecodeError:
        encoding = "latin1"
    result = {"reference_root": str(root), "baseline_commit": baseline["baseline_commit"],
              "baseline_sha256": digest(baseline_path), "pandas": pd.__version__,
              "input_sha256": {str(path): digest(path) for path in paths},
              "input_checks": input_checks, "reference_sheet_checks": checks,
              "prefeitura_csv": {"encoding": encoding, "sep": ";", "decimal": ",", "thousands": "."},
              "profiles": {"prefeitura": profile(pref, "Numero NF", "Valor Serviço"),
                           "zsd008": profile(sap, "Nº Nota Fiscal", "Valor Bruto"),
                           "fs10n": {"rows": len(fs10n), "columns": list(fs10n.columns)}},
              "reference_unmatched": fingerprint(workbooks["Report_Faturamento.xlsx"]["Nao_Conciliadas"]),
              "rule": "Presença por NF normalizada; agrupar e somar duplicidades; excluir chaves vazias/nan/none/0; incluir canceladas; valores não definem ausência."}
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"profiles": {name: {key: value for key, value in details.items() if key != "columns"}
                                  for name, details in result["profiles"].items()},
                      "reference_matches": sum(checks.values()), "reference_sheets": len(checks),
                      "unmatched_rows": result["reference_unmatched"]["rows"], "encoding": encoding}))


if __name__ == "__main__":
    main()
