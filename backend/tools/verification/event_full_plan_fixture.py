"""Four fictional subjects through real compiler/collection guards; no live IO."""

import re
from copy import deepcopy

import httpx

from tests.unit.test_igdb_language_support import row as language_row
from tools.verification.event_capacity_pipeline import LargeSources

SUBJECT_IDS = (1950, 1951, 1952, 1953)
NAMES = ("Clockwork Orchard", "Silver Meadow", "Copper Valley", "Glass Harbor")


class FourSubjectSources(LargeSources):
    last = None

    def __init__(self):
        super().__init__()
        FourSubjectSources.last = self

    def profile(self, identity, query):
        assert identity in SUBJECT_IDS
        index = identity - SUBJECT_IDS[0]
        value = deepcopy(self.itad.bound_payload()[0])
        slug = NAMES[index].lower().replace(" ", "-")
        value.update(
            id=identity,
            name=NAMES[index],
            slug=slug,
            url="https://www.igdb.com/games/" + slug,
            game_type=dict(type="Main Game"),
        )
        value["external_games"] = [
            dict(
                id=identity + 10000,
                game=identity,
                uid=str(self.itad.app_id + index),
                external_game_source=dict(name="Steam"),
            )
        ]
        if identity == 1950:
            value["external_games"].append(
                dict(
                    id=identity + 20000,
                    game=identity,
                    uid="Q42",
                    external_game_source=dict(name="Wikidata"),
                )
            )
        if "external_games.game" not in query:
            for external in value["external_games"]:
                external.pop("game")
        if "summary" not in query:
            return {
                key: value[key]
                for key in ("id", "name", "slug", "external_games", "game_type")
            }
        value.pop("slug")
        value["summary"] = NAMES[index] + " is a fictional platform exploration game."
        if "similar_games.id" in query:
            self.profile_requests.append(identity)
            value["similar_games"] = (
                [
                    dict(
                        id=peer,
                        name=NAMES[peer - 1950],
                        url="https://www.igdb.com/games/"
                        + NAMES[peer - 1950].lower().replace(" ", "-"),
                    )
                    for peer in SUBJECT_IDS[1:]
                ]
                if identity == 1950
                else []
            )
            value["updated_at"] = int(self.now.timestamp())
        if "language_supports.language" in query:
            item = language_row(0)
            item["game"] = identity
            value["language_supports"] = [item]
        if "multiplayer_modes." in query:
            value["multiplayer_modes"] = [
                dict(
                    id=identity * 100,
                    game=identity,
                    platform=dict(id=6, name="PC (Microsoft Windows)"),
                    offlinecoop=True,
                    offlinecoopmax=2,
                    onlinecoop=False,
                    offlinemax=2,
                )
            ]
        return value

    def transport(self, stream):
        original = super().transport(stream)
        if stream == "igdb":

            async def igdb(request):
                if request.url.host != "api.igdb.com":
                    return await original.handle_async_request(request)
                query = request.content.decode("utf-8")
                match = re.search(r"where id = (\d+);", query)
                assert match is not None or "search " in query
                identity = int(match.group(1)) if match else 1950
                self.requests.append((stream, request.method, request.url.path))
                return httpx.Response(200, json=[self.profile(identity, query)])

            return httpx.MockTransport(igdb)
        if stream == "steam_news":

            async def news(request):
                assert request.url.path == "/ISteamNews/GetNewsForApp/v2/"
                assert request.method == "GET"
                app = int(request.url.params["appid"])
                assert 0 <= app - self.itad.app_id < 4
                self.news_calls.append((self.mode, app))
                return httpx.Response(
                    200,
                    json=dict(
                        appnews=dict(
                            appid=app,
                            newsitems=[
                                dict(
                                    appid=app,
                                    gid=str(app),
                                    title="Fictional retained update",
                                    url=f"https://example.test/news/{app}",
                                    author="",
                                    contents="A fictional update adds a practice area.",
                                    date=int(request.url.params["enddate"]) - 1,
                                    is_external_url=True,
                                    feedname="synthetic-news-feed",
                                    feedlabel="Synthetic",
                                )
                            ],
                        )
                    ),
                )

            return httpx.MockTransport(news)
        if stream == "gamalytic":

            async def detail(request):
                assert request.method == "GET"
                assert request.headers["api-key"] == "synthetic-commercial-key"
                app = int(request.url.path.removeprefix("/game/"))
                index = app - self.itad.app_id
                assert 0 <= index < 4
                self.commercial_calls.append((self.mode, app))
                return httpx.Response(
                    200,
                    json=dict(
                        steamId=str(app),
                        itemType="game",
                        name=NAMES[index],
                        description="A fictional short product description.",
                        copiesSold=120 + index,
                        players=180 + index,
                        owners=240 + index,
                        avgPlaytime=18.925 + index,
                        revenue=1200,
                        totalRevenue=1500.25,
                        countryData={"US": 25.125, "CN": 0},
                    ),
                )

            return httpx.MockTransport(detail)
        return original
