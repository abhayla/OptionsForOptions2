// ADR-362 (proposed): a position typed in from the user's broker: a leg that expired worthless may be recorded at 0.00; a live leg never, a
// paper leg never. Which leg has expired is the server's word (unpriced_legs[].expired), never judged from a date here.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('@/services/api', async (importActual) => {
  const never = () => new Promise(() => {})
  return { ...(await importActual()), default: { get: never, post: never, put: never, delete: never } }
})
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import { exitRowsFor, readPaperStrategy } from '@/lib/paperList'
import REAL from './fixtures/paper-strategies.json'
import { EXPIRED_LEG_PRICE_NOTE, HELD_PRICE_REASON, HELD_PRICE_ZERO_REASON, paperPriceOk, paperPriceReason } from '@/lib/tracking'

const row = (id, over = {}) => ({ contract_id: id, side: 'BUY', lots: 1, lot_size: 65, price: '', kind: 'exit', text: `leg ${id}`, key: `k${id}`, ...over })
const mounted = []
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()) })
const open = (orders, heldPosition) => {
  const w = mount(PaperConfirmDialog, { attachTo: document.body, props: { open: true, orders, heldPosition, strategyId: 5 } })
  mounted.push(w)
  return w
}
const all = (id) => [...document.querySelectorAll(`[data-testid="${id}"]`)]
async function type(box, value) {
  box.value = value
  box.dispatchEvent(new Event('input'))
  await new Promise((r) => { setTimeout(r) })
}

describe('ADR-362: 0.00 for an expired held leg only', () => {
  it('the price rule', () => {
    for (const zero of ['0', '0.0', '0.00']) {
      expect(paperPriceOk(zero, true, true)).toBe(true)
      expect(paperPriceReason(zero, true, true)).toBe('')
      expect(paperPriceOk(zero, true)).toBe(false)
      expect(paperPriceReason(zero, true)).toBe(HELD_PRICE_ZERO_REASON)
      expect(paperPriceOk(zero, false, true)).toBe(false)
    }
    expect(paperPriceOk('0.000', true, true)).toBe(false)
    expect(paperPriceReason('', true, true)).toBe(HELD_PRICE_REASON)
    expect(paperPriceOk('12.35', true, true)).toBe(true)
  })

  it('the dialog takes 0.00 on the expired leg and refuses it on the live one', async () => {
    open([row(1, { expired: true }), row(2)], true)
    const boxes = all('paper-price')
    expect(boxes.map((b) => b.value)).toEqual(['', '']) // never a price the user did not type
    expect(all('paper-price-note').map((n) => n.textContent)).toEqual([EXPIRED_LEG_PRICE_NOTE])
    await type(boxes[0], '0.00')
    await type(boxes[1], '0.00')
    expect(all('paper-reason').map((n) => n.textContent)).toEqual([HELD_PRICE_ZERO_REASON])
    await type(boxes[1], '9.50')
    expect(all('paper-reason')).toEqual([])
  })

  it("the server's unpriced_legs says which open leg expired, by its place in the book", () => {
    const real = REAL.strategies.find((x) => x.positions.length > 1 && x.positions[1].net_quantity !== 0)
    const read = (unpriced_legs) => readPaperStrategy({ ...JSON.parse(JSON.stringify(real)), unpriced_legs, closed: [] }).positions.map((p) => p.expired === true)
    const none = real.positions.map(() => false)
    expect(read([{ leg_index: 1, contract_text: 'x', expired: true }])).toEqual(none.map((_, i) => i === 1))
    expect(read([{ leg_index: 1, contract_text: 'x', expired: false }])).toEqual(none) // only no price
    expect(read(undefined)).toEqual(none)
  })

  it('a row carries the mark only when the server says the leg expired', () => {
    const p = (contractId, over = {}) => ({ contractId, open: true, units: -65, lots: 1, lotSize: 65, name: `leg ${contractId}`, ltpText: null, ...over })
    const rows = exitRowsFor([p(1, { expired: true }), p(2)])
    expect(rows.map((r) => r.expired)).toEqual([true, undefined])
  })
})
