// ADR-264 (2): the admin's "Users may change this" switch. Locked: the user sees the admin value greyed with
// "Set by admin" and no way to change or reset it; the admin page has the switch, and draws choices as pick-lists.
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const posts = []
const answers = {}
vi.mock('@/services/api', async (importActual) => ({
  ...(await importActual()),
  default: {
    get: (url) => Promise.resolve({ data: answers[url] ?? { strategies: [] } }),
    post: (url, body) => { posts.push([url, body]); return Promise.resolve({ data: answers[url] ?? {} }) },
  },
}))
import PreferencesTab from '@/components/adjustments/PreferencesTab.vue'
import RollLanding from '@/components/adjustments/RollLanding.vue'
import SettingsPage from '@/pages/SettingsPage.vue'

const pref = (key, over = {}) => ({
  key, label: 'Weekly expiry: cool-down', unit: 'percent', type: 'decimal', what_it_changes: 'x', value: '1', source: 'default',
  admin_default: '1', min: '0', max: '5', since: null, choices: [], history: [], locked: true, ...over,
})
const CHOICES = [{ value: '1', words: 'Ask me' }, { value: '2', words: 'Carry on' }]
const setting = (over = {}) => ({
  key: 'adjustments.side_closed', group: 'Adjustment defaults', label: 'When one side is closed', unit: 'choice',
  type: 'integer', min: '1', max: '2', what_it_changes: 'x', default: '1', value: '2', is_default: false,
  effective_from: null, set_by: 'owner', earlier_values: [], choices: CHOICES, users_may_change: true, ...over,
})

beforeEach(() => {
  posts.length = 0
  for (const k of Object.keys(answers)) delete answers[k]
})

describe('a setting the admin locked', () => {
  it('shows the value greyed with "Set by admin" and offers no change', async () => {
    answers['/adjustments/preferences'] = { preferences: [pref('adjustments.near_level_percent'), pref('alerts.weekly.cooldown_minutes', { unit: 'minutes' })] }
    const w = mount(PreferencesTab)
    await flushPromises()
    const row = w.get('[data-testid="pref-adjustments.near_level_percent"]')
    expect(row.get('[data-testid=pref-source]').text()).toBe('Set by admin')
    expect(row.get('[data-testid=pref-value]').classes()).toContain('text-ink-muted')
    expect(row.find('[data-testid=pref-edit]').exists()).toBe(false)
    expect(w.findAll('[data-testid=pref-edit]')).toHaveLength(0) // the alert table too
    expect(w.findAll('[data-testid=pref-source]').map((s) => s.text())).toContain('Set by admin')
    w.unmount()
  })

  it('cannot be picked or typed where a moved leg lands', () => {
    const w = mount(RollLanding, { props: { prefs: [pref('adjustments.roll_basis', { value: '1' }), pref('adjustments.short_delta_weekly', { value: '0.2' })] } })
    expect(w.findAll('input[type=radio]').every((r) => r.element.disabled)).toBe(true)
    expect(w.get('[data-testid="roll-value-adjustments.short_delta_weekly"] input').element.disabled).toBe(true)
    expect(w.text()).toContain('Set by admin')
    expect(w.find('[data-testid=roll-reset]').exists()).toBe(false)
  })
})

describe('admin Settings page', () => {
  const open = async (s) => {
    answers['/settings'] = { groups: [{ name: s.group, settings: [s] }], charges: null }
    const w = mount(SettingsPage)
    await flushPromises()
    return w
  }

  it('shows the words of a choice and saves the number from a pick-list', async () => {
    const w = await open(setting())
    expect(w.get('[data-testid=setting-value]').text()).toBe('Carry on')
    expect(w.get('[data-testid=setting-default]').text()).toBe('Ask me')
    await w.get('[data-testid="edit-adjustments.side_closed"]').trigger('click')
    const select = w.get('select[data-testid=input-value]')
    expect(select.findAll('option').map((o) => o.text())).toEqual(['Ask me', 'Carry on'])
    await select.setValue('1')
    await w.get('[data-testid=input-note]').setValue('n')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(posts[0]).toEqual(['/settings/adjustments.side_closed', { value: '1', note: 'n' }])
  })

  it('switches "Users may change this" off, and has no switch for an app-wide setting', async () => {
    answers['/settings/adjustments.side_closed/users-may-change'] = setting({ users_may_change: false })
    const w = await open(setting())
    const box = w.get('[data-testid="may-change-adjustments.side_closed"]')
    expect(box.element.checked).toBe(true)
    await box.setValue(false)
    await flushPromises()
    expect(posts).toEqual([['/settings/adjustments.side_closed/users-may-change', { allowed: false, note: '' }]])
    expect(w.get('[data-testid="may-change-adjustments.side_closed"]').element.checked).toBe(false)
    const other = await open(setting({ users_may_change: null }))
    expect(other.find('[data-testid="may-change-adjustments.side_closed"]').exists()).toBe(false)
  })
})
