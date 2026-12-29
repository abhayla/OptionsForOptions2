// Issue 990 items 3, 4, 11: a chart or target figure is kept or restored only if it was made for the legs, view, range
// and Add Booked P&L switch now on screen. Replies are the real backend fixtures (outcome-target*.json), cut to the legs
// the request named; the page computes nothing (ADR-008). The picked target itself is never dropped.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import plain from './fixtures/outcome-target-plain.json'
import mid from './fixtures/outcome-target.json'
import BOOK from '../../tests/fixtures/paper/strategy-63-roll.json'
import booked from './fixtures/outcome-target-booked-on.json'

const calls = []
let answers = {}
let outcome
let legEdit
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ url, body })
    if (url === '/strategies/outcome') return outcome(body)
    if (url === '/strategies/leg-edit') return legEdit(body)
    const a = answers[`${method} ${url}`]
    return a === undefined ? Promise.reject(new Error(`unmocked ${method} ${url}`)) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (url) => respond('GET', url), post: (url, body) => respond('POST', url, body) } }
})
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import ChartCard from '@/components/strategy/ChartCard.vue'
import LegList from '@/components/strategy/LegList.vue'
import LegPicker from '@/components/strategy/LegPicker.vue'
import ScenarioControls from '@/components/strategy/ScenarioControls.vue'

let sockets = []
class FakeSocket {
  constructor() { this.readyState = 0; this.sent = []; sockets.push(this) }
  send(m) { this.sent.push(JSON.parse(m)) }
  close() { this.readyState = 3 }
}

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const DRAFT = { underlying: 'NIFTY', legs: mid.legs.map((l) => ({ instrument_id: l.instrument_id, action: l.action, lots: l.lots, planned_entry: l.planned_entry, captured_at: l.captured_at })) }
const asked = (body) => 'target_level' in body || 'target_at' in body
// the server's answer for the legs and choice asked: with figures when a target was asked
const answerFor = (body, source = asked(body) ? mid : plain) => ({
  ...source,
  legs: body.legs.map((l) => ({ ...source.legs.find((s) => s.instrument_id === l.instrument_id), ...l })),
  scenario: { ...source.scenario, view: body.view ?? 'at_expiry', customised: !!body.range_start, start: body.range_start ?? source.scenario.start, end: body.range_end ?? source.scenario.end },
})
const ok = (body) => Promise.resolve({ data: answerFor(body) })
const fail = () => Promise.reject(new Error('boom'))
const twoPlaces = (v) => (typeof v === 'string' && /^\d+(\.\d)?$/.test(v) ? `${v.split('.')[0]}.${(v.split('.')[1] ?? '').padEnd(2, '0')}` : v)
const deferred = () => {
  let resolve
  const promise = new Promise((r) => (resolve = r))
  return { promise, resolve }
}
// a leg-edit reply: the legs sent with the tick changed, each with the server's contract id and lot size. Its outcome is never
// drawn (ADR-356): the page asks the outcome route again
const editReply = (req, outcomeOf) => {
  const { index, included } = req.edit
  const legs = req.legs.map((l, i) => ({ ...l, planned_entry: twoPlaces(l.planned_entry), contract_id: Number(l.instrument_id.split(':')[1]), lot_size: 65, included: index === undefined || index === i ? included : l.included }))
  const inUse = legs.filter((l) => l.included)
  return Promise.resolve({ data: { legs, shape_name: null, outcome: inUse.length ? outcomeOf({ legs: inUse }) : null } })
}
const noFigures = (body) => answerFor(body, plain)

beforeEach(() => {
  calls.length = 0
  sockets = []
  answers = {}
  outcome = ok
  legEdit = (req) => editReply(req, noFigures)
  vi.stubGlobal('WebSocket', FakeSocket)
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
})
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

async function settle() {
  await vi.advanceTimersByTimeAsync(250)
  await flushPromises()
}
async function open(query) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
  await router.push({ path: '/strategy/builder', query })
  await router.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  return w
}
const openPlan = () => open({ draft: JSON.stringify(DRAFT) })
function openPaper() {
  const contracts = BOOK.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
    instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
  answers = { 'GET /paper/strategies/63': BOOK, 'GET /strategies': { strategies: [] }, 'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts } }
  // the book's legs are answered as asked, with the fixture's chart and figures
  outcome = (body) => Promise.resolve({ data: { ...(asked(body) ? booked : plain), legs: body.legs, scenario: undefined } })
  return open({ strategy: '63' })
}
async function pick(w, level = '23100') {
  await t(w, 'target-level-slider').setValue(level)
  await settle()
}
async function edit(w, e) {
  w.findComponent(LegList).vm.$emit('edit', e)
  await settle()
}
async function choose(w, change) {
  w.findComponent(ScenarioControls).vm.$emit('update:choice', { view: 'at_expiry', rangeStart: '', rangeEnd: '', ...change })
  await settle()
}
const lastAsked = () => calls.filter((c) => c.url === '/strategies/outcome').at(-1).body
const noChart = (w) => {
  expect(t(w, 'numbers').exists()).toBe(false)
  expect(w.findComponent(ChartCard).exists()).toBe(false)
  expect(t(w, 'target-pnl').exists()).toBe(false)
}
const noOldTarget = (w) => {
  expect(t(w, 'target-pnl').exists()).toBe(false)
  expect(t(w, 'target-stale').exists()).toBe(false)
  expect(w.findComponent(ChartCard).props('targetCurve')).toBeFalsy()
}

describe('item 3: a failed option change with a target picked does not leave the old chart up', () => {
  it.each([
    ['chart view', { view: 'estimated_now' }],
    ['range', { rangeStart: '22000', rangeEnd: '23000' }],
  ])('%s', async (_name, change) => {
    const w = await openPlan()
    await pick(w)
    expect(t(w, 'target-pnl').text()).toBe(mid.target.pnl.display)
    outcome = fail
    await choose(w, change)
    noChart(w)
    outcome = ok
    await choose(w, change)
    expect(lastAsked().target_level).toBe('23100') // the pick is kept
    expect(t(w, 'target-pnl').text()).toBe(mid.target.pnl.display)
  })

  it('Add Booked P&L on a paper trade', async () => {
    const w = await openPaper()
    await pick(w, '22300')
    expect(t(w, 'target-pnl').exists()).toBe(true)
    outcome = fail
    await t(w, 'add-booked-switch').setValue(false)
    await settle()
    expect(lastAsked().include_booked).toBe(false)
    noChart(w)
    expect(lastAsked().target_level).toBe('22300')
  })

  it('a push for the old switch, landing before the new request leaves, is not taken for the new one', async () => {
    const w = await openPaper()
    await pick(w, '22300')
    const socket = sockets.at(-1)
    const follow = socket.sent.at(-1) ?? null
    socket.readyState = 1
    socket.onopen()
    const followed = follow ?? socket.sent.at(-1)
    outcome = fail
    await t(w, 'add-booked-switch').setValue(false) // the request leaves 250 ms later
    socket.onmessage({ data: JSON.stringify({ ...booked, legs: followed.legs, scenario: undefined, seq: followed.seq }) })
    await settle()
    noChart(w)
  })

  it('the same inputs still keep the last figures, marked stale (only the pick moved)', async () => {
    const w = await openPlan()
    await pick(w)
    outcome = fail
    await pick(w, '23150')
    expect(t(w, 'target-pnl').text()).toBe(mid.target.pnl.display)
    expect(t(w, 'target-block').attributes('data-stale')).toBe('true')
  })
})

describe('item 4: untick all legs, tick one: the earlier legs\' target curve is gone', () => {
  it('clears the figures and the curve, keeps the pick', async () => {
    const w = await openPlan()
    await pick(w)
    expect(w.findComponent(ChartCard).props('targetCurve')).toBeTruthy()
    outcome = (body) => Promise.resolve({ data: noFigures(body) })
    await edit(w, { control: 'include', included: false })
    await edit(w, { control: 'include', index: 0, included: true })
    noOldTarget(w)
    expect(t(w, 'target-level-box').element.value).toBe('23100')
  })
})

describe('item 11: a second leg edit does not keep the earlier legs\' target figures', () => {
  // the first edit's figures arrive for its own legs (a pick after it), then the second edit changes the legs again
  async function afterFirstEdit(w) {
    await pick(w)
    await edit(w, { control: 'include', index: 0, included: false })
    await pick(w, '23150')
    expect(t(w, 'target-pnl').exists()).toBe(true)
  }
  it.each([['plan', openPlan], ['paper trade', openPaper]])('%s: a reply without target figures', async (_name, openIt) => {
    const w = await openIt()
    await afterFirstEdit(w)
    outcome = (body) => Promise.resolve({ data: { ...noFigures(body), scenario: undefined } })
    await edit(w, { control: 'include', index: 1, included: false })
    noOldTarget(w)
    expect(t(w, 'target-level-box').element.value).toBe('23150')
  })

  it.each([['plan', openPlan], ['paper trade', openPaper]])('%s: a failed request', async (_name, openIt) => {
    const w = await openIt()
    await afterFirstEdit(w)
    legEdit = (req) => editReply(req, () => ({ ...plain, legs: [], scenario: undefined })) // not drawable: the page asks again
    outcome = fail
    await edit(w, { control: 'include', index: 1, included: false })
    noChart(w)
    outcome = ok
    await choose(w, { view: 'estimated_now' })
    expect(lastAsked().target_level).toBe('23150') // the pick is kept
  })
})

const refuse = () => Promise.reject(Object.assign(new Error('422'), { parts: { what_happened: 'Refused.', what_it_means: '', what_to_do: '' } }))
const back = async (w) => {
  await t(w, 'back-to-last-chart').trigger('click')
  await settle()
}

describe('the server re-spelling a price is the same leg', () => {
  it('a leg-edit read reply that says 35.80 for 35.8 keeps the chart on a failed target request', async () => {
    const w = await openPlan() // a draft link is respelled on opening, so the one-decimal price comes from the picker
    const read = deferred()
    legEdit = (req) => read.promise.then(() => editReply(req, noFigures))
    const held = w.findComponent(LegList).props('legs')
    w.findComponent(LegPicker).vm.$emit('update:legs', held.map((l, i) => (i ? l : { ...l, planned_entry: '35.8' })))
    await settle()
    expect(lastAsked().legs[0].planned_entry).toBe('35.8')
    await pick(w)
    read.resolve()
    await settle()
    outcome = fail
    await pick(w, '23150')
    expect(lastAsked().legs[0].planned_entry).toBe('35.80')
    expect(t(w, 'numbers').exists()).toBe(true)
    expect(t(w, 'target-block').attributes('data-stale')).toBe('true')
  })
})

describe('a refused choice with a target picked has a way back without a reload', () => {
  it.each([
    ['zoom / range', (w) => choose(w, { rangeStart: '22000', rangeEnd: '23000' }), 'range_start'],
    ['payoff step', (w) => choose(w, { payoffStep: '100' }), 'payoff_step'],
  ])('%s', async (_name, change, field) => {
    const w = await openPlan()
    await pick(w)
    outcome = refuse
    await change(w)
    expect(lastAsked()).toHaveProperty(field)
    noChart(w)
    outcome = ok
    await back(w)
    expect(lastAsked()).not.toHaveProperty(field)
    expect(lastAsked().target_level).toBe('23100')
    expect(t(w, 'target-pnl').text()).toBe(mid.target.pnl.display)
    expect(t(w, 'back-to-last-chart').exists()).toBe(false)
  })

  it('Add Booked P&L switched off stays off: going back asks for the chart with it out', async () => {
    const w = await openPaper()
    await pick(w, '22300')
    outcome = refuse
    await t(w, 'add-booked-switch').setValue(false)
    await settle()
    noChart(w)
    outcome = (body) => Promise.resolve({ data: { ...booked, legs: body.legs, scenario: undefined } })
    await back(w)
    expect(lastAsked().include_booked).toBe(false)
    expect(t(w, 'add-booked-switch').element.checked).toBe(false)
    expect(t(w, 'target-pnl').exists()).toBe(true)
  })

  it('Add Booked P&L switched on for a request that fails: going back puts it off again, as the last chart had it', async () => {
    const w = await openPaper()
    await pick(w, '22300')
    await t(w, 'add-booked-switch').setValue(false)
    await settle()
    outcome = refuse
    await t(w, 'add-booked-switch').setValue(true)
    await settle()
    noChart(w)
    outcome = (body) => Promise.resolve({ data: { ...plain, legs: body.legs, scenario: undefined } })
    await back(w)
    expect(lastAsked().include_booked).toBe(false)
    expect(t(w, 'add-booked-switch').element.checked).toBe(false)
  })

  it('is not offered once the legs have changed', async () => {
    const w = await openPlan()
    await pick(w)
    legEdit = (req) => editReply(req, () => ({ ...plain, legs: [], scenario: undefined }))
    outcome = refuse
    await edit(w, { control: 'include', index: 1, included: false })
    noChart(w)
    expect(t(w, 'back-to-last-chart').exists()).toBe(false)
  })
})

describe('a chart belongs to the request that asked for it', () => {
  it('a reply asked with the old switch, landing after the toggle, is not taken for the new one', async () => {
    const w = await openPaper()
    await pick(w, '22300')
    const answer = outcome
    const old = deferred()
    let oldBody
    outcome = (body) => { oldBody = body; return old.promise }
    await pick(w, '22350')
    outcome = fail
    await t(w, 'add-booked-switch').setValue(false) // the new request leaves 250 ms later
    old.resolve(await answer(oldBody))
    await settle()
    expect(lastAsked().include_booked).toBe(false)
    noChart(w)
  })

  it('figures replaced by a reply for another view are not left marked stale', async () => {
    const w = await openPlan()
    await pick(w)
    outcome = fail
    await pick(w, '23150')
    expect(w.findComponent(ChartCard).props('targetStale')).toBe(true)
    outcome = (body) => Promise.resolve({ data: noFigures(body) })
    await choose(w, { view: 'estimated_now' })
    expect(w.findComponent(ChartCard).props('targetStale')).toBe(false)
  })
})

// Merged with ADR-356: an edited paper trade sends Add Booked P&L as off while the switch itself stays on
describe('an edited paper trade with a target picked and Add Booked P&L on', () => {
  async function openEdited() {
    const w = await openPaper()
    await pick(w, '22300')
    await edit(w, { control: 'include', index: 0, included: false })
    expect(lastAsked().include_booked).toBe(false)
    expect(t(w, 'add-booked-switch').element.checked).toBe(true)
    expect(t(w, 'target-pnl').exists()).toBe(true)
    return w
  }

  it('a failed range change drops the chart; going back asks for it again, booked out, the switch still on', async () => {
    const w = await openEdited()
    const answer = outcome
    outcome = refuse
    await choose(w, { rangeStart: '22000', rangeEnd: '23000' })
    noChart(w)
    outcome = answer
    await back(w)
    expect(lastAsked()).not.toHaveProperty('range_start')
    expect(lastAsked().include_booked).toBe(false)
    expect(lastAsked().target_level).toBe('22300')
    expect(t(w, 'add-booked-switch').element.checked).toBe(true)
    expect(t(w, 'target-pnl').exists()).toBe(true)
  })

  it('a failed target request keeps the figures of these legs, marked stale', async () => {
    const w = await openEdited()
    outcome = fail
    await pick(w, '22350')
    expect(t(w, 'target-block').attributes('data-stale')).toBe('true')
  })

  it('the switch sends nothing different, so a failed request after toggling it keeps the chart', async () => {
    const w = await openEdited()
    outcome = fail
    await t(w, 'add-booked-switch').setValue(false)
    await settle()
    expect(t(w, 'numbers').exists()).toBe(true)
    expect(t(w, 'target-block').attributes('data-stale')).toBe('true')
  })

  it('switch off, that request fails, a range is refused: going back keeps the switch off', async () => {
    const w = await openEdited()
    const answer = outcome
    outcome = fail
    await t(w, 'add-booked-switch').setValue(false)
    await settle()
    outcome = refuse
    await choose(w, { rangeStart: '22000', rangeEnd: '23000' })
    noChart(w)
    outcome = answer
    await back(w)
    expect(lastAsked()).not.toHaveProperty('range_start')
    expect(t(w, 'add-booked-switch').element.checked).toBe(false)
  })

  it('a failed request after another leg change shows nothing of the earlier legs and offers no way back', async () => {
    const w = await openEdited()
    outcome = fail
    await edit(w, { control: 'include', index: 1, included: false })
    noChart(w)
    expect(t(w, 'back-to-last-chart').exists()).toBe(false)
  })
})
