// ADR-366 (proposed): while the summary figures are held, the margin, the chart card and the card under it show no older
// figure either (#964), and Net delta names its unit.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import SummaryCards from '@/components/strategy/SummaryCards.vue'
import ChartCard from '@/components/strategy/ChartCard.vue'
import LowerCard from '@/components/strategy/LowerCard.vue'
import { NET_DELTA_LABEL, replyRows } from '@/lib/adjustDrawer'
import { UPDATING_NUMBERS_TEXT } from '@/lib/sharedStateText'

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const shown = (w, id) => t(w, id).exists() && t(w, id).element.closest('[style*="display: none"]') === null

const SD = { available: true, rows: [{ sd: 1, label: '1 SD', move_display: '321', lower_display: '22,679', upper_display: '23,321' }] }

describe('held figures outside the tiles', () => {
  it('the margin block says the held words, never the older figures', () => {
    const slots = { margin: '<p data-testid="margin-slot">Margin needed 1,23,456</p>' }
    const held = mount(SummaryCards, { props: { holding: true }, slots })
    expect(held.text()).not.toContain('1,23,456')
    expect(t(held, 'margin-held').text()).toBe(UPDATING_NUMBERS_TEXT)
    const free = mount(SummaryCards, { props: { holding: false }, slots })
    expect(free.text()).toContain('1,23,456')
    expect(t(free, 'margin-held').exists()).toBe(false)
  })

  it('the chart card hides its curves and tables behind the held words', async () => {
    const w = mount(ChartCard, { props: { points: [], holding: true }, global: { stubs: { PayoffChart: true, StrategyPriceChart: true, StrategyTable: true } } })
    for (const id of ['payoff', 'pnl', 'greeks']) expect(t(w, `held-${id}`).text()).toBe(UPDATING_NUMBERS_TEXT)
    for (const id of ['payoff-graph', 'payoff-table', 'compact-view', 'full-view']) expect(shown(w, id)).toBe(false)
    await w.setProps({ holding: false })
    expect(t(w, 'held-payoff').exists()).toBe(false)
    expect(shown(w, 'payoff-graph')).toBe(true)
  })

  it('the card under the chart holds its Greeks and Standard Deviation figures', async () => {
    const w = mount(LowerCard, { props: { sd: SD, holding: true } })
    expect(w.text()).toContain(UPDATING_NUMBERS_TEXT)
    expect(w.text()).not.toContain('23,321')
    await w.setProps({ holding: false })
    expect(w.text()).toContain('23,321')
  })
})

describe('Net delta names its unit', () => {
  it('current position rows', () => {
    expect(NET_DELTA_LABEL).toBe('Net delta (Rs per index point, whole position)')
    expect(replyRows({}).find((r) => r.id === 'delta').label).toBe(NET_DELTA_LABEL)
  })
})
