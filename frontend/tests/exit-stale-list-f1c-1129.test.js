// Lane F1c (29 Nov 2026), review round 2 F2: strategy 1, leg 776, SELL 65: after ANOTHER tab decides an unknown exit, this tab sends no exit on the old list.
// Lane F1 (FJ2), Lane W2 browser finding (I-139), build a1d70422: a SECOND TAB stayed locked about two minutes after the first tab's exit was STORED. A known stored outcome (the first tab's POST answered 201 and its lock
// was dropped) must release the other tab as soon as it re-reads the trade (its next poll), not after the full window. The other tab never sends anything meanwhile.
// (harness copied from paper-strategies-exit-lock-r3-fj.test.js)
// Real case: 27 Nov review F1, a second partial Exit commits after "not stored" (2 of 4 lots twice = 4 lots).
// Core: a POST of PaperStrategies (the Positions list, the Alerts door) that ends unknown makes a second Confirm (same tab, a second
// tab, a remount) send nothing, or the SAME key. The pattern of exit-unknown-remount-r2-fb2.test.js, on PaperStrategies.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import REAL from './fixtures/paper-strategies.json'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`]
    if (a === undefined && method === 'GET' && url === '/market/exit-state') return Promise.resolve({ data: { closed: false, sentence: null, next_open_at: null } })
    if (a === undefined) return Promise.reject({ message: 'no answer', parts: null, status: null })
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), delete: (u) => respond('DELETE', u) } }
})
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'
import { resetActiveAlerts } from '@/lib/paperAlerts'
import { dropExitLock, dropOrderKey, exitLockFor, resetExitLocks } from '@/lib/unknownLocks'
import { PAPER_REREAD_FAILED_TEXT } from '@/lib/sharedStateText'
import { PAPER_CHANGED_ELSEWHERE_TEXT, PAPER_PLACED_NOT_REFRESHED_TEXT } from '@/lib/tracking'

const URL = '/paper/strategies/1/orders'
const clone = () => JSON.parse(JSON.stringify(REAL))
const posts = () => calls.filter((c) => c.method === 'POST' && c.url === URL)
const keys = () => posts().map((c) => c.body.client_request_id)
const mounted = []
const UNKNOWN = () => Promise.reject({ message: 'x', status: 503, parts: null })
const movedBook = () => { const d = clone(); d.strategies.find((x) => x.strategy_id === 1).positions.find((p) => p.contract_id === 776).net_quantity = 0; return d }
async function show() {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: PaperStrategies }, { path: '/strategy/builder', component: { template: '<div/>' } }] })
  router.push('/')
  await router.isReady()
  const w = mount(PaperStrategies, { global: { plugins: [router] }, attachTo: document.body })
  mounted.push(w)
  await flushPromises()
  return w
}
const btn = (w, id) => w.get(`[data-testid="${id}"]`)
async function openExit(w) {
  const box = btn(w, 'select-leg-1-776')
  if (!box.element.checked) await box.setValue(true)
  await btn(w, 'exit-selected-1').trigger('click')
  await flushPromises()
}
const press = async (w) => {
  const b = w.find('[data-testid="paper-confirm-button"]')
  if (b.exists()) await b.trigger('click')
  await flushPromises()
}
const adv = async (ms) => { await vi.advanceTimersByTimeAsync(ms); await flushPromises() }

beforeEach(() => {
  calls.length = 0; resetActiveAlerts(); vi.useFakeTimers()
  resetExitLocks()
  try { globalThis.localStorage?.clear(); globalThis.sessionStorage?.clear() } catch { /* none */ }
  answers = { 'GET /paper/strategies': () => Promise.resolve({ data: clone() }) }
})
afterEach(() => { mounted.splice(0).forEach((w) => { try { w.unmount() } catch { /* gone */ } }); vi.useRealTimers(); document.body.innerHTML = '' })



const exitBtn = (w) => w.get('[data-testid="exit-selected-1"]')
const tick = async (w) => { const b = w.find('[data-testid="select-leg-1-776"]'); if (b.exists() && !b.element.checked) await b.setValue(true) }
const storageEvent = async () => { window.dispatchEvent(new StorageEvent('storage', { key: 'ofo.exitUnknown' })); await flushPromises() }
let releaseRead
let failRead
const holdRead = () => { answers['GET /paper/strategies'] = () => new Promise((resolve, reject) => { releaseRead = (d) => resolve({ data: d }); failRead = () => reject({ message: 'x', status: 503, parts: null }) }) }
// (a) Exit then Confirm, the server answers 503 -> unknown; (b) the other tab decides "stored": marker + lock + key removed, the storage event fires; (c) the re-read has NOT landed
async function toStale(w, { dialogOpen }) {
  answers[`POST ${URL}`] = UNKNOWN
  await openExit(w)
  await press(w)
  expect(posts()).toHaveLength(1)
  expect(exitLockFor(1)).not.toBeNull()
  if (!dialogOpen) { await w.get('[data-testid="paper-cancel"]').trigger('click'); await flushPromises() }
  holdRead()
  dropExitLock(1, exitLockFor(1)) // writes the decided marker with the lock's nonce, removes the lock
  dropOrderKey(1, 'exit')
  await storageEvent()
  await tick(w) // the user ticks the leg again on the old row
}

describe('F1c: no second exit on the old list after another tab decided', () => {
  for (const dialogOpen of [true, false]) {
    it(`dialog ${dialogOpen ? 'open' : 'closed'}: Exit/Confirm sends nothing until the re-read lands (1 POST)`, async () => {
      const w = await show()
      await toStale(w, { dialogOpen })
      expect(exitBtn(w).element.disabled).toBe(true)
      expect(w.text()).toContain(PAPER_CHANGED_ELSEWHERE_TEXT)
      expect(w.text()).not.toContain(PAPER_PLACED_NOT_REFRESHED_TEXT) // owner 29 Nov: Positions, another tab decided: its own sentence
      const c = w.find('[data-testid="paper-confirm-button"]')
      if (c.exists()) expect(c.element.disabled).toBe(true) // the page closes the dialog at the release; if one is open its Confirm is off
      await exitBtn(w).trigger('click'); await flushPromises(); await press(w)
      expect(posts()).toHaveLength(1)
    })
  }

  for (const dialogOpen of [true, false]) {
    it(`reviewer sequence, dialog ${dialogOpen ? 'open' : 'closed'} at (b): the second Exit then Confirm on the stale row sends no second POST`, async () => {
      const w = await show()
      await toStale(w, { dialogOpen })
      await exitBtn(w).trigger('click'); await flushPromises(); await press(w)
      console.log(`F1C-PROOF dialogOpen=${dialogOpen} POSTs=${posts().length} keys=${JSON.stringify(keys())} exitDisabled=${exitBtn(w).element.disabled}`)
      expect(posts()).toHaveLength(1)
    })
  }

  describe('every answer of the re-read', () => {
    it('(a) landed with new quantities: Exit live again, one POST on the next Confirm', async () => {
      const w = await show()
      await toStale(w, { dialogOpen: false })
      const d = clone(); d.strategies.find((x) => x.strategy_id === 1).positions.find((p) => p.contract_id === 776).net_quantity = 130
      releaseRead(d); await flushPromises()
      expect(exitBtn(w).element.disabled).toBe(false)
      answers[`POST ${URL}`] = { orders: [{ id: 9 }] }
      await openExit(w); await press(w)
      expect(posts()).toHaveLength(2)
      expect(new Set(keys()).size).toBe(2) // a second, deliberate exit on the NEW row
    })
    it('(b) landed with the position gone: no Exit control, no POST', async () => {
      const w = await show()
      await toStale(w, { dialogOpen: false })
      const d = movedBook(); d.strategies.find((x) => x.strategy_id === 1).positions.forEach((p) => { p.net_quantity = 0 })
      d.strategies.find((x) => x.strategy_id === 1).open_count = 0
      releaseRead(d); await flushPromises()
      expect(w.find('[data-testid="exit-selected-1"]').exists()).toBe(false) // no open leg: no Exit control
      expect(posts()).toHaveLength(1)
    })
    it('(c) failed: stays blocked, the read-failed state is shown, 0 more POSTs', async () => {
      const w = await show()
      await toStale(w, { dialogOpen: false })
      failRead(); await flushPromises() // the re-read fails
      answers['GET /paper/strategies'] = () => Promise.reject({ message: 'x', status: 503, parts: null })
      await adv(60000)
      expect(exitBtn(w).element.disabled).toBe(true)
      expect(w.find('[data-testid="paper-error-retry"]').exists()).toBe(true) // the page's own read-failed state
      await exitBtn(w).trigger('click'); await flushPromises(); await press(w)
      expect(posts()).toHaveLength(1)
    })
    it('(d) still pending for minutes: stays blocked, the user sees the reused sentence, 0 more POSTs', async () => {
      const w = await show()
      await toStale(w, { dialogOpen: false })
      await adv(10 * 60 * 1000)
      expect(exitBtn(w).element.disabled).toBe(true)
      expect(w.text()).toContain(PAPER_CHANGED_ELSEWHERE_TEXT)
      await exitBtn(w).trigger('click'); await flushPromises(); await press(w)
      expect(posts()).toHaveLength(1)
    })
    it('(e) empty list: no Exit, flag cleared, nothing thrown', async () => {
      const w = await show()
      await toStale(w, { dialogOpen: false })
      releaseRead({ ...clone(), strategies: [] }); await flushPromises()
      expect(w.find('[data-testid="exit-selected-1"]').exists()).toBe(false)
      expect(w.text()).not.toContain(PAPER_CHANGED_ELSEWHERE_TEXT)
    })
    it('(f) another storage event while stale: stays stale until a read LANDS', async () => {
      const w = await show()
      await toStale(w, { dialogOpen: false })
      await storageEvent(); await storageEvent()
      expect(exitBtn(w).element.disabled).toBe(true)
      const d = clone(); d.strategies.find((x) => x.strategy_id === 1).positions.find((p) => p.contract_id === 776).net_quantity = 130
      releaseRead(d); await flushPromises(); await adv(0)
      // a later read may still be in flight: until one lands the button stays off; once it lands it is on
      if (exitBtn(w).element.disabled) { answers['GET /paper/strategies'] = () => Promise.resolve({ data: d }); releaseRead(d); await adv(6000) }
      expect(exitBtn(w).element.disabled).toBe(false)
    })
    it('(g) dialog open when the flag is set: Confirm off; on a landed book that moved the dialog closes', async () => {
      const w = await show()
      await toStale(w, { dialogOpen: true })
      const c = w.find('[data-testid="paper-confirm-button"]')
      if (c.exists()) expect(c.element.disabled).toBe(true)
      releaseRead(movedBook()); await flushPromises()
      expect(posts()).toHaveLength(1)
      expect(w.find('[data-testid="paper-confirm-button"]').exists()).toBe(false)
    })
    it('attack: a read already IN FLIGHT when the flag is set lands with the OLD book: still stale; only the read that starts after it clears the flag', async () => {
      const w = await show()
      answers[`POST ${URL}`] = UNKNOWN
      await openExit(w); await press(w)
      const held = []
      answers['GET /paper/strategies'] = () => new Promise((resolve) => { held.push((d) => resolve({ data: d })) })
      await adv(6000) // the poll starts read A
      expect(held).toHaveLength(1)
      dropExitLock(1, exitLockFor(1)); dropOrderKey(1, 'exit')
      await storageEvent() // the flag is set while A is in flight; the release queues read B behind it
      await tick(w)
      held[0](clone()); await flushPromises() // A lands with the OLD book (leg 776 still 65)
      expect(exitBtn(w).element.disabled).toBe(true)
      await exitBtn(w).trigger('click'); await flushPromises(); await press(w)
      expect(posts()).toHaveLength(1)
      expect(held).toHaveLength(2) // B started after the release
      const d = clone(); d.strategies.find((x) => x.strategy_id === 1).positions.find((p) => p.contract_id === 776).net_quantity = 130
      held[1](d); await flushPromises()
      expect(exitBtn(w).element.disabled).toBe(false)
    })
    it('storage cleared (no marker): no flag from the release path; the lock waits for a deciding read, 1 POST', async () => {
      const w = await show()
      answers[`POST ${URL}`] = UNKNOWN
      await openExit(w); await press(w)
      globalThis.localStorage.clear()
      await storageEvent()
      await press(w)
      expect(posts()).toHaveLength(1)
    })
  })
})

describe('F1c addition (owner 29 Nov): this tab\'s OWN 201 holds the list stale until a read that started after it lands', () => {
  // reviewer run A1: strategy 1, leg 776, SELL 65: own Exit + Confirm answers 201, the re-read is held, the leg is ticked again, Exit + Confirm
  async function ownStored(w) {
    answers[`POST ${URL}`] = { orders: [{ id: 9 }] }
    holdRead()
    await openExit(w)
    await press(w)
    expect(posts()).toHaveLength(1)
    await tick(w)
  }
  it('before the re-read lands: Exit disabled, own-case sentence, a second Exit + Confirm sends nothing (1 POST)', async () => {
    const w = await show()
    await ownStored(w)
    await exitBtn(w).trigger('click'); await flushPromises(); await press(w)
    console.log(`F1C-OWN-PROOF POSTs=${posts().length} keys=${JSON.stringify(keys())} exitDisabled=${exitBtn(w).element.disabled}`)
    expect(posts()).toHaveLength(1)
    expect(exitBtn(w).element.disabled).toBe(true)
    expect(w.text()).toContain(PAPER_PLACED_NOT_REFRESHED_TEXT) // true here: this tab placed it
    expect(w.text()).not.toContain(PAPER_CHANGED_ELSEWHERE_TEXT)
  })
  it('a landed read that started after the 201 clears it: Exit live, one more POST on the next Confirm', async () => {
    const w = await show()
    await ownStored(w)
    const d = clone(); d.strategies.find((x) => x.strategy_id === 1).positions.find((p) => p.contract_id === 776).net_quantity = 130
    releaseRead(d); await flushPromises()
    expect(exitBtn(w).element.disabled).toBe(false)
    await openExit(w); await press(w)
    expect(posts()).toHaveLength(2)
  })
  it('a failed re-read keeps it: still disabled, no POST', async () => {
    const w = await show()
    await ownStored(w)
    failRead(); await flushPromises()
    answers['GET /paper/strategies'] = () => Promise.reject({ message: 'x', status: 503, parts: null })
    await adv(60000)
    expect(exitBtn(w).element.disabled).toBe(true)
    await exitBtn(w).trigger('click'); await flushPromises(); await press(w)
    expect(posts()).toHaveLength(1)
  })
  it('R2 F1: the exit was stored and the list read fails: the banner is the placed-but-not-loaded line, never "Nothing was changed"', async () => {
    const w = await show()
    await ownStored(w)
    failRead(); await flushPromises()
    answers['GET /paper/strategies'] = () => Promise.reject({ message: 'x', status: 503, parts: null })
    await adv(60000)
    expect(w.find('[data-testid="paper-error-error"]').text()).toBe(PAPER_REREAD_FAILED_TEXT)
    expect(w.text()).not.toContain('Nothing was changed')
  })
})
