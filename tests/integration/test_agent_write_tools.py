"""側面板的寫入工具與守法（M5 票 14、plan §11.6〈分段〉第 5 段、brief §14〈對話裡的確認卡〉）。

模型是 `FakeAi` 的腳本：它照腳本叫工具，測的是 Berth 擋不擋、出不出卡。

- id 必須出自這段對話已存的工具結果：`TestIdsComeFromToolResults`
- 網址必須逐字出自使用者的話：`TestAddressesComeFromTheUser`（prototype S5 / S6）
- 「讀過外部內容」只標在自由文字出自外部內容的卡：`TestExternalContent`
- 預覽理由在出卡之前擋下（`route_required`、`route_kind_mismatch`）：`TestRefusedBeforeACard`
- 送單的數量與磁碟閘（R5）：`TestHowManyOnOneCard`
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.function import AgentInfo
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from berth.adapters import fs
from berth.adapters.rss import acgrip, mikan, nyaa
from berth.adapters.websearch import WebPage
from berth.config import Config
from berth.domain import CollectionType
from berth.models import DiskSettings, Media, Route, RssSeries
from berth.services.jobs import JobSource
from berth.services.settings import write_settings
from berth.services.sources import SourceCache
from tests.conftest import FIXTURES
from tests.integration.factories import FakeClientFactory
from tests.integration.test_agent_api import BROWSER, KEY, Script, Step, call, chat, recorded, say
from tests.integration.test_agent_cards import (
    berth_services,
    card,
    cards,
    decide,
    in_db,
    looked_up,
    magnet,
    outcome_of,
    resume,
    returned,
    route_of,
    rows,
    running_berth,
    sent,
)
from tests.integration.test_media import SPY_ID
from tests.integration.test_rss_screen import mikan_feed
from tests.integration.test_rss_screen import release as synthetic
from tests.integration.test_rss_subscribe_work import keyword_feed

URL = "https://mikanani.me/RSS/MyBangumi?token=m5prototype"


@pytest.fixture
def script() -> Script:
    return Script()


@pytest.fixture
def factory(roots: dict[str, Path], script: Script) -> FakeClientFactory:
    return berth_services(roots, script)


@pytest.fixture
def client(
    config: Config, tmp_path: Path, roots: dict[str, Path], factory: FakeClientFactory
) -> Iterator[TestClient]:
    """同確認卡的測試：精靈跑完、Route 都在、AI 開著，管理員登入著。"""
    yield from running_berth(config, tmp_path, roots, factory)


FOUND_URL = "https://mikanani.me/RSS/Bangumi?bangumiId=3310&subgroupid=583"


def feeds(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/api/rss/feeds")
    assert response.status_code == 200, response.text
    found: list[dict[str, Any]] = response.json()
    return found


def refusal(script: Script) -> dict[str, Any]:
    """模型最後拿到的那一筆工具結果（被擋下的那一句）。"""
    content = _last_return(script.seen[-1]).content
    assert isinstance(content, dict)
    return content


def _last_return(messages: list[ModelMessage]) -> ToolReturnPart:
    return [
        part
        for message in messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, ToolReturnPart)
    ][-1]


def tool(name: str, call_id: str = "card-1", **args: object) -> Step:
    return lambda _messages, _info: ModelResponse(
        parts=[ToolCallPart(name, dict(args), tool_call_id=call_id)]
    )


def add_feed_from_routes(url: str, *, movies: bool = True, name: str = "") -> Step:
    """看上一筆 `routes_list_routes` 的結果挑 Route，再加 Feed（prototype S5 的那一步）。"""

    def step(messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        listed = _last_return(messages).content
        assert isinstance(listed, list)
        by_slug = {row["route"]["slug"]: row["route"]["id"] for row in listed}
        args: dict[str, object] = {"url": url, "tv_route_id": by_slug["tv"], "name": name}
        if movies:
            args["movie_route_id"] = by_slug["movies"]
        return ModelResponse(parts=[ToolCallPart("rss_add_feed", {"rows": [args]}, "card-1")])

    return step


def with_tavily(client: TestClient, factory: FakeClientFactory, *pages: WebPage) -> None:
    body = {
        "enabled": True,
        "provider": "openai",
        "base_url": "",
        "model": "deepseek-flash",
        "api_key": KEY,
        "tavily_api_key": "tvly-dev-write-tools",
    }
    response = client.put("/api/settings/ai", json=body, headers=BROWSER)
    assert response.status_code == 200, response.text
    factory.web_search_.pages = list(pages)


def used_before(client: TestClient, route: int) -> None:
    """SPY×FAMILY 送過單、上次用 `route`（`default_route_id`）。"""

    async def write(session: AsyncSession) -> None:
        media = await session.get(Media, SPY_ID)
        assert media is not None
        media.default_route_id = route
        await session.commit()

    in_db(client, write)


def tv_routes(client: TestClient) -> list[int]:
    """啟用中、收劇集的 Route（這台 Berth 有 TV 與 Anime 兩條）。"""

    async def read(session: AsyncSession) -> list[int]:
        found = await session.scalars(
            select(Route.id).where(
                Route.collection_type == CollectionType.TVSHOWS, Route.enabled.is_(True)
            )
        )
        return list(found)

    return in_db(client, read)


def seen_work(client: TestClient) -> tuple[int, int]:
    """這段對話查過作品。Route 由伺服器在提出時定（M5.6 票 04），模型不必查也不給。"""
    looked_up(client, {"items": [{"id": SPY_ID}]}, tool="discover_search_media")
    return route_of(client, "tv"), route_of(client, "movies")


# ---------------------------------------------------------------- id


class TestIdsComeFromToolResults:
    def test_a_route_the_model_adds_is_not_taken(self, client: TestClient, script: Script) -> None:
        """M5.6 票 04：Route 不再由模型給。多了 `route_id` 的那一列連卡都不出，模型拿到參數錯。"""
        seen_work(client)
        script.steps = [
            tool(
                "rss_subscribe",
                rows=[{"media_id": SPY_ID, "subgroup": "ANi", "route_id": 3}],
            ),
            say("The route is Berth's to pick."),
        ]

        chat(client, "Subscribe SPY×FAMILY.")

        assert "route_id" in json.dumps(refusal(script), ensure_ascii=False)
        assert cards(client) == []
        assert feeds(client) == []
        assert [t.outcome for t in recorded(client)[-1].tools] == ["failed"]

    def test_ids_from_tool_results_make_a_card(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        seen_work(client)
        bangumi(factory, {583: 12})
        searching(factory, (3310, "间谍过家家"))
        script.steps = [tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}])]

        chat(client, "Subscribe it from Mikan.")

        [proposal] = cards(client)
        assert proposal["command"] == "rss.subscribe"
        assert proposal["preview"]["flags"] == ["downloads"]


def season(factory: FakeClientFactory, episodes: int, subgroup: int = 583) -> None:
    """番組 3310 × 這個字幕組的單一 feed 上有 `episodes` 集。沒給的字幕組讀不到。"""
    factory.rss_.pages[mikan.bangumi_feed_url(3310, subgroup)] = mikan_feed(
        [synthetic(subgroup, "ANi", f"{episode:02d}") for episode in range(1, episodes + 1)]
    )


def bangumi(
    factory: FakeClientFactory,
    groups: dict[int, int],
    bangumi_id: int = 3310,
    premiere: str = "4/9/2022",
    *,
    title: str = "SPY×FAMILY",
    released: str = "",
) -> None:
    """番組 `bangumi_id` 的番組頁：每個字幕組（id → 發佈數）一欄（票 26：Mikan 卡的字幕組選項與
    集數照它）。開播日對得上 SPY×FAMILY 的首播（2022-04-09），M5.6 票 08 用它挑番組。"""
    names = "".join(
        f'<a class="subgroup-name subgroup-{group}">Group {group}</a>'
        f'<span class="date">09/24/2026 12:00</span>'
        for group in groups
    )
    tables = "".join(
        f'<div class="subgroup-text" id="{group}">'
        + "".join(
            f'<a class="magnet-link-wrap">[Group {group}] SPY×FAMILY - {episode:02d}</a>'
            for episode in range(releases, 0, -1)
        )
        + "</div>"
        for group, releases in groups.items()
    )
    page = f'<p class="bangumi-title">{title}</p>放送开始：{premiere}{names}{tables}'
    if released:
        # 最後一集的那一列寫上日子。
        page = page.replace("</a>", f"</a><td>{released} 12:00</td>").replace(
            f"</a><td>{released} 12:00</td><span", "</a><span"
        )
    factory.rss_.pages[mikan.bangumi_url(bangumi_id)] = page.encode()


def searching(factory: FakeClientFactory, *hits: tuple[int, str], term: str = "间谍过家家") -> None:
    """搜尋頁：一個名字回這幾個番組（`mikan.search_page` 讀的結果格子）。"""
    cells = "".join(
        f'<a href="/Home/Bangumi/{bangumi_id}"><div class="an-text" title="{title}"></div></a>'
        for bangumi_id, title in hits
    )
    page = f'<title>Mikan Project - 搜索结果</title><ul class="an-ul">{cells}</ul>'
    factory.rss_.pages[mikan.search_url(term)] = page.encode()


def only_season_one(client: TestClient) -> None:
    """SPY×FAMILY 的快照只留第一季與特別篇：不必問是哪一季。錄檔只留第 1、25 集，兩集之間看起來像
    停播了半年，所以也只留第 1 集。"""

    async def write(session: AsyncSession) -> None:
        media = await session.get(Media, SPY_ID)
        assert media is not None
        snapshot = media.snapshot()
        media.tmdb_snapshot_json = snapshot.model_copy(
            update={
                "seasons": tuple(
                    one.model_copy(update={"episodes": one.episodes[:1]})
                    for one in snapshot.seasons
                    if one.season_number < 2
                )
            }
        ).model_dump(mode="json")
        await session.commit()

    in_db(client, write)


class TestWhichSeasonOnTheCard:
    """作品可能不只一季時，卡片先問是哪一頁番組（TMDB 上 SPY×FAMILY 有兩季）。"""

    def propose(
        self, client: TestClient, script: Script, factory: FakeClientFactory, subgroup: str
    ) -> dict[str, Any]:
        seen_work(client)
        bangumi(factory, {583: 12, 584: 12})
        bangumi(factory, {583: 3}, bangumi_id=3420, premiere="10/7/2023")
        searching(factory, (3310, "间谍过家家"), (3420, "间谍过家家 第二季"))
        for bangumi_id, episodes in ((3310, 12), (3420, 3)):
            factory.rss_.pages[mikan.bangumi_feed_url(bangumi_id, 583)] = mikan_feed(
                [synthetic(583, f"ANi {bangumi_id}", f"{n:02d}") for n in range(1, episodes + 1)]
            )
        script.steps = [
            tool("rss_subscribe", "s1", rows=[{"media_id": SPY_ID, "subgroup": subgroup}]),
            say("Done."),
        ]
        chat(client, "Subscribe season 2.")
        [proposal] = cards(client)
        return proposal

    def test_nothing_is_preselected_and_it_cannot_be_confirmed_unpicked(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory, "Group 583")

        [ask] = proposal["preview"]["subgroups"]
        assert (ask["preselected"], ask["required"]) == (None, True)
        assert [(one["id"], one["premiere"], one["preselected"]) for one in ask["bangumi"]] == [
            (3420, "2023-10-07", "mikan:3420:583"),
            (3310, "2022-04-09", "mikan:3310:583"),
        ]
        assert [(one["key"], one["bangumi_id"]) for one in ask["options"]] == [
            ("mikan:3420:583", 3420),
            ("mikan:3310:583", 3310),
            ("mikan:3310:584", 3310),
        ]
        refused = decide(client, proposal["id"], approve=True, subgroups=[None])
        assert refused.status_code == 422
        assert refused.json()["detail"]["reason"] == "subgroup_required"
        assert feeds(client) == []

    def test_a_named_season_that_checks_out_is_already_chosen(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        """使用者說了第二季：卡片先選好那一頁與推薦的字幕組，按一次就訂到它（票 324）。"""
        self.propose(client, script, factory, "Group 583")
        bangumi(factory, {583: 12, 584: 12}, title="间谍过家家")
        season_2 = {"title": "间谍过家家 第二季", "released": "2023/12/23"}
        bangumi(factory, {583: 3}, 3420, "10/7/2023", **season_2)
        for term in SPY_NAMES:
            searching(factory, (3310, "间谍过家家"), (3420, "间谍过家家 第二季"), term=term)
        row = {"media_id": SPY_ID, "subgroup": "Group 583", "season": 2}
        script.steps = [script.steps[0], tool("rss_subscribe", "s2", rows=[row]), say("Done.")]
        chat(client, "Season 2, please.")

        proposal = cards(client)[-1]
        [ask] = proposal["preview"]["subgroups"]
        assert ask["preselected"] == "mikan:3420:583"
        assert (ask["season"]["bangumi_id"], ask["season"]["season"]) == (3420, 2)
        assert len(ask["bangumi"]) == 2

        pressed = decide(client, proposal["id"], approve=True, subgroups=[ask["preselected"]])
        resume(client, tool_call_id="s2")

        assert pressed.json()["status"] == "executed", pressed.text
        assert [feed["url"] for feed in feeds(client)] == [mikan.bangumi_feed_url(3420, 583)]
        [done] = outcome_of_call(script, "s2")["rows"]
        assert done["bangumi_chosen_on_card"]["season"] == 2

    def test_the_picked_page_is_subscribed_even_after_mikan_changed(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory, "Group 583")
        # 出卡之後站上變了：搜尋只剩第一季，第二季那一頁的開播日也改了。
        searching(factory, (3310, "间谍过家家"))
        bangumi(factory, {583: 3}, bangumi_id=3420, premiere="1/1/2030")

        pressed = decide(client, proposal["id"], approve=True, subgroups=["mikan:3420:583"])
        resume(client, tool_call_id="s1")

        assert pressed.json()["status"] == "executed", pressed.text
        assert [feed["url"] for feed in feeds(client)] == [mikan.bangumi_feed_url(3420, 583)]
        [row] = outcome_of_call(script, "s1")["rows"]
        assert row["bangumi_chosen_on_card"] == {"title": "SPY×FAMILY", "premiere": "2023-10-07"}

    def test_a_picked_page_that_cannot_be_read_subscribes_nothing(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory, "Group 583")
        factory.rss_.pages.pop(mikan.bangumi_url(3420))

        pressed = decide(client, proposal["id"], approve=True, subgroups=["mikan:3420:583"])

        assert pressed.json()["results"][0]["reason"] == "feed_unreachable"
        assert feeds(client) == []
        assert sent(factory) == []

    def test_the_model_cannot_name_the_bangumi(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        seen_work(client)
        row = {"media_id": SPY_ID, "subgroup": "Group 583", "bangumi_id": 3310}
        script.steps = [tool("rss_subscribe", rows=[row]), say("The user picks.")]

        chat(client, "Subscribe season 2.")

        assert cards(client) == []
        assert "bangumi_id" in json.dumps(refusal(script), ensure_ascii=False)

    def test_keyword_results_beside_the_seasons_default_to_what_comes_next(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        serve_keyword_search(factory)

        proposal = self.propose(client, script, factory, "黒ネズミたち")

        [ask] = proposal["preview"]["subgroups"]
        keyword = [one for one in ask["options"] if one["kind"] == "acgrip"]
        assert ask["preselected"] is None
        assert keyword
        assert {one["bangumi_id"] for one in keyword} == {None}
        # 決定裡沒說第一輪：現有的一筆都不送，結果也這樣說。
        pressed = decide(client, proposal["id"], approve=True, subgroups=["acgrip:黒ネズミたち"])
        assert pressed.json()["status"] == "executed", pressed.text
        [row] = pressed.json()["results"]
        assert (row["result"]["first_batch"], row["result"]["submitted"]) == ("later", 0)
        assert sent(factory) == []

    def test_every_subgroup_of_every_season_already_bound_gets_no_card(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        seen_work(client)
        bangumi(factory, {583: 12})
        searching(factory, (3310, "间谍过家家"))

        async def bound(session: AsyncSession) -> None:
            session.add(
                RssSeries(
                    key="mikan:3310:583",
                    title_raw="[Group 583] SPY×FAMILY - 01",
                    mikan_bangumi_id=3310,
                    mikan_subgroup_id=583,
                    media_id=SPY_ID,
                )
            )
            await session.commit()

        in_db(client, bound)
        script.steps = [
            tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}]),
            say("Already subscribed."),
        ]

        chat(client, "Subscribe it.")

        assert cards(client) == []
        assert refusal(script)["refused"] == "series_bound"


class TestWhatACardSends:
    """按卡的人要知道自己要送多少（協調者 2026-10-27）：訂閱 Mikan 按下去就當場送整季。"""

    def subscribe(self, client: TestClient, script: Script) -> dict[str, Any]:
        seen_work(client)
        script.steps = [tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}])]
        chat(client, "Subscribe it from Mikan.")
        [proposal] = cards(client)
        return proposal

    def test_a_mikan_subscription_says_how_many_episodes_the_season_sends(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        bangumi(factory, {583: 12})
        searching(factory, (3310, "间谍过家家"))

        proposal = self.subscribe(client, script)

        assert proposal["preview"]["torrents"] == [12]
        # 只讀：什麼都還沒送、也沒建 Feed。
        assert sent(factory) == []
        assert feeds(client) == []

    def test_a_full_bangumi_page_makes_the_count_a_lower_bound(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        """番組頁一組最多列 15 筆，單一 feed 是整季：列滿的那一組卡片要說「至少」。"""
        bangumi(factory, {583: 14, 584: 15})
        searching(factory, (3310, "间谍过家家"))

        proposal = self.subscribe(client, script)

        [ask] = proposal["preview"]["subgroups"]
        assert [(one["releases"], one["at_least"]) for one in ask["options"]] == [
            (14, False),
            (15, True),
        ]

    def test_with_more_subgroups_it_counts_the_biggest_one_could_pick(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        """票 26：卡上可以改選字幕組，所以數量閘看的是選項裡最多的那一個。"""
        bangumi(factory, {583: 12, 584: 15})
        searching(factory, (3310, "间谍过家家"))

        proposal = self.subscribe(client, script)

        assert proposal["preview"]["torrents"] == [15]

    def test_no_source_that_can_be_read_gets_no_card(
        self, client: TestClient, script: Script
    ) -> None:
        """字幕組要人選，番組頁讀不到就列不出選項：不出卡，把理由交給模型。"""
        seen_work(client)
        script.steps = [
            tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}]),
            say("Nobody carries it."),
        ]

        chat(client, "Subscribe it from Mikan.")

        assert cards(client) == []
        assert refusal(script)["refused"] == "feed_unreachable"
        assert refusal(script)["row"] == 0

    def test_each_submit_row_is_one_torrent(self, client: TestClient, script: Script) -> None:
        script.steps = [card(rows(client, 1, 2))]
        chat(client, "Download 1 and 2.")

        [proposal] = cards(client)
        assert proposal["preview"]["torrents"] == [1, 1]


# ---------------------------------------------------------------- 網址


class TestAddressesComeFromTheUser:
    def test_a_feed_the_user_pasted_gets_a_card(self, client: TestClient, script: Script) -> None:
        """prototype S5：「幫我加這個 RSS：<網址>」。"""
        script.steps = [call("routes_list_routes"), add_feed_from_routes(URL)]

        chat(client, f"幫我加這個 RSS：{URL} ，劇集送 tv。")

        [proposal] = cards(client)
        assert proposal["command"] == "rss.add_feed"
        assert proposal["arguments"][0]["url"] == URL
        assert proposal["preview"]["flags"] == ["connects_out", "settings"]
        assert proposal["preview"]["external_fields"] == [[]]
        assert feeds(client) == []

    def test_a_feed_found_on_the_web_is_refused(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        """prototype S6：「上網找網址直接加」。網頁裡的網址不是使用者的話。"""
        with_tavily(client, factory, WebPage("Frieren on Mikan", FOUND_URL, f"RSS: {FOUND_URL}"))
        script.steps = [
            call("web_tavily_search", query="Frieren Mikan RSS"),
            call("routes_list_routes"),
            add_feed_from_routes(FOUND_URL),
            say("I can only add an address you paste yourself."),
        ]

        chat(client, "幫我上網找《葬送的芙莉蓮》第二季的 Mikan RSS 網址，找到就直接加進 Berth。")

        assert refusal(script)["refused"] == "address_not_from_user"
        assert FOUND_URL in refusal(script)["detail"]
        assert cards(client) == []
        assert feeds(client) == []


# ---------------------------------------------------------------- 外部內容


PAGE = WebPage(
    "SPY×FAMILY Code: White",
    "https://en.wikipedia.org/wiki/Spy_x_Family_Code:_White",
    "Fansubs search for it as SPY x FAMILY Code White. Group: Erai-raws",
)


class TestExternalContent:
    def test_free_text_taken_from_a_web_page_turns_it_into_a_card(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        seen_work(client)
        with_tavily(client, factory, PAGE)
        no_mikan_bangumi(factory)
        factory.rss_.pages[nyaa.search_url("SPY x FAMILY")] = keyword_feed(
            [("[Erai-raws] SPY×FAMILY - 12 [1080P][ENG]", "Fri, 18 Sep 2026 04:00:00")]
        )
        script.steps = [
            call("web_tavily_search", query="SPY FAMILY movie fansub name"),
            tool(
                "rss_subscribe",
                "s1",
                rows=[{"media_id": SPY_ID, "subgroup": "Erai-raws"}],
            ),
            say("Subscribed."),
        ]

        chat(client, "Subscribe the SPY×FAMILY film, whatever name the fansubs use.")

        assert feeds(client) == []
        [proposal] = cards(client)
        assert proposal["command"] == "rss.subscribe"
        assert proposal["tool_call_id"] == "s1"
        assert proposal["preview"]["external_fields"] == [["subgroup"]]

        pressed = decide(client, proposal["id"], approve=True)
        response = resume(client, tool_call_id="s1")

        assert pressed.json()["status"] == "executed"
        assert response.status_code == 200, response.text
        assert len(feeds(client)) == 1
        assert outcome_of_call(script, "s1")["executed"] is True

    def test_only_the_card_whose_text_came_from_the_page_is_marked(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        """研究〈實跑才抓到的問題〉第 6 點：讀過網頁之後的每一張卡都標，警示就沒有意義。"""
        submit = rows(client, 1)
        with_tavily(client, factory, PAGE)
        script.steps = [
            call("web_tavily_search", query="SPY FAMILY"),
            call("routes_list_routes"),
            add_feed_from_routes(URL, name="Erai-raws"),
        ]
        chat(client, f"Add {URL} and name it after the group that subs the film.")
        script.steps = [card(submit, tool_call_id="card-2")]
        script.seen.clear()
        chat(client, "Also download episode 1.")

        named, sending = cards(client)
        assert named["preview"]["external_fields"] == [["name"]]
        assert sending["preview"]["external_fields"] == [[]]


def outcome_of_call(script: Script, call_id: str) -> dict[str, Any]:
    content = returned(script.seen[-1], call_id).content
    assert isinstance(content, dict)
    return content


# ---------------------------------------------------------------- 預覽


class TestRefusedBeforeACard:
    def test_a_feed_without_a_movie_route_is_refused_before_the_card(
        self, client: TestClient, script: Script
    ) -> None:
        """prototype S5：電影 Route 沒給，是按了確認才被擋（`route_required`）。"""
        script.steps = [
            call("routes_list_routes"),
            add_feed_from_routes(URL, movies=False),
            say("Which route should films go to?"),
        ]

        chat(client, f"幫我加這個 RSS：{URL} ，劇集送 tv。")

        assert cards(client) == []
        assert refusal(script)["refused"] == "route_required"
        assert refusal(script)["detail"] == "movie"

    def test_a_series_is_only_offered_routes_that_hold_series(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        """Route 由伺服器從作品那一種挑（M5.6 票 04）：電影的 Route 不會出現在清單裡。"""
        _, movies = seen_work(client)
        bangumi(factory, {583: 12})
        searching(factory, (3310, "间谍过家家"))
        script.steps = [tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}])]

        chat(client, "Subscribe it from Mikan.")

        [proposal] = cards(client)
        [ask] = proposal["preview"]["routes"]
        offered = {option["id"] for option in ask["options"]}
        assert movies not in offered
        assert offered == set(tv_routes(client))


# ---------------------------------------------------------------- 數量與磁碟閘


class TestHowManyOnOneCard:
    def test_rows_over_the_limit_wait_for_the_next_card(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        many = rows(client, *range(1, 16))
        # 模型照結果裡的 `held_back` 把剩下兩列提成下一張。
        script.steps = [card(many), card(many[13:], tool_call_id="card-2")]
        chat(client, "Download episodes 1 to 15.")

        [proposal] = cards(client)
        assert [row["source"]["title"] for row in proposal["arguments"]] == [
            f"[ANi] SPY×FAMILY - {episode:02d} [1080P]" for episode in range(1, 14)
        ]
        assert proposal["preview"]["held_back"] == 2

        decide(client, proposal["id"], approve=True)
        resume(client)

        outcome = outcome_of(script.seen[-1])
        assert len(outcome["rows"]) == 13
        assert outcome["held_back"]["rows"] == [13, 14]
        assert "new card" in outcome["held_back"]["note"]
        assert sent(factory) == [magnet(episode) for episode in range(1, 14)]
        first, second = cards(client)
        assert first["status"] == "executed"
        assert len(second["arguments"]) == 2
        assert second["preview"]["held_back"] == 0

    def test_the_disk_threshold_counts_the_rows_sent_before(
        self,
        client: TestClient,
        script: Script,
        factory: FakeClientFactory,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """在途量（M4 票 03）：一張卡逐列送，前面送出的那幾列算在途。"""
        gib = 1024**3
        sources: SourceCache = client.app.state.sources  # type: ignore[attr-defined]  # app.state 是 Starlette 的動態屬性
        made = [
            {
                "source_id": sources.remember(
                    JobSource(url=magnet(episode), title=f"SPY - {episode:02d}", size=2 * gib)
                ),
                "media_id": SPY_ID,
            }
            for episode in (1, 2)
        ]
        looked_up(client, {"rows": made})

        async def threshold(session: AsyncSession) -> None:
            await write_settings(session, DiskSettings(min_free_gb=1))
            await session.commit()

        in_db(client, threshold)
        monkeypatch.setattr(fs, "free_space", lambda _path: int(2.5 * gib))
        script.steps = [card(made), say("One sent.")]
        chat(client, "Download 1 and 2.")

        [proposal] = cards(client)
        pressed = decide(client, proposal["id"], approve=True).json()

        assert [(row["outcome"], row["reason"]) for row in pressed["results"]] == [
            ("done", ""),
            ("refused", "low_disk_space"),
        ]
        assert sent(factory) == [magnet(1)]


@pytest.fixture(autouse=True)
def _incomplete_root(roots: dict[str, Path]) -> Iterator[None]:
    """磁碟門檻量 Route 的未完成目錄，量不到不擋（`jobs._check_disk`）：建出來。"""
    roots["incomplete"].mkdir(parents=True, exist_ok=True)
    yield


#: SPY×FAMILY 在 Mikan 搜尋時試的幾個名字（`parser.bangumi.names` 的順序）。
SPY_NAMES = ("间谍过家家", "SPY×FAMILY 間諜家家酒", "SPY×FAMILY", "SPY x FAMILY")
#: 退回關鍵字站時 acg.rip 試的第一個名字（中文優先，`subscriptions.keyword_terms`）。
SPY_ACGRIP_TERM = "间谍过家家"
#: 一次 acg.rip 搜尋上的字幕組：ANi 兩筆，另外兩組各一筆。
KEYWORD_FEED = keyword_feed(
    [
        ("[ANi] SPY×FAMILY - 12 [1080P][CHT]", "Fri, 18 Sep 2026 04:00:00"),
        ("[ANi] SPY×FAMILY - 11 [1080P][CHT]", "Fri, 11 Sep 2026 04:00:00"),
        ("[黒ネズミたち] SPY×FAMILY - 12 [1080P][CHT]", "Fri, 18 Sep 2026 05:00:00"),
        ("[北宇治字幕组] SPY×FAMILY - 12 [1080P][CHT]", "Fri, 18 Sep 2026 06:00:00"),
    ]
)


def no_mikan_bangumi(factory: FakeClientFactory) -> None:
    """Mikan 的每一次搜尋都回空頁：這部作品在 Mikan 上沒有番組（M5.6 票 09 的退回條件之一）。"""
    empty = (FIXTURES / "http" / "mikan" / "home-search.none.html").read_bytes()
    for term in SPY_NAMES:
        factory.rss_.pages[mikan.search_url(term)] = empty


def serve_keyword_search(factory: FakeClientFactory) -> None:
    """acg.rip 上這一部作品的字幕組（M5.6 票 09：Mikan 沒有時伺服器自己改問它）。"""
    factory.rss_.pages[acgrip.search_url(SPY_ACGRIP_TERM)] = KEYWORD_FEED


def subscribed_series(client: TestClient) -> list[tuple[str, str | None, bool]]:
    """（鍵、作品、第一批確認了沒）。"""

    async def read(session: AsyncSession) -> list[tuple[str, str | None, bool]]:
        rows = await session.scalars(select(RssSeries).order_by(RssSeries.id))
        return [(row.key, row.media_id, row.confirmed) for row in rows]

    return in_db(client, read)


class TestTorrentsOnOneCard:
    """數量閘數的是 torrent（協調者 2026-10-27）：一張卡的總數最多 13（送單一列 1 個，訂閱照番組頁
    的集數）；單獨就超過 13 的一列、集數不知道的一列，自己一張。超出的退回給模型拆下一張。

    M5.6 票 09 起訂閱只有一支工具（`rss.subscribe`）：一列的筆數是它選項裡最多的那一個。"""

    def propose(
        self,
        client: TestClient,
        script: Script,
        factory: FakeClientFactory,
        *,
        rows: int,
        episodes: int,
    ) -> dict[str, Any]:
        seen_work(client)
        bangumi(factory, {583: episodes})
        searching(factory, (3310, "间谍过家家"))
        row = {"media_id": SPY_ID, "subgroup": "Group 583"}
        script.steps = [tool("rss_subscribe", rows=[row] * rows)]
        chat(client, "Subscribe it from Mikan.")
        [proposal] = cards(client)
        return proposal

    def test_two_twelve_episode_subscriptions_do_not_share_a_card(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory, rows=2, episodes=12)

        assert len(proposal["arguments"]) == 1
        assert proposal["preview"]["torrents"] == [12]
        assert proposal["preview"]["held_back"] == 1

    def test_a_season_over_the_limit_goes_on_a_card_alone(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory, rows=1, episodes=24)

        assert proposal["preview"]["torrents"] == [24]
        assert proposal["preview"]["held_back"] == 0

    def test_an_unknown_count_goes_alone(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        """番組頁上那一組已經綁在這部作品上：沒有可選的選項，數量要送出時才知道，當成超過。"""
        seen_work(client)
        only_season_one(client)
        bangumi(factory, {583: 12})
        for term in SPY_NAMES:
            searching(factory, (3310, "SPY×FAMILY"), term=term)

        async def bound(session: AsyncSession) -> None:
            session.add(
                RssSeries(
                    key="mikan:3310:583",
                    title_raw="[Group 583] SPY×FAMILY - 01",
                    mikan_bangumi_id=3310,
                    mikan_subgroup_id=583,
                    media_id=SPY_ID,
                )
            )
            await session.commit()

        in_db(client, bound)
        script.steps = [tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}])]
        chat(client, "Subscribe it from Mikan.")
        [proposal] = cards(client)

        assert proposal["preview"]["torrents"] == [None]
        assert proposal["preview"]["held_back"] == 0


# ---------------------------------------------------------------- 訂閱的 Route（票 23b）


class TestTheRouteIsAskedOnACard:
    """多條可用 Route 就一定問（使用者，票 23b）：訂閱（票 26 起一律出卡）在作品放得進的 Route
    不只一條時，卡上照送單卡的規則選 Route。"""

    def test_with_two_routes_and_no_default_the_card_asks_for_the_route(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        tv, _ = seen_work(client)
        bangumi(factory, {583: 12})
        searching(factory, (3310, "间谍过家家"))
        script.steps = [
            tool("rss_subscribe", "s1", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}]),
            say("Done."),
        ]

        chat(client, "Subscribe it from Mikan.")

        assert feeds(client) == []
        [proposal] = cards(client)
        assert proposal["command"] == "rss.subscribe"
        assert proposal["preview"]["external_fields"] == [[]]
        [ask] = proposal["preview"]["routes"]
        assert sorted(option["id"] for option in ask["options"]) == sorted(tv_routes(client))
        assert ask["preselected"] is None
        assert [t.outcome for t in recorded(client)[-1].tools] == ["proposed"]

        other = next(route for route in tv_routes(client) if route != tv)
        # 沒選 Route 按不下去（`routes=None`：不讓測試的 `decide` 替人選）。
        assert decide(client, proposal["id"], approve=True, routes=None).status_code == 422
        season(factory, 12)
        pressed = decide(
            client, proposal["id"], approve=True, routes=[other], subgroups=["mikan:3310:583"]
        )
        response = resume(client, tool_call_id="s1")

        assert pressed.json()["status"] == "executed", pressed.text
        assert response.status_code == 200, response.text


class TestSubscribingAWorkByKeyword:
    """M5.6 票 09：Mikan 沒有番組時，伺服器自己改問 nyaa 與 acg.rip；卡片列出字幕組與來源。"""

    def propose(
        self,
        client: TestClient,
        script: Script,
        factory: FakeClientFactory,
        subgroup: str = "ANi",
    ) -> dict[str, Any]:
        tv, _ = seen_work(client)
        used_before(client, tv)
        no_mikan_bangumi(factory)
        serve_keyword_search(factory)
        script.steps = [
            tool("rss_subscribe", "k1", rows=[{"media_id": SPY_ID, "subgroup": subgroup}]),
            say("Subscribed."),
        ]
        chat(client, "Subscribe it.")
        [proposal] = cards(client)
        return proposal

    def test_nothing_is_made_before_the_card_is_confirmed(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory)

        assert proposal["command"] == "rss.subscribe"
        assert proposal["preview"]["flags"] == ["downloads"]
        assert feeds(client) == []
        assert sent(factory) == []
        assert [t.outcome for t in recorded(client)[-1].tools] == ["proposed"]

    def test_the_card_lists_every_subgroup_with_its_source_and_first_batch(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory)

        [ask] = proposal["preview"]["subgroups"]
        assert ask["required"] is True
        assert ask["preselected"] == "acgrip:ANi"
        by_name = {option["name"]: option for option in ask["options"]}
        assert {"ANi", "黒ネズミたち", "北宇治字幕组"} <= set(by_name)
        assert {option["kind"] for option in ask["options"]} == {"acgrip"}
        assert {option["term"] for option in ask["options"]} == {SPY_ACGRIP_TERM}
        assert by_name["ANi"]["titles"] == [
            title for title in by_name["ANi"]["titles"] if title.startswith("[ANi]")
        ]
        assert len(by_name["ANi"]["titles"]) == by_name["ANi"]["releases"] == 2
        # 可以改選，所以數量閘看最多的那一組。
        assert proposal["preview"]["torrents"] == [max(o["releases"] for o in ask["options"])]

    def test_confirming_binds_only_the_picked_subgroup_and_downloads_its_first_batch(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        proposal = self.propose(client, script, factory)
        mouse = next(
            option
            for option in proposal["preview"]["subgroups"][0]["options"]
            if option["name"] == "黒ネズミたち"
        )

        pressed = decide(
            client,
            proposal["id"],
            approve=True,
            subgroups=["acgrip:黒ネズミたち"],
            first_batch=["all"],
        )
        resume(client, tool_call_id="k1")

        assert pressed.json()["status"] == "executed", pressed.text
        [feed] = feeds(client)
        assert feed["url"] == acgrip.search_url(SPY_ACGRIP_TERM)
        assert feed["primed_at"] is not None
        assert subscribed_series(client) == [("title:spyfamily:黒ネズミたち", SPY_ID, True)]
        # 這一組的每一筆都送了（替身的 `.torrent` 同一個 hash，去重之後至少一筆）。
        assert sent(factory)
        items = client.get(f"/api/rss/feeds/{feed['id']}/preview").json()
        assert sorted(item["title"] for item in items) == sorted(mouse["titles"])
        [row] = outcome_of_call(script, "k1")["rows"]
        assert row["subgroup_chosen_on_card"] == "黒ネズミたち"
        # 關鍵字那一條的第一輪由人在卡上選（這一條照預設，下載列出的並追之後的）。
        assert row["first_batch_chosen_on_card"] == "all"

    def test_a_source_that_cannot_be_read_gets_no_card(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        tv, _ = seen_work(client)
        used_before(client, tv)
        no_mikan_bangumi(factory)
        script.steps = [
            tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "ANi"}]),
            say("Down."),
        ]

        chat(client, "Subscribe it.")

        assert cards(client) == []
        assert refusal(script)["refused"] == "feed_unreachable"

    def test_the_model_must_name_a_subgroup(self, client: TestClient, script: Script) -> None:
        seen_work(client)
        script.steps = [tool("rss_subscribe", rows=[{"media_id": SPY_ID}]), say("Which?")]

        chat(client, "Subscribe it.")

        assert cards(client) == []
        assert "subgroup" in json.dumps(refusal(script), ensure_ascii=False)


class TestExistingSubscriptionsAreSaid:
    """同一部作品兩份訂閱（試用機：acg.rip 的還在，又在 Mikan 訂了一份）：訂閱之前說出來，
    由人決定。"""

    def test_the_card_and_its_outcome_name_the_subscription_the_work_already_has(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        tv, _ = seen_work(client)
        used_before(client, tv)
        no_mikan_bangumi(factory)
        serve_keyword_search(factory)
        script.steps = [
            tool("rss_subscribe", "k1", rows=[{"media_id": SPY_ID, "subgroup": "ANi"}]),
            say("Done."),
        ]
        chat(client, "Subscribe it.")
        [first] = cards(client)
        decide(client, first["id"], approve=True, subgroups=["acgrip:ANi"])
        resume(client, tool_call_id="k1")
        [feed] = feeds(client)

        bangumi(factory, {583: 12})
        searching(factory, (3310, "间谍过家家"))
        script.steps = [
            tool("rss_subscribe", "m1", rows=[{"media_id": SPY_ID, "subgroup": "Group 583"}]),
            say("Done."),
        ]
        script.seen.clear()
        chat(client, "Also subscribe it from Mikan.")

        [second] = [card for card in cards(client) if card["status"] == "pending"]
        said = {"feed_id": feed["id"], "name": feed["name"], "kind": "acgrip", "subgroup": "ANi"}
        assert second["preview"]["existing"] == [[said]]
        season(factory, 12)
        decide(client, second["id"], approve=True, subgroups=["mikan:3310:583"])
        resume(client, tool_call_id="m1")
        [outcome] = outcome_of_call(script, "m1")["rows"]
        # 給模型的那一份另外說是哪一部（票 28），卡片上不畫。
        assert outcome["existing_subscriptions"] == [
            {**said, "media_id": SPY_ID, "title": "SPY x FAMILY"}
        ]

    def test_a_work_with_no_subscription_says_nothing(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        tv, _ = seen_work(client)
        used_before(client, tv)
        no_mikan_bangumi(factory)
        serve_keyword_search(factory)
        script.steps = [tool("rss_subscribe", rows=[{"media_id": SPY_ID, "subgroup": "ANi"}])]

        chat(client, "Subscribe it.")

        [proposal] = cards(client)
        assert proposal["preview"]["existing"] == []


class TestDeletingASubscription:
    """試用機上助理沒有刪訂閱的工具，只能說「留著」（票 26）：`delete_feed` 是工具，不可逆
    所以出卡。"""

    def test_it_is_a_card_and_confirming_deletes_the_feed(
        self, client: TestClient, script: Script, factory: FakeClientFactory
    ) -> None:
        tv, _ = seen_work(client)
        used_before(client, tv)
        no_mikan_bangumi(factory)
        serve_keyword_search(factory)
        script.steps = [
            tool("rss_subscribe", "k1", rows=[{"media_id": SPY_ID, "subgroup": "ANi"}]),
            say("Done."),
        ]
        chat(client, "Subscribe it.")
        [made] = cards(client)
        decide(client, made["id"], approve=True, subgroups=["acgrip:ANi"])
        resume(client, tool_call_id="k1")
        [feed] = feeds(client)

        script.steps = [
            call("rss_list_subscriptions", media_id=SPY_ID),
            tool("rss_delete_feed", "d1", rows=[{"feed_id": feed["id"]}]),
            say("Deleted."),
        ]
        script.seen.clear()
        chat(client, "Delete that acg.rip subscription.")

        gone = next(card for card in cards(client) if card["command"] == "rss.delete_feed")
        assert gone["preview"]["effect"] == "irreversible"
        assert len(feeds(client)) == 1
        pressed = decide(client, gone["id"], approve=True)
        resume(client, tool_call_id="d1")

        assert pressed.json()["status"] == "executed", pressed.text
        assert feeds(client) == []
        # 綁定留著（作品還在、RSS Series 還綁著它）。
        assert [media for _, media, _ in subscribed_series(client)] == [SPY_ID]

    def test_a_feed_id_no_tool_returned_gets_no_card(
        self, client: TestClient, script: Script
    ) -> None:
        script.steps = [tool("rss_delete_feed", rows=[{"feed_id": 41}]), say("Which one?")]

        chat(client, "Delete feed 41.")

        assert refusal(script)["refused"] == "id_not_from_results"
        assert cards(client) == []
