// D-04 (TR-039): at the plan's maximum the SERVER says so in the paper book reply (adjustment_block); the confirm list only
// shows it and turns Confirm off for an order of a kind the server does not list as still taken (ADR-318 (5)).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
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

const BLOCK = { message: { what_happened: 'These orders open or add to a leg, and there is no room left: plan maximum of 2 reached.', impact: 'i', what_is_blocked: 'b', next_action: 'Close or reduce legs instead.' }, allowed_kinds: ['exit', 'settle', 'stop'] }
const row = (kind, key = kind) => ({ key, contract_id: 5, side: kind === 'exit' ? 'BUY' : 'SELL', text: 'NIFTY 22800 CE', lots: 1, lot_size: 65, price: '10.00', kind })
const q = (id) => document.body.querySelector(`[data-testid="${id}"]`)

beforeEach(() => { answers = { '/market/exit-state': { closed: false } } })
afterEach(() => { document.body.innerHTML = '' })

async function dialog(orders, adjustmentBlock) {
  const w = mount(PaperConfirmDialog, { props: { open: true, orders, adjustmentBlock }, attachTo: document.body })
  await flushPromises()
  return w
}

describe('confirm list at the plan maximum', () => {
  for (const orders of [[row('add')], [row('open')], [row('exit'), row('open')]]) {
    it(`${orders.map((o) => o.kind).join(' + ')}: Confirm is off and the server's words are shown`, async () => {
      const w = await dialog(orders, BLOCK)
      expect(q('paper-confirm-button').disabled).toBe(true)
      expect(q('paper-adjustment-limit').textContent).toBe(`${BLOCK.message.what_happened} ${BLOCK.message.next_action}`)
      w.unmount()
    })
  }
  it('only reducing orders: Confirm is on, nothing said', async () => {
    const w = await dialog([row('exit')], BLOCK)
    expect(q('paper-confirm-button').disabled).toBe(false)
    expect(q('paper-adjustment-limit')).toBeNull()
    w.unmount()
  })
  it('a bought leg is left to the server (ADR-358: a wing is never refused): Confirm is on', async () => {
    const w = await dialog([{ ...row('add'), side: 'BUY' }], BLOCK)
    expect(q('paper-confirm-button').disabled).toBe(false)
    w.unmount()
  })
  it('no block in the reply: Confirm is on', async () => {
    const w = await dialog([row('add')], null)
    expect(q('paper-confirm-button').disabled).toBe(false)
    expect(q('paper-adjustment-limit')).toBeNull()
    w.unmount()
  })
  it('the builder hands the book reply\'s block to the list', async () => {
    const catalogue = { underlying: 'NIFTY', contracts: BOOK.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
      instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` })) }
    Object.assign(answers, { '/paper/strategies/63': { ...BOOK, adjustment_block: BLOCK }, '/strategies': { strategies: [] }, '/catalogue/NIFTY/contracts?expiry=2026-11-03': catalogue })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
    await router.push({ path: '/strategy/builder', query: { strategy: '63' } })
    await router.isReady()
    const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
    await flushPromises()
    expect(w.findComponent(PaperConfirmDialog).props('adjustmentBlock')).toEqual(BLOCK)
    w.unmount()
  })
})
