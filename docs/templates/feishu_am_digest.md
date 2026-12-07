# Feishu morning digest template (US-Desk)

Plain-text body for `notify feishu --kind am`. Keep total **< 20 KB**.

`send_text` prepends `FEISHU_WEBHOOK_KEYWORD` when set (same as EOD). Body example after prefix:

**Quality bar (owner):** Feishu 正文不能像标题堆砌；须有 **明确时点（含时区）** + **事件** + **预期/共识** + **若偏离时的潜在影响** + **desk 观点**（可参考频道附件多资产周报粒度）。

```
早报 | {YYYY-MM-DD} HH:MM 截止 ET（等价北京时间 HH:MM）

【时间轴】（必填，按时间升序；覆盖已发生隔夜 + 未来 24–48h）
- MM-DD HH:MM ET | 事件 | 共识/前值 | 影响：若 X 则 Y（资产/板块）| 观点：...
- （Fed 讲话、数据公布、财报、OPEX、拍卖、地缘窗口等，每条一行，禁止只写「FOMC 下周」无日时刻）

【宏观】
- 隔夜复盘：期货/利率/FX/大宗（有数字则写数字）
- Regime: risk-on / risk-off / mixed — 一句因果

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