import { createContext, useContext } from 'react'

import { useNarrow } from './useNarrow'

/**
 * 側面板開著沒有、目前是哪一段對話（M5 票 12，`docs/specs/m5/side-panel-shape.md`）。
 *
 * **放在根路由而不是 `AppShell`**：每一頁各自包一層 `AppShell`，換頁時它整個重掛；面板的開關、
 * 對話與還在串流的那一輪要撐過換頁。
 */
export interface PanelState {
  open: boolean
  setOpen: (open: boolean) => void
  conversationId: string
  /**
   * 「新對話」：換一個 id；舊的那段還在伺服器上，從「對話」清單回得去（M5.5 票 18）。`lost` 是伺服器說
   * 這段對話不在了（換了帳號、被清掉），新的那段開頭要說一句為什麼換了。
   */
  startNew: (lost?: boolean) => void
  /** 新的這段是因為舊的不見了才開的。 */
  restarted: boolean
  /**
   * 換到伺服器上另一段自己的對話：被擋下時接過去還在跑的那一段（M5 票 25）、從「對話」清單或 `/history`
   * 選的、新瀏覽器接上最近的一段（M5.5 票 18）。
   */
  switchTo: (conversationId: string) => void
  /** 還沒送出的字。放在這一層：換頁、送不出去換了一段新對話，都還在。 */
  draft: string
  setDraft: (draft: string) => void
}

/** 頁首那顆「助理」鍵：面板收起時焦點回到它。 */
export const TOGGLE_ID = 'agent-toggle'
/** 面板本身（`aria-controls`）、它的標題與輸入欄：打開時焦點落在輸入欄，還沒有就落在標題。 */
export const PANEL_ID = 'agent-panel'
export const PANEL_TITLE_ID = 'agent-panel-title'
export const INPUT_ID = 'agent-input'
/** 頁首的「對話」與它打開的清單（M5.5 票 18）：清單收起時焦點回到它。 */
export const CONVERSATIONS_TOGGLE_ID = 'agent-conversations-toggle'
export const CONVERSATIONS_ID = 'agent-conversations'
/** 斜線指令的提示清單（M5 票 18）與它的一列：輸入欄的 `aria-activedescendant` 指著那一列。 */
export const SLASH_HINT_ID = 'agent-slash-hint'

export function slashOptionId(name: string): string {
  return `${SLASH_HINT_ID}-${name}`
}

export const PanelContext = createContext<PanelState | null>(null)

export function usePanel(): PanelState {
  const state = useContext(PanelContext)
  if (state === null) throw new Error('usePanel outside <AgentProvider>')
  return state
}

/**
 * 從面板連到別頁時的 `onClick`：窄版的面板蓋滿整個視窗，不收起來的話換過去的那一頁看不到。
 * 桌面上面板與頁面並排，留著。
 */
export function useLeavePanel(): () => void {
  const narrow = useNarrow()
  const { setOpen } = usePanel()
  return () => {
    if (narrow) setOpen(false)
  }
}

const OPEN_KEY = 'berth.agent.open'
const CONVERSATION_KEY = 'berth.agent.conversation'
/** 這個瀏覽器按「新對話」開的那一段的 id，送出第一則之前都還不在伺服器上（M5.5 票 18）。 */
const FRESH_KEY = 'berth.agent.fresh'

/** 開關記在這個分頁（`sessionStorage`）：換頁、重新載入都照舊，另開一個分頁是關著的。 */
export function readOpen(): boolean {
  try {
    return sessionStorage.getItem(OPEN_KEY) === '1'
  } catch {
    return false
  }
}

export function writeOpen(open: boolean): void {
  try {
    sessionStorage.setItem(OPEN_KEY, open ? '1' : '0')
  } catch {
    // 私密視窗或封鎖了網站資料：面板照常開關，只是不記。
  }
}

/**
 * 對話 id 記在這個瀏覽器（`localStorage`）：重新載入、另開分頁都接得回同一段。沒有記著的（新瀏覽器）
 * 給一個不在伺服器上、也不是按「新對話」開的 id：面板讀不到它，就接上這個人最近的一段（`Conversation`）。
 */
export function readConversationId(): string {
  try {
    const stored = localStorage.getItem(CONVERSATION_KEY)
    if (stored !== null && CONVERSATION_ID.test(stored)) return stored
  } catch {
    // 同上：讀不到就開一段新的。
  }
  return rememberConversation(randomUuid())
}

/** 「新對話」：新的 id，並記下它是這個瀏覽器開的——送出第一則之前重新整理，仍是這一段空白的。 */
export function rememberNewConversation(): string {
  const id = rememberConversation(randomUuid())
  try {
    localStorage.setItem(FRESH_KEY, id)
  } catch {
    // 同上。記不下的話，重新整理會接上最近的一段。
  }
  return id
}

/** 這一段是這個瀏覽器按「新對話」開的、還沒送出過訊息。 */
export function isFresh(id: string): boolean {
  try {
    return localStorage.getItem(FRESH_KEY) === id
  } catch {
    return false
  }
}

/** 第一則送出去了：這一段在伺服器上了，不再需要旗標。 */
export function forgetFresh(id: string): void {
  try {
    if (localStorage.getItem(FRESH_KEY) === id) localStorage.removeItem(FRESH_KEY)
  } catch {
    // 同上。
  }
}

/**
 * UUID v4。不用 `crypto.randomUUID`：它只在 secure context（HTTPS、localhost）才有，
 * 區網 IP 走 HTTP 開 Berth 時是 `undefined`，0.4.0 因此整頁 crash；`getRandomValues` 哪裡都有。
 */
function randomUuid(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 0x0f) | 0x40 // 版本 4
  bytes[8] = (bytes[8] & 0x3f) | 0x80 // RFC 4122 variant
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

export function rememberConversation(id: string): string {
  try {
    localStorage.setItem(CONVERSATION_KEY, id)
  } catch {
    // 同上。
  }
  return id
}

/** 後端收的形狀（`services/agent.CONVERSATION_ID`）。 */
const CONVERSATION_ID = /^[A-Za-z0-9_-]{1,64}$/
