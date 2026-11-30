"""Persist user-reported claim outcomes for public store offers."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

try:  # POSIX file lock
    from fcntl import LOCK_EX, flock

    def _acquire_lock(handle) -> None:
        flock(handle, LOCK_EX)

except ImportError:  # Windows fallback
    import msvcrt

    def _acquire_lock(handle) -> None:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write("\0")
            handle.flush()
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)

from .offers import Offer

DEFAULT_STATE_PATH = Path("~/.local/state/freegame-claims/claims.json")
_OUTCOMES = {"claimed", "skipped", "expired"}
_RECORD_FIELDS = {"store_id", "offer_id", "title", "url", "outcome", "recorded_at"}


def load_records(path: str | Path | None = None) -> list[dict]:
    """Load claim records, returning an empty list for a missing file."""
    target = Path(path if path is not None else DEFAULT_STATE_PATH).expanduser()
    try:
        with target.open(encoding="utf-8") as source:
            records = json.load(source)
    except FileNotFoundError:
        return []
    except (ValueError, RecursionError) as error:
        raise ValueError(f"Corrupt claim state file {target}: invalid JSON") from error
    if not isinstance(records, list):
        raise ValueError(f"Corrupt claim state file {target}: expected a list of records")
    for index, record in enumerate(records, start=1):
        try:
            if (
                not isinstance(record, dict)
                or record.keys() != _RECORD_FIELDS
                or not all(isinstance(value, str) for value in record.values())
                or record["outcome"] not in _OUTCOMES
            ):
                raise ValueError("invalid fields or outcome")
            timestamp = record["recorded_at"]
            if timestamp.endswith("Z"):
                timestamp = timestamp[:-1] + "+00:00"
            if datetime.fromisoformat(timestamp).utcoffset() != timedelta(0):
                raise ValueError("recorded_at must be in UTC")
        except ValueError as error:
            raise ValueError(
                f"Corrupt claim state file {target}: invalid record {index} ({error})"
            ) from error
    return records


def record_outcome(
    path: str | Path | None,
    offer: Offer,
    outcome: str,
    now: datetime | None = None,
) -> None:
    """Record an outcome for a public offer URL using an atomic replacement."""
    if outcome not in _OUTCOMES:
        raise ValueError("Outcome must be 'claimed', 'skipped', or 'expired'")
    timestamp = now if now is not None else datetime.now(timezone.utc)
    if timestamp.utcoffset() is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    record = {
        "store_id": offer.store_id,
        "offer_id": offer.offer_id,
        "title": offer.title,
        "url": offer.url,
        "outcome": outcome,
        "recorded_at": timestamp.astimezone(timezone.utc).isoformat(),
    }
    target = Path(path if path is not None else DEFAULT_STATE_PATH).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Keep the lock on a separate inode so it survives replacement of the JSON.
    lock_path = target.with_name(target.name + ".lock")
    with lock_path.open("a+") as lock:
        _acquire_lock(lock)
        records = [
            existing
            for existing in load_records(target)
            if (existing["store_id"], existing["offer_id"])
            != (offer.store_id, offer.offer_id)
        ]
        records.append(record)

        temp_path = None
        try:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=target.parent, delete=False
            ) as temp:
                temp_path = Path(temp.name)
                json.dump(records, temp, ensure_ascii=False, indent=2)
                temp.write("\n")
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp_path, target)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


def pending_offers(offers: Iterable[Offer], records: Iterable[dict]) -> list[Offer]:
    """Return offers with no claimed record, in their original order."""
    claimed = {
        (record["store_id"], record["offer_id"])
        for record in records
        if record["outcome"] == "claimed"
    }
    return [offer for offer in offers if (offer.store_id, offer.offer_id) not in claimed]
