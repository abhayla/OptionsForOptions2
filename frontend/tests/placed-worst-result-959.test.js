// Issue #959 (ADR-341): a placed trade whose worst result is above zero. The tile read 4,952.29 while the "?" beside it said "At most
// ₹0.00". What the screen shows: the signed worst result in the tile, the sentence, the exact value and the ratio's reason; a plan shows 0.
// The strings are the server's (tests/engine/test_placed_worst_result_959.py and tests_app/test_placed_worst_result_959.py assert the same).
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (key, body) => {
    const [method, url] = key.split(' ')
    const a = answers[key] ?? legacy(answers, method, url)
    return a === undefined || a === null ? Promise.reject(new Error(`unmocked ${key}`)) : Promise.resolve({ data: typeof a === 'function' ? a(body) : a })
  }
  return { ...actual, default: { get: (url) => respond(`GET ${url}`), post: (url, body) => respond(`POST ${url}`, body) } }
})
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import SummaryCards from '@/components/strategy/SummaryCards.vue'
import { legacy } from './_paperList'
import { signedExact } from '@/lib/summaryFigures'
import plain from './fixtures/outcome-target-plain.json'
import BOOK_63 from './fixtures/paper-book-63.json'

const STT = 'Holding a bought option to expiry in the money adds STT on its value. STT is not charged if the option is exited before expiry.'
const REASON = 'the worst result at expiry is above zero'
const WHOLE = { // booked +5,000 on the 23,000 / 23,200 spread at 50 / 50, charges 47.71
  max_loss: '4952.29', max_loss_text: '+4,952.29', reward_risk: null, risk_reward: null, reward_risk_reason: REASON,
  what_can_i_lose: `Worst result at expiry: +Rs 4,952.29, after about ₹47.71 of charges and taxes. ${STT} Whole trade: the booked P&L of +Rs 5,000.00 is included.`,
}
const OPEN = { // the owner's card, 50 / 60, nothing booked: the open legs of a placed trade
  max_loss: '0', max_loss_display: '+702', max_loss_unlimited: false, worst_result_text: '+702.29', reward_risk: null, risk_reward: null,
  reward_risk_reason: REASON, charges: '47.71', what_can_i_lose: `Worst result at expiry: +Rs 702.29, after about ₹47.71 of charges and taxes. ${STT}`,
}
const PLAN = { ...OPEN, max_loss_display: '0', reward_risk_reason: 'max loss is 0', what_can_i_lose: `At most ₹0.00 at expiry, including about ₹47.71 of charges and taxes. ${STT}` }
delete PLAN.worst_result_text

const t = (w, id) => w.find(`[data-testid="${id}"]`)
async function open(book, summary) {
  const contracts = BOOK_63.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
    instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
  answers = { 'GET /paper/strategies/63': { ...BOOK_63, ...book }, 'GET /strategies': { strategies: [] },
    'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts },
    'POST /strategies/outcome': { ...plain, summary: { ...plain.summary, ...summary } } }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
  await router.push({ path: '/strategy/builder', query: { strategy: '63' } })
  await router.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  return w
}
async function shown(w) {
  const mark = w.findComponent(SummaryCards).find('[data-figure="max_loss"]')
  await mark.find('[data-testid="figure-hint-mark"]').trigger('click')
  return { tile: t(w, 'max-loss').text(), hint: mark.find('[data-testid="figure-hint-text"]').text(), ratio: t(w, 'reward-risk').text(),
    reason: t(w, 'reward-risk-reason').text(), percent: t(w, 'max-loss-percent').exists() }
}

describe('#959: Max Loss of a placed trade whose worst result is above zero', () => {
  it('tile, sentence, exact value and ratio reason all say +4,952.29, with no percentage', async () => {
    const got = await shown(await open(WHOLE, PLAN))
    expect(got.tile).toBe('+4,952.29')
    expect(got.hint).toContain(WHOLE.what_can_i_lose)
    expect(got.hint).toContain('Exact value: +4952.29')
    expect(got.hint).not.toContain('At most')
    expect([got.ratio, got.reason, got.percent]).toEqual(['-', `(${REASON})`, false])
  })
  it('a position typed in as held at the broker (a real one) says the same', async () => {
    const got = await shown(await open({ ...WHOLE, held: { source: 'held_elsewhere', entry_at: '2026-10-29T09:20:00+05:30', broker: null, rules_start_at: null } }, PLAN))
    expect([got.tile, got.reason]).toEqual(['+4,952.29', `(${REASON})`])
    expect(got.hint).toContain(WHOLE.what_can_i_lose)
  })
  it('with Add Booked P&L off the open legs say their own signed worst result', async () => {
    const w = await open(WHOLE, OPEN)
    await t(w, 'add-booked-switch').setValue(false)
    await new Promise((r) => setTimeout(r, 300))
    await flushPromises()
    const got = await shown(w)
    expect([got.tile, got.reason]).toEqual(['+702', `(${REASON})`])
    expect(got.hint).toContain(OPEN.what_can_i_lose)
    expect(got.hint).toContain('Exact value: +702.29')
  })
  it('a loss keeps its minus sign in the exact value', async () => {
    const got = await shown(await open({ ...WHOLE, max_loss: '-5047.71', max_loss_text: '−5,047.71' }, PLAN))
    expect(got.tile).toBe('−5,047.71')
    expect(got.hint).toContain('Exact value: -5047.71')
  })
})

describe('the exact value under Max Loss carries the sign of the tile above it', () => {
  const LOSING = { ...PLAN, max_loss: '24833.71', max_loss_display: '−24,834' }
  delete LOSING.worst_result_text
  const exact = (hint) => hint.match(/Exact value: (\S+?)(?=$|[^0-9.+-])/)?.[1]
  it('a plan or open-legs loss, served as a positive amount, reads with the tile\'s minus', async () => {
    const w = await open(WHOLE, LOSING)
    await t(w, 'add-booked-switch').setValue(false)
    await new Promise((r) => setTimeout(r, 300))
    await flushPromises()
    const got = await shown(w)
    expect([got.tile, exact(got.hint)]).toEqual(['−24,834', '-24833.71'])
  })
  it.each([
    ['24833.71', '−24,834', '-24833.71'],
    ['-22721.71', '−22,721.71', '-22721.71'],
    ['4952.29', '+4,952.29', '+4952.29'],
    ['0', '0', '0'],
    ['-0.00', '0.00', '0.00'],
    ['unlimited', 'Unlimited', 'unlimited'],
    ['24833.71', '-', '24833.71'],
  ])('signedExact(%s, %s) is %s', (raw, tile, want) => expect(signedExact(raw, tile)).toBe(want))
})

describe('#959: while building', () => {
  it('the card shows 0 and its sentence says 0', async () => {
    const w = mount(SummaryCards, { props: { maxLoss: PLAN.max_loss_display, maxLossExact: PLAN.max_loss, whatCanILose: PLAN.what_can_i_lose, summary: PLAN } })
    const mark = w.find('[data-figure="max_loss"]')
    await mark.find('[data-testid="figure-hint-mark"]').trigger('click')
    expect(t(w, 'max-loss').text()).toBe('0')
    expect(mark.text()).toContain('At most ₹0.00 at expiry')
  })
})
