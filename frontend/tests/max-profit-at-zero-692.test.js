// #692 item 1: a "max profit" that is only the value with the index at 0 is labelled (the Compare screen's own words) on the
// builder summary and on the paper list, not shown as an ordinary maximum.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import SummaryCards from '@/components/strategy/SummaryCards.vue'
import { readPaperStrategy } from '@/lib/paperList'
import { maxProfitLabel } from '@/lib/adjustCompare'

const pill = (props) => mount(SummaryCards, { props: { maxProfit: '+14,68,100', ...props } }).get('[data-testid="max-profit-label"]').text()

describe('max profit at index 0', () => {
  it('builder summary says the condition only when the server flags it', () => {
    expect(pill({ maxProfitAtZero: true })).toBe('Max Profit (if the index falls to 0)')
    expect(pill({})).toBe('Max Profit')
  })
  it('the paper list reads the flag (absent = not flagged)', () => {
    expect(readPaperStrategy({ strategy_id: 1, state: 'LIVE', positions: [], open_count: 0, position_count: 0, max_profit_at_zero: true }).maxProfitAtZero).toBe(true)
    expect(readPaperStrategy({ strategy_id: 1, state: 'LIVE', positions: [], open_count: 0, position_count: 0 }).maxProfitAtZero).toBe(false)
  })
  it('one label rule', () => {
    expect(maxProfitLabel('Max Profit exited now', true)).toBe('Max Profit exited now (if the index falls to 0)')
    expect(maxProfitLabel('Max profit', false)).toBe('Max profit')
  })
})
