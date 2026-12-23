// Issue 886 on the Settings tab: it saves the same plan through the same saveBody, so it must say what each box showed and
// which level is the source: an untouched rupee level is never replaced by its derived percent (ADR-330 (5)), and a
// cleared box is sent empty so the server refuses it by name.
import { describe, expect, it } from 'vitest'
import { formOf, saveBody } from '../src/lib/adjustPlan.js'

const stored = formOf({ playbook_id: 3, target: '43.75', stop: '15.38', target_rupees: '1750', stop_rupees: '400',
  target_source: 'rupees', stop_source: 'rupees', max_adjustments: 2 })
const typed = (form, level, value) => ({ ...form, [level]: value, [`${level}Last`]: 'percent', [`${level}Rupees`]: '' })

describe('saveBody from the Settings form', () => {
  it('changing only Most adjustments keeps the rupee levels', () => {
    expect(saveBody({ ...stored, maxAdjustments: '3' })).toEqual({ playbook_id: 3, target_rupees: '1750', max_adjustments: '3' })
  })
  it('a cleared stop box is sent empty', () => expect(saveBody(typed(stored, 'stop', '')).stop).toBe(''))
  it('a typed percent stop is sent as the percent alone', () => {
    const body = saveBody(typed(stored, 'stop', '20'))
    expect(body.stop).toBe('20')
    expect(body.stop_rupees).toBeUndefined()
  })
})
