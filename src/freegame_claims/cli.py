"""Command-line interface for Freegame Claims."""

import argparse
import json
import sys
import urllib.request
from collections.abc import Sequence
from pathlib import Path

from .config import ConfigError, enabled_stores
from .handoff import handoff_lines, mark_claimed
from .state import load_records, pending_offers
from .stores import STORES
from .stores.base import StoreOperationUnavailable, StoreStub
from .workflow import scan_epic


def _url_getter(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "freegame-claims"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _file_getter(path: Path):
    def getter(url: str) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    return getter


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments and return a process exit status."""
    parser = argparse.ArgumentParser(
        prog="freegame-claims",
        description="Tools for Epic Games Store and Steam free-to-keep promotions.",
    )
    parser.add_argument(
        "--config", type=Path, metavar="PATH", help="Read settings from a TOML file."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-config", help="Validate settings and show enabled stores.")
    scan_parser = commands.add_parser(
        "scan", help="Discover eligible promotions (Epic live; Steam stub)."
    )
    scan_parser.add_argument(
        "--from-file",
        type=Path,
        metavar="PATH",
        help="Read the Epic promotions payload from a local JSON file instead of the network.",
    )
    claim_parser = commands.add_parser(
        "claim", help="List offers still to claim manually, with official links (Epic)."
    )
    claim_parser.add_argument(
        "--from-file",
        type=Path,
        metavar="PATH",
        help="Read the Epic promotions payload from a local JSON file instead of the network.",
    )
    mark_parser = commands.add_parser(
        "mark", help="Record the outcome for an offer you claimed (or skipped) manually."
    )
    mark_parser.add_argument("offer_id", help="The offer ID shown by scan.")
    mark_parser.add_argument(
        "--outcome",
        choices=("claimed", "skipped", "expired"),
        default="claimed",
        help="Outcome to record (default: claimed).",
    )
    mark_parser.add_argument(
        "--from-file",
        type=Path,
        metavar="PATH",
        help="Read the Epic promotions payload from a local JSON file instead of the network.",
    )
    args = parser.parse_args(argv)

    try:
        selected = enabled_stores(args.config)
    except ConfigError as exc:
        parser.error(str(exc))

    if args.command == "check-config":
        print("Enabled stores: " + ", ".join(STORES[store_id] for store_id in selected))
        return 0

    if args.command == "scan":
        status = 0
        for store_id in selected:
            if store_id == "epic":
                getter = (
                    _file_getter(args.from_file)
                    if getattr(args, "from_file", None)
                    else _url_getter
                )
                try:
                    offers = scan_epic(getter)
                except Exception as exc:
                    print(f"Epic Games Store: scan failed: {exc}", file=sys.stderr)
                    status = 3
                    continue
                if not offers:
                    print("Epic Games Store: no current or upcoming free-to-keep offers found.")
                for offer in offers:
                    print(
                        f"Epic Games Store: {offer.title} — free to keep, "
                        f"{offer.starts_at:%Y-%m-%d} to {offer.ends_at:%Y-%m-%d} (UTC) — {offer.url}"
                    )
            else:
                try:
                    StoreStub(STORES[store_id]).scan()
                except StoreOperationUnavailable as exc:
                    print(exc, file=sys.stderr)
        return status

    if args.command in ("claim", "mark"):
        getter = (
            _file_getter(args.from_file)
            if getattr(args, "from_file", None)
            else _url_getter
        )
        status = 0
        for store_id in selected:
            if store_id != "epic":
                if args.command == "claim":
                    try:
                        StoreStub(STORES[store_id]).claim()
                    except StoreOperationUnavailable as exc:
                        print(exc, file=sys.stderr)
                continue
            try:
                offers = scan_epic(getter)
            except Exception as exc:
                print(f"Epic Games Store: scan failed: {exc}", file=sys.stderr)
                status = 3
                continue
            if args.command == "claim":
                pending = pending_offers(offers, load_records())
                if not pending:
                    print("Epic Games Store: nothing pending — all current offers already claimed.")
                for offer in sorted(pending, key=lambda o: (o.ends_at, o.title)):
                    print(
                        f"Epic Games Store: {offer.title} — ends {offer.ends_at:%Y-%m-%d} (UTC) "
                        f"— {offer.url} (id: {offer.offer_id})"
                    )
                if pending:
                    print("Claim in your browser at the link, then record it: freegame-claims mark <id>")
            else:
                try:
                    mark_claimed(None, offers, args.offer_id, outcome=args.outcome)
                except KeyError:
                    print(
                        f"Epic Games Store: no current offer with id {args.offer_id}.",
                        file=sys.stderr,
                    )
                    status = 2
                    continue
                print(f"Epic Games Store: recorded '{args.outcome}' for offer {args.offer_id}.")
        return status

    return 3
