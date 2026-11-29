"""Command-line interface for Freegame Claims."""

import argparse
import json
import sys
import urllib.request
from collections.abc import Sequence
from pathlib import Path

from .config import ConfigError, enabled_stores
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
    commands.add_parser("claim", help="Add eligible games to your library (offline stub).")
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

    for store_id in selected:
        adapter = StoreStub(STORES[store_id])
        try:
            adapter.claim()
        except StoreOperationUnavailable as exc:
            print(exc, file=sys.stderr)

    return 3
