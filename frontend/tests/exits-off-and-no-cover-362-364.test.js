// ADR-362 (6): the badge names the exits that cannot run now, on a paused and on a watched trade; nothing else is claimed.
// ADR-364 (5): the Compare prints the server's no-cover line beside a max loss figure, and the drawer keeps both.
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('chart.js/auto', () => ({ default: class { destroy() {} update() {} } }))
import MonitoringBadge from '@/components/common/MonitoringBadge.vue'
import AdjustCompare from '@/components/strategy/AdjustCompare.vue'
import { rulesUnwatched } from '@/lib/monitoringState'
import adj02 from './fixtures/adjust-approaches-adj02.json'

const OFF = 'Cannot run now. Time exit: Its day, 03 Nov 2026, has passed, so it will not run.'
const PAUSED = { watch_state: 'paused', reason: 'no_exit_can_run', badge_text: 'Monitoring paused', health_text: 'Health unknown', reason_text: "None of this trade's exits can run now." }
const badge = (entry) => mount(MonitoringBadge, { props: { entry } })
const off = (w) => w.findAll('[data-testid="monitoring-exits-off"]').map((x) => x.text())

describe('the exits that cannot run now', () => {
  it('a watched trade shows the list and no paused badge; with none, nothing', () => {
    const w = badge({ watch_state: 'active', exits_off_text: OFF })
    expect(off(w)).toEqual([OFF])
    expect(w.find('[data-testid="monitoring-paused"]').exists()).toBe(false)
    expect(badge({ watch_state: 'active', exits_off_text: null }).text()).toBe('')
  })
  it('a paused trade shows its reason and the list once', () => {
    const w = badge({ ...PAUSED, exits_off_text: OFF })
    expect(w.text()).toContain(PAUSED.reason_text)
    expect(off(w)).toEqual([OFF])
    expect(off(badge(PAUSED))).toEqual([])
  })
  it('the rules read unwatched unless the server says they are still checked', () => {
    expect(rulesUnwatched({ ...PAUSED, rules_checked: true })).toBe(false)
    expect(rulesUnwatched({ ...PAUSED, rules_checked: false })).toBe(true)
    expect(rulesUnwatched(PAUSED)).toBe(true)
    expect(rulesUnwatched({ watch_state: 'active', rules_checked: true })).toBe(false)
  })
})

describe('the no-cover line of the Compare', () => {
  it('is printed beside the max loss of the approach that has one, and of no other', async () => {
    const line = '65 of the sold put units have no cover, so the loss on that side keeps growing until NIFTY is at zero.'
    const body = JSON.parse(JSON.stringify(adj02))
    const cells = body.criteria.find((c) => c.id === 'max_loss').values
    const id = Object.keys(cells)[0]
    cells[id].no_cover_text = line
    const w = mount(AdjustCompare, { props: { strategyId: 72, client: { post: async () => ({ data: body }), get: async () => { throw new Error('x') } } } })
    await flushPromises()
    expect([...new Set(w.findAll('[data-testid="adjust-cell-no-cover"]').map((x) => x.text()))]).toEqual([line])
  })
})
