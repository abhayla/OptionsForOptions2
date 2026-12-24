// Issue #959 (ADR-341): the cards without a "?" (Live Strategies, Positions) of a placed trade whose worst result is above zero. A position
// typed in as "Held at my broker" is REAL and keeps its own book, so it follows the same rule as a paper trade: the signed Max Loss and,
// beside it, the server's sentence for exactly that figure. A real trade sent from the app has no book here: it keeps the served 0.
// The strings are the server's (tests_app/test_held_worst_result_959.py asserts the same form on the real routes).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { echoSeq } from './helpers/echoSeq'
import LIST from './fixtures/paper-strategies.json'

let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const get = (url) => (answers[url] ? answers[url]() : Promise.reject(Object.assign(new Error(`unmocked ${url}`), { status: 404 })))
  return { ...actual, default: { get, post: () => Promise.resolve({ data: {} }) } }
})
import LiveStrategyCard from '@/components/live/LiveStrategyCard.vue'
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'

const SENTENCE = 'Worst result at expiry: +Rs 4,952.29, after about ₹47.71 of charges and taxes. Whole trade: the booked P&L of +Rs 5,000.00 is included.'
const HELD = { source: 'held_elsewhere', entry_at: '2026-11-12T09:20:00+05:30', broker: null, rules_start_at: null }
const WORST = { max_loss: '4952.29', max_loss_text: '+4,952.29', what_can_i_lose: SENTENCE, extremes_reason_text: null, held: HELD }
const LOSS = { ...WORST, max_loss: '-5047.71', max_loss_text: '−5,047.71', what_can_i_lose: 'At most ₹5,047.71 at expiry.' }
const ok = (data) => () => Promise.resolve({ data })
const has = (w, id) => w.find(`[data-testid="${id}"]`).exists()
const text = (w, id) => w.get(`[data-testid="${id}"]`).text()

class FakeSocket {
  static all = []
  constructor() { this.sent = []; FakeSocket.all.push(this) }
  send(t) { this.sent.push(t) }
  close() {}
  push(obj) { this.onopen?.(); this.onmessage?.({ data: JSON.stringify(echoSeq(this, obj)) }) }
}
const OUTCOME = { state: 'COMPUTED', underlying: 'NIFTY', status_label: null, spot_level: '25575.00', spot_at: '2026-11-23T11:18:00+05:30', answered_at: '2026-11-23T11:18:01+05:30', legs: [],
  summary: { max_profit: '1985.00', max_loss: '0', max_profit_display: '+1,985', max_loss_display: '0', what_can_i_lose: 'At most ₹0.00 at expiry.', breakevens_display: [] } }
const contract = { contract_id: 5, exchange_segment: 'NSE_FO', exchange_token: 1005, instrument_type: 'PE', expiry: '2026-11-25', strike: '25400.00', lot_size: 65, symbol: 'NIFTY5' }
const book = (over) => ({ strategy_id: 155, underlying: 'NIFTY', answered_at: '2026-11-23T11:18:00+05:30', state: 'LIVE', orders: [{ id: 1 }],
  positions: [{ contract_id: 5, net_quantity: -65, average: '88.50', expiry: '2026-11-25', price_at: '2026-11-23T11:18:00+05:30' }],
  max_profit_text: '+9,000.00', breakevens_display: [], ...over })
const router = async () => {
  const r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:x(.*)*', component: { template: '<div/>' } }] })
  await r.push('/')
  return r
}
async function liveCard() {
  answers['/catalogue/NIFTY/contracts?expiry=2026-11-25'] = ok({ contracts: [contract] })
  const strategy = { id: 155, name: 'S', underlying: 'NIFTY', status: 'draft', status_word: 'Running', has_order: true, position_kind: 'real' }
  const w = mount(LiveStrategyCard, { props: { strategy }, global: { plugins: [await router()] } })
  await flushPromises()
  FakeSocket.all[0].push(OUTCOME)
  await flushPromises()
  return w
}

beforeEach(() => { answers = {}; FakeSocket.all = []; global.WebSocket = FakeSocket })
afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers() })

describe('Live Strategies card of a position typed in as held at the broker', () => {
  it('shows the signed worst result and its sentence', async () => {
    answers['/paper/strategies/155'] = ok(book(WORST))
    const w = await liveCard()
    expect([text(w, 'live-max-loss'), text(w, 'live-worst-result')]).toEqual(['+4,952.29', SENTENCE])
  })
  it('a worst result that is a loss keeps its figure and adds no line', async () => {
    answers['/paper/strategies/155'] = ok(book(LOSS))
    const w = await liveCard()
    expect([text(w, 'live-max-loss'), has(w, 'live-worst-result')]).toEqual(['−5,047.71', false])
  })
  it('a newer read of the book that failed shows neither the figure nor the sentence', async () => {
    let now = 1e12
    vi.spyOn(Date, 'now').mockImplementation(() => now)
    answers['/paper/strategies/155'] = ok(book(WORST))
    const w = await liveCard()
    answers['/paper/strategies/155'] = () => Promise.reject(new Error('down'))
    now += 60000
    FakeSocket.all[0].push(OUTCOME)
    await flushPromises()
    expect([text(w, 'live-max-loss'), has(w, 'live-worst-result')]).toEqual(['-', false])
  })
  it('a real trade sent from the app has no book: the served 0, no profit claimed', async () => {
    answers['/strategies/155'] = ok({ id: 155, definition: { underlying: 'NIFTY', legs: [{ contract_id: 5, contract_state: 'live', exchange_segment: 'NSE_FO', exchange_token: 1005,
      action: 'SELL', instrument: 'PE', strike: '25400', expiry: '2026-11-25', quantity: 65, planned_entry: '88.50', captured_at: '2026-11-23T09:20:00+05:30' }] } })
    const w = await liveCard()
    expect([text(w, 'live-max-loss'), has(w, 'live-worst-result'), has(w, 'live-legs-as-saved')]).toEqual(['0', false, true])
  })
})

describe('Positions card', () => {
  const show = async (over) => {
    answers['/paper/strategies'] = ok({ ...LIST, strategies: [{ ...LIST.strategies.find((s) => s.open_count > 0), position_kind: 'real', position_kind_text: null, ...over }] })
    const w = mount(PaperStrategies, { global: { plugins: [await router()] } })
    await flushPromises()
    return w
  }
  it('a held position shows the signed worst result and its sentence', async () => {
    const w = await show(WORST)
    expect([text(w, 'paper-max-loss'), text(w, 'paper-worst-result')]).toEqual(['+4,952.29', SENTENCE])
  })
  it('no line beside a loss, an absent figure or a closed result', async () => {
    for (const over of [LOSS, { ...WORST, max_loss: null, max_loss_text: null }, { ...WORST, closed_text: 'Closed: result +Rs 4,952.29.' }]) {
      const w = await show(over)
      expect([text(w, 'paper-max-loss'), has(w, 'paper-worst-result')]).toEqual([over.max_loss_text ?? '—', false])
    }
  })
  it('a refresh that failed shows neither the figure nor the sentence', async () => {
    vi.useFakeTimers()
    const w = await show(WORST)
    expect(has(w, 'paper-worst-result')).toBe(true)
    answers['/paper/strategies'] = () => Promise.reject(new Error('down'))
    await vi.advanceTimersByTimeAsync(120000)
    await flushPromises()
    expect([text(w, 'paper-max-loss'), has(w, 'paper-worst-result')]).toEqual(['—', false])
    w.unmount()
  })
})
