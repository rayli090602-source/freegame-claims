from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from freegame_claims.handoff import handoff_lines, mark_claimed
from freegame_claims.offers import Offer
from freegame_claims.state import load_records, pending_offers, record_outcome


@pytest.fixture
def offer():
    return Offer(
        store_id="epic",
        offer_id="game-1",
        title="Example Game",
        url="https://store.epicgames.com/p/example-game",
        starts_at=datetime(2026, 11, 26, 16, tzinfo=timezone.utc),
        ends_at=datetime(2026, 12, 3, 16, tzinfo=timezone.utc),
        original_price_cents=1999,
        is_free_to_keep=True,
    )


def test_load_missing_file(tmp_path):
    assert load_records(tmp_path / "claims.json") == []


def test_record_and_reload(tmp_path, offer):
    path = tmp_path / "state" / "claims.json"
    now = datetime(2026, 11, 29, 1, tzinfo=timezone(timedelta(hours=2)))

    record_outcome(path, offer, "claimed", now=now)

    assert load_records(path) == [
        {
            "store_id": "epic",
            "offer_id": "game-1",
            "title": "Example Game",
            "url": "https://store.epicgames.com/p/example-game",
            "outcome": "claimed",
            "recorded_at": "2026-11-28T23:00:00+00:00",
        }
    ]


def test_record_replaces_same_store_and_offer_only(tmp_path, offer):
    path = tmp_path / "claims.json"
    other_store = replace(offer, store_id="another-store")
    updated = replace(offer, title="Updated Game")

    record_outcome(path, offer, "skipped")
    record_outcome(path, other_store, "expired")
    record_outcome(path, updated, "claimed")

    records = load_records(path)
    assert [(row["store_id"], row["title"], row["outcome"]) for row in records] == [
        ("another-store", "Example Game", "expired"),
        ("epic", "Updated Game", "claimed"),
    ]


@pytest.mark.parametrize("payload", ["{broken json", "{}", "[{}]"])
def test_load_corrupt_file(tmp_path, payload):
    path = tmp_path / "claims.json"
    path.write_text(payload, encoding="utf-8")

    with pytest.raises(ValueError, match="Corrupt claim state file.*claims.json"):
        load_records(path)


def test_pending_offers_filters_only_claimed_store_and_offer_pairs(tmp_path, offer):
    path = tmp_path / "claims.json"
    other_store = replace(offer, store_id="another-store")
    skipped = replace(offer, offer_id="game-2")
    expired = replace(offer, offer_id="game-3")
    unseen = replace(offer, offer_id="game-4")
    record_outcome(path, offer, "claimed")
    record_outcome(path, skipped, "skipped")
    record_outcome(path, expired, "expired")

    offers = [skipped, offer, unseen, other_store, expired]
    assert pending_offers(offers, load_records(path)) == [
        skipped,
        unseen,
        other_store,
        expired,
    ]


def test_handoff_lines_formats_utc_and_sorts_by_end_then_title(offer):
    earlier = replace(
        offer,
        title="Zebra Game",
        url="https://store.epicgames.com/p/zebra-game",
        ends_at=datetime(2026, 12, 3, 1, tzinfo=timezone(timedelta(hours=2))),
    )
    same_end = replace(
        offer,
        title="Another Game",
        url="https://store.epicgames.com/p/another-game",
    )

    assert handoff_lines([offer, same_end, earlier]) == [
        "Zebra Game — ends 2026-12-02 (UTC) — https://store.epicgames.com/p/zebra-game",
        "Another Game — ends 2026-12-03 (UTC) — https://store.epicgames.com/p/another-game",
        "Example Game — ends 2026-12-03 (UTC) — https://store.epicgames.com/p/example-game",
    ]


def test_mark_claimed_records_default_and_explicit_outcomes(tmp_path, offer):
    path = tmp_path / "claims.json"
    other = replace(offer, offer_id="game-2")

    mark_claimed(path, [other, offer], offer.offer_id)
    mark_claimed(path, [offer, other], other.offer_id, outcome="skipped")

    assert [(row["offer_id"], row["outcome"]) for row in load_records(path)] == [
        ("game-1", "claimed"),
        ("game-2", "skipped"),
    ]


def test_mark_claimed_unknown_offer(tmp_path, offer):
    path = tmp_path / "claims.json"
    with pytest.raises(KeyError, match="unknown"):
        mark_claimed(path, [offer], "unknown")

    assert not path.exists()
