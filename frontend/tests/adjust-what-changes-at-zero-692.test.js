import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AdjustWhatChanges from '@/components/strategy/AdjustWhatChanges.vue'

const row = { id: 'max_profit', label: 'Max profit', before_text: '₹100', after_text: '₹200', direction_text: 'Up', unavailable_reason: null }
const show = (extra) => mount(AdjustWhatChanges, { props: { id: 'A-01', block: { title: 'What changes', rows: [{ ...row, ...extra }], reason_line: null } } })

describe('#692: What changes says when a max profit is only the value at index 0', () => {
  it('marks the side that is', () => {
    const w = show({ before_at_zero: false, after_at_zero: true })
    expect(w.find('[data-testid="adjust-wc-after-at-zero"]').text()).toBe('Max profit (if the index falls to 0)')
    expect(w.find('[data-testid="adjust-wc-before-at-zero"]').exists()).toBe(false)
    expect(w.find('[data-testid="adjust-wc-after"]').text()).toBe('₹200')
  })
  it('marks the Before too', () => {
    expect(show({ before_at_zero: true }).find('[data-testid="adjust-wc-before-at-zero"]').exists()).toBe(true)
  })
})
