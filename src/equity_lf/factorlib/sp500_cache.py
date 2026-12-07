"""Current S&P 500 snapshot and the train-only bar cache.

The membership file is whoever is in the index on the download day. It is not
the membership of 2018, and it does not include names that have since left.
Rank IC on this cache is not an all-market result.

Prices stop at the last session of 2023. Validation and test bars are not
written and are dropped if a file already contains them. Warmup starts in
2013 so the frozen five-year price factors can be computed on the first
training session. Those earlier bars are not scored.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

from ..data import Bar, HistoricalDailyData
from ..strategy import StrategyContext
from .library import VALIDATION_START, DescriptorView, Descriptors

WARMUP_START = date(2013, 1, 1)
TRAIN_FETCH_END = VALIDATION_START
MEMBER_FIELDS = (
    "ticker",
    "name",
    "sector",
    "industry",
    "float_shares",
    "shares_source",
    "as_of_date",
)


@dataclass(frozen=True)
class Member:
    ticker: str
    name: str
    sector: str
    industry: str
    float_shares: float | None
    shares_source: str
    as_of: date


@dataclass(frozen=True)
class LoadedBars:
    data: HistoricalDailyData
    dropped_late: int
    dropped_invalid: int


def yahoo_symbol(symbol: str) -> str:
    """Yahoo writes class shares with a hyphen. The index list uses a dot."""

    return symbol.strip().upper().replace(".", "-")


def write_membership(path: Path, members: list[Member]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MEMBER_FIELDS)
        writer.writeheader()
        for member in members:
            writer.writerow(
                {
                    "ticker": member.ticker,
                    "name": member.name,
                    "sector": member.sector,
                    "industry": member.industry,
                    "float_shares": "" if member.float_shares is None else repr(member.float_shares),
                    "shares_source": member.shares_source,
                    "as_of_date": member.as_of.isoformat(),
                }
            )


def load_membership(path: Path) -> list[Member]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [field for field in MEMBER_FIELDS if field not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(missing)}")
        members: list[Member] = []
        for row in reader:
            ticker = yahoo_symbol(row["ticker"])
            if not ticker:
                continue
            raw_shares = row["float_shares"].strip()
            shares = float(raw_shares) if raw_shares else None
            members.append(
                Member(
                    ticker=ticker,
                    name=row["name"].strip(),
                    sector=row["sector"].strip(),
                    industry=row["industry"].strip(),
                    float_shares=shares,
                    shares_source=row["shares_source"].strip(),
                    as_of=date.fromisoformat(row["as_of_date"].strip()),
                )
            )
    if not members:
        raise ValueError(f"{path} has no constituents")
    return members


class _ConstituentsParser(HTMLParser):
    """Read the Wikipedia constituents table. No extra HTML library."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._capture = False
        self._in_row = False
        self._in_cell = False
        self._cell: list[str] = []
        self._row: list[str] = []
        self.rows: list[list[str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "table" and attributes.get("id") == "constituents":
            self._capture = True
        if not self._capture:
            return
        if tag == "tr":
            self._in_row = True
            self._row = []
        elif tag in ("td", "th") and self._in_row:
            self._in_cell = True
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if not self._capture:
            return
        if tag in ("td", "th") and self._in_cell:
            self._row.append("".join(self._cell).strip())
            self._in_cell = False
        elif tag == "tr" and self._in_row:
            if self.row_kept(self._row):
                self.rows.append(self._row)
            self._in_row = False
        elif tag == "table":
            self._capture = False

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cell.append(data)

    @staticmethod
    def row_kept(row: list[str]) -> bool:
        return len(row) >= 4 and row[0] not in ("", "Symbol")


def parse_constituents(html: str) -> list[dict[str, str]]:
    parser = _ConstituentsParser()
    parser.feed(html)
    parsed: list[dict[str, str]] = []
    for row in parser.rows:
        symbol = yahoo_symbol(row[0])
        if not symbol:
            continue
        parsed.append(
            {
                "ticker": symbol,
                "name": row[1],
                "sector": row[2],
                "industry": row[3],
            }
        )
    if len(parsed) < 400:
        raise ValueError(f"constituent table parsed {len(parsed)} rows, expected the S&P 500")
    return parsed


def choose_shares(fields: dict[str, float | None]) -> tuple[float | None, str]:
    """Prefer float shares. Else outstanding shares. Else cap divided by price."""

    float_shares = fields.get("float_shares")
    if float_shares is not None and float_shares > 0:
        return float(float_shares), "float_shares"
    outstanding = fields.get("shares_outstanding")
    if outstanding is not None and outstanding > 0:
        return float(outstanding), "shares_outstanding"
    market_cap = fields.get("market_cap")
    price = fields.get("price")
    if (
        market_cap is not None
        and price is not None
        and market_cap > 0
        and price > 0
    ):
        return market_cap / price, "market_cap_over_price"
    return None, ""


def assert_train_fetch(start: date, end: date) -> None:
    if start >= TRAIN_FETCH_END:
        raise ValueError("warmup must start before validation")
    if end > TRAIN_FETCH_END:
        raise ValueError(
            f"refusing to download through {end.isoformat()}: "
            f"validation starts {TRAIN_FETCH_END.isoformat()}"
        )
    if start >= end:
        raise ValueError("fetch start must be before fetch end")


def fit_ohlc(open_: float, high: float, low: float, close: float) -> tuple[float, float, float, float] | None:
    """Drop a non-positive or inverted print. Nudge a penny rounding into the range."""

    values = (open_, high, low, close)
    if not all(math.isfinite(value) and value > 0 for value in values):
        return None
    if low > high:
        return None
    span = max(high - low, 1e-6)
    if open_ < low - span or open_ > high + span or close < low - span or close > high + span:
        return None
    return min(max(open_, low), high), high, low, min(max(close, low), high)


def bars_from_records(symbol: str, records: list[dict[str, str]]) -> tuple[list[Bar], int, int]:
    """Build one name's bars. Dates on or after validation are counted and dropped."""

    dropped_late = 0
    dropped_invalid = 0
    by_day: dict[date, Bar] = {}
    for record in records:
        day = date.fromisoformat(str(record["date"])[:10])
        if day >= TRAIN_FETCH_END:
            dropped_late += 1
            continue
        fitted = fit_ohlc(
            float(record["open"]),
            float(record["high"]),
            float(record["low"]),
            float(record["close"]),
        )
        if fitted is None:
            dropped_invalid += 1
            continue
        open_, high, low, close = fitted
        volume = float(record.get("volume") or 0.0)
        if not math.isfinite(volume) or volume < 0:
            dropped_invalid += 1
            continue
        by_day[day] = Bar(
            day=day,
            symbol=symbol,
            open=open_,
            high=high,
            low=low,
            close=close,
            volume=volume,
        )
    return [by_day[day] for day in sorted(by_day)], dropped_late, dropped_invalid


def write_symbol_bars(path: Path, bars: list[Bar]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("date", "open", "high", "low", "close", "volume"))
        writer.writeheader()
        for bar in bars:
            if bar.day >= TRAIN_FETCH_END:
                raise ValueError(f"refusing to store {bar.symbol} {bar.day.isoformat()} outside train")
            writer.writerow(
                {
                    "date": bar.day.isoformat(),
                    "open": repr(bar.open),
                    "high": repr(bar.high),
                    "low": repr(bar.low),
                    "close": repr(bar.close),
                    "volume": repr(bar.volume),
                }
            )


def load_bars(directory: Path, symbols: list[str]) -> LoadedBars:
    collected: dict[str, list[Bar]] = {}
    dropped_late = 0
    dropped_invalid = 0
    for symbol in symbols:
        path = directory / f"{symbol}.csv"
        if not path.is_file():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            records = list(csv.DictReader(handle))
        bars, late, invalid = bars_from_records(symbol, records)
        dropped_late += late
        dropped_invalid += invalid
        if bars:
            collected[symbol] = bars
    return LoadedBars(
        data=HistoricalDailyData(collected),
        dropped_late=dropped_late,
        dropped_invalid=dropped_invalid,
    )


class SnapshotDescriptors(Descriptors):
    """One downloaded share count, times that session's own close.

    The share count is the snapshot, not the count known in 2018. A name
    without a sector or a positive share count is omitted. Sector is the
    industry dummy: sub-industry is stored on the file and is not the control.
    """

    def __init__(self, members: list[Member]):
        self._members = {member.ticker: member for member in members}

    def on(self, ctx: StrategyContext) -> DescriptorView:
        industry: dict[str, str] = {}
        log_float_cap: dict[str, float] = {}
        float_cap: dict[str, float] = {}
        for symbol in ctx.symbols():
            member = self._members.get(symbol)
            if member is None or not member.sector:
                continue
            shares = member.float_shares
            if shares is None or shares <= 0:
                continue
            bar = ctx.latest(symbol)
            if bar is None or bar.day != ctx.day or bar.close <= 0:
                continue
            cap = shares * bar.close
            industry[symbol] = member.sector
            log_float_cap[symbol] = math.log(cap)
            float_cap[symbol] = cap
        return DescriptorView(industry, log_float_cap, float_cap)


def membership_path(root: Path, as_of: date) -> Path:
    return root / "data" / "universe" / f"sp500_asof_{as_of.isoformat()}.csv"


def bars_directory(root: Path) -> Path:
    return root / "data" / "cache" / "bars" / "sp500_train"


def fetch_html(url: str) -> str:
    import urllib.request

    request = urllib.request.Request(url, headers={"User-Agent": "us-daily-market-desk/train-ic"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", errors="replace")


def _positive(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def share_fields_from_ticker(ticker: str) -> dict[str, float | None]:
    """Read yfinance's current share fields. This is a snapshot, not history."""

    import yfinance as yf

    fields: dict[str, float | None] = {
        "float_shares": None,
        "shares_outstanding": None,
        "market_cap": None,
        "price": None,
    }
    instrument = yf.Ticker(ticker)
    fast = getattr(instrument, "fast_info", None)
    if fast is not None:
        fields["shares_outstanding"] = _positive(_lookup(fast, "shares"))
        fields["market_cap"] = _positive(_lookup(fast, "market_cap"))
        fields["price"] = _positive(_lookup(fast, "last_price"))
    try:
        info = instrument.info
    except Exception:
        info = {}
    if isinstance(info, dict):
        fields["float_shares"] = _positive(info.get("floatShares"))
        if fields["shares_outstanding"] is None:
            fields["shares_outstanding"] = _positive(info.get("sharesOutstanding"))
        if fields["market_cap"] is None:
            fields["market_cap"] = _positive(info.get("marketCap"))
        if fields["price"] is None:
            fields["price"] = _positive(info.get("regularMarketPrice"))
    return fields


def _lookup(fast: object, key: str) -> object:
    if isinstance(fast, dict):
        return fast.get(key)
    getter = getattr(fast, "get", None)
    if callable(getter):
        try:
            return getter(key)
        except Exception:
            return None
    return getattr(fast, key, None)


def download_symbol_records(ticker: str, start: date, end: date) -> list[dict[str, str]]:
    import yfinance as yf

    frame = yf.Ticker(ticker).history(
        start=start.isoformat(),
        end=end.isoformat(),
        auto_adjust=True,
        actions=False,
    )
    if frame is None or getattr(frame, "empty", True):
        return []
    frame = frame.reset_index()
    records: list[dict[str, str]] = []
    for row in frame.to_dict(orient="records"):
        stamp = row.get("Date")
        if isinstance(stamp, datetime):
            day = stamp.date()
        elif isinstance(stamp, date):
            day = stamp
        else:
            day = date.fromisoformat(str(stamp)[:10])
        records.append(
            {
                "date": day.isoformat(),
                "open": str(row.get("Open")),
                "high": str(row.get("High")),
                "low": str(row.get("Low")),
                "close": str(row.get("Close")),
                "volume": str(row.get("Volume") or 0),
            }
        )
    return records


def build_members(
    constituents: list[dict[str, str]],
    shares_for: dict[str, tuple[float | None, str]],
    as_of: date,
) -> list[Member]:
    members: list[Member] = []
    for row in constituents:
        shares, source = shares_for.get(row["ticker"], (None, ""))
        members.append(
            Member(
                ticker=row["ticker"],
                name=row["name"],
                sector=row["sector"],
                industry=row["industry"],
                float_shares=shares,
                shares_source=source,
                as_of=as_of,
            )
        )
    return members
