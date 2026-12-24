// ADR-331: "Where a moved leg lands" as the owner approved it: one choice of three, each with its values and source;
// Shift by N strikes is gone and the screen says so; a refused save shows the server's sentence and keeps the text.
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const posts = []
let refusal = null
vi.mock('@/services/api', () => ({
  default: { post: (url, body) => { posts.push([url, body]); return refusal ? Promise.reject(refusal) : Promise.resolve({ data: {} }) } },
}))
import RollLanding from '@/components/adjustments/RollLanding.vue'

const p = (key, value, source = 'default', admin = value) => ({ key: `adjustments.${key}`, value, source, admin_default: admin })
const PREFS = [
  p('roll_basis', '3', 'yours', '1'), p('short_delta_weekly', '0.30'), p('short_delta_monthly', '0.25'),
  p('roll_percent_weekly', '1.0'), p('roll_percent_monthly', '2.0'),
]
const make = () => mount(RollLanding, { props: { prefs: PREFS } })
const box = (w, key) => w.get(`[data-testid="roll-value-adjustments.${key}"]`)

beforeEach(() => { posts.length = 0; refusal = null })

describe('roll landing block (ADR-331)', () => {
  it('shows the three ways, the user\'s choice picked, every value with its source, and that Shift was removed', () => {
    const w = make()
    expect(w.findAll('input[type=radio]').map((r) => [r.element.value, r.element.checked])).toEqual([['1', false], ['3', true], ['2', false]])
    expect(w.get('[data-testid=roll-basis-source]').text()).toBe('Yours')
    expect(box(w, 'roll_percent_weekly').get('input').element.value).toBe('1.0')
    expect(box(w, 'short_delta_monthly').get('[data-testid=roll-value-source]').text()).toBe('Default')
    expect(w.text()).toContain('"Shift by N strikes" was removed.')
  })

  it('picking a way saves the choice and asks for a re-read', async () => {
    const w = make()
    await w.get('[data-testid=roll-way-2] input').trigger('click')
    await flushPromises()
    expect(posts).toEqual([['/adjustments/preferences/adjustments.roll_basis', { value: '2', note: '' }]])
    expect(w.emitted('changed')).toHaveLength(1)
  })

  it('a refused value shows the server\'s sentence, keeps what was typed and asks for no re-read', async () => {
    refusal = { reason: 'Not saved. Your alert fires within 0.75% of a sold strike.' }
    const w = make()
    await box(w, 'roll_percent_weekly').get('input').setValue('0.5')
    await box(w, 'roll_percent_weekly').trigger('submit')
    await flushPromises()
    expect(w.get('[data-testid=roll-refusal]').text()).toBe(refusal.reason)
    expect(box(w, 'roll_percent_weekly').get('input').element.value).toBe('0.5')
    expect(w.emitted('changed')).toBeUndefined()
  })
})
