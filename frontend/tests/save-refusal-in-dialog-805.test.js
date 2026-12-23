// #805: a refused Save / Save As / Rename is read INSIDE the open name dialog (not on the page dimmed behind it), once.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import SaveDraftBar from '@/components/strategy/SaveDraftBar.vue'

let refuse
let put
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const no = () => Promise.reject(Object.assign(new Error('422'), { parts: refuse }))
  return { ...actual, default: {
    get: () => Promise.resolve({ data: { strategies: [] } }), post: no, patch: no, put: () => put(),
  } }
})
const REFUSAL = { what_happened: 'This strategy has 21 legs. A strategy holds at most 20.', impact: 'i', what_is_blocked: 'b', next_action: 'n' }
const leg = { id: 1, underlying: 'NIFTY', contract_id: 1, lot_size: 65, action: 'BUY', lots: 1 }
const current = { id: 7, revision: 2, name: 'Mine' }
let w
beforeEach(() => { refuse = REFUSAL; put = () => Promise.reject(Object.assign(new Error('409'), { parts: REFUSAL })) })
afterEach(() => w?.unmount())

const t = (id) => w.find(`[data-testid="${id}"]`)
const bar = async (props) => {
  w = mount(SaveDraftBar, { attachTo: document.body, props: { legs: [leg], ...props }, global: { stubs: { 'router-link': true }, mocks: { $router: {} } } })
  await flushPromises()
}
const DIALOGS = [['save', {}, 'save-draft'], ['save-as', { current }, 'save-as'], ['rename', { current }, 'rename-open']]

describe('#805 a refusal is shown inside the dialog that sent it', () => {
  it.each(DIALOGS)('%s: inside the dialog, once; Cancel closes; reopening starts clean', async (mode, props, opener) => {
    await bar(props)
    await t(opener).trigger('click')
    await t('name-form').trigger('submit')
    await flushPromises()
    expect(t('name-form').attributes('data-mode')).toBe(mode)
    expect(t('modal').find('[data-testid="save-error-what"]').text()).toBe(REFUSAL.what_happened)
    expect(w.findAll('[data-testid="save-error"]')).toHaveLength(1)
    await t('name-cancel').trigger('click')
    expect(t('name-modal').exists()).toBe(false)
    expect(t('save-error').exists()).toBe(false)
    await t(opener).trigger('click')
    expect(t('save-error').exists()).toBe(false)
  })

  it.each(DIALOGS.slice(1))('%s: an earlier page refusal (plain Save, no dialog) is not carried into the dialog', async (mode, props, opener) => {
    await bar(props)
    await t('save-draft').trigger('click')
    await flushPromises()
    expect(t('save-error').exists()).toBe(true) // no dialog is open: it stays on the page
    await t(opener).trigger('click')
    expect(t('name-form').attributes('data-mode')).toBe(mode)
    expect(t('save-error').exists()).toBe(false)
  })
})
