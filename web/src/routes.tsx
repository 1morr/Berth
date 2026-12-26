import type { QueryClient } from '@tanstack/react-query'
import {
  Outlet,
  createRootRouteWithContext,
  createRoute,
  isRedirect,
  redirect,
  type ParsedLocation,
} from '@tanstack/react-router'

import { meQueryOptions, type Me } from './api/auth'
import { ApiError } from './api/client'
import { healthQueryOptions } from './api/health'
import { isListFilter, type ListFilter } from './api/jobs'
import {
  inventoriesQueryOptions,
  isInventoryFilter,
  type InventoryFilter,
  type WallSearch,
} from './api/inventory'
import { destination } from './auth/destination'
import { AgentProvider } from './agent/AgentProvider'
import { AppShell } from './AppShell'
import { DiscoverPage } from './pages/DiscoverPage'
import { HealthPage } from './pages/HealthPage'
import { IssuesPage } from './pages/IssuesPage'
import { ReviewPage } from './pages/ReviewPage'
import { JobDetailPage } from './pages/JobDetailPage'
import { JobsPage } from './pages/JobsPage'
import { KeepingUpPage } from './pages/KeepingUpPage'
import { InventoryPage } from './pages/InventoryPage'
import { InventoryPageRoute } from './pages/InventoryPageRoute'
import { IndexerSettingsPage } from './pages/IndexerSettingsPage'
import { JellyfinSettingsPage } from './pages/JellyfinSettingsPage'
import { LoginPage } from './pages/LoginPage'
import { MediaRoute } from './pages/MediaRoute'
import { NotifySettingsPage } from './pages/NotifySettingsPage'
import { AiSettingsPage } from './pages/AiSettingsPage'
import { RunPage } from './pages/RunPage'
import { UsagePage } from './pages/UsagePage'
import { QbittorrentSettingsPage } from './pages/QbittorrentSettingsPage'
import { RouteSettingsPage } from './pages/RouteSettingsPage'
import { RssPage } from './pages/RssPage'
import { SchedulePage } from './pages/SchedulePage'
import { WeeklyPage } from './pages/WeeklyPage'
import { SetupPage } from './pages/SetupPage'
import { stepOf } from './setup/navigation'
import { TmdbSettingsPage } from './pages/TmdbSettingsPage'

interface RouterContext {
  queryClient: QueryClient
}

interface LoginSearch {
  /** 登入後要回去的站內路徑。 */
  redirect?: string
  /** 是被踢出來的，不是第一次來。false 不寫進網址，第一次來的網址就只是 `/login`。 */
  expired?: boolean
}

// 根路由不畫任何 chrome：精靈與登入都是整頁的，不套 app shell。
// 側面板的開關與對話放在根路由：每一頁各自包一層 `AppShell`，換頁時它重掛（M5 票 12）。
const rootRoute = createRootRouteWithContext<RouterContext>()({
  component: () => (
    <AgentProvider>
      <Outlet />
    </AgentProvider>
  ),
})

/**
 * setup 未完成時任何頁面都導向精靈（plan §9.3、票 05 驗收）。
 *
 * 問的是 `GET /health` 而不是 `setup/status`：精靈跑完之後 `setup/*` 只有管理員進得去，
 * 而這個決定必須在**還沒有人登入**時就做得出來（票 07）。
 * 後端連不上時不導向：那是健康問題，該讓目的地自己顯示錯誤，而不是把人丟到精靈。
 */
async function isSetupComplete(queryClient: QueryClient) {
  return (await wizardGate(queryClient)).completed
}

/**
 * 精靈的兩個位元（`GET /health`）：跑完了沒、擁有者成立了沒（M4 票 06）。擁有者成立之後精靈
 * 要登入——這個決定同樣要在還沒有人登入時做得出來。問不到後端時當成兩者都是，理由同上。
 */
async function wizardGate(queryClient: QueryClient) {
  try {
    const health = await queryClient.ensureQueryData(healthQueryOptions)
    return { completed: health.setup_completed, owned: health.owner_established }
  } catch (error) {
    if (isRedirect(error)) throw error
    return { completed: true, owned: true }
  }
}

/**
 * 目前登入的人。cookie 是 httpOnly 的，只能問後端（票 07）。
 *
 * 三種結果各有各的處置：有人（回它）、401（回 `null`，該導向 `/login`）、
 * 其他錯誤（丟出去，代表後端有問題而不是沒登入）。
 */
async function readSession(queryClient: QueryClient): Promise<Me | null> {
  try {
    // `fetchQuery` 而不是 `ensureQueryData`：後者只要快取裡有值就直接回，**不會重抓**
    // （實測 @tanstack/query-core 5.102）。門禁靠它的話，session 在使用中失效之後
    // 每一次前端導航都會拿舊的 `me` 放行，永遠導不到 `/login`。
    return await queryClient.fetchQuery(meQueryOptions)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      // 別讓頁首繼續顯示一個已經失效的人。
      queryClient.removeQueries({ queryKey: meQueryOptions.queryKey })
      return null
    }
    throw error
  }
}

/**
 * 沒有 session 就導向 `/login`。回 `null` 代表問不到後端——那是健康問題，
 * 讓目的地自己顯示錯誤，不要把人丟到登入頁。
 */
async function requireSession(
  queryClient: QueryClient,
  location: ParsedLocation,
): Promise<Me | null> {
  // 這一輪之前畫面上就有人 → 他是被踢出來的，而不是第一次來。這是唯一分得出來的辦法。
  const wasSignedIn = queryClient.getQueryData(meQueryOptions.queryKey) !== undefined
  let me: Me | null
  try {
    me = await readSession(queryClient)
  } catch (error) {
    if (isRedirect(error)) throw error
    return null
  }
  if (me === null) {
    // 打開 Berth 的網址本身就是 `/`，那不是「要回探索頁」，登入後照預設落地（`destination`）。
    // 用到一半被踢出來的不一樣：他原本就在那一頁，登入後回去。
    const search: LoginSearch =
      wasSignedIn || location.href !== '/' ? { redirect: location.href } : {}
    if (wasSignedIn) search.expired = true
    throw redirect({ to: '/login', search })
  }
  return me
}

/**
 * 精靈跑完之後的每一頁共用的門禁：沒跑完就先去跑，跑完了就要有 session。
 *
 * 精靈那一頁不用它——它在「沒跑完」時是留下來而不是導走，那是相反的分支。
 */
async function requireSignedInPage(
  queryClient: QueryClient,
  location: ParsedLocation,
): Promise<Me | null> {
  if (!(await isSetupComplete(queryClient))) throw redirect({ to: '/setup' })
  return await requireSession(queryClient, location)
}

/** 現在有人登入嗎。問不到後端時當成沒有——那時該讓他看得到登入表單。 */
async function signedIn(queryClient: QueryClient): Promise<boolean> {
  try {
    return (await readSession(queryClient)) !== null
  } catch {
    return false
  }
}

/**
 * 健康頁的 search。`denied` 是「你剛剛被擋下來了」——一般使用者按到 `/settings/*` 的深連結時
 * 換了一頁，畫面總要說出為什麼（票 03 第 14 條）。形狀照登入頁的 `expired` 那一條慣例。
 */
interface HealthSearch {
  denied?: boolean
}

/** 設定頁從哪裡來：精靈跑完之後打開 `/setup` 被帶過來的是 `setup`（M4 票 60）。 */
interface SettingsSearch {
  from?: 'setup'
}

/** 精靈畫面上的那一頁（M4 票 30）。沒寫或不是精靈的一頁就是 `undefined`，頁面以後端那一步補上。 */
interface SetupSearch {
  step?: number
}

const setupRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/setup',
  validateSearch: (search: Record<string, unknown>): SetupSearch => ({ step: stepOf(search.step) }),
  /**
   * 擁有者成立之前匿名開放——那時候還沒有人登入得了；成立之後要有 session，沒有就去登入頁、
   * 登入之後回到這裡（M4 票 06）。**精靈只管第一次**（票 06i，使用者拍板）：跑完之後打開它的
   * 管理員被帶到設定頁，改東西在那裡；一般使用者回首頁。
   */
  beforeLoad: async ({ context, location }) => {
    const gate = await wizardGate(context.queryClient)
    if (!gate.completed) {
      if (gate.owned) await requireSession(context.queryClient, location)
      return
    }
    const me = await requireSession(context.queryClient, location)
    if (me !== null && me.role !== 'admin') throw redirect({ to: '/' })
    // 第一個設定分頁，帶著「從精靈來的」：那一頁多說一句精靈已經完成（M4 票 60，審計 P2-8）。
    throw redirect({ to: '/settings/jellyfin', search: { from: 'setup' } })
  },
  component: SetupPage,
})

const loginRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/login',
  validateSearch: (search: Record<string, unknown>): LoginSearch => {
    const parsed: LoginSearch = {}
    if (typeof search.redirect === 'string') parsed.redirect = search.redirect
    if (search.expired === true || search.expired === 'true') parsed.expired = true
    return parsed
  },
  beforeLoad: async ({ context, search }) => {
    // 擁有者還沒成立就還沒有身分來源，這一頁不該存在；成立之後精靈跑到一半的人從這裡回精靈。
    const gate = await wizardGate(context.queryClient)
    if (!gate.completed && !gate.owned) throw redirect({ to: '/setup' })
    // 已經登入的人不必再看一次表單。
    if (await signedIn(context.queryClient)) {
      throw redirect({ href: await destination(context.queryClient, search.redirect) })
    }
  },
  component: LoginPage,
})

/**
 * 首頁是探索頁（plan §7、票 03）。票 10 的「先導向 `/health`」到此為止——Berth 平常
 * 是找東西的地方，不是看它有沒有壞的地方。
 */
const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: () => (
    <AppShell>
      <DiscoverPage />
    </AppShell>
  ),
})

/**
 * Media 詳情 `/media/:id`（票 04）。探索牆的每一格連到這裡。
 *
 * `mediaId` 是 `tv:120089` / `movie:1241982`——冒號在路徑段裡是合法字元，而認不得的字串
 * 由後端回一個 `not_found` 的理由，不是 404 頁：使用者手打錯網址時該看到「TMDB 上沒有
 * 這部作品」加一條回探索頁的路，而不是一片空白。
 */
const mediaRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/media/$mediaId',
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: MediaRoute,
})

/**
 * 媒體庫 `/library`（票 13、M1.5 票 03）：直接落在第一個媒體庫——這位使用者在 Jellyfin 排在最前面的那一個。
 *
 * 一個都沒有、問不到後端或問不到 Jellyfin 時留在這裡，由頁面自己說原因與下一步——導向一個不存在的
 * id 只會多一次 404。
 */
const inventoryIndexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/library',
  beforeLoad: async ({ context, location }) => {
    if ((await requireSignedInPage(context.queryClient, location)) === null) return
    try {
      const libraries = await context.queryClient.fetchQuery(inventoriesQueryOptions)
      const first = libraries[0]
      if (first) throw redirect({ to: '/library/$libraryId', params: { libraryId: first.id } })
    } catch (error) {
      if (isRedirect(error)) throw error
    }
  },
  component: () => (
    <AppShell>
      <InventoryPage libraryId={null} page={1} />
    </AppShell>
  ),
})

interface InventorySearch extends WallSearch {
  /** 第幾頁（1 起算）。第 1 頁不寫進網址。 */
  page?: number
  /** 待審 / Unmatched。沒帶就是全部——`false` 與空字串一樣不寫進網址。只有 admin 看得到（M2 票 14）。 */
  filter?: InventoryFilter
}

/**
 * 網址上的類型或年份（M1.5 票 06）。一個值或一串都收（`?years=2020` 被解析成數字，不是陣列），
 * 去掉重複並排好：勾選的先後不同，網址與快取鍵仍是同一個。
 */
function listOf<T extends string | number>(value: unknown, keep: (item: unknown) => item is T) {
  const items = (Array.isArray(value) ? value : [value]).filter(keep)
  return [...new Set(items)].sort((a, b) =>
    typeof a === 'number' && typeof b === 'number' ? a - b : String(a) < String(b) ? -1 : 1,
  )
}

const isGenre = (item: unknown): item is string => typeof item === 'string' && item !== ''
const isYear = (item: unknown): item is number => Number.isInteger(item)

/**
 * 一個 Jellyfin 媒體庫的牆（M1.5 票 03，取代票 13 的 `/library/:routeSlug`）。瀏覽不是管理動作，
 * 一般使用者也進得來（brief §11）；看得到哪幾個媒體庫由後端對 Jellyfin 的允許清單決定。
 */
const inventoryRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/library/$libraryId',
  // **每一格都寫回去，驗不過的寫 `undefined`**：根路由不驗網址，子路由拿到的是根的原樣與這裡的結果合起來，
  // 少寫一格那一格的原樣就漏到 `useSearch`（M1.5 票 11 實測 `filter="nonsense"`，票 13 修）。
  validateSearch: (search: Record<string, unknown>): InventorySearch => {
    const page = Number(search.page)
    const genres = listOf(search.genres, isGenre)
    const years = listOf(search.years, isYear)
    return {
      page: Number.isInteger(page) && page > 1 ? page : undefined,
      filter: isInventoryFilter(search.filter) ? search.filter : undefined,
      // 排序鍵只認形狀：選單是每個媒體庫自己的，頁面拿到媒體庫之後才對（`wallQuery`）。
      sort: typeof search.sort === 'string' && search.sort !== '' ? search.sort : undefined,
      order: search.order === 'Descending' ? search.order : undefined,
      genres: genres.length > 0 ? genres : undefined,
      years: years.length > 0 ? years : undefined,
      // 手打的 `?q=2020` 被 TanStack 讀成數字；它仍然是一段名字。
      q:
        (typeof search.q === 'string' || typeof search.q === 'number') && String(search.q).trim()
          ? String(search.q)
          : undefined,
    }
  },
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: InventoryPageRoute,
})

/** `/jobs` 的網址參數（M4 票 04）。預設的篩選（在路上）與第 1 頁都不寫進網址。 */
interface JobsSearch {
  filter?: Exclude<ListFilter, 'active'>
  page?: number
}

/**
 * 下載列表 `/jobs`（票 09）。送單之後去的地方。
 *
 * 一般使用者也進得來：送單本來就是他做的事（brief §11），而這一頁是它的結果。
 */
const jobsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/jobs',
  // 每一格都寫回去，驗不過的寫 `undefined`（媒體庫那一條的同一個理由）。
  validateSearch: (search: Record<string, unknown>): JobsSearch => {
    const page = Number(search.page)
    return {
      filter: isListFilter(search.filter) && search.filter !== 'active' ? search.filter : undefined,
      page: Number.isInteger(page) && page > 1 ? page : undefined,
    }
  },
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: () => (
    <AppShell>
      <JobsPage />
    </AppShell>
  ),
})

/**
 * Job 詳情 `/jobs/:hash`（M2 票 12）。守衛與 `/jobs` 相同：一般使用者也進得來，他看得到自己的下載
 * （brief §11）；頁上哪幾顆動作給誰由頁面決定，擋住的那一條在後端的門禁。
 *
 * 認不得的 hash 由頁面畫空狀態（後端回 404），不是路由層的 404 頁——貼錯網址的人要看到的是
 * 「可能打錯了，或已經刪除並清除紀錄」加一條回下載列表的路。
 */
const jobDetailRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/jobs/$hash',
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: function JobDetailRoute() {
    const { hash } = jobDetailRoute.useParams()
    return (
      <AppShell>
        <JobDetailPage hash={hash} />
      </AppShell>
    )
  },
})

/**
 * 待處理 `/issues`（M2 票 05）。
 *
 * **只有管理員**（plan §6，2026-09-22 拍板）：修正與對帳都是 admin 的事。後端的規則在門禁
 * （`api/gate.py` 的 `ADMIN_PREFIXES`），這裡的導向只是讓一般使用者不必看到一頁 403——
 * 前端隱藏不是安全機制。
 */
const issuesRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/issues',
  beforeLoad: ({ context, location }) => requireAdminPage(context, location),
  component: () => (
    <AppShell>
      <IssuesPage />
    </AppShell>
  ),
})

/**
 * 審核佇列 `/review`（M2 票 06）。與 `/issues` 同一個規則：**只有管理員**（plan §6、brief §11）。
 * `user` 停在待審核的下載只能等，那一句話在 `/jobs` 與 Media 詳情，不在這裡。
 */
const reviewRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/review',
  beforeLoad: ({ context, location }) => requireAdminPage(context, location),
  component: () => (
    <AppShell>
      <ReviewPage />
    </AppShell>
  ),
})

/**
 * RSS `/rss`（M3 票 08，`docs/specs/m3/rss-shape.md`）。與 `/issues` 同一個規則：**只有管理員**
 * （後端 `ADMIN_PREFIXES` 的 `/rss`）——聚合 feed 的網址帶 token，綁定會替整個家送單。
 */
const rssRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/rss',
  beforeLoad: ({ context, location }) => requireAdminPage(context, location),
  component: () => (
    <AppShell>
      <RssPage />
    </AppShell>
  ),
})

/** `/schedule` 的網址參數（M5.5 票 19）：預設的今天與全部列都不寫進網址。 */
interface ScheduleSearch {
  day?: string
  subscribed?: true
}

const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/

/**
 * 時間表 `/schedule`（M5.5 票 09，`docs/specs/m5.5/schedule-shape.md`）：「新番」區塊的第一頁，**每個人**
 * 都進得來（找新番不是管理動作）。卡片只帶狀態類別，字幕組與 Feed 在只有管理員的 `/rss`。
 */
const scheduleRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/schedule',
  // 窄版選的那一天與「只看已訂閱」寫進網址：點卡片進作品頁、再回上一頁時還在（M5.5 票 19）。
  // 日子只驗形狀，不在這一週的由頁面退回今天（週界要等讀到時間表才知道）。
  validateSearch: (search: Record<string, unknown>): ScheduleSearch => ({
    day: typeof search.day === 'string' && ISO_DAY.test(search.day) ? search.day : undefined,
    // 手打的 `?subscribed=true` 被讀成布林；字串的也收（同 `/login` 的 `expired`）。
    subscribed: search.subscribed === true || search.subscribed === 'true' ? true : undefined,
  }),
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: () => (
    <AppShell>
      <SchedulePage />
    </AppShell>
  ),
})

/**
 * 追更 `/schedule/tracking`（M5.5 票 12，`docs/specs/m5.5/tracking-shape.md`）：「新番」區塊的第二頁，**只有
 * 管理員**（後端 `ADMIN_PREFIXES` 的 `/schedule/tracking`）——一列寫著字幕組與卡住的下載。
 */
const keepingUpRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/schedule/tracking',
  beforeLoad: ({ context, location }) => requireAdminPage(context, location),
  component: () => (
    <AppShell>
      <KeepingUpPage />
    </AppShell>
  ),
})

/** 管理員才進得來的頁面的守衛（`/issues`、`/review`、`/rss`、`/schedule/tracking`、`/weekly`）；後端同時回 403。 */
async function requireAdminPage(context: { queryClient: QueryClient }, location: ParsedLocation) {
  const me = await requireSignedInPage(context.queryClient, location)
  if (me !== null && me.role !== 'admin')
    throw redirect({ to: '/health', search: { denied: true } })
}

/**
 * 週報 `/weekly`（最新一週）與 `/weekly/$reportId`（某一週）（M4 票 131）。與 `/issues` 同一個規則：
 * **只有管理員**（後端 `ADMIN_PREFIXES` 的 `/weekly`）。Discord 摘要的連結是 `/weekly/{id}`
 * （`berth/services/deeplink.py` 的 `WEEKLY_PAGE`），所以第二條路徑不能改名。
 */
const weeklyRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/weekly',
  beforeLoad: ({ context, location }) => requireAdminPage(context, location),
  component: () => (
    <AppShell>
      <WeeklyPage />
    </AppShell>
  ),
})

const weeklyReportRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/weekly/$reportId',
  beforeLoad: ({ context, location }) => requireAdminPage(context, location),
  component: function WeeklyReportRoute() {
    const { reportId } = weeklyReportRoute.useParams()
    return (
      <AppShell>
        <WeeklyPage reportId={reportId} />
      </AppShell>
    )
  },
})

const healthRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/health',
  validateSearch: (search: Record<string, unknown>): HealthSearch =>
    search.denied === true || search.denied === 'true' ? { denied: true } : {},
  /** 診斷是唯讀資訊，一般使用者也看得到（brief §11）。動作在 `/settings/*`。 */
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: () => (
    <AppShell>
      <HealthPage />
    </AppShell>
  ),
})

/**
 * `/settings` 本身沒有頁面，落在第一個分頁（票 14a；票 06i 起第一個是 Jellyfin，照泊位板的順序）。
 * 頁首的「設定」連到這裡，所以每個設定頁上它都是當前頁；守衛由目的地那一頁自己做。
 */
const settingsIndexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/settings',
  // 一般使用者的設定只有通知那一頁（M4 票 125）。
  beforeLoad: async ({ context, location }) => {
    const me = await requireSignedInPage(context.queryClient, location)
    throw redirect({ to: me?.role === 'admin' ? '/settings/jellyfin' : '/settings/notifications' })
  },
})

/**
 * 改設定是管理員的事（brief §11，後端同時回 403）；這裡的導向只是讓一般使用者不必看到一頁 403。
 * 五個泊位分頁同一道門（票 06i），所以寫一次。**通知例外**（M4 票 125）：每個人都有自己的那一半
 * （Discord ID、要收的種類），bot 那一半由頁面照角色收起來、後端的 `/settings/notifications` 照樣 403。
 */
function settingsRoute(
  path: `/settings/${string}`,
  Page: () => React.JSX.Element,
  { everyone = false }: { everyone?: boolean } = {},
) {
  return createRoute({
    getParentRoute: () => rootRoute,
    path,
    validateSearch: (search: Record<string, unknown>): SettingsSearch =>
      search.from === 'setup' ? { from: 'setup' } : {},
    beforeLoad: async ({ context, location }) => {
      const me = await requireSignedInPage(context.queryClient, location)
      if (!everyone && me !== null && me.role !== 'admin')
        throw redirect({ to: '/health', search: { denied: true } })
    },
    component: () => (
      <AppShell>
        <Page />
      </AppShell>
    ),
  })
}

const jellyfinSettingsRoute = settingsRoute('/settings/jellyfin', JellyfinSettingsPage)
const qbittorrentSettingsRoute = settingsRoute('/settings/qbittorrent', QbittorrentSettingsPage)
/** Route 設定頁（票 14）。 */
const routeSettingsRoute = settingsRoute('/settings/routes', RouteSettingsPage)
const indexerSettingsRoute = settingsRoute('/settings/indexers', IndexerSettingsPage)
const tmdbSettingsRoute = settingsRoute('/settings/tmdb', TmdbSettingsPage)
/** 通知不是泊位，不進 `BERTHS`；每一位登入的人都進得來（M4 票 125）。 */
const notifySettingsRoute = settingsRoute('/settings/notifications', NotifySettingsPage, {
  everyone: true,
})
/** AI provider（M5 票 09）：不是泊位，只有管理員。 */
const aiSettingsRoute = settingsRoute('/settings/ai', AiSettingsPage)
/** AI 用量（M5 票 21）：花的是管理員設的 key，只有管理員。 */
const usageSettingsRoute = settingsRoute('/settings/usage', UsagePage)

/**
 * 一輪的步驟（M5 票 21）：側面板每一則回覆連過來。登入就進得來，後端只給這個人自己的
 * （管理員看得到全部），別人的是 404 `run_missing`。
 */
const runRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/agent/runs/$runId',
  beforeLoad: async ({ context, location }) => {
    await requireSignedInPage(context.queryClient, location)
  },
  component: function RunRoute() {
    const { runId } = runRoute.useParams()
    return (
      <AppShell>
        <RunPage runId={runId} />
      </AppShell>
    )
  },
})

export const routeTree = rootRoute.addChildren([
  indexRoute,
  healthRoute,
  issuesRoute,
  reviewRoute,
  rssRoute,
  scheduleRoute,
  keepingUpRoute,
  weeklyRoute,
  weeklyReportRoute,
  jobsRoute,
  jobDetailRoute,
  inventoryIndexRoute,
  inventoryRoute,
  loginRoute,
  mediaRoute,
  jellyfinSettingsRoute,
  qbittorrentSettingsRoute,
  routeSettingsRoute,
  indexerSettingsRoute,
  tmdbSettingsRoute,
  notifySettingsRoute,
  aiSettingsRoute,
  usageSettingsRoute,
  runRoute,
  settingsIndexRoute,
  setupRoute,
])
