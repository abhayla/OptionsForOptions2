// Issue 960: the trip to the Option Chain holds what the builder shows (ADR-329 (1)), so a leg edit still waiting for its reply
// would be lost with no word. The trip waits for it. A refused edit keeps the builder, where its sentence is; the next click
// leaves. A newer navigation wins over a waiting one. The page's OWN address writes (a Save naming the strategy) are not newer
// navigations: the router cancels the waiting trip for one, so `replace` starts the trip again once the address is written.
import { inject } from 'vue'
import { matchedRouteKey, onBeforeRouteLeave, onBeforeRouteUpdate, useRouter } from 'vue-router'
import { CHAIN_ROUTE } from '@/composables/useLeaveBuilder'

/** The page's router. `holdForEdits` MUST be called before useLeaveBuilder: guards run in the order registered. */
export function useTripRouter() {
  const router = useRouter()
  let latest = 0 // the user's newest navigation: an older waiting trip is off
  let trip = null // { to, refused }: the chain trip now waiting
  let writing = null // the last address `replace` wrote

  function holdForEdits({ waiting, settled, refused }) {
    if (!inject(matchedRouteKey, null)) return // a page mounted directly (unit tests) has no route to leave
    onBeforeRouteUpdate((to) => { // the user went elsewhere on this page
      if (to.fullPath === writing) return
      latest += 1
      trip = null
    })
    onBeforeRouteLeave(async (to) => {
      const mine = ++latest
      trip = null
      if (to.name !== CHAIN_ROUTE || !waiting()) return true
      trip = { to: to.fullPath, refused }
      await settled()
      if (mine === latest) trip = null
      return mine === latest && !refused()
    })
  }

  function replace(location) {
    const cut = trip
    if (!cut) return router.replace(location)
    const before = latest
    writing = router.resolve(location).fullPath
    return router.replace(location).then((failure) => {
      if (before === latest && !cut.refused()) void router.push(cut.to)
      return failure
    })
  }

  return { ...router, replace, holdForEdits }
}
