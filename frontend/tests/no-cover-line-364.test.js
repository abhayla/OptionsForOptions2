// ADR-364 (5) (proposed): the server's count of sold units with no cover shows beside every Max Loss and on the plan sheet, exactly as
// sent; nothing shows when the reply has none. The browser counts nothing.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import REAL from './fixtures/paper-strategies.json'

let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const get = (url) => (answers[url] ? Promise.resolve({ data: answers[url] }) : Promise.reject({ message: 'no answer', parts: null, status: null }))
  return { ...actual, default: { get, post: get, put: get, delete: get } }
})
import SummaryCards from '@/components/strategy/SummaryCards.vue'
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'
import { readPlan } from '@/lib/adjustPlan'
import { readPaperStrategy } from '@/lib/paperList'
import AdjustPlanSheet from '@/components/strategy/AdjustPlanSheet.vue'

const LINE = '10 of the sold call units have no cover, so the loss on that side has no limit.'
const clone = (x) => JSON.parse(JSON.stringify(x))
const mounted = []
const keep = (w) => { mounted.push(w); return w }
beforeEach(() => { answers = {} })
afterEach(() => mounted.splice(0).forEach((w) => w.unmount()))

describe('the builder summary card', () => {
  const props = { maxProfit: '-', maxLoss: '-', breakevens: [] }
  const line = (extra) => keep(mount(SummaryCards, { props: { ...props, ...extra } })).find('[data-testid="no-cover-line"]')
  it('prints the sentence as sent', () => expect(line({ noCover: LINE }).text()).toBe(LINE))
  it('prints nothing without one, and nothing while the figures are held', () => {
    expect(line({}).exists()).toBe(false)
    expect(line({ noCover: LINE, holding: true }).exists()).toBe(false)
  })
})

describe('the paper card (paper and held positions, one reply)', () => {
  const list = (line) => {
    const body = clone(REAL)
    body.strategies[0].no_cover_text = line
    return body
  }
  it('reads the server text, and nothing else, as the line', () => {
    expect(readPaperStrategy(list(LINE).strategies[0]).noCover).toBe(LINE)
    expect(readPaperStrategy(list(null).strategies[0]).noCover).toBe(null)
    expect(readPaperStrategy(list(10).strategies[0]).noCover).toBe(null)
  })
  it.each(['paper', 'real'])('shows it under Max Loss on a %s position', async (kind) => {
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div/>' } }] })
    answers['/paper/strategies'] = { ...REAL, strategies: [{ ...clone(REAL.strategies.find((s) => s.open_count > 0)), position_kind: kind, position_kind_text: null,
      max_loss: null, max_loss_text: null, extremes_reason: 'multi_expiry', no_cover_text: LINE }] }
    const w = keep(mount(PaperStrategies, { global: { plugins: [router] } }))
    await flushPromises()
    const lines = w.findAll('[data-testid="paper-no-cover"]')
    expect(lines.map((x) => x.text())).toEqual([LINE])
    expect(lines[0].element.parentElement.querySelector('[data-testid="paper-max-loss"]')).not.toBe(null)
  })
})

describe('the plan sheet, where the plan is saved', () => {
  const sheet = (line) => ({ generic: false, labels: { title: 'Plan', save: 'Save' }, type_name: 'Calendar', playbooks: [{ id: 1, name: 'Calendar' }],
    prefill: { playbook_id: 1 }, plan: null, no_cover_text: line })
  it.each([[LINE, true], [null, false]])('no_cover_text %s', async (line, shown) => {
    expect(readPlan(sheet(line)).noCover).toBe(line ?? '')
    answers['/strategies/70/adjustment-plan'] = sheet(line)
    const w = keep(mount(AdjustPlanSheet, { attachTo: document.body, props: { open: true, strategyId: 70 } }))
    await flushPromises()
    expect(document.querySelector('[data-testid="plan-save"]')).not.toBe(null)
    expect(document.querySelector('[data-testid="plan-no-cover"]')?.textContent ?? null).toBe(shown ? LINE : null)
    w.unmount(); mounted.pop()
  })
})
