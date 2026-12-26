"""Mikan 的番組頁對得上 TMDB 的哪一季、哪一集（票 324）。

結論在 `docs/research/facts-metadata-parsing.md` §20.29。以作品訂閱要挑對那一季，而 TMDB 與 Mikan
分季的方式不同：同一季拆成兩頁、好幾季一頁都有。這裡對真站量每一頁的「放送开始」落在 TMDB 哪一季的
首播、哪一集的播出日附近。

照產品的規則找頁（`services.bangumi._search` 的名字比對、`parser.bangumi.names` 的搜尋詞），每一頁
再讀字幕組筆數最多的那一條單一 feed，取最早與最晚的發佈日：頁比 TMDB 的季粗時，開播日看不出來，
發佈日跨過幾季才看得出來。最後逐季印出使用者說第 N 季時產品會自己挑哪一頁、或要問
（`parser.bangumi.page_of_season`）。只讀：不建訂閱、不送下載。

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
from datetime import UTC, date, datetime
from pathlib import Path

from berth.adapters.http import ServiceError
from berth.adapters.rss import mikan
from berth.adapters.rss.client import HttpFeedFetcher
from berth.config import load_config
from berth.db import create_engine, create_session_factory, upgrade_to_head
from berth.domain import MediaSnapshot
from berth.models import TmdbSettings
from berth.parser import bangumi
from berth.parser.binding import PREMIERE_WINDOW
from berth.parser.mapping import _runs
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
    pages: list[bangumi.PageClue] = []
    for bangumi_id, title in ranked[:MAX_BANGUMI_PAGES]:
        pages.append(await _page(fetcher, shot, bangumi_id, title))
    for bangumi_id, title in ranked[MAX_BANGUMI_PAGES:]:
        print(f"   not read: {bangumi_id} {title}")
    # 名字認不出、日期卻落在這部作品播出期間的（季名寫成「Ⅱ」、插在名字中間）。
    for bangumi_id, title in [*strangers.items()][: MAX_BANGUMI_PAGES - len(pages)]:
        print("   name not recognised:")
        page = await _page(fetcher, shot, bangumi_id, title)
        if bangumi.airing_day(shot, page.premiere):
            pages.append(page)
    _verdicts(shot, pages, complete=len(ranked) <= MAX_BANGUMI_PAGES)


def _verdicts(shot: MediaSnapshot, pages: list[bangumi.PageClue], *, complete: bool) -> None:
    """使用者說第 N 季時，產品（`parser.bangumi.page_of_season`）會自己挑哪一頁，或要問。"""
    named = max((split_season(page.title)[1] or 0 for page in pages), default=0)
    last = max([row.season_number for row in shot.seasons if row.air_date] + [named, 1])
    for season in range(1, min(last, 6) + 1):
        found = (
            bangumi.page_of_season(shot, season, pages, datetime.now(UTC).date())
            if complete
            else None
        )
        title = next((page.title for page in pages if page.id == found), None)
        print(f"   season {season}: " + (f"PICK {title}" if title else "ASK"))


async def _page(
    fetcher: CachedFetcher, shot: MediaSnapshot, bangumi_id: int, title: str
) -> bangumi.PageClue:
    content = await fetcher.fetch(mikan.bangumi_url(bangumi_id))
    if content is None:
        print(f"   page {bangumi_id} {title}: UNREADABLE")
        return bangumi.PageClue(
            id=bangumi_id, title=title, premiere=None, released=(), readable=False, subgroups=False
        )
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
    newest = max((day for _, day in about.released), default=None)
    print(f"      newest release on the page: {newest}")
    return bangumi.PageClue(
        id=bangumi_id,
        title=about.title,
        premiere=about.premiere,
        released=about.released,
        readable=True,
        subgroups=bool(groups),
    )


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
