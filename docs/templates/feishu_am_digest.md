# Feishu morning digest template (US-Desk)

Plain-text body for `notify feishu --kind am`. Keep total **< 20 KB**.

`send_text` prepends `FEISHU_WEBHOOK_KEYWORD` when set (same as EOD). Body example after prefix:

```
早报 | {YYYY-MM-DD} ET

【宏观】
- ...
- Regime: risk-on / risk-off / mixed

【舆情 X】§1b
- ...
- Cashtags: $TICKER — one line each (top 3)

【板块】（仅非空 GICS）
- Tech: ...
- Fin: ...

【风险】
- L/M/H — one line

【观察名单】
| Ticker | Bias | Why |
| ... |

全文: repo docs/daily/{date}_brief.md
```

Engineering: map from `docs/daily/<date>_brief.md` or structured fields; Mandy authors source brief daily.