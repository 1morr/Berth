import { useId, useState } from 'react'
import { useTranslation } from 'react-i18next'

import type { Media } from '../api/media'
import { COMPACT_BUTTON, NAV_BOX, NAV_BOX_ACTIVE } from '../components/controls'
import { formatJellyfinEpisode } from '../components/episodes'
import { SectionHeading } from '../components/SectionHeading'
import { formatList } from '../i18n/list'
import type { TFunction } from 'i18next'
import { missingOf } from './missing'
import { SeasonList } from './SeasonList'

/**
 * 季集與入庫（Berth 的季表，Media 詳情區塊序列的第 3 塊，`docs/specs/m1.5/media-detail-shape.md` §3）。
 *
 * 它回答的是「TMDB 上有幾季幾集、磁碟上有哪幾集」——與上面的觀看區各說一件事，不合併
 * （合併要以季集號對齊兩個來源，Jellyfin 認錯編號時整列對歪）。
 *
 * 標題列下方一條**工具列**（shape §4）：「只看缺集」與「搜這部作品缺的集」（票 10）都在這裡。
 * 沒有東西可以篩的時候不畫、不留高度——電影與還沒有任何一季的作品都沒有。
 *
 * **篩選是這一部作品當下的視角，不寫進網址**：它不換資料、不分頁，也沒有人要分享「只看缺集的那一頁」
 * （媒體庫牆的篩選寫網址是因為它換的是後端的查詢並且會翻頁，票 06）。也因為它只屬於這一部作品，
 * 呼叫端要給 `key`——`/media/$mediaId` 是同一條路由，少了它篩選會跟著換過去的那一部走（票 09b）。
 */
export function SeasonsPanel({
  media,
  watched,
  onSearchMissing,
}: {
  media: Media
  /** 上面有觀看區（作品在 Jellyfin 裡、這個人看得到）：那一份是 Jellyfin 的季集，這一份要說得出不同。 */
  watched: boolean
  /** 缺集一鍵搜：整部作品是 `null`，一季是那一季的季號（M1.5 票 10）。 */
  onSearchMissing: (season: number | null) => void
}) {
  const { t, i18n } = useTranslation()
  const headingId = useId()
  const [missingOnly, setMissingOnly] = useState(false)
  const listed = media.kind !== 'movie' && media.seasons.length > 0
  const total = media.seasons.reduce((sum, season) => sum + missingOf(season).length, 0)

  return (
    <section aria-labelledby={headingId} className="grid gap-3">
      <SectionHeading
        id={headingId}
        label={t('media.seasons')}
        count={
          media.seasons.length > 0
            ? {
                value: media.seasons.length,
                spoken: t('media.seasonsCount', { count: media.seasons.length }),
              }
            : undefined
        }
      />
      {/* 這一頁有四套集數（M2 票 14，M1.5 critique P3）：觀看區是 Jellyfin 的、這一份與檔案是 TMDB 的、絕對編號欄是
          TMDB 的 Absolute group、媒體庫卡片數的是播出了的正片。從「對不到」進來的人正要找哪裡不對，一句話都不說
          的話，合理的讀法是 Berth 算錯了。 */}
      {listed && (
        <p className="max-w-prose text-xs text-ink-dim">
          {watched ? t('media.season.numberingWatched') : t('media.season.numbering')}
        </p>
      )}
      {/* Jellyfin 的集照播出日對 TMDB（票 28）：對不上的不算有。說出是哪幾集（Jellyfin 的編號），
          季表上同編號的那一集另標「Jellyfin 可能有」。 */}
      {listed && media.jellyfin_unmatched.length > 0 && (
        <p className="max-w-prose text-xs text-ink">
          {t('media.season.jellyfinUnmatched', {
            count: media.jellyfin_unmatched.length,
            episodes: unmatchedList(media.jellyfin_unmatched, i18n.language, t),
          })}
        </p>
      )}

      {listed && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <button
            type="button"
            aria-pressed={missingOnly}
            onClick={() => setMissingOnly(!missingOnly)}
            className={`${missingOnly ? NAV_BOX_ACTIVE : NAV_BOX} inline-flex min-h-6 items-center px-3 py-1.5 text-ink`}
          >
            {t('media.season.missingOnly')}
          </button>
          {/* 缺集一鍵搜（票 10）：**沒有缺集時整顆不畫**——按了也沒有東西可搜。按下去不在這裡
              另開結果表，它把查詢交給上面那一個搜尋區塊（shape §4）。 */}
          {total > 0 && (
            <button type="button" onClick={() => onSearchMissing(null)} className={COMPACT_BUTTON}>
              {t('media.season.searchMissing')}
            </button>
          )}
          {/* 一直在 DOM 裡：`aria-live` 要先存在，之後換進去的字才會被念出來。 */}
          <p aria-live="polite" className="value text-xs text-ink">
            {missingOnly &&
              (total > 0
                ? t('media.season.missingTotal', { count: total })
                : t('media.season.noneMissingAnywhere'))}
          </p>
        </div>
      )}

      {media.kind === 'movie' ? (
        // 電影沒有季集區塊（票 04 驗收）。說一句話，不留一塊空白。
        <p className="max-w-prose text-sm text-ink-dim">{t('media.season.film')}</p>
      ) : listed ? (
        <SeasonList
          mediaId={media.id}
          seasons={media.seasons}
          missingOnly={missingOnly}
          onSearchMissing={onSearchMissing}
        />
      ) : (
        <p className="max-w-prose text-sm text-ink-dim">{t('media.season.none')}</p>
      )}
    </section>
  )
}

/** 季表上方那一句最多列幾集：Jellyfin 認不到 metadata 時整部劇都對不上，長篇上千集（票 28）。 */
const UNMATCHED_SHOWN = 10

function unmatchedList(rows: Media['jellyfin_unmatched'], language: string, t: TFunction): string {
  const shown = formatList(
    rows.slice(0, UNMATCHED_SHOWN).map((one) => formatJellyfinEpisode(one) || '?'),
    language,
  )
  return rows.length > UNMATCHED_SHOWN
    ? t('media.season.jellyfinUnmatchedMore', { episodes: shown, total: rows.length })
    : shown
}
