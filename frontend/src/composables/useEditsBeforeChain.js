// Issue 960: leaving the builder would drop a leg edit still waiting for its reply with no word. EVERY leave waits for it, and only
// then runs the leave guard (useLeaveBuilder), so the user gets what they would get had the edit already landed: the Option Chain
// trip holds the landed legs (ADR-329 (1)); any other page asks when the legs are now unsaved (ADR-329 (2)). A refused edit, or one
// whose request timed out (services/api.js), keeps the builder, where its sentence is; the next click leaves. A newer navigation
// wins over a waiting one. The page's OWN address writes (a Save naming the strategy) are not newer navigations: the router
// cancels the waiting leave for one, so `replace` starts it again once the address is written. A leave that failed is over.
// Every page's code is downloaded on first use, and the router downloads it AFTER the leave guards. So this guard downloads it
// first: what the user changes meanwhile is on screen (or waiting) when the edits are waited for and the leave guard reads it.
import { inject, onBeforeUnmount } from 'vue'
import { isNavigationFailure, loadRouteLocation, matchedRouteKey, NavigationFailureType, onBeforeRouteLeave, onBeforeRouteUpdate, useRouter } from 'vue-router'
import { BUILDER_ROUTES } from '@/composables/useLeaveBuilder'

/** The page's router. `holdForEdits` MUST be called before useLeaveBuilder: guards run in the order registered. */
export function useTripRouter() {
  const router = useRouter()
  let latest = 0 // the user's newest navigation: an older waiting trip is off
  let trip = null // { to, refused }: the leave now waiting
  let writing = null // the last address `replace` wrote

  /** `refused()` is the sentence of the last refused edit, or null. */
  function holdForEdits({ waiting, settled, refused }) {
    if (!inject(matchedRouteKey, null)) return // a page mounted directly (unit tests) has no route to leave
    const wentElsewhere = (to) => {
      if (to.fullPath === writing) return
      latest += 1
      trip = null
    }
    onBeforeRouteUpdate(wentElsewhere) // the user went elsewhere on this page
    // a link to the address already on screen runs no guard, yet the router drops the waiting leave for it
    onBeforeUnmount(router.afterEach((to, _from, failure) => {
      if (isNavigationFailure(failure, NavigationFailureType.duplicated)) wentElsewhere(to)
    }))
    onBeforeRouteLeave(async (to) => {
      const mine = ++latest
      trip = null
      if (BUILDER_ROUTES.includes(to.name)) return true // the builder's other name is not a leave
      const before = refused() // a sentence already on screen at the click does not stop it
      let waited = false
      const stopped = () => { const now = refused(); return now !== null && (waited || now !== before) }
      trip = { to: to.fullPath, refused: stopped }
      try {
        await loadRouteLocation(to) // throws when the page's code fails to download
        if (mine === latest && waiting()) {
          waited = true
          await settled()
        }
      } catch (failed) {
        if (mine === latest) throw failed
      } finally {
        if (mine === latest) trip = null // however it ended: a later address write must not take the user there
      }
      // overtaken by a newer navigation: never answered, so this one can no longer move the history
      return mine === latest ? !stopped() : new Promise(() => {})
    })
  }

  function replace(location) {
    const cut = trip
    if (!cut) return router.replace(location)
    const before = latest
    writing = router.resolve(location).fullPath
    return router.replace(location).then((failure) => {
      if (before === latest && !cut.refused()) router.push(cut.to).catch(() => {}) // as a link click: a failed download stays here
      return failure
    })
  }

  return { ...router, replace, holdForEdits }
}
