from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from us_desk.paths import repo_path


def load_yaml(name: str) -> dict[str, Any]:
    path = repo_path("config", name)
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)