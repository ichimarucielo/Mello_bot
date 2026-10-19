import argparse
import logging
from pathlib import Path

import pandas as pd


REQUIRED_FILES = [{'id': 'contas_receber', 'cli_argument': '--contas-receber', 'argument_name': 'contas_receber'}, {'id': 'contas_pagar', 'cli_argument': '--contas-pagar', 'argument_name': 'contas_pagar'}]
OUTPUTS = ['resultado.xlsx']
PIPELINE_STEPS = [{'operation': 'normalize', 'description': '', 'parameters': {'key': None}, 'confidence': 'baixa', 'pending_confirmation': []}, {'operation': 'reconcile', 'description': '', 'parameters': {'key': 'documento'}, 'confidence': 'alta', 'pending_confirmation': []}, {'operation': 'validate', 'description': '', 'parameters': {'key': None}, 'confidence': 'baixa', 'pending_confirmation': []}]
OUTPUT_FOLDER = 'data/output'
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def read_input(file_path: str) -> pd.DataFrame:
    path = Path(file_path)
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, sep=";")
    return pd.read_excel(path)


def main() -> None:
    parser = argparse.ArgumentParser(description='Conciliacao de Documentos')
    for required_file in REQUIRED_FILES:
        parser.add_argument(required_file["cli_argument"], required=True)
    args = parser.parse_args()

    frames = [
        read_input(getattr(args, item["argument_name"]))
        for item in REQUIRED_FILES
    ]
    result = frames[0] if len(frames) == 1 else pd.concat(frames, ignore_index=True)

    # TODO: implementar a regra de negocio da automacao.
    output_folder = Path(OUTPUT_FOLDER)
    output_folder.mkdir(parents=True, exist_ok=True)
    for output_name in OUTPUTS:
        result.to_excel(output_folder / output_name, index=False)
    logger.info("Scaffold generico concluido: %s", 'conciliacao_contas_pagar_receber')


if __name__ == "__main__":
    main()
