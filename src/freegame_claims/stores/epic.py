from collections.abc import Callable
from datetime import datetime, timezone
from typing import Protocol

from ..offers import Offer, classify_free_to_keep


PROMOTIONS_URL = (
    "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
)
STORE_URL = "https://store.epicgames.com"


class JSONResponse(Protocol):
    def json(self) -> dict: ...


def _utc_datetime(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Epic promotion timestamps must include a timezone")
    return parsed.astimezone(timezone.utc)


def _product_url(element: dict) -> str:
    url = element.get("url")
    if url:
        if url.startswith("/"):
            return STORE_URL + url
        return url

    slug = element.get("productSlug")
    if not slug or slug == "[]":
        mappings = (element.get("catalogNs") or {}).get("mappings") or []
        mappings = mappings + (element.get("offerMappings") or [])
        slug = next(
            (mapping["pageSlug"] for mapping in mappings if mapping.get("pageSlug")),
            None,
        )
    if slug:
        return f"{STORE_URL}/p/{slug.strip('/').removesuffix('/home')}"
    return f"{STORE_URL}/free-games"


def parse_promotions(payload: dict) -> list[Offer]:
    """Extract zero-percent-price windows advertised by Epic."""
    data = payload.get("data") or {}
    catalog = data.get("Catalog") or {}
    search = catalog.get("searchStore") or {}
    offers = []
    for element in search.get("elements") or []:
        promotions = element.get("promotions") or {}
        price = (element.get("price") or {}).get("totalPrice") or {}
        original = price.get("originalPrice")
        discount = price.get("discountPrice")
        original_cents = original if type(original) is int else 0
        is_free_to_keep = type(discount) is int and classify_free_to_keep(
            original_cents, discount
        )

        groups = (promotions.get("promotionalOffers") or []) + (
            promotions.get("upcomingPromotionalOffers") or []
        )
        for group in groups:
            for promotion in group.get("promotionalOffers") or []:
                setting = promotion.get("discountSetting") or {}
                percentage = setting.get("discountPercentage")
                if percentage != 0 or isinstance(percentage, bool):
                    continue

                try:
                    starts_at = _utc_datetime(promotion["startDate"])
                    ends_at = _utc_datetime(promotion["endDate"])
                    offer_id = element["id"]
                    title = element["title"]
                except (KeyError, AttributeError, TypeError, ValueError):
                    continue
                if ends_at <= starts_at:
                    continue

                offers.append(
                    Offer(
                        store_id="epic",
                        offer_id=offer_id,
                        title=title,
                        url=_product_url(element),
                        starts_at=starts_at,
                        ends_at=ends_at,
                        original_price_cents=original_cents,
                        is_free_to_keep=is_free_to_keep,
                    )
                )
    return offers


def fetch_promotions(
    http_get: Callable[[str], dict | JSONResponse],
) -> list[Offer]:
    """Call a getter that returns decoded JSON or a response with json()."""
    response = http_get(PROMOTIONS_URL)
    if isinstance(response, dict):
        return parse_promotions(response)
    return parse_promotions(response.json())
