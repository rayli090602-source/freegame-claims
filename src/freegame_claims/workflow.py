from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from .offers import Offer
from .stores.epic import JSONResponse, fetch_promotions


def scan_epic(getter: Callable[[str], dict | JSONResponse]) -> list[Offer]:
    """Return active windows and windows starting in the next seven days."""
    offers = fetch_promotions(getter)
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=7)
    return sorted(
        (
            offer
            for offer in offers
            if offer.starts_at <= now < offer.ends_at
            or now < offer.starts_at <= cutoff
        ),
        key=lambda offer: (offer.ends_at, offer.starts_at, offer.title),
    )
