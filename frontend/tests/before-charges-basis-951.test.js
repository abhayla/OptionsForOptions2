// Issue #951 (ADR-337 proposed; ADR-321 (3), ADR-330 (17)): every card that shows breakevens beside an after-charges Max
// Loss says which figures are before / after charges, with the plan summary's own sentence (one wording home).
import { describe, it, expect } from 'vitest'
import { planBasisText, PLAN_BASIS_AFTER_CHARGES_TEXT, PLAN_BASIS_BEFORE_CHARGES_TEXT } from '@/lib/targetBlock'

// the issue's position: BUY 75 x 23000 CE @50, SELL 75 x 23200 CE @50, charges 47.71
const SUMMARY = { max_profit: '14952.29', max_loss: '47.71', max_profit_unlimited: false, max_loss_unlimited: false, charges: '47.71', breakevens: ['23000'] }

describe('planBasisText (#951)', () => {
  it('charges priced: breakevens are named as before charges, the maximums as after', () => {
    expect(planBasisText(SUMMARY)).toBe(PLAN_BASIS_AFTER_CHARGES_TEXT)
  })
  it('charges not priced: everything is named as before charges', () => {
    expect(planBasisText({ ...SUMMARY, charges: null })).toBe(PLAN_BASIS_BEFORE_CHARGES_TEXT)
    expect(planBasisText({ ...SUMMARY, charges: undefined })).toBe(PLAN_BASIS_BEFORE_CHARGES_TEXT)
  })
  it('an unlimited side is still a figure', () => {
    expect(planBasisText({ ...SUMMARY, max_loss: null, max_loss_unlimited: true, max_profit: null })).toBe(PLAN_BASIS_AFTER_CHARGES_TEXT)
  })
  it('legs on two expiries (no maximum at all) and no summary: no line', () => {
    expect(planBasisText({ max_profit: null, max_loss: null, max_profit_unlimited: false, max_loss_unlimited: false, charges: '47.71' })).toBe(null)
    expect(planBasisText(null)).toBe(null)
  })
})
