from pathlib import Path
import sys

sys.path.insert(0, 'C:\\Users\\felip\\Mello_bot')
from core.pipeline_engine import run_manifest_cli

if __name__ == "__main__":
    run_manifest_cli(str(Path.cwd() / "manifest.yaml"))
