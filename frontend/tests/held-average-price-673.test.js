// #673, ADR-332 (proposed): held positions take the broker's average; paper keeps the 0.05 step.
import { describe, expect, it } from 'vitest'
import { paperPriceOk, paperPriceReason } from '@/lib/tracking'

describe('average price of a held position', () => {
  it('held takes two decimals, paper does not', () => {
    expect(paperPriceOk('115.73', true)).toBe(true)
    expect(paperPriceOk('115.73')).toBe(false)
    expect(paperPriceOk('115.734', true)).toBe(false)
    expect(paperPriceOk('0.00', true)).toBe(false)
  })
  it('each says its own rule', () => {
    expect(paperPriceReason('115.734', true)).toBe('Enter a price with at most two decimals')
    expect(paperPriceReason('115.73')).toBe('Enter a price in steps of 0.05')
  })
})
