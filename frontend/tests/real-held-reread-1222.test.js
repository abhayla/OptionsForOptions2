// A held condor's stored exit whose list read then fails must never say "placed" (ADR-330 (73)): it says stored, not sent.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import list from './fixtures/paper-strategies.json'

let failList = false
const data = () => ({ ...list, strategies: list.strategies.map((s) => ({ ...s, position_kind: 'real', stored_not_sent: true })) })
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: {
    get: (url) => {
      if (url === '/paper/strategies') return failList ? Promise.reject({ status: 500, parts: null }) : Promise.resolve({ data: data() })
      if (url === '/market/exit-state') return Promise.resolve({ data: { closed: false, sentence: null, next_open_at: null } })
      return Promise.reject({ status: 404, parts: null })
    },
    post: () => { failList = true; return Promise.resolve({ data: { orders: [], stored_not_sent: true, position_kind: 'real' } }) },
    delete: () => Promise.reject({ status: 404 }) } }
})
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import { REAL_STORED_NOT_REFRESHED_TEXT } from '@/lib/positionKind'

beforeEach(() => { setActivePinia(createPinia()); failList = false })

describe('a real exit stored, then the list cannot be read', () => {
  it('says stored and not sent, never placed', async () => {
    const r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:x(.*)*', component: { template: '<div/>' } }] })
    r.push('/x')
    await r.isReady()
    const w = mount(PaperStrategies, { global: { plugins: [r, createPinia()] } })
    await flushPromises()
    const tick = w.find('[data-testid^="select-leg-1-"]')
    expect(tick.exists()).toBe(true)
    await tick.setValue(true)
    await w.find('[data-testid="exit-selected-1"]').trigger('click')
    await flushPromises()
    const d = w.findComponent(PaperConfirmDialog)
    expect(d.props('kind')).toBe('real')
    d.vm.$emit('confirm', d.props('orders').map((o) => ({ contract_id: o.contract_id, side: o.side, quantity: o.lots * o.lot_size, price: '0', kind: o.kind })))
    await flushPromises()
    expect(w.text()).toContain(REAL_STORED_NOT_REFRESHED_TEXT)
    expect(w.text()).not.toMatch(/placed on paper|paper orders were placed/i)
    w.unmount()
  })
})
