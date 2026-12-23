// Spec basis: ADR-330 point (73), ADR-292: with "Held at my broker" ticked the position is real, so the dialog does not say it is not a real trade.
import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import { PAPER_NOT_REAL_TEXT } from '@/lib/tracking'

const OPEN = { key: 'k', contract_id: 5, side: 'SELL', text: 'NIFTY 22800 CE', lots: 1, lot_size: 65, price: '10.00', kind: 'open' }
const q = (id) => document.body.querySelector(`[data-testid="${id}"]`)

describe('Add dialog, "Held at my broker"', () => {
  it('unticked: the paper sentence; ticked: gone; unticked again: back', async () => {
    const w = mount(PaperConfirmDialog, { props: { open: true, orders: [OPEN], firstBasket: true }, attachTo: document.body })
    expect(q('paper-not-real').textContent).toBe(PAPER_NOT_REAL_TEXT)
    q('held-toggle').click()
    await flushPromises()
    expect(q('paper-not-real')).toBeNull()
    expect(document.body.textContent).not.toContain('This is not a real trade')
    q('held-toggle').click()
    await flushPromises()
    expect(q('paper-not-real')).not.toBeNull()
    w.unmount()
  })
})
