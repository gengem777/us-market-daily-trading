from us_desk.notify.feishu import build_text_body, sign_payload


def test_sign_payload_deterministic() -> None:
    assert sign_payload("secret", "1000") == sign_payload("secret", "1000")
    assert sign_payload("secret", "1000") != sign_payload("secret", "1001")


def test_build_text_body_keyword_prefix() -> None:
    body = build_text_body("hello", secret=None, keyword="EOD")
    assert body["content"]["text"].startswith("EOD ")


def test_build_text_body_with_sign() -> None:
    body = build_text_body("x", secret="s", keyword=None)
    assert "sign" in body and "timestamp" in body