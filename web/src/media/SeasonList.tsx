import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Fragment, useId, useState } from 'react'
import type { TFunction } from 'i18next'
import { useTranslation } from 'react-i18next'

import { whyNotQueryOptions, type Episode, type Season, type WhyNot } from '../api/media'
import { CollapsibleRow } from '../components/CollapsibleRow'
import { COMPACT_BUTTON, INLINE_LINK } from '../components/controls'
import { formatEpisode, seasonCode } from '../components/episodes'
import { SIGNAL_FILL } from '../components/signal'
import { Dot } from '../components/Dot'
import { JobLink } from '../jobs/JobLink'
import { missingOf } from './missing'

/**
 * 各季各集（`docs/specs/m1/media-detail-shape.md` §6，使用者拍板「每季一個可展開列，預設全收」）。
 *
 * **預設全收**的理由是真實資料：TMDB 把名偵探柯南併成一季 1213 集（brief §20.3），
 * 攤平的話那一頁永遠捲不到底下的搜尋結果表（票 08）與檔案清單（票 13）。每一季是一段 `CollapsibleRow`
 * （M1.5 票 09、`docs/specs/m1.5/long-lists-shape.md`）：收起的季不渲染集列，展開的季摘要列黏頂、底端也收得起來。
 *
 * 「只看缺集」的開關、整部作品的計數與整部作品的一鍵搜在 `SeasonsPanel`（shape §4 的工具列）；
 * 這一份只收它的結果，另外在每一季的展開區第一行放那一季的一鍵搜（票 10）。
 */
export function SeasonList({
  mediaId,
  seasons,
  missingOnly,
  onSearchMissing,
}: {
  mediaId: string
  seasons: readonly Season[]
  missingOnly: boolean
  /** 這一季缺的集一鍵搜（M1.5 票 10）。 */
  onSearchMissing: (season: number) => void
}) {
  const { t } = useTranslation()
  // 有 Absolute group 的作品才畫絕對編號那一欄——六成的動漫才有（brief §20.3），
  // 沒有的時候整欄不畫，而不是留一整排 `—`。
  const absolute = seasons.some((season) =>
    season.episodes.some((episode) => episode.absolute_number !== null),
  )

  return (
    <div className="grid gap-px bg-rule">
      {seasons.map((season) => {
        const gaps = missingOf(season)
        return (
          <CollapsibleRow
            key={season.season_number}
            name={seasonCode(season.season_number)}
            summary={<SeasonSummary season={season} gaps={missingOnly ? gaps.length : null} />}
          >
            {() => (
              <>
                {/* 這一季缺的集一鍵搜（票 10）：在展開區的**第一行**，不在 `<summary>` 裡
                    （The Summary Is One Button Rule）。沒有缺集的季不畫這一行。 */}
                {gaps.length > 0 && (
                  <p className="border-b-2 border-rule px-4 py-2">
                    <button
                      type="button"
                      onClick={() => onSearchMissing(season.season_number)}
                      className={COMPACT_BUTTON}
                    >
                      {t('media.season.searchMissingSeason', {
                        season: seasonCode(season.season_number),
                      })}
                    </button>
                  </p>
                )}
                <SeasonBody
                  mediaId={mediaId}
                  season={season}
                  episodes={missingOnly ? gaps : season.episodes}
                  missingOnly={missingOnly}
                  absolute={absolute}
                />
              </>
            )}
          </CollapsibleRow>
        )
      })}
    </div>
  )
}

/** `gaps` 是 `null` 時沒開「只看缺集」，不說缺幾集。 */
function SeasonSummary({ season, gaps }: { season: Season; gaps: number | null }) {
  const { t } = useTranslation()

  return (
    <>
      <span className="value text-sm font-semibold text-ink">
        {seasonCode(season.season_number)}
      </span>
      {/* 窄版上季名自己一行：與集數擠在同一行時 `flex-1` 被壓成 0 寬，兩段字疊在一起
          （票 15 在 342px 內容寬量到）。 */}
      <span className="min-w-0 basis-full text-sm break-words text-ink sm:basis-0 sm:flex-1">
        {season.name}
      </span>
      <span className="value text-xs text-ink-dim">
        {t('media.episode.count', { count: season.episode_count })}
      </span>
      {season.aired > 0 && (
        // 兩個數字由後端算（shape brief §7）：分母是播出了的集數，與媒體庫卡片同一個定義。
        <span className="value text-xs text-ink">
          {t('inventory.episodes', { imported: season.imported, aired: season.aired })}
        </span>
      )}
      {gaps !== null &&
        (gaps > 0 ? (
          <span className="value text-xs text-ink">
            {t('media.season.missing', { count: gaps })}
          </span>
        ) : (
          <span className="value text-xs text-ink-dim">{t('media.season.noneMissing')}</span>
        ))}
      <span className="value w-24 text-right text-xs text-ink-dim">{season.air_date ?? '—'}</span>
    </>
  )
}

function SeasonBody({
  mediaId,
  season,
  episodes,
  missingOnly,
  absolute,
}: {
  mediaId: string
  season: Season
  episodes: readonly Episode[]
  missingOnly: boolean
  absolute: boolean
}) {
  const { t } = useTranslation()

  if (season.episodes.length === 0) {
    return <p className="px-4 py-3 text-xs text-ink-dim">{t('media.season.empty')}</p>
  }
  if (episodes.length === 0 && missingOnly) {
    return <p className="px-4 py-3 text-xs text-ink-dim">{t('media.season.noneMissingHere')}</p>
  }
  return (
    // 集表過寬時由**它自己**橫向捲動，不是整頁（shape brief §7）。
    // 欄序是**集號 → 絕對編號 → 入庫 → 集名**：絕對編號貼著集號（shape §8），而「入庫」
    // 是這張表在這一頁存在的理由——它原本排在最後，390px 上整欄在捲動範圍外（票 15）。
    // 片長與播出日窄版不畫，表就不必比畫面寬；兩個值收進集名底下一行（`EpisodeRow`）。
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left sm:min-w-[36rem]">
        {/* 表的名字（票 13）：看得見的是上面那一列季摘要，但它在 `<summary>` 裡、不是這張表的一部分。
            表格導覽跳進來時要念得出這是哪一季。 */}
        <caption className="sr-only">
          {t('media.episode.caption', { season: seasonCode(season.season_number) })}
        </caption>
        <thead>
          <tr className="border-b-2 border-rule">
            <th scope="col" className="label px-4 py-2 whitespace-nowrap text-ink-dim">
              {t('media.episode.number')}
            </th>
            {absolute && (
              <th scope="col" className="label px-4 py-2 text-right whitespace-nowrap text-ink-dim">
                {t('media.episode.absolute')}
              </th>
            )}
            <th scope="col" className="label px-3 py-2 whitespace-nowrap text-ink-dim sm:px-4">
              {t('media.episode.inLibrary')}
            </th>
            <th scope="col" className="label px-4 py-2 whitespace-nowrap text-ink-dim">
              {t('media.episode.name')}
            </th>
            <th
              scope="col"
              className="label hidden px-4 py-2 text-right text-ink-dim sm:table-cell"
            >
              {t('media.episode.runtime')}
            </th>
            <th
              scope="col"
              className="label hidden px-4 py-2 text-right text-ink-dim sm:table-cell"
            >
              {t('media.episode.airDate')}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {episodes.map((episode) => (
            <EpisodeRow
              key={episode.episode_number}
              mediaId={mediaId}
              season={season.season_number}
              episode={episode}
              absolute={absolute}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}

function EpisodeRow({
  mediaId,
  season,
  episode,
  absolute,
}: {
  mediaId: string
  season: number
  episode: Episode
  absolute: boolean
}) {
  const { t } = useTranslation()
  const [asking, setAsking] = useState(false)
  const whyId = useId()
  const runtime =
    episode.runtime === null ? null : t('media.minutesShort', { count: episode.runtime })
  // 「缺」只說缺、「卡住」只連到那一筆：兩種都可以問為什麼（M5 票 22）。
  const askable = episode.status === 'missing' || episode.status === 'stuck' ? episode.status : null

  return (
    <Fragment>
      <tr>
        {/* `S01E09` 而不是裸的 `E09`（M2 票 14）：與觀看區的集卡、檔名同一種寫法，對得起來才看得出兩邊差在哪。 */}
        <td className="value px-4 py-2 text-xs whitespace-nowrap text-ink-dim">
          {formatEpisode({ season, episode_start: episode.episode_number, episode_end: null })}
        </td>
        {absolute && (
          <td className="value px-4 py-2 text-right text-xs text-ink-dim">
            {/* 沒有排進 group 的特輯就是沒有絕對編號。`—` 而不是省略——欄位消失會讓基線錯開。 */}
            {episode.absolute_number === null ? '—' : `#${episode.absolute_number}`}
          </td>
        )}
        {/* `whitespace-nowrap`：窄版上集名那一欄會吃掉寬度，狀態被擠成一字一行（票 15 實跑）。 */}
        <td className="px-3 py-2 whitespace-nowrap sm:px-4">
          {/* 窄版鍵排在色塊下面：並排時這一格 `nowrap`，會把集表撐得比畫面寬（票 22 critique 實量）。 */}
          <span className="inline-flex flex-col items-start gap-1 sm:flex-row sm:items-center sm:gap-2">
            <EpisodeState status={episode.status} job={episode.job} />
            {episode.jellyfin_maybe ? (
              <span className="label text-ink-dim">{t('media.episode.jellyfinMaybe')}</span>
            ) : null}
            {askable !== null ? (
              <button
                type="button"
                aria-expanded={asking}
                aria-controls={asking ? whyId : undefined}
                aria-label={t(`media.episode.cause.${askable}`)}
                onClick={() => setAsking((open) => !open)}
                className={COMPACT_BUTTON}
              >
                {t('media.episode.cause.button')}
              </button>
            ) : null}
          </span>
        </td>
        <td className="px-4 py-2 text-sm break-words text-ink">
          {episode.name}
          {/* 窄版的片長與播出（票 13）：那兩欄在 640px 以下不畫，同樣的值在這裡；寬版這一行不畫，不重複念。 */}
          {(runtime || episode.air_date) && (
            <span className="value mt-0.5 flex flex-wrap gap-x-2 text-xs text-ink-dim sm:hidden">
              {runtime && <span>{t('media.episode.runtimeValue', { value: runtime })}</span>}
              {runtime && episode.air_date && <Dot />}
              {episode.air_date && (
                <span>{t('media.episode.airDateValue', { value: episode.air_date })}</span>
              )}
            </span>
          )}
        </td>
        <td className="value hidden px-4 py-2 text-right text-xs text-ink-dim sm:table-cell">
          {runtime ?? '—'}
        </td>
        <td className="value hidden px-4 py-2 text-right text-xs text-ink-dim sm:table-cell">
          {episode.air_date ?? '—'}
        </td>
      </tr>
      {asking ? (
        <tr id={whyId}>
          {/* 比欄數多也沒關係：瀏覽器照實際欄數收。 */}
          <td colSpan={7} className="bg-well px-4 py-2">
            <WhyNotLine mediaId={mediaId} season={season} episode={episode.episode_number} />
          </td>
        </tr>
      ) : null}
    </Fragment>
  )
}

/**
 * 這一集為什麼還沒入庫（M5 票 22，使用者選定露出票 10 的結論）：一句結論與下一步的連結。按了才問；
 * 結論分類只在後端算（`domain/why_not.py`），這裡只挑句子。RSS 與審核那一側只給看得到的人
 * （後端對一般使用者回 `null`）。
 */
function WhyNotLine({
  mediaId,
  season,
  episode,
}: {
  mediaId: string
  season: number
  episode: number
}) {
  const { t } = useTranslation()
  const found = useQuery(whyNotQueryOptions(mediaId, season, episode))

  if (found.isPending)
    return <p className="text-xs text-ink-dim">{t('media.episode.cause.loading')}</p>
  if (found.isError) return <p className="text-xs text-ink">{t('media.episode.cause.failed')}</p>
  const next = nextStep(found.data, t)
  return (
    <p aria-live="polite" className="max-w-prose text-sm break-words whitespace-normal text-ink">
      {t(`media.episode.cause.conclusion.${found.data.conclusion}`)}
      {next ? <> {next}</> : null}
    </p>
  )
}

function nextStep(found: WhyNot, t: TFunction) {
  // 只取蓋到這一集的那一筆：整部作品的第一筆可能與這一集無關。
  const job = found.episodes[0]?.jobs[0]
  switch (found.conclusion) {
    case 'unbound':
    case 'excluded':
      return found.rss !== null ? <WhyLink to="/rss" label="media.episode.cause.rss" /> : null
    case 'awaiting_review':
      // `issues` 不是 `null` 就是管理員：審核是他的頁面。
      return found.issues !== null ? (
        <WhyLink to="/review" label="media.episode.cause.review" />
      ) : null
    case 'import_failed':
    case 'download_failed':
    case 'downloading':
      return job ? <JobLink hash={job}>{t('media.episode.cause.job')}</JobLink> : null
    default:
      return null
  }
}

function WhyLink({
  to,
  label,
}: {
  to: '/rss' | '/review'
  label: 'media.episode.cause.rss' | 'media.episode.cause.review'
}) {
  const { t } = useTranslation()
  return (
    <Link to={to} className={INLINE_LINK}>
      {t(label)}
    </Link>
  )
}

/**
 * 一集在媒體庫裡的樣子（票 13）。
 *
 * **常態不塗漆，例外才塗**：一季 1213 集的表不該是一整欄綠色勾勾（DESIGN.md 拒絕的那一種）。
 * 下載中是 `working`；卡住是 `assigned`。**兩種都連到蓋到這一集的那一筆**（M4 票 12，使用者拍板連詳情頁）：
 * 那一頁一定到得了它，不受作品頁「下載」段的篩選與分頁影響；兩筆蓋到同一集時後端給最新送的那一筆。
 */
function EpisodeState({ status, job }: { status: Episode['status']; job: Episode['job'] }) {
  const { t } = useTranslation()
  const label = t(`media.episode.state.${status}`)
  const held = status === 'stuck' || status === 'downloading'
  const fill = SIGNAL_FILL[status === 'stuck' ? 'assigned' : 'working']

  if (held && job) {
    return (
      <Link
        to="/jobs/$hash"
        params={{ hash: job }}
        className={`label inline-flex min-h-6 items-center px-1.5 ${fill}`}
      >
        {label}
      </Link>
    )
  }
  // 後端對這兩種都給 `job`（與 `status` 同一個優先序）；型別是 nullable，這一條只是不讓它變成一條壞連結。
  if (held) return <span className={`label px-1.5 py-0.5 ${fill}`}>{label}</span>
  return (
    <span className={`label ${status === 'unaired' ? 'text-ink-dim' : 'text-ink'}`}>{label}</span>
  )
}
