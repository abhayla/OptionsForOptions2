// Lane Y item 1 (REQ-115 AC-4/AC-6, REQ-049 line 38, REQ-165, domain-model line 71; ADR-330 (58)): whether the worker is watching a
// running trade. ONE read of GET /monitoring-state; every sentence comes from the server. Nothing is decided here except
// fail closed: a read that failed, an id the answer does not name, or a status other than "active" is NOT healthy.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import api from '@/services/api'

// TR-051: this is time ADDED to the 2 minutes the server waits for the worker's beat (REQ-115 AC-6), so it is short
export const MONITORING_REFRESH_MS = 10000
export const MONITORING_MAX_AGE_MS = 90000 // an answer older than this is not used
// ADR-340 (PROPOSED): the "watcher is running" line is dropped this long after the last answer that carried it
export const MONITORING_LINE_MAX_AGE_MS = 3 * MONITORING_REFRESH_MS
// pending owner read: the words used only when the server could not answer at all
export const MONITORING_UNREAD_BADGE = 'Monitoring paused'
export const MONITORING_UNREAD_HEALTH = 'Health unknown'
export const MONITORING_UNREAD_REASON = 'Could not read whether this trade is being watched.'

/** The reply as a Map id -> entry, or null when it is not our shape (never a guessed "fine"). */
export function readMonitoring(data) {
  const rows = data?.strategies
  if (!Array.isArray(rows)) return null
  const out = new Map()
  for (const r of rows) if (r && Number.isInteger(r.strategy_id)) out.set(r.strategy_id, r)
  return out
}

/** The entry one badge prints: the server's, or the fail-closed one (read failed / id not named / status not "active"). */
export function entryFor(map, id, failed = false) {
  const e = failed ? undefined : map?.get(id) // a failed or old read overrides every cached entry (never a stale "active")
  if (e && e.watch_state === 'active') return e
  if (e) return { ...e, watch_state: 'paused', badge_text: e.badge_text || MONITORING_UNREAD_BADGE, health_text: e.health_text || MONITORING_UNREAD_HEALTH, reason_text: e.reason_text || MONITORING_UNREAD_REASON }
  return { watch_state: 'paused', strategy_id: id, reason: failed ? 'unreadable' : 'not_listed', badge_text: MONITORING_UNREAD_BADGE, health_text: MONITORING_UNREAD_HEALTH, reason_text: MONITORING_UNREAD_REASON, since_text: null }
}

/** issue 627: true while the worker does not check this trade's rules (no answer yet = it does not). ADR-362 (6): a trade paused
 *  only because none of its exits can run now still has its other rules checked, as the server says (`rules_checked`). */
export const rulesUnwatched = (e) => e?.watch_state !== 'active' && e?.rules_checked !== true

/** The page's one read, repeated on a timer; `loaded` is false until the first answer (nothing is shown before it). */
export function useMonitoringState(idsOf) {
  const ids = computed(() => [...new Set(idsOf())].filter((i) => Number.isInteger(i)).sort((a, b) => a - b))
  const inflight = ref(0)
  const map = ref(null)
  const failed = ref(false)
  const loaded = ref(false)
  const okAt = ref(0)
  // the server's "watcher is running" sentence from the NEWEST read only; anything else is null (nothing is said)
  const watcherLine = ref(null)
  let seq = 0
  let expiry = null
  let saidSeq = 0 // the read the printed line came from
  let saidAt = 0
  const sayLine = (text) => {
    clearTimeout(expiry)
    watcherLine.value = typeof text === 'string' && text.trim() !== '' ? text : null
    if (watcherLine.value !== null) expiry = setTimeout(() => { watcherLine.value = null }, MONITORING_LINE_MAX_AGE_MS)
  }
  // one read's answer for the line: only the newest read may put it up; a failed or silent read newer than the one it came
  // from takes it down, even while a still newer read is out
  const heard = (mine, text) => {
    const says = typeof text === 'string' && text.trim() !== ''
    if (says && mine === seq) { saidSeq = mine; saidAt = Date.now(); sayLine(text) } else if (!says && mine > saidSeq) sayLine(null)
  }
  // a sleeping tab runs no timer: when it is seen again the clock decides
  const onSeen = () => { if (watcherLine.value !== null && Date.now() - saidAt >= MONITORING_LINE_MAX_AGE_MS) sayLine(null) }
  let timer = null
  let gone = false
  const refresh = async () => {
    const mine = ++seq
    if (ids.value.length === 0) { sayLine(null); map.value = new Map(); failed.value = false; okAt.value = Date.now(); loaded.value = true; return }
    inflight.value++
    try {
      const body = (await api.get('/monitoring-state', { params: { ids: ids.value.join(',') } })).data
      const m = readMonitoring(body)
      if (gone) return
      heard(mine, m === null ? null : body.watcher_line)
      if (m === null) failed.value = true
      else { map.value = m; failed.value = false; okAt.value = Date.now() }
    } catch {
      if (!gone) failed.value = true
      if (!gone) heard(mine, null)
    }
    inflight.value--
    loaded.value = true
  }
  watch(() => ids.value.join(','), () => { sayLine(null); if (loaded.value) refresh() }) // the line was about the old set
  onMounted(() => { refresh(); timer = setInterval(refresh, MONITORING_REFRESH_MS); document.addEventListener('visibilitychange', onSeen) })
  onBeforeUnmount(() => { gone = true; clearInterval(timer); clearTimeout(expiry); document.removeEventListener('visibilitychange', onSeen) })
  const entryOf = (id) => (loaded.value && !(inflight.value > 0 && !map.value?.has(id) && !failed.value) ? entryFor(map.value, id, failed.value || map.value === null || Date.now() - okAt.value > MONITORING_MAX_AGE_MS) : null)
  const asking = computed(() => ids.value.length > 0)
  return { loaded, failed, entryOf, refresh, entries: computed(() => map.value), watcherLine, asking }
}
