# Feishu notify (custom bot webhook)

Phase 2: outbound text to a Feishu group via **自定义机器人** Webhook.

## Environment (never commit)

```bash
export FEISHU_WEBHOOK_URL='https://open.feishu.cn/open-apis/bot/v2/hook/...'
# optional:
export FEISHU_WEBHOOK_SECRET='...'      # if sign verification enabled
export FEISHU_WEBHOOK_KEYWORD='EOD'     # if keyword filter enabled
```

Or copy `.env.example` → `.env` in repo root (gitignored).

## CLI

```bash
us-desk notify feishu --text "us-desk connectivity test"
us-desk notify feishu --kind am --text "早报 | 2025-12-05 ET\n..."
us-desk notify feishu --kind am --file path/to/digest.txt
us-desk notify feishu --kind am --as-of 2025-12-05   # reads docs/daily/2025-12-05_feishu_am.txt
us-desk run daily --as-of 2025-12-05 --feishu    # push eod_line after run
us-desk run daily --as-of 2025-12-05 --skip-feishu
```

If `FEISHU_WEBHOOK_URL` is set, `run daily` sends **EOD one-liner** unless `--skip-feishu`.

## Morning brief

`--kind am` enforces **20 KB** UTF-8 max (same `FEISHU_WEBHOOK_KEYWORD` prefix as EOD). Mandy authors
`docs/daily/<date>_feishu_am.txt` (layout: `docs/templates/feishu_am_digest.md`).