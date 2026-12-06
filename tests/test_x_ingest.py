import json
from datetime import date
from pathlib import Path

from us_desk.social.x_ingest import load_x_config, run_x_ingest


def test_x_sources_config_loads() -> None:
    cfg = load_x_config()
    assert cfg["schema_version"] == "0.1"
    assert len(cfg["accounts"]) >= 1


def test_x_ingest_dry_run_writes_json(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("X_BEARER_TOKEN", raising=False)
    repo = tmp_path / "repo"
    (repo / "config").mkdir(parents=True)
    src_cfg = Path(__file__).resolve().parents[1] / "config" / "x_sources.yaml"
    (repo / "config" / "x_sources.yaml").write_text(src_cfg.read_text(encoding="utf-8"))
    monkeypatch.setenv("US_DESK_REPO_ROOT", str(repo))

    out = run_x_ingest(date(2025, 12, 5), out_dir=repo / "data" / "social")
    assert out.name == "x_2025-12-05.json"
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["mode"] == "dry_run"
    assert payload["as_of_date"] == "2025-12-05"
    assert payload["items"] == []