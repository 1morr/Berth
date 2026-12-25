"""一部作品在 Mikan 上是哪一個番組：名字像不像、只有一季嗎、開播日對不對得上。

這一層沒有 IO；要不要問人在 `services.bangumi`（`tests/integration/test_subscribe_season.py`）。
"""

from __future__ import annotations

from datetime import date

import pytest

from berth.domain import MediaKind, MediaSnapshot, SeasonSnapshot
from berth.parser.bangumi import name_ahead, names, on_premiere, one_season, same_work


def work(
    *,
    title: str = "與妳相戀到生命盡頭",
    title_en: str = "Kimi ga Shinu made Koi wo Shitai",
    title_original: str = "君が死ぬまで恋をしたい",
    title_zh_cn: str = "",
    #: TMDB 的 `titles` 帶著各語言翻譯（plan §4.3）：番組名是簡體，繁中名對不上，這是真的那一條。
    titles: tuple[str, ...] = ("与你相恋到生命尽头",),
    first_air_date: date | None = date(2026, 7, 7),
) -> MediaSnapshot:
    return MediaSnapshot(
        tmdb_id=1,
        kind=MediaKind.TV,
        title=title,
        title_en=title_en,
        title_original=title_original,
        title_zh_cn=title_zh_cn,
        titles=titles,
        year=first_air_date.year if first_air_date else None,
        first_air_date=first_air_date,
    )


class TestNames:
    def test_every_name_is_searched_once(self) -> None:
        """中文、原名、羅馬拼音、英文名都搜（brief §20.12 實測四種寫法都回同樣的番組）。"""
        found = names(work(titles=("Kimi ga Shinu made Koi wo Shitai", "与你相恋到生命尽头")))

        assert set(found) == {
            "與妳相戀到生命盡頭",
            "君が死ぬまで恋をしたい",
            "Kimi ga Shinu made Koi wo Shitai",
            "与你相恋到生命尽头",
        }

    def test_the_simplified_name_goes_first(self) -> None:
        """Mikan 的番組名多半是簡體中文，先搜它省一次請求。"""
        found = names(work(title_zh_cn="与你相恋到生命尽头"))

        assert found[0] == "与你相恋到生命尽头"

    def test_cjk_names_are_searched_before_english_ones(self) -> None:
        """每次搜尋真的打一次 Mikan，先搜命中率高的（番組名是中文或日文）。"""
        found = names(work(titles=("Kimi ga Shinu made Koi wo Shitai", "与你相恋到生命尽头")))

        assert found.index("与你相恋到生命尽头") < found.index("Kimi ga Shinu made Koi wo Shitai")
        assert found.index("君が死ぬまで恋をしたい") < found.index(
            "Kimi ga Shinu made Koi wo Shitai"
        )

    def test_a_season_name_does_not_make_a_second_search(self) -> None:
        found = names(work(titles=("與妳相戀到生命盡頭 第二季", "與妳相戀到生命盡頭")))

        assert found.count("與妳相戀到生命盡頭") == 1

    def test_latin_names_can_go_first(self) -> None:
        """M5.6 票 09：關鍵字站退回時 nyaa 先試原文與英文（發佈名多半是那兩種寫法）。"""
        found = names(
            work(titles=("Kimi ga Shinu made Koi wo Shitai", "与你相恋到生命尽头")),
            latin_first=True,
        )

        assert found[0] == "Kimi ga Shinu made Koi wo Shitai"
        assert set(found) == set(names(work(titles=("与你相恋到生命尽头",)))) | {
            "君が死ぬまで恋をしたい",
            "Kimi ga Shinu made Koi wo Shitai",
        }


class TestSameWork:
    @pytest.mark.parametrize(
        "title",
        [
            "與妳相戀到生命盡頭",
            "与你相恋到生命尽头",
            "君が死ぬまで恋をしたい",
            "Kimi ga Shinu made Koi wo Shitai",
            # 番組名寫了季名，作品名沒有（M4 票 14）。
            "與妳相戀到生命盡頭 第二季",
            "Kimi ga Shinu made Koi wo Shitai 2nd Season",
            # 全形與大小寫不算差別。
            "ＫＩＭＩ ＧＡ ＳＨＩＮＵ ＭＡＤＥ ＫＯＩ ＷＯ ＳＨＩＴＡＩ",
        ],
    )
    def test_the_same_title_in_any_writing(self, title: str) -> None:
        assert same_work(work(), title)

    @pytest.mark.parametrize(
        "title",
        [
            "與妳相戀到生命盡頭 特別篇",  # 名字包住不算相等（續作名常常包住前作名）
            "別的動畫",
            "",
        ],
    )
    def test_a_title_that_only_looks_like_it(self, title: str) -> None:
        assert not same_work(work(), title)


class TestNameAhead:
    """名字以作品名開頭、後面還有字：可能是它的另一頁。"""

    def test_the_longest_name_it_starts_with_counts(self) -> None:
        eighty_six = work(title="86－不存在的戰區－", titles=("86-不存在的战区-", "86"))

        assert name_ahead(eighty_six, "86 -不存在的战区- 第2部分") == len("86不存在的战区")
        assert name_ahead(eighty_six, "86 号房") == len("86")

    @pytest.mark.parametrize(
        ("name", "title", "found"),
        [
            ("86", "860 万年后", False),
            ("K", "Kimi no Na wa", False),
            ("K", "K RETURN OF KINGS", True),
            ("Overlord", "Overlord2", True),
            ("與妳相戀到生命盡頭", "與妳相戀到生命盡頭 特別篇", True),
            ("與妳相戀到生命盡頭", "與妳相戀到生命盡頭", True),
            ("與妳相戀到生命盡頭", "劇場版 與妳相戀到生命盡頭", False),
            ("與妳相戀到生命盡頭", "", False),
        ],
    )
    def test_a_name_ends_where_a_word_does(self, name: str, title: str, found: bool) -> None:
        only = work(title=name, title_en=name, title_original=name, titles=(name,))

        assert (name_ahead(only, title) > 0) is found


class TestOneSeason:
    @pytest.mark.parametrize(
        ("numbers", "sure"),
        [((1,), True), ((0, 1), True), ((1, 2), False), ((0,), False), ((), False)],
    )
    def test_specials_do_not_count_and_no_list_is_not_one(
        self, numbers: tuple[int, ...], sure: bool
    ) -> None:
        seasons = tuple(SeasonSnapshot(season_number=number) for number in numbers)

        assert one_season(work().model_copy(update={"seasons": seasons})) is sure

    def test_a_movie_has_no_seasons_to_confuse(self) -> None:
        assert one_season(work().model_copy(update={"kind": MediaKind.MOVIE}))


class TestOnPremiere:
    @pytest.mark.parametrize(
        ("premiere", "fits"),
        [
            (date(2026, 7, 7), True),
            (date(2026, 7, 21), True),
            (date(2026, 7, 22), False),
            (date(2016, 7, 7), False),
            (None, False),
        ],
    )
    def test_within_two_weeks_of_the_first_air_date(
        self, premiere: date | None, fits: bool
    ) -> None:
        assert on_premiere(work(), premiere) is fits

    def test_a_work_without_a_date_cannot_be_checked(self) -> None:
        assert not on_premiere(work(first_air_date=None), date(2026, 7, 7))
