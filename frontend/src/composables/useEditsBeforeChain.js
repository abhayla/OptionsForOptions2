// Issue 960: the trip to the Option Chain holds what the builder shows (ADR-329 (1)), so a leg edit still waiting for its reply
// would be lost with no word. The trip waits for it. A refused edit keeps the builder, where its sentence is; the next click
// leaves. A newer navigation wins over a waiting one. MUST be called before useLeaveBuilder: guards run in the order registered.
import { inject } from 'vue'
import { matchedRouteKey, onBeforeRouteLeave } from 'vue-router'
import { CHAIN_ROUTE } from '@/composables/useLeaveBuilder'

export function useEditsBeforeChain({ waiting, settled, refused }) {
  let latest = 0
  if (!inject(matchedRouteKey, null)) return // a page mounted directly (unit tests) has no route to leave
  onBeforeRouteLeave(async (to) => {
    const mine = ++latest
    if (to.name !== CHAIN_ROUTE || !waiting()) return true
    await settled()
    return mine === latest && !refused()
  })
}
