// ADR-330 (81): for a position held at the user's broker the screens say "P&L paused - ..." with no "Paper", and the dialog is
// "Add position" once "Held at my broker" is ticked. Paper keeps its words. (The server's own lines: tests_app/test_held_words_330_81.py.)
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/services/api', () => ({ default: { get: () => Promise.resolve({ data: { closed: false } }), post: () => Promise.resolve({ data: {} }) } }))
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import { readPaperList } from '@/lib/paperList'
import { pnlFigure } from '@/lib/paperPnl'
import { pausedText } from '@/lib/priceState'
import { sharedTotal } from '@/lib/tracking'
import REAL from './fixtures/paper-strategies.json'

const group = (state, held) => {
  const d = JSON.parse(JSON.stringify(REAL))
  const g = d.strategies.find((x) => x.strategy_id === 1)
  Object.assign(g, { state, pause_reason_text: null, as_of: null, held: held ? { source: 'held_elsewhere', entry_at: '2026-11-20T04:00:00Z' } : null })
  return readPaperList(d).groups.find((x) => x.id === 1)
}

describe('the not-live lines', () => {
  it.each([['PAUSED', 'P&L paused - prices not live'], ['NOT_CONNECTED', 'P&L paused - live prices are not connected']])('%s', (state, line) => {
    expect(group(state, true).stateText).toBe(line)
    expect(group(state, false).stateText).toBe(`Paper ${line}`)
  })
  it('the builder panel and Home say the held line too', () => {
    const book = { state: 'PAUSED', total_text: '1.00', held: { source: 'held_elsewhere' } }
    expect(sharedTotal(book).line).toBe('P&L paused - prices not live')
    expect(sharedTotal({ ...book, held: null }).line).toBe('Paper P&L paused - prices not live')
    expect(pnlFigure({ kind: 'value', text: '1' }, true, null, true).note).toBe('P&L paused - prices not live')
    expect(pausedText(null)).toBe('Paper P&L paused - prices not live')
  })
})

describe('the dialog title', () => {
  it('"Add position" once "Held at my broker" is ticked, "Add to Paper" otherwise', async () => {
    const orders = [{ key: 'a', kind: 'open', side: 'SELL', text: 'x', lots: 1, lot_size: 65, price: '40.00', contract_id: 1 }]
    const w = mount(PaperConfirmDialog, { props: { open: true, orders, firstBasket: true }, attachTo: document.body })
    await flushPromises()
    const title = () => w.get('[data-testid="modal-title"]').text()
    expect(title()).toBe('Add to Paper')
    await w.get('[data-testid="held-toggle"]').setValue(true)
    expect(title()).toBe('Add position')
    expect(w.emitted('held-ticked').at(-1)).toEqual([true])
    w.unmount()
  })
})
