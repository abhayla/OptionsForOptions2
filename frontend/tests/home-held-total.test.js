// ADR-330 (80): Home does not lose held money. The positions held at the user's broker have their own figure on Home, the server's
// held total under the words Positions uses; it is never added to the Total P&L (paper) figure.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import LIST from './fixtures/paper-strategies.json'

let paperAnswer
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: (url) => {
    if (url === '/strategies') return Promise.resolve({ data: { strategies: [] } })
    if (url === '/alerts/active') return Promise.resolve({ data: { count: 0, alerts: [] } })
    if (url === '/paper/strategies') return Promise.resolve({ data: paperAnswer })
    return Promise.resolve({ data: { state: 'NOT_CONNECTED', answered_at: '2026-11-23T03:50:09+00:00', indices: [] } })
  } } }
})
import HomeOverviewPage from '@/pages/HomeOverviewPage.vue'
import { resetActiveAlerts } from '@/lib/paperAlerts'

class FakeSocket { constructor(url) { this.url = url; this.readyState = 0 } send() {} close() { this.readyState = 3 } }
const HELD = { source: 'held_elsewhere', entry_at: '2026-11-20T04:00:00Z', broker: null, rules_start_at: null }
const data = ({ held, paused = false }) => {
  const d = JSON.parse(JSON.stringify(LIST))
  d.strategies.forEach((g) => { g.position_kind = 'paper' })
  Object.assign(d.totals, { total_text: '0.00', total_after_text: '0.00' })
  if (held) {
    Object.assign(d.strategies.find((x) => x.strategy_id === 1), { position_kind: 'real', held: HELD })
    d.held_totals = { ...d.totals, total_text: '+1,200.00', total_after_text: '+1,200.00', ...(paused ? { total_text: null, total_after_text: null, after_charges_reason: 'prices_not_live' } : {}) }
  }
  return d
}
async function home() {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/home/overview', component: HomeOverviewPage }, { path: '/:rest(.*)', component: { template: '<div />' } }] })
  router.push('/home/overview')
  await router.isReady()
  const w = mount(HomeOverviewPage, { global: { plugins: [router] } })
  await flushPromises()
  return w
}
const fig = (w, id) => w.get(`[data-testid="home-${id}-figure"]`).text()

beforeEach(() => { resetActiveAlerts(); vi.stubGlobal('WebSocket', FakeSocket) })
afterEach(() => vi.unstubAllGlobals())

describe('Home: the held total', () => {
  it('its own figure, labelled as on Positions; Total P&L stays the paper figure', async () => {
    paperAnswer = data({ held: true })
    const w = await home()
    expect(w.get('[data-testid="home-held-pnl"] dt').text()).toContain('Held at my broker P&L')
    expect(fig(w, 'held-pnl')).toBe('+1,200.00')
    expect(fig(w, 'pnl')).toBe('0.00')
  })
  it('nothing held: no such figure', async () => {
    paperAnswer = data({ held: false })
    expect((await home()).find('[data-testid="home-held-pnl"]').exists()).toBe(false)
  })
  it('held prices not live: a dash and the held paused sentence, never a number', async () => {
    paperAnswer = data({ held: true, paused: true })
    const w = await home()
    expect(fig(w, 'held-pnl')).toBe('—')
    expect(w.get('[data-testid="home-held-pnl-note"]').text()).toContain('P&L paused - prices not live')
    expect(w.get('[data-testid="home-held-pnl-note"]').text()).not.toContain('Paper')
  })
  it('a held position with no readable held total: the figure stays, as not read (never dropped silently)', async () => {
    paperAnswer = data({ held: true })
    delete paperAnswer.held_totals
    const w = await home()
    expect(fig(w, 'held-pnl')).toBe('—')
    expect(w.get('[data-testid="home-held-pnl-note"]').text().length).toBeGreaterThan(0)
  })
})
