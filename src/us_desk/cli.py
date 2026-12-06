from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from us_desk.envfile import load_dotenv
from us_desk.notify.feishu import resolve_notify_text, send_text
from us_desk.pipeline.daily import run_daily


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(prog="us-desk")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run EOD pipelines")
    run_sub = run.add_subparsers(dest="run_target", required=True)
    daily = run_sub.add_parser("daily", help="Daily EOD: cache, signals, paper")
    daily.add_argument("--as-of", type=_parse_date, required=True)
    daily.add_argument(
        "--skip-fetch",
        action="store_true",
        help="Skip yfinance refresh (tests / offline)",
    )
    daily.add_argument(
        "--skip-social",
        action="store_true",
        help="Skip X ingest step (tests / no API token)",
    )
    daily.add_argument(
        "--skip-signals",
        action="store_true",
        help="Skip quant signal stub generation (tests)",
    )
    daily.add_argument(
        "--feishu",
        action="store_true",
        help="Send EOD line to Feishu webhook after run",
    )
    daily.add_argument(
        "--skip-feishu",
        action="store_true",
        help="Do not send Feishu notification",
    )

    notify = sub.add_parser("notify", help="Outbound notifications")
    notify_sub = notify.add_subparsers(dest="notify_target", required=True)
    feishu = notify_sub.add_parser("feishu", help="Feishu custom bot text")
    feishu.add_argument(
        "--kind",
        choices=("text", "am"),
        default="text",
        help="text=任意正文；am=早报（≤20KB，可用 --as-of 读 docs/daily/<date>_feishu_am.txt）",
    )
    feishu.add_argument("--text", help="Message body")
    feishu.add_argument("--file", type=Path, help="Read message body from file")
    feishu.add_argument(
        "--as-of",
        type=_parse_date,
        help="For --kind am: read docs/daily/<date>_feishu_am.txt",
    )

    args = parser.parse_args()
    if args.command == "run" and args.run_target == "daily":
        notify_flag: bool | None = None
        if args.feishu:
            notify_flag = True
        elif args.skip_feishu:
            notify_flag = False
        result = run_daily(
            args.as_of,
            skip_fetch=args.skip_fetch,
            skip_social=args.skip_social,
            skip_signals=args.skip_signals,
            notify_feishu=notify_flag,
        )
        social = f", social={result.social_path}" if result.social_path else ""
        print(
            f"us-desk daily {result.as_of}: "
            f"universe={len(result.tickers)} tickers, "
            f"signals={result.signal_count} → {result.bundle_path}{social}"
        )
        print(result.eod_line)
    elif args.command == "notify" and args.notify_target == "feishu":
        try:
            message = resolve_notify_text(
                kind=args.kind,
                text=args.text,
                file=args.file,
                as_of=args.as_of,
            )
        except (ValueError, FileNotFoundError) as e:
            print(f"feishu: {e}", file=sys.stderr)
            raise SystemExit(2) from e
        send_text(message)
        print(f"feishu: sent ({args.kind})")


if __name__ == "__main__":
    main()