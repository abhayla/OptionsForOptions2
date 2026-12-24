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
// a leg-edit reply: the legs sent with the tick changed; its outcome has no target figures (the route gets no pick)
const editReply = (req, outcomeOf) => {
  const { index, included } = req.edit
  const legs = req.legs.map((l, i) => ({ ...l, included: index === undefined || index === i ? included : l.included }))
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
    legEdit = (req) => editReply(req, (body) => ({ ...noFigures(body), scenario: undefined }))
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
