"""Aggregate value evidence from the frozen pilot and capacity measurements."""
import hashlib
import json
from pathlib import Path

import pandas as pd


def percent(numerator, denominator):
    return round(numerator / denominator * 100, 4) if denominator else None


def main():
    root = Path(__file__).resolve().parents[1]
    reports = root / "reports"
    profile = json.loads((reports / "pilot/input_profile.json").read_text(encoding="utf-8"))
    comparison = json.loads((reports / "pilot/comparison.json").read_text(encoding="utf-8"))
    folder = root / "projects/piloto_sap_prefeitura_v3/data/output"
    exceptions_path = folder / "nao_conciliadas.csv"
    contract_path = root / "examples/contracts/sap_prefeitura_piloto.yaml"
    if hashlib.sha256(exceptions_path.read_bytes()).hexdigest() != comparison["output_sha256"] or hashlib.sha256(contract_path.read_bytes()).hexdigest() != comparison["contract_sha256"]:
        raise ValueError("Saída ou contrato diferem da comparação revisada; execute validate_real_pilot.py antes de atualizar a análise.")
    exceptions = pd.read_csv(exceptions_path, sep=";", encoding="utf-8-sig")
    diagnostic_path = folder / "diagnostico_valores.csv"
    diagnostic = pd.read_csv(diagnostic_path, sep=";", encoding="utf-8-sig", dtype={"_nf": "string"})
    if not comparison["passed"] or len(exceptions) != comparison["rows"] or diagnostic["_nf"].duplicated().any():
        raise ValueError("Contagens ou unicidade incompatíveis com o piloto validado.")
    counts = diagnostic["reconciliation_status"].value_counts().to_dict()
    if set(counts) - {"matched", "different_values", "left_only", "right_only"}:
        raise ValueError("Status de conciliação desconhecido.")
    common = diagnostic[diagnostic.reconciliation_status.isin(["matched", "different_values"])]
    left = exceptions[exceptions["Tipo Exceção"].eq("PREFEITURA_SEM_BILLING")]
    right = exceptions[exceptions["Tipo Exceção"].eq("BILLING_SEM_PREFEITURA")]
    pref, sap = profile["profiles"]["prefeitura"], profile["profiles"]["zsd008"]
    if len(left) != counts.get("left_only", 0) or len(right) != counts.get("right_only", 0) or len(left) + len(common) != pref["unique_valid_keys"] or len(right) + len(common) != sap["unique_valid_keys"]:
        raise ValueError("O diagnóstico monetário e o perfil não reconciliam com as exceções revisadas.")
    differences = (common["Valor Prefeitura"] - common["Valor Billing"]).abs()
    if int(differences.gt(0.01).sum()) != counts.get("different_values", 0):
        raise ValueError("Classificação monetária incoerente com tolerância de 0,01.")
    active = left[left["Status NF Prefeitura"].fillna("").str.strip().str.casefold().eq("sim")]
    before = json.loads((reports / "benchmarks/before.json").read_text())
    after = json.loads((reports / "benchmarks/after.json").read_text())
    reconciliation = json.loads((reports / "benchmarks/reconcile.json").read_text())
    capacities = []
    prior = {item["rows"]: item for item in before["sequential"]}
    for item in after["sequential"]:
        previous = prior[item["rows"]]["median_seconds"]
        capacities.append({"rows": item["rows"], "before_seconds": previous, "after_seconds": item["median_seconds"],
                           "time_reduction_percent": percent(previous - item["median_seconds"], previous),
                           "peak_process_mib": item["max_peak_process_mb"]})
    metrics = {"sample": "Arquivos e medições do piloto fornecido em 10/10/2026; não representa uma série de produção.",
               "pilot": {"equivalence_passed": comparison["passed"], "exception_rows_compared": len(exceptions), "fields_compared": len(comparison["columns"]),
                         "prefeitura_rows": pref["rows"], "sap_rows": sap["rows"], "prefeitura_unique_nf": pref["unique_valid_keys"], "sap_unique_nf": sap["unique_valid_keys"],
                         "common_nf": len(common), "union_nf": len(diagnostic), "prefeitura_only_nf": len(left), "sap_only_nf": len(right),
                         "prefeitura_presence_coverage_percent": percent(len(common), pref["unique_valid_keys"]),
                         "sap_presence_coverage_percent": percent(len(common), sap["unique_valid_keys"]),
                         "common_nf_value_agreement_percent": percent(counts.get("matched", 0), len(common)),
                         "common_nf_value_divergences": counts.get("different_values", 0),
                         "common_nf_absolute_value_difference": float(differences.sum()),
                         "prefeitura_only_nominal_amount": round(float(left["Valor Prefeitura"].sum()), 2),
                         "sap_only_nominal_amount": round(float(right["Valor Billing"].sum()), 2),
                         "prefeitura_only_status_counts": left["Status NF Prefeitura"].fillna("ausente").value_counts().to_dict(),
                         "active_prefeitura_only_nf": len(active), "active_prefeitura_only_nominal_amount": round(float(active["Valor Prefeitura"].sum()), 2),
                         "active_prefeitura_only_top10_absolute_amount_share_percent": percent(active["Valor Prefeitura"].abs().nlargest(10).sum(), active["Valor Prefeitura"].abs().sum()),
                         "sap_duplicate_key_groups": sap["duplicate_key_groups"], "sap_redundant_rows": sap["rows"] - sap["unique_valid_keys"],
                         "sap_redundant_rows_percent": percent(sap["rows"] - sap["unique_valid_keys"], sap["rows"]),
                         "execution_seconds": comparison["runtime"]["timing"]["total_seconds"]},
               "capacity": {"balance": capacities,
                            "reconciliation": [{key: item[key] for key in ["rows_per_input", "median_seconds", "max_peak_process_mb"]} for item in reconciliation["sequential"]],
                            "two_concurrent_reconciliation_workers_wall_seconds": reconciliation["concurrent"]["wall_seconds_including_startup"],
                            "method": reconciliation["method"]},
               "sources": {"comparison": "reports/pilot/comparison.json", "profile": "reports/pilot/input_profile.json",
                           "exceptions_sha256": comparison["output_sha256"], "diagnostic_sha256": hashlib.sha256(diagnostic_path.read_bytes()).hexdigest(),
                           "contract_sha256": comparison["contract_sha256"]},
               "not_measured": ["Horas de trabalho poupadas", "Economia monetária", "SLA e disponibilidade de produção", "Retrabalho humano", "Tempo de integração de projetos", "Benefício financeiro das exceções"]}
    destination = reports / "value/metrics.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"pilot": metrics["pilot"], "balance": capacities}, ensure_ascii=True))


if __name__ == "__main__":
    main()
