"""實際送進 qBittorrent 的，對卡片說的（票 324）：把訂閱的每一種組合走一次。

入口 3 × 來源與選擇 4 × 別的 Feed 等著的 3 × qBittorrent 2 × 中斷 3 = 216 種，每一種比三樣：替身
qBittorrent 收到哪幾集、照規則該送哪幾集（`expected`，手寫的表，不問產品）、結果說送了幾個。只有
中斷過的沒有結果可比；作品頁的關鍵字訂閱回的是 Feed，也沒有筆數。

0.5.2 的四輪審查裡，同一類錯一再出現，是因為每次只補了被指出的那一種組合。
"""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from email.utils import format_datetime
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple

import anyio
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from berth.adapters.http import ServiceUnavailableError
from berth.adapters.rss import mikan, nyaa
from berth.adapters.torrent import TorrentSource
from berth.api.rss import SearchSubscriptionIn
from berth.db.engine import create_session_factory
from berth.domain import Actor, FeedKind, PrimeMode, ProposalStatus, Role
from berth.models import User
from berth.models.types import utcnow
from berth.services import jobs, proposals, subscriptions
from berth.services import rss as rss_service
from berth.services.proposals import SubgroupAsk, SubgroupOption
from tests.integration.factories import FakeClientFactory
from tests.integration.test_executor import Loops
from tests.integration.test_rss import KIMI_ID, harbour
from tests.integration.test_rss_subscribe_work import page

pytestmark = pytest.mark.asyncio


class Door(StrEnum):
    CARD = "card"
    COMMAND = "command"
    TITLE_PAGE = "title-page"


class Choice(StrEnum):
    MIKAN = "mikan"
    UNSAID = "keyword-unsaid"
    LATER = "keyword-later"
    ALL = "keyword-all"


class Held(StrEnum):
    """同一組字幕在另一條選過「全部」的 Feed 裡等著綁定。"""

    NONE = "nothing-held"
    OLD = "old-held"
    FRESH = "fresh-held"


class Cut(StrEnum):
    NONE = "uncut"
    BEFORE_READING = "cut-before-reading"
    BEFORE_SENDING = "cut-before-sending"


#: 站上列出的：第 11 集是舊的，第 12 集兩小時前才發。另一條 Feed 等著的不在這份清單上。
LISTED = {11: timedelta(days=30), 12: timedelta(hours=2)}
HELD: dict[Held, dict[int, timedelta]] = {
    Held.NONE: {},
    Held.OLD: {3: timedelta(days=60)},
    Held.FRESH: {13: timedelta(hours=1)},
}


def expected(door: Door, choice: Choice, held: Held) -> set[int]:
    """照票上的規則該送的那幾集。"""
    everything = {11, 12} | set(HELD[held])
    only_new = {13} if held is Held.FRESH else set()
    match choice:
        case Choice.MIKAN | Choice.ALL:
            return everything
        case Choice.LATER:
            return only_new
        case Choice.UNSAID:
            # 作品頁的搜尋詞是人打的、清單就在眼前，沒說就是下載這些；其餘沒說就只追之後的。
            return everything if door is Door.TITLE_PAGE else only_new


GROUP = "ANi"
TERM = "Clover"
SEARCH = nyaa.search_url(TERM)
SEASON = mikan.bangumi_feed_url(4009, 583)
WIDE_NYAA = "https://nyaa.si/?page=rss&q=ANi&c=1_2&f=0"
WIDE_MIKAN = "https://mikanani.me/RSS/MyBangumi?token=matrix"


def torrent_of(number: int) -> str:
    return hashlib.sha1(f"episode {number}".encode()).hexdigest()


EPISODE_OF = {torrent_of(one): one for one in range(1, 30)}


def feed_of(releases: dict[int, timedelta], base: datetime, *, on_mikan: bool) -> bytes:
    items = []
    for number, ago in sorted(releases.items(), reverse=True):
        title = f"<title>[{GROUP}] Clover - {number:02d} [1080P]</title>"
        moment = base - ago
        info_hash = torrent_of(number)
        if on_mikan:
            local = moment.astimezone(mikan.MIKAN_TZ)
            items.append(
                f"<item>{title}<link>https://mikanani.me/Home/Episode/{info_hash}</link>"
                f'<torrent xmlns="https://mikanani.me/0.1/">'
                f"<pubDate>{local:%Y-%m-%dT%H:%M:%S}</pubDate></torrent>"
                f'<enclosure type="application/x-bittorrent" length="1"'
                f' url="https://mikanani.me/Download/1/{info_hash}.torrent" /></item>'
            )
        else:
            items.append(
                f"<item>{title}<link>https://nyaa.si/download/{info_hash}.torrent</link>"
                f"<guid>https://nyaa.si/view/{number}</guid>"
                f"<pubDate>{format_datetime(moment)}</pubDate></item>"
            )
    return (
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        f"<title>feed</title>{''.join(items)}</channel></rss>"
    ).encode()


class Said(NamedTuple):
    """結果說的：送進幾個、幾個沒有確認收下、其中幾個是別的 Feed 的。"""

    submitted: int
    unsent: int
    elsewhere: int


class Harbour(NamedTuple):
    factory: FakeClientFactory
    loops: Loops
    route_id: int
    user: User
    base: datetime

    def received(self) -> set[int]:
        added = [one.magnet.rsplit(":", 1)[-1] for one in self.factory.qbittorrent_.added]
        assert len(added) == len(set(added)), "the same torrent was sent twice"
        return {EPISODE_OF[one] for one in added}


async def arrange(
    session: AsyncSession, roots: dict[str, Path], choice: Choice, held: Held
) -> Harbour:
    _, route, factory = await harbour(session, roots)
    user = User(jellyfin_user_id="jf-admin", name="admin", role=Role.ADMIN)
    session.add(user)
    await session.commit()
    base = utcnow()

    async def fetch(url: str) -> TorrentSource:
        info_hash = url.rsplit("/", 1)[-1].removesuffix(".torrent")
        return TorrentSource(info_hash=info_hash, magnet=f"magnet:?xt=urn:btih:{info_hash}")

    factory.torrent_.fetch = fetch  # type: ignore[method-assign]  # 每一集是另一個 torrent
    on_mikan = choice is Choice.MIKAN
    for info_hash in EPISODE_OF:
        factory.rss_.pages[f"https://mikanani.me/Home/Episode/{info_hash}"] = (
            b'<a href="/RSS/Bangumi?bangumiId=4009&subgroupid=583" class="mikan-rss">'
        )
    if HELD[held]:
        wide = WIDE_MIKAN if on_mikan else WIDE_NYAA
        factory.rss_.pages[wide] = feed_of(HELD[held], base, on_mikan=on_mikan)
        feed = await rss_service.add_feed(session, url=wide, tv_route_id=route.id)
        before = base - timedelta(minutes=5)
        await rss_service.poll_feed(session, factory, feed.id, now=before)
        if not on_mikan:
            await rss_service.prime_feed(session, factory, feed.id, mode=PrimeMode.ALL, now=before)
    # 番組頁到這裡才有：先有的話上面那一輪會自己把聚合 Feed 的那個 RSS Series 綁好。
    factory.rss_.pages[mikan.bangumi_url(4009)] = page("Clover", "7/7/2026", ((583, GROUP),))
    factory.rss_.pages[SEARCH] = feed_of(LISTED, base, on_mikan=False)
    factory.rss_.pages[SEASON] = feed_of(LISTED, base, on_mikan=True)
    done = Harbour(factory, Loops(factory), route.id, user, base)
    assert done.received() == set()
    return done


async def by_card(session: AsyncSession, sea: Harbour, choice: Choice) -> Said:
    on_mikan = choice is Choice.MIKAN
    arguments: dict[str, object] = (
        {"kind": "mikan", "bangumi_id": 4009, "season": 1}
        if on_mikan
        else {"kind": "nyaa", "term": TERM, "season": None}
    )
    option = SubgroupOption(
        key="picked",
        name=GROUP,
        releases=len(LISTED),
        updated=None,
        latest="",
        titles=(),
        arguments={**arguments, "subgroup": GROUP},
        kind=FeedKind.MIKAN if on_mikan else FeedKind.NYAA,
    )
    card = await proposals.propose(
        session,
        sea.loops.hub,
        "rss.subscribe",
        [{"media_id": KIMI_ID, "subgroup": GROUP, "route_id": sea.route_id}],
        actor=Actor.ai(sea.user.id, sea.user.role),
        subgroups=[SubgroupAsk(options=(option,), preselected="picked", required=True)],
    )
    view = await proposals.decide(
        session,
        sea.loops.executor,
        card.id,
        approve=True,
        subgroups=["picked"],
        first_batch=[{Choice.LATER: PrimeMode.LATER, Choice.ALL: PrimeMode.ALL}.get(choice)],
        user_id=sea.user.id,
        role=sea.user.role,
    )
    assert view.status is ProposalStatus.EXECUTED, view.results
    assert view.results is not None
    # 卡片照存下的 JSON 說話（`ConfirmCard` 的 `settledOf`），所以也從那裡讀。
    told = view.results[0].result
    submitted = told["series"]["submitted"] if on_mikan else told["submitted"]
    return Said(submitted, told["unsent"], told.get("elsewhere", 0))


async def by_command(session: AsyncSession, sea: Harbour, choice: Choice) -> Said:
    given: dict[str, object] = (
        {"bangumi_id": 4009} if choice is Choice.MIKAN else {"kind": FeedKind.NYAA, "term": TERM}
    )
    if choice in (Choice.LATER, Choice.ALL):
        given["first_batch"] = PrimeMode.LATER if choice is Choice.LATER else PrimeMode.ALL
    done = await subscriptions.subscribe(
        session,
        sea.factory,
        media_id=KIMI_ID,
        subgroup=GROUP,
        route_id=sea.route_id,
        user_id=sea.user.id,
        actor=str(sea.user.id),
        **given,  # type: ignore[arg-type]  # 照選擇組出來的幾格
    )
    if isinstance(done, subscriptions.Subscription):
        return Said(done.series.submitted, done.unsent, 0)
    return Said(done.submitted, done.unsent, done.elsewhere)


async def by_title_page(session: AsyncSession, sea: Harbour, choice: Choice) -> Said | None:
    """作品頁的兩支 API 各叫一支命令；沒說第一輪時用 API 的預設。"""
    if choice is Choice.MIKAN:
        done = await subscriptions.subscribe_mikan(
            session,
            sea.factory,
            bangumi_id=4009,
            subgroup_id=583,
            media_id=KIMI_ID,
            route_id=sea.route_id,
            user_id=sea.user.id,
            actor=str(sea.user.id),
        )
        return Said(done.series.submitted, done.unsent, 0)
    said = {Choice.LATER: {"first_batch": "later"}, Choice.ALL: {"first_batch": "all"}}
    body = SearchSubscriptionIn.model_validate(
        {
            "media": KIMI_ID,
            "route": sea.route_id,
            "kind": "nyaa",
            "term": TERM,
            "subgroup": GROUP,
            **said.get(choice, {}),
        }
    )
    await subscriptions.subscribe_search(
        session,
        sea.factory,
        kind=body.kind,
        term=body.term,
        media_id=body.media,
        route_id=body.route,
        subgroup=body.subgroup,
        user_id=sea.user.id,
        first_batch=body.first_batch,
    )
    return None


DOORS: dict[Door, Callable[[AsyncSession, Harbour, Choice], Awaitable[Said | None]]] = {
    Door.CARD: by_card,
    Door.COMMAND: by_command,
    Door.TITLE_PAGE: by_title_page,
}


async def cut_off(engine: AsyncEngine, sea: Harbour, door: Door, choice: Choice, cut: Cut) -> None:
    """按下去之後行程就沒了：停在讀站的那一刻，或第一個 torrent 要送出的那一刻。"""
    reached = anyio.Event()
    fetcher, torrents = sea.factory.rss_.fetch, sea.factory.torrent_.fetch
    target = SEASON if choice is Choice.MIKAN else SEARCH

    async def reading(url: str) -> bytes:
        if url == target:
            reached.set()
            await anyio.sleep_forever()
        return await fetcher(url)

    async def sending(url: str) -> TorrentSource:
        reached.set()
        await anyio.sleep_forever()
        raise AssertionError("unreachable")

    if cut is Cut.BEFORE_READING:
        sea.factory.rss_.fetch = reading  # type: ignore[method-assign]  # 停在這裡
    else:
        sea.factory.torrent_.fetch = sending  # type: ignore[method-assign]  # 停在這裡

    async def doomed() -> None:
        async with create_session_factory(engine)() as session:
            await DOORS[door](session, sea, choice)
        # 沒有東西要送時走不到送出那一刻：那就是做完了。
        reached.set()

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(doomed)
        with anyio.fail_after(20):
            await reached.wait()
        tasks.cancel_scope.cancel()
    sea.factory.rss_.fetch = fetcher  # type: ignore[method-assign]
    sea.factory.torrent_.fetch = torrents  # type: ignore[method-assign]


@pytest.mark.parametrize("cut", Cut)
@pytest.mark.parametrize("down", [False, True], ids=["qbittorrent-up", "qbittorrent-down"])
@pytest.mark.parametrize("held", Held)
@pytest.mark.parametrize("choice", Choice)
@pytest.mark.parametrize("door", Door)
async def test_what_is_sent_is_what_was_agreed_and_said(
    session: AsyncSession,
    engine: AsyncEngine,
    roots: dict[str, Path],
    door: Door,
    choice: Choice,
    held: Held,
    down: bool,
    cut: Cut,
) -> None:
    sea = await arrange(session, roots, choice, held)
    agreed = expected(door, choice, held)
    if down:
        sea.factory.qbittorrent_.add_error = ServiceUnavailableError("connection refused")

    if cut is Cut.NONE:
        said = await DOORS[door](session, sea, choice)
        assert sea.received() == (set() if down else agreed)
        if said is not None:
            others = agreed - set(LISTED) if choice is not Choice.MIKAN else set()
            assert said == (Said(0, len(agreed), 0) if down else Said(len(agreed), 0, len(others)))
    else:
        await cut_off(engine, sea, door, choice, cut)
        assert sea.received() == set()
        if choice is Choice.MIKAN and cut is Cut.BEFORE_READING:
            # Mikan 讀完整季才寫下第一列：中斷了什麼都沒留下，再訂一次就好。
            await DOORS[door](session, sea, choice)

    # 之後的背景輪詢與自動重送：不多送，也不漏。
    session.expire_all()
    await rss_service.poll_due(session, sea.factory, now=sea.base + timedelta(hours=1))
    assert sea.received() == (set() if down else agreed)
    if down:
        sea.factory.qbittorrent_.add_error = None
        await jobs.retry_due(session, sea.factory, now=sea.base + timedelta(days=3))
        assert sea.received() == agreed
