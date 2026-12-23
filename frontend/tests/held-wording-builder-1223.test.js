// Spec basis: ADR-330 point (73): a real (held) position has the same screens as paper, with the real tag and the not-sent line; no paper wording.
// Unknown kind is never shown as paper (fail closed).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import TrackingPanel from '@/components/strategy/TrackingPanel.vue'
import { cardRows } from '@/lib/adjustDrawer'
import { basisTextFor } from '@/lib/positionKind'
import BOOK from '../../tests/fixtures/paper/strategy-63-roll.json'

let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (url) => {
    const a = answers[url]
    if (a === undefined) return Promise.reject(new Error(`unmocked ${url}`))
    return typeof a === 'function' ? a() : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond(u), post: (u) => respond(u), put: (u) => respond(u) } }
})
const t = (w, id) => w.find(`[data-testid="${id}"]`)
const LINE = 'Exit stored 10:32:00 at 41.00. Not sent to Zerodha. Place it in Kite.'
const never = () => new Promise(() => {})
const CATALOGUE = { underlying: 'NIFTY', contracts: BOOK.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
  instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` })) }

afterEach(() => vi.useRealTimers())
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
  answers = {
    '/paper/strategies/63': BOOK,
    '/catalogue/NIFTY/contracts?expiry=2026-11-03': CATALOGUE,
    '/strategies/outcome': never,
    '/strategies/leg-edit': never,
    '/market/exit-state': { closed: false },
  }
})
async function open(row) {
  answers['/paper/strategies/63'] = { ...BOOK, position_kind: row?.position_kind } // the book's own kind, as the route sends it
  answers['/strategies'] = { strategies: row ? [{ id: 63, ...row }] : [] }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
  await router.push({ path: '/strategy/builder', query: { strategy: '63' } })
  await router.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  return w
}

describe('builder: a position held at the broker is not labelled paper', () => {
  it('paper: unchanged', async () => {
    const w = await open({ position_kind: 'paper' })
    expect(t(w, 'paper-mode-label').text()).toBe('Paper mode - not real trades')
    expect(t(w, 'builder-real-tag').exists()).toBe(false)
    expect(w.text()).toContain('Paper average')
    w.unmount()
  })
  it('real with a stored action: the REAL tag, the record line, no paper wording', async () => {
    const w = await open({ position_kind: 'real', stored_not_sent: true, record: { text: LINE } })
    expect(t(w, 'paper-mode-label').exists()).toBe(false)
    expect(t(w, 'builder-real-tag').text()).toBe('REAL')
    expect(t(w, 'builder-record-line').text()).toBe(LINE)
    expect(w.text()).not.toContain('Paper average')
    expect(w.text()).toContain('Avg / entry')
    w.unmount()
  })
  it('real with no stored action: no record line', async () => {
    const w = await open({ position_kind: 'real' })
    expect(t(w, 'builder-record-line').exists()).toBe(false)
    w.unmount()
  })
  it('a kind nobody could read is not shown as paper', async () => {
    const w = await open(null)
    expect(t(w, 'paper-mode-label').exists()).toBe(false)
    expect(t(w, 'builder-real-tag').exists()).toBe(false)
    expect(w.text()).not.toContain('Paper average')
    w.unmount()
  })
})

const TRACKING = { state: 'LIVE', paper_pnl_text: '+65.00', total_text: '+65.00', booked_text: '+0.00', unbooked_text: '+65.00', detections: [],
  legs: [{ leg_index: 0, contract_id: 5, action: 'BUY', instrument: 'CE', strike: '22800.00', expiry: '2026-11-03', quantity: 65, entry_price_display: '10.00', current_price_display: '11.00', price_state: 'live', pnl_text: '+65.00', pnl_kind: 'open' }] }

describe('tracking panel and drawer', () => {
  for (const [kind, total, head] of [['paper', 'Paper P&L (not real): +65.00', 'Paper entry'], ['real', 'P&L: +65.00', 'Entry'], ['unknown', 'P&L: +65.00', 'Entry']]) {
    it(`${kind}: total and entry header`, async () => {
      answers['/strategies/63/tracking'] = TRACKING
      const w = mount(TrackingPanel, { props: { savedId: 63, kind }, global: { stubs: { AdjustSteps: true, PlanEntry: true } } })
      await flushPromises()
      expect(t(w, 'paper-pnl').text()).toContain(total)
      expect(w.find('thead th:nth-child(2)').text()).toBe(head)
      if (kind !== 'paper') expect(w.text()).not.toContain('Paper')
      w.unmount()
    })
  }
  it('the drawer label: paper as before, else P&L', () => {
    expect(cardRows(TRACKING)[0].label).toContain('Paper P&L (not real)')
    expect(cardRows(TRACKING, 'real')[0].label.startsWith('P&L')).toBe(true)
    expect(cardRows(TRACKING, 'unknown')[0].label.startsWith('P&L')).toBe(true)
  })
  it('the paper-fill price basis is shown for paper only', () => {
    expect(basisTextFor('paper', 'At paper fill prices')).toBe('At paper fill prices')
    expect(basisTextFor('real', 'At paper fill prices')).toBe(null)
    expect(basisTextFor('unknown', 'At paper fill prices for 1 of 2 legs; the rest at their entered prices')).toBe(null)
    expect(basisTextFor('real', 'At plan prices')).toBe('At plan prices')
  })
})
