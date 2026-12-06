"""Feishu custom bot webhook (text messages)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import ssl
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

FEISHU_AM_MAX_BYTES = 20 * 1024


def _ssl_context() -> ssl.SSLContext:
    cafile = os.environ.get("SSL_CERT_FILE", "").strip()
    if cafile:
        return ssl.create_default_context(cafile=cafile)
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _webhook_config() -> tuple[str, str | None, str | None]:
    url = os.environ.get("FEISHU_WEBHOOK_URL", "").strip()
    if not url:
        raise RuntimeError(
            "FEISHU_WEBHOOK_URL is not set (export it or use repo .env; never commit)"
        )
    secret = os.environ.get("FEISHU_WEBHOOK_SECRET", "").strip() or None
    keyword = os.environ.get("FEISHU_WEBHOOK_KEYWORD", "").strip() or None
    return url, secret, keyword


def sign_payload(secret: str, timestamp: str) -> str:
    """Feishu bot v2 sign — matches open.feishu.cn custom bot sample."""
    string_to_sign = f"{timestamp}\n{secret}"
    digest = hmac.new(string_to_sign.encode("utf-8"), digestmod=hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def build_text_body(text: str, *, secret: str | None, keyword: str | None) -> dict[str, Any]:
    if keyword and keyword not in text:
        text = f"{keyword} {text}"
    body: dict[str, Any] = {"msg_type": "text", "content": {"text": text}}
    if secret:
        ts = str(int(time.time()))
        body["timestamp"] = ts
        body["sign"] = sign_payload(secret, ts)
    return body


def send_text(
    text: str,
    *,
    webhook_url: str | None = None,
    secret: str | None = None,
    keyword: str | None = None,
) -> None:
    url = webhook_url or _webhook_config()[0]
    if secret is None and keyword is None and webhook_url is None:
        _, sec, kw = _webhook_config()
        secret, keyword = sec, kw
    body = build_text_body(text, secret=secret, keyword=keyword)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Feishu webhook HTTP {e.code}: {detail}") from e
    if payload.get("code") not in (0, None):
        raise RuntimeError(f"Feishu webhook error: {payload}")


def feishu_am_path(as_of: date, *, repo_root: Path | None = None) -> Path:
    root = repo_root or Path.cwd()
    return root / "docs" / "daily" / f"{as_of.isoformat()}_feishu_am.txt"


def resolve_notify_text(
    *,
    kind: str,
    text: str | None = None,
    file: Path | None = None,
    as_of: date | None = None,
    repo_root: Path | None = None,
) -> str:
    if sum(x is not None for x in (text, file, as_of)) != 1:
        raise ValueError("provide exactly one of --text, --file, or --as-of")

    if text is not None:
        body = text
    elif file is not None:
        body = file.read_text(encoding="utf-8")
    else:
        assert as_of is not None
        path = feishu_am_path(as_of, repo_root=repo_root)
        if not path.is_file():
            raise FileNotFoundError(
                f"morning digest file not found: {path} "
                "(author plain text for Feishu; see docs/templates/feishu_am_digest.md)"
            )
        body = path.read_text(encoding="utf-8")

    body = body.strip()
    if not body:
        raise ValueError("message body is empty")

    if kind == "am":
        encoded = body.encode("utf-8")
        if len(encoded) > FEISHU_AM_MAX_BYTES:
            raise ValueError(
                f"morning digest exceeds {FEISHU_AM_MAX_BYTES} bytes "
                f"({len(encoded)} bytes); shorten per template"
            )
    return body