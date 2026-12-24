// ADR-267: a Test answer row for a trigger the working body does not hold is named in words, never by its raw id.
import { describe, expect, it } from 'vitest'
import { testRow } from '@/lib/playbookEditor'

const row = (over) => ({ kind: 'not_checked', rule_id: 'T-99', trigger_id: 'T-99', value: null, threshold: null, reason: null, wording: null, ...over })

describe('testRow label', () => {
  it("takes the body's label, else the server's words, else a plain name", () => {
    expect(testRow(row(), { triggers: { 'T-99': { label: 'Gap at open' } } }).label).toBe('Gap at open')
    expect(testRow(row({ condition: 'Level reached: 2 (rule 3)' }), {}).label).toBe('Level reached')
    expect(testRow(row(), {}).label).toBe('Adjustment rule')
  })
})
