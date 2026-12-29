// Issue 960: vue-router takes a refused Back / Forward back by the size of the LAST step. Once a newer press has replaced a waiting
// navigation (the leave question, an edit still waiting), that step is not the distance to the page on screen. So each step is
// measured from the entry the screen shows: a refusal then returns to it however many presses came before.
// A link press that replaces a waiting Back / Forward and is then refused (or fails to load) moves no history in vue-router: the
// address would stay on the entry that press had reached. So whenever a navigation ends without arriving, is not itself replaced
// by a newer one, and the router has not already sent the address back, it is sent back here.
import { isNavigationFailure, NavigationFailureType } from 'vue-router'
export function anchorToScreen(history, router, position = () => window.history.state?.position) {
  let shown = null // the history position of the page on screen
  const listen = history.listen
  let returned = false // the router has sent the address back since the last Back / Forward press (position() still lags behind)
  const go = history.go
  history.go = (...args) => {
    returned = true
    go(...args)
  }
  const restore = () => {
    const at = position()
    if (!returned && typeof shown === 'number' && typeof at === 'number' && at !== shown) history.go(shown - at, false)
  }
  history.listen = (fn) => listen((to, from, info) => {
    returned = false
    const at = position()
    fn(to, from, typeof shown === 'number' && typeof at === 'number' ? { ...info, delta: at - shown } : info)
  })
  router.afterEach((_to, _from, failure) => {
    if (!failure) shown = position()
    else if (!isNavigationFailure(failure, NavigationFailureType.cancelled)) restore()
  })
  router.onError((error) => {
    console.error(error) // a registered handler replaces the router's own console report
    restore()
  })
  return router
}
