// Build 977 check, M1 (ADR-356 (3)): on a placed paper trade with "Add Booked P&L" on, a leg was removed without a Confirm and Max Loss, the
// ratio and the "?" still showed the saved trade (−5,047.71) while the legs on screen could lose without limit.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

let answers = {}
let outcome = null
const asked = []
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (key, body) => {
    if (key === 'POST /paper/strategies/63/orders') return Promise.reject({ status: 503, message: 'x', parts: null }) // an unknown outcome
    if (key === 'POST /strategies/outcome') asked.push(body)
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
import MoneySummary from '@/components/strategy/MoneySummary.vue'
import { OPEN_LEGS_ONLY_TEXT } from '@/lib/targetBlock'
import { UPDATING_NUMBERS_TEXT } from '@/lib/sharedStateText'
import { paperBookLeg } from '@/lib/chartCard'
import { legsDifferFromBook } from '@/lib/paperDrafts'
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
const BOOKED = 'includes −Rs 5,000.00 booked'
const EDITED = {
  max_loss: null, max_loss_unlimited: true, max_loss_display: null, max_profit: '100.00', max_profit_unlimited: false, max_profit_display: '+100',
  what_can_i_make: 'EDITED make', what_can_i_lose: 'EDITED unlimited', where_do_i_start_losing: 'EDITED start',
  reward_risk: null, risk_reward: null, reward_risk_reason: 'EDITED no limit', breakevens: ['22500.00'], breakevens_display: ['22,500 (−0.1%)'],
}
const LOADED = ['NSE_FO:5572|BUY|1|72.60', 'NSE_FO:5587|BUY|1|80.95', 'NSE_FO:5585|SELL|1|108.00', 'NSE_FO:5574|SELL|1|63.25']
const WORDS = ['what_can_i_make', 'what_can_i_lose', 'where_do_i_start_losing']
let book
let reply
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
  book = { ...BOOK_63, ...WHOLE }
  reply = { ...plain, summary: { ...plain.summary, ...OPEN } }
  asked.length = 0
  // the server's rule: booked in unless include_booked is false; legs other than the book's lose without limit
  outcome = (body) => {
    const own = body.legs.length === 4 && body.legs.every((l) => LOADED.some((x) => x === [l.instrument_id, l.action, l.lots, l.planned_entry].join('|')))
    return { ...reply, summary: { ...reply.summary, ...(own ? {} : EDITED) }, ...(body.include_booked === false ? {} : { curve_includes_booked_text: BOOKED }) }
  }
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

const state = (w) => w.vm.$.setupState
const settle = async () => { await vi.advanceTimersByTimeAsync(300); await flushPromises() }
const edit = async (w, change) => { state(w).setLegs(change(state(w).legs.map((l) => ({ ...l })))); await settle() }
const first = (patch) => (legs) => legs.map((l, i) => (i ? l : { ...l, ...patch }))
const EDITS = {
  'a removed leg': (legs) => legs.slice(1),
  'an added leg': (legs) => [...legs, { ...legs[0], id: 'x', contract_id: 1, instrument_id: 'NSE_FO:1', strike: '22000.00' }],
  'more lots': first({ lots: 2 }),
  'another strike': first({ contract_id: 1, instrument_id: 'NSE_FO:1', strike: '22000.00' }),
  'the other side': first({ action: 'SELL' }),
  'another entry price': first({ planned_entry: '70.00' }),
  'a leg left out': first({ included: false }),
}
/** Every place that shows a figure of the trade, with the legs on screen losing without limit. */
async function expectOnScreenLegs(w) {
  expect(t(w, 'max-loss').text()).toBe('Unlimited')
  expect(t(w, 'max-profit').text()).toBe('+100')
  expect(t(w, 'reward-risk').text()).toBe('-')
  expect(t(w, 'reward-risk-reason').text()).toBe('(EDITED no limit)')
  expect(t(w, 'breakevens').text()).toBe('22,500 (−0.1%)')
  const seen = [await hint(w, 'max_profit'), await hint(w, 'max_loss'), await hint(w, 'breakeven_expiry')].join(' ')
  for (const k of WORDS) {
    expect(seen).toContain(EDITED[k])
    expect(seen).not.toContain(WHOLE[k])
  }
  for (const id of ['profit-left', 'loss-left', 'expiry-pair', 'extremes-charges-text', 'extremes-reason']) expect(t(w, id).exists()).toBe(false) // the saved trade's
  expect(t(w, 'tiles-basis').text()).toBe(OPEN_LEGS_ONLY_TEXT)
  const chart = w.findComponent(ChartCard)
  expect(chart.props('breakevens')).toEqual(['22500.00'])
  expect(t(w, 'summary-cards').text()).not.toContain('5,047.71')
  for (const p of ['paperTotal', 'closed']) expect(chart.props(p)).toBe(null)
  expect(chart.findAll('[data-testid="compact-head"]').map((h) => h.text()).join(' ')).toContain('(before charges)')
}

describe('build 977 M1: a figure describes the legs on screen', () => {
  it('the unedited trade shows the saved whole trade', async () => {
    const w = await open()
    expect(t(w, 'max-loss').text()).toBe('−5,047.71')
    expect(t(w, 'tiles-basis').text()).toBe(WHOLE.breakevens_basis_text)
    expect(t(w, 'curve-booked-text').text()).toBe(`(${BOOKED})`)
    expect(asked.at(-1).include_booked).toBeUndefined()
  })
  it.each(Object.entries(EDITS))('%s: every figure is the edited legs\' own, said to be without the booked P&L', async (_, change) => {
    const w = await open()
    await edit(w, change)
    await expectOnScreenLegs(w)
    expect(asked.at(-1).include_booked).toBe(false)
    expect(t(w, 'add-booked-switch').element.checked).toBe(true) // the user's choice stays; the line beside it says why it is not in
    expect(t(w, 'curve-booked-text').text()).toBe('(Open legs only: the booked P&L is not included.)')
  })
  it('an exit not confirmed yet is an edit too, and Discard brings the saved trade back', async () => {
    const w = await open()
    state(w).exitPaper(5587, 1)
    await settle()
    await expectOnScreenLegs(w)
    state(w).userCancelPaperDialog()
    await settle()
    expect(t(w, 'max-loss').text()).toBe('−5,047.71')
    await edit(w, EDITS['a removed leg'])
    await t(w, 'paper-discard').trigger('click')
    await settle()
    expect(t(w, 'max-loss').text()).toBe('−5,047.71')
    expect(t(w, 'reward-risk').text()).toBe('1.97')
    expect(t(w, 'profit-left').exists()).toBe(true)
    expect(w.findComponent(ChartCard).props('breakevens')).toEqual(['23066.67'])
    expect(asked.at(-1).include_booked).toBeUndefined()
  })
  it('until the edited legs\' answer lands no older figure stands: neither the saved trade\'s nor its open legs\'', async () => {
    const w = await open()
    outcome = () => new Promise(() => {})
    await edit(w, EDITS['a removed leg'])
    for (const id of ['max-loss', 'max-profit', 'reward-risk', 'breakevens']) expect(t(w, id).text()).toBe(UPDATING_NUMBERS_TEXT)
    expect(w.findComponent(ChartCard).props('breakevens')).toEqual([]) // the old curve has booked P&L in
  })
  it('an edit whose answer came with the leg-edit reply asks once more, without the booked P&L', async () => {
    const w = await open()
    const before = asked.length
    state(w).legs = state(w).legs.slice(1)
    state(w).applyOutcome({ ...reply, summary: { ...reply.summary, ...EDITED } })
    await settle()
    expect(asked.slice(before).map((b) => b.include_booked)).toEqual([false])
    await expectOnScreenLegs(w)
  })
  it('with the switch off an edited trade shows the same figures', async () => {
    const w = await open()
    await toggleOff(w)
    await edit(w, EDITS['a removed leg'])
    await expectOnScreenLegs(w)
  })
  it('a P&L table row is the book\'s only while contract, side, lots and entry are the fill\'s', () => {
    const own = { action: 'BUY', lots: 1, planned_entry: '72.60', pnl: '+10.00' }
    const leg = { instrument_id: 'a', action: 'BUY', lots: 1, planned_entry: '72.60' }
    const row = (l) => paperBookLeg(l, [l], new Map([['a', own]]))
    expect(row(leg)).toBe(own)
    for (const p of [{ planned_entry: '70.00' }, { lots: 2 }, { action: 'SELL' }]) expect(row({ ...leg, ...p })).toBe(null)
  })
  it('the order of the legs and the form of a number are not an edit', () => {
    const net = [{ contract_id: 1, instrument_id: 'a', action: 'BUY', lots: 2, planned_entry: '5.00' }, { contract_id: 2, instrument_id: 'b', action: 'SELL', lots: 1, planned_entry: '7.10' }]
    expect(legsDifferFromBook(net, [net[1], { ...net[0], lots: '2', planned_entry: '5' }])).toBe(false)
    expect(legsDifferFromBook(net, [])).toBe(true)
  })
  it('charges beside edited legs are never the saved trade\'s: no paper charges, the reply\'s own', async () => {
    const own = { total: '12.34' }
    reply = { ...reply, charges_breakdown: own }
    book = { ...book, charges_text: '47.71', charges_paid_text: '47.71' }
    const w = await open()
    const money = () => w.findComponent(MoneySummary)
    expect(money().props('paperCharges')).not.toBe(null)
    expect(money().props('charges')).toBe(null)
    await edit(w, EDITS['a removed leg'])
    expect(money().props('paperCharges')).toBe(null)
    expect(money().props('charges')).toEqual(own)
  })
  it('while the edited legs\' answer is slow, no line says "open legs only" beside a curve that says it includes booked', async () => {
    const w = await open()
    outcome = () => new Promise(() => {})
    await edit(w, EDITS['a removed leg'])
    expect(t(w, 'curve-booked-text').text()).toBe(`(${BOOKED})`) // the old curve, still on screen
    expect(t(w, 'tiles-basis').text()).not.toContain('Open legs only')
  })
  it('with the switch just turned off and the answer slow, the line does not contradict the curve either', async () => {
    const w = await open()
    outcome = () => new Promise(() => {})
    await toggleOff(w)
    expect(t(w, 'curve-booked-text').text()).toBe(`(${BOOKED})`)
    expect(t(w, 'tiles-basis').text()).not.toContain('Open legs only')
  })
})

const fail = () => Promise.reject({ status: 503, message: 'x', parts: null })
const pickLevel = async (w, level) => { state(w).pickTarget({ level }); await settle() }
const pickDate = async (w) => { state(w).pickTarget({ dateIndex: 1 }); await settle() }
/** Nothing that shows a figure of another leg set is left: the plain error state stands alone. */
function expectNoFigures(w) {
  expect(t(w, 'state-error').exists()).toBe(true)
  for (const id of ['numbers', 'summary-cards', 'tiles-basis', 'max-loss', 'curve-booked-text']) expect(t(w, id).exists()).toBe(false)
  expect(w.findComponent(ChartCard).exists()).toBe(false)
  expect(w.findComponent(MoneySummary).exists()).toBe(false)
  expect(w.text()).not.toContain(UPDATING_NUMBERS_TEXT)
}
describe.each([['a placed paper trade', () => {}], ['a plan with no paper book', (w) => state(w).leaveDrafts()]])('a failed request on %s', (_, prepare) => {
  const start = async () => {
    const w = await open()
    prepare(w)
    await settle()
    await pickLevel(w, '23000')
    expect(t(w, 'numbers').exists()).toBe(true)
    return w
  }
  it.each([['level', (w) => pickLevel(w, '23100')], ['date', pickDate]])('after a leg edit, then a target %s pick: no old figure stands', async (__, pick) => {
    const w = await start()
    const good = outcome
    outcome = fail
    await edit(w, EDITS['a removed leg'])
    expectNoFigures(w)
    await pick(w)
    expectNoFigures(w)
    outcome = good
    await pickLevel(w, '23200')
    expect(t(w, 'max-loss').text()).toBe('Unlimited')
  })
  it('the edit\'s own request fails while a target is picked: no old figure stands', async () => {
    const w = await start()
    outcome = fail
    await edit(w, EDITS['more lots'])
    expectNoFigures(w)
  })
  it('the same legs: a failed pick keeps their figures, marked stale', async () => {
    const w = await start()
    outcome = fail
    await pickLevel(w, '23100')
    expect(t(w, 'numbers').exists()).toBe(true)
    expect(state(w).targetStale).toBe(true)
  })
})
describe('a failed request after Discard', () => {
  it('does not bring the edited legs\' figures back over the saved trade', async () => {
    const w = await open()
    await pickLevel(w, '23000')
    await edit(w, EDITS['a removed leg'])
    outcome = fail
    await t(w, 'paper-discard').trigger('click')
    await settle()
    expectNoFigures(w)
  })
})
// The leg-edit reply's own outcome is computed without the chart options, the range and the target pick: it is never drawn. The page asks the
// outcome route, the one place those are honoured.
describe.each([['a paper trade with edited legs, Add Booked P&L off', (w) => toggleOff(w)], ['a plan with no paper book', (w) => state(w).leaveDrafts()]])('after a leg edit on %s', (_, prepare) => {
  it('the figures and chart are the outcome route\'s, asked with the options on screen', async () => {
    const w = await open()
    await prepare(w)
    await settle()
    await pickLevel(w, '23000')
    const stale = { ...reply, summary: { ...reply.summary, ...EDITED, max_profit_display: '+999999' } }
    answers['POST /strategies/leg-edit'] = (body) => Promise.resolve({ data: {
      legs: body.legs.map((l, i) => ({ ...l, lots: i ? l.lots : 2, price_source: 'captured' })),
      outcome: { ...stale, legs: body.legs.map((l, i) => ({ ...reply.legs[0], ...l, lots: i ? l.lots : 2 })) },
      seq: body.seq,
    } })
    const before = asked.length
    state(w).editLeg({ control: 'step', index: 0, direction: 1 })
    await settle()
    expect(asked.length).toBeGreaterThan(before)
    expect(asked.at(-1)).toMatchObject({ both_views: true, sd_bands: true, open_interest: true, target_level: '23000' })
    expect(asked.at(-1).legs[0].lots).toBe(2)
    expect(t(w, 'max-profit').text()).not.toBe('+999999')
  })
})
describe('the leg-edit request of a paper trade', () => {
  it('names the book without the booked P&L, so its outcome prices the fills', async () => {
    const w = await open()
    const sent = []
    answers['POST /strategies/leg-edit'] = (body) => { sent.push(body); return Promise.reject({ status: 503, message: 'x', parts: null }) }
    state(w).editLeg({ control: 'include', index: 0, included: false })
    await settle()
    expect(sent.at(-1).paper_strategy_id).toBe(63)
    expect(sent.at(-1).include_booked).toBe(false)
  })
})
