"""Deterministic reader copy for dated, separately identified Steam products."""

from __future__ import annotations

from decimal import Decimal

from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.research_reports.purchase_selection import SteamPurchaseSelection
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.sources.steam_purchase import (
    SteamPurchaseCatalog,
    SteamPurchaseOffer,
)

_COPY: dict[str, tuple[str, str, str]] = {
    "app": ("Application", "应用", "應用"),
    "sub": ("Package", "套餐", "套裝"),
    "bundle": ("Bundle", "捆绑包", "組合包"),
    "unavailable": ("Price unavailable", "价格不可用", "價格不可用"),
    "base_only": ("Base game only", "仅本体", "僅本體"),
    "base_and_own_addons": (
        "Base game and its own add-ons",
        "本体及其附加内容",
        "本體及其附加內容",
    ),
    "unverified": (
        "Complete contents or add-on ownership unverified",
        "完整内容清单或附加内容归属尚未核验",
        "完整內容清單或附加內容歸屬尚未核驗",
    ),
    "standard": ("Standard purchase", "普通购买", "一般購買"),
    "complete_set": (
        "Complete the set; the payable price depends on items already owned",
        "补齐合集；实际应付价格取决于已拥有的内容",
        "補齊組合；實際應付價格取決於已擁有的內容",
    ),
    "must_buy_set": (
        "Must purchase together; check Steam purchase eligibility",
        "须一并购买；购买资格以 Steam 为准",
        "須一併購買；購買資格以 Steam 為準",
    ),
    "unknown": ("Unknown", "未知", "未知"),
    "selected": ("Selected purchase product", "已选购买商品", "已選購買商品"),
    "selection_note": (
        "Chosen by the user from verified base-game purchase options; this does "
        "not establish equivalence with the selected research edition.",
        "由用户从已核验的本体购买选项中选择；这不代表与所选研究版本完全等同。",
        "由使用者從已核驗的本體購買選項中選擇；這不代表與所選研究版本完全等同。",
    ),
    "verified": ("Contents verified", "内容核验时间", "內容核驗時間"),
    "selection_price_missing": (
        "No fresh price observation for this purchase product was saved. "
        "Preparation-stage prices are not reused.",
        "本次未保存该购买商品的新价格记录。准备阶段的价格不会沿用。",
        "本次未儲存該購買商品的新價格記錄。準備階段的價格不會沿用。",
    ),
    "edition_price_scope": (
        "Price-comparison data describes the base game {base}. Steam purchase "
        "options below identify their own products and contents separately.",
        "比价数据对应本体 {base}。下方 Steam 购买选项分别标明各自的商品及内容。",
        "比價資料對應本體 {base}。下方 Steam 購買選項分別標明各自的商品及內容。",
    ),
    "catalog": (
        "Steam purchase options",
        "Steam 购买选项",
        "Steam 購買選項",
    ),
    "observed": ("Observed", "采集时间", "擷取時間"),
    "country": ("Purchase country", "购买国家／地区", "購買國家／地區"),
    "members": ("Known included AppIDs", "已知包含的 AppID", "已知包含的 AppID"),
    "scope": (
        "These offers belong to their listed purchase products. A base-game "
        "price is not an edition price. Reopening this report does not refresh "
        "prices; taxes, eligibility and the final charge depend on checkout.",
        "价格归属于各自列明的购买商品。本体价格不代表版本价格。重新打开报告不会"
        "刷新价格；税费、购买资格及最终金额以结账页面为准。",
        "價格歸屬於各自列明的購買商品。本體價格不代表版本價格。重新開啟報告不會"
        "重新整理價格；稅費、購買資格及最終金額以結帳頁面為準。",
    ),
    "structure_changed": (
        "Purchase information could not be read from this page structure.",
        "当前页面结构未能提供可读取的购买信息。",
        "目前頁面結構未能提供可讀取的購買資訊。",
    ),
    "no_offers": (
        "No purchase option was retained from this page.",
        "此次页面未保留购买选项。",
        "此次頁面未保留購買選項。",
    ),
    "omitted": (
        "Other purchase blocks omitted",
        "未保留的其他购买区块",
        "未保留的其他購買區塊",
    ),
}


def purchase_text(key: str, language: ReportLanguage | None = None) -> str:
    return _COPY[key][{"en": 0, "zh-CN": 1, "zh-TW": 2}.get(language or "en", 0)]


def purchase_offer_text(
    offer: SteamPurchaseOffer, language: ReportLanguage | None = None
) -> str:
    price = (
        f"{Decimal(offer.price_minor) / 100:.2f} {offer.currency}"
        if offer.price_minor is not None and offer.currency is not None
        else purchase_text("unavailable", language)
    )
    return (
        f"{offer.title} — {purchase_text(offer.product.kind, language)} "
        f"{offer.product.product_id}: {price}. "
        f"{purchase_text(offer.membership, language)}. "
        f"{purchase_text('members', language)}: "
        + ", ".join(str(key) for key in offer.included_app_ids)
        + f". {purchase_text(offer.purchase_mode, language)}."
    )


def purchase_selection_text(
    selection: SteamPurchaseSelection, language: ReportLanguage | None = None
) -> str:
    return (
        f"{selection.title} — {purchase_text(selection.product.kind, language)} "
        f"{selection.product.product_id}. {purchase_text('members', language)}: "
        + ", ".join(str(key) for key in selection.included_app_ids)
        + f". {purchase_text('verified', language)}: "
        + reader_timestamp(selection.verified_at)
        + ". "
        + purchase_text("selection_note", language)
    )


def purchase_catalog_note(
    catalog: SteamPurchaseCatalog,
    language: ReportLanguage | None = None,
) -> str:
    parts = [
        f"{purchase_text('observed', language)}: "
        f"{reader_timestamp(catalog.observed_at)}. "
        f"{purchase_text('country', language)}: "
        f"{catalog.country or purchase_text('unknown', language)}.",
        purchase_text("scope", language),
    ]
    if catalog.status != "available":
        parts.append(
            purchase_text(
                "structure_changed"
                if catalog.status == "structure_changed"
                else "no_offers",
                language,
            )
        )
    if catalog.omitted_offers:
        parts.append(f"{purchase_text('omitted', language)}: {catalog.omitted_offers}.")
    return " ".join(parts)
