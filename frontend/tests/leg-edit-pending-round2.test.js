// Issue 953, second round (independent check): leg ids, a Save / paper order already in flight, the multiplier box and a leg
// stuck "capturing". Every reply that matters is held back and released by the test.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import LegPicker from '@/components/strategy/LegPicker.vue'
import { useBuilderHold } from '@/stores/builderHold'
import { CLEAR_UNDO_SECONDS_KEY } from '@/lib/legEdit'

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
  if (legs) w.vm.$.setupState.setLegs(legs)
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

const SETTINGS = { groups: [{ settings: [{ key: 'limits.multiplier_max', value: '50' }, { key: CLEAR_UNDO_SECONDS_KEY, value: '10' }] }] }
const state = (w) => w.vm.$.setupState
const ids = (w) => state(w).legs.map((l) => l.id)
const held = () => {
  const h = {}
  h.promise = new Promise((resolve) => (h.resolve = resolve))
  h.answer = () => h.promise
  return h
}
const chosen = (n) => ({ id: `NSE_FO:${n}`, action: 'BUY', lots: 1, c: { contract_id: n, symbol: `N${n}`, expiry: '2026-11-25', instrument_type: 'PE', strike: `23${n}00.00`, lot_size: 65 } })
async function pick(w, n) {
  await w.findComponent(LegPicker).vm.$.setupState.addChosen([chosen(n)], 'NIFTY')
  await flushPromises()
}

describe('issue 953: a leg id names one leg for the whole page life', () => {
  it('after the builder is left and opened again, a new leg never takes a held leg\'s id, and its price stays on it', async () => {
    const first = await page([])
    await pick(first, 1)
    await pick(first, 2)
    const kept = state(first).legs.map(({ capturing: _gone, ...l }) => ({ ...l, planned_entry: '48.00', captured_at: '2026-11-23T05:00:00Z' }))
    first.unmount()
    useBuilderHold().hold({ legs: kept })
    const w = await page(null)
    await pick(w, 3)
    expect(new Set(ids(w)).size).toBe(3)
    await type(w, 2, '54.00')
    expect(edits[0].body.edit.index).toBe(2)
    await release()
    expect(prices(w).slice(0, 2)).toEqual(['48.00', '48.00'])
    expect(prices(w)[2]).toBe('54.00')
    w.unmount()
  })
  it('legs that arrive sharing an id are told apart', async () => {
    const w = await page([leg(1), leg(2, { id: 'l1' })])
    expect(new Set(ids(w)).size).toBe(2)
    await type(w, 1, '49.00')
    expect(edits[0].body.edit.index).toBe(1)
    w.unmount()
  })
  it('a price waiting for a leg that has moved to another contract is not applied to the new one', async () => {
    const w = await page()
    await w.findAll('[data-testid="strike-plus"]')[0].trigger('click')
    await type(w, 0, '52.00')
    const [step] = edits.splice(0, 1)
    const res = reply(step)
    res.data.legs[0] = { ...res.data.legs[0], instrument_id: 'NSE_FO:9', contract_id: 9, strike: '23900.00', planned_entry: '30.00' }
    step.resolve(res)
    await flushPromises()
    expect(edits).toHaveLength(0)
    expect(boxes(w)[0]).toBe('30.00')
    expect(w.text()).toContain('was not applied')
    w.unmount()
  })
})

describe('issue 953: a save or an order already on its way', () => {
  const stored = async (extra = {}) => {
    const w = await page()
    state(w).openSaved([leg(1, extra), leg(2)], 9, 1, 'Iron')
    await flushPromises()
    return w
  }
  const changed = async (w) => {
    await type(w, 0, '52.00')
    await release()
  }
  it.each([['landed', true], ['still waiting', false]])('a price typed during Save (edit %s): the late reply does not call the screen saved', async (_n, land) => {
    const put = held()
    answers['PUT /strategies/9'] = put.answer
    const w = await stored()
    await changed(w)
    await t(w, 'save-draft').trigger('click')
    await flushPromises()
    await type(w, 0, '54.00')
    if (land) await release()
    put.resolve({ data: { id: 9, revision: 2, name: 'Iron' } })
    await flushPromises()
    expect(t(w, 'save-status').text()).toBe('')
    expect(t(w, 'save-undo-toast').exists()).toBe(false)
    if (!land) await release()
    expect(state(w).savedId).toBe(null)
    expect(state(w).openStrategy.revision).toBe(2)
    expect(off(w, 'save-draft')).toBe(false)
    w.unmount()
  })
  it('a price typed during a first save: the strategy is held but not called saved', async () => {
    const post = held()
    answers['POST /strategies'] = post.answer
    const w = await page()
    await t(w, 'save-draft').trigger('click')
    await t(w, 'name-form').trigger('submit')
    await type(w, 0, '54.00')
    await release()
    post.resolve({ data: { id: 70, revision: 1, name: 'Iron' } })
    await flushPromises()
    expect(state(w).savedId).toBe(null)
    expect(state(w).openStrategy.id).toBe(70)
    expect(prices(w)[0]).toBe('54.00')
    w.unmount()
  })
  it('a price typed during Save As stays on screen, unsaved', async () => {
    const post = held()
    answers['POST /strategies'] = post.answer
    answers['GET /paper/strategies/71'] = () => Promise.reject({ status: 404 })
    const w = await stored()
    await t(w, 'save-as').trigger('click')
    await t(w, 'name-form').trigger('submit')
    await type(w, 0, '54.00')
    await release()
    post.resolve({ data: { id: 71, revision: 1, name: 'Iron copy' } })
    await flushPromises()
    expect(prices(w)[0]).toBe('54.00')
    expect(state(w).savedId).toBe(null)
    w.unmount()
  })
  it('text typed and not yet sent is not called saved', async () => {
    answers['PUT /strategies/9'] = { id: 9, revision: 2, name: 'Iron' }
    const w = await stored()
    await changed(w)
    await t(w, 'save-draft').trigger('click')
    await flushPromises()
    expect(t(w, 'save-status').text()).toContain('saved.')
    await box(w, 0).setValue('54.00')
    expect(t(w, 'save-status').exists() && t(w, 'save-status').text()).toBeFalsy()
    w.unmount()
  })
  const sentOrders = () => calls.filter((c) => c.method === 'POST' && c.url.startsWith('/paper/'))
  it.each(['open strategy', 'never saved'])('Add to Paper (%s): legs that change while it saves first send no order', async (kind) => {
    const save = held()
    let w
    if (kind === 'open strategy') {
      answers['GET /strategies/9'] = { position_kind: 'none' }
      answers['PUT /strategies/9'] = save.answer
      w = await stored()
      await changed(w)
    } else {
      answers['POST /strategies'] = save.answer
      w = await page()
    }
    await t(w, 'add-to-paper').trigger('click')
    if (kind !== 'open strategy') await t(w, 'name-form').trigger('submit')
    await flushPromises()
    if (t(w, 'paper-not-live-ack').exists()) await t(w, 'paper-not-live-ack').setValue(true)
    await t(w, 'paper-confirm-button').trigger('click')
    await flushPromises()
    expect(calls.filter((c) => (c.method === 'PUT' && !c.url.startsWith('/builder/')) || (c.method === 'POST' && c.url === '/strategies'))).toHaveLength(1)
    state(w).editLeg({ control: 'price', index: 0, price: '54.00' })
    await flushPromises()
    await release()
    save.resolve({ data: { id: kind === 'open strategy' ? 9 : 70, revision: 2, name: 'Iron' } })
    await flushPromises()
    expect(sentOrders()).toEqual([])
    expect(w.findAll('[data-testid="paper-price"]')[0].element.value).toBe('54.00')
    expect(state(w).savedId).toBe(null)
    w.unmount()
  })
})

describe('issue 953: the multiplier box shows what the legs hold', () => {
  const sel = (w) => t(w, 'multiplier').element
  const shownValue = (w) => sel(w).options[sel(w).selectedIndex]?.textContent.trim() ?? ''
  const choose = async (w, n) => {
    sel(w).selectedIndex = n - 1
    await t(w, 'multiplier').trigger('change')
    await flushPromises()
  }
  const open = async () => {
    answers['GET /settings'] = SETTINGS
    return page()
  }
  it('a refused edit leaves it at what the legs hold; a landed one moves it; another strategy resets it', async () => {
    const w = await open()
    await choose(w, 3)
    expect(shownValue(w)).toBe('1')
    await refuse()
    expect(shownValue(w)).toBe('1')
    await choose(w, 3)
    await release()
    expect(state(w).legs.map((l) => l.lots)).toEqual([3, 3])
    expect(shownValue(w)).toBe('3')
    state(w).openSaved([leg(7), leg(8)], 9, 1, 'Other')
    await flushPromises()
    expect(shownValue(w)).toBe('1')
    w.unmount()
  })
})

describe('issue 953: a leg waiting for its entry is released', () => {
  it('stepped to another contract whose reply has no price: not capturing, buttons come back, no price invented', async () => {
    const w = await page([leg(1), leg(2, { planned_entry: null, captured_at: null, capturing: true })])
    await w.findAll('[data-testid="strike-plus"]')[1].trigger('click')
    const [step] = edits.splice(0, 1)
    const res = reply(step)
    res.data.legs[1] = { ...res.data.legs[1], instrument_id: 'NSE_FO:9', contract_id: 9, planned_entry: null, captured_at: null, price_source: 'none' }
    step.resolve(res)
    await flushPromises()
    expect(state(w).legs[1].capturing).toBeUndefined()
    expect(state(w).legs[1].planned_entry).toBe(null)
    expect(off(w, 'save-draft')).toBe(false)
    w.unmount()
  })
  it('brought back by Undo after its reply had nowhere to go: not capturing', async () => {
    answers['GET /settings'] = SETTINGS
    const w = await page([leg(1), leg(2, { planned_entry: null, captured_at: null, capturing: true })])
    await state(w).clearAll()
    await flushPromises()
    state(w).undoClear()
    await flushPromises()
    expect(state(w).legs.some((l) => l.capturing)).toBe(false)
    w.unmount()
  })
})
