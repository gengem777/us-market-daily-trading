"""Acceptance report: the desk's single standard for judging a strategy.

Gates (defaults; owner-approved changes only):
- held-out Sharpe > 0 and >= 50% of research Sharpe
- held-out max drawdown no worse than 1.5x the research max drawdown
- Deflated Sharpe (research period, all registered variants) >= 0.95
- at least 60% of research years with positive return
- cross-asset: >= 2/3 of groups positive (when provided)
- parameter plateau ratio >= 0.7 (when provided)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .metrics import Series, perf_stats, returns_from_nav
from .overfit import annual_to_period_sr, cross_asset_consistency, deflated_sharpe_ratio, parameter_plateau
from .splits import DEFAULT_SPLIT, split_returns, yearly_stats


@dataclass(frozen=True)
class Gates:
    oos_sharpe_ratio_min: float = 0.5
    oos_mdd_multiple_max: float = 1.5
    dsr_min: float = 0.95
    positive_year_share_min: float = 0.6
    cross_asset_positive_share_min: float = 2 / 3
    plateau_ratio_min: float = 0.7


@dataclass
class AcceptanceReport:
    name: str
    research: dict[str, float]
    held_out: dict[str, float]
    yearly: dict[int, dict[str, float]]
    dsr: float
    n_trials: int
    cross_asset: dict[str, float] | None
    plateau: dict[str, float] | None
    checks: dict[str, bool] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(self.checks.values())

    def to_markdown(self) -> str:
        def row(label: str, key: str, pct: bool = False) -> str:
            f = (lambda v: f"{v:.1%}") if pct else (lambda v: f"{v:.2f}")
            return f"| {label} | {f(self.research.get(key, 0.0))} | {f(self.held_out.get(key, 0.0))} |"

        lines = [
            f"## {self.name} — {'PASS' if self.passed else 'FAIL'}",
            "",
            "| 指标 | 研究期 | 样本外 |",
            "|---|---|---|",
            row("Sharpe（扣成本）", "sharpe"),
            row("年化收益", "cagr", pct=True),
            row("年化波动", "ann_vol", pct=True),
            row("最大回撤", "max_drawdown", pct=True),
            row("Calmar", "calmar"),
            row("Sortino", "sortino"),
            "",
            f"Deflated Sharpe: {self.dsr:.3f}（登记变体数 {self.n_trials}）",
        ]
        if self.cross_asset:
            ca = self.cross_asset
            lines.append(
                f"跨资产: {int(ca['n_groups'])} 组，正收益占比 {ca['positive_share']:.0%}，"
                f"平均 Sharpe {ca['mean_sharpe']:.2f}，最差 {ca['min_sharpe']:.2f}"
            )
        if self.plateau:
            lines.append(
                f"参数邻域: 选定 {self.plateau['chosen']:.2f}，邻域均值 {self.plateau['neighbour_mean']:.2f}，"
                f"高原比 {self.plateau['plateau_ratio']:.2f}"
            )
        lines += ["", "| 年份 | Sharpe | 收益 | 最大回撤 |", "|---|---|---|---|"]
        for y, s in self.yearly.items():
            lines.append(f"| {y} | {s.get('sharpe', 0):.2f} | {s.get('cagr', 0):.1%} | {s.get('max_drawdown', 0):.1%} |")
        lines += ["", "检查项: " + "，".join(f"{k} {'✓' if v else '✗'}" for k, v in self.checks.items())]
        return "\n".join(lines)


def evaluate(
    name: str,
    nav_curve: Series,
    n_trials: int,
    trial_sharpes_annual: list[float] | None = None,
    split_date: date = DEFAULT_SPLIT,
    cross_asset_sharpes: dict[str, float] | None = None,
    plateau_grid: dict[tuple, float] | None = None,
    plateau_chosen: tuple | None = None,
    gates: Gates = Gates(),
) -> AcceptanceReport:
    """Score one net-of-cost NAV curve against the desk gates.

    ``n_trials`` is the full experiment-registry count (failed variants
    included). ``trial_sharpes_annual`` are those variants' research-period
    Sharpes; their variance sets the DSR hurdle. If omitted, a conservative
    variance of (0.5 annual SR)^2 is assumed.
    """
    rets = returns_from_nav(nav_curve)
    ins, oos = split_returns(rets, split_date)
    research, held_out = perf_stats(ins), perf_stats(oos)
    yearly = yearly_stats(ins)

    if trial_sharpes_annual and len(trial_sharpes_annual) > 1:
        ts = [annual_to_period_sr(s) for s in trial_sharpes_annual]
        m = sum(ts) / len(ts)
        var_sr = sum((t - m) ** 2 for t in ts) / (len(ts) - 1)
    else:
        var_sr = annual_to_period_sr(0.5) ** 2
    dsr = deflated_sharpe_ratio(
        annual_to_period_sr(research.get("sharpe", 0.0)),
        len(ins),
        max(n_trials, 1),
        var_sr,
        research.get("skew", 0.0),
        research.get("kurtosis", 3.0),
    )

    ca = cross_asset_consistency(cross_asset_sharpes) if cross_asset_sharpes else None
    pl = parameter_plateau(plateau_grid, plateau_chosen) if plateau_grid and plateau_chosen else None

    is_sr, oos_sr = research.get("sharpe", 0.0), held_out.get("sharpe", 0.0)
    is_dd, oos_dd = research.get("max_drawdown", 0.0), held_out.get("max_drawdown", 0.0)
    years = list(yearly.values())
    checks = {
        "样本外Sharpe": oos_sr > 0 and is_sr > 0 and oos_sr >= gates.oos_sharpe_ratio_min * is_sr,
        "样本外回撤": is_dd < 0 and oos_dd >= gates.oos_mdd_multiple_max * is_dd,
        "DSR": dsr >= gates.dsr_min,
        "逐年稳定": bool(years)
        and sum(1 for s in years if s.get("cagr", 0) > 0) / len(years) >= gates.positive_year_share_min,
    }
    if ca:
        checks["跨资产"] = ca["positive_share"] >= gates.cross_asset_positive_share_min
    if pl:
        checks["参数高原"] = pl["plateau_ratio"] >= gates.plateau_ratio_min

    return AcceptanceReport(name, research, held_out, yearly, dsr, n_trials, ca, pl, checks)
