// Issue 960 (comments of 24 Dec): each history step is measured from the entry on screen, so one refusal returns to it. The browser
// behaviour itself is proved in e2e/leave-question-history.spec.ts; this pins the arithmetic.
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { anchorToScreen } from '@/router/screenAnchor'

// real router failures: only vue-router can make one that isNavigationFailure recognises
async function failures() {
  const page = { render: () => null }
  const router = createRouter({ history: createMemoryHistory(), routes: ['/a', '/b', '/c'].map((path) => ({ path, component: page })) })
  await router.push('/a')
  const off = router.beforeEach(() => false)
  const aborted = await router.push('/b')
  off()
  const first = router.push('/b')
  const second = router.push('/c')
  const cancelled = await first
  await second
  return { aborted, cancelled }
}
const { aborted, cancelled } = await failures()

function setup() {
  let at = 5
  let heard = null
  let after = null
  let errored = null
  const seen = []
  const sent = [] // the history steps asked for
  const history = { listen: (fn) => { heard = fn; return () => {} }, go: (n) => sent.push(n) }
  anchorToScreen(history, { afterEach: (fn) => { after = fn }, onError: (fn) => { errored = fn } }, () => at)
  history.listen((_to, _from, info) => seen.push(info.delta))
  const press = (position, delta) => { at = position; heard('/x', '/y', { delta }) }
  return { press, arrived: (failure) => after({}, {}, failure), errored: () => errored(new Error('no page')), seen, sent, history, set: (p) => { at = p } }
}

describe('issue 960: a refused history step returns to the page on screen', () => {
  it('two Backs before an answer: the second step counts both', () => {
    const h = setup()
    h.arrived() // the builder, at 5
    h.press(4, -1)
    h.press(3, -1)
    expect(h.seen).toEqual([-1, -2])
  })
  it('a failed navigation does not move the anchor; a successful one does', () => {
    const h = setup()
    h.arrived()
    h.press(4, -1)
    h.arrived(new Error('aborted'))
    h.press(3, -1)
    h.arrived()
    h.press(4, 1)
    expect(h.seen).toEqual([-1, -2, 1])
  })
  it('before any navigation has finished the step is passed on as it is', () => {
    const h = setup()
    h.press(4, -1)
    expect(h.seen).toEqual([-1])
  })
  it('a press that ends without arriving sends the address back to the page on screen', () => {
    const h = setup()
    h.arrived()
    h.set(4) // a waiting Back moved here; the link press that replaced it is refused, or its page fails to download
    h.arrived(aborted)
    const report = vi.spyOn(console, 'error').mockImplementation(() => {})
    h.errored()
    expect(report).toHaveBeenCalledOnce() // still reported
    report.mockRestore()
    expect(h.sent).toEqual([1]) // once: the second ending finds it already sent
  })
  it('a replaced navigation moves nothing: the newer one decides', () => {
    const h = setup()
    h.arrived()
    h.set(4)
    h.arrived(cancelled)
    expect(h.sent).toEqual([])
  })
  it('a refused Back the router already sent back is not sent twice', () => {
    const h = setup()
    h.arrived()
    h.press(4, -1)
    h.history.go(1, false) // the router's own return; position still reads 4 until it lands
    h.arrived(aborted)
    expect(h.sent).toEqual([1])
  })
})
