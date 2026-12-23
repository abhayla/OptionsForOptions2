// ADR-330 (80): Positions shows "Held at my broker P&L" from the server's own total, "Paper P&L" from the paper total only, and the
// Real filter shows the held positions. Spec basis: ADR-330 (80) (amends (10)); ADR-008 (the browser adds nothing).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import REAL from './fixtures/paper-strategies.json'

let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url) => {
    const a = answers[`${method} ${url.split('?')[0]}`]
    if (a === undefined) return Promise.reject({ message: 'no answer', parts: null, status: null })
    return Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u) => respond('POST', u) } }
})
import PositionsPage from '@/pages/PositionsPage.vue'
import { resetActiveAlerts } from '@/lib/paperAlerts'

const data = ({ held }) => {
  const d = JSON.parse(JSON.stringify(REAL))
  d.strategies.forEach((g) => { g.position_kind = 'paper' })
  d.totals.total_text = d.totals.total_after_text = '111.00'
  if (held) {
    Object.assign(d.strategies.find((x) => x.strategy_id === 1), { position_kind: 'real', held: { source: 'held_elsewhere', entry_at: '2026-11-20T04:00:00Z', broker: null, rules_start_at: null } })
    d.held_totals = { ...d.totals, total_text: '1,200.00', total_after_text: '1,200.00' }
  }
  return d
}
const mounted = []
async function open(list) {
  answers = { 'GET /paper/strategies': list, 'GET /positions': { strategies: [], has_outside: false, read_at: '2026-11-27T05:00:00Z', real_pnl: { state: 'empty' } } }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: PositionsPage, meta: { title: 'Positions' } }, { path: '/:p(.*)*', component: { template: '<div/>' } }] })
  router.push('/')
  await router.isReady()
  const w = mount(PositionsPage, { global: { plugins: [router] }, attachTo: document.body })
  mounted.push(w)
  await flushPromises()
  return w
}
const cards = (w) => w.findAll('[data-testid="paper-group"]').map((c) => c.attributes('data-strategy'))
const paperList = (w) => w.get('[data-testid="positions-paper"]')

beforeEach(() => { resetActiveAlerts(); globalThis.localStorage?.clear() })
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()); document.body.innerHTML = '' })

describe('the held total', () => {
  it('a third card with the server\'s own figure; Paper P&L keeps the paper figure', async () => {
    const w = await open(data({ held: true }))
    expect(w.get('[data-testid="totals-held"]').text()).toContain('1,200.00')
    expect(w.get('[data-testid="positions-totals"]').text()).toContain('Held at my broker P&L')
    expect(w.get('[data-testid="totals-paper"]').text()).toContain('111.00')
  })
  it('nothing held: two cards, as before', async () => {
    const w = await open(data({ held: false }))
    expect(w.find('[data-testid="totals-held"]').exists()).toBe(false)
  })
  it('the Real filter shows the held position only; Paper shows the others; All shows both', async () => {
    const w = await open(data({ held: true }))
    const all = cards(w)
    expect(all).toContain('1')
    await w.get('[data-testid="filter-real"]').trigger('click')
    expect(cards(w)).toEqual(['1'])
    expect(paperList(w).isVisible()).toBe(true)
    expect(w.find('[data-testid="paper-totals"]').exists()).toBe(false)
    await w.get('[data-testid="filter-paper"]').trigger('click')
    expect(cards(w)).toEqual(all.filter((id) => id !== '1'))
  })
  it('the Real filter with nothing held hides the list, as before', async () => {
    const w = await open(data({ held: false }))
    await w.get('[data-testid="filter-real"]').trigger('click')
    expect(paperList(w).isVisible()).toBe(false)
  })
})
