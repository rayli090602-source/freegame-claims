"""Format public offer links and record outcomes reported by the user."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import timezone
from pathlib import Path

from . import state
from .offers import Offer


def handoff_lines(offers: Iterable[Offer]) -> list[str]:
    """Format offers in UTC, ordered by expiration time and title."""
    dated_offers = []
    for offer in offers:
        end = offer.ends_at
        if end.utcoffset() is None:
            end = end.replace(tzinfo=timezone.utc)
        dated_offers.append((end.astimezone(timezone.utc), offer))
    dated_offers.sort(key=lambda item: (item[0], item[1].title))
    return [
        f"{offer.title} — ends {end.date().isoformat()} (UTC) — {offer.url}"
        for end, offer in dated_offers
    ]


def mark_claimed(
    path: str | Path | None,
    offers: Iterable[Offer],
    offer_id: str,
    outcome: str = "claimed",
) -> None:
    """Save the reported outcome for the offer with the given ID."""
    for offer in offers:
        if offer.offer_id == offer_id:
            state.record_outcome(path, offer, outcome)
            return
    raise KeyError(offer_id)
