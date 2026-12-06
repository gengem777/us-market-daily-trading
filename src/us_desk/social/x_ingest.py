"""Fetch X posts into data/social/x_<date>.json (MVP v1)."""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_CONFIG = _REPO_ROOT / "config" / "x_sources.yaml"
_DEFAULT_OUT_DIR = _REPO_ROOT / "data" / "social"
API_BASE = "https://api.twitter.com/2"


def repo_root() -> Path:
    return Path(os.environ.get("US_DESK_REPO_ROOT", _REPO_ROOT))


def load_x_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or repo_root() / "config" / "x_sources.yaml"
    with cfg_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_output_skeleton(as_of: date, mode: str) -> dict[str, Any]:
    return {
        "schema_version": "0.1",
        "as_of_date": as_of.isoformat(),
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "sources_config": "config/x_sources.yaml",
        "mode": mode,
        "items": [],
        "digest_hints": {"top_themes": [], "notable_accounts": []},
    }


def _extract_cashtags(text: str, pattern: str) -> list[str]:
    return sorted({m.lstrip("$") for m in re.findall(pattern, text)})


def _api_get(path: str, params: dict[str, str], bearer: str) -> dict[str, Any]:
    url = f"{API_BASE}{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {bearer}", "User-Agent": "us-desk-x-ingest/0.1"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def _user_id(handle: str, bearer: str) -> str | None:
    try:
        data = _api_get(
            f"/users/by/username/{urllib.parse.quote(handle)}",
            {"user.fields": "created_at"},
            bearer,
        )
    except urllib.error.HTTPError:
        return None
    user = data.get("data")
    return user["id"] if user else None


def _timeline_since(
    user_id: str,
    bearer: str,
    *,
    start_time: datetime,
    max_results: int,
) -> list[dict[str, Any]]:
    params = {
        "max_results": str(min(max_results, 100)),
        "start_time": start_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tweet.fields": "created_at,author_id",
        "exclude": "retweets,replies",
    }
    try:
        data = _api_get(f"/users/{user_id}/tweets", params, bearer)
    except urllib.error.HTTPError:
        return []
    return data.get("data") or []


def _search_recent(
    query: str,
    bearer: str,
    *,
    start_time: datetime,
    max_results: int,
) -> list[dict[str, Any]]:
    params = {
        "query": query,
        "max_results": str(min(max_results, 100)),
        "start_time": start_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tweet.fields": "created_at,author_id",
    }
    try:
        data = _api_get("/tweets/search/recent", params, bearer)
    except urllib.error.HTTPError:
        return []
    return data.get("data") or []


def _tweet_item(
    tweet: dict[str, Any],
    *,
    author_handle: str,
    matched: dict[str, str],
    theme_tags: list[str],
    cashtag_pattern: str,
) -> dict[str, Any]:
    tid = tweet["id"]
    text = tweet.get("text", "")
    return {
        "id": tid,
        "author_handle": author_handle,
        "created_at": tweet.get("created_at"),
        "text": text,
        "url": f"https://x.com/{author_handle}/status/{tid}",
        "matched": matched,
        "tickers_mentioned": _extract_cashtags(text, cashtag_pattern),
        "theme_tags": theme_tags,
    }


def fetch_live(as_of: date, cfg: dict[str, Any], bearer: str) -> list[dict[str, Any]]:
    lookback = int(cfg.get("lookback_hours", 30))
    start_time = datetime.now(timezone.utc) - timedelta(hours=lookback)
    cap = int(cfg.get("max_items_per_source", 10))
    pattern = cfg.get("cashtag_pattern", r"\$[A-Z]{1,5}\b")
    items: list[dict[str, Any]] = []

    for entry in cfg.get("accounts") or []:
        handle = entry["handle"].lstrip("@")
        uid = _user_id(handle, bearer)
        if not uid:
            continue
        tweets = _timeline_since(uid, bearer, start_time=start_time, max_results=cap)
        tags = list(entry.get("theme_tags") or [])
        for tw in tweets[:cap]:
            items.append(
                _tweet_item(
                    tw,
                    author_handle=handle,
                    matched={"type": "account", "ref": handle},
                    theme_tags=tags,
                    cashtag_pattern=pattern,
                )
            )

    for entry in cfg.get("queries") or []:
        if not entry or not entry.get("text"):
            continue
        q = entry["text"]
        tweets = _search_recent(q, bearer, start_time=start_time, max_results=cap)
        tags = list(entry.get("theme_tags") or [])
        for tw in tweets[:cap]:
            items.append(
                _tweet_item(
                    tw,
                    author_handle="search",
                    matched={"type": "query", "ref": q},
                    theme_tags=tags,
                    cashtag_pattern=pattern,
                )
            )

    # Newest first
    items.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return items


def run_x_ingest(
    as_of: date,
    *,
    config_path: Path | None = None,
    out_dir: Path | None = None,
) -> Path:
    root = repo_root()
    cfg = load_x_config(config_path)
    bearer = os.environ.get("X_BEARER_TOKEN", "").strip()
    mode = "live" if bearer else "dry_run"
    payload = build_output_skeleton(as_of, mode)
    if mode == "live":
        payload["items"] = fetch_live(as_of, cfg, bearer)
    else:
        payload["digest_hints"]["notable_accounts"] = [
            a["handle"] for a in (cfg.get("accounts") or [])
        ]

    dest_dir = out_dir or root / "data" / "social"
    dest_dir.mkdir(parents=True, exist_ok=True)
    out_path = dest_dir / f"x_{as_of.isoformat()}.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="X ingest → data/social/x_<date>.json")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args()
    path = run_x_ingest(args.date, config_path=args.config, out_dir=args.out_dir)
    print(path)


if __name__ == "__main__":
    main()