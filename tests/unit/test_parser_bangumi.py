"""一部作品在 Mikan 上是哪一個番組：名字像不像、只有一季嗎、開播日對不對得上。

這一層沒有 IO；要不要問人在 `services.bangumi`（`tests/integration/test_subscribe_season.py`）。
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from berth.domain import EpisodeSnapshot, MediaKind, MediaSnapshot, SeasonSnapshot
from berth.parser.bangumi import (
    PageClue,
    name_ahead,
    names,
    on_premiere,
    one_season,
    page_of_season,
    same_work,
    season_span,
)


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


# --- 使用者說了第幾季（票 324）：資料是 2026-12-26 對真站量的（facts §20.29） ---

TODAY = date(2026, 12, 26)


def weekly(start: date, episodes: int, *, first: int = 1) -> tuple[EpisodeSnapshot, ...]:
    return tuple(
        EpisodeSnapshot(episode_number=first + one, air_date=start + timedelta(weeks=one))
        for one in range(episodes)
    )


def show(name: str, *seasons: tuple[EpisodeSnapshot, ...]) -> MediaSnapshot:
    return work(
        title=name, title_en="", title_original="", titles=(), first_air_date=seasons[0][0].air_date
    ).model_copy(
        update={
            "seasons": tuple(
                SeasonSnapshot(season_number=number, air_date=rows[0].air_date, episodes=rows)
                for number, rows in enumerate(seasons, start=1)
            )
        }
    )


def clue(
    page_id: int,
    title: str,
    premiere: date | None,
    *released: date,
    episode: str = "10",
    readable: bool = True,
    subgroups: bool = True,
) -> PageClue:
    """`episode` 是每一筆發佈寫的集號。"""
    return PageClue(
        id=page_id,
        title=title,
        premiere=premiere,
        released=tuple((f"[ANi] Show - {episode} [1080P]", day) for day in released),
        readable=readable,
        subgroups=subgroups,
    )


CLOVER = show("黑色五叶草", weekly(date(2017, 10, 3), 170), weekly(date(2026, 10, 3), 26))
CLOVER_1 = clue(
    1433, "黑色五叶草", date(2017, 10, 3), date(2017, 10, 4), date(2021, 1, 5), episode="170"
)
CLOVER_2 = clue(4074, "黑色五叶草 第二季", date(2026, 10, 3), date(2026, 12, 24))
CLOVER_OAD = clue(1321, "黑色五叶草 OAD", date(2017, 5, 2), date(2017, 5, 17))

#: 兩季在 TMDB 是同一季，中間停播超過 180 天。
FRIEREN = show(
    "葬送的芙莉莲", weekly(date(2023, 9, 29), 28) + weekly(date(2026, 1, 16), 10, first=29)
)
FRIEREN_GONE = clue(3141, "葬送的芙莉莲", None, readable=False)
FRIEREN_2 = clue(3821, "葬送的芙莉莲 第二季", date(2026, 1, 16), date(2026, 3, 21))


class TestWhichPageIsTheSeason:
    @pytest.mark.parametrize(("season", "page"), [(1, 1433), (2, 4074)])
    def test_a_page_per_season(self, season: int, page: int) -> None:
        pages = (CLOVER_1, CLOVER_2, CLOVER_OAD)

        assert page_of_season(CLOVER, season, pages, TODAY) == page

    def test_a_season_tmdb_folded_into_the_one_before(self) -> None:
        assert page_of_season(FRIEREN, 2, (FRIEREN_GONE, FRIEREN_2), TODAY) == 3821

    def test_a_page_that_cannot_be_opened_may_be_the_one(self) -> None:
        assert page_of_season(FRIEREN, 1, (FRIEREN_GONE, FRIEREN_2), TODAY) is None

    def test_a_season_tmdb_does_not_know(self) -> None:
        assert page_of_season(CLOVER, 3, (CLOVER_1, CLOVER_2), TODAY) is None

    def test_a_season_split_over_two_pages(self) -> None:
        """《86》：後半季那一頁叫「第2部分」，在 TMDB 是同一季的第 12 集起。"""
        rows = weekly(date(2021, 4, 11), 11) + weekly(date(2021, 10, 3), 12, first=12)
        pages = (
            clue(2456, "86 -不存在的战区-", date(2021, 4, 10), date(2021, 12, 20)),
            clue(2586, "86 -不存在的战区- 第2部分", date(2021, 10, 2), date(2021, 12, 20)),
        )

        assert page_of_season(show("86 -不存在的战区-", rows), 1, pages, TODAY) is None

    def test_a_page_that_goes_on_into_the_next_season(self) -> None:
        """《航海王》：一頁從 1999 年更新到現在，TMDB 分成二十幾季。"""
        piece = show("航海王", weekly(date(1999, 10, 20), 61), weekly(date(2001, 3, 21), 16))
        pages = (clue(228, "航海王", date(1999, 10, 20), date(2000, 12, 15), date(2026, 9, 28)),)

        assert page_of_season(piece, 1, pages, TODAY) is None
        assert page_of_season(piece, 2, pages, TODAY) is None

    def test_late_releases_do_not_matter_when_the_next_season_has_its_own_page(self) -> None:
        """第一季的 BD 在第二季開播之後才發。"""
        late = clue(
            1433,
            "黑色五叶草",
            date(2017, 10, 3),
            date(2021, 1, 5),
            date(2026, 11, 1),
            episode="170",
        )

        assert page_of_season(CLOVER, 1, (late, CLOVER_2), TODAY) == 1433
        assert page_of_season(CLOVER, 1, (late,), TODAY) is None

    def test_a_finished_season_whose_page_stops_half_way(self) -> None:
        """《Re:Zero》第二季：這一頁只有前半季，後半季的頁搜尋時沒出現；多年後的 BD 不算到得了。"""
        rows = weekly(date(2020, 7, 8), 13) + weekly(date(2021, 1, 6), 12, first=14)
        zero = show("Re：从零开始的异世界生活", weekly(date(2016, 4, 4), 25), rows)
        half = clue(
            2259,
            "Re：从零开始的异世界生活 第二季",
            date(2020, 7, 8),
            date(2020, 12, 12),
            date(2026, 7, 24),
        )

        assert page_of_season(zero, 2, (half,), TODAY) is None
        assert page_of_season(zero, 2, (half,), date(2020, 12, 26)) == 2259

    def test_two_pages_named_after_the_same_season(self) -> None:
        other = clue(9, "黑色五叶草 第二季 特别篇", date(2025, 1, 1))

        assert page_of_season(CLOVER, 2, (CLOVER_1, CLOVER_2, other), TODAY) is None

    def test_another_page_named_after_the_season_under_a_name_we_do_not_know(self) -> None:
        """《無職轉生》的「Ⅱ」那一種：認不出作品，能列進來是日期對得上，名字又寫著同一季。"""
        unknown = clue(9, "三叶草骑士 第二季", date(2020, 1, 1))

        assert page_of_season(CLOVER, 2, (CLOVER_1, CLOVER_2, unknown), TODAY) is None

    def test_a_page_that_does_not_say_which_season(self) -> None:
        """《咒術迴戰》：只寫篇章名。日期對得上也不算。"""
        arc = clue(3847, "黑色五叶草 死灭回游", date(2026, 10, 3), date(2026, 12, 24))

        assert page_of_season(CLOVER, 2, (CLOVER_1, arc), TODAY) is None

    def test_a_page_of_another_work(self) -> None:
        stranger = clue(9, "死神少爷与黑女仆 第二季", date(2026, 10, 3), date(2026, 12, 24))

        assert page_of_season(CLOVER, 2, (stranger,), TODAY) is None

    def test_a_page_without_subgroups(self) -> None:
        bare = clue(4074, "黑色五叶草 第二季", date(2026, 10, 3), subgroups=False)

        assert page_of_season(CLOVER, 2, (CLOVER_1, bare), TODAY) is None

    def test_a_page_that_holds_both_runs_of_a_tmdb_season(self) -> None:
        """TMDB 把兩輪併成一季、Mikan 也只有一頁裝著兩輪：說第一季時整頁訂下去會連第二輪一起送。"""
        both = clue(3141, "葬送的芙莉莲", date(2023, 9, 29), date(2024, 4, 5), date(2026, 3, 21))
        first = clue(3141, "葬送的芙莉莲", date(2023, 9, 29), date(2024, 4, 5), episode="28")

        assert page_of_season(FRIEREN, 1, (both,), TODAY) is None
        assert page_of_season(FRIEREN, 1, (first,), TODAY) == 3141

    @pytest.mark.parametrize("season", [1, 2])
    def test_a_season_whose_halves_are_more_than_half_a_year_apart(self, season: int) -> None:
        """《無職轉生》：前兩季各拆成兩頁，中間停播超過 180 天，後半那一頁叫「第2部分」。"""
        jobless = show(
            "无职转生",
            weekly(date(2021, 1, 11), 11) + weekly(date(2021, 10, 4), 12, first=12),
            weekly(date(2023, 7, 10), 12) + weekly(date(2024, 4, 8), 12, first=13),
        )
        pages = (
            clue(2353, "无职转生", date(2021, 1, 10), date(2021, 3, 22), episode="11"),
            clue(2549, "无职转生 第2部分", date(2021, 10, 3), date(2021, 12, 20), episode="12"),
            clue(3060, "无职转生 第二季", date(2023, 7, 2), date(2023, 9, 25), episode="12"),
            clue(3344, "无职转生 第二季 第2部分", date(2024, 4, 7), date(2024, 6, 24)),
        )

        assert page_of_season(jobless, season, pages, TODAY) is None

    def test_a_spin_off_that_starts_with_the_works_name(self) -> None:
        spin_off = clue(9, "黑色五叶草 外传 第二季", date(2026, 10, 3), date(2026, 12, 24))

        assert page_of_season(CLOVER, 2, (CLOVER_1, spin_off), TODAY) is None

    @pytest.mark.parametrize("episode", ["01v2", "05"])
    def test_an_early_episode_posted_again_at_the_end_is_not_the_end(self, episode: str) -> None:
        again = clue(
            3821, "葬送的芙莉莲 第二季", date(2026, 1, 16), date(2026, 3, 21), episode=episode
        )

        assert page_of_season(FRIEREN, 2, (FRIEREN_GONE, again), TODAY) is None

    @pytest.mark.parametrize("episode", ["10", "38", "01-10"])
    def test_the_last_episode_counts_however_it_is_numbered(self, episode: str) -> None:
        end = clue(
            3821, "葬送的芙莉莲 第二季", date(2026, 1, 16), date(2026, 3, 21), episode=episode
        )

        assert page_of_season(FRIEREN, 2, (FRIEREN_GONE, end), TODAY) == 3821

    def test_absolute_numbers_count_too(self) -> None:
        """《黑色五葉草》第二季有的字幕組從 171 數起。"""
        done = clue(4074, "黑色五叶草 第二季", date(2026, 10, 3), date(2027, 3, 27), episode="196")

        assert page_of_season(CLOVER, 2, (CLOVER_1, done), date(2027, 6, 1)) == 4074

    def test_a_page_without_a_premiere_that_may_be_the_season(self) -> None:
        part = clue(9, "黑色五叶草 第2部分", None)

        assert page_of_season(CLOVER, 2, (CLOVER_1, CLOVER_2, part), TODAY) is None


def test_a_season_that_stopped_for_half_a_year_is_not_one_season() -> None:
    """Mikan 還沒開第二頁時，《葬送的芙莉蓮》看起來也是一季一頁。"""
    assert not one_season(FRIEREN)
    assert one_season(show("前桥魔女", weekly(date(2025, 4, 6), 12)))


def test_a_season_names_its_tmdb_episodes() -> None:
    span = season_span(FRIEREN, 2)

    assert span is not None
    assert (span.season, span.first, span.last) == (1, 29, 38)
    first = season_span(FRIEREN, 1)
    assert first is not None
    assert (first.season, first.first, first.last) == (1, 1, 28)
    assert season_span(CLOVER, 3) is None
