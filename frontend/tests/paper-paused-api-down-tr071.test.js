// TR-071: with the API stopped, Positions printed "Paper P&L paused - prices not live, as of <time>" about 46 times (once
// under every figure). The rule (UX-A09, FJ2-1) is once per page, and it also holds for a FAILED refresh of the list.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import REAL from './fixtures/paper-strategies.json'

let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const reply = (method) => (url) => {
    const a = answers[`${method} ${url}`]
    return a ? a() : Promise.reject({ message: 'no answer', parts: null, status: null })
  }
  return { ...actual, default: { get: reply('GET'), post: reply('POST') } }
})
import PositionsPage from '@/pages/PositionsPage.vue'
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'
import { TRACKING_REFRESH_MS } from '@/lib/tracking'
import { resetPlanWatchQueueForTests } from '@/lib/planWatchQueue'

const PAUSED = 'Paper P&L paused - prices not live'
const ok = (data) => () => Promise.resolve({ data })
const eight = () => {
  const d = JSON.parse(JSON.stringify(REAL))
  const live = d.strategies.find((s) => s.state === 'LIVE')
  d.strategies = Array.from({ length: 8 }, (_, i) => ({ ...JSON.parse(JSON.stringify(live)), strategy_id: 100 + i, name: `S${i}` }))
  d.answered_at = '2026-11-06T06:10:00Z'
  return d
}
// Plan watch rows loaded before the API stops: the case that printed the sentence once per trigger line (about 25 to 46 times)
const IDS = Array.from({ length: 8 }, (_, i) => 100 + i)
const watchLine = (key, section) => ({ key, kind: section === 'plan' ? 'target' : 'index_exit', section, label: key, unit: 'pnl_rupees', fires_at: '1000.00', now: '400.00', distance_rs: '600.00', distance_pct: '60.00', state: 'watching', reason: null })
const WATCHES = () => ({ as_of: null, items: IDS.map((id) => ({ strategy_id: id, state: 'ok', refusal: null, status: null, watch: {
  strategy_id: id, as_of: '2026-11-06T06:10:00Z', as_of_text: 'As of 11:40:00 IST', plan_state: 'planned', no_plan_text: null, armed_heading: null, paused: null,
  lines: [watchLine('T-07', 'plan'), watchLine('SL-1', 'plan'), watchLine('trigger-3', 'armed')],
} })) })
const mounted = []
async function open(component, props = {}) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/p', component, meta: { title: 'T', parent: 'Positions', view: 'current' } }, { path: '/positions/current-positions', component: { template: '<div/>' } }, { path: '/strategy/builder', component: { template: '<div/>' } }] })
  router.push('/p')
  await router.isReady()
  const w = mount(component, { props, attachTo: document.body, global: { plugins: [router] } })
  mounted.push(w)
  await flushPromises()
  return w
}
const apiStops = async () => { answers = {}; await vi.advanceTimersByTimeAsync(TRACKING_REFRESH_MS * 2); await flushPromises() }
const times = (w) => w.text().split(PAUSED).length - 1
beforeEach(() => { answers = { 'GET /paper/strategies': ok(eight()), 'GET /features': ok({ order_path: 'on' }) }; vi.useFakeTimers(); resetPlanWatchQueueForTests() })
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()); vi.useRealTimers(); document.body.innerHTML = '' })

describe('TR-071: the API stops under a loaded list', () => {
  it('Positions, 8 strategies: the paused sentence once, with its as-of time; every figure a dash', async () => {
    const w = await open(PositionsPage)
    await apiStops()
    expect(times(w)).toBe(1)
    expect(w.text()).toContain(`${PAUSED}, as of`)
    expect(w.findAll('[data-testid="paper-total"]').map((e) => e.text())).toEqual(Array(8).fill('—'))
  })

  it('Positions with plan-watch rows loaded: still once; no trigger line repeats it, every now and distance a dash', async () => {
    answers[`GET /plan-watch?strategy_ids=${IDS.join(',')}`] = ok(WATCHES())
    const w = await open(PositionsPage)
    await vi.advanceTimersByTimeAsync(1000)
    await flushPromises()
    expect(w.findAll('[data-testid="plan-watch-line"]')).toHaveLength(24)
    await apiStops()
    expect(w.findAll('[data-testid="plan-watch-line"]')).toHaveLength(24)
    expect(times(w)).toBe(1)
    expect(w.findAll('[data-testid="pw-now"], [data-testid="pw-distance"]').map((e) => e.text())).toEqual(Array(48).fill('—'))
  })

  it('the list on its own (no totals strip above it): once', async () => {
    const w = await open(PaperStrategies)
    await apiStops()
    expect(times(w)).toBe(1)
  })

  it('the builder\'s compact list: once', async () => {
    const w = await open(PaperStrategies, { compact: true })
    await apiStops()
    expect(times(w)).toBe(1)
  })
})
