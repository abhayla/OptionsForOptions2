// ADR-331 (7): the offer screen says which setting picked each roll's strike, in the server's words.
import { describe, it, expect, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import adj02 from './fixtures/adjust-approaches-adj02.json'

vi.mock('chart.js/auto', () => ({ default: class { constructor() {} destroy() {} } }))
import AdjustCompare from '@/components/strategy/AdjustCompare.vue'

const WORDS = 'Picked by target delta, 0.30 or less. Roll method: your setting.'
const NOTE = 'Leg 3 goes to 23500: the strike your roll setting names is inside your own alert.'
const client = (reply) => ({ post: vi.fn(async () => ({ data: reply })), get: vi.fn(async () => { throw Object.assign(new Error('x'), { status: 404 }) }) })
async function compare(reply) {
  const w = mount(AdjustCompare, { attachTo: document.body, props: { strategyId: 72, client: client(reply) } })
  await flushPromises()
  return w
}
const copy = () => JSON.parse(JSON.stringify(adj02))

describe('how each strike was picked', () => {
  it('shows the server words and notes for a roll, and nothing for an approach without them', async () => {
    const reply = copy()
    const rolls = reply.approaches.filter((a) => a.id !== 'no_change' && !a.refusal && a.trades?.length)
    Object.assign(rolls[0], { setting_words: WORDS, warnings: [{ what_happened: NOTE }] })
    const w = await compare(reply)
    const row = w.find(`[data-testid="adjust-pick-how-${rolls[0].id}"]`)
    expect(row.text()).toContain(WORDS)
    expect(row.text()).toContain(NOTE)
    expect(w.findAll('[data-testid^="adjust-pick-how-"]').length).toBe(1)
  })

  it('draws no block for a reply without them', async () => {
    const reply = copy()
    reply.approaches.forEach((a) => { a.warnings = []; delete a.setting_words })
    expect((await compare(reply)).find('[data-testid="adjust-picks"]').exists()).toBe(false)
  })
})

describe('ADR-361 (6): both sides equally near', () => {
  it('a pick of an approach keeps both of its side entries', async () => {
    const reply = copy()
    const base = reply.approaches.find((a) => !a.refusal && a.trades?.length)
    reply.approaches = reply.approaches.flatMap((a) => (a.id !== base.id ? [a] : ['call', 'put'].map((s) => ({ ...a, id: `${a.id}.${s}`, setting_words: WORDS }))))
    const w = mount(AdjustCompare, { attachTo: document.body, props: { strategyId: 72, client: client(reply), picked: [base.id] } })
    await flushPromises()
    for (const s of ['call', 'put']) expect(w.find(`[data-testid="adjust-pick-how-${base.id}.${s}"]`).exists()).toBe(true)
  })
})

describe('ADR-361 (6): a tie preselects no side', () => {
  const tied = () => {
    const reply = copy()
    const base = reply.approaches.find((a) => !a.refusal && a.trades?.length)
    const rest = reply.approaches.filter((a) => a !== base)
    const none = rest.filter((a) => a.id === 'A-36')
    reply.approaches = [...none, ...['call', 'put'].map((s) => ({ ...base, id: `A-28.${s}` })), ...rest.filter((a) => a.id !== 'A-36')]
    return reply
  }
  const select = (w) => w.find('[data-testid="adjust-pick"]')
  const button = (w) => w.find('[data-testid="adjust-open"]')

  it('leaves nothing selected and the button disabled until the user picks a side', async () => {
    const w = await compare(tied())
    expect(select(w).element.value).toBe('')
    expect(button(w).element.disabled).toBe(true)
    await select(w).setValue('A-28.put')
    expect(select(w).element.value).toBe('A-28.put')
    expect(button(w).element.disabled).toBe(false)
  })

  it('still preselects the first approach when it is not one side of a tie', async () => {
    const w = await compare(copy())
    expect(select(w).element.value).not.toBe('')
    expect(button(w).element.disabled).toBe(false)
  })
})
