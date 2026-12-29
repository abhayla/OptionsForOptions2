// ADR-248 / ADR-249 / ADR-365: the "Suggested for you" block draws the server's cards and words as sent, above the table, and
// changes nothing in the table.
import { describe, it, expect, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import adj02 from './fixtures/adjust-approaches-adj02.json'

vi.mock('chart.js/auto', () => ({ default: class { constructor() {} destroy() {} } }))
import AdjustCompare from '@/components/strategy/AdjustCompare.vue'

const HEAD = { title: 'Suggested for you', intro: 'intro words', order_text: null, message: null, cards: [], more_text: null, rest_text: null, shaped_title: 'Settings that shaped this', not_offered_title: 'Not offered now', not_offered: [] }
const card = (id, credit) => ({
  id, name: `name ${id}`, explanation: `about ${id}`, notes: [{ what_happened: `note ${id}` }], shaped_by: ['Order suggestions by: Cost or credit (your setting)'],
  rows: [
    { id: 'credit', label: 'Credit or debit, before charges', text: credit, unavailable_reason: null, order_note: 'the order uses this', at_index_zero: false },
    { id: 'loss_falls', label: 'Max loss if NIFTY falls', text: '-', unavailable_reason: 'two expiries', order_note: null, at_index_zero: false },
  ],
})
async function show(suggested) {
  const reply = { ...JSON.parse(JSON.stringify(adj02)), suggested }
  const client = { post: vi.fn(async () => ({ data: reply })), get: vi.fn(async () => ({ data: { name: '"x"', definition: { underlying: 'NIFTY' } } })) }
  const w = mount(AdjustCompare, { props: { strategyId: 72, client } })
  await flushPromises()
  return w
}
const columns = (w) => w.findAll('thead [data-testid^="adjust-col-"]').map((x) => x.attributes('data-testid'))

describe('Suggested for you', () => {
  it('draws the cards in the order sent, above the table, with reasons, settings and notes', async () => {
    const w = await show({ ...HEAD, order_text: 'Ordered by cost or credit (your setting).', cards: [card('A-11', 'Credit ₹9,532.25'), card('A-01', 'Credit ₹3,900.00')], more_text: '1 more', rest_text: 'rest', not_offered: [{ id: 'A-05', name: 'name A-05', reason: 'an alert is open' }] })
    expect(w.findAll('[data-testid^="adjust-suggested-card-"]').map((x) => x.attributes('data-testid'))).toEqual(['adjust-suggested-card-A-11', 'adjust-suggested-card-A-01'])
    const first = w.get('[data-testid="adjust-suggested-row-A-11-credit"]').text()
    expect(first).toContain('Credit ₹9,532.25')
    expect(first).toContain('the order uses this')
    expect(w.get('[data-testid="adjust-suggested-row-A-11-loss_falls"]').text()).toContain('two expiries')
    expect(w.get('[data-testid="adjust-suggested-shaped-A-01"]').text()).toContain('your setting')
    expect(w.get('[data-testid="adjust-suggested-not-A-05"]').text()).toBe('name A-05: an alert is open')
    expect(w.get('[data-testid="adjust-suggested-note"]').text()).toBe('note A-11')
    const html = w.html()
    expect(html.indexOf('adjust-suggested-title')).toBeLessThan(html.indexOf('data-testid="adjust-table"'))
    expect(columns(w)).toEqual(columns(await show(null)))
  })

  it('no card: the one sentence; no block in the reply: nothing is drawn', async () => {
    const w = await show({ ...HEAD, message: 'No suggestions while prices are not live.' })
    expect(w.get('[data-testid="adjust-suggested-message"]').text()).toBe('No suggestions while prices are not live.')
    expect(w.find('[data-testid^="adjust-suggested-card-"]').exists()).toBe(false)
    expect((await show(null)).find('[data-testid="adjust-suggested"]').exists()).toBe(false)
  })
})
