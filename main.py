import argparse
from pathlib import Path

from core.identifier import Identifier


def main():
    parser = argparse.ArgumentParser(description="Identificar um arquivo no catálogo MELLO BOT")
    parser.add_argument("file", type=Path, help="Arquivo CSV ou Excel a identificar")
    result = Identifier.identify(parser.parse_args().file)
    print(result)


if __name__ == "__main__":
    main()
