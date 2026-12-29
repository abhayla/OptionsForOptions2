// Issue #957 (ADR-338 proposed): with "Add Booked P&L" ON, the words a user opens beside each tile are about the same trade as the tile.
// The issue's case: CE spread 23000/23200 at 50/50, booked -5000, charges 47.71. The open legs' own sentence is "At no level at expiry,
// before about ₹47.71 ..."; the whole trade loses below 23,067.30. The book's sentences are the server's
// (tests/engine/test_whole_trade_words_957.py asserts the same strings); this file checks what the screen shows.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

let answers = {}
let outcome = null
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (key, body) => {
    if (key === 'POST /paper/strategies/63/orders') return Promise.reject({ status: 503, message: 'x', parts: null }) // an unknown outcome
    if (key === 'POST /strategies/outcome') return Promise.resolve(outcome(body)).then((data) => ({ data }))
    const [method, url] = key.split(' ')
    const a = answers[key] ?? legacy(answers, method, url)
    return a === undefined || a === null ? Promise.reject(new Error(`unmocked ${key}`)) : typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (url) => respond(`GET ${url}`), post: (url, body) => respond(`POST ${url}`, body) } }
})
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import SummaryCards from '@/components/strategy/SummaryCards.vue'
import ChartCard from '@/components/strategy/ChartCard.vue'
import { OPEN_LEGS_ONLY_TEXT } from '@/lib/targetBlock'
import { UPDATING_NUMBERS_TEXT } from '@/lib/sharedStateText'
import { legacy } from './_paperList'
import plain from './fixtures/outcome-target-plain.json'
import BOOK_63 from './fixtures/paper-book-63.json'

const BASIS = 'Whole trade: the booked P&L of −Rs 5,000.00 is included.'
const WHOLE = {
  max_profit: '9952.29', max_profit_text: '+9,952.29', max_loss: '-5047.71', max_loss_text: '−5,047.71',
  breakevens: ['23067.30'], breakevens_display: ['23,067 (+0.3%)'], breakevens_curve: ['23066.67'],
  breakevens_basis_text: 'Breakevens include the booked P&L and about ₹47.71 of charges and taxes.',
  what_can_i_make: `At most ₹9,952.29 at expiry, including about ₹47.71 of charges and taxes. ${BASIS}`,
  what_can_i_lose: `At most ₹5,047.71 at expiry, including about ₹47.71 of charges and taxes. ${BASIS}`,
  where_do_i_start_losing: `If NIFTY ends below 23,067.30 at expiry, including about ₹47.71 of charges and taxes. ${BASIS}`,
  reward_risk: '1.97', risk_reward: '0.51', reward_risk_reason: null,
}
const OPEN = {
  what_can_i_make: 'At most ₹14,952.29 at expiry, including about ₹47.71 of charges and taxes.',
  what_can_i_lose: 'At most ₹47.71 at expiry, including about ₹47.71 of charges and taxes.',
  where_do_i_start_losing: 'At no level at expiry, before about ₹47.71 of charges and taxes.',
  reward_risk: '313.40', risk_reward: '0.00', reward_risk_reason: null, charges: '47.71', breakevens: ['23000.00'],
}
const WORDS = ['what_can_i_make', 'what_can_i_lose', 'where_do_i_start_losing']
let book
let reply
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
  book = { ...BOOK_63, ...WHOLE }
  reply = { ...plain, summary: { ...plain.summary, ...OPEN } }
  outcome = () => reply
})
afterEach(() => vi.useRealTimers())

const t = (w, id) => w.find(`[data-testid="${id}"]`)
async function open() {
  const contracts = BOOK_63.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
    instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
  answers = { 'GET /paper/strategies/63': book, 'GET /strategies': { strategies: [] }, 'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts } }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
  await router.push({ path: '/strategy/builder', query: { strategy: '63' } })
  await router.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  return w
}
/** The text on screen once the "?" beside a figure is tapped. */
async function hint(w, figure) {
  const mark = w.findComponent(SummaryCards).find(`[data-figure="${figure}"]`)
  await mark.find('[data-testid="figure-hint-mark"]').trigger('click')
  const text = mark.find('[data-testid="figure-hint-text"]').text()
  await mark.find('[data-testid="figure-hint-mark"]').trigger('click')
  return text
}
const toggleOff = async (w) => {
  await t(w, 'add-booked-switch').setValue(false)
  await vi.advanceTimersByTimeAsync(250)
  await flushPromises()
}

describe('#957: the switch ON', () => {
  it('each "?" says the whole trade\'s sentence and never the open legs\' one', async () => {
    const w = await open()
    expect(t(w, 'max-loss').text()).toBe('−5,047.71')
    const seen = [await hint(w, 'max_profit'), await hint(w, 'max_loss'), await hint(w, 'breakeven_expiry')]
    WORDS.forEach((k, i) => {
      expect(seen[i]).toContain(WHOLE[k])
      expect(seen[i]).not.toContain(OPEN[k])
    })
    expect(seen.join(' ')).not.toContain('At no level')
  })
  it('the ratio is the whole trade\'s, both ways round, and its reason when there is none', async () => {
    const w = await open()
    expect(t(w, 'reward-risk').text()).toBe('1.97')
    await t(w, 'ratio-switch').trigger('click')
    expect(t(w, 'reward-risk').text()).toBe('0.51')
    const reason = 'the charges could not be priced, so the ratio is not shown'
    Object.assign(book, { reward_risk: null, risk_reward: null, reward_risk_reason: reason })
    const none = await open()
    expect(t(none, 'reward-risk').text()).toBe('-')
    expect(t(none, 'reward-risk-reason').text()).toBe(`(${reason})`)
  })
  it('a paper reply without the sentences shows none, never the open legs\' "At no level"', async () => {
    for (const k of [...WORDS, 'reward_risk', 'risk_reward', 'reward_risk_reason']) delete book[k]
    const w = await open()
    for (const id of ['max_profit', 'max_loss', 'breakeven_expiry']) {
      const text = await hint(w, id)
      for (const k of WORDS) expect(text).not.toContain(OPEN[k])
    }
    expect(t(w, 'reward-risk').exists()).toBe(false)
  })
  it('a curve whose booked P&L could not be read says so and carries the open legs\' marks', async () => {
    const sentence = 'Booked profit and loss could not be read, so these figures are for the open legs only.'
    reply = { ...reply, curve_includes_booked_text: 'includes −Rs 5,000.00 booked' }
    expect((await open()).findComponent(ChartCard).props('breakevens')).toEqual(['23066.67'])
    reply = { ...reply, curve_includes_booked_text: undefined, curve_booked_unreadable_text: sentence }
    const w = await open()
    expect(t(w, 'curve-booked-text').text()).toBe(`(${sentence})`)
    expect(w.findComponent(ChartCard).props('breakevens')).toEqual(['23000.00'])
  })
})

describe('#957: the switch OFF', () => {
  it('each "?" and the ratio are the open legs\', under the line that says open legs only', async () => {
    const w = await open()
    await toggleOff(w)
    expect(t(w, 'tiles-basis').text()).toBe(OPEN_LEGS_ONLY_TEXT)
    expect(await hint(w, 'breakeven_expiry')).toContain(OPEN.where_do_i_start_losing)
    expect(await hint(w, 'max_loss')).toContain(OPEN.what_can_i_lose)
    expect(t(w, 'reward-risk').text()).toBe('313.40')
  })
})

describe('#957: the switch turned back on while the reply is pending', () => {
  it('the marks stay on the basis of the curve still drawn (the open legs\')', async () => {
    const w = await open()
    await toggleOff(w)
    outcome = () => new Promise(() => {})
    await t(w, 'add-booked-switch').setValue(true)
    await vi.advanceTimersByTimeAsync(250)
    await flushPromises()
    expect(w.findComponent(ChartCard).props('breakevens')).toEqual(['23000.00'])
  })
})

describe('#957: figures that are being updated', () => {
  it('while an exit\'s outcome is unknown the tiles hold, no sentence or ratio of another leg set shows, and no basis line contradicts the curve\'s caption', async () => {
    outcome = () => new Promise(() => {}) // the exit is confirmed before the outcome answers (this reply's prices are not live)
    const w = await open()
    w.vm.$.setupState.exitPaper(book.positions.find((p) => p.net_quantity !== 0).contract_id, 1)
    await flushPromises()
    await t(w, 'paper-confirm-button').trigger('click')
    await flushPromises()
    expect(w.vm.$.setupState.wholeTrade).toBe(false)
    outcome = () => ({ ...reply, curve_includes_booked_text: 'includes −Rs 5,000.00 booked' })
    w.vm.$.setupState.pickBooked(true) // asks again, the switch still ON
    await vi.advanceTimersByTimeAsync(250)
    await flushPromises()
    expect(t(w, 'max-loss').text()).toBe(UPDATING_NUMBERS_TEXT)
    expect(t(w, 'reward-risk').text()).toBe(UPDATING_NUMBERS_TEXT)
    expect(t(w, 'breakevens').text()).toBe(UPDATING_NUMBERS_TEXT)
    for (const figure of ['max_profit', 'max_loss', 'breakeven_expiry']) {
      const text = await hint(w, figure)
      for (const k of WORDS) {
        expect(text).not.toContain(OPEN[k])
        expect(text).not.toContain(WHOLE[k])
      }
      expect(text).not.toContain('Exact value')
    }
    expect(t(w, 'curve-booked-text').text()).toContain('booked') // the curve drawn has booked P&L in
    expect(t(w, 'tiles-basis').text()).toBe('') // so no "Open legs only: the booked P&L is not included" over it
    expect(t(w, 'summary-basis').exists()).toBe(false)
    expect(w.findComponent(ChartCard).props('breakevens')).toEqual([]) // the curve has booked P&L in; the open legs' marks do not fit it
  })
})
