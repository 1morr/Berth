"""Mikan 的番組頁對得上 TMDB 的哪一季、哪一集（票 324）。

結論在 `docs/research/facts-metadata-parsing.md` §20.29。以作品訂閱要挑對那一季，而 TMDB 與 Mikan
分季的方式不同：同一季拆成兩頁、好幾季一頁都有。這裡對真站量每一頁的「放送开始」落在 TMDB 哪一季的
首播、哪一集的播出日附近。

照產品的規則找頁（`services.bangumi._search` 的名字比對、`parser.bangumi.names` 的搜尋詞），每一頁
再讀字幕組筆數最多的那一條單一 feed，取最早與最晚的發佈日：頁比 TMDB 的季粗時，開播日看不出來，
發佈日跨過幾季才看得出來。最後照票 324 提議的條件，逐季印出會自己挑哪一頁、或為什麼要問。只讀：
不建訂閱、不送下載。

讀過的回應存在 `.local/experiments/cache/mikan_season_pages/`，重跑不再打站；真的打站時每次間隔
`GAP_SECONDS`。TMDB 憑證讀 `TMDB_API_KEY`，不印。量的是 Berth 的規則，所以 import `berth`：

    uv run --env-file .env python scripts/experiments/mikan_season_pages.py [tv:<id> ...]

`--find <名字>` 只印 TMDB 搜尋結果，用來查作品 id。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from berth.adapters.http import ServiceError
from berth.adapters.rss import mikan
from berth.adapters.rss.client import HttpFeedFetcher
from berth.config import load_config
from berth.db import create_engine, create_session_factory, upgrade_to_head
from berth.domain import EpisodeSnapshot, MediaSnapshot
from berth.models import TmdbSettings
from berth.parser import bangumi
from berth.parser.binding import PREMIERE_WINDOW
from berth.parser.mapping import _runs, season_airing
from berth.parser.seasons import split_season
from berth.services.bangumi import MAX_BANGUMI_PAGES, MAX_SEARCH_TERMS
from berth.services.clients import HttpServiceClientFactory
from berth.services.media import read_snapshot
from berth.services.settings import write_settings

CACHE = Path(__file__).resolve().parents[2] / ".local/experiments/cache/mikan_season_pages"
GAP_SECONDS = 1.0

#: 作品 → 為什麼選它。
SAMPLE = {
    "tv:73223": "黑色五葉草：TMDB 分季，Mikan 一季一頁",
    "tv:209867": "葬送的芙莉蓮：TMDB 把兩季併成一季",
    "tv:100565": "86：split-cour，TMDB 一季、Mikan 兩頁",
    "tv:120089": "間諜家家酒：split-cour，再加後面幾季",
    "tv:94664": "無職轉生：每一季都是 split-cour",
    "tv:65942": "Re:Zero：TMDB 只有一季、播了四季",
    "tv:30984": "死神：千年血戰篇四輪在 TMDB 同一季",
    "tv:95479": "咒術迴戰：TMDB 併季",
    "tv:37854": "海賊王：Mikan 一頁、TMDB 二十幾季",
    "tv:285574": "與妳相戀到生命盡頭：一季一頁",
    "tv:262929": "末世旅館：一季一頁",
    "tv:270602": "前橋魔女：一季一頁",
}


class CachedFetcher:
    """讀過的頁從磁碟拿；真的打站時留間隔。404 也記下來，重跑不再問。"""

    def __init__(self) -> None:
        self._live = HttpFeedFetcher()
        self.requests = 0
        CACHE.mkdir(parents=True, exist_ok=True)

    async def fetch(self, url: str) -> bytes | None:
        path = CACHE / hashlib.sha1(url.encode()).hexdigest()
        gone = path.with_suffix(".error")
        if path.exists():
            return path.read_bytes()
        if gone.exists():
            return None
        await asyncio.sleep(GAP_SECONDS)
        self.requests += 1
        try:
            content = await self._live.fetch(url)
        except ServiceError as exc:
            if "404" in str(exc):
                gone.write_text(str(exc))
            print(f"   unreadable: {url}: {exc}")
            return None
        path.write_bytes(content)
        return content

    async def aclose(self) -> None:
        await self._live.aclose()


async def main(arguments: list[str]) -> int:
    key = os.environ.get("TMDB_API_KEY", "")
    if not key:
        print("set TMDB_API_KEY to a TMDB v3 key or v4 token", file=sys.stderr)
        return 2
    factory = HttpServiceClientFactory()
    if arguments[:1] == ["--find"]:
        client = factory.tmdb(key)
        try:
            for name in arguments[1:]:
                for hit in (await client.search(name, language="zh-TW"))[:4]:
                    print(name, "->", hit)
        finally:
            await client.aclose()
        return 0
    fetcher = CachedFetcher()
    with tempfile.TemporaryDirectory() as root:
        config = load_config({"CONFIG_ROOT": f"{root}/config"})
        config.config_root.mkdir(parents=True)
        engine = create_engine(config)
        await upgrade_to_head(engine)
        try:
            async with create_session_factory(engine)() as session:
                await write_settings(session, TmdbSettings(api_key=key))
                for media_id in arguments or SAMPLE:
                    saved = CACHE / f"{media_id.replace(':', '-')}.json"
                    if saved.exists():
                        shot = MediaSnapshot.model_validate_json(saved.read_bytes())
                    else:
                        found = await read_snapshot(session, factory, media_id)
                        if found is None:
                            print(f"\n== {media_id}: TMDB could not be read")
                            continue
                        shot = found
                        saved.write_text(json.dumps(shot.model_dump(mode="json")))
                    await measure(fetcher, media_id, shot)
        finally:
            await fetcher.aclose()
            await engine.dispose()
    print(f"\nlive Mikan requests: {fetcher.requests}")
    return 0


async def measure(fetcher: CachedFetcher, media_id: str, shot: MediaSnapshot) -> None:
    print(f"\n== {media_id} {shot.title} / {shot.title_zh_cn}  ({SAMPLE.get(media_id, '')})")
    for row in shot.seasons:
        last = max((one.air_date for one in row.episodes if one.air_date), default=None)
        print(f"   TMDB S{row.season_number} {row.air_date}..{last} ({row.length}) {row.name}")
    runs = [
        f"#{run.number}=S{run.season.season_number}E{run.rows[0].episode_number}"
        f"-{run.rows[-1].episode_number} {run.rows[0].air_date}"
        for run in _runs(shot)
        if run.rows
    ]
    print(f"   runs: {', '.join(runs)}")
    found: dict[int, str] = {}
    strangers: dict[int, str] = {}
    for term in bangumi.names(shot)[:MAX_SEARCH_TERMS]:
        answer = await fetcher.fetch(mikan.search_url(term))
        hits = mikan.search_page(answer.decode("utf-8", "replace")) if answer is not None else ()
        near = [h for h in hits if bangumi.same_work(shot, h.title)]
        near += [h for h in hits if h not in near and bangumi.name_ahead(shot, h.title)]
        print(f"   search {term!r}: {len(hits)} hits, {len(near)} of this work")
        found.update({hit.id: hit.title for hit in near})
        strangers.update({hit.id: hit.title for hit in hits if hit not in near})
    ranked = sorted(
        found.items(),
        key=lambda hit: (bangumi.same_work(shot, hit[1]), bangumi.name_ahead(shot, hit[1])),
        reverse=True,
    )
    pages: list[Page] = []
    for bangumi_id, title in ranked[:MAX_BANGUMI_PAGES]:
        pages.append(await _page(fetcher, shot, bangumi_id, title))
    for bangumi_id, title in ranked[MAX_BANGUMI_PAGES:]:
        print(f"   not read: {bangumi_id} {title}")
    # 名字認不出、日期卻落在這部作品播出期間的（季名寫成「Ⅱ」、插在名字中間）。
    for bangumi_id, title in [*strangers.items()][: MAX_BANGUMI_PAGES - len(pages)]:
        print("   name not recognised:")
        page = await _page(fetcher, shot, bangumi_id, title)
        every = [one for row in shot.seasons if row.season_number > 0 for one in row.episodes]
        if page.premiere is not None and _covers(page.premiere, every):
            pages.append(page)
    _verdicts(shot, pages, complete=len(ranked) <= MAX_BANGUMI_PAGES)


@dataclass(frozen=True)
class Page:
    title: str
    #: 名字拆掉季名後相等；假的是「作品名後面還有字」或認不出。
    equal: bool
    premiere: date | None
    #: 頁上最近一次發佈。
    updated: date | None

    @property
    def season(self) -> int | None:
        """名字說的季；光是作品名的當第 1 季，後面還有字又沒寫季的說不準。"""
        said = split_season(self.title)[1]
        return said if said is not None else (1 if self.equal else None)


def _covers(premiere: date, rows: Sequence[EpisodeSnapshot]) -> bool:
    return any(
        row.air_date is not None and abs(premiere - row.air_date) <= PREMIERE_WINDOW for row in rows
    )


def _verdicts(shot: MediaSnapshot, pages: list[Page], *, complete: bool) -> None:
    """照票 324 的條件，使用者要第 N 季時會自己挑哪一頁、或為什麼問。"""
    runs = _runs(shot)
    named = max((page.season or 0 for page in pages), default=0)
    last = max([row.season_number for row in shot.seasons if row.air_date] + [named, 1])
    for season in range(1, min(last, 6) + 1):
        _, rows = season_airing(shot, season)
        starts = [row.air_date for row in rows if row.air_date is not None]
        if not starts:
            print(f"   season {season}: ASK (TMDB has no dates for it)")
            continue
        begin, end = min(starts), max(starts)
        later = [
            run.rows[0].air_date
            for run in runs
            if run.rows
            and run.rows[0].air_date is not None
            and run.rows[0].air_date > end
            # 下一季有自己的一頁時，這一頁晚到的發佈是 BD 或補檔，不是下一季。
            and not any(p.premiere is not None and _covers(p.premiere, run.rows) for p in pages)
        ]
        covering = [p for p in pages if p.premiere is not None and _covers(p.premiere, rows)]
        why: list[str] = []
        if not complete:
            why.append("some pages were not read")
        if any(p.premiere is None and p.season in (None, season) for p in pages):
            why.append("a page that may be it cannot be opened")
        if len(covering) != 1:
            why.append(f"{len(covering)} pages start inside it")
        if any(p.season == season and p not in covering for p in pages):
            why.append("another page is named after it")
        for page in covering[:1]:
            assert page.premiere is not None
            if abs(page.premiere - begin) > PREMIERE_WINDOW:
                why.append("the page does not start with it")
            if page.season != season:
                why.append(f"the page is named season {page.season}")
            if later and page.updated is not None and page.updated >= min(later):
                why.append("the page goes on into the next season")
        print(
            f"   season {season}: "
            + (f"ASK ({'; '.join(why)})" if why else f"PICK {covering[0].title}")
        )


async def _page(fetcher: CachedFetcher, shot: MediaSnapshot, bangumi_id: int, title: str) -> Page:
    content = await fetcher.fetch(mikan.bangumi_url(bangumi_id))
    if content is None:
        print(f"   page {bangumi_id} {title}: UNREADABLE")
        return Page(title, bangumi.same_work(shot, title), None, None)
    page = content.decode("utf-8", "replace")
    about = mikan.bangumi_page(page)
    groups = mikan.subgroups(page)
    equal = "equal" if bangumi.same_work(shot, title) else "ahead"
    said = split_season(about.title)[1]
    print(
        f"   page {bangumi_id} {about.title} [{equal}, says season {said}] "
        f"premiere {about.premiere}, {len(groups)} subgroups"
    )
    print(f"      season starts within window: {_near_seasons(shot, about.premiere)}")
    print(f"      nearest episode: {_near_episode(shot, about.premiere)}")
    if groups:
        most = max(groups, key=lambda group: group.releases)
        feed = await fetcher.fetch(mikan.bangumi_feed_url(bangumi_id, most.id))
        dates = (
            sorted(
                item.published_at.date()
                for item in mikan.parse_single_feed(feed).items
                if item.published_at is not None
            )
            if feed is not None
            else []
        )
        if dates:
            print(f"      feed of {most.name}: {len(dates)} releases {dates[0]}..{dates[-1]}")
    newest = max((group.updated for group in groups if group.updated), default=None)
    print(f"      newest release on the page: {newest}")
    return Page(about.title, bangumi.same_work(shot, title), about.premiere, newest)


def _near_seasons(shot: MediaSnapshot, premiere: date | None) -> str:
    near = [
        f"S{row.season_number} ({(premiere - row.air_date).days:+d}d)"
        for row in shot.seasons
        if premiere is not None
        and row.air_date is not None
        and abs(premiere - row.air_date) <= PREMIERE_WINDOW
    ]
    return ", ".join(near) or "none"


def _near_episode(shot: MediaSnapshot, premiere: date | None) -> str:
    if premiere is None:
        return "no premiere"
    dated = [
        (abs(premiere - one.air_date), row.season_number, one.episode_number, one.air_date)
        for row in shot.seasons
        for one in row.episodes
        if one.air_date is not None and row.season_number > 0
    ]
    if not dated:
        return "no episode dates"
    _, season, episode, aired = min(dated)
    return f"S{season}E{episode} {aired} ({(premiere - aired).days:+d}d)"


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
