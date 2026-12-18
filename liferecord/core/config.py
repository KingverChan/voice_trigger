"""Load config.toml from the project root."""
from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_config(path: Path | None = None) -> dict[str, Any]:
    path = path or PROJECT_ROOT / "config.toml"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Copy config.example.toml to config.toml and fill it in.")
    with path.open("rb") as f:
        return tomllib.load(f)
