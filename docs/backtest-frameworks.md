# 回测框架说明（equity_lf / futures_cta）

两套**相互独立**的 event-driven 回测框架，按老板要求分模块：

| 模块 | 用途 | 负责研究 |
|---|---|---|
| `src/equity_lf/` | 股票日频（低频）策略回测 | Vincent |
| `src/futures_cta/` | 期货 CTA 策略回测 | Grace |

两套框架代码完全独立（不共享任何模块），接口风格一致，纯 Python 无第三方依赖（策略研究阶段可自由用 pandas，但喂给回测引擎的是框架的 Bar 对象）。

## 事件循环（两套框架相同的时序约定）

对每个交易日 t，严格按以下顺序执行——这个顺序本身就是防未来函数的机制：

1. **FILL/TRADE** — t-1 日收盘决策产生的订单，在 t 日**开盘价**成交（含滑点与手续费）。
2. **RELEASE** — 数据句柄释放 t 日的 bar。
3. **MARK** — 按 t 日收盘价 mark-to-market，记录净值曲线。
4. **DECIDE** — 策略基于截至 t 日（含）的历史做决策，产生 t+1 开盘执行的目标。

## 防未来函数（look-ahead）机制

- 策略**只能**通过 `ctx.history()` / `ctx.latest()` 取数据，数据句柄内部维护"已释放"游标，**物理上不可能**返回未来 bar。
- 引擎访问未释放日期的 bar 会抛 `LookAheadError`。
- 当日决策当日成交会抛异常（decision_day >= fill_day 校验）。
- 测试里有哨兵用例（`PeekingStrategy`）验证策略全程看不到未来数据。

## 策略接口

### 股票日频（equity_lf）

```python
from equity_lf import EquityStrategy, StrategyContext

class MyStrategy(EquityStrategy):
    def target_weights(self, ctx: StrategyContext) -> dict[str, float]:
        # ctx.history("AAPL", 60) -> 最近60根已释放日线
        # 返回目标权重（占总净值比例），未提及的票 = 0（清仓）
        return {"AAPL": 0.5, "MSFT": 0.5}
```

- 权重在 t 收盘决定、t+1 开盘按开盘价调仓；总杠杆（gross）超过 2.0 直接报错。
- 成本模型：`CostModel(commission_bps, slippage_bps)`。

### 期货 CTA（futures_cta）

```python
from futures_cta import CTAStrategy, CTAContext

class MyCTA(CTAStrategy):
    def target_positions(self, ctx: CTAContext) -> dict[str, float]:
        # 返回目标手数（有符号：正=多，负=空），未提及 = 平仓
        return {"ES": 2.0, "CL": -1.0}
```

- 需先定义 `Instrument(symbol, point_value, tick_size)`；盈亏 = Δ价格 × point_value × 手数，逐日盯市。
- 成本模型：`CTACostModel(slippage_ticks, commission_per_contract)`。
- 连续合约序列由研究者提供；注意拼接/复权只能用当时已知的换月信息。
- **换月成本**：引擎接受 `roll_calendar={symbol: {换月日期集合}}`；换月日对仍持有的每手合约收一笔往返成本（平旧+开新，各含滑点和佣金），记录在 `result.roll_charges`。价格跳空由后复权连续序列本身消化。换月日历由策略研究者提供（规则只许用当时已知的量/持仓量信息）。

### 逐合约引擎（Carry 等需要真实换月价差的策略）

`futures_cta.real_engine` 提供 `RealContractCTAEngine`：持仓、成交和 P&L 永远在真实合约上。

- `PerContractData(instruments, contracts_by_root, bars_by_contract)` — 点时逐合约 bar（如 ESH6/ESM6），同样物理上拿不到未来数据。
- `ActiveContractSchedule({root: [(生效日, 合约)]})` — 主力切换表，由研究者的换月规则生成（只许用当时已知的量/持仓量）。
- 换月日：按旧合约自己的开盘价平旧、新合约自己的开盘价开新，两腿各计滑点和佣金 → roll spread 用真实价格捕捉。
- 策略实现 `RealCTAStrategy.target_positions(ctx) -> {root: 有符号手数}`；连续序列只作为信号输入。
- 选择：TSMOM 这类只看连续序列方向的策略可用简化版 `CTABacktestEngine`+`roll_calendar`；Carry 等依赖期限结构的必须用 `RealContractCTAEngine`。

## 绩效指标

`equity_lf.summarize_equity_curve(curve)` / `futures_cta.summarize_nav_curve(curve)`
→ `total_return / cagr / sharpe（年化，252）/ max_drawdown / n_days`。

## 代码审核清单（提交策略代码前自查）

1. **未来函数**：是否只通过 `ctx` 取数？有没有直接读原始 DataFrame/文件并用了全量数据算指标（如用全样本均值/标准差做标准化）？
2. **当日成交**：有没有假设信号当天按收盘价成交？框架强制 t+1 开盘，别绕过。
3. **样本切分**：因子挖掘/调参只允许用样本内区间；样本外区间与其他资产上的表现需单独报告（Chak 的验收标准）。
4. **成本**：回测必须开启滑点和手续费，不接受零成本结果。
5. **存活偏差**：股票票池是否用了"今天还活着"的成分股名单回溯历史？
6. **复权/拼接**：股票分红拆股、期货换月的处理是否只用了当时可知信息。

运行测试：`python -m pytest tests/test_equity_lf_backtest.py tests/test_equity_mom_12_1.py tests/test_equity_factors.py tests/test_equity_factor_library.py tests/test_sp500_train_path.py tests/test_futu_quote.py tests/test_futures_cta_backtest.py tests/test_futures_cta_factors.py tests/test_futures_cta_real_engine.py tests/test_cta_tsmom.py tests/test_evaluation.py`
