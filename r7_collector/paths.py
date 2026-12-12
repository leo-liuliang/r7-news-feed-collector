"""Project-local paths for source checkouts; working directory for installed wheels."""
from pathlib import Path


def project_root():
    candidate = Path(__file__).resolve().parents[1]
    if (candidate / "main.py").is_file() and (candidate / "config.json").is_file():
        return candidate
    return Path.cwd()
