// D-63 round 3 (ADR-263, ADR-306): with charges known the P&L Table TOTAL is after charges while its open and closed rows are
// before charges, so the tab shows the reply's two charges lines between the rows and the TOTAL, each labelled, as the server
// sent them. Hand check on this book: open unbooked 750.00 + closed booked 643.50 = 1,393.50 before charges;
// 1,393.50 - paid 40.00 - to close 20.00 = 1,333.50 = the TOTAL (all texts below are the reply's; the page does no sum).
import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import real from './fixtures/outcome-condor.json'
import { sharedTotal } from '@/lib/tracking'

vi.mock('chart.js/auto', () => ({ default: class { constructor() {} destroy() {} } }))
import ChartCard from '@/components/strategy/ChartCard.vue'

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const book = { state: 'LIVE', total_text: '₹1,393.50', total_after_text: '₹1,333.50', after_charges_reason: null, charges_paid_text: '₹40.00', charges_to_close_text: '₹20.00' }
const charges = (b) => ({ paid: b.charges_paid_text ?? b.charges_text ?? null, close: b.charges_to_close_text ?? null })
const card = (b) => mount(ChartCard, { attachTo: document.body, props: { points: real.payoff.points, spot: real.spot_level, table: real.table, legs: real.legs, paperTotal: sharedTotal(b), charges: charges(b) } })

describe('D-63 round 3: charges lines on the P&L Table', () => {
  it('after charges: Charges paid and Estimated cost to close sit before the TOTAL row, as sent', () => {
    const w = card(book)
    const panel = t(w, 'panel-pnl')
    expect(panel.get('[data-testid="pnl-charges-paid"]').text()).toContain('Charges paid')
    expect(panel.get('[data-testid="pnl-charges-paid"]').text()).toContain('₹40.00')
    expect(panel.get('[data-testid="pnl-charges-close"]').text()).toContain('Estimated cost to close')
    expect(panel.get('[data-testid="pnl-charges-close"]').text()).toContain('₹20.00')
    const rows = panel.findAll('tbody tr').map((r) => r.attributes('data-testid') ?? r.attributes('data-row'))
    expect(rows.indexOf('pnl-charges-paid')).toBeGreaterThan(-1)
    expect(rows.indexOf('pnl-charges-paid')).toBeLessThan(rows.indexOf('TOTAL'))
    expect(panel.find('[data-row="TOTAL"]').text()).toContain('₹1,333.50')
  })
  it('charges unknown: the TOTAL is before charges and no charges line shows', () => {
    const w = card({ state: 'LIVE', total_text: '₹1,393.50', total_after_text: null, after_charges_reason: 'rates_unavailable' })
    expect(w.find('[data-testid="pnl-charges-paid"]').exists()).toBe(false)
    expect(w.find('[data-testid="pnl-charges-close"]').exists()).toBe(false)
  })
})

// D-11 / ADR-321 (3): with "Add Booked P&L" OFF the P&L Table shows the open legs only. The TOTAL is the server's own open-leg
// figure (Unbooked after charges, ADR-303: open-leg P&L less the estimated cost to close), never a sum made here.
describe('D-11: the P&L Table TOTAL follows the Add Booked P&L switch', () => {
  const whole = { ...book, unbooked_text: '₹750.00', unbooked_after_text: '₹730.00' }
  const closed = [{ contract_id: 9, contract_text: 'NIFTY 25400 PE', side: 'SELL', opened_at: '2026-11-23T05:00:00Z', quantity: 65, average_entry_text: '20.00', average_exit_text: '10.10', booked_text: '+643.50' }]
  const off = (b) => mount(ChartCard, { attachTo: document.body, props: { points: real.payoff.points, spot: real.spot_level, table: real.table, legs: real.legs, paperTotal: sharedTotal(b), charges: charges(b), closed, includeBooked: false } })
  const total = (w) => t(w, 'panel-pnl').find('[data-row="TOTAL"]').text()
  it('ON: the whole-trade total and the closed rows', () => {
    const w = mount(ChartCard, { attachTo: document.body, props: { points: real.payoff.points, spot: real.spot_level, table: real.table, legs: real.legs, paperTotal: sharedTotal(whole), charges: charges(whole), closed } })
    expect(total(w)).toContain('₹1,333.50')
    expect(t(w, 'panel-pnl').text()).toContain('+643.50')
  })
  it('OFF: the open-leg total, only the cost to close beside it, no closed row and no booked money', () => {
    const w = off(whole)
    expect(total(w)).toContain('₹730.00 (after charges)')
    expect(total(w)).not.toContain('₹1,333.50')
    expect(t(w, 'pnl-charges-close').text()).toContain('₹20.00')
    expect(t(w, 'pnl-charges-paid').exists()).toBe(false)
    expect(t(w, 'panel-pnl').text()).not.toContain('+643.50')
  })
  it('OFF with charges unknown: the open-leg figure before charges, labelled', () => {
    const w = off({ state: 'LIVE', total_text: '₹1,393.50', unbooked_text: '₹750.00', total_after_text: null, unbooked_after_text: null, after_charges_reason: 'rates_unavailable' })
    expect(total(w)).toContain('₹750.00 (before charges)')
    expect(total(w)).not.toContain('₹1,393.50')
  })
  it('OFF with no open-leg figure sent: a dash, never the total that includes booked', () => {
    const w = off({ ...book })
    expect(total(w)).not.toContain('₹1,3')
  })
})
