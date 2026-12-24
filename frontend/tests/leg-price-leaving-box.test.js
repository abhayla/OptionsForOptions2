// ADR-332 walk (23 Dec 2026): a price typed in the box and left without Enter stayed on screen while the app kept the old
// one, so Add to Paper recorded a plan the user had not seen. Leaving the box applies it, once.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import LegList from '@/components/strategy/LegList.vue'

const leg = { id: 'a', instrument_id: 'NSE_FO:1', underlying: 'NIFTY', action: 'SELL', lots: 1, planned_entry: '48.00', captured_at: '2026-11-23T05:00:00Z', expiry: '2026-11-25', instrument_type: 'PE', strike: '23200.00' }
const box = () => mount(LegList, { props: { legs: [leg] } })
const input = (w) => w.find('[data-testid="price-input"]')
const prices = (w) => (w.emitted('edit') ?? []).map(([e]) => e).filter((e) => e.control === 'price')

describe('a typed price is applied when the user leaves the box', () => {
  it('typing and leaving sends it once', async () => {
    const w = box()
    await input(w).setValue('52.00')
    await input(w).trigger('blur')
    expect(prices(w)).toEqual([{ control: 'price', index: 0, price: '52.00' }])
  })
  it('Enter then leaving sends once; Enter again still sends (a retry after a lost reply)', async () => {
    const w = box()
    input(w).element.value = '52.00'
    await input(w).trigger('input')
    await input(w).trigger('keydown.enter')
    await input(w).trigger('blur')
    expect(prices(w)).toHaveLength(1)
    await input(w).trigger('keydown.enter')
    expect(prices(w)).toHaveLength(2)
  })
  it('a second price typed later is sent too', async () => {
    const w = box()
    await input(w).setValue('52.00')
    await input(w).trigger('blur')
    await input(w).setValue('53.00')
    await input(w).trigger('blur')
    expect(prices(w).map((e) => e.price)).toEqual(['52.00', '53.00'])
  })
  const setIt = (w) => w.find('[data-testid="price-set"]').trigger('click')
  const typeAndLeave = async (w, text) => {
    await input(w).setValue(text)
    await input(w).trigger('blur')
  }
  it('opening the price menu leaves the box, so Set price right after does not send the same text again', async () => {
    const w = box()
    await typeAndLeave(w, '52.00')
    await setIt(w)
    expect(prices(w)).toHaveLength(1)
    await setIt(w) // a second Set price is the user asking again
    expect(prices(w)).toHaveLength(2)
  })
  it('a refused or failed price is sent again by Set price or Enter, also after its error line has gone', async () => {
    for (const retry of [setIt, (w) => input(w).trigger('keydown.enter')]) {
      const w = box()
      await typeAndLeave(w, '52.00')
      await w.setProps({ errorParts: { what_happened: 'refused' }, errorIndex: 0 })
      await w.setProps({ errorParts: null, errorIndex: null })
      await retry(w)
      expect(prices(w)).toHaveLength(2)
    }
  })
  it('typing again forgets the earlier send, even back to the same text', async () => {
    const w = box()
    await typeAndLeave(w, '52.00')
    await input(w).setValue('53.00')
    await input(w).setValue('52.00')
    await setIt(w)
    await input(w).trigger('blur')
    expect(prices(w)).toHaveLength(2)
  })
})
