"""Command line entry point for the receipt parser."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .parser import ReceiptError, parse_paths, summarise
from .store import ReceiptStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receipt",
        description="Parse transaction receipts and print gas used and log counts.",
    )
    parser.add_argument("paths", nargs="+", type=Path, help="receipt json files")
    parser.add_argument(
        "--failed-only",
        action="store_true",
        help="only print receipts with a zero status",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="mirror parsed rows into this sqlite file",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="print receipt and gas totals after the listing",
    )
    return parser


def run(args: argparse.Namespace) -> int:
    try:
        receipts = parse_paths(args.paths)
    except (ReceiptError, OSError) as exc:
        print(f"receipt: {exc}", file=sys.stderr)
        return 2

    if args.failed_only:
        receipts = [receipt for receipt in receipts if receipt.failed]

    for receipt in receipts:
        print(summarise(receipt))

    if args.db is not None:
        with ReceiptStore(args.db) as store:
            store.save(receipts)
            total, failed = store.counts()
            print(f"stored={total} failed={failed} gas={store.gas_total()}")
    elif args.summary:
        gas = sum(receipt.gas_used for receipt in receipts)
        print(f"receipts={len(receipts)} gas={gas}")

    return 0


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
