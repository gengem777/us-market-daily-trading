# Equity factor definitions v0

Status: definitions frozen before any Rank IC is computed. This note has no IC, t-stat, or Sharpe.

Owner: Vincent for the definitions. The single-factor test already on main is `equity_lf.factorlib`, described in `docs/factors/equity_factor_library_v0.md`. This file does not add a second test. Grace owns the futures library. The two tests share one shape and the 0.70 rule. They do not share a universe.

`E001` uses the same 12-1 formula as the frozen strategy in `docs/strategy/equity_mom_12_1_v0.md`. This file does not change that strategy, its parameters, or its sample clock.

## What this round does not claim

There is no point-in-time all-market tape that includes delistings. A result on the current S&P cache is a method check, not a full-market Rank IC. Validation (2024-01-01 through 2025-12-31) and test (2026-01-01 through 2026-12-08, closed sessions only) stay unread until the owner confirms the split. Even after that, those windows stay closed until this train set is frozen.

Changing a lookback and assigning a new id does not count. That trial is logged and is expected to lose the correlation gate. Analyst revisions, option surfaces, news, and short interest are not in these one hundred. Adding one later is a new trial, not a replacement chosen after seeing a result.

## Clock

The dates are the ones already coded in `equity_lf.factorlib`. Boundary years belong to the later window. Sessions before 2018-01-01 are warmup only. A forward return whose exit falls in another sample is dropped.

- Train: 2018-01-01 through 2023-12-31. This is the only sample a call may open until the owner confirms the split.
- Validation: 2024-01-01 through 2025-12-31. One call, after the training definitions stay frozen. It can reject a factor. It cannot add one or choose a lookback.
- Test: 2026-01-01 through 2026-12-08. One call, after validation. A session counts only after it has closed.

A value on day t uses only data published at or before the close of t. The harness scores horizons 5, 10, and 20. None of the three is used to choose a winner.

## Processing

The harness winsorizes at 5 median absolute deviations, neutralizes industry and log float cap, then z-scores. Missing names are omitted. The factor-return regression weights by the square root of float cap. Float cap is not replaced by total cap.

The market return inside `E016` through `E021` has to be the equal-weight return of names that had a bar that session, including names that later delist. It is not a revised index, and v0 does not subtract a Treasury bill. The context currently lists only names trading today, so those six factors are not registered until a prior-session membership list exists. Adding a Treasury bill is a new trial.

## Independence

The harness lists pairs whose median absolute Pearson correlation of processed training exposures is above 0.70. It does not delete them. Keep the factor registered earlier, not the one with the higher training IC. These definitions register in id order, so the lower id is the one that stays. A different lookback is not a new id.

## Filing contract

A 10-Q or 10-K is usable at the first close at or after its SEC `acceptanceDateTime`. Use the latest usable filing. A lagged comparison uses the filing that was usable at that earlier date, not a restatement. Trailing four quarters sum four non-overlapping fiscal quarters. If a required field is absent, the factor is absent. A reported zero stays zero. Do not substitute basic EPS for diluted EPS, total cap for float cap, or an empty research-and-development line for zero.

Fields required, and no others: diluted EPS, revenue, cost of goods sold, selling general and administrative expense, interest expense, operating income, net income, operating cash flow, cash, total assets, current assets, inventory, receivables, net property plant and equipment, goodwill, current liabilities, accounts payable, short-term debt, long-term debt, total liabilities, book equity, retained earnings, cash dividends, share repurchase, cash from equity issuance, capital expenditure, depreciation, research and development, special items, tax expense, pretax income, lease liabilities, deferred revenue, plus the filing's fiscal period and acceptance timestamp. Shares used in market equity are split-adjusted shares known at t, not a later split applied backward.

## Variant count

The training pass is in `equity_e001_e015_train_ic_v0.md`. Formulas in this file were not changed for that pass. Validation and test have not been scored.

- Pre-registered definitions: 100. One window each.
- Scored trials on this harness: 1. E001 through E015, train 2018-01-01 through 2023-12-31, current S&P 500 yfinance snapshot as of 2026-12-08. Not a full-market result.
- Extra lookback trials: 0. A new window would be logged here and would not receive a new id.
- Abandoned before any score: 1. `E019` was first written as the sum of in-sample residuals. An intercept forces that sum to zero, so the definition was changed to the intercept. No price was scored on the discarded formula.
- Written earlier and not promoted: 3. A 6-month momentum, a volatility-scaled 12-1 momentum, and a frog-in-the-pan momentum. They were not run on this sample split and are not library members.

## Availability

| Code | When a value may be used | Test status now |
| --- | --- | --- |
| P | Close of t, using bars dated on or before t | Registered. Training Rank IC for E001–E015 is in `equity_e001_e015_train_ic_v0.md`. That run is the 2026-12-08 S&P 500 snapshot, not a full-market result |
| M | Close of t, after each past session has a membership list that includes later delistings | Not registered. Not testable |
| I | Close of t, plus the point-in-time industry code | Not registered. Not testable |
| S | Close of t, plus split-adjusted shares known at t | Not registered. Not testable |
| F | First close at or after `acceptanceDateTime`. A lagged field uses the filing that was usable at the earlier date. Every F row also needs the fiscal period | Not registered. Not testable |
| FS | Same filing clock as F. Market equity uses the price and split-adjusted shares known at that close | Not registered. Not testable |

## Factors

Higher means the pre-registered long side. `P` is split-adjusted close. Returns are simple. Standard deviation and skewness use the population divisor (divide by n). Inputs are the fields. `When` is the availability code.

| Id | Name | Inputs | When | Formula |
| --- | --- | --- | --- | --- |
| E001 | mom_12_1 | close | P | P[t-21] / P[t-252] - 1 |
| E002 | rev_21 | close | P | -(P[t] / P[t-21] - 1) |
| E003 | ltrev_5y | close | P | -(P[t-252] / P[t-1260] - 1) |
| E004 | near_high | close | P | P[t] / max of the last 252 closes, including t |
| E005 | max_21 | close | P | minus the maximum daily return in the last 21 sessions |
| E006 | skew_252 | close | P | minus the skewness of the last 252 daily returns |
| E007 | overnight | open, close | P | mean of open[k] / close[k-1] - 1 over 21 sessions |
| E008 | intraday | open, close | P | minus the mean of close[k] / open[k] - 1 over 21 sessions |
| E009 | hl_range | high, low, close | P | minus the mean of (high - low) / close over 21 sessions |
| E010 | clv | high, low, close | P | mean of (close - low) / (high - low) over 21 sessions with high above low |
| E011 | zero_vol | volume | P | fraction of the last 21 sessions with volume equal to 0 |
| E012 | amihud | close, volume | P | mean of absolute daily return / (close times volume) over sessions with volume above 0, last 21 |
| E013 | vol_shock | volume | P | minus (volume over 5 sessions) / (volume over 21 sessions) |
| E014 | cheap | close | P | minus the log of P[t] |
| E015 | season | close, date | P | mean same-calendar-month return in each of the prior 5 years; drop a year whose month intersects the last 21 sessions |
| E016 | beta | close; equal-weight return of that session's members | M | minus the slope of 252 daily returns on the universe equal-weight return |
| E017 | down_beta | close; equal-weight return of that session's members | M | minus that slope using only days with a negative market return; absent if fewer than 30 such days |
| E018 | ivol | close; equal-weight return of that session's members | M | minus the residual standard deviation of a 21-day regression on the market |
| E019 | res_mom | close; equal-weight return of that session's members | M | intercept of the stock return on the market from t-252 through t-21. The in-sample residual sum is not used, because an intercept forces that sum to zero |
| E020 | coskew | close; equal-weight return of that session's members | M | minus mean of demeaned stock return times squared demeaned market return, divided by (stock std times market variance), over 252 sessions |
| E021 | delay | close; equal-weight return of that session's members | M | 1 minus restricted R-squared over unrestricted R-squared, 63 sessions, four market lags |
| E022 | ind_mom | E001; point-in-time industry | I | leave-one-out equal-weight mean of E001 in the point-in-time industry; absent if fewer than 5 peers |
| E023 | turnover | volume; split-adjusted shares | S | minus the mean of volume / split-adjusted shares over 21 sessions |
| E024 | share_chg | split-adjusted shares | S | minus (log shares[t] - log shares[t-252]) |
| E025 | sue | diluted EPS | F | standardized unexpected earnings: quarterly diluted EPS minus the quarter four back, minus its own history, divided by that history's standard deviation; at least 4 prior surprises |
| E026 | sales_sue | revenue | F | E025 applied to quarterly revenue |
| E027 | cfo_sue | operating cash flow | F | E025 applied to quarterly operating cash flow |
| E028 | gp | revenue, cogs, assets | F | (trailing-four-quarter revenue minus cost of goods sold) / assets |
| E029 | op_be | revenue, cogs, sga, interest, book equity | F | (trailing revenue - cogs - sga - interest) / book equity; absent if book equity is not positive |
| E030 | roe | net income, book equity | F | trailing earnings / book equity; absent if book equity is not positive |
| E031 | roa | net income, assets | F | trailing earnings / assets |
| E032 | cfo_a | operating cash flow, assets | F | trailing operating cash flow / assets |
| E033 | accruals | net income, operating cash flow, assets | F | minus (trailing earnings - trailing operating cash flow) / assets |
| E034 | bs_accr | current assets, cash, current liabilities, short-term debt, depreciation, assets | F | minus (change in current assets - change in cash - change in current liabilities + change in short-term debt - trailing depreciation) / assets; changes are versus four quarters ago |
| E035 | ag | assets | F | minus (assets / assets four quarters ago - 1) |
| E036 | sg | revenue | F | minus (trailing revenue / prior trailing revenue - 1) |
| E037 | inv_g | inventory | F | minus (inventory / inventory four quarters ago - 1) |
| E038 | rec_g | receivables | F | minus (receivables / receivables four quarters ago - 1) |
| E039 | ppe_g | net property plant and equipment | F | minus (net property plant and equipment / its value four quarters ago - 1) |
| E040 | noa | assets, cash, liabilities, short-term debt, long-term debt | F | minus [(assets - cash) - (liabilities - short-term debt - long-term debt)] / assets |
| E041 | dnoa | same fields as E040 | F | minus the four-quarter change in the raw E040 ratio, before E040's leading minus |
| E042 | bm | book equity, close, split-adjusted shares | FS | book equity / market equity |
| E043 | ep | net income, close, split-adjusted shares | FS | trailing earnings / market equity |
| E044 | sp | revenue, close, split-adjusted shares | FS | trailing revenue / market equity |
| E045 | cfp | operating cash flow, close, split-adjusted shares | FS | trailing operating cash flow / market equity |
| E046 | dy | cash dividends, close, split-adjusted shares | FS | trailing cash dividends / market equity |
| E047 | payout | cash dividends, net income | F | trailing dividends / trailing earnings; absent if earnings are not positive |
| E048 | npayout | cash dividends, repurchase, equity issuance, close, split-adjusted shares | FS | (trailing dividends + trailing repurchase - trailing equity issuance) / market equity |
| E049 | lev | liabilities, assets | F | minus liabilities / assets |
| E050 | current | current assets, current liabilities | F | current assets / current liabilities; absent if current liabilities are not positive |
| E051 | cash | cash, assets | F | cash / assets |
| E052 | dissue | short-term debt, long-term debt, assets | F | minus (debt - debt four quarters ago) / assets four quarters ago; debt is short-term plus long-term |
| E053 | eissue | equity issuance, assets | F | minus trailing cash from equity issuance / assets |
| E054 | rd | research and development, assets | F | trailing research and development / assets; absent if the line is not reported |
| E055 | capex | capital expenditure, assets | F | minus trailing capital expenditure / assets |
| E056 | evol | net income, assets | F | minus the standard deviation of quarterly earnings / assets over 8 quarters |
| E057 | svol | revenue, assets | F | minus the standard deviation of quarterly revenue / assets over 8 quarters |
| E058 | gm | revenue, cogs | F | (trailing revenue - trailing cogs) / trailing revenue; absent if revenue is not positive |
| E059 | dgm | revenue, cogs | F | E058 minus E058 from four quarters earlier |
| E060 | sga | sga, assets | F | minus trailing sga / assets |
| E061 | cover | operating income, interest | F | trailing operating income / trailing interest; absent if interest is not positive |
| E062 | spi | special items, assets | F | minus trailing special items / assets |
| E063 | wc | current assets, current liabilities, assets | F | (current assets - current liabilities) / assets |
| E064 | re | retained earnings, assets | F | retained earnings / assets |
| E065 | fscore | net income, operating cash flow, assets, liabilities, current assets, current liabilities, revenue, cogs, split-adjusted shares | F | Piotroski score below, from 0 to 9 |
| E066 | streak | diluted EPS | F | count of consecutive most-recent quarters with diluted EPS above the quarter four back, capped at 8 |
| E067 | aturn | revenue, assets | F | trailing revenue / assets |
| E068 | rturn | revenue, receivables | F | trailing revenue / receivables; absent if receivables are not positive |
| E069 | iturn | cogs, inventory | F | trailing cogs / inventory; absent if inventory is not positive |
| E070 | ap_g | accounts payable | F | payables / payables four quarters ago - 1 |
| E071 | ddiv | cash dividends | F | sign of trailing dividends minus prior trailing dividends, in -1, 0, 1 |
| E072 | repo | repurchase, close, split-adjusted shares | FS | trailing repurchase / market equity |
| E073 | dcash | cash | F | cash / cash four quarters ago - 1; absent if prior cash is not positive |
| E074 | eg | net income | F | trailing earnings / prior trailing earnings - 1; absent if prior earnings are not positive |
| E075 | oia | operating income, assets | F | trailing operating income / assets |
| E076 | ebitda | operating income, depreciation, assets | F | (trailing operating income + trailing depreciation) / assets |
| E077 | pm | net income, revenue | F | trailing earnings / trailing revenue; absent if revenue is not positive |
| E078 | om | operating income, revenue | F | trailing operating income / trailing revenue; absent if revenue is not positive |
| E079 | cq | operating cash flow, net income | F | trailing operating cash flow / absolute trailing earnings; absent if earnings are 0 |
| E080 | capex_da | capital expenditure, depreciation | F | minus trailing capex / trailing depreciation; absent if depreciation is not positive |
| E081 | rd_s | research and development, revenue | F | trailing research and development / trailing revenue; absent if the line is not reported or revenue is not positive |
| E082 | gw | goodwill, assets | F | minus goodwill / assets; absent if goodwill is not reported |
| E083 | cissue | book equity, net income, assets | F | minus (book equity - book equity four quarters ago - trailing earnings) / assets four quarters ago |
| E084 | quick | current assets, inventory, current liabilities | F | (current assets - inventory) / current liabilities; absent if inventory is not reported or current liabilities are not positive |
| E085 | ltd | long-term debt, assets | F | minus long-term debt / assets |
| E086 | int_a | interest, assets | F | minus trailing interest / assets |
| E087 | taxq | tax expense, pretax income | F | trailing tax / trailing pretax income; absent if pretax income is not positive |
| E088 | fcf_a | operating cash flow, capital expenditure, assets | F | (trailing operating cash flow - trailing capex) / assets |
| E089 | fcf_y | operating cash flow, capital expenditure, close, split-adjusted shares | FS | (trailing operating cash flow - trailing capex) / market equity |
| E090 | ev_ebit | operating income, close, split-adjusted shares, short-term debt, long-term debt, cash | FS | trailing operating income / (market equity + debt - cash); absent if the denominator is not positive |
| E091 | rd_g | research and development | F | trailing research and development / prior trailing research and development - 1; absent if the prior line is missing or not positive |
| E092 | cx_g | capital expenditure | F | minus (trailing capex / prior trailing capex - 1) |
| E093 | sga_g | sga | F | minus (trailing sga / prior trailing sga - 1) |
| E094 | dwc | current assets, current liabilities, assets | F | minus (change in E063's numerator) / assets four quarters ago |
| E095 | ccc | receivables, revenue, inventory, cogs, accounts payable | F | minus (receivables times 365 / trailing revenue + inventory times 365 / trailing cogs - payables times 365 / trailing cogs) |
| E096 | dgp | revenue, cogs, assets | F | E028 minus E028 from four quarters earlier |
| E097 | dat | revenue, assets | F | E067 minus E067 from four quarters earlier |
| E098 | loss | net income | F | 1 when trailing earnings are positive, otherwise 0 |
| E099 | lease | lease liabilities, assets | F | minus lease liabilities / assets; absent if the line is not reported |
| E100 | defrev | deferred revenue | F | deferred revenue / deferred revenue four quarters ago - 1; absent if the line is not reported or the prior value is not positive |

`E065`, one point each: trailing return on assets positive; trailing operating cash flow positive; trailing return on assets above its value four quarters ago; trailing operating cash flow above trailing earnings; liabilities / assets below its value four quarters ago; current ratio above its value four quarters ago; split-adjusted shares not above their level four quarters ago; gross margin above its value four quarters ago; asset turnover above its value four quarters ago.

## Code

`E001` is `momentum_12_1` in `src/equity_lf/strategies/mom_12_1.py`. `E002` through `E024` are pure functions in `src/equity_lf/factors.py`. They read only the sequences the caller passes. `E001` through `E015` are registered, in that order, as `CrossSectionalFactor` objects in `src/equity_lf/factorlib/definitions.py`. `E016` through `E024` wait on prior-session membership or split-adjusted shares. `E025` through `E100` wait on filings that carry `acceptanceDateTime`. Nothing here downloads a price or a filing.
