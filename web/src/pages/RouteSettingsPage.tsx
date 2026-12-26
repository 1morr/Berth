import { Fragment, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'

import { useFadingNote } from '../components/useFadingNote'

import {
  deleteRoute,
  recheckRoute,
  routeRefusalOf,
  routesQueryOptions,
  updateRoute,
  type ManagedRoute,
} from '../api/routes'
import type { RouteView } from '../api/schemas'
import { setupStatusQueryOptions } from '../api/setup'
import {
  PAGE_TITLE,
  Checkbox,
  Field,
  GhostButton,
  Notice,
  PrimaryButton,
} from '../components/controls'
import { Dot } from '../components/Dot'
import { RequestFailed } from '../components/RequestFailed'
import { RouteCheckList } from '../components/RouteCheckList'
import { SHARED_ROOT, type ExistingServices } from '../components/routeChecks'
import { RouteDelete, type RouteChange } from '../components/RouteDelete'
import { RouteRow } from '../components/RouteRow'
import { usageParts } from '../components/routeUsage'
import { SettingsTabs } from '../components/SettingsTabs'
import { AddRoute } from '../settings/AddRoute'
import { PROGRESS_INTERVAL_MS, refreshRoutes, useRecheckRoutes } from '../settings/recheckRoutes'
import { RecheckAllButton } from '../settings/RouteRecheck'
import { BerthVersion } from '../settings/SettingsFrame'

/**
 * Route 設定頁 `/settings/routes`（票 14、`docs/specs/m1/route-settings-shape.md`）。只有 admin 進得來。
 *
 * 每條 Route 一列，形狀與健康頁的 Route 列相同——同一件事不該有兩種畫法。**綠燈收起，紅燈或
 * 停用的就地展開**（使用者拍板）：需要人的那幾條不必再按一下才看得到斷在哪裡。
 */
export function RouteSettingsPage() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const recheckAll = useRecheckRoutes()
  // 全部重新檢查跑著的時候每 1.5 秒重讀：每一列照它跑到第幾條纜繩（M4 票 43 的進度）。
  const routes = useQuery({
    ...routesQueryOptions,
    refetchInterval: recheckAll.isPending ? PROGRESS_INTERVAL_MS : false,
  })
  // 刪掉的那一列連同它自己的訊息一起卸載，所以「已刪除」「已停用」由頁面這一層說（票 14a）。
  const [announcement, setAnnouncement] = useFadingNote()

  if (routes.isPending) {
    return <p className="px-6 py-8 text-sm text-ink-dim">{t('health.checking')}</p>
  }

  if (!routes.data) {
    return (
      <div className="px-6 py-8">
        <RequestFailed error={routes.error} lead={t('routes.readFailed')} />
      </div>
    )
  }

  function changed(route: RouteView, change: RouteChange) {
    setAnnouncement(
      change === 'deleted'
        ? t('routeSettings.delete.done', { name: route.name })
        : t('routeSettings.disable.done', { name: route.name }),
    )
    refreshRoutes(queryClient)
  }

  return (
    <div className="mx-auto w-full max-w-3xl px-6 py-8">
      <SettingsTabs />
      <h1 className={`mt-6 ${PAGE_TITLE}`}>{t('routeSettings.title')}</h1>
      <p className="mt-2 max-w-prose text-sm text-ink-dim">{t('routeSettings.lede')}</p>
      {/* 先在畫面上、內容再換：`aria-live` 區塊要在變化之前就存在，螢幕閱讀器才念得到。 */}
      <p aria-live="polite" className="mt-2 max-w-prose text-sm text-ink">
        {announcement}
      </p>

      {routes.data.length === 0 ? (
        <p className="mt-6 max-w-prose text-sm text-ink-dim">{t('routeSettings.empty')}</p>
      ) : (
        <>
          <RecheckAll count={routes.data.length} recheck={recheckAll} />
          <ul className="mt-6 grid gap-3">
            {routes.data.map((row) => (
              <li key={row.route.id} className="min-w-0">
                <ManagedRouteRow row={row} onChanged={(change) => changed(row.route, change)} />
              </li>
            ))}
          </ul>
        </>
      )}

      <AddRoute onCreated={() => refreshRoutes(queryClient)} />
      <BerthVersion />
    </div>
  )
}

/**
 * 「全部重新檢查」（M4 票 59）：換了一台 qBittorrent 之後，不必逐條展開、逐條按（審計 S4 的 6 次點擊）。
 * 按下去會做的事先說出來（票 03 第 1 條）；跑完的那一句給全綠時的回饋——纜繩列一個字都不會變。
 */
function RecheckAll({
  count,
  recheck,
}: {
  count: number
  recheck: ReturnType<typeof useRecheckRoutes>
}) {
  const { t } = useTranslation()
  return (
    <div className="mt-6 grid gap-2">
      <div>
        <RecheckAllButton recheck={recheck} />
      </div>
      <p className="max-w-prose text-xs text-ink-dim">{t('routeSettings.recheckAllHint')}</p>
      <p aria-live="polite" className="text-xs text-ink-dim">
        {recheck.isSuccess ? t('routeSettings.recheckedAll', { count }) : ''}
      </p>
      {recheck.isError && (
        <RequestFailed error={recheck.error} lead={t('routeSettings.recheckFailed')} />
      )}
    </div>
  )
}

/**
 * 一條 Route：列本身與精靈、健康頁共用（`RouteRow`，M4 票 08）。紅燈或停用的就地展開（使用者拍板）。
 */
function ManagedRouteRow({
  row,
  onChanged,
}: {
  row: ManagedRoute
  onChanged: (change: RouteChange) => void
}) {
  const { t } = useTranslation()
  const { route } = row

  return (
    <RouteRow
      route={route}
      attention={route.health === 'failed' || !route.enabled}
      expandLabel={t('routeSettings.manage')}
      collapseLabel={t('routeSettings.collapse')}
      extra={
        <span className="flex flex-wrap items-center gap-x-2 text-xs text-ink-dim">
          {usageParts(t, row).map((part, index) => (
            <Fragment key={part}>
              {index > 0 && <Dot />}
              <span className="value">{part}</span>
            </Fragment>
          ))}
        </span>
      }
    >
      <div className="grid gap-6">
        <RouteEditor route={route} />
        <RouteChecks route={route} />
        <RouteDelete
          route={route}
          usage={row}
          onDelete={() => deleteRoute(route.id)}
          // 送的是**存下來的**名稱：上面表單裡還沒存的編輯不該跟著這一顆出去（票 14a）。
          onDisable={() => updateRoute(route.id, { name: route.name, enabled: false })}
          onChanged={onChanged}
        />
      </div>
    </RouteRow>
  )
}

/**
 * 哪幾台是使用者自己的（M4 票 36）：掛載補法要給那一台的版本——在原本那一份多加一條 `/data`，compose 與
 * `docker run` 各一種寫法。讀不到（還沒載完、失敗）就是套件內那一份。
 */
function useExisting(): ExistingServices | undefined {
  const status = useQuery(setupStatusQueryOptions)
  if (!status.data) return undefined
  const yours = (kind: 'jellyfin' | 'qbittorrent') =>
    status.data.services.some((row) => row.kind === kind && row.origin === 'existing')
  return {
    jellyfin: yours('jellyfin'),
    qbittorrent: yours('qbittorrent'),
    root: SHARED_ROOT,
    host: status.data.host_data_root,
  }
}

/**
 * 每一條纜繩與「重新檢查」。只是診斷：不動啟用（管理員可能是故意停用它的），紅燈修好之後要用它，
 * 在上面明確地勾啟用再儲存一次。開頁不自動檢查——那一輪會建分類、寫探測檔（票 10 的決定）。
 */
function RouteChecks({ route }: { route: RouteView }) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const existing = useExisting()
  const recheck = useMutation({
    mutationFn: () => recheckRoute(route.id),
    onSettled: () => refreshRoutes(queryClient),
  })

  return (
    <div className="grid gap-3">
      <RouteCheckList route={route} busy={recheck.isPending} existing={existing} />
      <div>
        <GhostButton type="button" busy={recheck.isPending} onClick={() => recheck.mutate()}>
          {recheck.isPending ? t('routeSettings.rechecking') : t('routeSettings.recheck')}
        </GhostButton>
      </div>
      {/* 全綠時重跑一次，纜繩列一個字都不會變：沒有這一句就沒有回饋（票 14a）。 */}
      <p aria-live="polite" className="text-xs text-ink-dim">
        {recheck.isSuccess ? t('routeSettings.rechecked') : ''}
      </p>
      {recheck.isError && (
        <RequestFailed error={recheck.error} lead={t('routeSettings.recheckFailed')} />
      )}
    </div>
  )
}

/**
 * 名稱與啟用（使用者拍板：建立之後只改得了這兩個）。
 *
 * 儲存一定重跑每一條纜繩（票 14）。**從停用到啟用而檢查是紅的**，後端回 409 `route_unhealthy`：
 * 名稱照樣存下，勾選框退回停用，並指向下面紅的那一條——那一條就是這一列展開著的原因。
 */
function RouteEditor({ route }: { route: RouteView }) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const [name, setName] = useState(route.name)
  const [enabled, setEnabled] = useState(route.enabled)
  const [blank, setBlank] = useState(false)
  // 存下來的啟用狀態從別處變了（下面的一鍵停用、另一個分頁）：勾選框跟著它走，否則下一次儲存
  // 會把它打開回去（票 14a）。在 render 裡對齊而不是 effect：React 文件「prop 變了時調整 state」。
  const [savedEnabled, setSavedEnabled] = useState(route.enabled)
  if (savedEnabled !== route.enabled) {
    setSavedEnabled(route.enabled)
    setEnabled(route.enabled)
  }

  const save = useMutation({
    mutationFn: () => updateRoute(route.id, { name: name.trim(), enabled }),
    onError: () => setEnabled(route.enabled),
    onSettled: () => refreshRoutes(queryClient),
  })
  const refusal = routeRefusalOf(save.error)
  // 兩個欄位都回到存下來的值就沒有東西要存了。這一顆與空白名稱那一條（票 02b「按鈕永遠按得下去，
  // 說不行的是欄位自己」）不同級：那是填錯，這是沒東西可做——而按下去的代價是真的跑一輪每一條纜繩
  // （建分類、寫探測檔）。設定表單存到沒動過就變灰是通行慣例（GitHub repo settings、Linear）。
  const dirty = name.trim() !== route.name || enabled !== route.enabled

  return (
    <form
      noValidate
      className="grid gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        // 空白的名稱不打 API：說不行的是欄位自己（票 02b 的規則），按鈕永遠按得下去。
        if (!name.trim()) {
          setBlank(true)
          return
        }
        setBlank(false)
        save.mutate()
      }}
    >
      <div className="grid gap-4 sm:max-w-md">
        <Field
          label={t('routeSettings.edit.name')}
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={blank ? t('routeSettings.edit.nameRequired') : undefined}
        />
        <Checkbox
          label={t('routeSettings.edit.enabled')}
          hint={t('routeSettings.edit.enabledHint')}
          checked={enabled}
          onChange={setEnabled}
        />
      </div>
      <p className="max-w-prose text-xs text-ink-dim">{t('routeSettings.edit.identity')}</p>

      <div className="grid gap-3 sm:max-w-xs">
        <PrimaryButton type="submit" busy={save.isPending} disabled={!dirty}>
          {save.isPending ? t('routeSettings.edit.saving') : t('routeSettings.edit.save')}
        </PrimaryButton>
        {/* 按下去會做的事要先說出來：每一條纜繩會重跑一次（票 03 第 1 條）。 */}
        <p className="max-w-prose text-xs text-ink-dim">{t('routeSettings.edit.saveRechecks')}</p>
      </div>
      <p aria-live="polite" className="text-xs text-ink-dim">
        {save.isSuccess ? t('routeSettings.edit.saved') : ''}
      </p>

      {save.isError &&
        (refusal?.reason === 'route_unhealthy' ? (
          <Notice signal="blocked" label={t('common.failed')}>
            {t('routeSettings.edit.unhealthy')}
          </Notice>
        ) : (
          // 後端沒給理由的那一支（M4 票 90）：照請求為什麼沒成說。
          <RequestFailed error={save.error} lead={t('routeSettings.edit.failed')} />
        ))}
    </form>
  )
}
