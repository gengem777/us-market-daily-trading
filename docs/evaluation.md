# 策略验收标准（`src/evaluation/`）

两套回测框架（`equity_lf` / `futures_cta`）输出的净值曲线，统一由 `evaluation` 打分。模块只读净值/日收益序列，不依赖任何引擎。

## 交接给 Chak 时需要提供

1. 扣成本后的净值曲线（框架 `result.nav_curve` / `result.equity_curve`），覆盖研究期和样本外期。
2. `n_trials`：实验登记里的**全部**变体数（包括失败、放弃的版本），以及这些变体在研究期的 Sharpe 列表。
3. 跨资产结果：同一套冻结规则在其他资产组上的 Sharpe（股票：其他板块或股票池；CTA：其他品种组）。
4. 参数邻域网格：参数索引元组 → Sharpe，以及选定的那一点。

## 时间切分

- 研究期：2018-12-31 及以前。挖因子、调参、walk-forward 只在这段做（`walk_forward_windows`）。
- 样本外：2019-01-01 起。参数冻结后只跑一次。

## 通过门槛（`Gates`，改动需老板同意）

| 检查项 | 门槛 |
|---|---|
| 样本外 Sharpe | > 0，且 ≥ 研究期 Sharpe 的 50% |
| 样本外最大回撤 | 不超过研究期最大回撤的 1.5 倍 |
| Deflated Sharpe | ≥ 0.95（按全部登记变体数扣减） |
| 逐年稳定 | 研究期 ≥ 60% 的年份为正收益 |
| 跨资产 | ≥ 2/3 的资产组为正 Sharpe |
| 参数高原 | 邻域平均 Sharpe ≥ 选定点的 70% |

```python
from evaluation import evaluate
report = evaluate("cta_tsmom", result.nav_curve, n_trials=12,
                  trial_sharpes_annual=[...], cross_asset_sharpes={...},
                  plateau_grid={...}, plateau_chosen=(1, 1))
print(report.to_markdown())
```

## 组合层

`combine_sleeves` 把多个策略的日收益按风险预算合成：先按各自滞后的 EWMA 波动缩放，再整体调到目标波动（默认 10%），并设杠杆上限和回撤刹车（回撤超过 10% 开始减仓，超过 20% 降到 50% 仓位）。所有缩放只用 t-1 日及以前的数据。
