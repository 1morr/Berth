"""一部作品在 Mikan 上是哪一個番組。

`parser.binding.judge` 讀的是反方向（番組 → 作品）；這裡是作品 → 番組。**只有確認得了才替人決定**：
訂錯季會把舊集送進下載，收不回來。

- 名字正規化、拆掉季名之後**相等**的才是這部作品（`same_work`）。
- 名字以作品名開頭、後面還有字的（「86 -不存在的战区- 第2部分」）可能是它的另一頁，也可能是不相干的
  續作或外傳（`name_ahead`）：這裡不猜，交給人認。季名有哪些寫法不必在這裡一條條加。
- 沒說哪一季時：作品只有一季（`one_season`）、番組頁的「放送开始」落在首播日前後 `PREMIERE_WINDOW`
  內（`on_premiere`），才算對得上。
- 說了第幾季時（票 324）：`page_of_season` 拿 TMDB 的播出日與番組頁的名字、開播日、發佈日互相核對，
  剛好一頁全部對得上才回它。條件寫「什麼時候可以挑」，沒列到的一律問人；依據在 facts §20.29。

這一層沒有 IO：搜尋、讀頁與「要不要問人」在 `services.bangumi` 那一邊。
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from berth.domain import EpisodeSnapshot, MediaKind, MediaSnapshot
from berth.parser.binding import PREMIERE_WINDOW
from berth.parser.mapping import airing_runs, season_airing
from berth.parser.release import parse_release
from berth.parser.seasons import split_season
from berth.parser.title import normalize_title

#: 名字裡有沒有 CJK：排序用（搜尋的請求數有限，先搜命中率高的）。
_cjk = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]")


def names(snapshot: MediaSnapshot, *, latin_first: bool = False) -> tuple[str, ...]:
    """拿去搜站上的名字，簡體中文優先（番組名多半是它），同一個名字只留一次。

    比對的是拆掉季名之後的形式：`與妳相戀到生命盡頭 第二季` 與本名是同一次搜尋。CJK 的名字排在
    英文前面：Mikan 的番組名是中文或日文，每次搜尋都要真的打一次站上的搜尋頁（約 1.5 秒），先搜
    命中率高的那幾個。`latin_first` 把拉丁字的名字排到前面（M5.6 票 09：nyaa 的發佈名多半是原文
    或英文，關鍵字站的搜尋詞從這裡取）。
    """
    everywhere = [snapshot.title, snapshot.title_original, *snapshot.titles]
    wanted = [
        snapshot.title_zh_cn,
        *(name for name in everywhere if _cjk.search(name)),
        *(name for name in everywhere if not _cjk.search(name)),
        snapshot.title_en,
    ]
    seen: dict[str, str] = {}
    for name in wanted:
        bare = _bare(name)
        key = normalize_title(bare)
        if key and key not in seen:
            seen[key] = bare
    found = tuple(seen.values())
    if not latin_first:
        return found
    return tuple(name for name in found if not _cjk.search(name)) + tuple(
        name for name in found if _cjk.search(name)
    )


def same_work(snapshot: MediaSnapshot, title: str) -> bool:
    """番組名是不是這部作品的某個名字（拆掉季名、正規化後相等）。"""
    wanted = normalize_title(_bare(title))
    return bool(wanted) and any(wanted == normalize_title(name) for name in names(snapshot))


def name_ahead(snapshot: MediaSnapshot, title: str) -> int:
    """番組名以作品的某個名字開頭時，那個名字（正規化後）有多長；不是是 0。

    長度拿來排先後：短片名（「86」）會帶出不相干的番組，對到越長的名字越可能真的是它。名字要在字的
    邊界結束，「86」不是「860」的開頭、「K」不是「Kimi」的；`Overlord2` 這種字母接數字的算。
    """
    raw = unicodedata.normalize("NFKC", title).casefold()
    wanted = {normalize_title(name) for name in names(snapshot)}
    longest = 0
    for end in range(1, len(raw) + 1):
        if end < len(raw) and _joined(raw[end - 1], raw[end]):
            continue
        ahead = normalize_title(raw[:end])
        if ahead in wanted:
            longest = max(longest, len(ahead))
    return longest


def one_season(snapshot: MediaSnapshot) -> bool:
    """TMDB 上剛好一季（特別篇 Season 0 不算），而且中間沒有停播半年以上（那是 TMDB 把下一季併了
    進來）；電影沒有季。一季都沒列的劇集不算確認。"""
    if snapshot.kind is MediaKind.MOVIE:
        return True
    listed = sum(season.season_number > 0 for season in snapshot.seasons)
    return listed == 1 and len(airing_runs(snapshot)) <= 1


def on_premiere(snapshot: MediaSnapshot, premiere: date | None) -> bool:
    """番組的開播日對得上作品的首播日；任一邊沒有日期就是確認不了。"""
    if premiere is None or snapshot.first_air_date is None:
        return False
    return abs(premiere - snapshot.first_air_date) <= PREMIERE_WINDOW


@dataclass(frozen=True, slots=True)
class PageClue:
    """一頁番組上認得出是哪一季的幾格。"""

    id: int
    #: 番組頁自己的名字；打不開的取搜尋頁的。
    title: str
    #: 「放送开始」。
    premiere: date | None
    #: 頁上每一筆發佈的名字與日子。
    released: tuple[tuple[str, date], ...]
    readable: bool
    subgroups: bool


@dataclass(frozen=True, slots=True)
class SeasonSpan:
    """「第幾季」在 TMDB 上是哪幾集。"""

    #: TMDB 的季號：把後面幾季併成一季時，與人說的第幾季不同。
    season: int
    first: int
    last: int
    starts: date
    ends: date
    rows: tuple[EpisodeSnapshot, ...]


#: 播完的那一季，頁上在完結前後這段期間要有最後幾集（`_FINAL`）的發佈，才算到得了季末。
#: 前面留兩週：慢一點的字幕組。後面三個月：完結後才出的合集；再晚的多半是 BD，只有前半季的頁也會有。
_LAST_EPISODES = timedelta(days=14)
_WRAPPED_UP = timedelta(days=90)
#: 最後幾集：慢一點的字幕組在完結前後可能還差一兩集。
_FINAL = 3


def season_span(snapshot: MediaSnapshot, season: int) -> SeasonSpan | None:
    """使用者說的第 `season` 季在 TMDB 上是哪幾集（`mapping.season_airing`）；沒有播出日的是
    `None`。TMDB 的那一季含好幾輪時只取第一輪：後面幾輪是人說的下一季。"""
    number, rows = season_airing(snapshot, season)
    rows = next((run for run in airing_runs(snapshot) if rows and rows[0] in run), rows)
    aired = [row.air_date for row in rows if row.air_date is not None]
    if not aired:
        return None
    return SeasonSpan(
        season=number,
        first=rows[0].episode_number,
        last=rows[-1].episode_number,
        starts=min(aired),
        ends=max(aired),
        rows=rows,
    )


def airing_day(snapshot: MediaSnapshot, day: date | None) -> bool:
    """這一天落在作品哪一集播出的前後 `PREMIERE_WINDOW` 內。"""
    return any(_during(day, rows) for rows in airing_runs(snapshot))


def page_of_season(
    snapshot: MediaSnapshot, season: int, pages: Sequence[PageClue], today: date
) -> int | None:
    """使用者說了第 `season` 季時，剛好對得上的那一頁番組；有一點對不上就是 `None`，要問人。

    呼叫的一方已經確認每次搜尋都有回應、像這部作品的頁都在 `pages` 裡（票 324〈什麼時候自己挑季〉
    第 2 條）；其餘的條件都在這裡。
    """
    span = season_span(snapshot, season)
    if span is None:
        return None
    starting = [page for page in pages if _during(page.premiere, span.rows)]
    if len(starting) != 1:
        return None
    [found] = starting
    others = [page for page in pages if page.id != found.id]
    if (
        found.premiere is None
        or abs(found.premiere - span.starts) > PREMIERE_WINDOW
        # 只是以作品名開頭、後面還有別的字的（外傳）說不準。
        or not same_work(snapshot, found.title)
        or _named_season(snapshot, found.title) != season
        or not found.subgroups
        or any(_may_be(snapshot, page, season) for page in others)
        or _runs_on(snapshot, found, others, span)
    ):
        return None
    if span.ends < today and not _reaches_the_end(snapshot, found, span):
        return None
    return found.id


def _during(day: date | None, rows: Sequence[EpisodeSnapshot]) -> bool:
    return day is not None and any(
        row.air_date is not None and abs(day - row.air_date) <= PREMIERE_WINDOW for row in rows
    )


def _named_season(snapshot: MediaSnapshot, title: str) -> int | None:
    """番組名說的是這部作品的第幾季。光是作品名的是第一季；後面還有字又沒寫季號、或不是這部作品的
    說不準。"""
    exact = same_work(snapshot, title)
    if not exact and not name_ahead(snapshot, title):
        return None
    said = split_season(title)[1]
    return said if said is not None else (1 if exact else None)


def _may_be(snapshot: MediaSnapshot, page: PageClue, season: int) -> bool:
    """另一頁也可能是這一季：名字寫著它（認不出是這部作品的也算，能列進來是日期對得上）；名字說不準的，
    沒有開播日（打不開的也沒有）、或開播在 TMDB 同一季裡——一季拆成兩頁的後半多半叫「第2部分」。"""
    named = _named_season(snapshot, page.title)
    if season in (named, split_season(page.title)[1]):
        return True
    _, rows = season_airing(snapshot, season)
    return named is None and (page.premiere is None or _during(page.premiere, rows))


def _reaches_the_end(snapshot: MediaSnapshot, page: PageClue, span: SeasonSpan) -> bool:
    """播完的那一季，這一頁有最後幾集：季末前後的發佈裡有一筆的集號是最後幾集之一。只看日期的話，
    第 1 集在季末重發也算；只看集號的話，多年後的 BD 也算。集號可能從這一季的 1 數起、照 TMDB 的
    集號、或從作品第一集一路數下來。"""
    before = 0
    for run in airing_runs(snapshot):
        if span.rows[0] in run:
            break
        before += len(run)
    length = len(span.rows)
    final = {
        end - back
        for end in (length, span.last, before + length)
        for back in range(min(_FINAL, length))
    }
    return any(
        span.ends - _LAST_EPISODES <= day <= span.ends + _WRAPPED_UP and _last_of(title) in final
        for title, day in page.released
    )


def _last_of(title: str) -> int | None:
    """發佈名寫的（最後）一集；認不出是 `None`。"""
    release = parse_release(title)
    return release.episode_end or release.episode


def _runs_on(
    snapshot: MediaSnapshot, found: PageClue, others: Sequence[PageClue], span: SeasonSpan
) -> bool:
    """這一頁的發佈跨進了之後的季（一頁裝好幾季）。那一季自己有一頁時，晚到的是 BD 或補檔，不算。"""
    latest = max((day for _, day in found.released), default=None)
    return latest is not None and any(
        span.ends < min(row.air_date for row in rows if row.air_date is not None) <= latest
        and not any(_during(page.premiere, rows) for page in others)
        for rows in airing_runs(snapshot)
        if any(row.air_date is not None for row in rows)
    )


def _joined(before: str, after: str) -> bool:
    """兩個字元是同一個英文字或同一個數字的一部分。"""
    if not (before.isascii() and after.isascii()):
        return False
    return (before.isalpha() and after.isalpha()) or (before.isdigit() and after.isdigit())


def _bare(name: str) -> str:
    """拿掉季名的名字（`parser.seasons`）。"""
    return split_season(name)[0].strip()
