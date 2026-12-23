// ADR-330 (79): a position held at the user's broker books the price he types on every exit; the box starts empty, no live price is
// waited for, and a paper exit keeps the server's price. Through the real Positions list (the Alerts door mounts the same component)
// and the one dialog the builder also uses. Spec basis: ADR-330 (79), ADR-292 (2) (market hours, as the held entry), ADR-330 (28).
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
    if (a === undefined && url === '/market/exit-state') return Promise.resolve({ data: { closed: false, sentence: null, next_open_at: null } })
    if (a === undefined) return Promise.reject({ message: 'no answer', parts: null, status: null })
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), delete: (u) => respond('DELETE', u) } }
})
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'
import { resetActiveAlerts } from '@/lib/paperAlerts'
import { resetExitLocks } from '@/lib/unknownLocks'

const URL = '/paper/strategies/1/orders'
const HELD = { source: 'held_elsewhere', entry_at: '2026-11-20T04:00:00Z', broker: null, rules_start_at: null }
const book = ({ held, paused = false }) => {
  const d = JSON.parse(JSON.stringify(REAL))
  const g = d.strategies.find((x) => x.strategy_id === 1)
  if (held) Object.assign(g, { held: HELD, position_kind: 'real', stored_not_sent: true })
  if (paused) {
    g.state = 'PAUSED'
    g.positions.forEach((p) => Object.assign(p, { price_state: 'stale', ltp: null, ltp_text: null }))
  }
  return d
}
const mounted = []
async function openExit(data) {
  answers = { 'GET /paper/strategies': data, [`POST ${URL}`]: () => Promise.resolve({ data: { orders: [] } }) }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: PaperStrategies }, { path: '/strategy/builder', component: { template: '<div/>' } }] })
  router.push('/')
  await router.isReady()
  const w = mount(PaperStrategies, { global: { plugins: [router] }, attachTo: document.body })
  mounted.push(w)
  await flushPromises()
  await w.get('[data-testid="select-leg-1-776"]').setValue(true)
  await w.get('[data-testid="exit-selected-1"]').trigger('click')
  await flushPromises()
  return w
}
const confirmButton = (w) => w.get('[data-testid="paper-confirm-button"]')
const posted = () => calls.filter((c) => c.method === 'POST' && c.url === URL)

beforeEach(() => { calls.length = 0; resetActiveAlerts(); resetExitLocks(); globalThis.localStorage?.clear(); globalThis.sessionStorage?.clear() })
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()); document.body.innerHTML = '' })

describe('held exit: the typed price', () => {
  it('the box starts empty, Confirm waits for it, and the typed text is what is sent', async () => {
    const w = await openExit(book({ held: true }))
    const box = w.get('[data-testid="paper-price"]')
    expect(box.element.value).toBe('')
    expect(confirmButton(w).element.disabled).toBe(true)
    await box.setValue('41.023') // ADR-334 (proposed): a held average takes two decimals, never three
    expect(confirmButton(w).element.disabled).toBe(true)
    await box.setValue('41.00')
    await confirmButton(w).trigger('click')
    await flushPromises()
    expect(posted()).toHaveLength(1)
    expect(posted()[0].body.orders.map((o) => [o.kind, o.price])).toEqual([['exit', '41.00']])
    expect(posted()[0].body.prices_not_live_confirmed).toBeUndefined()
  })
  it('prices not live: the typed price still goes, after the not-live line is ticked (as for a held entry)', async () => {
    const w = await openExit(book({ held: true, paused: true }))
    await w.get('[data-testid="paper-price"]').setValue('41.00')
    expect(confirmButton(w).element.disabled).toBe(true)
    await w.get('[data-testid="paper-not-live-ack"]').setValue(true)
    await confirmButton(w).trigger('click')
    await flushPromises()
    expect(posted()[0].body.orders[0].price).toBe('41.00')
    expect(posted()[0].body.prices_not_live_confirmed).toBe(true)
  })
  it('a paper exit has no price box and sends no price of the page', async () => {
    const w = await openExit(book({ held: false }))
    expect(w.find('[data-testid="paper-price"]').exists()).toBe(false)
    expect(w.find('[data-testid="paper-exit-price"]').exists()).toBe(true)
    await confirmButton(w).trigger('click')
    await flushPromises()
    expect(posted()[0].body.orders[0].price).toBe('0')
  })
  it('a paper exit on prices that are not live stays blocked', async () => {
    const w = await openExit(book({ held: false, paused: true }))
    expect(confirmButton(w).element.disabled).toBe(true)
  })
})
