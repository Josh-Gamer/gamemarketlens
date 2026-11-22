"""Exact per-stream dispatch contracts, independent of collector implementation."""

from __future__ import annotations

import json
import re

import httpx

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.sources.igdb_critic_identity import IgdbCriticGameProfileAdapter
from game_market_intel.sources.igdb_edition_profile import BASE_PROFILE_FIELDS


def request_boundary(
    stream: Stream,
    scope: JointScope,
    request: httpx.Request,
    *,
    wikidata_entity_response_bytes: int = 524288,
    official_site_metadata: bool = False,
) -> tuple[str, int]:
    if type(wikidata_entity_response_bytes) is not int or (
        wikidata_entity_response_bytes not in (524288, 1572864)
    ):
        raise JointStop("internal_contract")
    bindings = {binding.stream: binding for binding in scope.bindings}
    binding = bindings.get(stream)
    url = request.url
    if binding is None or url.scheme != "https" or url.port not in (None, 443):
        raise JointStop("internal_contract")
    if url.username or url.password or url.fragment:
        raise JointStop("internal_contract")
    pairs = url.params.multi_items()
    params = dict(pairs)
    if len(pairs) != len(params):
        raise JointStop("internal_contract")
    if len(request.content) > 8192:
        raise JointStop("internal_contract")
    endpoint = (request.method, url.host, url.path)
    if stream == "igdb":
        endpoints = {
            ("POST", "id.twitch.tv", "/oauth2/token"): ("token", 8192),
            ("GET", "id.twitch.tv", "/oauth2/validate"): ("validate", 8192),
            ("POST", "api.igdb.com", "/v4/games"): ("games", 262144),
            ("POST", "id.twitch.tv", "/oauth2/revoke"): ("revoke", 1024),
        }
        if endpoint in endpoints and not params:
            key, cap = endpoints[endpoint]
            if key == "games":
                query = IgdbCriticGameProfileAdapter().build_query(
                    int(binding.provider_id)
                )
                if scope.edition_base is not None:
                    if scope.edition_base.bundle_members:
                        query = (
                            query.replace(
                                f"where id = {binding.provider_id};",
                                f"where id = {binding.provider_id}"
                                f" | bundles = ({binding.provider_id});",
                                1,
                            )
                            .replace("fields ", "fields bundles,", 1)
                            .replace("limit 1;", "limit 7;", 1)
                        )
                    else:
                        query = query.replace(
                            "fields ", "fields " + BASE_PROFILE_FIELDS + ",", 1
                        )
                if official_site_metadata:
                    query = query.replace(
                        "fields ",
                        "fields websites.game,websites.type.type,websites.url,",
                        1,
                    )
                if request.content != query.encode("utf-8"):
                    raise JointStop("identity_conflict")
            elif key == "validate":
                if request.content:
                    raise JointStop("internal_contract")
            else:
                form = httpx.QueryParams(request.content.decode("ascii"))
                fields = dict(form.multi_items())
                required = (
                    {"client_id", "client_secret", "grant_type"}
                    if key == "token"
                    else {"client_id", "token"}
                )
                if (
                    set(fields) != required
                    or len(form.multi_items()) != len(fields)
                    or not all(fields.values())
                    or key == "token"
                    and fields["grant_type"] != "client_credentials"
                ):
                    raise JointStop("internal_contract")
            return key, cap
    elif stream == "wikidata":
        if endpoint == ("GET", "www.wikidata.org", "/w/api.php"):
            common = {
                "action": "wbgetentities",
                "format": "json",
                "formatversion": "2",
                "languages": (
                    "en" if scope.locale == "en" else scope.locale.lower() + "|en"
                ),
                "languagefallback": "1",
                "uselang": "en",
                "maxlag": "5",
            }
            if request.content or set(params) != {*common, "ids", "props"}:
                raise JointStop("internal_contract")
            if any(params[key] != value for key, value in common.items()):
                raise JointStop("internal_contract")
            if params["props"] == "labels":
                qids = params["ids"].split("|")
                if (
                    1 <= len(qids) <= 32
                    and len(qids) == len(set(qids))
                    and all(re.fullmatch(r"Q[1-9][0-9]{0,9}", q) for q in qids)
                ):
                    return "labels", 262144
            if (
                params["props"] == "labels|descriptions|aliases|claims"
                and params["ids"] == binding.provider_id
            ):
                return "entity", wikidata_entity_response_bytes
    elif stream == "steam_store":
        if (
            endpoint
            == ("GET", "store.steampowered.com", f"/app/{binding.provider_id}/")
            and not params
            and not request.content
        ):
            return "store", 1048576
    elif stream == "steam_reviews":
        if (
            scope.review_strata
            == "english_schinese_positive_negative_first20_keep4_web_api_v1"
            and endpoint
            == ("GET", "api.steampowered.com", "/IUserReviewsService/GetAppReviews/v1/")
            and not request.content
        ):
            # Deliberately canonical JSON: no duplicate keys, extra filters,
            # boolean-for-integer coercion or alternate protocol under one grant.
            for web_language in ("english", "schinese"):
                for web_polarity, review_type in (("positive", 1), ("negative", 2)):
                    expected = json.dumps(
                        {
                            "appid": int(binding.provider_id),
                            "filter": 1,
                            "languages": [web_language],
                            "cursor": "*",
                            "review_type": review_type,
                            "purchase_type": 1,
                            "num_per_page": 20,
                        },
                        separators=(",", ":"),
                    )
                    if params == {"input_json": expected}:
                        return f"{web_language}_{web_polarity}", 524288
        if (
            scope.review_strata == "english_schinese_positive_negative_first20_keep4_v1"
            and endpoint
            == ("GET", "store.steampowered.com", f"/appreviews/{binding.provider_id}")
        ):
            language, polarity = params.get("language"), params.get("review_type")
            if (
                language in ("english", "schinese")
                and polarity in ("positive", "negative")
                and not request.content
                and params
                == {
                    "json": "1",
                    "filter": "recent",
                    "language": language,
                    "cursor": "*",
                    "review_type": polarity,
                    "purchase_type": "all",
                    "num_per_page": "20",
                }
            ):
                return f"{language}_{polarity}", 524288
    elif stream == "itad":
        steam = bindings.get("steam_store") or bindings.get("steam_reviews")
        if endpoint == ("GET", "api.isthereanydeal.com", "/games/lookup/v1"):
            if (
                steam is not None
                and params == {"appid": steam.provider_id}
                and not request.content
            ):
                return "lookup", 65536
        if endpoint == ("GET", "api.isthereanydeal.com", "/games/info/v2"):
            if params == {"id": binding.provider_id} and not request.content:
                return "info", 262144
        if endpoint == ("POST", "api.isthereanydeal.com", "/games/prices/v3"):
            expected_params = {
                "country": "US",
                "shops": "61,35",
                "capacity": "2",
                "deals": "false",
                "vouchers": "false",
            }
            try:
                body = json.loads(request.content)
            except (ValueError, UnicodeError):
                raise JointStop("internal_contract") from None
            if params == expected_params and body == [binding.provider_id]:
                return "prices", 131072
    elif stream == "opencritic":
        host = "opencritic-api.p.rapidapi.com"
        if endpoint == ("GET", host, f"/game/{binding.provider_id}"):
            if not params and not request.content:
                return "detail", 262144
        if endpoint == ("GET", host, f"/review/game/{binding.provider_id}"):
            order = params.get("order")
            if (
                order in ("desc", "asc")
                and not request.content
                and params == {"sort": "score", "skip": "0", "order": order}
            ):
                return "score_" + str(order), 262144
    raise JointStop("internal_contract")
