// ADR-330 (78)(b) + ADR-016..019: what the Alerts page does when the exit was accepted or is still out. The Alerts page "Exit the position" opens the ONE shared paper
// exit confirmation (PaperStrategies' door: usePaperExit gate + PaperConfirmDialog + addToPaper) for that alert's strategy, on the page.
// Nothing exits before the user confirms there, and the alert is answered only when that exit order is accepted. Real case 25 Nov: the alert on strategy 7 sent the user to the builder instead.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'

let answers = {}
let calls = []
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const reply = (method) => (url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`]
    return a ? a() : Promise.reject({ message: 'no answer', parts: null, status: null })
  }
  return { ...actual, default: { get: reply('GET'), post: reply('POST') } }
})

import AlertsPage from '@/pages/AlertsPage.vue'
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import { resetActiveAlerts, resetOpenRecords } from '@/lib/paperAlerts'
import { withPriceTexts } from './_priceTexts'
import { toPaperList } from './_paperList'

const alertRow = (id, sid = 7) => ({
  id, strategy_id: sid, strategy_name: `"Trade ${id}"`, kind: 'plan_loss_stop', text: `Loss stop ${id} reached`,
  fired_at: '2026-11-25T05:32:20Z', fired_line: 'Fired at 11:02', no_longer_true_since: null, no_longer_true_line: null,
  position_kind: 'paper', position_kind_text: null, answers: [{ code: 'exit', label: 'Exit the position' }, { code: 'continue', label: 'Continue with the position' }],
})
const leg = (i, over = {}) => withPriceTexts({
  leg_index: i, instrument_id: `NSE_FO:${i + 1}`, action: i % 2 ? 'SELL' : 'BUY', instrument: i < 2 ? 'PE' : 'CE',
  strike: `${22300 + i * 100}.00`, expiry: '2026-11-03', quantity: 65, entry_price: '114.25', entry_at: '2026-10-28T05:03:09Z',
  current_price: '113.60', price_state: 'live', price_at: '2026-10-28T11:30:00+05:30', exit_price: null, exited_at: null, ...over,
})
const strat = (over = {}) => withPriceTexts({
  strategy_id: 7, name: '"Trade 1"', underlying: 'NIFTY', started_at: '2026-10-28T05:03:10Z', state: 'LIVE',
  pause_reason: null, as_of: null, total: '71.50', booked: '0.00', unbooked: '71.50', legs: [leg(0), leg(1), leg(2), leg(3)], ...over,
})
const paperList = (...s) => () => Promise.resolve({ data: toPaperList({ strategies: s, answered_at: '2026-10-28T06:00:00Z' }) })

let r
async function mountPage() {
  r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div/>' } }] })
  r.push('/alerts/active')
  await r.isReady()
  const w = mount(AlertsPage, { global: { plugins: [r] }, attachTo: document.body })
  await flushPromises()
  return w
}
const dialog = (w) => w.findComponent(PaperConfirmDialog)
const posts = () => calls.filter((c) => c.method === 'POST')
const exitPosts = () => posts().filter((c) => /\/paper\/strategies\/\d+\/orders/.test(c.url))
const clickExit = async (w) => { await w.get('[data-testid="alert-answer-exit"]').trigger('click'); await flushPromises() }

beforeEach(() => {
  answers = {}
  calls = []
  resetActiveAlerts()
  resetOpenRecords()
  answers['GET /alerts/active'] = () => Promise.resolve({ data: { count: 1, alerts: [alertRow(1)] } })
  answers['POST /alerts/1/answer'] = () => Promise.resolve({ data: { id: 1 } })
})
afterEach(() => { document.body.innerHTML = '' })

const confirm = async (w) => { dialog(w).vm.$emit('confirm', dialog(w).props('orders')); await flushPromises() }
const answerPosts = () => posts().filter((c) => c.url === '/alerts/1/answer')

describe('after and during the exit post', () => {
  it('the answer fails after an accepted exit: the page never says no order was placed', async () => {
    answers['GET /paper/strategies'] = paperList(strat())
    answers['POST /paper/strategies/7/orders'] = () => Promise.resolve({ status: 201, data: { orders: [] } })
    answers['POST /alerts/1/answer'] = () => Promise.reject({ parts: null, status: null })
    const w = await mountPage()
    await clickExit(w)
    await confirm(w)
    expect(answerPosts()).toHaveLength(1)
    const text = w.get('[data-testid="alert-answer-error"]').text()
    expect(text).toContain('Exit placed on paper.')
    expect(text).not.toContain('no order was placed')
    w.unmount()
  })
  it('Cancel while the exit is out keeps the door, and the alert is answered when it is accepted', async () => {
    answers['GET /paper/strategies'] = paperList(strat())
    let accept = null
    answers['POST /paper/strategies/7/orders'] = () => new Promise((resolve) => { accept = () => resolve({ status: 201, data: { orders: [] } }) })
    const w = await mountPage()
    await clickExit(w)
    await confirm(w)
    document.querySelector('[data-testid="paper-cancel"]').click()
    await flushPromises()
    expect(dialog(w).exists() && dialog(w).props('open')).toBe(true)
    accept()
    await flushPromises()
    expect(answerPosts()).toHaveLength(1)
    w.unmount()
  })
})
