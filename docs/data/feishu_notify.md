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
us-desk run daily --as-of 2025-12-05 --feishu    # push eod_line after run
us-desk run daily --as-of 2025-12-05 --skip-feishu
```

If `FEISHU_WEBHOOK_URL` is set, `run daily` sends **EOD one-liner** unless `--skip-feishu`.

## Morning brief (optional)

When gengem777 chooses **EOD + 早报**, Mandy supplies short text; engineering may add `us-desk notify feishu --brief` later.