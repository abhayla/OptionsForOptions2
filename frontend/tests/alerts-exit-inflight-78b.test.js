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
import { CHANGED_ELSEWHERE_EXIT } from '@/lib/priceState'
import { TRACKING_REFRESH_MS } from '@/lib/tracking'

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
    const off = () => ['paper-cancel', 'modal-close'].map((id) => document.querySelector(`[data-testid="${id}"]`).disabled)
    expect(off()).toEqual([false, false])
    await confirm(w)
    expect(off()).toEqual([true, true]) // 919: they do nothing while the exit is out, so they look it
    document.querySelector('[data-testid="paper-cancel"]').click()
    await flushPromises()
    expect(dialog(w).exists() && dialog(w).props('open')).toBe(true)
    accept()
    await flushPromises()
    expect(answerPosts()).toHaveLength(1)
    w.unmount()
  })
})

// Issue 761 (ADR-330 (3), (12); ADR-019): one open exit per strategy until the first answers.
describe('#761: a second alert cannot open a second exit', () => {
  const two = () => Promise.resolve({ data: { count: 2, alerts: [alertRow(1), alertRow(2)] } })
  const exits = (w) => w.findAll('[data-testid="alert-answer-exit"]')
  it('while the first door is loading, and while its post is out, the other alert\'s Exit is off; the first is still answered', async () => {
    answers['GET /alerts/active'] = two
    let list = null
    answers['GET /paper/strategies'] = () => new Promise((resolve) => { list = () => resolve(paperList(strat())()) })
    let accept = null
    answers['POST /paper/strategies/7/orders'] = () => new Promise((resolve) => { accept = () => resolve({ status: 201, data: { orders: [] } }) })
    const w = await mountPage()
    await exits(w)[0].trigger('click')
    await flushPromises()
    expect(exits(w)[1].attributes('disabled')).toBeDefined() // the door has not opened yet
    list()
    await flushPromises()
    await confirm(w)
    expect(exits(w)[1].attributes('disabled')).toBeDefined() // the post is out
    await exits(w)[1].trigger('click')
    await flushPromises()
    accept()
    await flushPromises()
    expect(exitPosts()).toHaveLength(1)
    expect(answerPosts()).toHaveLength(1)
    w.unmount()
  })
  it.each([
    ['the list read fails', () => Promise.reject({ parts: null, status: null })],
    ['the strategy has no open leg', paperList()],
    ['the list is unreadable', () => Promise.resolve({ data: {} })],
  ])('a door that never opens a dialog frees the Exit buttons: %s', async (_name, reply) => {
    answers['GET /paper/strategies'] = reply
    answers['GET /strategies'] = () => Promise.resolve({ data: { strategies: [] } })
    const w = await mountPage()
    await clickExit(w)
    expect(exits(w)[0].attributes('disabled')).toBeUndefined()
    w.unmount()
  })
})

// Issue 762 (ADR-330 (3)): a dialog the page closes says why, on the Alerts page.
describe('#762: a list refresh that closes the dialog says why', () => {
  it('the legs changed elsewhere: the dialog closes and the sentence stays on the page', async () => {
    vi.useFakeTimers()
    try {
      answers['GET /paper/strategies'] = paperList(strat())
      const w = await mountPage()
      await clickExit(w)
      expect(dialog(w).props('open')).toBe(true)
      answers['GET /paper/strategies'] = paperList(strat({ legs: [leg(0, { quantity: 130 }), leg(1), leg(2), leg(3)] }))
      await vi.advanceTimersByTimeAsync(TRACKING_REFRESH_MS + 100)
      await flushPromises()
      expect(w.find('[data-testid="alerts-exit-door"]').exists()).toBe(false)
      expect(w.get('[data-testid="alerts-exit-done"]').text()).toContain(CHANGED_ELSEWHERE_EXIT)
      expect(exits(w)[0].attributes('disabled')).toBeUndefined()
      w.unmount()
    } finally { vi.useRealTimers() }
  })
  const exits = (w) => w.findAll('[data-testid="alert-answer-exit"]')
  it('the user\'s own Cancel says nothing', async () => {
    answers['GET /paper/strategies'] = paperList(strat())
    const w = await mountPage()
    await clickExit(w)
    document.querySelector('[data-testid="paper-cancel"]').click()
    await flushPromises()
    expect(w.find('[data-testid="alerts-exit-done"]').exists()).toBe(false)
    w.unmount()
  })
})

// ADR-330 (78)(b): the server answers the alert in the exit's own transaction; an exit later READ as stored answers none.
describe('a lost reply read back as stored never answers another alert', () => {
  it('exit from alert 1 loses its reply; with alert 2\'s door open the book shows it stored: alert 2 is not answered', async () => {
    vi.useFakeTimers()
    try {
      const settle = async (ms = 0) => { await vi.advanceTimersByTimeAsync(ms); await flushPromises() }
      answers['GET /alerts/active'] = () => Promise.resolve({ data: { count: 2, alerts: [alertRow(1), alertRow(2)] } })
      answers['GET /paper/strategies'] = paperList(strat())
      answers['POST /paper/strategies/7/orders'] = () => Promise.reject({ parts: null, status: null })
      const w = await mountPage()
      const exits = () => w.findAll('[data-testid="alert-answer-exit"]')
      await exits()[0].trigger('click')
      await settle()
      const first = dialog(w).props('orders').slice(0, 1)
      dialog(w).vm.$emit('confirm', first)
      await settle()
      dialog(w).vm.$emit('cancel')
      await settle()
      await exits()[1].trigger('click')
      await settle()
      answers['GET /paper/strategies'] = paperList(strat({ legs: [0, 1, 2, 3].map((i) => leg(i, i === first[0].contract_id - 1 ? { exit_price: '113.60', exited_at: '2026-10-28T06:01:00Z' } : {})) }))
      await settle(60000)
      expect(w.text()).not.toContain('We could not confirm the order') // the later read decided it: stored
      expect(posts().filter((c) => c.url === '/alerts/2/answer')).toHaveLength(0)
      expect(posts().filter((c) => c.url === '/alerts/1/answer')).toHaveLength(0)
      expect(exitPosts()).toHaveLength(1)
      expect(calls.filter((c) => c.url === '/alerts/active').length).toBeGreaterThan(1) // the list is read again
      w.unmount()
    } finally { vi.useRealTimers() }
  })
})
