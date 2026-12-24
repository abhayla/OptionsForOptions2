// Issue #713 (ADR-346 proposed): the server's sentence beside a Max Profit that is not above zero, on the Builder tiles
// (the cards: paper-card-figures-r19b, live-strategies, create-strategy-d38). The sentence is worked out by hand in tests/engine/test_no_profit_after_charges_713.py; here only: shown as sent.
import { beforeEach, describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import SummaryCards from '@/components/strategy/SummaryCards.vue'

const NOTE = 'If you exit before expiry, charges and taxes of about ₹191.01 use up all of the ₹156.00 this strategy can make.'
beforeEach(() => setActivePinia(createPinia()))

describe('#713: the note beside Max Profit', () => {
  it('the Builder tile shows it; not while the tiles are held, and not when there is a profit', async () => {
    const w = mount(SummaryCards, { props: { maxProfit: '−35', maxProfitNote: NOTE } })
    await flushPromises()
    const line = () => w.find('[data-testid="max-profit-note"]')
    expect(line().text()).toBe(NOTE)
    await w.setProps({ holding: true })
    expect(line().exists()).toBe(false)
    await w.setProps({ holding: false, maxProfitNote: null })
    expect(line().exists()).toBe(false)
  })
})
