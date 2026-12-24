// Issue 953, browser walk on a slowed connection: Exit all, Confirm, then 9 typed in a Lots box while the post was out. The box showed 9 and
// 1 lot was stored. What the confirm list shows while it posts is what was sent: no box of it can change.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('@/services/api', async (importActual) => {
  const never = () => new Promise(() => {})
  return { ...(await importActual()), default: { get: never, post: never, put: never, delete: never } }
})
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'

const ORDERS = [{ contract_id: 1, side: 'BUY', lots: 1, lot_size: 65, price: '48.00', kind: 'exit', text: 'NIFTY 9 Nov 23200 PE', key: 'a' }]
const mounted = []
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()) })

describe('953: the confirm list cannot change while it posts', () => {
  for (const held of [false, true]) {
    it(`${held ? 'held exit: lots and price' : 'exit: lots'} are off while busy, and on again after`, async () => {
      const w = mount(PaperConfirmDialog, { attachTo: document.body, props: { open: true, orders: ORDERS, heldPosition: held, strategyId: 5 } })
      mounted.push(w)
      const boxes = () => [...document.querySelectorAll('[data-testid="paper-lots"], [data-testid="paper-price"]')]
      expect(boxes().length).toBe(held ? 2 : 1)
      const off = () => boxes().map((b) => b.closest('fieldset[disabled]') !== null) // jsdom does not pass a fieldset's disabled down
      expect(off()).not.toContain(true)
      await w.setProps({ busy: true })
      expect(off()).not.toContain(false)
      await w.setProps({ busy: false })
      expect(off()).not.toContain(true)
    })
  }
})
