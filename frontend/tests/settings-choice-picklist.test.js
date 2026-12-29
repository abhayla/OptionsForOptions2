// ADR-358: a choice preference stored as a number is drawn as a pick-list from the server's words, never a number box.
import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { groupOf } from '@/lib/settingsGroups'

const posts = []
const KEY = 'adjustments.reached_stop_watch'
const PREF = {
  key: KEY, label: 'How long a reached stop keeps watching', unit: 'choice', type: 'integer', what_it_changes: 'x',
  value: '1', source: 'default', admin_default: '1', min: '1', max: '2', since: null,
  choices: [{ value: '1', words: 'Until I act on it' }, { value: '2', words: 'Until the end of that day' }],
  history: [{ value: '2', effective_from: '2026-12-01T10:00:00+05:30' }],
}
vi.mock('@/services/api', async (importActual) => ({
  ...(await importActual()),
  default: {
    get: (url) => Promise.resolve({ data: url === '/adjustments/preferences' ? { preferences: [PREF] } : { strategies: [] } }),
    post: (url, body) => { posts.push([url, body]); return Promise.resolve({ data: {} }) },
  },
}))
import PreferencesTab from '@/components/adjustments/PreferencesTab.vue'

describe('choice preference (ADR-358)', () => {
  it('shows the words, offers them in a pick-list and saves the number', async () => {
    const w = mount(PreferencesTab)
    await flushPromises()
    const row = w.get(`[data-testid="pref-${KEY}"]`)
    expect(row.get('[data-testid=pref-value]').text()).toBe('Until I act on it')
    expect(row.find('[data-testid=pref-range]').exists()).toBe(false)
    expect(row.get('[data-testid=pref-earlier-row]').text()).toContain('Until the end of that day')
    await row.get('[data-testid=pref-edit]').trigger('click')
    const select = row.get('select[data-testid=pref-input]')
    expect(select.findAll('option').map((o) => o.text())).toEqual(['Until I act on it', 'Until the end of that day'])
    await select.setValue('2')
    await row.get('form').trigger('submit')
    await flushPromises()
    expect(posts).toEqual([[`/adjustments/preferences/${KEY}`, { value: '2', note: '' }]])
    w.unmount()
  })

  it('every one of the twelve keys has a group of its own', () => {
    for (const name of ['reached_stop_watch', 'stop_reset_wait_minutes', 'entry_quiet_minutes', 'missed_time_exit',
      'two_expiry_day_basis', 'true_after_adjustment', 'stop_after_adjustment', 'part_exit_counts', 'side_closed',
      'attach_active_playbook', 'suggestion_order', 'stop_closes_wing']) {
      expect(groupOf(`adjustments.${name}`)).not.toBe('g-other')
    }
  })
})
