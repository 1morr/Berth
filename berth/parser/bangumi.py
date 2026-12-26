"""一部作品在 Mikan 上是哪一個番組。

`parser.binding.judge` 讀的是反方向（番組 → 作品）；這裡是作品 → 番組。**只有確認得了才替人決定**：
訂錯季會把舊集送進下載，收不回來。

- 名字正規化、拆掉季名之後**相等**的才是這部作品（`same_work`）。
- 名字以作品名開頭、後面還有字的（「86 -不存在的战区- 第2部分」）可能是它的另一頁，也可能是不相干的
  續作或外傳（`name_ahead`）：這裡不猜，交給人認。季名有哪些寫法不必在這裡一條條加。
- 作品只有一季（`one_season`）、番組頁的「放送开始」落在首播日前後 `PREMIERE_WINDOW` 內
  （`on_premiere`），才算對得上。

這一層沒有 IO：搜尋、讀頁與「要不要問人」在 `services.bangumi` 那一邊。
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from berth.domain import MediaKind, MediaSnapshot
from berth.parser.binding import PREMIERE_WINDOW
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
    """TMDB 上剛好一季（特別篇 Season 0 不算）；電影沒有季。一季都沒列的劇集不算確認。"""
    if snapshot.kind is MediaKind.MOVIE:
        return True
    return sum(season.season_number > 0 for season in snapshot.seasons) == 1


def on_premiere(snapshot: MediaSnapshot, premiere: date | None) -> bool:
    """番組的開播日對得上作品的首播日；任一邊沒有日期就是確認不了。"""
    if premiere is None or snapshot.first_air_date is None:
        return False
    return abs(premiere - snapshot.first_air_date) <= PREMIERE_WINDOW


def _joined(before: str, after: str) -> bool:
    """兩個字元是同一個英文字或同一個數字的一部分。"""
    if not (before.isascii() and after.isascii()):
        return False
    return (before.isalpha() and after.isalpha()) or (before.isdigit() and after.isdigit())


def _bare(name: str) -> str:
    """拿掉季名的名字（`parser.seasons`）。"""
    return split_season(name)[0].strip()
