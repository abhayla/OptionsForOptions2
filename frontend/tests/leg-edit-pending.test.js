// Issue 953: a leg edit still waiting for its reply must not be lost or bypassed. Save, Add to Paper and the dialog's Confirm
// never record a price other than the one on screen, however slow POST /strategies/leg-edit is. Every reply here is held back
// and released by the test.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import BOOK from './fixtures/paper-book-63.json'

const calls = []
const edits = [] // held leg-edit requests
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    if (url === '/strategies/leg-edit') {
      if (body.edit.control === 'read') return new Promise(() => {})
      return new Promise((resolve, reject) => edits.push({ body, resolve, reject }))
    }
    const a = answers[`${method} ${url}`]
    if (a === undefined) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b) } }
})

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const leg = (n, extra = {}) => ({ id: `l${n}`, underlying: 'NIFTY', instrument_id: `NSE_FO:${n}`, contract_id: n, lot_size: 65,
  action: 'SELL', lots: 1, planned_entry: '48.00', captured_at: '2026-11-23T05:00:00Z', expiry: '2026-11-25', instrument_type: 'PE', strike: `23${n}00.00`, ...extra })

/** The server's answer to a held request: the request's own legs with its edit applied. */
function reply(held) {
  const { legs, edit, seq } = held.body
  const out = legs.map((l, i) => {
    const n = Number(l.instrument_id.split(':')[1])
    const mine = edit.index === i
    const price = edit.control === 'price' && mine ? edit.price : l.planned_entry
    const lots = edit.control === 'multiplier' ? l.base_lots * edit.multiplier : l.lots
    return { instrument_id: l.instrument_id, contract_id: n, lot_size: 65, action: l.action, lots, base_lots: l.base_lots, quantity: lots * 65,
      planned_entry: price, captured_at: l.captured_at, included: edit.control === 'include' && mine ? edit.included : l.included,
      price_source: (edit.control === 'price' && mine) || l.typed ? 'typed' : 'captured', hedge: false, instrument: 'PE', strike: `23${n}00.00`, expiry: '2026-11-25' }
  })
  return { data: { seq, legs: out, outcome: null, shape_name: null } }
}
async function release(i = 0) {
  const [held] = edits.splice(i, 1)
  held.resolve(reply(held))
  await flushPromises()
}
async function refuse() {
  const [held] = edits.splice(0, 1)
  held.reject({ status: 422, parts: { what_happened: 'That price is refused for a test reason.' } })
  await flushPromises()
}

beforeEach(() => {
  calls.length = 0
  edits.length = 0
  answers = {
    'GET /strategies': { strategies: [] },
    'GET /market/exit-state': { closed: false, sentence: null, next_open_at: null },
    'POST /strategies': { id: 70, revision: 1, name: 'Iron' },
    'POST /strategies/outcome': () => new Promise(() => {}),
  }
})

async function page(legs = [leg(1), leg(2)]) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
  await router.push('/strategy/builder')
  await router.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } }, attachTo: document.body })
  await flushPromises()
  w.vm.$.setupState.setLegs(legs)
  await flushPromises()
  return w
}
const box = (w, i) => w.findAll('[data-testid="price-input"]')[i]
async function type(w, i, price) {
  await box(w, i).setValue(price)
  await box(w, i).trigger('blur')
  await flushPromises()
}
const boxes = (w) => w.findAll('[data-testid="price-input"]').map((b) => b.element.value)
const prices = (w) => w.vm.$.setupState.legs.map((l) => l.planned_entry)
const off = (w, id) => t(w, id).element.disabled

describe('issue 953: an edit waiting for its reply', () => {
  it('two prices typed quickly are both kept', async () => {
    const w = await page()
    await type(w, 0, '52.00')
    await type(w, 1, '49.00')
    expect(edits).toHaveLength(1) // one at a time: the second is built from the first one's reply
    await release()
    expect(edits[0].body.legs.map((l) => l.planned_entry)).toEqual(['52.00', '48.00'])
    await release()
    expect(prices(w)).toEqual(['52.00', '49.00'])
    expect(boxes(w)).toEqual(['52.00', '49.00'])
    w.unmount()
  })
  it('a price then a strike step: the step is built from the price', async () => {
    const w = await page()
    await type(w, 0, '52.00')
    await w.findAll('[data-testid="strike-plus"]')[1].trigger('click')
    await release()
    expect(edits[0].body.edit.control).toBe('step')
    expect(edits[0].body.legs[0].planned_entry).toBe('52.00')
    w.unmount()
  })
  it('quick clicks of one control still add up, and after another edit they start from its reply', async () => {
    const w = await page()
    await w.findAll('[data-testid="strike-plus"]')[0].trigger('click')
    await w.findAll('[data-testid="strike-plus"]')[0].trigger('click')
    expect(edits.at(-1).body.edit).toMatchObject({ control: 'step', index: 0, steps: 2 })
    await type(w, 1, '49.00')
    await w.findAll('[data-testid="strike-plus"]')[0].trigger('click')
    expect(edits).toHaveLength(2) // the two step requests; the price and the third click wait
    await release(1)
    expect(edits.at(-1).body.edit.control).toBe('price')
    await release(1)
    expect(edits.at(-1).body.edit.control).toBe('step')
    expect(edits.at(-1).body.legs[1].planned_entry).toBe('49.00')
    w.unmount()
  })
  it('Save, Add to Paper and Save As are off with a line while it waits, and on after', async () => {
    const w = await page()
    expect(off(w, 'save-draft')).toBe(false)
    expect(off(w, 'add-to-paper')).toBe(false)
    await type(w, 0, '52.00')
    await type(w, 1, '49.00')
    for (const id of ['save-draft', 'add-to-paper', 'save-as', 'menu-add-to-paper']) expect(off(w, id), id).toBe(true)
    expect(t(w, 'edits-pending-note').exists()).toBe(true)
    await release()
    expect(off(w, 'save-draft')).toBe(true)
    await release()
    expect(off(w, 'save-draft')).toBe(false)
    expect(off(w, 'add-to-paper')).toBe(false)
    expect(t(w, 'edits-pending-note').exists()).toBe(false)
    w.unmount()
  })
  it('a paper dialog that is open while legs change shows the new figures and holds Confirm', async () => {
    const w = await page()
    await t(w, 'add-to-paper').trigger('click')
    await t(w, 'name-form').trigger('submit')
    await flushPromises()
    w.vm.$.setupState.editLeg({ control: 'price', index: 0, price: '52.00' })
    await flushPromises()
    expect(off(w, 'paper-confirm-button')).toBe(true)
    await t(w, 'paper-confirm-button').trigger('click')
    expect(calls.filter((c) => c.method !== 'GET' && c.url !== '/strategies/leg-edit' && c.url !== '/strategies/outcome' && !c.url.startsWith('/builder/draft'))).toEqual([])
    await release()
    expect(w.findAll('[data-testid="paper-price"]')[0].element.value).toBe('52.00')
    w.unmount()
  })
  it('a refused price does not stay in the box, and a queued edit does not wipe its message', async () => {
    const w = await page()
    await type(w, 0, '52.01')
    await type(w, 1, '49.00')
    await refuse()
    expect(w.text()).toContain('That price is refused for a test reason.')
    await release()
    expect(boxes(w)).toEqual(['48.00', '49.00'])
    expect(w.text()).toContain('That price is refused for a test reason.')
    w.unmount()
  })
  it('a cleared box shows the price the leg keeps', async () => {
    const w = await page()
    await type(w, 0, '')
    expect(edits).toHaveLength(0)
    expect(boxes(w)).toEqual(['48.00', '48.00'])
    w.unmount()
  })
  it('a refused untick does not leave the box unticked', async () => {
    const w = await page()
    await w.findAll('[data-testid="leg-tick"]')[0].setValue(false)
    await refuse()
    expect(w.findAll('[data-testid="leg-tick"]')[0].element.checked).toBe(true)
    w.unmount()
  })
  it('Clear all drops the edits: a late reply never brings the legs back', async () => {
    const w = await page()
    await type(w, 0, '52.00')
    await type(w, 1, '49.00')
    w.vm.$.setupState.clearAll()
    await flushPromises()
    await release()
    expect(w.vm.$.setupState.legs).toEqual([])
    expect(edits).toHaveLength(0)
    w.unmount()
  })
  it('removing a leg keeps the other leg\'s waiting price and never brings the removed one back', async () => {
    const w = await page()
    await type(w, 1, '49.00')
    w.vm.$.setupState.removeLeg(0)
    await flushPromises()
    await release() // the aborted request answers late
    expect(w.vm.$.setupState.legs.map((l) => l.id)).toEqual(['l2'])
    expect(edits[0].body.edit).toMatchObject({ control: 'price', index: 0, price: '49.00' })
    await release()
    expect(prices(w)).toEqual(['49.00'])
    expect(boxes(w)).toEqual(['49.00'])
    w.unmount()
  })
  it('a price waiting for a removed leg is dropped, never applied to the leg that took its row', async () => {
    const w = await page()
    await type(w, 0, '52.00')
    await type(w, 1, '49.00')
    w.vm.$.setupState.removeLeg(1)
    await flushPromises()
    await release()
    await release()
    expect(edits).toHaveLength(0)
    expect(prices(w)).toEqual(['52.00'])
    w.unmount()
  })
  it('opening another strategy drops the edits', async () => {
    const w = await page()
    await type(w, 0, '52.00')
    w.vm.$.setupState.openSaved([leg(7), leg(8)], 9, 1, 'Other')
    await flushPromises()
    await release()
    expect(prices(w)).toEqual(['48.00', '48.00'])
    expect(w.vm.$.setupState.legs.map((l) => l.id)).toEqual(['l7', 'l8'])
    w.unmount()
  })
  it('a leg still waiting for its entry holds Add to Paper', async () => {
    const w = await page([leg(1), leg(2, { planned_entry: null, captured_at: null, capturing: true })])
    expect(off(w, 'add-to-paper')).toBe(true)
    expect(off(w, 'save-draft')).toBe(true)
    w.unmount()
  })
})

describe('issue 953: Drafts Mode', () => {
  it('a paper strategy: Review and add is held, and an Exit all waits for the waiting edit', async () => {
    answers['GET /paper/strategies/63'] = BOOK
    answers['GET /catalogue/NIFTY/contracts?expiry=2026-11-03'] = { underlying: 'NIFTY', contracts: BOOK.positions.map((p) => ({ contract_id: p.contract_id,
      exchange_segment: 'NSE_FO', exchange_token: p.contract_id, instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `N${p.strike}${p.instrument}` })) }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
    await router.push({ path: '/strategy/builder', query: { strategy: '63' } })
    await router.isReady()
    const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
    await flushPromises()
    const state = w.vm.$.setupState
    state.editLeg({ control: 'multiplier', multiplier: 2 })
    await flushPromises()
    await release()
    state.editLeg({ control: 'price', index: 0, price: '52.00' })
    await flushPromises()
    expect(off(w, 'paper-review')).toBe(true)
    state.reviewPending()
    state.exitAllPaper()
    await flushPromises()
    expect(state.paperDialog).toBe(false)
    await release()
    expect(state.paperDialog).toBe(true)
    w.unmount()
  })
})
