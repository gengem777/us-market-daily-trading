"""Futu OpenD quote bars. Closed bars only. No orders and no account calls.

OpenD speaks the quote protocol on this machine. Trading unlock and order
placement are not in this module. A one-minute ``time_key`` is the end of
that bar: Futu confirmed this for ``K_1M``. The same end stamp is used for
5, 15, and 60 minute bars. A bar whose end is still in the future is omitted.

Prices are not adjusted. A later split is not applied backward. Symbols are
US names (``US.AAPL``). The clock is America/New_York. This path does not
feed the daily factor library or the frozen 12-1 strategy.
"""

from __future__ import annotations

import math
import os
import socket
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 11111

INTERVALS: dict[str, timedelta] = {
    "1m": timedelta(minutes=1),
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "60m": timedelta(minutes=60),
}
KTYPE_NAME = {"1m": "K_1M", "5m": "K_5M", "15m": "K_15M", "60m": "K_60M"}


@dataclass(frozen=True)
class ClosedBar:
    symbol: str
    start: datetime
    end: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    interval: str


def parse_end(time_key: str) -> datetime:
    """Parse a Futu ``time_key`` as the bar's end in New York time."""

    text = str(time_key).strip()
    if len(text) == 10:
        text += " 00:00:00"
    naive = datetime.strptime(text[:19], "%Y-%m-%d %H:%M:%S")
    return naive.replace(tzinfo=ET)


def require_us_symbol(symbol: str) -> str:
    code = symbol.strip().upper()
    if not code.startswith("US.") or len(code) < 4:
        raise ValueError(f"v0 quotes are US symbols only, got {symbol!r}")
    return code


def bars_from_rows(
    symbol: str,
    interval: str,
    rows: list[dict],
    as_of: datetime,
) -> tuple[list[ClosedBar], int]:
    """Return closed bars and the count of rows that were not released.

    ``as_of`` must be timezone-aware. A row is released only when its end is
    at or before ``as_of``. Invalid prices are counted with the omitted rows.
    """

    if as_of.tzinfo is None:
        raise ValueError("as_of must carry a timezone")
    if interval not in INTERVALS:
        raise ValueError(f"interval must be one of {tuple(INTERVALS)}")
    code = require_us_symbol(symbol)
    width = INTERVALS[interval]
    released: dict[datetime, ClosedBar] = {}
    omitted = 0
    for row in rows:
        end = parse_end(row["time_key"])
        if end > as_of:
            omitted += 1
            continue
        fitted = _prices(row)
        if fitted is None:
            omitted += 1
            continue
        open_, high, low, close, volume = fitted
        released[end] = ClosedBar(
            symbol=code,
            start=end - width,
            end=end,
            open=open_,
            high=high,
            low=low,
            close=close,
            volume=volume,
            interval=interval,
        )
    return [released[end] for end in sorted(released)], omitted


def history_request(symbol: str, interval: str, start: str, end: str, page_key: object = None) -> dict:
    """Arguments for one history page. Names only, so tests do not import futu."""

    if interval not in KTYPE_NAME:
        raise ValueError(f"interval must be one of {tuple(KTYPE_NAME)}")
    return {
        "code": require_us_symbol(symbol),
        "start": start,
        "end": end,
        "ktype": KTYPE_NAME[interval],
        "autype": "NONE",
        "session": "RTH",
        "extended_time": False,
        "page_req_key": page_key,
    }


def opend_reachable(host: str | None = None, port: int | None = None, timeout: float = 1.0) -> bool:
    """True when a TCP connection to OpenD succeeds. No login and no quote call."""

    address = host or os.environ.get("FUTU_OPEND_HOST", DEFAULT_HOST)
    chosen = port if port is not None else int(os.environ.get("FUTU_OPEND_PORT", str(DEFAULT_PORT)))
    try:
        with socket.create_connection((address, chosen), timeout=timeout):
            return True
    except OSError:
        return False


def fetch_closed_bars(
    symbol: str,
    interval: str,
    start: str,
    end: str,
    as_of: datetime,
    *,
    host: str | None = None,
    port: int | None = None,
) -> tuple[list[ClosedBar], int]:
    """Pull history from a local OpenD and drop any bar that has not ended.

    Requires the optional ``futu-api`` package and a running OpenD. Quote
    context only. The call does not read an account id or a trade password.
    """

    from futu import AuType, KLType, OpenQuoteContext, RET_OK, Session

    request = history_request(symbol, interval, start, end)
    address = host or os.environ.get("FUTU_OPEND_HOST", DEFAULT_HOST)
    chosen = port if port is not None else int(os.environ.get("FUTU_OPEND_PORT", str(DEFAULT_PORT)))
    context = OpenQuoteContext(host=address, port=chosen)
    rows: list[dict] = []
    page = None
    try:
        while True:
            ret, data, page = context.request_history_kline(
                request["code"],
                start=request["start"],
                end=request["end"],
                ktype=getattr(KLType, request["ktype"]),
                autype=AuType.NONE,
                session=Session.RTH,
                extended_time=False,
                page_req_key=page,
            )
            if ret != RET_OK:
                raise RuntimeError(f"OpenD history kline failed: {data}")
            if data is not None and len(data):
                rows.extend(data.to_dict(orient="records"))
            if not page:
                break
    finally:
        context.close()
    return bars_from_rows(request["code"], interval, rows, as_of)


def _prices(row: dict) -> tuple[float, float, float, float, float] | None:
    try:
        open_ = float(row["open"])
        high = float(row["high"])
        low = float(row["low"])
        close = float(row["close"])
        volume = float(row.get("volume") or 0.0)
    except (KeyError, TypeError, ValueError):
        return None
    if not all(math.isfinite(value) and value > 0 for value in (open_, high, low, close)):
        return None
    if low > high or open_ < low or open_ > high or close < low or close > high:
        return None
    if not math.isfinite(volume) or volume < 0:
        return None
    return open_, high, low, close, volume


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="python -m us_desk.data.futu_quote")
    parser.add_argument("command", choices=("probe",))
    args = parser.parse_args(argv)
    if args.command == "probe":
        up = opend_reachable()
        print("opend reachable" if up else "opend not reachable")
        return 0 if up else 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
