import { cleanup, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { AgentStatus } from '../api/agent'
import type { Proposal } from '../api/proposals'
import { renderInRoute } from '../test/render'
import { AgentPanel } from './AgentPanel'
import { AgentProvider } from './AgentProvider'

/**
 * 確認卡（M5 票 13）：卡片照伺服器的 Proposal 畫在那一格工具呼叫上；總覽卡逐列可勾、按下去逐列看得到
 * 結果；還在最後一則訊息裡的卡，按完才送恢復的那一則（前端的核准只是觸發），脫離過的不送。
 */

const CONVERSATION = 'c-test'
const CALL = 'card-1'
const TOOL = 'downloading_add_manual_download'

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status })
}

function stream(chunks: object[]) {
  const body = [...chunks, 'DONE']
    .map((chunk) => `data: ${chunk === 'DONE' ? '[DONE]' : JSON.stringify(chunk)}\n\n`)
    .join('')
  return new Response(body, {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream', 'x-vercel-ai-ui-message-stream': 'v1' },
  })
}

function row(episode: number) {
  return {
    source: { title: `[ANi] SPY×FAMILY - ${episode}`, size: 734003200 },
    media_id: 'tv:120089',
    route_id: 3,
  }
}

function card(overrides: Partial<Proposal> = {}): Proposal {
  return {
    id: 7,
    command: 'downloading.add_manual_download',
    arguments: [row(1), row(2), row(3)],
    arguments_hash: 'h',
    preview: {
      effect: 'reversible',
      flags: ['downloads'],
      checked: [true, true, true],
      external_fields: [[], [], []],
      held_back: 0,
      torrents: [1, 1, 1],
      routes: [],
      single_routes: [],
      subgroups: [],
      existing: [],
      first_batch: [],
      held: [],
    },
    user_id: 1,
    proposer: 'ai',
    conversation_id: CONVERSATION,
    tool_call_id: CALL,
    status: 'pending',
    created_at: '2026-10-28T10:00:00Z',
    expires_at: '2026-10-29T10:00:00Z',
    decided_by: null,
    decided_at: null,
    selection: null,
    results: null,
    detached_at: null,
    routes: null,
    subgroups: null,
    first_batch: null,
    ...overrides,
  }
}

function stored(state: 'approval-requested' | 'output-denied', tool: string = TOOL) {
  return [
    { id: 'u1', role: 'user', parts: [{ type: 'text', text: '下載第 1 到 3 集' }] },
    {
      id: 'a1',
      role: 'assistant',
      parts: [
        {
          type: `tool-${tool}`,
          toolCallId: CALL,
          state,
          input: { rows: [] },
          approval: { id: CALL },
        },
      ],
    },
  ]
}

let chats: Record<string, unknown>[] = []
let decisions: Record<string, unknown>[] = []

function serve(
  initial: Proposal,
  messages: unknown[],
  decided: (body: { approve: boolean }) => Proposal,
) {
  let current = initial
  chats = []
  decisions = []
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (input, init) => {
      const method = init?.method ?? 'GET'
      const path = typeof input === 'string' ? input : String(input)
      if (path === '/api/auth/me') return json({ name: 'skipper', role: 'admin' })
      if (path === '/api/agent/status')
        return json({
          enabled: true,
          paused_until: null,
          pause_error: '',
          spend: null,
        } satisfies AgentStatus)
      if (path === `/api/agent/conversations/${CONVERSATION}`) {
        return json({ id: CONVERSATION, messages })
      }
      if (path.startsWith('/api/proposals?')) return json([current])
      if (method === 'POST' && path === `/api/proposals/${initial.id}/decide`) {
        const body = JSON.parse(String(init?.body)) as { approve: boolean }
        decisions.push(body)
        current = decided(body)
        return json(current)
      }
      if (path === '/api/routes') {
        return json([
          { route: { id: 3, name: 'Anime' }, usage: {} },
          { route: { id: 4, name: 'Movies' }, usage: {} },
        ])
      }
      if (path === '/api/rss/feeds') {
        return json([{ id: 9, name: 'acg.rip · Kimi · ANi', kind: 'acgrip', items: 5 }])
      }
      if (path === '/api/media/tv%3A120089') {
        return json({
          title: 'SPY×FAMILY',
          routes: [{ id: 3, name: 'Anime', slug: 'anime' }],
          folder_name: 'SPY x FAMILY (2022) [tmdbid-120089]',
          folder_frozen: false,
        })
      }
      if (path === '/api/media/tv%3A120090') {
        return json({
          title: 'Frieren',
          routes: [
            { id: 3, name: 'Anime', slug: 'anime' },
            { id: 4, name: 'Movies', slug: 'movies' },
          ],
          folder_name: 'Frieren (2023) [tmdbid-120090]',
          folder_frozen: false,
        })
      }
      if (method === 'POST' && path === '/api/agent/chat') {
        chats.push(JSON.parse(String(init?.body)) as Record<string, unknown>)
        return stream([
          { type: 'start' },
          { type: 'start-step' },
          { type: 'tool-output-available', toolCallId: CALL, output: { executed: true } },
          { type: 'finish-step' },
          { type: 'start-step' },
          { type: 'text-start', id: 't1' },
          { type: 'text-delta', id: 't1', delta: '送出了第 2、3 集。' },
          { type: 'text-end', id: 't1' },
          { type: 'finish-step' },
          { type: 'finish' },
        ])
      }
      return json({ detail: 'Not Found' }, 404)
    }),
  )
}

const done = { outcome: 'done' as const, reason: '', detail: '', result: null }
const skipped = { outcome: 'skipped' as const, reason: '', detail: '', result: null }

function renderPanel() {
  return renderInRoute(
    <AgentProvider>
      <AgentPanel narrow={false} />
    </AgentProvider>,
    '/library',
  )
}

beforeEach(() => {
  sessionStorage.setItem('berth.agent.open', '1')
  localStorage.setItem('berth.agent.conversation', CONVERSATION)
})

afterEach(() => {
  sessionStorage.clear()
  localStorage.clear()
  vi.unstubAllGlobals()
})

describe('ConfirmCard', () => {
  it('shows what will happen, sends only the ticked rows and then resumes the conversation', async () => {
    serve(card(), stored('approval-requested'), () =>
      card({ status: 'executed', selection: [1, 2], results: [skipped, done, done] }),
    )
    const user = userEvent.setup()
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })
    expect(within(section).getByText('要你確認')).toBeInTheDocument()
    expect(within(section).getByText('會送出 torrent')).toBeInTheDocument()
    expect(within(section).getByText('期限：')).toBeInTheDocument()
    await within(section).findAllByText('Anime')
    expect(within(section).getAllByText('SPY×FAMILY')).toHaveLength(3)
    expect(within(section).getAllByText('700 MB')).toHaveLength(3)

    await user.click(within(section).getByRole('checkbox', { name: '[ANi] SPY×FAMILY - 1' }))
    await user.click(within(section).getByRole('button', { name: '確認這 2 項' }))

    expect(decisions).toEqual([{ approve: true, selection: [1, 2] }])
    await waitFor(() => expect(within(section).getAllByText('完成')).toHaveLength(2))
    expect(within(section).getByText('沒勾，沒做')).toBeInTheDocument()
    expect(within(section).getByRole('status')).toHaveTextContent('做完了。')
    expect(within(section).queryByRole('button')).toBeNull()

    // 按完才送恢復的那一則：最後一則是助理的、那一格標成已回應。伺服器照 Proposal 決定，這只是觸發。
    await waitFor(() => expect(chats).toHaveLength(1))
    const [resume] = chats[0].messages as { role: string; parts: Record<string, unknown>[] }[]
    expect(resume.role).toBe('assistant')
    expect(resume.parts[0]).toMatchObject({
      toolCallId: CALL,
      state: 'approval-responded',
      approval: { id: CALL, approved: true },
    })
    expect(await screen.findByText('送出了第 2、3 集。')).toBeInTheDocument()
  })

  it('marks each row that includes episodes this title already has (M5 ticket 28)', async () => {
    serve(
      card({
        preview: {
          ...card().preview,
          held: [
            [{ season: 1, episode: 1 }],
            [],
            [
              { season: 1, episode: 3 },
              { season: 1, episode: 4 },
              { season: 1, episode: 5 },
              { season: 2, episode: 1 },
            ],
          ],
        },
      }),
      stored('approval-requested'),
      () => card({ status: 'rejected' }),
    )
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })

    const first = within(section).getByRole('checkbox', { name: '[ANi] SPY×FAMILY - 1' })
    expect(first.closest('li')).toHaveTextContent('含已有的第 1 季第 1 集')
    const second = within(section).getByRole('checkbox', { name: '[ANi] SPY×FAMILY - 2' })
    expect(second.closest('li')).not.toHaveTextContent('含已有')
    const third = within(section).getByRole('checkbox', { name: '[ANi] SPY×FAMILY - 3' })
    expect(third.closest('li')).toHaveTextContent('含已有的第 1 季第 3–5 集、第 2 季第 1 集')
  })

  it('says once which folder the first send will fix for good, as the title page does', async () => {
    serve(card(), stored('approval-requested'), () => card({ status: 'rejected' }))
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })

    expect(await within(section).findAllByText('SPY x FAMILY (2022) [tmdbid-120089]')).toHaveLength(
      1,
    )
    expect(within(section).getByText(/送單成功那一刻這串字就定下來/)).toBeInTheDocument()
  })

  it('rejecting tells the conversation it was not approved', async () => {
    serve(card(), stored('approval-requested'), () => card({ status: 'rejected' }))
    const user = userEvent.setup()
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })
    await user.click(within(section).getByRole('button', { name: '拒絕' }))

    expect(decisions).toEqual([{ approve: false, selection: null }])
    await waitFor(() => expect(chats).toHaveLength(1))
    const [resume] = chats[0].messages as { parts: Record<string, unknown>[] }[]
    expect(resume.parts[0]).toMatchObject({ approval: { approved: false } })
    expect(within(section).getByRole('status')).toHaveTextContent('已拒絕，什麼都沒做。')
  })

  it('keeps the keyboard focus on the card once its buttons are gone', async () => {
    serve(card(), stored('approval-requested'), () => card({ status: 'rejected' }))
    const user = userEvent.setup()
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })
    within(section).getByRole('button', { name: '拒絕' }).focus()
    await user.keyboard('{Enter}')

    await waitFor(() => expect(within(section).queryByRole('button')).toBeNull())
    expect(within(section).getByRole('heading', { name: '送出下載' })).toHaveFocus()
  })

  it('a detached card still runs when pressed, without resuming the conversation', async () => {
    serve(card({ status: 'detached', arguments: [row(1)] }), stored('output-denied'), () =>
      card({ status: 'executed', arguments: [row(1)], results: [done] }),
    )
    const user = userEvent.setup()
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })
    expect(within(section).getByText(/對話已經往下走了/)).toBeInTheDocument()
    // 單項卡：沒有勾選框，列出欄位。
    expect(within(section).queryByRole('checkbox')).toBeNull()
    await user.click(within(section).getByRole('button', { name: '確認' }))

    expect(decisions).toEqual([{ approve: true, selection: null }])
    await waitFor(() => expect(within(section).getByText('完成')).toBeInTheDocument())
    expect(chats).toEqual([])
  })

  it('with nothing ticked there is no confirm button, only a reason', async () => {
    serve(card({ arguments: [row(1), row(2)] }), stored('approval-requested'), () => card())
    const user = userEvent.setup()
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })
    for (const box of within(section).getAllByRole('checkbox')) await user.click(box)

    expect(within(section).queryByRole('button', { name: /確認/ })).toBeNull()
    expect(within(section).getByText('一列都沒勾。全部不要的話按「拒絕」。')).toBeInTheDocument()
  })

  it('marks only the fields copied from a web page, and says what is held for the next card', async () => {
    const feed = card({
      command: 'rss.add_feed',
      arguments: [
        {
          url: 'https://mikanani.me/RSS/MyBangumi?token=abc',
          name: 'Erai-raws',
          tv_route_id: 3,
          movie_route_id: 4,
          exclusions: [],
          interval_sec: 900,
        },
      ],
      preview: {
        effect: 'reversible',
        flags: ['connects_out', 'settings'],
        checked: [true],
        external_fields: [['name']],
        held_back: 0,
        torrents: [],
        routes: [],
        single_routes: [],
        subgroups: [],
        existing: [],
        first_batch: [],
        held: [],
      },
    })
    serve(feed, stored('approval-requested'), () => feed)
    renderPanel()

    const section = await screen.findByRole('region', { name: '新增 RSS Feed' })
    expect(within(section).getByText('會連到新位址')).toBeInTheDocument()
    expect(within(section).getByText(/從網頁或動漫資料站/)).toBeInTheDocument()
    expect(
      within(section).getByText('https://mikanani.me/RSS/MyBangumi?token=abc'),
    ).toBeInTheDocument()
    await within(section).findByText('Movies')
    // 名稱那一格是從網頁抄的：標記就在它旁邊，網址那一格沒有。
    const marks = within(section).getAllByText('出自外部來源')
    expect(marks).toHaveLength(1)
    expect(marks[0].closest('dd')).toHaveTextContent('Erai-raws')
  })

  it('a card with nothing from the web carries no warning; rows over the limit are announced', async () => {
    serve(
      card({
        preview: {
          effect: 'reversible',
          flags: ['downloads'],
          checked: [true, true, true],
          external_fields: [[], [], []],
          held_back: 2,
          torrents: [1, 1, 1],
          routes: [],
          single_routes: [],
          subgroups: [],
          existing: [],
          first_batch: [],
          held: [],
        },
      }),
      stored('approval-requested'),
      () => card(),
    )
    renderPanel()

    const section = await screen.findByRole('region', { name: '送出下載' })
    expect(within(section).queryByText(/出自外部來源/)).toBeNull()
    expect(
      within(section).getByText(/另外 2 項不在這張卡上：一張卡送出的 torrent 有上限/),
    ).toBeInTheDocument()
  })

  it('a refused RSS row says why in words', async () => {
    const mikan = card({
      command: 'rss.subscribe_mikan',
      arguments: [
        {
          bangumi_id: 3310,
          subgroup_id: 583,
          media_id: 'tv:120089',
          route_id: 3,
          name: '',
          subgroup_name: 'ANi',
        },
      ],
      preview: {
        effect: 'reversible',
        flags: ['downloads'],
        checked: [true],
        external_fields: [[]],
        held_back: 0,
        torrents: [12],
        routes: [],
        single_routes: [],
        subgroups: [],
        existing: [],
        first_batch: [],
        held: [],
      },
      status: 'failed',
      results: [{ outcome: 'refused', reason: 'series_bound', detail: 'tv:1', result: null }],
    })
    serve(mikan, stored('output-denied'), () => mikan)
    renderPanel()

    const section = await screen.findByRole('region', { name: '訂閱 Mikan 番組' })
    expect(within(section).getByText('ANi')).toBeInTheDocument()
    expect(within(section).getByText(/這個 RSS Series 已經綁好了/)).toBeInTheDocument()
  })

  it('a Mikan subscription says it sends the whole season, and how many when Berth could tell', async () => {
    const mikan = (torrents: (number | null)[]) =>
      card({
        command: 'rss.subscribe_mikan',
        arguments: [
          {
            bangumi_id: 3310,
            subgroup_id: 583,
            media_id: 'tv:120089',
            route_id: 3,
            name: '',
            subgroup_name: 'ANi',
          },
        ],
        preview: {
          effect: 'reversible',
          flags: ['downloads'],
          checked: [true],
          external_fields: [[]],
          held_back: 0,
          torrents,
          routes: [],
          single_routes: [],
          subgroups: [],
          existing: [],
          first_batch: [],
          held: [],
        },
      })
    serve(mikan([12]), stored('approval-requested'), () => mikan([12]))
    const { unmount } = renderPanel()

    const section = await screen.findByRole('region', { name: '訂閱 Mikan 番組' })
    expect(within(section).getByText(/會送出整季：12 個 torrent/)).toBeInTheDocument()
    unmount()

    serve(mikan([null]), stored('approval-requested'), () => mikan([null]))
    renderPanel()
    const unknown = await screen.findByRole('region', { name: '訂閱 Mikan 番組' })
    expect(within(unknown).getByText(/會送出整季.*數量要送出時才知道/)).toBeInTheDocument()
  })

  describe('a work that fits more than one route (ticket 23b)', () => {
    const ask = (preselected: number | null) => ({
      options: [
        { id: 3, name: 'Anime' },
        { id: 5, name: 'TV' },
      ],
      preselected,
    })
    const asking = (
      rows: number,
      preselected: number | null = null,
      more: Partial<Proposal> = {},
    ) =>
      card({
        arguments: [row(1), row(2), row(3)].slice(0, rows),
        preview: {
          effect: 'reversible',
          flags: ['downloads'],
          checked: Array.from({ length: rows }, () => true),
          external_fields: Array.from({ length: rows }, () => []),
          held_back: 0,
          torrents: Array.from({ length: rows }, () => 1),
          routes: Array.from({ length: rows }, () => ask(preselected)),
          single_routes: [],
          subgroups: [],
          existing: [],
          first_batch: [],
          held: [],
        },
        ...more,
      })

    it('asks for one with nothing preselected and draws no confirm button until it is chosen', async () => {
      serve(asking(1), stored('approval-requested'), () =>
        asking(1, null, { status: 'executed', results: [done], routes: [5] }),
      )
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      const picker = within(section).getByRole('combobox', { name: 'Route' })
      expect(picker).toHaveValue('')
      expect(within(section).queryByRole('button', { name: '確認' })).toBeNull()
      expect(within(section).getByText('還有 1 部作品沒選 Route。')).toBeInTheDocument()

      await user.selectOptions(picker, 'TV')
      await user.click(within(section).getByRole('button', { name: '確認' }))

      expect(decisions).toEqual([{ approve: true, selection: null, routes: [5] }])
      // 做完之後那一格寫的是卡片上選的那一條，不是模型給的 Anime。
      await waitFor(() => expect(within(section).getByText('完成')).toBeInTheDocument())
      expect(within(section).queryByRole('combobox')).toBeNull()
      expect(within(section).getByText('TV')).toBeInTheDocument()
    })

    it('preselects the route this work used last, which can still be changed', async () => {
      serve(asking(1, 5), stored('approval-requested'), () => asking(1, 5))
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      const picker = within(section).getByRole('combobox', { name: 'Route' })
      expect(picker).toHaveValue('5')

      await user.selectOptions(picker, 'Anime')
      await user.click(within(section).getByRole('button', { name: '確認' }))

      expect(decisions).toEqual([{ approve: true, selection: null, routes: [3] }])
    })

    it('one choice covers the work’s ticked rows; an unticked row sends no route', async () => {
      serve(asking(2), stored('approval-requested'), () => asking(2))
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      const pickers = within(section).getAllByRole('combobox', { name: 'Route' })
      expect(pickers).toHaveLength(1)
      expect(within(section).getByText('還有 1 部作品沒選 Route。')).toBeInTheDocument()

      await user.selectOptions(pickers[0], 'TV')
      await user.click(within(section).getByRole('checkbox', { name: '[ANi] SPY×FAMILY - 1' }))
      // 沒勾的那一列不必選：選擇留著（勾回來時不跳版面），送出時那一格是 null。
      expect(pickers[0]).toHaveValue('5')
      await user.click(within(section).getByRole('button', { name: '確認這 1 項' }))

      expect(decisions).toEqual([{ approve: true, selection: [1], routes: [null, 5] }])
    })

    it('a work with a single route shows it as text, with no dropdown', async () => {
      // 名字照預覽（M5.6 票 04）：作品頁那條叫 Anime，預覽裡是提出那一刻的名字。
      const single = card({
        arguments: [row(1)],
        preview: { ...card().preview, single_routes: [{ id: 3, name: 'Anime only' }] },
      })
      serve(single, stored('approval-requested'), () => single)
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      await within(section).findByText('Anime only')
      expect(within(section).queryByRole('combobox')).toBeNull()
      expect(within(section).getByRole('button', { name: '確認' })).toBeInTheDocument()
    })
  })

  describe('one route choice per work (M5.6 ticket 03)', () => {
    const names: Record<number, string> = { 3: 'Anime', 4: 'Movies', 5: 'TV', 6: 'Kids' }
    type Work = {
      media: string
      title: string
      episodes: number[]
      routes: number[]
      preselected?: number | null
    }

    function worksCard(works: Work[], more: Partial<Proposal> = {}): Proposal {
      const rows = works.flatMap((work) =>
        work.episodes.map((episode) => ({
          source: { title: `[ANi] ${work.title} - ${episode}`, size: 734003200 },
          media_id: work.media,
          route_id: work.routes[0],
        })),
      )
      const asks = works.flatMap((work) =>
        work.episodes.map(() => ({
          options: work.routes.map((id) => ({ id, name: names[id] })),
          preselected: work.preselected ?? null,
        })),
      )
      return card({
        arguments: rows,
        preview: {
          ...card().preview,
          checked: rows.map(() => true),
          external_fields: rows.map(() => []),
          torrents: rows.map(() => 1),
          routes: asks,
          single_routes: [],
        },
        ...more,
      })
    }

    it('13 rows of one work get one route choice, sent for every row', async () => {
      const thirteen = worksCard([
        {
          media: 'tv:120089',
          title: 'SPY×FAMILY',
          episodes: Array.from({ length: 13 }, (_, at) => at + 1),
          routes: [3, 5],
        },
      ])
      serve(thirteen, stored('approval-requested'), () => thirteen)
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      await within(section).findAllByText('SPY×FAMILY')
      const pickers = within(section).getAllByRole('combobox', { name: 'Route' })
      expect(pickers).toHaveLength(1)
      expect(within(section).queryByRole('button', { name: /確認/ })).toBeNull()

      await user.selectOptions(pickers[0], 'Anime')
      await user.click(within(section).getByRole('button', { name: '確認這 13 項' }))

      expect(decisions).toEqual([
        { approve: true, selection: null, routes: Array.from({ length: 13 }, () => 3) },
      ])
    })

    it('two works sharing a route get an apply-to-all that fills both, which can still be changed', async () => {
      const two = worksCard([
        { media: 'tv:120089', title: 'SPY×FAMILY', episodes: [1, 2], routes: [3, 5] },
        { media: 'tv:120090', title: 'Frieren', episodes: [1], routes: [3, 4] },
      ])
      serve(two, stored('approval-requested'), () => two)
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      await within(section).findAllByText('Frieren')
      const apply = within(section).getByRole('combobox', { name: '全部套用' })
      const spy = within(section).getByRole('combobox', { name: /SPY×FAMILY/ })
      const frieren = within(section).getByRole('combobox', { name: /Frieren/ })
      // 交集只有 Anime：全部套用的清單裡只有它。
      expect(
        within(apply)
          .getAllByRole('option')
          .map((one) => one.textContent),
      ).toEqual(['選一條套用到全部', 'Anime'])

      await user.selectOptions(apply, 'Anime')
      expect(spy).toHaveValue('3')
      expect(frieren).toHaveValue('3')
      expect(apply).toHaveValue('3')

      await user.selectOptions(frieren, 'Movies')
      // 兩部作品不再一致：全部套用回到沒選的樣子。
      expect(apply).toHaveValue('')
      await user.click(within(section).getByRole('button', { name: '確認這 3 項' }))

      expect(decisions).toEqual([{ approve: true, selection: null, routes: [3, 3, 4] }])
    })

    it('draws no apply-to-all when the works share no route', async () => {
      const two = worksCard([
        { media: 'tv:120089', title: 'SPY×FAMILY', episodes: [1], routes: [3, 5] },
        { media: 'tv:120090', title: 'Frieren', episodes: [1], routes: [4, 6] },
      ])
      serve(two, stored('approval-requested'), () => two)
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      await within(section).findAllByText('Frieren')
      expect(within(section).queryByRole('combobox', { name: '全部套用' })).toBeNull()
      expect(within(section).getAllByRole('combobox', { name: /Route/ })).toHaveLength(2)
    })

    it('a work left wholly unticked does not block confirming the others', async () => {
      const two = worksCard([
        { media: 'tv:120089', title: 'SPY×FAMILY', episodes: [1, 2], routes: [3, 5] },
        { media: 'tv:120090', title: 'Frieren', episodes: [1], routes: [3, 4], preselected: 4 },
      ])
      serve(two, stored('approval-requested'), () => two)
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      await within(section).findAllByText('Frieren')
      for (const episode of [1, 2]) {
        await user.click(
          within(section).getByRole('checkbox', { name: `[ANi] SPY×FAMILY - ${episode}` }),
        )
      }
      await user.click(within(section).getByRole('button', { name: '確認這 1 項' }))

      expect(decisions).toEqual([{ approve: true, selection: [2], routes: [null, null, 4] }])
    })
  })

  describe('a work subscription says where each subgroup comes from (M5.6 ticket 09)', () => {
    const option = (
      kind: 'mikan' | 'nyaa' | 'acgrip',
      name: string,
      titles: string[],
      releases: number,
      term = '',
    ) => ({
      key: `${kind}:${name}`,
      name,
      releases,
      updated: '2026-10-20',
      latest: titles[0] ?? '',
      titles,
      kind,
      term,
    })
    const LoliHouse = option('mikan', 'LoliHouse', [], 12)
    const Nyaa = option('nyaa', 'ANi', ['[ANi] SPY×FAMILY - 02 [1080P]'], 2, 'SPY x FAMILY')
    const Acg = option('acgrip', 'ANi', ['[ANi] SPY×FAMILY - 02 [1080P][CHT]'], 1, '间谍过家家')
    const work = (preselected: string | null, more: Partial<Proposal> = {}) =>
      card({
        command: 'rss.subscribe',
        arguments: [{ subgroup: 'ANi', media_id: 'tv:120089', route_id: 3 }],
        preview: {
          effect: 'reversible',
          flags: ['downloads'],
          checked: [true],
          external_fields: [[]],
          held_back: 0,
          torrents: [12],
          routes: [],
          single_routes: [],
          subgroups: [{ options: [LoliHouse, Nyaa, Acg], preselected, required: true }],
          existing: [],
          first_batch: [true],
          held: [],
        },
        ...more,
      })

    it('shows each option with its site and sends the one picked', async () => {
      serve(work('nyaa:ANi'), stored('approval-requested', 'rss_subscribe'), () =>
        work('nyaa:ANi', { status: 'executed', results: [done], subgroups: ['acgrip:ANi'] }),
      )
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱這部作品' })
      await within(section).findAllByText('SPY×FAMILY')
      // 來源那一格，加上選項上的那一顆。
      expect(within(section).getAllByText('NYAA').length).toBeGreaterThan(1)
      expect(within(section).getByText('SPY x FAMILY')).toBeInTheDocument()
      expect(within(section).getByRole('button', { name: /ACG\.RIP/ })).toBeInTheDocument()
      expect(within(section).getByRole('button', { name: /LoliHouse/ })).toBeInTheDocument()

      await user.click(within(section).getByRole('button', { name: /ACG\.RIP/ }))
      await user.click(within(section).getByRole('button', { name: '確認' }))

      expect(decisions).toEqual([
        { approve: true, selection: null, subgroups: ['acgrip:ANi'], first_batch: [null] },
      ])
    })

    it('a Mikan subgroup sends the whole season and a keyword one its first batch', async () => {
      serve(work(null), stored('approval-requested', 'rss_subscribe'), () => work(null))
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱這部作品' })
      await within(section).findAllByText('SPY×FAMILY')
      await user.click(within(section).getByRole('button', { name: /ACG\.RIP/ }))
      await user.click(within(section).getByRole('button', { name: /^下載這些並追之後的/ }))
      expect(
        within(section).getByText(/按下確認就送出這次清單上的 1 個 torrent/),
      ).toBeInTheDocument()

      await user.click(within(section).getByRole('button', { name: /LoliHouse/ }))
      expect(within(section).getByText(/會送出整季：12 個 torrent/)).toBeInTheDocument()
      expect(within(section).queryByText('第一批')).toBeNull()
    })
  })

  describe('a work that may have more than one season asks which one', () => {
    const option = (
      kind: 'mikan' | 'acgrip',
      key: string,
      name: string,
      bangumi_id: number | null,
      releases: number,
    ) => ({
      key,
      name,
      releases,
      updated: '2026-10-20',
      latest: `[${name}] SPY×FAMILY - ${String(releases)}`,
      titles: kind === 'mikan' ? [] : [`[${name}] SPY×FAMILY - 02`],
      kind,
      term: kind === 'mikan' ? '' : 'SPY×FAMILY',
      bangumi_id,
    })
    const page = (
      id: number,
      title: string,
      premiere: string | null,
      preselected: string | null,
      readable = true,
    ) => ({ id, title, premiere, preselected, readable })
    const seasons = (more: Partial<Proposal> = {}) =>
      card({
        command: 'rss.subscribe',
        arguments: [{ subgroup: 'ANi', media_id: 'tv:120089', route_id: 3 }],
        preview: {
          effect: 'reversible',
          flags: ['downloads'],
          checked: [true],
          external_fields: [[]],
          held_back: 0,
          torrents: [100],
          routes: [],
          single_routes: [],
          subgroups: [
            {
              options: [
                option('mikan', 'mikan:3999:583', 'ANi', 3999, 3),
                option('mikan', 'mikan:3999:370', 'LoliHouse', 3999, 2),
                option('mikan', 'mikan:1433:370', 'LoliHouse', 1433, 100),
                option('acgrip', 'acgrip:Mouse', 'Mouse', null, 1),
              ],
              preselected: null,
              required: true,
              bangumi: [
                page(3999, '第二季那一頁', '2026-10-04', 'mikan:3999:583'),
                page(1433, '第一季那一頁', '2017-10-03', null),
                page(1200, '打不開那一頁', null, null, false),
              ],
            },
          ],
          existing: [],
          first_batch: [true],
          held: [],
        },
        ...more,
      })
    const shown = async (proposal: Proposal) => {
      serve(proposal, stored('approval-requested', 'rss_subscribe'), () => proposal)
      renderPanel()
      return within(await screen.findByRole('region', { name: '訂閱這部作品' }))
    }

    it('preselects nothing, names every season and draws no confirm button', async () => {
      const section = await shown(seasons())

      const list = within(section.getByRole('list', { name: '選是哪一季' }))
      const buttons = list.getAllByRole('button')
      expect(buttons.map((one) => one.getAttribute('aria-pressed'))).toEqual(
        buttons.map(() => 'false'),
      )
      expect(
        list.getByRole('button', { name: /第二季那一頁.*2026.*開播.*2 個字幕組：ANi.*LoliHouse/ }),
      ).toBeEnabled()
      expect(list.getByRole('button', { name: /第一季那一頁.*2017.*開播/ })).toBeEnabled()
      expect(list.getByRole('button', { name: /打不開那一頁.*現在打不開/ })).toBeDisabled()
      expect(section.queryByRole('list', { name: '選一個字幕組' })).toBeNull()
      expect(section.queryByRole('button', { name: '確認' })).toBeNull()
      expect(section.getByRole('status')).toHaveTextContent('還有 1 列沒選是哪一季。')
    })

    describe('a season the user named and the server checked (ticket 324)', () => {
      const named = (more: Partial<Proposal> = {}) => {
        const proposal = seasons(more)
        const [ask] = proposal.preview.subgroups
        ask!.preselected = 'mikan:3999:583'
        ask!.season = {
          bangumi_id: 3999,
          season: 2,
          tmdb_season: 1,
          first_episode: 29,
          last_episode: 38,
        }
        return proposal
      }

      it('is already chosen, says which season it is and takes one press', async () => {
        const section = await shown(named())
        const user = userEvent.setup()

        expect(section.getByRole('button', { name: /第二季那一頁/ })).toHaveAttribute(
          'aria-pressed',
          'true',
        )
        expect(section.getByText('第 2 季（TMDB S01E29–E38）')).toBeInTheDocument()
        expect(section.getByText(/第二季那一頁 · 2026.*開播/)).toBeInTheDocument()
        expect(section.queryByText(/助理不能替你選/)).toBeNull()
        // 伺服器核對得了日期，核對不了是不是使用者說的：說清楚是助理填的。
        expect(section.getByText(/^助理說要第 2 季，播出日核對得上，先選好了/)).toBeInTheDocument()
        await user.click(section.getByRole('button', { name: '確認' }))
        expect(decisions).toEqual([
          { approve: true, selection: null, subgroups: ['mikan:3999:583'], first_batch: [null] },
        ])
      })

      it('can be changed, and then no longer claims to be that season', async () => {
        const section = await shown(named())
        const user = userEvent.setup()

        await user.click(section.getByRole('button', { name: /第一季那一頁/ }))

        expect(section.queryByText(/第 2 季（TMDB/)).toBeNull()
        expect(section.getByRole('status')).toHaveTextContent('還有 1 列沒選字幕組。')
      })

      it.each([
        ['mikan:1433:370', '第一季那一頁', '第二季那一頁'],
        ['acgrip:Mouse', '不分季：用關鍵字搜尋', '第二季那一頁'],
      ])('says what was picked instead after a reload: %s', async (key, picked, checked) => {
        const section = await shown(
          named({
            status: 'executed',
            subgroups: [key],
            results: [
              {
                outcome: 'done',
                reason: '',
                detail: '',
                result: { feed: {}, submitted: 3, series: { submitted: 3 }, unsent: 0 },
              },
            ],
          }),
        )

        expect(section.getByText(new RegExp(`^${picked}`))).toBeInTheDocument()
        expect(section.queryByText(new RegExp(`^${checked}`))).toBeNull()
        expect(section.queryByText(/第 2 季（TMDB/)).toBeNull()
      })

      it('still says which season it was once done', async () => {
        const section = await shown(
          named({
            status: 'executed',
            subgroups: ['mikan:3999:583'],
            results: [
              {
                outcome: 'done',
                reason: '',
                detail: '',
                result: { feed: {}, series: { submitted: 3 }, unsent: 0, season: 2 },
              },
            ],
          }),
        )

        expect(section.getByText('第 2 季（TMDB S01E29–E38）')).toBeInTheDocument()
      })
    })

    it('picks a season by keyboard, preselects the suggested subgroup there and sends its key', async () => {
      const section = await shown(seasons())
      const user = userEvent.setup()

      section.getByRole('button', { name: /第二季那一頁/ }).focus()
      await user.keyboard('{Enter}')

      const groups = within(section.getByRole('list', { name: '選一個字幕組' }))
      expect(groups.getAllByRole('button')).toHaveLength(2)
      expect(groups.getByRole('button', { name: /^ANi/ })).toHaveAttribute('aria-pressed', 'true')
      expect(section.getByText(/會送出整季：3 個 torrent/)).toBeInTheDocument()
      await user.click(section.getByRole('button', { name: '確認' }))
      expect(decisions).toEqual([
        { approve: true, selection: null, subgroups: ['mikan:3999:583'], first_batch: [null] },
      ])
    })

    it('says "at least" only for a subgroup whose list on the page is full', async () => {
      const proposal = seasons()
      const [ask] = proposal.preview.subgroups
      ask!.options[1] = { ...ask!.options[1]!, releases: 15, at_least: true }
      const section = await shown(proposal)
      const user = userEvent.setup()

      await user.click(section.getByRole('button', { name: /第二季那一頁/ }))
      expect(section.getByRole('button', { name: /^ANi/ })).toHaveTextContent('3 筆 · 最近')
      expect(section.getByText(/會送出整季：3 個 torrent/)).toBeInTheDocument()

      await user.click(section.getByRole('button', { name: /^LoliHouse/ }))
      expect(section.getByRole('button', { name: /^LoliHouse/ })).toHaveTextContent(
        '至少 15 筆 · 最近',
      )
      expect(section.getByText(/會送出整季：至少 15 個 torrent/)).toBeInTheDocument()
    })

    it('changing to a season without the suggested subgroup waits for a subgroup', async () => {
      const section = await shown(seasons())
      const user = userEvent.setup()

      await user.click(section.getByRole('button', { name: /第二季那一頁/ }))
      await user.click(section.getByRole('button', { name: /第一季那一頁/ }))

      expect(section.queryByRole('button', { name: '確認' })).toBeNull()
      expect(section.getByRole('status')).toHaveTextContent('還有 1 列沒選字幕組。')
    })

    it('keyword results, which cannot tell seasons apart, start on what comes next', async () => {
      const section = await shown(seasons())
      const user = userEvent.setup()

      await user.click(section.getByRole('button', { name: /用關鍵字搜尋/ }))
      await user.click(section.getByRole('button', { name: /^Mouse/ }))

      expect(section.getByRole('button', { name: /^只追之後的/ })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      expect(section.getByText(/可能混著舊的一季/)).toBeInTheDocument()
      await user.click(section.getByRole('button', { name: '確認' }))
      expect(decisions).toEqual([
        { approve: true, selection: null, subgroups: ['acgrip:Mouse'], first_batch: [null] },
      ])
    })

    it('names every route the group is bound to without saying where this list goes', async () => {
      const proposal = seasons()
      proposal.preview.subgroups[0]!.options[3]!.bound_routes = [
        { id: 9, name: 'Archive' },
        { id: 10, name: 'TV' },
      ]
      const section = await shown(proposal)
      const user = userEvent.setup()

      await user.click(section.getByRole('button', { name: /用關鍵字搜尋/ }))
      await user.click(section.getByRole('button', { name: /^Mouse/ }))

      expect(
        section.getByText(
          '這個字幕組有些發佈已經綁到「Archive、TV」：綁過的照舊送原本的 Route，還沒綁過的才照這次選的。',
        ),
      ).toBeVisible()
    })

    it('counts only what this list shows when everything is to be downloaded', async () => {
      const section = await shown(seasons())
      const user = userEvent.setup()

      await user.click(section.getByRole('button', { name: /用關鍵字搜尋/ }))
      await user.click(section.getByRole('button', { name: /^Mouse/ }))
      await user.click(section.getByRole('button', { name: /^下載這些並追之後的/ }))

      expect(
        section.getByText(/這次清單上的 1 個 torrent.*另一條訂閱裡等著的同一組也會一起送/),
      ).toBeInTheDocument()
    })

    it.each([
      [0, true, '還有沒送出的，原因在 RSS 頁。'],
      [3, true, '送出了 3 個 torrent。還有沒送出的，原因在 RSS 頁。'],
      [0, false, '現有的一筆都沒送。'],
      [3, false, '送出了 3 個 torrent。'],
    ])('sent %i, some left: %s', async (submitted, pending, text) => {
      const section = await shown(
        seasons({
          status: 'executed',
          subgroups: ['mikan:1433:370'],
          results: [
            {
              outcome: 'done',
              reason: '',
              detail: '',
              result: { feed: {}, series: { submitted }, unsent: 0, pending },
            },
          ],
        }),
      )

      expect(section.getByText('送出').nextElementSibling?.textContent).toBe(text)
      const links = section.queryAllByRole('link', { name: /原因在 RSS 頁/ })
      expect(links.map((link) => link.getAttribute('href'))).toEqual(pending ? ['/rss'] : [])
    })

    it('says where it really went, not what was picked', async () => {
      const section = await shown(
        seasons({
          status: 'executed',
          subgroups: ['acgrip:Mouse'],
          results: [
            {
              outcome: 'done',
              reason: '',
              detail: '',
              result: {
                feed: {},
                first_batch: 'all',
                submitted: 1,
                unsent: 0,
                pending: false,
                routes: [
                  { id: 9, name: 'Archive' },
                  { id: 10, name: 'TV' },
                ],
              },
            },
          ],
        }),
      )

      expect(section.getByText('Archive、TV')).toBeInTheDocument()
    })

    it('names the similar bangumi it did not list', async () => {
      const proposal = seasons()
      proposal.preview.subgroups[0]!.unlisted = ['甲', '乙']

      const section = await shown(proposal)

      expect(
        section.getByText(/還有 2 個名字相近的番組沒有列進來：甲.*乙.*到作品頁/),
      ).toBeInTheDocument()
    })

    it('a settled card says what the server did, not what the preview offered', async () => {
      const cases: [Partial<Proposal>, string | RegExp | null, string | null][] = [
        // 伺服器說的為準：決定裡沒記第一輪、預覽列了 1 筆。
        [
          {
            subgroups: ['acgrip:Mouse'],
            results: [
              { ...done, result: { feed: {}, first_batch: 'later', submitted: 0, unsent: 0 } },
            ],
          },
          '現有的一筆都沒送。',
          '只追之後的',
        ],
        [
          {
            subgroups: ['acgrip:Mouse'],
            results: [
              { ...done, result: { feed: {}, first_batch: 'all', submitted: 4, unsent: 0 } },
            ],
          },
          '送出了 4 個 torrent。',
          '下載這些並追之後的',
        ],
        [
          {
            subgroups: ['mikan:1433:370'],
            results: [{ ...done, result: { feed: {}, series: { submitted: 170 }, unsent: 0 } }],
          },
          '送出了 170 個 torrent。',
          null,
        ],
        // qBittorrent 沒收下的分開說；一筆都沒送成時不說「現有的一筆都沒送」（那是選來的）。
        [
          {
            subgroups: ['mikan:1433:370'],
            results: [{ ...done, result: { feed: {}, series: { submitted: 3 }, unsent: 2 } }],
          },
          /^送出了 3 個 torrent。還有 2 個沒有確認收下.*自動核對.*重新送單/,
          null,
        ],
        [
          {
            subgroups: ['mikan:1433:370'],
            results: [{ ...done, result: { feed: {}, series: { submitted: 0 }, unsent: 5 } }],
          },
          /^還有 5 個沒有確認收下/,
          null,
        ],
        // 只追之後的、但送了別的 Feed 剛抓到的新一集：不能說「現有的一筆都沒送」（票 324）。
        [
          {
            subgroups: ['acgrip:Mouse'],
            results: [
              {
                ...done,
                result: {
                  feed: {},
                  first_batch: 'later',
                  submitted: 1,
                  unsent: 0,
                  elsewhere: 1,
                },
              },
            ],
          },
          '送出了 1 個 torrent。其中 1 個是另一條 Feed 裡等著的，這次的清單上沒有。',
          '只追之後的',
        ],
        // 升級前的 Mikan 結果不分有沒有送成。
        [
          {
            subgroups: ['mikan:1433:370'],
            results: [{ ...done, result: { feed: {}, series: { submitted: 5 } } }],
          },
          null,
          null,
        ],
        // 升級前存下的關鍵字結果只有 Feed：不說送了幾筆，也不說選了哪一個。
        [{ subgroups: ['acgrip:Mouse'], results: [{ ...done, result: { id: 7 } }] }, null, null],
      ]
      for (const [more, sent, round] of cases) {
        const section = await shown(seasons({ status: 'executed', ...more }))
        if (sent) expect(section.getByText(sent)).toBeInTheDocument()
        else expect(section.queryByText('送出')).toBeNull()
        for (const label of ['只追之後的', '下載這些並追之後的'])
          expect(section.queryAllByText(label)).toHaveLength(label === round ? 1 : 0)
        expect(section.queryByText(/按下確認就/)).toBeNull()
        expect(section.queryByText('會送出 torrent')).toBeNull()
        expect(section.queryByText('[Mouse] SPY×FAMILY - 02')).toBeNull()
        cleanup()
      }
    })

    it('a row that was refused claims nothing was or will be sent', async () => {
      const refused = { outcome: 'refused' as const, reason: 'feed_unreachable', detail: '' }
      const section = await shown(
        seasons({
          status: 'failed',
          subgroups: ['mikan:1433:370'],
          results: [{ ...refused, result: null }],
        }),
      )

      expect(section.queryByText('送出')).toBeNull()
    })

    it('a card stored before the upgrade still draws, and says why pressing it did nothing', async () => {
      const old = seasons({
        status: 'failed',
        results: [
          { outcome: 'refused', reason: 'bangumi_required', detail: 'tv:120089', result: null },
        ],
      })
      const [ask] = old.preview.subgroups
      old.preview.subgroups = [
        {
          options: ask!.options.map(({ key, name, releases, updated, latest, titles }) => ({
            key,
            name,
            releases,
            updated,
            latest,
            titles,
          })),
          preselected: ask!.options[0]!.key,
          required: true,
        },
      ]
      const section = await shown(old)

      expect(section.getByText(/沒有選是哪一季，所以什麼都沒訂/)).toBeInTheDocument()
    })
  })

  describe('the card says how much it will send (M5.6 ticket 10)', () => {
    const ask = {
      options: [
        { id: 3, name: 'Anime' },
        { id: 5, name: 'TV' },
      ],
      preselected: null,
    }

    it('summarises the items, the total size and the route, and keeps the reason in one live region', async () => {
      const asking = card({
        arguments: [row(1), row(2), row(3)],
        preview: {
          ...card().preview,
          routes: [ask, ask, ask],
          single_routes: [],
        },
      })
      serve(asking, stored('approval-requested'), () => asking)
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      // 規模：幾項、多大、勾了幾列、Route 選了沒。
      expect(within(section).getByText('3 項')).toBeInTheDocument()
      expect(within(section).getByText('共 2.1 GB')).toBeInTheDocument()
      expect(within(section).getByText('已勾 3/3')).toBeInTheDocument()
      expect(within(section).getByText('Route：還沒選')).toBeInTheDocument()
      // 被擋住的那一句在同一個 live region 裡；下拉標成不合法並指到它。
      const status = within(section).getByRole('status')
      expect(status).toHaveTextContent('還有 1 部作品沒選 Route。')
      const picker = within(section).getByRole('combobox', { name: 'Route' })
      expect(picker).toHaveAttribute('aria-invalid', 'true')
      expect(picker).toHaveAttribute('aria-describedby', status.id)

      // 列上的 Route 那一格照同一組選的畫；還沒選時寫「還沒選」，不是破折號。
      expect(within(section).getAllByText('還沒選')).toHaveLength(3)
      await user.selectOptions(picker, 'Anime')
      expect(within(section).getByText('Route：Anime')).toBeInTheDocument()
      expect(within(section).getByRole('status')).toBeEmptyDOMElement()
      expect(picker).not.toHaveAttribute('aria-invalid')
    })

    const tandem = (first: number | null, second: number | null) => {
      const ask = (preselected: number | null) => ({
        options: [
          { id: 3, name: 'Anime' },
          { id: 5, name: 'TV' },
        ],
        preselected,
      })
      return card({
        arguments: [
          { ...row(1), media_id: 'tv:120089' },
          { ...row(2), media_id: 'tv:120089' },
          { ...row(1), media_id: 'tv:120090' },
        ],
        preview: {
          ...card().preview,
          checked: [true, true, true],
          external_fields: [[], [], []],
          torrents: [1, 1, 1],
          routes: [ask(first), ask(first), ask(second)],
          single_routes: [],
        },
      })
    }

    it('names a shared route once and says how many works are still unchosen', async () => {
      serve(tandem(3, 3), stored('approval-requested'), () => tandem(3, 3))
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      // 兩部作品套同一條：摘要只寫一次，不是「Anime、Anime」。
      expect(within(section).getByText('Route：Anime')).toBeInTheDocument()
      expect(within(section).queryByText(/Anime、Anime/)).toBeNull()
    })

    it('keeps the route it picked while saying how many are left', async () => {
      serve(tandem(3, null), stored('approval-requested'), () => tandem(3, null))
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      expect(within(section).getByText('Route：Anime（還有 1 部沒選）')).toBeInTheDocument()
    })

    it('lists every single route when the works each have one', async () => {
      const single = card({
        arguments: [
          { ...row(1), media_id: 'tv:120089' },
          { ...row(1), media_id: 'tv:120090' },
        ],
        preview: {
          ...card().preview,
          checked: [true, true],
          external_fields: [[], []],
          torrents: [1, 1],
          routes: [],
          single_routes: [
            { id: 3, name: 'Anime' },
            { id: 5, name: 'TV' },
          ],
        },
      })
      serve(single, stored('approval-requested'), () => single)
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      expect(within(section).getByText('Route：Anime、TV')).toBeInTheDocument()
    })

    it('paints a batch of boxes neutral and says which row already holds the episodes', async () => {
      const held = card({
        preview: {
          ...card().preview,
          held: [[{ season: 1, episode: 4 }], [], []],
        },
      })
      serve(held, stored('approval-requested'), () => held)
      renderPanel()

      const section = await screen.findByRole('region', { name: '送出下載' })
      await within(section).findAllByText('SPY×FAMILY')
      // 全勾是常態：批次列的勾選框不塗訊號黃（The Usual Stays Unpainted Rule）。
      for (const box of within(section).getAllByRole('checkbox')) {
        expect(box).toHaveClass('accent-[var(--color-ink)]')
      }
      // 「含已有的…」是那一列的後果：勾選框的說明指到它。
      const first = within(section).getByRole('checkbox', { name: '[ANi] SPY×FAMILY - 1' })
      const described = document.getElementById(first.getAttribute('aria-describedby') ?? '')
      expect(described).toHaveTextContent('含已有的第 1 季第 4 集')
    })

    it('names the first-round choice differently from the first-batch list and explains it once', async () => {
      const option = {
        key: 'nyaa:ANi',
        name: 'ANi',
        releases: 2,
        updated: '2026-10-20',
        latest: '[ANi] SPY×FAMILY - 02 [1080P]',
        titles: ['[ANi] SPY×FAMILY - 02 [1080P]', '[ANi] SPY×FAMILY - 01 [1080P]'],
        kind: 'nyaa' as const,
        term: 'SPY x FAMILY',
      }
      const work = card({
        command: 'rss.subscribe',
        arguments: [{ subgroup: 'ANi', media_id: 'tv:120089', route_id: 3 }],
        preview: {
          ...card().preview,
          checked: [true],
          external_fields: [[]],
          torrents: [2],
          subgroups: [{ options: [option], preselected: 'nyaa:ANi', required: true }],
          first_batch: [true],
        } as Proposal['preview'],
      })
      serve(work, stored('approval-requested', 'rss_subscribe'), () => work)
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱這部作品' })
      // 「第一批」只留在發佈清單那一個標題上；選項那一組叫「現在送出什麼」。
      expect(within(section).getAllByText('第一批')).toHaveLength(1)
      expect(within(section).getByText('現在送出什麼')).toBeInTheDocument()
      // 同一句後果只說一次（選項的說明接手）。
      expect(within(section).getAllByText(/按下.*那一刻/)).toHaveLength(1)
      // 只有一部作品，沒有「全部套用」，也就不出現它的說明。
      expect(within(section).queryByText(/兩部以上作品有共同的 Route/)).toBeNull()
    })
  })

  describe('the subgroup is the user’s to choose (ticket 26)', () => {
    const option = (key: string, name: string, titles: string[]) => ({
      key,
      name,
      releases: titles.length,
      updated: '2026-10-20',
      latest: titles[0] ?? '',
      titles,
    })
    const ANI = option('ANi', 'ANi', ['[ANi] Kimi - 02 [1080P]', '[ANi] Kimi - 01 [1080P]'])
    const MOUSE = option('黒ネズミたち', '黒ネズミたち', ['[黒ネズミたち] Kimi - 02 (CR)'])
    const keyword = (preselected: string | null, more: Partial<Proposal> = {}) =>
      card({
        command: 'rss.subscribe_search',
        arguments: [
          {
            kind: 'acgrip',
            term: 'Kimi ga Shinu made Koi wo Shitai',
            subgroup: 'ANi',
            media_id: 'tv:120089',
            route_id: 3,
          },
        ],
        preview: {
          effect: 'reversible',
          flags: ['downloads'],
          checked: [true],
          external_fields: [[]],
          held_back: 0,
          torrents: [2],
          routes: [],
          single_routes: [],
          subgroups: [{ options: [ANI, MOUSE], preselected, required: true }],
          existing: [],
          first_batch: [true],
          held: [],
        },
        ...more,
      })

    it('draws no confirm button until a subgroup is chosen, then sends the one chosen', async () => {
      serve(keyword(null), stored('approval-requested'), () =>
        keyword(null, { status: 'executed', results: [done], subgroups: ['黒ネズミたち'] }),
      )
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱關鍵字搜尋' })
      expect(within(section).queryByRole('button', { name: '確認' })).toBeNull()
      expect(within(section).getByText('還有 1 列沒選字幕組。')).toBeInTheDocument()
      expect(within(section).getByText('選了字幕組之後，這裡列出它的第一批。')).toBeInTheDocument()

      await user.click(within(section).getByRole('button', { name: /黒ネズミたち/ }))
      await user.click(within(section).getByRole('button', { name: '確認' }))

      expect(decisions).toEqual([
        { approve: true, selection: null, subgroups: ['黒ネズミたち'], first_batch: [null] },
      ])
    })

    it('preselects the assistant’s pick and lists the first batch of whichever is chosen', async () => {
      serve(keyword('ANi'), stored('approval-requested'), () => keyword('ANi'))
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱關鍵字搜尋' })
      expect(within(section).getByRole('button', { name: /^ANi/ })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      expect(within(section).getByText('[ANi] Kimi - 01 [1080P]')).toBeInTheDocument()
      await user.click(within(section).getByRole('button', { name: /^下載這些並追之後的/ }))
      expect(
        within(section).getByText(/按下確認就送出這次清單上的 2 個 torrent/),
      ).toBeInTheDocument()

      await user.click(within(section).getByRole('button', { name: /黒ネズミたち/ }))

      expect(within(section).queryByText('[ANi] Kimi - 01 [1080P]')).toBeNull()
      expect(
        within(section).getByText(/按下確認就送出這次清單上的 1 個 torrent/),
      ).toBeInTheDocument()
      await user.click(within(section).getByRole('button', { name: '確認' }))
      expect(decisions).toEqual([
        { approve: true, selection: null, subgroups: ['黒ネズミたち'], first_batch: ['all'] },
      ])
    })

    it('offers to follow only what comes next, which sends none of the first batch', async () => {
      serve(keyword('ANi'), stored('approval-requested'), () => keyword('ANi'))
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱關鍵字搜尋' })
      // 預設就是「只追之後的」，沒動過也照它顯示。
      expect(within(section).getByRole('button', { name: /^只追之後的/ })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      await user.click(within(section).getByRole('button', { name: /^只追之後的/ }))

      expect(within(section).getByText('只追之後的：現有的一筆都不送。')).toBeInTheDocument()
      await user.click(within(section).getByRole('button', { name: '確認' }))
      expect(decisions).toEqual([
        { approve: true, selection: null, subgroups: ['ANi'], first_batch: ['later'] },
      ])
    })

    it('a Mikan card counts the season of the subgroup chosen', async () => {
      const mikan = card({
        command: 'rss.subscribe_mikan',
        arguments: [
          {
            bangumi_id: 3310,
            subgroup_id: 583,
            media_id: 'tv:120089',
            route_id: 3,
            name: '',
            subgroup_name: '',
          },
        ],
        preview: {
          effect: 'reversible',
          flags: ['downloads'],
          checked: [true],
          external_fields: [[]],
          held_back: 0,
          torrents: [15],
          routes: [],
          single_routes: [],
          subgroups: [
            {
              options: [
                { ...option('583', 'ANi', []), releases: 12, latest: '[ANi] SPY - 12' },
                { ...option('584', 'LoliHouse', []), releases: 15, latest: '[LoliHouse] SPY - 15' },
              ],
              preselected: '583',
              required: true,
            },
          ],
          existing: [],
          first_batch: [],
          held: [],
        },
      })
      serve(mikan, stored('approval-requested'), () => mikan)
      const user = userEvent.setup()
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱 Mikan 番組' })
      expect(within(section).getByText(/會送出整季：12 個 torrent/)).toBeInTheDocument()
      await user.click(within(section).getByRole('button', { name: /LoliHouse/ }))
      expect(within(section).getByText(/會送出整季：15 個 torrent/)).toBeInTheDocument()
      await user.click(within(section).getByRole('button', { name: '確認' }))
      expect(decisions).toEqual([{ approve: true, selection: null, subgroups: ['584'] }])
    })

    it('says which subscriptions the work already has', async () => {
      const twice = keyword('ANi', {
        preview: {
          ...keyword('ANi').preview,
          existing: [[{ feed_id: 9, name: 'acg.rip · Kimi', kind: 'acgrip', subgroup: '' }]],
        },
      })
      serve(twice, stored('approval-requested'), () => twice)
      renderPanel()

      const section = await screen.findByRole('region', { name: '訂閱關鍵字搜尋' })
      expect(within(section).getByText(/這部作品已經有這幾條訂閱/)).toBeInTheDocument()
      expect(within(section).getByText('acg.rip · Kimi')).toBeInTheDocument()
      expect(within(section).getByText(/每個字幕組都收/)).toBeInTheDocument()
    })
  })

  it('a card deleting a subscription names the feed and says the files stay', async () => {
    const gone = card({
      command: 'rss.delete_feed',
      arguments: [{ feed_id: 9 }],
      preview: {
        effect: 'irreversible',
        flags: ['settings'],
        checked: [false],
        external_fields: [[]],
        held_back: 0,
        torrents: [],
        routes: [],
        single_routes: [],
        subgroups: [],
        existing: [],
        first_batch: [],
        held: [],
      },
    })
    serve(gone, stored('approval-requested'), () => gone)
    renderPanel()

    const section = await screen.findByRole('region', { name: '刪除訂閱（RSS Feed）' })
    expect(await within(section).findByText('acg.rip · Kimi · ANi')).toBeInTheDocument()
    expect(within(section).getByText(/它的 5 筆紀錄一起刪/)).toBeInTheDocument()
    expect(within(section).getByText(/已經下載、入庫的檔案留著/)).toBeInTheDocument()
    expect(within(section).getByText('不可逆')).toBeInTheDocument()
  })
})
