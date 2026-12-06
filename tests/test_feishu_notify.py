from datetime import date
from pathlib import Path

import pytest

from us_desk.notify.feishu import (
    FEISHU_AM_MAX_BYTES,
    build_text_body,
    feishu_am_path,
    resolve_notify_text,
    sign_payload,
)


def test_sign_payload_deterministic() -> None:
    assert sign_payload("secret", "1000") == sign_payload("secret", "1000")
    assert sign_payload("secret", "1000") != sign_payload("secret", "1001")


def test_build_text_body_keyword_prefix() -> None:
    body = build_text_body("hello", secret=None, keyword="EOD")
    assert body["content"]["text"].startswith("EOD ")


def test_build_text_body_with_sign() -> None:
    body = build_text_body("x", secret="s", keyword=None)
    assert "sign" in body and "timestamp" in body


def test_feishu_am_path() -> None:
    assert feishu_am_path(date(2025, 12, 5)).name == "2025-12-05_feishu_am.txt"


def test_resolve_notify_text_am_size_limit() -> None:
    big = "x" * (FEISHU_AM_MAX_BYTES + 1)
    with pytest.raises(ValueError, match="exceeds"):
        resolve_notify_text(kind="am", text=big)


def test_resolve_notify_text_requires_single_source() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        resolve_notify_text(kind="text", text="a", file=Path("/tmp/x"))


def test_resolve_notify_text_from_file(tmp_path: Path) -> None:
    f = tmp_path / "msg.txt"
    f.write_text("早报 body", encoding="utf-8")
    assert resolve_notify_text(kind="am", file=f) == "早报 body"