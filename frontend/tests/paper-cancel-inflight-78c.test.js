// ADR-330 (78)(c) + ADR-016..019: the draft is saved on the paper dialog's Confirm, so that Confirm has a wait before the order
// is sent. A Cancel (or leaving the page) during that wait sends no order, and a failed list read there claims nothing false.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import SaveDraftBar from '@/components/strategy/SaveDraftBar.vue'
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'

const calls = []
let release = null // holds POST /strategies open
let listFails = false
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    if (method === 'GET' && url === '/market/exit-state') return Promise.resolve({ data: { closed: false, sentence: null, next_open_at: null } })
    if (method === 'GET' && url === '/strategies') {
      return listFails ? Promise.reject({ parts: null, status: null }) : Promise.resolve({ data: { strategies: [] } })
    }
    if (method === 'POST' && url === '/strategies') {
      return new Promise((resolve) => { release = () => resolve({ data: { id: 172, revision: 1, name: `"${body.name}"` } }) })
    }
    return new Promise(() => {}) // the order post: never answers here
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b) } }
})

const LEGS = [{ id: 'l1', contract_id: 5, action: 'SELL', lots: 1, lot_size: 65, instrument: 'CE', strike: '22800', expiry: '2026-12-01', underlying: 'NIFTY', planned_entry: '100.00', captured_at: '2026-11-26T09:20:00+05:30', included: true }]
const el = (id) => document.querySelector(`[data-testid="${id}"]`)
const orderPosts = () => calls.filter((c) => c.method === 'POST' && c.url.includes('/orders'))
async function openConfirm() {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<p />' } }] })
  const w = mount(SaveDraftBar, { props: { legs: LEGS, shownName: 'Short Iron Condor', pricesLive: true }, global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  el('add-to-paper').click()
  await flushPromises()
  el('name-confirm').click()
  await flushPromises()
  return w
}
beforeEach(() => { calls.length = 0; release = null; listFails = false; localStorage.clear(); document.body.innerHTML = '' })

describe('the wait between the paper Confirm and the order', () => {
  it('control: Confirm saves the draft and then sends the order', async () => {
    const w = await openConfirm()
    el('paper-confirm-button').click()
    await flushPromises()
    release()
    await flushPromises()
    expect(orderPosts()).toHaveLength(1)
    w.unmount()
  })
  it('Cancel while the draft is being saved sends no order', async () => {
    const w = await openConfirm()
    el('paper-confirm-button').click()
    await flushPromises()
    el('paper-cancel').click()
    await flushPromises()
    release()
    await flushPromises()
    expect(orderPosts()).toHaveLength(0)
    w.unmount()
  })
  it('leaving the page while the draft is being saved sends no order', async () => {
    const w = await openConfirm()
    el('paper-confirm-button').click()
    await flushPromises()
    w.unmount()
    release()
    await flushPromises()
    expect(orderPosts()).toHaveLength(0)
  })
  it('a failed list read after the draft is saved says nothing about the order', async () => {
    const w = await openConfirm()
    listFails = true
    el('paper-confirm-button').click()
    await flushPromises()
    release()
    await flushPromises()
    expect(document.body.textContent).not.toContain('no order was placed')
    expect(w.findComponent(PaperConfirmDialog).exists()).toBe(true)
    w.unmount()
  })
  it('a blank name cannot be submitted from the paper name box', async () => {
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<p />' } }] })
    const w = mount(SaveDraftBar, { props: { legs: LEGS, shownName: 'Short Iron Condor' }, global: { plugins: [router] }, attachTo: document.body })
    await flushPromises()
    el('add-to-paper').click()
    await flushPromises()
    const input = el('name-input')
    input.value = '   '
    input.dispatchEvent(new Event('input'))
    await flushPromises()
    expect(el('name-confirm').disabled).toBe(true)
    w.unmount()
  })
})
