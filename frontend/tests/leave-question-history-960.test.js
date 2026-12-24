// Issue 960 (comments of 24 Dec): each history step is measured from the entry on screen, so one refusal returns to it. The browser
// behaviour itself is proved in e2e/leave-question-history.spec.ts; this pins the arithmetic.
import { describe, expect, it } from 'vitest'
import { anchorToScreen } from '@/router/screenAnchor'

function setup() {
  let at = 5
  let heard = null
  let after = null
  const seen = []
  const history = { listen: (fn) => { heard = fn; return () => {} } }
  anchorToScreen(history, { afterEach: (fn) => { after = fn } }, () => at)
  history.listen((_to, _from, info) => seen.push(info.delta))
  const press = (position, delta) => { at = position; heard('/x', '/y', { delta }) }
  return { press, arrived: (failure) => after({}, {}, failure), seen, set: (p) => { at = p } }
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
})
