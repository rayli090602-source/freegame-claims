from datetime import datetime, timedelta, timezone

import pytest

from freegame_claims import workflow
from freegame_claims.offers import classify_free_to_keep
from freegame_claims.stores.epic import PROMOTIONS_URL, fetch_promotions, parse_promotions

NOW = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)


def _window(days_ago, days_later):
    return {
        "startDate": (NOW - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z"),
        "endDate": (NOW + timedelta(days=days_later)).isoformat().replace("+00:00", "Z"),
    }


def _element(
    offer_id,
    title,
    slug,
    discount=0,
    current=True,
    upcoming=False,
):
    return {
        "id": offer_id,
        "title": title,
        "productSlug": slug,
        "price": {"totalPrice": {"originalPrice": 1999, "discountPrice": discount}},
        "promotions": {
            "promotionalOffers": [
                {
                    "promotionalOffers": [
                        _window(1, 3) | {"discountSetting": {"discountPercentage": 0}}
                    ]
                }
            ]
            if current
            else [],
            "upcomingPromotionalOffers": [
                {
                    "promotionalOffers": [
                        _window(-7, 14) | {"discountSetting": {"discountPercentage": 0}}
                    ]
                }
            ]
            if upcoming
            else [],
        },
    }


PAYLOAD = {
    "data": {
        "Catalog": {
            "searchStore": {
                "elements": [
                    _element("a", "Alpha", "alpha"),
                    _element("b", "Beta", "beta"),
                    _element(
                        "c", "Gamma", "gamma", discount=1999, current=False, upcoming=True
                    ),
                    _element("d", "Delta", "delta", discount=999, current=False),
                ]
            }
        }
    }
}


@pytest.fixture
def payload():
    return PAYLOAD


@pytest.mark.parametrize(
    "original,discount,expected",
    [(1999, 0, True), (1999, 999, False), (0, 0, False), (0, 999, False)],
)
def test_classify_free_to_keep(original, discount, expected):
    assert classify_free_to_keep(original, discount) is expected


def test_parse_promotions(payload):
    offers = parse_promotions(payload)
    assert [offer.offer_id for offer in offers] == ["a", "b", "c"]
    assert [offer.title for offer in offers] == ["Alpha", "Beta", "Gamma"]
    assert [offer.is_free_to_keep for offer in offers] == [True, True, False]
    assert all(offer.original_price_cents == 1999 for offer in offers)
    assert all(offer.store_id == "epic" for offer in offers)
    assert offers[0].url == "https://store.epicgames.com/p/alpha"
    assert offers[0].starts_at == NOW - timedelta(days=1)
    assert offers[2].starts_at == NOW + timedelta(days=7)
    assert offers[2].ends_at == NOW + timedelta(days=14)
    assert all(offer.starts_at.tzinfo is timezone.utc for offer in offers)
    assert all(offer.ends_at.tzinfo is timezone.utc for offer in offers)


def test_fetch_promotions_accepts_json_response(payload):
    class Response:
        def json(self):
            return payload

    assert [offer.offer_id for offer in fetch_promotions(lambda url: Response())] == [
        "a",
        "b",
        "c",
    ]


def test_fetch_promotions_passes_promotions_url():
    seen = []

    def fake_get(url):
        seen.append(url)
        return {"data": {"Catalog": {"searchStore": {"elements": []}}}}

    assert fetch_promotions(fake_get) == []
    assert seen == [PROMOTIONS_URL]


def test_scan_epic(payload, monkeypatch):
    class _FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    monkeypatch.setattr("freegame_claims.workflow.datetime", _FixedDatetime)
    payload["data"]["Catalog"]["searchStore"]["elements"].append(
        _element("e", "Expired", "expired", current=False)
        | {
            "promotions": {
                "promotionalOffers": [
                    {
                        "promotionalOffers": [
                            _window(8, 0) | {"discountSetting": {"discountPercentage": 0}}
                        ]
                    }
                ]
            }
        }
    )
    payload["data"]["Catalog"]["searchStore"]["elements"].append(
        _element("f", "Future", "future", current=False, upcoming=False)
        | {
            "promotions": {
                "upcomingPromotionalOffers": [
                    {
                        "promotionalOffers": [
                            _window(-8, 15)
                            | {"discountSetting": {"discountPercentage": 0}}
                        ]
                    }
                ]
            }
        }
    )
    assert [offer.offer_id for offer in workflow.scan_epic(lambda url: payload)] == [
        "a",
        "b",
        "c",
    ]
