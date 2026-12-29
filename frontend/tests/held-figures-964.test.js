// Issue #964: while the summary figures are held, no figure from the same source still shows.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import SummaryCards from '@/components/strategy/SummaryCards.vue'
import { UPDATING_NUMBERS_TEXT } from '@/lib/sharedStateText'

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const LEFT = {
  profit: { label: '(after charges)', text: '+7,152', breakdown: null }, loss: { label: '(after charges)', text: '-5,848', breakdown: null },
  recover: 'includes Rs 1,111 needed to recover the current loss', reason: null,
  extremes: { text: 'Charges of Rs 222 are inside these figures', after: true },
  expiryPair: { held: { maxProfit: '+8,001', profitLeft: '+8,002' }, exited: { maxProfit: '+8,003', profitLeft: '+8,004' } },
}
const PROPS = {
  left: LEFT, maxProfit: '+9,000', maxLoss: '-6,000', breakevens: ['22,688 (-0.1%)'], breakevensExact: ['22688.5'],
  rewardRisk: '1.50', riskReward: '0.67', timeValue: '3,333', timeValueExact: '3333.3', intrinsicValue: '4,444', intrinsicValueExact: '4444.4',
  timeValueBasis: 'at live prices, as of 10:15:00', valueReason: 'a value reason',
  fundsShare: { max_profit_text: '12.3%', max_loss_text: '4.5%', margin_needed: '100000', read_at: '2026-10-16T10:15:00+05:30' },
}
const cards = (holding) => mount(SummaryCards, { props: { ...PROPS, holding }, slots: { pop: '<p data-testid="pop-slot">POP 61%</p>' } })
const FIGURES = ['22,688', '+8,001', '+8,002', '+8,003', '+8,004', '1,111', '222', '3,333', '4,444', '12.3%', '4.5%', '1.50', '10:15:00', 'POP 61%']

describe('#964: held figures', () => {
  it('not held: every figure shows', () => {
    const w = cards(false)
    for (const figure of FIGURES) expect(w.text()).toContain(figure)
  })
  it('held: breakevens, expiry pair, time and intrinsic value say the held words', () => {
    const w = cards(true)
    for (const id of ['breakevens', 'expiry-pair-held-max', 'expiry-pair-held-left', 'expiry-pair-exited-max', 'expiry-pair-exited-left', 'time-value', 'intrinsic-value', 'reward-risk'])
      expect(t(w, id).text()).toBe(UPDATING_NUMBERS_TEXT)
  })
  it('held: no old figure is left anywhere in the card', () => {
    const w = cards(true)
    for (const figure of FIGURES) expect(w.text()).not.toContain(figure)
    for (const id of ['max-profit-percent', 'max-loss-percent', 'profit-left-recover', 'extremes-charges-text', 'value-reason']) expect(t(w, id).exists()).toBe(false)
  })
  it('held: the "?" lines of time and intrinsic value carry no exact value', () => {
    const w = cards(true)
    for (const hint of w.findAllComponents({ name: 'FigureHint' })) expect(JSON.stringify(hint.props('lines') ?? [])).not.toMatch(/3333|4444|22688/)
  })
})
