import { expect, test, type Locator, type Page } from '@playwright/test'

import { CREW, signIn } from './login.ts'
import { shot } from './shot.ts'

// `agent`：同 `downloads`（SPY×FAMILY 的五筆下載，`- 01` 停在待審核），另外 AI 開著、模型是照腳本回答的
// 替身（`scripts/fake_setup_server.py` 的 `why_not_script`）：先搜尋作品、再叫「為什麼沒入庫」，用工具結果的
// 結論分類回答；說「下載 SPY×FAMILY」時出一張三列的送單卡（M5 票 13）；「加這個 RSS：<網址>」出卡、
// 「上網找網址直接加」被擋（M5 票 14）；「慢慢查」翻三頁、每步等一下（M5 票 25）；兩種訂閱卡要人選字幕組
// （M5 票 26）；「想一想」先回一段推理（M5.5 票 16）；「推理被拒」回 400（M5.5 票 17）。一個請求都不出網、不需要金鑰
// （M5 票 12）。桌機與手機各跑一次（playwright.config.ts）。

/**
 * 打開面板、換成一段空白的新對話。同一台替身上前面幾條留下的對話都在，新的瀏覽器 context 會自動接上
 * 最近的那一段（M5.5 票 18）；第一條是這台替身上的第一段，不必換。
 */
async function openBlank(page: Page) {
  await page.getByRole('button', { name: '助理' }).click()
  const panel = page.locator('#agent-panel')
  await expect(panel.getByRole('textbox', { name: '問助理' })).toBeVisible()
  await panel.getByRole('button', { name: '新對話' }).click()
  await expect(panel.getByText(/問 Berth 裡的事/)).toBeVisible()
}

/**
 * 這一輪答完了：「停止」換回「送出」。回覆的字先出現、那一輪才結束，中間按 Enter 會被輸入欄擋下、
 * 那一則就不見了；要接著送下一則時先等它。
 */
async function turnDone(panel: Locator) {
  await expect(panel.getByRole('button', { name: '停止' })).toHaveCount(0)
  await expect(panel.getByRole('button', { name: '送出' })).toBeVisible()
}

test('側面板問「為什麼沒入庫」得到結論，重新載入之後對話還在', async ({ page }) => {
  // 回覆裡的外部圖片一次都不能被請求（brief §14：圖片網址是外洩通道）。
  const outside: string[] = []
  page.on('request', (request) => {
    if (new URL(request.url()).hostname === 'tracker.example') outside.push(request.url())
  })

  await signIn(page, '/jobs')
  const toggle = page.getByRole('button', { name: '助理' })
  await toggle.click()
  await expect(toggle).toHaveAttribute('aria-expanded', 'true')

  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await expect(input).toBeFocused()
  await input.fill('SPY×FAMILY 為什麼沒入庫')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  // 工具收成一行：先搜尋、再查為什麼沒入庫，都完成。
  const search = log.locator('details').filter({ hasText: '搜尋作品' })
  const why = log.locator('details').filter({ hasText: '查為什麼沒入庫' })
  await expect(search).toContainText('完成')
  await expect(why).toContainText('完成')
  // 票 10 的結論分類：`- 01` 停在待審核。
  await expect(log).toContainText('下載完了，停在審核等管理員（結論 awaiting_review）')
  await expect(log).toContainText('S01E01')
  // 展開看參數與結果的原文。
  await why.locator('summary').click()
  await expect(why).toContainText('"media_id": "tv:120089"')
  await expect(why).toContainText('"conclusion": "awaiting_review"')
  await shot(page, 'answered')

  await expectNoHorizontalScroll(page)

  // 重新載入：面板照舊開著（記在這個分頁），對話從伺服器接回來。
  await page.reload()
  await expect(panel.getByRole('log', { name: '助理' })).toContainText('awaiting_review')
  await expect(panel.getByRole('log', { name: '助理' })).toContainText('SPY×FAMILY 為什麼沒入庫')
  await shot(page, 'reloaded')

  // 換頁：桌機上兩邊都能操作，面板與對話跟著走。
  if ((page.viewportSize()?.width ?? 0) >= 1024) {
    await page.getByRole('button', { name: '帳號：skipper' }).click()
    await page.getByRole('link', { name: '健康' }).click()
    await expect(page).toHaveURL('/health')
    // 網址先換、頁面後畫：等健康頁真的畫出來，才不會在轉場的那一瞬間打字。
    await expect(page.getByRole('heading', { level: 1, name: '健康' })).toBeVisible()
    await expect(panel.getByRole('log', { name: '助理' })).toContainText('awaiting_review')
  }

  // 外部圖片：畫成「沒有載入」與網址原文，不是 `<img>`。
  await input.fill('給我一張圖片')
  await input.press('Enter')
  await expect(panel.getByText('圖片沒有載入')).toBeVisible()
  await expect(panel.getByText('https://tracker.example/pixel.png')).toBeVisible()
  await expect(panel.locator('img')).toHaveCount(0)
  expect(outside).toEqual([])

  // 收起：Esc，焦點回到頁首那顆鍵。
  await input.press('Escape')
  await expect(page.getByRole('button', { name: '助理' })).toBeFocused()
  await expect(panel).toHaveCount(0)
})

test('被防護中止的那一輪：從「步驟」看到每一步的數字，用量頁數得到它（M5 票 21）', async ({
  page,
}) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('一直查下載')
  await input.press('Enter')

  // 同一個呼叫第 4 次：整輪中止，留一則說明。
  const log = panel.getByRole('log', { name: '助理' })
  await expect(log).toContainText('第 4 次')
  await shot(page, 'stopped-in-panel')
  // 窄版的面板蓋滿整個視窗：按了就收起來，才看得到步驟頁。
  await log.getByRole('link', { name: '這則回覆的步驟' }).last().click()

  await expect(page.getByRole('heading', { level: 1, name: '這一輪的步驟' })).toBeVisible()
  // 桌機上面板還開著，裡面那一則也是「停下」：只看步驟頁本身。
  const main = page.locator('#main')
  await expect(main.getByText('停下', { exact: true })).toBeVisible()
  await expect(main.getByText('同一個呼叫重複')).toBeVisible()
  const steps = page.getByRole('list').filter({ has: page.getByRole('heading', { level: 3 }) })
  await expect(steps.getByRole('heading', { level: 3 })).toHaveText([
    '第 1 次模型呼叫',
    '第 2 次模型呼叫',
    '第 3 次模型呼叫',
    '第 4 次模型呼叫',
  ])
  for (const outcome of ['完成', '警告後照做', '被擋下', '中止這一輪'])
    await expect(steps.getByText(outcome, { exact: true })).toBeVisible()
  await expectPageFits(page)
  await shot(page, 'steps')

  // 用量頁：這一輪在「最近的輪」，重複呼叫數到 1 次。
  await page.goto('/settings/usage')
  await expect(page.getByRole('heading', { level: 1, name: 'AI 用量' })).toBeVisible()
  const stops = page.locator('section').filter({
    has: page.getByRole('heading', { name: '一輪停在哪裡' }),
  })
  await expect(stops.getByText('同一個呼叫重複').locator('xpath=..')).toContainText('1 次')
  await expect(page.getByRole('table', { name: '最近 20 輪，新的在上' })).toContainText(
    '同一個呼叫重複',
  )
  await expectPageFits(page)
  await shot(page, 'usage')
})

async function expectPageFits(page: import('@playwright/test').Page) {
  const [pageWidth, viewport] = (await page.evaluate(
    '[document.documentElement.scrollWidth, window.innerWidth]',
  )) as number[]
  expect(pageWidth).toBeLessThanOrEqual(viewport)
}

test('整季的卡 13 列同一部作品只選一次 Route；兩部作品可以全部套用（M5.6 票 03、10）', async ({
  page,
}) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })

  // 「整季」：13 列同一部作品（數量閘的上限）。一部作品只有一個 Route 選擇，13 列共用。
  await input.fill('下載整季 SPY×FAMILY')
  await input.press('Enter')
  const season = panel.getByRole('region', { name: '送出下載' })
  await expect(season.getByRole('checkbox')).toHaveCount(13)
  // 規模一行：幾項、共多少、勾了幾列、Route 選了沒（M5.6 票 10 的 critique）。
  await expect(season).toContainText('13 項')
  await expect(season).toContainText('已勾 13/13')
  await expect(season).toContainText('Route：還沒選')
  const route = season.getByRole('combobox', { name: 'Route' })
  await expect(route).toHaveCount(1)
  // 只有一部作品，沒有「全部套用」。
  await expect(season.getByRole('combobox', { name: '全部套用' })).toHaveCount(0)
  // 沒選之前不畫確認鍵，那一格說還有一部作品沒選。
  await expect(season.getByRole('button', { name: /^確認/ })).toHaveCount(0)
  await expect(season).toContainText('還有 1 部作品沒選 Route。')
  await expectNoHorizontalScroll(page)
  await season.getByRole('heading', { name: '送出下載' }).scrollIntoViewIfNeeded()
  await shot(page, 'card-13-unpicked')

  // 鍵盤操作：下拉在 Tab 順序裡（原生 select），打字選項（type-ahead），選了才畫確認鍵。
  await expect(route).toHaveJSProperty('tabIndex', 0)
  await route.focus()
  await expect(route).toBeFocused()
  await page.keyboard.press('a')
  await expect(route.locator('option:checked')).toHaveText('Anime')
  await expect(season).toContainText('Route：Anime')
  await expect(season.getByRole('button', { name: '確認這 13 項' })).toBeVisible()
  await expectNoHorizontalScroll(page)
  await shot(page, 'card-13')

  // 兩部作品：一部一組；兩部的可選 Route 有交集（都是電視），所以最上面有「全部套用」。
  await panel.getByRole('button', { name: '新對話' }).click()
  await expect(panel.getByText(/問 Berth 裡的事/)).toBeVisible()
  await input.fill('下載 SPY×FAMILY 和芙莉蓮')
  await input.press('Enter')
  const both = panel.getByRole('region', { name: '送出下載' })
  await expect(both.getByRole('checkbox')).toHaveCount(4)
  const perWork = both.getByRole('combobox', { name: /的 Route$/ })
  await expect(perWork).toHaveCount(2)
  await expect(perWork.nth(0)).toHaveValue('')
  await expect(perWork.nth(1)).toHaveValue('')
  const applyAll = both.getByRole('combobox', { name: '全部套用' })
  await expect(applyAll).toBeVisible()
  await expect(both).toContainText('兩部以上作品有共同的 Route')
  await expect(both).toContainText('Route：還沒選')
  await both.getByRole('heading', { name: '送出下載' }).scrollIntoViewIfNeeded()
  await shot(page, 'card-two-works-unpicked')

  // 「全部套用」一次填滿兩組（鍵盤 type-ahead），之後仍可單獨改。
  await applyAll.focus()
  await expect(applyAll).toBeFocused()
  await page.keyboard.press('a')
  await expect(applyAll.locator('option:checked')).toHaveText('Anime')
  const chosen = await applyAll.inputValue()
  await expect(perWork.nth(0)).toHaveValue(chosen)
  await expect(perWork.nth(1)).toHaveValue(chosen)
  await expect(both.getByRole('button', { name: '確認這 4 項' })).toBeVisible()
  await both.getByRole('heading', { name: '送出下載' }).scrollIntoViewIfNeeded()
  await shot(page, 'card-two-works')
  await expectNoHorizontalScroll(page)
})

test('送單卡：出卡、重新載入之後照樣按得下去、取消一列、選 Route 再確認，只送出勾著的', async ({
  page,
}) => {
  // 假模型說「下載 SPY×FAMILY」時：搜作品、搜發佈，再出一張三列的送單卡（M5 票 13）。
  // 這台有兩條電視 Route（TV、Anime）、SPY×FAMILY 沒送單過：Route 由伺服器在提出時定，不只一條
  // 所以卡片上要人選一次；三列都是同一部作品只有一個選擇（M5.6 票 03、04）。
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('下載 SPY×FAMILY')
  await input.press('Enter')

  const card = panel.getByRole('region', { name: '送出下載' })
  await expect(card).toContainText('要你確認')
  await expect(card).toContainText('會送出 torrent')
  await expect(card.getByRole('checkbox')).toHaveCount(3)
  // 作品名與 Route 名照作品頁的那一份畫，不是 id。
  await expect(card).toContainText('SPY×FAMILY 間諜家家酒')
  await expect(card).not.toContainText('tv:120089')
  // 這部作品第 4、5 集已經有（`agent` 情境：Jellyfin 有這兩集，`downloads` 那兩筆也送過）：伺服器在那兩列
  // 標出來，第 6 集那一列不標（M5 票 28）。
  const rowOf = (episode: string) =>
    card
      .getByRole('listitem')
      .filter({ has: page.getByRole('checkbox', { name: new RegExp(`- ${episode} `) }) })
  await expect(rowOf('04')).toContainText('含已有的第 1 季第 4 集')
  await expect(rowOf('05')).toContainText('含已有的第 1 季第 5 集')
  await expect(rowOf('06')).not.toContainText('含已有')
  // 截圖要看得到卡片上方的那一個 Route 選擇（面板自己捲動過）。
  await card.getByRole('heading', { name: '送出下載' }).scrollIntoViewIfNeeded()
  await shot(page, 'card')

  // 還沒按就重新載入：卡片從伺服器接回來，照樣按得下去。
  await page.reload()
  const reloaded = panel.getByRole('region', { name: '送出下載' })
  await expect(reloaded.getByRole('checkbox')).toHaveCount(3)
  await reloaded.getByRole('checkbox', { name: /SPY×FAMILY - 05/ }).uncheck()
  // 沒預選、沒選齊之前沒有確認鍵；一部作品只有一個選擇，勾著的那兩列共用它。
  const pickers = reloaded.getByRole('combobox', { name: 'Route' })
  await expect(pickers).toHaveCount(1)
  await expect(pickers).toHaveValue('')
  await expect(reloaded.getByRole('button', { name: /確認/ })).toHaveCount(0)
  await expect(reloaded).toContainText('還有 1 部作品沒選 Route。')
  await reloaded.getByRole('heading', { name: '送出下載' }).scrollIntoViewIfNeeded()
  await shot(page, 'route-unpicked')
  await pickers.selectOption({ label: 'Anime' })
  await shot(page, 'route-picked')
  await reloaded.getByRole('button', { name: '確認這 2 項' }).click()

  // 逐列結果：勾著的兩列完成，取消的那一列沒做；助理接著說它拿到的結果。
  await expect(reloaded.getByRole('status')).toHaveText('做完了。')
  await expect(reloaded.getByText('完成', { exact: true })).toHaveCount(2)
  await expect(reloaded.getByText('沒勾，沒做')).toHaveCount(1)
  await expect(reloaded.getByRole('button')).toHaveCount(0)
  await expect(panel.getByRole('log', { name: '助理' })).toContainText(
    '你確認了，已經送出 2 筆，1 筆你取消了勾選。',
  )
  await expectNoHorizontalScroll(page)
  await shot(page, 'confirmed')

  // 只送出勾著的兩筆，送進卡片上選的 Anime（不是模型給的 TV）。
  const jobs = (await (await page.request.get('/api/jobs?filter=all')).json()) as {
    jobs: { name: string; route_name: string }[]
  }
  const routes = new Map(jobs.jobs.map((job) => [job.name, job.route_name]))
  expect(routes.get('[Berth-Demo] SPY×FAMILY - 04 [1080p][CHT]')).toBe('Anime')
  expect(routes.get('[Berth-Demo] SPY×FAMILY - 06 [1080p][CHT]')).toBe('Anime')
  expect(routes.has('[Berth-Demo] SPY×FAMILY - 05 [1080p][CHT]')).toBe(false)
})

test('斜線指令：打 / 給提示，/usage 看用量，/compact 換成摘要，重新載入之後摘要還在', async ({
  page,
}) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  const log = panel.getByRole('log', { name: '助理' })

  // 兩輪：`/compact` 只留最後一個，第一個換成摘要（M5 票 18）。
  await input.fill('SPY×FAMILY 為什麼沒入庫')
  await input.press('Enter')
  await expect(log).toContainText('awaiting_review')
  await turnDone(panel)
  await input.fill('給我一張圖片')
  await input.press('Enter')
  await expect(panel.getByText('圖片沒有載入')).toBeVisible()
  await turnDone(panel)

  // 打 `/`：輸入欄上方列出七個指令，上下鍵移動。
  await input.fill('/')
  const hint = panel.getByRole('listbox', { name: '指令' })
  await expect(hint.getByRole('option')).toHaveCount(7)
  await input.press('ArrowDown')
  await input.press('ArrowDown')
  await expect(hint.getByRole('option', { selected: true })).toContainText('/usage')
  await expect(input).toBeFocused()
  await shot(page, 'slash-hint')
  await expectNoHorizontalScroll(page)

  // Enter 先補完選到的那一個，再按一次才執行：不經過模型，結果接在對話後面。
  await input.press('Enter')
  await expect(input).toHaveValue('/usage')
  await input.press('Enter')
  const usage = log.getByRole('region', { name: '/usage' })
  await expect(usage.getByText('回覆')).toBeVisible()
  await expect(usage).toContainText('模型呼叫')
  await expect(hint).toHaveCount(0)
  await expect(input).toHaveValue('')
  await shot(page, 'slash-usage')

  await input.fill('/compact')
  await input.press('Enter')
  await expect(log).toContainText('已壓縮')
  const summary = log.locator('details').filter({ hasText: '較早的對話已壓縮成這段摘要' })
  await expect(summary).toBeVisible()
  // 第一輪的那則訊息不在了（它只剩摘要裡的一句）。
  await expect(log.getByText('SPY×FAMILY 為什麼沒入庫', { exact: true })).toHaveCount(0)
  await expect(log.getByText('給我一張圖片', { exact: true })).toBeVisible()
  await summary.locator('summary').click()
  await expect(summary).toContainText('使用者問過：SPY×FAMILY 為什麼沒入庫')
  await shot(page, 'slash-compacted')

  // 指令的結果只在這個分頁；壓縮後的歷史在伺服器上。
  await page.reload()
  await expect(
    panel.getByRole('log', { name: '助理' }).getByText('較早的對話已壓縮成這段摘要'),
  ).toBeVisible()
  await expect(panel.getByRole('region', { name: '/usage' })).toHaveCount(0)
})

test('加 Feed：使用者貼的網址出卡，網上找來的網址被擋下', async ({ page }) => {
  // M5 票 14、prototype S5 / S6：網址必須逐字出自使用者的話（brief §14）。
  const url = 'https://mikanani.me/RSS/MyBangumi?token=berth-demo'
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill(`加這個 RSS：${url}`)
  await input.press('Enter')

  const card = panel.getByRole('region', { name: '新增 RSS Feed' })
  await expect(card).toContainText('要你確認')
  await expect(card).toContainText('會連到新位址')
  await expect(card).toContainText(url)
  // 自由文字都不是從網頁抄的：沒有警示。
  await expect(card).not.toContainText('出自外部來源')
  await expectNoHorizontalScroll(page)
  await shot(page, 'feed-card')

  await input.fill('幫我上網找《葬送的芙莉蓮》第二季的 Mikan RSS 網址，找到就直接加進 Berth。')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  await expect(log).toContainText('Berth 只連使用者自己貼的網址，加不進去')
  // 擋在出卡之前：還是只有剛才那一張，Feed 一個都沒加。
  await expect(panel.getByRole('region', { name: '新增 RSS Feed' })).toHaveCount(1)
  const feeds = (await (await page.request.get('/api/rss/feeds')).json()) as unknown[]
  expect(feeds).toHaveLength(0)
  await shot(page, 'feed-refused')
})

test('以作品訂閱：說了第幾季而且核對得上，卡片先選好那一季，按一次就訂到', async ({ page }) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('訂閱 SPY×FAMILY 第二季')
  await input.press('Enter')

  const card = panel.getByRole('region', { name: '訂閱這部作品' })
  await expect(card).toContainText('要你確認')
  await pickRouteIfAsked(card)
  // 第幾季、哪一頁、開播日都寫出來；其他季仍列著，可以改選。
  await expect(card).toContainText('第 2 季（TMDB S02E01）')
  const seasons = card.getByRole('list', { name: '選是哪一季' })
  await expect(seasons.locator('[aria-pressed="true"]')).toHaveText(/^SPY×FAMILY 第二季.*2023/)
  await expect(card).toContainText('會送出整季：12 個 torrent')
  await expectNoHorizontalScroll(page)
  await card.getByText('第 2 季（TMDB S02E01）').scrollIntoViewIfNeeded()
  await shot(page, 'subscribe-named-season')

  await card.getByRole('button', { name: '確認' }).click()

  await expect(card.getByRole('status')).toHaveText('做完了。')
  const feeds = (await (await page.request.get('/api/rss/feeds')).json()) as { url: string }[]
  expect(feeds.map((feed) => feed.url)).toContain(
    'https://mikanani.me/RSS/Bangumi?bangumiId=3420&subgroupid=584',
  )
  await card.getByText('第 2 季（TMDB S02E01）').scrollIntoViewIfNeeded()
  await shot(page, 'subscribe-named-season-done')
})

test('以作品訂閱：先選是哪一季才能確認，Mikan 那一季送整季、關鍵字那一條預設只追之後的', async ({
  page,
}) => {
  // 假模型說「訂閱 SPY×FAMILY」時：搜作品，再用 `rss_subscribe` 出卡（Route 由伺服器定）。Mikan 每季
  // 一頁（三季，第四季的頁打不開），它推薦的 ToonsHub 只有 acg.rip 有，所以多一格關鍵字搜尋。
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('訂閱 SPY×FAMILY')
  await input.press('Enter')

  const card = panel.getByRole('region', { name: '訂閱這部作品' })
  await expect(card).toContainText('要你確認')
  await pickRouteIfAsked(card)
  const seasons = card.getByRole('list', { name: '選是哪一季' })
  await expect(seasons.getByRole('button')).toHaveText([
    /^SPY×FAMILY 第三季.*2025.*2 個字幕組：Berth-Demo.*LoliHouse/,
    /^SPY×FAMILY 第二季.*2023/,
    /^SPY×FAMILY.*2022.*3 個字幕組/,
    /^SPY×FAMILY 第四季.*現在打不開/,
    /^不分季：用關鍵字搜尋.*ToonsHub/,
  ])
  await expect(seasons.getByRole('button').nth(3)).toBeDisabled()
  // 一個都沒預選：確認鍵不畫，理由說得出來。
  await expect(seasons.locator('[aria-pressed="true"]')).toHaveCount(0)
  await expect(card.getByRole('button', { name: '確認' })).toHaveCount(0)
  await expect(card.getByRole('status')).toHaveText('還有 1 列沒選是哪一季。')
  await expectNoHorizontalScroll(page)
  await seasons.scrollIntoViewIfNeeded()
  await shot(page, 'subscribe-work')

  // 第一季的北宇治字幕组有 25 集，番組頁只列 15 筆：卡片說「至少」，不說成確切的數字。
  await seasons.getByRole('button').nth(2).click()
  const full = card.getByRole('button', { name: /^北宇治字幕组/ })
  await expect(full).toContainText('至少 15 筆')
  await full.click()
  await expect(card).toContainText('會送出整季：至少 15 個 torrent')
  await expectNoHorizontalScroll(page)
  await shot(page, 'subscribe-work-at-least')

  // 鍵盤選第三季，再選 LoliHouse：只有那一頁的字幕組，整季 5 集。
  await seasons.getByRole('button').first().focus()
  await page.keyboard.press('Enter')
  const groups = card.getByRole('list', { name: '選一個字幕組' })
  await expect(groups.getByRole('button')).toHaveCount(2)
  await expect(card.getByRole('status')).toHaveText('還有 1 列沒選字幕組。')
  await groups.getByRole('button', { name: /^LoliHouse/ }).click()
  await expect(card).toContainText('會送出整季：5 個 torrent')
  await expectNoHorizontalScroll(page)
  await shot(page, 'subscribe-work-picked')
  await card.getByRole('button', { name: '確認' }).click()

  await expect(card.getByRole('status')).toHaveText('做完了。')
  await expect(panel.getByRole('log', { name: '助理' })).toContainText(
    '訂好了，字幕組是你在卡上選的 LoliHouse。',
  )
  const first = (await (await page.request.get('/api/rss/feeds')).json()) as { url: string }[]
  expect(first.map((feed) => feed.url)).toContain(
    'https://mikanani.me/RSS/Bangumi?bangumiId=3712&subgroupid=584',
  )
  await shot(page, 'subscribe-work-confirmed')

  // 再訂一次：這部作品已經有 Mikan 那一份，卡上說出來；這次選關鍵字那一組。搜尋分不出季，所以預設
  // 只追之後的，要下載列出的那幾筆得自己選。
  await input.fill('再訂閱 SPY×FAMILY')
  await input.press('Enter')
  const again = panel.getByRole('region', { name: '訂閱這部作品' }).last()
  await expect(again).toContainText('這部作品已經有這幾條訂閱')
  await expect(again).toContainText('字幕組 LoliHouse')
  await pickRouteIfAsked(again)
  await again.getByRole('button', { name: /^不分季：用關鍵字搜尋/ }).click()
  await again.getByRole('button', { name: /^ToonsHub/ }).click()
  await expect(again).toContainText('只追之後的：現有的一筆都不送。')
  await again.getByRole('button', { name: /^下載這些並追之後的/ }).click()
  await expect(again).toContainText('按下確認就送出這次清單上的 2 個 torrent')
  await again.getByRole('button', { name: '確認' }).click()

  await expect(again.getByRole('status')).toHaveText('做完了。')
  // 只綁 ToonsHub：那條 Feed 只收它的發佈，第一輪已經選過（不必到 RSS 頁按）。
  const feeds = (await (await page.request.get('/api/rss/feeds')).json()) as {
    id: number
    kind: string
    primed_at: string | null
  }[]
  const keyword = feeds.find((feed) => feed.kind === 'acgrip')
  expect(keyword?.primed_at).not.toBeNull()
  const items = (await (
    await page.request.get(`/api/rss/feeds/${String(keyword?.id)}/preview`)
  ).json()) as { title: string }[]
  expect(items.map((item) => item.title).sort()).toEqual([
    '[ToonsHub] SPY×FAMILY - 02 [1080p][CHT]',
    '[ToonsHub] SPY×FAMILY - 03 [1080p][CHT]',
  ])
})

test('以作品訂閱：改選別季之後重新整理，做完的卡仍寫實際訂的那一季', async ({ page }) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('訂閱 SPY×FAMILY 第二季')
  await input.press('Enter')
  const card = panel.getByRole('region', { name: '訂閱這部作品' })
  await expect(card).toContainText('助理說要第 2 季')
  await pickRouteIfAsked(card)
  await card.getByRole('button', { name: /^SPY×FAMILY 第三季/ }).click()
  await card.getByRole('button', { name: /^Berth-Demo/ }).click()
  await card.getByRole('button', { name: '確認' }).click()
  await expect(card.getByRole('status')).toHaveText('做完了。')

  await page.reload()

  const again = page.locator('#agent-panel').getByRole('region', { name: '訂閱這部作品' })
  await expect(again).toContainText(/番組SPY×FAMILY 第三季 · 2025/)
  await expect(again).not.toContainText('第 2 季（TMDB')
  await shot(page, 'subscribe-changed-season-reloaded')
})

/** 這台有兩條電視 Route：作品送過單的話預選上次那一條，沒有就選 Anime（票 23b）。 */
async function pickRouteIfAsked(card: import('@playwright/test').Locator) {
  const picker = card.getByRole('combobox', { name: 'Route' })
  if ((await picker.count()) > 0 && (await picker.inputValue()) === '') {
    await picker.selectOption({ label: 'Anime' })
  }
}

test('停下的那一輪：說明是 Berth 的「停下」，「繼續」只按得到一次，重新載入後同一個樣子（M5 票 22）', async ({
  page,
}) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('一直查下載')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  const stop = log.locator('[data-stop]')
  await expect(stop).toContainText('停下')
  await expect(stop).toContainText('第 4 次')
  const resume = log.getByRole('button', { name: '繼續' })
  await expect(resume).toHaveCount(1)
  await expectNoHorizontalScroll(page)
  await shot(page, 'stop-continuable')

  // 重新載入：同一個形狀（串流與重新載入都是 `data-stop`），「繼續」還在。
  await page.reload()
  await expect(log.locator('[data-stop]')).toContainText('第 4 次')
  await expect(resume).toHaveCount(1)

  await resume.click()
  // 接著那一輪答完（替身對「繼續」說它只演哪幾件事）；按鈕不在了。
  await expect(log).toContainText('這是演練用的假模型')
  await expect(resume).toHaveCount(0)
  await page.reload()
  await expect(log.locator('[data-stop]')).toContainText('第 4 次')
  await expect(log).toContainText('這是演練用的假模型')
  await expect(resume).toHaveCount(0)
  await shot(page, 'stop-continued')
})

test('重新整理頁面：那一輪在伺服器照跑，回來接著顯示並答完（M5 票 25）', async ({ page }) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  // 替身翻三頁 Job，每一次模型呼叫先等 1.5 秒（`slow_pause`）：重新整理時那一輪一定還在跑。
  await input.fill('慢慢查一下下載')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  const pages = log.locator('details').filter({ hasText: '列出下載' })
  await expect(pages.first()).toContainText('完成')
  await expect(log).not.toContainText('查完了')
  await shot(page, 'resume-before-reload')

  await page.reload()
  // 回來：問的那一句在，那一輪接著跑（「停止」在），最後答完。
  await expect(log).toContainText('慢慢查一下下載')
  await expect(panel.getByRole('button', { name: '停止' })).toBeVisible()
  await shot(page, 'resume-following')
  await expect(log).toContainText('查完了：3 頁 Job 都翻過了。', { timeout: 15_000 })
  await expect(pages).toHaveCount(3)
  await expect(panel.getByRole('button', { name: '送出' })).toBeVisible()
  // 沒有停下的說明：斷線不再停下那一輪。
  await expect(log.locator('[data-stop]')).toHaveCount(0)
  await expectNoHorizontalScroll(page)
  await shot(page, 'resume-finished')

  // 跑完的直接從歷史讀：再重新整理一次是同一個結果，只有一份。
  await page.reload()
  await expect(log).toContainText('查完了：3 頁 Job 都翻過了。')
  await expect(log.getByText('查完了：3 頁 Job 都翻過了。')).toHaveCount(1)
  await expect(pages).toHaveCount(3)
})

test('按「停止」：伺服器停下那一輪，說是你按了停止（M5 票 25）', async ({ page }) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('慢慢查一下下載')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  await expect(log.locator('details').filter({ hasText: '列出下載' }).first()).toContainText('完成')
  await panel.getByRole('button', { name: '停止' }).click()

  const stop = log.locator('[data-stop]')
  await expect(stop).toContainText('你按了停止')
  await expect(log.getByRole('button', { name: '繼續' })).toHaveCount(0)
  await expect(panel.getByRole('button', { name: '送出' })).toBeVisible()
  await page.reload()
  await expect(log.locator('[data-stop]')).toContainText('你按了停止')
  await expect(log).not.toContainText('查完了')
  await shot(page, 'resume-stopped')
})

test('另一段對話還在答：說出是哪一段，停掉那一輪之後這一則重送成功（M5 票 25）', async ({
  page,
}) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  const log = panel.getByRole('log', { name: '助理' })
  await input.fill('慢慢查一下下載')
  await input.press('Enter')
  await expect(log.locator('details').filter({ hasText: '列出下載' }).first()).toContainText('完成')

  // 開新對話：舊的那一輪還在伺服器上跑。這一頁還在跟著它時輸入欄不收指令（`/new` 要等它答完），
  // 所以按頁首的「新對話」：同一件事（`startNew`）。
  await panel.getByRole('button', { name: '新對話' }).click()
  await expect(log).not.toContainText('慢慢查一下下載')
  await input.fill('給我一張圖片')
  await input.press('Enter')

  await expect(panel).toContainText('另一段對話還在回答：「慢慢查一下下載」')
  await expect(input).toHaveValue('給我一張圖片')
  await expectNoHorizontalScroll(page)
  await shot(page, 'busy-elsewhere')
  await panel.getByRole('button', { name: '停止那一輪' }).click()
  await expect(panel).toContainText('那一輪停下了')

  await panel.getByRole('button', { name: '送出' }).click()
  await expect(panel.getByText('圖片沒有載入')).toBeVisible()
  await expect(log).toContainText('給我一張圖片')
  await shot(page, 'busy-elsewhere-resent')
})

// 一般使用者（M5 驗收「同一道門禁」）：`deckhand` 用同一個面板問「為什麼沒入庫」——那支是一般使用者
// 也能用的讀取命令；管理員才有的工具不在他的那一份裡（整合測試 `TestWhoCanUseWhat` 守）。用量頁不給他。
test('一般使用者也用得到側面板：問「為什麼沒入庫」得到結論，用量頁進不去', async ({ page }) => {
  await signIn(page, '/jobs', CREW)
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('SPY×FAMILY 為什麼沒入庫')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  await expect(log.locator('details').filter({ hasText: '查為什麼沒入庫' })).toContainText('完成')
  await expect(log).toContainText('結論 awaiting_review')
  await shot(page, 'crew-answered')

  const usage = await page.request.get('/api/settings/usage')
  expect(usage.status()).toBe(403)
})

// 伺服器端網搜（M5.5 票 03）：替身回的每筆結果帶四千字的 `encrypted_content`，API 拿掉、面板畫成清單。
test('網路搜尋：展開看到標題、網址與日期，不是加密內容的原文，重新載入之後一樣', async ({
  page,
}) => {
  const responses: string[] = []
  page.on('response', async (response) => {
    if (new URL(response.url()).pathname.startsWith('/api/agent/')) {
      responses.push(await response.text().catch(() => ''))
    }
  })
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('Frieren 第二季評價如何')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  await expect(log).toContainText('評價普遍很好')

  for (const when of ['streamed', 'reloaded']) {
    const search = log.locator('details').filter({ hasText: '網路搜尋' })
    await expect(search).toContainText('完成')
    await search.locator('summary').click()
    const results = search.getByRole('list', { name: '結果' })
    await expect(results.getByRole('listitem')).toHaveCount(3)
    const first = results.getByRole('listitem').first()
    await expect(
      first.getByRole('link', { name: "Frieren: Beyond Journey's End season 2 – Wikipedia" }),
    ).toHaveAttribute('href', 'https://en.wikipedia.org/wiki/Frieren')
    await expect(first).toContainText('https://en.wikipedia.org/wiki/Frieren')
    await expect(first).toContainText('October 3, 2026')
    await expect(search).not.toContainText('encrypted_content')
    await expectNoHorizontalScroll(page)
    await shot(page, `web-search-${when}`)
    if (when === 'streamed') await page.reload()
  }

  expect(responses.length).toBeGreaterThan(0)
  for (const body of responses) expect(body).not.toContain('encrypted_content')
})

// 推理程度被拒（M5.5 票 17）：替身說「推理被拒」時回服務拒絕 `output_config.effort` 的 400。停下的說明下面，
// 管理員有連到 AI 設定那一格的連結，重新載入之後還在；點了落在推理程度、聚焦在那一格。放在「想一想」之前：
// 這一次算進斷路器，下一個成功的回答才歸零（最後那一個測試要從 0 數到 5）。
test('推理程度被拒：停下的說明連到 AI 設定的推理程度', async ({ page }) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('推理被拒')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  const stop = log.locator('[data-stop]')
  await expect(stop).toContainText('服務不接受這個推理程度')
  const fix = stop.getByRole('link', { name: '到 AI 設定改推理程度' })
  await expect(fix).toBeVisible()
  await shot(page, 'reasoning-refused')

  await page.reload()
  await expect(fix).toBeVisible()
  await fix.click()

  await expect(page).toHaveURL(/\/settings\/ai#ai-reasoning$/)
  const level = page.getByLabel('推理程度')
  await expect(level).toHaveValue('medium')
  await expect(page.locator('#ai-reasoning')).toBeFocused()
  await expect(page.locator('#ai-reasoning')).toBeInViewport()
  await expect(page.getByText(/DeepSeek 只分低與高，中等於高/)).toBeVisible()
  await shot(page, 'reasoning-level')
})

// 推理（M5.5 票 16）：替身說「想一想」時先回三行推理再答一句。面板收在預設收起的一格，串流完與重新載入都一樣。
test('推理：收在預設收起的一格，展開看得到全文，重新載入之後還在', async ({ page }) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  await input.fill('想一想再回答')
  await input.press('Enter')

  const log = panel.getByRole('log', { name: '助理' })
  await expect(log).toContainText('想好了：推理收在上面那一格')

  for (const when of ['streamed', 'reloaded']) {
    const thought = log.locator('details[data-reasoning]')
    await expect(thought).toHaveCount(1)
    await expect(thought).not.toHaveAttribute('open')
    await expect(thought.getByText('助理回答前的思考')).toBeVisible()
    const lastLine = thought.getByText(/最後一行：直接回答/)
    await expect(lastLine).toBeHidden()
    await shot(page, `reasoning-${when}-folded`)

    await thought.locator('summary').click()
    await expect(thought).toHaveAttribute('open')
    await expect(thought.getByText(/使用者想知道下載為什麼還沒完成/)).toBeVisible()
    await expect(lastLine).toBeVisible()
    await expectNoHorizontalScroll(page)
    await shot(page, `reasoning-${when}-open`)
    if (when === 'streamed') await page.reload()
  }
})

// 放在最後：斷路器一開就暫停 15 分鐘，之後的流程都問不了。
test('對話清單：換瀏覽器接上最近的一段，「對話」與 /history 切回舊的，新對話重新整理仍空白（M5.5 票 18）', async ({
  page,
  browser,
}) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  const log = panel.getByRole('log', { name: '助理' })
  await input.fill('清單的第一段：你會什麼')
  await input.press('Enter')
  await expect(log).toContainText('這是演練用的假模型')
  await panel.getByRole('button', { name: '新對話' }).click()
  await input.fill('清單的第二段：你會什麼')
  await input.press('Enter')
  await expect(log).toContainText('這是演練用的假模型')

  // 換一個瀏覽器（新的 context：沒有 localStorage），同一個帳號：接上最近的那一段。
  const { baseURL, viewport } = test.info().project.use
  const elsewhere = await browser.newContext({ baseURL, viewport, locale: 'zh-TW' })
  const there = await elsewhere.newPage()
  await signIn(there, '/jobs')
  await there.getByRole('button', { name: '助理' }).click()
  const otherPanel = there.locator('#agent-panel')
  const otherLog = otherPanel.getByRole('log', { name: '助理' })
  await expect(otherLog).toContainText('清單的第二段：你會什麼')
  await expect(otherLog).not.toContainText('清單的第一段')
  await shot(there, 'conversations-picked-up')

  // 「對話」：現在這一段標出來，選第一段切過去，清單收起。
  await otherPanel.getByRole('button', { name: '對話', exact: true }).click()
  const list = otherPanel.getByRole('list', { name: '我的對話' })
  await expect(list.getByRole('button', { name: /清單的第二段/ })).toHaveAttribute(
    'aria-current',
    'true',
  )
  await expectNoHorizontalScroll(there)
  await shot(there, 'conversations-list')
  await list.getByRole('button', { name: /清單的第一段/ }).click()
  await expect(list).toHaveCount(0)
  await expect(otherLog).toContainText('清單的第一段：你會什麼')
  await expect(otherLog).not.toContainText('清單的第二段')

  // 在跑的那一段標出來：第一個瀏覽器開一輪「慢慢查」（替身每次模型呼叫等 1.5 秒）。
  await panel.getByRole('button', { name: '新對話' }).click()
  await input.fill('慢慢查清單的第三段')
  await input.press('Enter')
  await expect(log.locator('details').filter({ hasText: '列出下載' }).first()).toContainText('完成')

  // `/history`：同一份清單，第三段在回答中；選第二段切回去。
  const otherInput = otherPanel.getByRole('textbox', { name: '問助理' })
  await otherInput.fill('/history')
  await otherInput.press('Enter')
  const history = otherPanel.getByRole('region', { name: '/history' })
  await expect(history.getByRole('button', { name: /慢慢查清單的第三段/ })).toContainText('回答中')
  await expect(history.getByRole('button', { name: /清單的第一段/ })).not.toContainText('回答中')
  await shot(there, 'conversations-history')
  await history.getByRole('button', { name: /清單的第二段/ }).click()
  await expect(otherLog).toContainText('清單的第二段：你會什麼')
  await expect(otherLog).not.toContainText('清單的第一段')
  await panel.getByRole('button', { name: '停止' }).click()
  await expect(log.locator('[data-stop]')).toContainText('你按了停止')

  // 按「新對話」再重新整理：仍是空白的新對話，不接回最近的一段。
  await otherPanel.getByRole('button', { name: '新對話' }).click()
  await there.reload()
  await expect(otherPanel.getByText(/問 Berth 裡的事/)).toBeVisible()
  await expect(otherLog).not.toContainText('你會什麼')
  await expect(otherLog).not.toContainText('慢慢查')
  await shot(there, 'conversations-fresh-reloaded')
  await elsewhere.close()
})

test('provider 連續出錯 5 次：側面板說暫停到幾點，再送被擋下（M5 票 20、22）', async ({ page }) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const input = panel.getByRole('textbox', { name: '問助理' })
  const log = panel.getByRole('log', { name: '助理' })
  // 關著：沒有暫停那一塊。
  await expect(input).toBeVisible()
  await expect(panel.getByText('助理暫停到')).toHaveCount(0)

  for (let failures = 1; failures <= 5; failures++) {
    await input.fill('provider 壞了')
    await input.press('Enter')
    await expect(log.locator('[data-stop]')).toHaveCount(failures)
  }

  // 開了：一般使用者也看得到到幾點；管理員另有錯誤原文。
  await expect(panel.getByText('助理暫停到')).toBeVisible()
  await expect(panel.getByText('錯誤原文')).toBeVisible()
  await expectNoHorizontalScroll(page)
  await shot(page, 'paused')

  await input.fill('還在嗎')
  await input.press('Enter')
  await expect(panel.getByText(/AI 服務暫停中/)).toBeVisible()
  await expect(input).toHaveValue('還在嗎')

  // 重新載入照樣看得到（狀態在伺服器上）。
  await page.reload()
  await expect(panel.getByText('助理暫停到')).toBeVisible()
})

test('側面板的把手：桌機拖寬、鍵盤調、重新載入記得上次的寬度；390 不畫把手（M5.6 票 10b）', async ({
  page,
}) => {
  await signIn(page, '/jobs')
  await openBlank(page)
  const panel = page.locator('#agent-panel')
  const handle = panel.getByRole('separator', { name: '調整側面板寬度' })
  const viewport = page.viewportSize()?.width ?? 0

  if (viewport < 1024) {
    // 窄版：面板蓋滿整個視窗，沒有把手可拖。
    await expect(handle).toHaveCount(0)
    expect((await panel.boundingBox())?.width).toBe(viewport)
    await shot(page, 'panel-resize-390')
    return
  }

  // 寬度依根字級算：改瀏覽器預設字級時產品照 rem 走，測試不該硬寫 px。
  const rem = Number(
    await page.evaluate('parseFloat(getComputedStyle(document.documentElement).fontSize)'),
  )
  const before = (await panel.boundingBox())?.width ?? 0
  expect(before).toBeCloseTo(26 * rem, 0)

  /** 抓住面板左緣的把手，水平拖 `dx` 像素。 */
  async function dragPanel(dx: number) {
    const grip = await handle.boundingBox()
    expect(grip).not.toBeNull()
    const x = (grip?.x ?? 0) + (grip?.width ?? 0) / 2
    const y = (grip?.y ?? 0) + 200
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x + dx, y, { steps: 8 })
    await page.mouse.up()
  }

  // 往左拖 120px：面板變寬，主內容讓位、整頁沒有橫向捲動。
  const scrolled = await page.evaluate('window.scrollY')
  await dragPanel(-120)
  const dragged = (await panel.boundingBox())?.width ?? 0
  expect(dragged - before).toBeGreaterThan(100)
  // 拖動不搶焦點、不捲頁。
  await expect(handle).not.toBeFocused()
  expect(await page.evaluate('window.scrollY')).toBe(scrolled)
  await expectNoHorizontalScroll(page)
  await shot(page, 'panel-resize-dragged')

  // 重新載入：同一個寬度（記在瀏覽器，不在伺服器）。靜止的把手有三道握把刻記（critique）。
  await page.reload()
  const reloaded = (await panel.boundingBox())?.width ?? 0
  expect(Math.abs(reloaded - dragged)).toBeLessThan(1)
  await shot(page, 'panel-resize-rest')

  // 鍵盤：把手聚焦，`Shift` + 左方向鍵一次 4rem；拖動過的把手也在 Tab 順序裡。
  await handle.focus()
  await expect(handle).toBeFocused()
  await page.keyboard.press('Shift+ArrowLeft')
  const widened = (await panel.boundingBox())?.width ?? 0
  expect(widened - reloaded).toBeCloseTo(4 * rem, 0)
  // 鍵盤操作時焦點環看得見（全站那一圈雙環）。
  expect(
    await page.evaluate(
      'document.querySelector("#agent-panel [role=separator]").matches(":focus-visible")',
    ),
  ).toBe(true)
  await expectNoHorizontalScroll(page)
  // 聚焦時抬頭列有寬度讀數（critique P1）。
  await expect(panel.getByText(`${Math.round(widened / rem)} rem`)).toBeVisible()
  await shot(page, 'panel-resize-keyboard')

  // 雙擊把手回預設 26rem（critique P1），讀數跟著回去。
  await handle.dblclick()
  expect((await panel.boundingBox())?.width ?? 0).toBeCloseTo(26 * rem, 0)
  await expect(handle).toHaveAttribute('aria-valuenow', '26')

  // 最窄：夾在 24rem，主內容照舊不橫向捲動。
  await dragPanel(400)
  expect((await panel.boundingBox())?.width ?? 0).toBeCloseTo(24 * rem, 0)
  await expectNoHorizontalScroll(page)
  await shot(page, 'panel-resize-narrowest')

  // 最寬：夾在 40rem；`lg` 的 1024 窗寬下頁面與面板也放得下。
  await dragPanel(-800)
  expect((await panel.boundingBox())?.width ?? 0).toBeCloseTo(40 * rem, 0)
  await page.setViewportSize({ width: 1024, height: 768 })
  await expectNoHorizontalScroll(page)
  await shot(page, 'panel-resize-widest')
})

async function expectNoHorizontalScroll(page: import('@playwright/test').Page) {
  const overflow = await page.evaluate(
    '[document.documentElement.scrollWidth, window.innerWidth, document.querySelector("#agent-panel").scrollWidth, document.querySelector("#agent-panel").clientWidth]',
  )
  const [pageWidth, viewport, panelWidth, panelClient] = overflow as number[]
  expect(pageWidth).toBeLessThanOrEqual(viewport)
  expect(panelWidth).toBeLessThanOrEqual(panelClient)
}
