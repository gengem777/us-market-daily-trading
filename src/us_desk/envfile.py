"""Load repo-root .env into os.environ (does not override existing vars)."""

from __future__ import annotations

import os

from us_desk.paths import repo_path


def load_dotenv() -> None:
    path = repo_path(".env")
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value