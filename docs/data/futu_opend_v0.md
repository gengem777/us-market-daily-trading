# Futu OpenD quotes v0

Status: quote skeleton only. No orders, no account, no live trading.

Owner: qd-engineer for the adapter. Research still owns what a strategy does with a bar. The frozen daily 12-1 strategy, the futures TSMOM baseline, and E001–E015 are not changed by this file. Validation and test samples of the factor library stay closed.

## What it does

`us_desk.data.futu_quote` turns OpenD history rows into closed bars.

- Symbols are `US.*` only.
- Intervals are 1, 5, 15, and 60 minutes. Daily bars stay on the existing yfinance path. A daily `time_key` of midnight is not a session close, so this adapter refuses `1d` rather than release that bar early.
- Futu's reply on `K_1M` is that `time_key` is the end of the interval. A stamp of `09:31` is the bar from `09:30` to `09:31` in America/New_York. 5, 15, and 60 minute bars use that same end stamp.
- A bar is released only when its end is at or before the caller's `as_of`. The caller passes an aware clock. A bar that has not ended is omitted.
- A price outside the high-low range is omitted. Futu has described that shape as bad upstream data, not a legal print.
- Adjustment is `NONE`. Forward adjustment would apply later corporate actions to older bars, and this path does not do that.
- Session is regular hours. Extended hours and overnight are off.

## What it does not do

There is no trade context, no unlock, and no order call in this module. OpenD host and port come from the environment (`FUTU_OPEND_HOST`, `FUTU_OPEND_PORT`) or from `127.0.0.1:11111`. A password is not a parameter. Do not put one in the repo, the channel, or a research notebook.

`fetch_closed_bars` needs a local OpenD and the optional package `futu-api`. The unit tests do not open a socket and do not import that package.

```text
python -m us_desk.data.futu_quote probe
```

The probe only checks that TCP connects. It does not log in and it does not print the address.
