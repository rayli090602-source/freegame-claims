from dataclasses import dataclass
from datetime import datetime


@dataclass
class Offer:
    store_id: str
    offer_id: str
    title: str
    url: str
    starts_at: datetime
    ends_at: datetime
    original_price_cents: int
    is_free_to_keep: bool


def classify_free_to_keep(
    original_price_cents: int, discount_price_cents: int
) -> bool:
    return original_price_cents > 0 and discount_price_cents == 0
