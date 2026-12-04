// Fix 4 Dec (live paper test 2 Dec, 4 of 4 presses): "Add to Paper" whose answer did not arrive showed "Nothing was changed and no order was placed."
// although the order was stored. ADR-330 (74): an unknown result shows PAPER_UNKNOWN_TEXT only (data-testid paper-unknown); ADR-016/017: no retry offered.
// One test per answer state: absent (network), absent (timeout), failed (500/502/504, with and without a catalogue body), unreadable 2xx,
// stored then a later read failing, stated refusal (4xx with body), stated success, empty 2xx body.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import SaveDraftBar from '@/components/strategy/SaveDraftBar.vue'
import { resetExitLocks } from '@/lib/unknownLocks'
import { PAPER_UNKNOWN_TEXT } from '@/lib/tracking'
import { NEUTRAL_PARTS } from '@/services/api'

const FALSE_SENTENCE = 'Nothing was changed'
let orderAnswer
let listAnswer
const calls = []
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    if (method === 'GET' && url === '/strategies') return listAnswer()
    if (method === 'GET' && url === '/market/exit-state') return Promise.resolve({ data: { closed: false, sentence: null, next_open_at: null } })
    if (method === 'POST' && url === '/paper/strategies/7/orders') return orderAnswer()
    return Promise.reject(new Error(`unmocked ${method} ${url}`))
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b), patch: (u, b) => respond('PATCH', u, b) } }
})

const LEGS = [
  { id: 1, underlying: 'NIFTY', instrument_id: 'NSE_FO:1', contract_id: 101, lot_size: 65, action: 'SELL', lots: 1, expiry: '2026-12-08', strike: '22800.00', instrument_type: 'CE', planned_entry: '112.40', captured_at: '2026-12-02T10:00:00+05:30' },
]
const CURRENT = { id: 7, revision: 3, name: '"Condor"' }
const ok = (data) => () => Promise.resolve({ data })
const fail = (e) => () => Promise.reject(e)
const t = (w, id) => w.find(`[data-testid="${id}"]`)
const orderPosts = () => calls.filter((c) => c.method === 'POST' && c.url.startsWith('/paper/'))
const pageText = () => document.body.textContent

async function pressConfirm() {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<div/>' } }, { path: '/strategy/builder', component: { template: '<div/>' } }] })
  router.push('/')
  await router.isReady()
  const w = mount(SaveDraftBar, { props: { legs: LEGS, current: CURRENT }, global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  await t(w, 'add-to-paper').trigger('click')
  await flushPromises()
  document.querySelector('[data-testid="paper-confirm-button"]').click()
  await flushPromises()
  return w
}
function expectUnknownOnly() {
  const el = document.querySelector('[data-testid="paper-unknown"]')
  expect(el).not.toBeNull()
  expect(el.textContent).toContain(PAPER_UNKNOWN_TEXT)
  expect(pageText()).not.toContain('no order was placed')
  expect(pageText()).not.toContain(FALSE_SENTENCE + ' and')
  expect(document.querySelector('[data-testid="paper-error"]')).toBeNull()
  expect(document.querySelector('[data-testid="save-error"]')).toBeNull()
  expect(orderPosts()).toHaveLength(1) // no automatic retry
  const confirm = document.querySelector('[data-testid="paper-confirm-button"]')
  expect(confirm === null || confirm.disabled).toBe(true) // the button does not invite a second order
}

beforeEach(() => {
  resetExitLocks()
  globalThis.sessionStorage?.clear()
  document.body.innerHTML = ''
  calls.length = 0
  listAnswer = ok({ strategies: [] })
  orderAnswer = ok({ strategy_id: 7, orders: [] })
})

describe('Add to Paper: an unknown result never says "Nothing was changed"', () => {
  it('absent answer: a network error / lost connection', async () => {
    orderAnswer = fail({ message: 'Something went wrong. Please try again.', status: null })
    const w = await pressConfirm()
    expectUnknownOnly(); w.unmount()
  })
  it('absent answer: the client timeout (ECONNABORTED)', async () => {
    orderAnswer = fail({ message: 'x', status: null, code: 'ECONNABORTED' })
    const w = await pressConfirm()
    expectUnknownOnly(); w.unmount()
  })
  for (const status of [500, 502, 504]) {
    it(`failed: a ${status} with no body`, async () => {
      orderAnswer = fail({ message: 'x', status })
      const w = await pressConfirm()
      expectUnknownOnly(); w.unmount()
    })
    it(`failed: a ${status} whose body is a catalogue message saying nothing was changed`, async () => {
      orderAnswer = fail({ message: 'x', status, parts: { ...NEUTRAL_PARTS } })
      const w = await pressConfirm()
      expectUnknownOnly(); w.unmount()
    })
  }
  it('unreadable body on a 2xx: unknown', async () => {
    orderAnswer = fail({ message: 'x', status: 201, unreadable: true })
    const w = await pressConfirm()
    expectUnknownOnly(); w.unmount()
  })
  it('stored (201), then the list read that follows fails: no "Nothing was changed and no order was placed" is shown', async () => {
    listAnswer = fail({ message: 'x', status: null, parts: { ...NEUTRAL_PARTS } })
    const w = await pressConfirm()
    expect(orderPosts()).toHaveLength(1)
    expect(pageText()).not.toContain('no order was placed')
    w.unmount()
  })
  it('stated refusal (409 with a catalogue body): the server\'s own words, never the unknown text', async () => {
    const parts = { what_happened: 'These contracts are not open today.', impact: 'No paper order was stored.', what_is_blocked: 'Nothing was changed.', next_action: 'Pick another expiry.' }
    orderAnswer = fail({ message: 'x', status: 409, parts })
    const w = await pressConfirm()
    expect(document.querySelector('[data-testid="paper-error"]').textContent).toContain('Pick another expiry.')
    expect(document.querySelector('[data-testid="paper-unknown"]')).toBeNull()
    w.unmount()
  })
  it('stated success (201) and an empty 2xx body both end as stored, with no unknown line', async () => {
    for (const data of [{ strategy_id: 7, orders: [] }, '']) {
      document.body.innerHTML = ''; calls.length = 0; resetExitLocks(); globalThis.sessionStorage?.clear()
      orderAnswer = ok(data)
      const w = await pressConfirm()
      expect(document.querySelector('[data-testid="paper-unknown"]')).toBeNull()
      expect(pageText()).not.toContain('no order was placed')
      w.unmount()
    }
  })
})
