"""Project public purchase blocks from an already bounded Steam app page."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from typing import Literal

from game_market_intel.sources.steam_purchase import (
    UINT32_MAX,
    SteamPurchaseCatalog,
    SteamPurchaseOffer,
    SteamPurchaseProduct,
)

_VOID = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
_IGNORED = frozenset({"script", "style", "iframe", "form", "noscript", "textarea"})
_MAX_HTML_BYTES = 1_048_576


@dataclass
class _Offer:
    bundle_id: str | None = None
    bundle_data: str | None = None
    package_ids: list[str] = field(default_factory=list)
    title_parts: list[str] = field(default_factory=list)
    prices: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Frame:
    tag: str
    offer: _Offer | None
    heading: bool
    ignored: bool
    opaque: bool
    dlc_section: bool


class _PurchaseParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[_Frame] = []
        self.offers: list[_Offer] = []
        self.currencies: list[str] = []
        self.canonical_urls: list[str] = []
        self.addons: set[int] = set()
        self.excess = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if len(self.stack) > 128 or len(attrs) > 100:
            raise ValueError("Purchase document exceeds its structural bound.")
        parent = self.stack[-1] if self.stack else None
        ignored = bool(parent and parent.ignored) or tag in _IGNORED
        opaque = bool(parent and parent.opaque) or (tag in _IGNORED and tag != "form")
        offer = parent.offer if parent else None
        # Inspect every repeated selector before projecting attribute values.
        # Decorative links elsewhere on Steam can repeat class attributes.
        classes = {
            token
            for name, value in attrs
            if name == "class"
            for token in (value or "").split()
        }
        canonical = tag == "link" and any(
            name == "rel" and "canonical" in (value or "").split()
            for name, value in attrs
        )
        currency = tag == "meta" and ("itemprop", "priceCurrency") in attrs
        dlc_section = bool(parent and parent.dlc_section) or (
            tag == "div"
            and "game_area_dlc_section" in classes
            and ("id", "gameAreaDLCSection") in attrs
        )
        # Steam wraps its public Content For This Game links in a cart form.
        # Only those catalog links cross the form boundary; inputs never do.
        dlc_link = tag == "a" and "game_area_dlc_row" in classes
        readable_dlc = dlc_link and not opaque and (not ignored or dlc_section)
        relevant = (
            offer is not None
            or "game_area_purchase_game_wrapper" in classes
            or dlc_link
            or dlc_section
            or canonical
            or currency
        )
        values = dict(attrs)
        if ((not ignored and relevant) or readable_dlc) and len(values) != len(attrs):
            raise ValueError("Ambiguous purchase HTML attributes.")
        heading = False
        if not ignored:
            if tag == "link" and "canonical" in (values.get("rel") or "").split():
                self.canonical_urls.append(values.get("href") or "")
                if len(self.canonical_urls) > 1:
                    raise ValueError("Ambiguous purchase page identity.")
            if tag == "meta" and values.get("itemprop") == "priceCurrency":
                self.currencies.append(values.get("content") or "")
                if len(self.currencies) > 8:
                    raise ValueError("Ambiguous purchase currency.")
            if "game_area_purchase_game_wrapper" in classes:
                if offer is not None:
                    raise ValueError("Nested purchase blocks.")
                if len(self.offers) >= 32:
                    self.excess += 1
                    if self.excess > 1000:
                        raise ValueError("Too many purchase blocks.")
                    ignored = True
                else:
                    offer = _Offer(
                        values.get("data-ds-bundleid"),
                        values.get("data-ds-bundle-data"),
                    )
                    self.offers.append(offer)
            if offer is not None:
                if tag in {"h1", "h2"}:
                    identity = values.get("id") or ""
                    package = re.fullmatch(
                        r"game_area_purchase_section_add_to_cart_title_"
                        r"([1-9][0-9]{0,9})",
                        identity,
                    )
                    if package is not None:
                        offer.package_ids.append(package[1])
                        heading = True
                    elif identity == f"bundle_purchase_label_{offer.bundle_id}":
                        heading = True
                price = values.get("data-price-final")
                if price is not None and classes.intersection(
                    {"game_purchase_discount", "game_purchase_price"}
                ):
                    offer.prices.append(price)
                    if len(offer.prices) > 8:
                        raise ValueError("Ambiguous purchase price.")
        if readable_dlc:
            href = values.get("href") or ""
            # Only Steam's explicit Content For This Game rows establish
            # ownership. Bundle preview links alone do not.
            match = re.fullmatch(
                r"https://store\.steampowered\.com/app/([1-9][0-9]{0,9})/"
                r"(?:[A-Za-z0-9_-]+/)?(?:\?snr=[A-Za-z0-9_]+)?",
                href,
            )
            if match is not None and int(match[1]) <= UINT32_MAX:
                self.addons.add(int(match[1]))
                if len(self.addons) > 128:
                    raise ValueError("Too many add-on identities.")
        if tag not in _VOID:
            self.stack.append(_Frame(tag, offer, heading, ignored, opaque, dlc_section))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        current = self.stack[-1] if self.stack else None
        if current and current.heading and not current.ignored and current.offer:
            current.offer.title_parts.append(data)
            if sum(map(len, current.offer.title_parts)) > 720:
                raise ValueError("Purchase title is too long.")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, item in pairs:
        if key in result:
            raise ValueError("Duplicate purchase field.")
        result[key] = item
    return result


def _bundle_members(
    value: str | None,
) -> tuple[
    tuple[int, ...], Literal["complete_set", "must_buy_set"], dict[int, tuple[int, ...]]
]:
    if value is None or len(value.encode("utf-8")) > 8192:
        raise ValueError("Missing bounded bundle membership.")
    payload = json.loads(value, object_pairs_hook=_unique_object)
    if type(payload) is not dict:
        raise ValueError("Invalid bundle membership.")
    rows = payload.get("m_rgItems")
    mode = payload.get("m_bMustPurchaseAsSet")
    if (
        type(rows) is not list
        or not 1 <= len(rows) <= 8
        or type(mode) is not int
        or mode not in {0, 1}
    ):
        raise ValueError("Invalid bundle membership.")
    members: list[int] = []
    packages: dict[int, tuple[int, ...]] = {}
    for row in rows:
        if type(row) is not dict:
            raise ValueError("Invalid bundle item.")
        package = row.get("m_nPackageID")
        apps = row.get("m_rgIncludedAppIDs")
        if (
            type(package) is not int
            or not 0 < package <= UINT32_MAX
            or package in packages
            or type(apps) is not list
            or not 1 <= len(apps) <= 8
            or any(type(i) is not int or not 0 < i <= UINT32_MAX for i in apps)
        ):
            raise ValueError("Invalid bundle item.")
        packages[package] = tuple(sorted(apps))
        members.extend(apps)
    if len(members) > 8 or len(set(members)) != len(members):
        raise ValueError("Ambiguous bundle membership.")
    return (
        tuple(sorted(members)),
        "complete_set" if mode == 0 else "must_buy_set",
        packages,
    )


def _package_contents(rows: list[_Offer]) -> dict[int, tuple[int, ...] | None]:
    """Only complete, unambiguous included-AppID lists establish contents."""
    result: dict[int, tuple[int, ...] | None] = {}
    for row in rows:
        if (
            row.bundle_id is None
            or row.package_ids
            or re.fullmatch(r"[1-9][0-9]{0,9}", row.bundle_id) is None
        ):
            continue
        try:
            SteamPurchaseProduct(kind="bundle", product_id=int(row.bundle_id))
            _, _, packages = _bundle_members(row.bundle_data)
        except (ValueError, TypeError):
            continue
        for identity, members in packages.items():
            if identity in result and result[identity] != members:
                result[identity] = None
            else:
                result[identity] = members
    return result


def _project_offer(
    row: _Offer,
    *,
    base: int,
    addons: set[int],
    currency: str | None,
    packages: dict[int, tuple[int, ...] | None],
) -> SteamPurchaseOffer:
    title = " ".join("".join(row.title_parts).split()).removeprefix("Buy ")
    mode: Literal["standard", "complete_set", "must_buy_set"]
    complete = True
    if row.bundle_id is not None:
        if row.package_ids or re.fullmatch(r"[1-9][0-9]{0,9}", row.bundle_id) is None:
            raise ValueError("Ambiguous purchase identity.")
        product = SteamPurchaseProduct(kind="bundle", product_id=int(row.bundle_id))
        members, mode, _ = _bundle_members(row.bundle_data)
    else:
        if len(row.package_ids) != 1:
            raise ValueError("Missing exact purchase package.")
        product = SteamPurchaseProduct(kind="sub", product_id=int(row.package_ids[0]))
        known = packages.get(product.product_id)
        members = known or (base,)
        complete = known is not None
        mode = "standard"
    # A purchase block proves availability of this app, but a full contents
    # list is required before calling a package base-only or own-addons-only.
    membership = (
        "base_only"
        if complete and members == (base,)
        else "base_and_own_addons"
        if complete and len(members) > 1 and set(members) <= {base, *addons}
        else "unverified"
    )
    prices = set(row.prices)
    amount = next(iter(prices)) if len(prices) == 1 else ""
    minor = int(amount) if currency and re.fullmatch(r"[0-9]{1,9}", amount) else None
    if minor is not None and minor > 100_000_000:
        minor = None
    return SteamPurchaseOffer.model_validate(
        {
            "product": product,
            "title": title,
            "included_app_ids": members,
            "membership": membership,
            "price_minor": minor,
            "currency": currency if minor is not None else None,
            "price_status": "observed" if minor is not None else "unavailable",
            "purchase_mode": mode,
        }
    )


def project_steam_purchase_catalog(
    source_text: str, *, steam_app_id: int, observed_at: datetime
) -> SteamPurchaseCatalog:
    """No new requests, inferred region, currency-symbol guesses or raw retention."""
    fallback = SteamPurchaseCatalog(
        base_app_id=steam_app_id,
        observed_at=observed_at,
        status="structure_changed",
    )
    try:
        if len(source_text.encode("utf-8", "strict")) > _MAX_HTML_BYTES:
            return fallback
        parser = _PurchaseParser()
        parser.feed(source_text)
        parser.close()
        if len(parser.canonical_urls) != 1:
            return fallback
        page = SteamPurchaseProduct.from_url(parser.canonical_urls[0])
        if page.kind != "app" or page.product_id != steam_app_id:
            return fallback
        currencies = set(parser.currencies)
        currency = next(iter(currencies)) if len(currencies) == 1 else None
        if currency is not None and re.fullmatch(r"[A-Z]{3}", currency) is None:
            currency = None
        addons = parser.addons if len(parser.addons) <= 12 else set()
        offers: list[SteamPurchaseOffer] = []
        omitted = parser.excess
        seen: set[tuple[str, int]] = set()
        packages = _package_contents(parser.offers)
        for row in parser.offers:
            try:
                offer = _project_offer(
                    row,
                    base=steam_app_id,
                    addons=addons,
                    currency=currency,
                    packages=packages,
                )
                key = (offer.product.kind, offer.product.product_id)
                if key in seen:
                    return fallback
                seen.add(key)
                if steam_app_id not in offer.included_app_ids or len(offers) >= 5:
                    omitted += 1
                else:
                    offers.append(offer)
            except (ValueError, TypeError):
                omitted += 1
        return SteamPurchaseCatalog(
            base_app_id=steam_app_id,
            observed_at=observed_at,
            own_addon_app_ids=tuple(sorted(addons - {steam_app_id})),
            offers=tuple(offers),
            omitted_offers=min(omitted, 1000),
            status="available" if offers else "unavailable",
        )
    except (ValueError, TypeError, UnicodeError):
        return fallback
