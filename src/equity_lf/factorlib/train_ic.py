"""Train-only Rank IC for the registered price factors on the current S&P cache.

    python -m equity_lf.factorlib.train_ic fetch
    python -m equity_lf.factorlib.train_ic run

``fetch`` writes a dated constituent snapshot and daily bars from 2013-01-01
through 2023-12-31. It refuses an end date after 2023. ``run`` scores E001
through E015 on the training sample only. Validation and test are not opened.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .definitions import register_price_factors
from .library import TRAIN_START, FactorTestReport, run_factor_test
from .sp500_cache import (
    WARMUP_START,
    SnapshotDescriptors,
    assert_train_fetch,
    bars_directory,
    build_members,
    choose_shares,
    download_symbol_records,
    fetch_html,
    load_bars,
    load_membership,
    membership_path,
    parse_constituents,
    share_fields_from_ticker,
    write_membership,
    write_symbol_bars,
    bars_from_records,
)

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
CAVEAT = (
    "This is the current S&P 500 snapshot priced with yfinance, not the "
    "historical membership and not an all-market Rank IC. Names that left "
    "the index are missing. Share counts are the download-day snapshot "
    "times that session's close. Industry is GICS sector. Sample: train "
    f"{TRAIN_START.isoformat()} through 2023-12-31. Validation and test were not opened."
)


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def format_train_report(report: FactorTestReport, *, as_of: date, symbols: int, dropped_late: int) -> str:
    lines = [
        "# E001–E015 training Rank IC",
        "",
        CAVEAT,
        "",
        f"Snapshot date: {as_of.isoformat()}. Names on the list: {symbols}. "
        f"Bars on or after 2024-01-01 dropped while loading: {dropped_late}.",
        "",
        "| Factor | Horizon | Days | Rank IC | IC t-stat | Factor return | Long-short |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for factor in report.factors:
        for split in factor.splits:
            if split.split != "train":
                raise ValueError(f"report contains {split.split}, expected only train")
            for horizon in split.horizons:
                ic = horizon.ic
                lines.append(
                    "| {name} | {horizon} | {n} | {mean} | {tstat} | {ret} | {spread} |".format(
                        name=factor.name,
                        horizon=horizon.horizon,
                        n=0 if ic is None else ic.n,
                        mean="" if ic is None else f"{ic.mean:.4f}",
                        tstat="" if ic is None else f"{ic.tstat:.2f}",
                        ret="" if horizon.mean_factor_return is None else f"{horizon.mean_factor_return:.6f}",
                        spread="" if horizon.mean_long_short is None else f"{horizon.mean_long_short:.6f}",
                    )
                )
    lines.extend(["", "## Dependence above 0.70", ""])
    if not report.redundant:
        lines.append("No pair of processed training exposures has a median absolute correlation above 0.70.")
    else:
        lines.append("| Keep | Drop candidate | Median abs corr | Days |")
        lines.append("| --- | --- | --- | --- |")
        for pair in report.redundant:
            lines.append(
                f"| {pair.left} | {pair.right} | {pair.median_abs_corr:.3f} | {pair.n_days} |"
            )
        lines.append("")
        lines.append("The library does not delete the later factor. The lower id stays.")
    lines.append("")
    return "\n".join(lines)


def fetch_snapshot(root: Path, as_of: date, start: date, end: date) -> tuple[Path, Path]:
    assert_train_fetch(start, end)
    constituents = parse_constituents(fetch_html(WIKI_URL))
    shares = {}
    for row in constituents:
        ticker = row["ticker"]
        try:
            shares[ticker] = choose_shares(share_fields_from_ticker(ticker))
        except Exception as exc:
            print(f"{ticker}: share snapshot skipped ({exc})", file=sys.stderr)
            shares[ticker] = (None, "")
    members = build_members(constituents, shares, as_of)
    universe = membership_path(root, as_of)
    write_membership(universe, members)
    directory = bars_directory(root)
    for member in members:
        records = download_symbol_records(member.ticker, start, end)
        bars, _late, _invalid = bars_from_records(member.ticker, records)
        if bars:
            write_symbol_bars(directory / f"{member.ticker}.csv", bars)
        else:
            print(f"{member.ticker}: no usable train bars", file=sys.stderr)
    return universe, directory


def run_train(universe: Path, bars: Path) -> str:
    members = load_membership(universe)
    loaded = load_bars(bars, [member.ticker for member in members])
    if loaded.dropped_late:
        print(
            f"dropped {loaded.dropped_late} bars on or after 2024-01-01",
            file=sys.stderr,
        )
    report = run_factor_test(
        register_price_factors(),
        loaded.data,
        SnapshotDescriptors(members),
        sample="train",
    )
    as_of = members[0].as_of
    return format_train_report(
        report,
        as_of=as_of,
        symbols=len(members),
        dropped_late=loaded.dropped_late,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m equity_lf.factorlib.train_ic")
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="download the current S&P snapshot and train bars")
    fetch.add_argument("--as-of", default=date.today().isoformat())
    fetch.add_argument("--start", default=WARMUP_START.isoformat())
    fetch.add_argument("--end", default="2024-01-01")
    run = sub.add_parser("run", help="score E001-E015 on the training sample only")
    run.add_argument("--universe", type=Path)
    run.add_argument("--bars", type=Path)
    run.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    root = repo_root()
    if args.command == "fetch":
        start = date.fromisoformat(args.start)
        end = date.fromisoformat(args.end)
        universe, directory = fetch_snapshot(root, date.fromisoformat(args.as_of), start, end)
        print(f"wrote {universe}")
        print(f"wrote bars under {directory}")
        return 0
    universe = args.universe or _latest_universe(root)
    bars = args.bars or bars_directory(root)
    text = run_train(universe, bars)
    out = args.out or (root / "data" / "runs" / "equity_e001_e015_train.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"wrote {out}")
    return 0


def _latest_universe(root: Path) -> Path:
    directory = root / "data" / "universe"
    files = sorted(directory.glob("sp500_asof_*.csv"))
    if not files:
        raise FileNotFoundError(
            f"no sp500_asof_*.csv under {directory}; run the fetch command first"
        )
    return files[-1]


if __name__ == "__main__":
    raise SystemExit(main())
