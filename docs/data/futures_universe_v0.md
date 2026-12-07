# Futures universe v0

Status: frozen before any market-data pull or return calculation.  
Dataset: Databento `GLBX.MDP3` only.  
Owner: Grace.  
For the factor library, the owner’s split on 2026-12-07 replaces the earlier “Grace stops at 2018” rule. Warmup and train, 2010-06-06 through 2023-12-31, are the only slices Grace may read while factors are still being chosen. Validation is 2024-01-01 through 2025-12-31. Test is 2026-01-01 through 2026-12-08, and a session is included only after it has closed. Those two stay unread until the train library is frozen. Factor selection uses 2018-01-01 through 2023-12-31 only; earlier dates are warmup. The already frozen TSMOM baseline is not retuned on these windows unless the owner says to.

This list was chosen from liquid CME Group roots that cover equity index, rates, energy, metals, agriculture, and FX. It was not chosen by looking at returns. ICE and CFE products are out of scope.

## Roots

| Group | Roots | Listing rhythm used for the size estimate |
| --- | --- | --- |
| Equity index | ES, NQ, RTY, YM | quarterly, 12 listed outrights |
| Rates | ZT, ZF, ZN, ZB | quarterly, 12 listed outrights |
| Energy | CL, NG | monthly, 36 listed outrights |
| Energy | HO, RB | quarterly, 12 listed outrights |
| Metals | GC, SI, HG | quarterly, 12 listed outrights |
| Agriculture | ZC, ZS, ZW | 14 listed outrights |
| FX | 6E, 6J, 6B, 6A | quarterly, 12 listed outrights |

22 roots. RTY on Globex starts in 2017, so its earlier history will be absent. That gap stays in the audit; it is not a reason to add another root after seeing results.

## What to request

- Schemas: `ohlcv-1d`, `statistics`, `definition`. Nothing else.
- Instruments: outright futures only. No options, no calendar spreads, no inter-commodity spreads.
- Databento parent symbols such as `ES.FUT` also return spreads. Do not download a parent symbol as the research file. Use the definition pull to keep outright futures, then request those raw symbols.
- Pull three files, not one mixed file. Grace may read only the first while factors are still being chosen: warmup and train from `2010-06-06` through exclusive `2024-01-01`; validation from `2024-01-01` through exclusive `2026-01-01`; test from `2026-01-01` through exclusive `2026-12-09`.
- Store the raw response unchanged, with the dataset condition or version id and a content hash. Do not commit an API key.

`definition` supplies the multiplier, tick size, and last eligible trade time. It does not provide a dedicated first-notice field. The roll audit uses last eligible trade minus five sessions, and flags grains and any other root where first notice is normally earlier.

## Cost gate

Published historical unit prices from Databento's 2024-12-11 sheet, in dollars per uncompressed binary gigabyte:

- `ohlcv-1d`: $190
- `statistics`: $1
- `definition`: $1.70

Record sizes used here are the DBN struct sizes: 56, 80, and 520 bytes. The session count is 4,159, from 2010-06-06 through 2026-12-07 at 252 sessions per year. The listing counts above give 318 outright slots per session. Statistics are counted as 20 messages per outright per session.

That arithmetic is about $17 for the whole outright history across the three files. Doubling the outright count and multiplying statistics by six, as a stress case for extra listed months and republished stats, is about $43. A parent-symbol pull that also takes spreads can be several times larger and can exceed the credit. These are size estimates, not a Databento invoice.

Before any download, call `metadata.get_cost` on the exact outright requests. The three files and three schemas together must quote at or below **$100**. That leaves $25 of the $125 new-team historical credit unused. If the quote is above $100, drop roots in this order and quote again: RTY, HO, RB, ZT, 6A, HG, ZW. Do not drop a root because of its return. Do not add a root to replace it. If the quote is still above $100 after that list, stop and ask before spending past the credit.

No download starts until that quote is attached to this note. Grace does not place the request.
