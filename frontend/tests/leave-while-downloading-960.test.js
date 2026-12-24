// Issue 960 (independent check F1): every page is downloaded on first use; the leave guard ran BEFORE the download, so a
// change made while the code was on its way was lost. Harness as tests/leg-edit-leftovers-960.test.js, with a slow page.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { h } from 'vue'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { useBuilderHold } from '@/stores/builderHold'
import REAL0 from './fixtures/paper-book-63.json'
import OUTCOME from './fixtures/outcome-condor.json'
import { withClosed } from './_closedRows'

const BOOK = withClosed(REAL0)
const calls = []
let download
const hold = () => { let arrive; let fail; const wait = new Promise((ok, no) => { arrive = ok; fail = no }); return { wait, arrive: async () => { arrive(); await flushPromises() }, fail } }
const edits = []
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
const all = (w, id) => w.findAll(`[data-testid="${id}"]`)
const leg = (n, extra = {}) => ({ id: `l${n}`, underlying: 'NIFTY', instrument_id: `NSE_FO:${n}`, contract_id: n, lot_size: 65,
  action: 'SELL', lots: 1, planned_entry: '48.00', captured_at: '2026-11-23T05:00:00Z', expiry: '2026-11-25', instrument_type: 'PE', strike: `23${n}00.00`, ...extra })

/** The server's answer to a held request: its own legs with the edit applied; `change` alters one leg (a moved contract). */
function reply(held, change = {}) {
  const { legs, edit, seq } = held.body
  const out = legs.map((l, i) => {
    const n = Number(l.instrument_id.split(':')[1])
    const lots = edit.control === 'multiplier' ? l.base_lots * edit.multiplier : l.lots
    return { instrument_id: l.instrument_id, contract_id: n, lot_size: 65, action: l.action, lots, base_lots: l.base_lots, quantity: lots * 65,
      planned_entry: l.planned_entry, captured_at: l.captured_at, included: edit.control === 'include' && (edit.index ?? i) === i ? edit.included : l.included,
      price_source: l.typed ? 'typed' : 'captured', hedge: false, instrument: 'PE', strike: `23${n}00.00`, expiry: '2026-11-25', ...change[i] }
  })
  return { data: { seq, legs: out, outcome: null, shape_name: null } }
}
async function release(change) {
  const [held] = edits.splice(0, 1)
  held.resolve(reply(held, change))
  await flushPromises()
}
const REFUSED = 'That move is refused for a test reason.'
async function refuse() {
  const [held] = edits.splice(0, 1)
  held.reject({ status: 422, parts: { what_happened: REFUSED } })
  await flushPromises()
}
const MOVED = { instrument_id: 'NSE_FO:9', contract_id: 9, strike: '23900.00', planned_entry: '30.00' }

beforeEach(() => {
  calls.length = 0
  edits.length = 0
  useBuilderHold().clear()
  answers = {
    'GET /strategies': { strategies: [] },
    'GET /market/exit-state': { closed: false, sentence: null, next_open_at: null },
    'POST /strategies': { id: 70, revision: 1, name: 'Iron' },
    'POST /strategies/outcome': () => new Promise(() => {}),
  }
})

const state = (w) => w.findComponent(StrategyBuilderPage).vm.$.setupState
async function app(query = {}, legs = [leg(1), leg(2)], from = null) {
  const Blank = { render: () => h('div') }
  download = hold()
  const Slow = () => download.wait.then(() => Blank) // the next page's code, still downloading until the test lets it arrive
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/strategy/builder', name: 'strategies-strategy-builder', component: StrategyBuilderPage },
    { path: '/market/option-chain', name: 'market-option-chain', component: Slow },
    { path: '/home', name: 'home', component: Slow },
  ] })
  if (from) await router.push(from)
  await router.push({ path: '/strategy/builder', query })
  await router.isReady()
  const w = mount({ render: () => h(RouterView) }, { global: { plugins: [router], stubs: { PayoffChart: true } }, attachTo: document.body })
  await flushPromises()
  if (legs) state(w).setLegs(legs)
  await flushPromises()
  return { w, router }
}
const plus = async (w, i = 0) => { await all(w, 'strike-plus')[i].trigger('click'); await flushPromises() }

const question = (w) => (t(w, 'leave-question').exists() ? t(w, 'leave-question').text() : null)
const BUILDER = 'strategies-strategy-builder'
const held = () => useBuilderHold().held?.legs.map((l) => l.instrument_id) ?? null
const go = async (router, to) => { void router.push(to).catch(() => {}); await flushPromises() }
async function savedApp() {
  const made = await app()
  await t(made.w, 'save-draft').trigger('click')
  await t(made.w, 'name-form').trigger('submit')
  await flushPromises()
  expect(state(made.w).savedId).toBe(70)
  return made
}

describe("a change made while the next page's code is still downloading counts as made before the click", () => {
  it('a strike step answered during the download is on the held legs of the chain trip', async () => {
    const { w, router } = await app()
    await go(router, '/market/option-chain')
    await plus(w)
    await release({ 0: MOVED })
    await download.arrive()
    expect(router.currentRoute.value.name).toBe('market-option-chain')
    expect(held()).toEqual(['NSE_FO:9', 'NSE_FO:2'])
    w.unmount()
  })
  it('a strike step still waiting when the code arrives is waited for', async () => {
    const { w, router } = await app()
    await go(router, '/market/option-chain')
    await plus(w)
    await download.arrive()
    expect(router.currentRoute.value.name).toBe(BUILDER)
    await release({ 0: MOVED })
    expect(held()).toEqual(['NSE_FO:9', 'NSE_FO:2'])
    w.unmount()
  })
  it('a leg removed during the download stays removed on the chain trip', async () => {
    const { w, router } = await app()
    await go(router, '/market/option-chain')
    await state(w).removeLeg(0)
    await flushPromises()
    await download.arrive()
    expect(held()).toEqual(['NSE_FO:2'])
    w.unmount()
  })
  it('a saved strategy changed during the download is asked about (ADR-329 (2)); unchanged, it is not', async () => {
    const { w, router } = await savedApp()
    await go(router, '/home')
    expect(question(w)).toBe(null)
    await plus(w)
    await release({ 0: MOVED })
    await download.arrive()
    expect([router.currentRoute.value.name, question(w)]).toEqual([BUILDER, 'Leave the builder? The 2 unsaved legs will be lost.'])
    w.unmount()
  })
  for (const earlier of [false, true]) {
    it(`an edit refused during the download keeps the builder, with its sentence${earlier ? ', over an older refusal' : ''}; the next click leaves`, async () => {
      const { w, router } = await app()
      if (earlier) {
        await plus(w)
        await refuse()
      }
      await go(router, '/market/option-chain')
      await plus(w)
      await refuse()
      await download.arrive()
      expect(router.currentRoute.value.name).toBe(BUILDER)
      expect(t(w, 'edit-error').text()).toContain(REFUSED)
      await router.push('/market/option-chain')
      expect(router.currentRoute.value.name).toBe('market-option-chain')
      w.unmount()
    })
  }
  it('a refusal from before the click does not stop the click', async () => {
    const { w, router } = await app()
    await plus(w)
    await refuse()
    await go(router, '/market/option-chain')
    await download.arrive()
    expect(router.currentRoute.value.name).toBe('market-option-chain')
    w.unmount()
  })
  it('a newer click during the download wins', async () => {
    const { w, router } = await app()
    await go(router, '/market/option-chain')
    await go(router, '/strategy/builder?x=1')
    await download.arrive()
    expect(router.currentRoute.value.name).toBe(BUILDER)
    expect(held()).toBe(null)
    w.unmount()
  })
  it('the page writing its own address (a Save reply) during the download does not lose the click', async () => {
    const { w, router } = await app()
    await t(w, 'save-draft').trigger('click')
    await go(router, '/market/option-chain')
    await t(w, 'name-form').trigger('submit')
    await flushPromises()
    await download.arrive()
    expect(router.currentRoute.value.name).toBe('market-option-chain')
    w.unmount()
  })
})
