// Issues 884, 885, 886: no order, stop or exit message says something the page does not know (ADR-016, ADR-017,
// ADR-330 (74), (75), (77)). Harness copied from exit-stale-list-f1c-1129.test.js.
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
import { dropExitLock, dropOrderKey, exitLockFor, resetExitLocks, saveAddLock } from '@/lib/unknownLocks'
import { PAPER_CHANGED_ELSEWHERE_TEXT, PAPER_STATE, PAPER_UNKNOWN_TEXT, paperPostOutcome } from '@/lib/tracking'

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




import { formOf, saveBody } from '@/lib/adjustPlan'
const fail = () => Promise.reject({ message: 'x', status: 503, parts: null })
const text = () => document.body.textContent
const NOTHING = /Nothing was changed|no order was placed/i

describe('884: a failed list read never says nothing changed while an exit is stored or unknown', () => {
  it('another tab decided the exit, then the list read fails: the decided sentence, with Retry', async () => {
    const w = await show()
    answers[`POST ${URL}`] = UNKNOWN
    await openExit(w)
    await press(w)
    answers['GET /paper/strategies'] = fail
    dropExitLock(1, exitLockFor(1))
    dropOrderKey(1, 'exit')
    window.dispatchEvent(new StorageEvent('storage', { key: 'ofo.exitUnknown' }))
    await flushPromises()
    expect(w.find('[data-testid="paper-error-retry"]').exists()).toBe(true)
    expect(text()).toContain(PAPER_CHANGED_ELSEWHERE_TEXT)
    expect(text()).not.toMatch(NOTHING)
  })
  it('this tab\'s exit is still unknown and the list read fails: the unknown sentence', async () => {
    const w = await show()
    answers[`POST ${URL}`] = UNKNOWN
    await openExit(w)
    await press(w)
    await w.get('[data-testid="paper-cancel"]').trigger('click')
    answers['GET /paper/strategies'] = fail
    await adv(10000)
    expect(text()).toContain(PAPER_UNKNOWN_TEXT)
    expect(text()).not.toMatch(NOTHING)
  })
  it('another tab\'s add ends unknown while the list is already failing: the line follows at once', async () => {
    answers['GET /paper/strategies'] = fail
    await show()
    saveAddLock(1, { at: Date.now(), out: false, before: '', key: 'k', sig: 's' })
    window.dispatchEvent(new StorageEvent('storage', { key: 'ofo.addUnknown' }))
    await flushPromises()
    expect(text()).toContain(PAPER_UNKNOWN_TEXT)
    expect(text()).not.toMatch(NOTHING)
  })
  it('a basket preparation lock is not an order: the usual line stays', async () => {
    saveAddLock('execute:7', { at: Date.now(), out: false, before: '', key: 'k', sig: 's' })
    answers['GET /paper/strategies'] = fail
    await show()
    expect(text()).not.toContain(PAPER_UNKNOWN_TEXT)
  })
  it('no order outstanding: the usual failed-list line stays', async () => {
    answers['GET /paper/strategies'] = fail
    await show()
    expect(text()).toContain('Could not load this list.') // ADR-330 (85)
  })
})

describe('885: a 583 (could not check whether already placed) is an unknown result', () => {
  it('is UNKNOWN: the key and the lock stay, no second post is sent', async () => {
    expect(paperPostOutcome({ status: 503, error_code: 'STRATEGY_VALIDATION_583' })).toBe(PAPER_STATE.UNKNOWN)
    answers[`POST ${URL}`] = () => Promise.reject({ message: 'x', status: 503, error_code: 'STRATEGY_VALIDATION_583', parts: { what_happened: 'W.', impact: 'No order was stored.', what_is_blocked: 'B.', next_action: 'N.' } })
    const w = await show()
    await openExit(w)
    await press(w)
    expect(exitLockFor(1)).not.toBeNull()
    expect(text()).toContain(PAPER_UNKNOWN_TEXT)
    expect(text()).not.toContain('No order was stored')
    await press(w)
    expect(posts()).toHaveLength(1)
  })
})

describe('886: a box the user cleared is sent, so the server refuses it by name (never silently kept)', () => {
  const shown = formOf({ playbook_id: 3, target: '60', stop: '50', stop_rupees: '1000', target_rupees: '900', max_adjustments: 2, time_exit: { hour: 15, minute: 0 } })
  const clear = (side) => ({ ...shown, stop: '', stopRupees: '', stopLast: side, stopTyped: { percent: false, rupees: false } })
  it('percent stop box cleared', () => expect(saveBody(clear('percent')).stop).toBe(''))
  it('rupee stop box cleared on a percent-based stop', () => expect(saveBody(clear('rupees')).stop).toBe(''))
  it('rupee stop box cleared on a rupee-based stop names the rupee box', () => {
    const body = saveBody({ ...clear('rupees'), stopSource: 'rupees' })
    expect(body.stop_rupees).toBe('')
    expect(body.stop).toBeUndefined()
  })
  it('no stop shown and none typed: nothing is sent', () => {
    const body = saveBody(formOf({ playbook_id: 3, target: '60' }))
    expect(body).toEqual({ playbook_id: 3, target: '60' })
  })
  it('rupee target box cleared switches the target off (ADR-305)', () => {
    const body = saveBody({ ...shown, target: '', targetRupees: '', targetLast: 'rupees' })
    expect(body.target).toBe('')
    expect(body.target_rupees).toBe('')
  })
  it('max adjustments cleared is sent', () => expect(saveBody({ ...shown, maxAdjustments: '' }).max_adjustments).toBe(''))
  it('time exit cleared is sent', () => expect(saveBody({ ...shown, timeExit: '' }).time_exit).toEqual({ at: '', on: '' }))
})
