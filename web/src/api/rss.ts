import { queryOptions } from '@tanstack/react-query'

import { apiDelete, apiGet, apiPost, apiPut } from './client'
import { parseRefusal, type ReasonSet } from './refusal'
import type { Schemas } from './schemas'

/** 一個 Feed（`berth/api/rss.py` 的 `FeedOut`）。 */
export type Feed = Schemas['FeedOut']

/** 輪詢間隔的一個檔位（秒）：後端 `models.rss.FEED_INTERVALS` 經 OpenAPI 的 `enum` 到這裡（M4 票 109）。 */
export type FeedInterval = Schemas['FeedIntervalIn']['interval_sec']

/** 劇集、電影各一條 Route 的 id（M4 票 105）：Feed 的兩格、RSS Series 的 `feed_routes`。 */
export type KindRoutes = Schemas['KindRoutesOut']

/** 選或改 Feed 的兩條 Route 的結果：那一列，與當場綁上的數量。 */
export type FeedRoutesOutcome = Schemas['FeedRoutesOut']

/** 一個 RSS Series。`media_id` 是 `null` 就是待綁定。 */
export type RssSeries = Schemas['SeriesOut']

/** 自動綁定的一條理由（`domain.BindReason`，票 09）：code 加不翻譯的參數。 */
export type BindReason = Schemas['BindReasonOut']

/** `domain.BindReasonCode`。 */
export type BindReasonCode = Schemas['BindReasonCode']

/** 待綁定那一列給人一鍵選的作品。 */
export type Candidate = Schemas['CandidateOut']

/** 一筆 Feed Item。 */
export type FeedItem = Schemas['ItemOut']

/** 一筆 Item 為什麼沒送出去（`domain.SkipReason`，票 10）：code 加不翻譯的參數。 */
export type SkipReason = Schemas['SkipReasonOut']

/** 全域那一層的排除條件（`settings.rss`）。 */
export type Exclusions = Schemas['ExclusionsOut']

/** 一輪輪詢的結果。 */
export type PollOutcome = Schemas['PollOut']

/** 新 Feed 第一輪選了哪一個（票 11）。 */
export type PrimeMode = Schemas['PrimeMode']

/** 選完第一輪的結果。 */
export type PrimeOutcome = Schemas['PrimeOut']

/** 一次性 RSS 連結讀到的那一份（票 18）。 */
export type Oneshot = Schemas['OneshotOut']

/** 一次性 RSS 連結的一筆：送單要的那幾格，加上解析結果與「已經有了」。 */
export type OneshotItem = Schemas['OneshotItemOut']
export type ExcludedCount = Schemas['ExcludedCountOut']

/** Mikan 搜尋頁上的一個番組（票 19）。 */
export type BangumiHit = Schemas['BangumiHitOut']

/** 一個 Mikan 番組與它的字幕組（票 19）。 */
export type Bangumi = Schemas['BangumiOut']

/** 番組頁上的一個字幕組。 */
export type Subgroup = Schemas['SubgroupOut']
export type SearchSubgroup = Schemas['SearchSubgroupOut']

/** 訂閱 Mikan 番組 × 字幕組的結果：Feed 與綁好的 RSS Series。 */
export type Subscription = Schemas['SubscriptionOut']

/** `berth/domain/enums.py` 的 `RssRefusal`。 */
type RssRefusal = Schemas['RssRefusal']

/** 執行期認得的那幾種。**少一種或多一種都是編譯錯誤**（同 `api/issues.ts`）。 */
const REASONS: ReasonSet<RssRefusal> = {
  feed_missing: true,
  feed_unsupported: true,
  feed_duplicate: true,
  series_missing: true,
  series_bound: true,
  media_missing: true,
  route_missing: true,
  route_disabled: true,
  route_kind_mismatch: true,
  route_required: true,
  rule_invalid: true,
  feed_primed: true,
  feed_unreachable: true,
  feed_unread: true,
  feed_not_rss: true,
  item_missing: true,
  item_not_excluded: true,
  series_unbound: true,
  feed_unprimed: true,
  interval_unsupported: true,
  bangumi_not_found: true,
  bangumi_without_subgroups: true,
  subgroup_not_found: true,
  subgroups_not_found: true,
  bangumi_required: true,
}

export function isRssRefusal(reason: string): reason is RssRefusal {
  return Object.hasOwn(REASONS, reason)
}

export function parseRssRefusal(error: unknown) {
  return parseRefusal(error, REASONS)
}

/** `/rss` 上三份清單共用的前綴：一個動作之後三份一起重問（綁定會改 Series 也會改 Item）。 */
export const RSS_KEY = ['rss'] as const

/** 一次性 RSS 連結（`oneshotQueryOptions`）。`queryKey[1]` 是網址。 */
export const ONESHOT_KEY = ['rss-oneshot'] as const

export function exclusionsQueryOptions() {
  return queryOptions({
    queryKey: [...RSS_KEY, 'exclusions'],
    queryFn: () => apiGet<Exclusions>('/rss/exclusions'),
  })
}

/** 遲到門檻（M5.5 票 10，天）。 */
export function overdueQueryOptions() {
  return queryOptions({
    queryKey: [...RSS_KEY, 'overdue'],
    queryFn: () => apiGet<Schemas['OverdueOut']>('/rss/overdue'),
  })
}

/** 遲到門檻的上限（天），同後端的 `OVERDUE_DAYS_MAX`；全域與單一 RSS Series 兩格共用。 */
export const OVERDUE_DAYS_MAX = 30

/** 存遲到門檻；0–30 以外回 422。下一輪巡檢照新的門檻開或收，Issue 不當場動。 */
export function saveOverdue(days: number) {
  return apiPut<Schemas['OverdueOut']>('/rss/overdue', { days } satisfies Schemas['OverdueIn'])
}

export function feedsQueryOptions() {
  return queryOptions({
    queryKey: [...RSS_KEY, 'feeds'],
    queryFn: () => apiGet<Feed[]>('/rss/feeds'),
  })
}

export function seriesQueryOptions() {
  return queryOptions({
    queryKey: [...RSS_KEY, 'series'],
    queryFn: () => apiGet<RssSeries[]>('/rss/series'),
  })
}

/** 一個 RSS Series 的每一筆，發佈新的在前（M4 票 13：RSS 頁展開一列看它下了什麼）。 */
export function seriesItemsQueryOptions(series: number) {
  return queryOptions({
    queryKey: [...RSS_KEY, 'series-items', series],
    queryFn: () => apiGet<FeedItem[]>(`/rss/series/${series}/items`),
  })
}

/** 綁在這部作品上的 RSS Series（詳情頁的「RSS 訂閱」，票 19）。 */
export function workSeriesQueryOptions(media: string) {
  return queryOptions({
    queryKey: [...RSS_KEY, 'series', media],
    queryFn: () => apiGet<RssSeries[]>(`/rss/series?${new URLSearchParams({ media })}`),
  })
}

/**
 * 在 Mikan 搜番組（票 19）。是查詢：打開訂閱區塊就以預填的標題搜一次，換詞再搜。**不在 `RSS_KEY`
 * 底下**（理由同 `ONESHOT_KEY`：頁上別的動作讓 `RSS_KEY` 失效時不該再打一次上游），不重試。
 */
export function bangumiSearchQueryOptions(q: string) {
  return queryOptions({
    queryKey: ['mikan', 'search', q],
    queryFn: () => apiGet<BangumiHit[]>(`/rss/mikan/search?${new URLSearchParams({ q })}`),
    retry: false,
    staleTime: 5 * 60 * 1000,
  })
}

/** 一個番組的字幕組。「已經綁了」會因訂閱而變，所以訂閱之後讓 `['mikan']` 失效。 */
export function bangumiQueryOptions(id: number) {
  return queryOptions({
    queryKey: ['mikan', 'bangumi', id],
    queryFn: () => apiGet<Bangumi>(`/rss/mikan/bangumi/${id}`),
    retry: false,
    staleTime: 5 * 60 * 1000,
  })
}

/**
 * 一次 Nyaa / acg.rip 搜尋裡的字幕組（M5 票 26：作品頁訂閱先搜、讓人選一組）。是查詢：打開就以預填的詞搜一次，
 * 換詞再搜。理由同 `bangumiSearchQueryOptions`，不在 `RSS_KEY` 底下、不重試。
 */
export function searchSubgroupsQueryOptions(kind: Schemas['FeedKind'], q: string) {
  return queryOptions({
    queryKey: ['rss-search', kind, q],
    queryFn: () =>
      apiGet<SearchSubgroup[]>(`/rss/search/subgroups?${new URLSearchParams({ kind, q })}`),
    retry: false,
    staleTime: 5 * 60 * 1000,
  })
}

export function itemsQueryOptions() {
  return queryOptions({
    queryKey: [...RSS_KEY, 'items'],
    queryFn: () => apiGet<FeedItem[]>('/rss/items'),
  })
}

/** 還沒選第一輪的 Feed 的每一筆，說出各自會怎樣（票 11）。 */
export function previewQueryOptions(id: number) {
  return queryOptions({
    queryKey: [...RSS_KEY, 'preview', id],
    queryFn: () => apiGet<FeedItem[]>(`/rss/feeds/${id}/preview`),
  })
}

/**
 * 讀一次那一條網址（票 18）。**只讀**：不建 Feed；勾好的那幾筆走一般的 `POST /jobs`。
 *
 * 是查詢不是 mutation：選了作品與 Route 之後換成照它們算的季集與「帳本已有」，送單之後 `ONESHOT_KEY`
 * 失效時重讀一次、說出哪幾筆已經有下載了。**不重試、不自己重抓**：讀不到是上游的答案（502 帶原文），
 * 換頁回來就再打一次 Mikan 也沒有意義。網址放在 body（聚合 feed 的網址帶 token）。
 *
 * **不在 `RSS_KEY` 底下**：頁上其他區塊的動作（輪詢、存排除條件、綁定）都讓 `RSS_KEY` 整個失效，掛在
 * 底下的話每按一次就重打一次上游。
 */
export function oneshotQueryOptions(url: string, media: string | null, route: number | null) {
  return queryOptions({
    queryKey: [...ONESHOT_KEY, url, media, route],
    queryFn: () => apiPost<Oneshot>('/rss/oneshot', { url, media, route }),
    retry: false,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  })
}

export function primeFeed(id: number, mode: PrimeMode) {
  return apiPost<PrimeOutcome>(`/rss/feeds/${id}/prime`, { mode })
}

export function addFeed(
  url: string,
  name: string,
  routes: KindRoutes,
  exclusions: string[],
  interval: FeedInterval,
) {
  return apiPost<Feed>('/rss/feeds', {
    url,
    name,
    tv_route: routes.tv,
    movie_route: routes.movie,
    exclusions,
    interval_sec: interval,
  })
}

/** 改輪詢間隔（M4 票 109）。不當場輪：下一輪是上一輪加上新的間隔。 */
export function setFeedInterval(id: number, interval: FeedInterval) {
  return apiPut<Feed>(`/rss/feeds/${id}/interval`, { interval_sec: interval })
}

export function setFeedRoutes(id: number, routes: KindRoutes) {
  return apiPut<FeedRoutesOutcome>(`/rss/feeds/${id}/routes`, {
    tv_route: routes.tv,
    movie_route: routes.movie,
  })
}

export function deleteFeed(id: number) {
  return apiDelete<{ items: number }>(`/rss/feeds/${id}`)
}

export function pollFeed(id: number) {
  return apiPost<PollOutcome>(`/rss/feeds/${id}/poll`)
}

/** Mikan 的 RSS Series 綁定時一律讀單一 feed 補舊集（票 12、M4 票 78）。 */
export function bindSeries(id: number, media: string, route: number) {
  return apiPut<RssSeries>(`/rss/series/${id}/binding`, { media, route })
}

/**
 * 「仍然下載」一筆被排除的 Item（M4 票 111），當場送出。回這一筆的新狀態：送不出時仍是 `excluded`，
 * 原文在 `error`。
 */
export function releaseItem(id: number) {
  return apiPost<FeedItem>(`/rss/items/${id}/release`)
}

export function unbindSeries(id: number) {
  return apiDelete<RssSeries>(`/rss/series/${id}/binding`)
}

/** 三層的排除條件都是整組覆寫；寫壞的那一條讓整組不存（422 `rule_invalid`）。 */
export function saveExclusions(notSingle: boolean, rules: string[]) {
  return apiPut<Exclusions>('/rss/exclusions', { not_single: notSingle, rules })
}

export function saveFeedExclusions(id: number, rules: string[]) {
  return apiPut<Feed>(`/rss/feeds/${id}/exclusions`, { rules })
}

export function saveSeriesExclusions(id: number, rules: string[]) {
  return apiPut<RssSeries>(`/rss/series/${id}/exclusions`, { rules })
}

/** 這個 RSS Series 的遲到門檻（M5.5 票 11）；`null` 回到全域的。0–30 以外回 422。 */
export function saveSeriesOverdue(id: number, days: number | null) {
  return apiPut<RssSeries>(`/rss/series/${id}/overdue`, {
    days,
  } satisfies Schemas['SeriesOverdueIn'])
}

/** 訂閱 Mikan 番組 × 字幕組並綁到這部作品（票 19），整季一起送（同綁定）。 */
export function subscribeMikan(body: Schemas['MikanSubscriptionIn']) {
  return apiPost<Subscription>('/rss/subscriptions/mikan', body)
}

/**
 * 以作品的一個標題建 Nyaa / acg.rip 搜尋 feed，只收選的那一個字幕組、綁到這部作品，當場送出第一批（M5 票 26）。
 */
export function subscribeSearch(body: Schemas['SearchSubscriptionIn']) {
  return apiPost<Feed>('/rss/subscriptions/search', body)
}
