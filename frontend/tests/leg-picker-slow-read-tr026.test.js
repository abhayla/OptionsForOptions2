// TR-026 (2 Dec 2026, 15:16:55 to 15:18:00): the strikes panel stayed on "Reading strikes..." and buying back was blocked.
// A read slower than the 5 s refresh was superseded by the next tick every time, so no answer was ever applied.
// The rule: a refresh never replaces a read of the same list that is still out. Both polled lists of the picker.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { mount, flushPromises, enableAutoUnmount } from '@vue/test-utils'

const calls = []
let delayMs = 7000 // slower than PICKER_REFRESH_MS, inside the client's 10 s limit
let fail = false
const slow = (data) => new Promise((resolve, reject) => setTimeout(() => (fail ? reject(new Error('timeout')) : resolve({ data })), delayMs))
const STRIKES = {
  state: 'LIVE', centre: 'LIVE_SPOT', spot: '22533.25', answered_at: '2026-10-08T09:20:09+05:30', prices_at: '2026-10-08T09:20:09+05:30',
  widths: [10], default_width: 10,
  rows: [{ strike: '22400.00', is_atm: true, ce: null, pe: { instrument_id: 'NSE_FO:44604', ltp: '80.00', permitted: true, delta: null, oi: null, iv_percent: null } }],
}
const FUTURES = { state: 'LIVE', reason: null, spot: '22533.25', futures: [], forwards: [] }
vi.mock('@/services/api', async (importActual) => ({
  ...(await importActual()),
  default: {
    get: (url) => {
      calls.push(url)
      if (url.startsWith('/leg-picker/strikes')) return slow(STRIKES)
      if (url.startsWith('/leg-picker/futures')) return slow(FUTURES)
      if (url.endsWith('/expiries')) return Promise.resolve({ data: { today: '2026-10-10', expiries: ['2026-10-13'] } })
      return Promise.resolve({ data: { contracts: [] } })
    },
  },
}))
import LegPicker from '@/components/strategy/LegPicker.vue'

enableAutoUnmount(afterEach)
beforeEach(() => { calls.length = 0; delayMs = 7000; fail = false; vi.useFakeTimers() })
afterEach(() => { vi.useRealTimers() })

const open = async () => {
  const w = mount(LegPicker, { props: { maxLots: 100, lotChoiceCount: 10, legs: [] } })
  await flushPromises()
  return w
}
const reads = (part) => calls.filter((u) => u.startsWith(`/leg-picker/${part}`)).length

describe('TR-026: a slow read is not thrown away by the refresh', () => {
  it('the strikes appear when the answer takes longer than the refresh', async () => {
    const w = await open()
    await vi.advanceTimersByTimeAsync(8000)
    expect(w.find('[data-testid="strikes-loading"]').exists()).toBe(false)
    expect(w.findAll('[data-testid="strike-row"]')).toHaveLength(1)
  })

  it('a slow read that fails says so, and the next refresh reads again', async () => {
    fail = true
    const w = await open()
    await vi.advanceTimersByTimeAsync(8000)
    expect(w.find('[data-testid="strikes-error"]').exists()).toBe(true)
    fail = false
    delayMs = 100
    await vi.advanceTimersByTimeAsync(5000)
    expect(w.findAll('[data-testid="strike-row"]')).toHaveLength(1)
  })

  it('one read at a time: the refresh adds none while one is out', async () => {
    await open()
    await vi.advanceTimersByTimeAsync(6000)
    expect(reads('strikes')).toBe(1)
  })

  it('the futures list the same', async () => {
    const w = await open()
    await w.find('[data-testid="tab-futures"]').trigger('click')
    await vi.advanceTimersByTimeAsync(8000)
    expect(reads('futures')).toBe(1)
    expect(w.find('[data-testid="futures-loading"]').exists()).toBe(false)
  })
})
