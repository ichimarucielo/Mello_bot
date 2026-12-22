"""Generate a standalone fictitious case, never operational source files."""
from pathlib import Path
import sys

import pandas as pd
import yaml


def generate(folder):
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "mapping.csv").write_text("Conta;Descrição Conta;Plataforma\n900;Teste;Teste\n", encoding="utf8")
    (folder / "prefeitura.csv").write_text(
        "Numero NF;Tomador;Valor Serviço;Nf Ativa;Data Base NF\n101;Teste;100,00;SIM;2026-06-02\n", encoding="utf8")
    date = pd.Timestamp("2026-06-02")
    pd.DataFrame([["101", "RV", -95, date, "900"]], columns=[
        "Referência", "Tipo de documento", "Montante em moeda interna", "Data de lançamento", "Conta"
    ]).to_excel(folder / "fs10n.xlsx", index=False)
    spec = Path(__file__).resolve().parents[1] / "manifests/ia_quarteto.yaml"
    cols = yaml.safe_load(spec.read_text(encoding="utf8"))["required_files"][2]["required_columns"]
    data = dict.fromkeys(cols, "")
    data.update({"Nº Nota Fiscal": "101", "Razão Social": "Teste", "Descrição": "Teste",
                 "Data RPS": date, "Valor Bruto": 110, "N° RPS": "101"})
    pd.DataFrame([data]).to_excel(folder / "zsd008.xlsx", index=False)


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
