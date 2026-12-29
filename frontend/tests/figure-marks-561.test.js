// Issue 561 (REQ-136 AC-1): the info mark beside the target-date breakevens and the standard-deviation (expected move)
// bands, on the chart and on the table; and the Target toggle's tooltip says where those breakevens are.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { FIGURES, MODEL_PHRASE } from '@/lib/figureDefinitions'
import TargetBlock from '@/components/strategy/TargetBlock.vue'
import LowerCard from '@/components/strategy/LowerCard.vue'
import PayoffChart from '@/components/strategy/PayoffChart.vue'
import SummaryCards from '@/components/strategy/SummaryCards.vue'

const marks = (w, id) => w.findAll(`[data-testid="figure-hint"][data-figure="${id}"]`)
const SD = { available: true, reason: null, horizon_days: 7, bands: [], rows: [{ sd: 1, label: '1SD', move_display: '448.8', lower_display: '22528.5', upper_display: '23426.0' }] }

describe('issue 561: info marks', () => {
  it('beside "Breakeven at target"', () => {
    const w = mount(TargetBlock, { props: { target: { kind: 'level', breakevens_display: ['22,800'] }, pick: { level: '', dateIndex: 0 } } })
    expect(marks(w, 'breakeven_target')).toHaveLength(1)
  })
  it('beside the SD bands on the chart, only when there are bands', () => {
    expect(marks(mount(PayoffChart, { props: { sd: SD } }), 'expected_move_bands')).toHaveLength(1)
    const off = mount(PayoffChart, { props: { sd: { available: false, reason: 'No IV.', bands: [], rows: [], horizon_days: null } } })
    expect(marks(off, 'expected_move_bands')).toHaveLength(0)
  })
  it('beside the Standard Deviation table', () => {
    expect(marks(mount(LowerCard, { props: { sd: SD } }), 'expected_move_bands')).toHaveLength(1)
  })
  it('the bands definition does not name the target date: the bands run over a fixed number of days (D-B20)', () => {
    expect(FIGURES.expected_move_bands.text).not.toContain('target date')
  })
  it('the Target tooltip says where the target-date breakevens are shown', async () => {
    const w = mount(SummaryCards, { props: { maxProfit: '1', maxLoss: '1' } })
    await w.get('[data-testid="tooltip-trigger"]').trigger('click')
    const said = w.get('[data-testid="tooltip-text"]').text()
    expect(said).not.toContain('not worked out')
    expect(said).toContain('under Target, below the payoff graph')
  })
  it('the bands definition is true: 7 days or fewer to the nearest expiry, worked out from IV, not a model price', () => {
    const text = FIGURES.expected_move_bands.text
    expect(text).toContain('7 days')
    expect(text).toContain('days to the nearest expiry when fewer')
    expect(text).toContain('index level x implied volatility x the square root of (days / 365)')
    expect(text).toContain('not a Black-Scholes price')
    expect(text).not.toContain(MODEL_PHRASE)
  })
  it('the Target tooltip promises no breakeven that may not exist (no live prices, no IV, two expiries)', async () => {
    const w = mount(SummaryCards, { props: { maxProfit: '1', maxLoss: '1' } })
    await w.get('[data-testid="tooltip-trigger"]').trigger('click')
    expect(w.get('[data-testid="tooltip-text"]').text()).toContain('When target-date figures can be worked out')
  })
})
