import { useEffect, useId, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import type { TFunction } from 'i18next'
import { useTranslation } from 'react-i18next'

import { meQueryOptions } from '../api/auth'
import type { Media } from '../api/media'
import { CollapsibleRow } from '../components/CollapsibleRow'
import { COMPACT_BUTTON, GHOST_LINK, TEXT_LINK } from '../components/controls'
import { Dot } from '../components/Dot'
import { formatCoverage, formatEpisode } from '../components/episodes'
import { FileEntry } from '../components/FileEntry'
import { fileName } from '../components/queueText'
import { RematchForm } from '../components/RematchForm'
import { groupRows, type RowGroup } from '../components/rowGroups'
import { SectionHeading } from '../components/SectionHeading'
import { Timestamp } from '../components/Timestamp'
import { JobDelete } from '../jobs/JobDelete'

type LedgerFile = Media['files'][number]

/**
 * 修正入口要的東西（brief §9.4、M2 票 08）。**只有 admin 拿得到**（plan §6，後端同時回 403）：
 * 不是 admin 時整個是 `null`，一路傳下去的每一層都不畫那顆鍵。
 */
interface Rematching {
  mediaKind: Media['kind']
  onDone: (said: string) => void
}

/**
 * 檔案與版本（`docs/specs/m1/library-shape.md` §5，Media 詳情區塊序列的第 4 塊）。
 *
 * 它回答的是「這部作品在媒體庫裡**實際上**有什麼」：季集表說的是每一集的狀態，這一塊說的是
 * 每一個檔案——它蓋到哪一集、帶什麼 Tags、落在哪條路徑、帳本對不對得上、Jellyfin 找到了沒。
 *
 * 劇集**依決定分組**（M1.5 票 09、`docs/specs/m1.5/long-lists-shape.md`，使用者拍板）：一組是「處置 × 季」，一組一行說
 * 蓋到哪幾集、幾個檔案、帳本與 Jellyfin；逐檔要展開那一組才畫（芙莉蓮一季 28 個檔案逐檔攤開是 3,800px）。
 * 帳本對不上、Jellyfin 找不到的那一組排最前。電影的檔案是一兩個，不分組。對不到的檔案排在最後——它們不在媒體庫裡，
 * 只是需要人知道它們在哪。
 *
 * 帳本是空的、Jellyfin 卻有這部（`inJellyfin`，觀看區有回）時不說「還沒有任何檔案入庫」：那是重裝或 DB 遺失
 * 之後的樣子，照字面說會讓人再下載一次（M4 票 60）。重建是整個媒體庫的事，所以這裡只連過去，不放按鈕。
 */
export function FilesPanel({ media, inJellyfin }: { media: Media; inJellyfin: boolean }) {
  const { t } = useTranslation()
  const headingId = useId()
  const hasFeature = media.files.some((file) => file.action === 'import')
  // 刪除與修正只有 admin 按得到（plan §6，後端同時回 403）。前端隱藏不是安全機制。
  const isAdmin = useQuery(meQueryOptions).data?.role === 'admin'
  // 修正完那一列可能整個換了位置（對不到的那一列會消失）——結果給看不見畫面的人另外說一次。
  const [said, setSaid] = useState('')
  const rematching: Rematching | null = isAdmin ? { mediaKind: media.kind, onDone: setSaid } : null

  return (
    <section aria-labelledby={headingId} className="grid gap-4">
      <SectionHeading
        id={headingId}
        label={t('media.files.title')}
        count={
          media.files.length > 0
            ? {
                value: media.files.length,
                spoken: t('media.files.total', { count: media.files.length }),
              }
            : undefined
        }
      />

      <p aria-live="polite" className="sr-only">
        {said}
      </p>

      {media.files.length === 0 &&
        (inJellyfin ? (
          <div className="grid gap-1">
            <p className="max-w-prose text-sm text-ink">{t('media.files.notInLedger')}</p>
            {isAdmin ? (
              <Link to="/issues" className={`${TEXT_LINK} justify-self-start`}>
                {t('media.files.rebuild')}
              </Link>
            ) : (
              <p className="max-w-prose text-sm text-ink-dim">{t('media.files.askAdmin')}</p>
            )}
          </div>
        ) : (
          <p className="max-w-prose text-sm text-ink-dim">{t('media.files.none')}</p>
        ))}

      {media.files.length > 0 &&
        (media.kind === 'movie' ? (
          <div className="border-2 border-rule bg-well px-4 py-3">
            <FileList files={media.files} summarised={false} rematching={rematching} />
          </div>
        ) : (
          <div className="grid gap-px bg-rule">
            {byDecision(media.files).map((group) => (
              <FileGroup key={group.key} group={group} rematching={rematching} />
            ))}
          </div>
        ))}

      {hasFeature && (
        <div className="grid gap-2">
          <h3 className="label text-ink">{t('media.files.versions.title')}</h3>
          {media.versions.length === 0 ? (
            // 常態也說一句：「沒有多版本」與「這一塊還沒畫出來」看起來不能一樣（shape brief §5）。
            <p className="max-w-prose text-xs text-ink-dim">
              {media.kind === 'movie'
                ? t('media.files.versions.noneMovie')
                : t('media.files.versions.noneTv')}
            </p>
          ) : (
            <>
              <p className="max-w-prose text-xs text-ink-dim">{t('media.files.versions.note')}</p>
              <ul className="grid gap-3">
                {media.versions.map((group) => (
                  <li
                    key={`${group.season}-${group.episode_start}-${group.episode_end}`}
                    className="grid min-w-0 gap-1 border-l-2 border-rule pl-3"
                  >
                    {formatEpisode(group) && (
                      <p className="value text-xs text-ink">{formatEpisode(group)}</p>
                    )}
                    {/* 版本名是 **Jellyfin 算的**（brief §7.7）：整條換行，不截斷。它還沒收錄
                        的那幾個沒有名字，顯示檔名的 tags 並在底下說一句，不自己重算一個。 */}
                    {/* key 用位置：這一組是一次讀出來的快照，不排序也不增刪，而兩個版本的
                        名字與 tags 都可能是空的（Jellyfin 還沒收錄、檔名也沒有 tag）。 */}
                    <ul className="grid gap-2">
                      {group.versions.map((version, index) => (
                        <li key={index} className="grid gap-1.5">
                          <span className="value block text-xs wrap-anywhere text-ink-dim">
                            {version.name || version.tags || '—'}
                          </span>
                          {/* 刪除掛在**每一個版本**上而不是整組（plan §7、M2 票 04）：多版本
                              並存時使用者要拿掉的是其中一個，而那一個是一筆下載帶進來的。
                              重新入庫那種沒有 Job 的版本刪不了，所以那時候不畫這顆鍵。 */}
                          {isAdmin && version.job_hash && <JobDelete hash={version.job_hash} />}
                        </li>
                      ))}
                    </ul>
                    {group.versions.some((version) => !version.name) && (
                      <p className="max-w-prose text-xs text-ink-dim">
                        {t('media.files.versions.pending')}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}

      {media.unmatched.length > 0 && (
        <div className="grid justify-items-start gap-2">
          <h3 className="label text-ink">{t('media.files.unmatched.title')}</h3>
          <p className="max-w-prose text-xs text-ink-dim">{t('media.files.unmatched.note')}</p>
          <ul className="grid w-full gap-2">
            {media.unmatched.map((row) => (
              // 需要人知道的那幾列線變重，不是變紅（The One Meaning Rule，與 `JobPlan` 同一種）。
              <li
                key={`${row.job_hash}-${row.rel_path}`}
                className="grid min-w-0 gap-1.5 border-l-2 border-rule-strong pl-3"
              >
                <div className="flex min-w-0 flex-wrap items-start gap-x-2 gap-y-1">
                  {/* 不撐滿那一行：「修正」緊跟著它改的那個檔名（同 `PlanEditor` 的「改」，M2 票 16 critique）。 */}
                  <div className="grid min-w-0 gap-0.5">
                    <p className="value text-xs wrap-anywhere text-ink">{row.rel_path}</p>
                    <p className="value text-xs wrap-anywhere text-ink-dim">{row.job_name}</p>
                  </div>
                  {rematching && row.job_file_id !== null && row.actions.length > 0 && (
                    <RematchEntry
                      name={row.rel_path}
                      subject={{ job_file_id: row.job_file_id }}
                      actions={row.actions}
                      linked={false}
                      rematching={rematching}
                    />
                  )}
                </div>
                {/* 那一份計劃還在等審核：這時候改它是審核佇列的事，這裡說一句去哪裡。 */}
                {rematching && row.actions.length === 0 && (
                  <p className="text-xs text-ink-dim">{t('media.files.unmatched.pending')}</p>
                )}
              </li>
            ))}
          </ul>
          <Link to="/jobs" className={GHOST_LINK}>
            {t('media.files.unmatched.toJobs')}
          </Link>
        </div>
      )}
    </section>
  )
}

/**
 * 一組：處置 · 蓋到的集 · 檔案數 · 帳本 · Jellyfin。
 *
 * 帳本與 Jellyfin 是這一組的**計數**：常態說一句「帳本對得上」「Jellyfin 已收錄 28」，例外說幾個（是 0 的不說）。
 * Jellyfin 那一格只算正片——字幕與特典不查（`presence` 是 `none`），整組都不查時那一格不畫。
 */
function FileGroup({
  group,
  rematching,
}: {
  group: RowGroup<LedgerFile>
  rematching: Rematching | null
}) {
  const { t } = useTranslation()
  const [first] = group.rows
  const coverage = formatCoverage(first.season, group.rows)
  const action = actionLabel(t, first)
  const off = group.rows.filter((file) => file.status !== 'ok').length
  const seen = (kind: LedgerFile['presence']) =>
    group.rows.filter((file) => file.presence === kind).length
  const facts = [
    t('media.files.count', { count: group.rows.length }),
    off === 0 ? t('media.files.ledger.allOk') : t('media.files.ledger.off', { count: off }),
    ...(['found', 'searching', 'lost'] as const)
      .filter((kind) => seen(kind) > 0)
      .map((kind) => t(`media.files.jellyfin.${kind}Count`, { count: seen(kind) })),
  ]

  return (
    <CollapsibleRow
      name={[action, coverage].filter(Boolean).join(' ')}
      held={group.held}
      summary={
        <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
          {/* 處置是分類不是狀態：中性色塊（The Role Is Not A State Rule）。 */}
          <span className="label bg-deck px-1.5 py-0.5 text-ink">{action}</span>
          {coverage && <span className="value text-sm text-ink">{coverage}</span>}
          {facts.map((fact) => (
            <span key={fact} className="contents">
              <Dot />
              <span className="value text-xs text-ink-dim">{fact}</span>
            </span>
          ))}
        </span>
      }
    >
      {() => (
        <div className="px-4 py-3">
          <FileList files={group.rows} summarised rematching={rematching} />
        </div>
      )}
    </CollapsibleRow>
  )
}

/** S00 的正片是 Specials（TMDB season 0），不是「正片」也不是 extras（GLOSSARY.md）。 */
function actionLabel(t: TFunction, file: LedgerFile): string {
  return file.action === 'import' && file.season === 0
    ? t('media.files.special')
    : t(`media.files.action.${file.action}`)
}

/** `summarised`：上面有一行組摘要說過處置、帳本與 Jellyfin 了嗎？電影不分組，所以是 `false`。 */
function FileList({
  files,
  summarised,
  rematching,
}: {
  files: readonly LedgerFile[]
  summarised: boolean
  rematching: Rematching | null
}) {
  return (
    <ol className="grid min-w-0 gap-3">
      {files.map((file) => (
        <FileRow key={file.id} file={file} summarised={summarised} rematching={rematching} />
      ))}
    </ol>
  )
}

/**
 * 一個檔案：**摘要一行是處置 · 季集 · 檔名 · 帳本 · Jellyfin**，Tags 與完整路徑收在裡面（M1.5 票 09b）。
 *
 * 規則只有一條：**上面的摘要說過而且是常態值的，這一列不再說**。所以在組裡（`summarised`）只剩季集、
 * 檔名與例外——處置是組鍵的一部分，帳本「對得上」與 Jellyfin「已收錄」由組的計數說過了；例外留著，
 * 因為組數得出幾個卻說不出是哪一個。電影不分組，上面沒有人說，所以每一格都自己說。
 *
 * 資料夾整組共用，外面只留檔名——那一段才是這一筆與隔壁那一筆不同的地方。
 */
function FileRow({
  file,
  summarised,
  rematching,
}: {
  file: LedgerFile
  summarised: boolean
  rematching: Rematching | null
}) {
  const { t } = useTranslation()
  const episode = formatEpisode(file)

  return (
    <FileEntry
      summary={
        <>
          {!summarised && (
            // 處置是分類不是狀態：中性色塊（The Role Is Not A State Rule）。
            <span className="label bg-deck px-1.5 py-0.5 text-ink">{actionLabel(t, file)}</span>
          )}
          {episode && <span className="value text-xs text-ink">{episode}</span>}
          {/* 檔名整條換行，不截斷：它是使用者認得出這個檔案的東西（票 08 §8 的同一條）。 */}
          <span className="value min-w-0 text-xs wrap-anywhere text-ink">
            {fileName(file.target_path)}
          </span>
          <Facts file={file} summarised={summarised} />
        </>
      }
    >
      <Labelled label={t('media.files.tags')} value={file.tags} />
      <Labelled label={t('media.files.target')} value={file.target_path} />
      {/* 修正收在展開區裡（2026-09-23 使用者拍板）：掃視時不該每一列都多一顆鍵，要改的時候才打開。
          字幕沒有入口——它跟著它的影片走（`actions` 是空的）。 */}
      {rematching && file.actions.length > 0 && (
        <RematchEntry
          name={fileName(file.target_path)}
          subject={{ ledger_id: file.id }}
          actions={file.actions}
          linked
          initial={file}
          rematching={rematching}
        />
      )}
    </FileEntry>
  )
}

/**
 * 帳本與 Jellyfin。在組裡時只說例外——常態的那兩句組的摘要已經數過了。
 *
 * 兩邊都沒話說時**整個不畫**：空的 `<span>` 仍然是一個 flex 項目，會在檔名後面多撐一個 `gap-x-2`。
 */
function Facts({ file, summarised }: { file: LedgerFile; summarised: boolean }) {
  const { t } = useTranslation()
  const ledger = !summarised || file.status !== 'ok'

  if (!ledger && !saysPresence(file, summarised)) return null
  return (
    <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
      {ledger && (
        <>
          <Dot />
          <span className="label text-ink-dim">{t('media.files.ledger.label')}</span>
          <span className="text-ink">{t(`media.files.ledger.${file.status}`)}</span>
        </>
      )}
      <Presence file={file} summarised={summarised} />
    </span>
  )
}

/**
 * 「修正」那一顆與它就地展開的表單（`RematchForm`，與 `/review` 的對不到那一列同一個）。
 *
 * 表單收起之後焦點回到「修正」（取消與成功都是，同 `PlanEditor` 的「改」）：否則它落在一個已經
 * 不在的元素上，回到頁首。成功之後那一列多半整個換了（對不到的那一列消失），那時沒有「修正」
 * 可回，結果由上面那一句 `aria-live` 說。
 */
function RematchEntry({
  name,
  subject,
  actions,
  linked,
  initial,
  rematching,
}: {
  name: string
  subject: { ledger_id: number } | { job_file_id: number }
  actions: readonly LedgerFile['actions'][number][]
  linked: boolean
  initial?: Pick<LedgerFile, 'season' | 'episode_start' | 'episode_end'>
  rematching: Rematching
}) {
  const { t } = useTranslation()
  const [editing, setEditing] = useState(false)
  const trigger = useRef<HTMLButtonElement>(null)
  const returning = useRef(false)

  useEffect(() => {
    if (!editing && returning.current) {
      returning.current = false
      trigger.current?.focus()
    }
  }, [editing])

  function close() {
    returning.current = true
    setEditing(false)
  }

  if (!editing) {
    return (
      <button
        ref={trigger}
        type="button"
        className={COMPACT_BUTTON}
        aria-label={`${t('rematch.fix')} ${name}`}
        onClick={() => setEditing(true)}
      >
        {t('rematch.fix')}
      </button>
    )
  }
  return (
    <div className="w-full min-w-0">
      <RematchForm
        subject={subject}
        actions={actions}
        mediaKind={rematching.mediaKind}
        linked={linked}
        initial={initial}
        autoFocus
        onCancel={close}
        onDone={(said) => {
          close()
          rematching.onDone(said)
        }}
      />
    </div>
  )
}

/** 收起來的那幾行：每一格自己說出它是什麼，沒有欄頭時一串路徑說不出自己是目標還是來源。 */
function Labelled({ label, value }: { label: string; value: string }) {
  if (!value) return null
  return (
    <p className="value text-xs wrap-anywhere text-ink-dim">
      <span className="label mr-2 text-ink-dim">{label}</span>
      {value}
    </p>
  )
}

/**
 * 這一列要不要說 Jellyfin 那一格。字幕與特典不查（`presence` 是 `none`）；**在組裡時「已收錄」也不說**
 * ——那是常態，而組的摘要已經數過了（「Jellyfin 已收錄 28」）。另外兩種在組裡也留著，因為它們各自帶一個
 * 組數不出來的值：下一次什麼時候查、試了幾次。
 *
 * `Facts` 要先知道整行會不會是空的，所以這個判準單獨一份，不寫在 `Presence` 裡（M1.5 票 09b）。
 */
function saysPresence(file: LedgerFile, summarised: boolean): boolean {
  if (file.presence === 'none') return false
  return !(summarised && file.presence === 'found')
}

/**
 * 下一次反查的時間已經過了、排程那一輪（15 秒一次）還沒跑到。這時說成「4 秒前」是過去式（M4 票 103）：
 * 那一輪就要來了，說即將。
 */
function overdue(file: LedgerFile): boolean {
  return file.resolve_after !== null && new Date(file.resolve_after).getTime() <= Date.now()
}

/** Jellyfin 找到這個檔案了沒（要不要說由 `saysPresence` 決定）。 */
function Presence({ file, summarised }: { file: LedgerFile; summarised: boolean }) {
  const { t } = useTranslation()

  if (!saysPresence(file, summarised)) return null
  return (
    <>
      <Dot />
      {file.presence === 'found' ? (
        <span className="text-ink">{t('media.files.jellyfin.found')}</span>
      ) : file.presence === 'searching' ? (
        <span className="text-ink-dim">
          {overdue(file) ? (
            t('media.files.jellyfin.searchingDue')
          ) : (
            <>
              {t('media.files.jellyfin.searching')} <Timestamp at={file.resolve_after} />
            </>
          )}
        </span>
      ) : (
        <span className="text-ink">
          {t('media.files.jellyfin.lost', { count: file.resolve_attempts })}
        </span>
      )}
    </>
  )
}

/**
 * 「處置 × 季」分組。組照後端的順序（季號小的在前、沒有季號的殿後）；帳本對不上或 Jellyfin 找不到的組排到最前。
 * 正片在 S00 與 S01 是兩組：特別篇與正篇是兩件事（上面的 `actionLabel`）。
 */
function byDecision(files: readonly LedgerFile[]): RowGroup<LedgerFile>[] {
  return groupRows(
    files,
    (file) => `${file.action}:${file.season ?? ''}`,
    (file) => file.status !== 'ok' || file.presence === 'lost',
  )
}
