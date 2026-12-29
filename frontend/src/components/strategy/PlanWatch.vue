<!-- P10 Wave 2 (ADR-330 (11), (13); ADR-008; ADR-003): the live "Plan watch" box. One row per trigger (profit target, loss stop, each
     adjustment rule, the Stops-panel index exits and leg stops): fires at / now / distance in rupees and percent / state. Every line,
     figure and reason is the server's (lib/planWatch, the one reader); this component only prints them with the app's rupee formatter.
     Refresh rides the host: it re-reads when `readTick` changes (the builder's book read, the Positions list read), but never
     sooner than PLAN_WATCH_MIN_READ_GAP_MS after the last read started, and never while one is unanswered (REQ-119 AC-3/AC-4).
     A slow or failed read after a good one keeps the last rows, marked updating / not current, with the server's as-of time. A figure the server sent as absent shows a dash and the reason, never 0.
     Decision support only: nothing here exits or places anything. -->
<template>
  <section v-if="!closed" ref="rootEl" class="rounded-lg border border-line bg-surface p-3 text-sm" data-testid="plan-watch" :data-currency="marked ? (notCurrent ? 'not_current' : 'updating') : 'current'" :data-compact="compact ? 'true' : 'false'" :data-strategy="strategyId">
    <h3 class="font-semibold" data-testid="plan-watch-title">Plan watch</h3>
    <!-- "Updating the numbers..." only ever sits over good rows (the mark under the table); with no good answer on screen a read in progress is "Loading" -->
    <template v-if="outcomeLoading && (view === null || (view.state !== 'ok' && updating))"></template><!-- Lane FB: nothing says "loading" while the builder's own outcome is still loading -->
    <p v-else-if="view !== null && view.state === 'not_read' && view.retrying" class="text-xs text-ink-muted" data-testid="plan-watch-updating">{{ UPDATING_TEXT }}</p><!-- FJ r3 (W-03): a not_read row is asked again by its host; until then it is "updating", never "not available" -->
    <p v-else-if="view === null || (view.state !== 'ok' && updating)" class="text-xs text-ink-muted" data-testid="plan-watch-loading">{{ LOADING_TEXT }}</p>
    <p v-else-if="view.state !== 'ok'" class="text-xs text-ink-muted" data-testid="plan-watch-message">{{ view.text }}</p>
    <template v-else>
      <p v-if="view.planState === 'no_plan'" class="text-ink-muted" data-testid="plan-watch-no-plan">{{ view.noPlanText }}</p>
      <p v-if="view.pausedText" class="text-ink-muted" data-testid="plan-watch-paused">{{ view.pausedText }}</p>
      <!-- REQ-165 AC-6: the plan lines are the background worker's check. Not watching / no check of the strategy as it is now: the server's sentences -->
      <p v-if="notWatchedText" class="text-xs text-ink-muted" data-testid="plan-watch-not-watched">{{ notWatchedText }}</p>
      <p v-if="view.notCheckedText" class="text-xs text-ink-muted" data-testid="plan-watch-not-checked">{{ view.notCheckedText }}</p>
      <p v-if="view.empty && view.planState === 'planned' && !view.monitoring && !view.notCheckedText" class="text-ink-muted" data-testid="plan-watch-empty">{{ EMPTY_TEXT }}</p>
      <table v-if="view.planLines.length" class="pw-table mt-1 w-full" data-testid="plan-watch-plan">
        <thead><tr class="text-left text-xs text-ink-muted"><th scope="col">Trigger</th><th scope="col">Fires at</th><th scope="col">Now</th><th scope="col">Distance</th><th scope="col">State</th></tr></thead>
        <tbody>
          <tr v-for="l in view.planLines" :key="l.key" class="align-top" :class="{ 'opacity-60': marked }" data-testid="plan-watch-line" :data-key="l.key" :data-state="l.state">
            <td data-testid="pw-label">{{ l.label }}</td>
            <td class="tabular-nums" data-col="Fires at" data-testid="pw-fires">{{ shown(l, l.firesAt) }}</td>
            <td class="tabular-nums" data-col="Now" data-testid="pw-now">{{ stale ? NO_FIGURE : shown(l, l.now) }}</td>
            <td class="tabular-nums" data-col="Distance" data-testid="pw-distance">{{ stale ? NO_FIGURE : distanceText(l) }}</td>
            <td data-testid="pw-state">{{ planStateText(l) }}<span v-if="reasonOf(l)" class="block text-xs text-ink-muted" data-testid="pw-reason">{{ reasonOf(l) }}</span><span v-if="nextOf(l)" class="block text-xs text-ink-muted" data-testid="pw-next">{{ nextOf(l) }}</span></td>
          </tr>
        </tbody>
      </table>
      <template v-if="view.armedLines.length">
        <p v-if="view.armedHeading" class="mt-2 text-xs font-medium text-ink-muted" data-testid="plan-watch-armed-heading">{{ view.armedHeading }}</p>
        <table class="pw-table mt-1 w-full" data-testid="plan-watch-armed">
          <tbody>
            <tr v-for="l in view.armedLines" :key="l.key" class="align-top" :class="{ 'opacity-60': marked }" data-testid="plan-watch-line" :data-key="l.key" :data-state="l.state">
              <td data-testid="pw-label">{{ unread && l.labelNoPrice ? l.labelNoPrice : l.label }}</td>
              <td class="tabular-nums" data-col="Fires at" data-testid="pw-fires">{{ shown(l, l.firesAt) }}</td>
              <td class="tabular-nums" data-col="Now" data-testid="pw-now">{{ unread ? NO_FIGURE : shown(l, l.now) }}<span v-if="!unread && l.now !== null && l.nowAt" class="block text-xs text-ink-muted" data-testid="pw-now-at">{{ l.nowAt }}</span></td>
              <td class="tabular-nums" data-col="Distance" data-testid="pw-distance">{{ unread ? NO_FIGURE : distanceText(l) }}</td>
              <td data-testid="pw-state">{{ armedStateText(l) }}<span v-if="l.state !== 'price_unseen' && reasonOf(l)" class="block text-xs text-ink-muted" data-testid="pw-reason">{{ reasonOf(l) }}</span><span v-if="nextOf(l)" class="block text-xs text-ink-muted" data-testid="pw-next">{{ nextOf(l) }}</span></td>
            </tr>
          </tbody>
        </table>
      </template>
      <!-- ONE slot under the rows: the as-of line, or in its place the "updating / not current" mark (no layout shift per read) -->
      <p v-if="marked || ((!compact || view.monitoring) && view.asOfText)" class="mt-1 text-xs text-ink-muted" data-testid="plan-watch-as-of">
        <span v-if="marked" data-testid="plan-watch-marked" :data-mark="notCurrent ? 'not_current' : 'updating'">{{ markedLine }}</span>
        <template v-else>{{ view.asOfText }}</template>
      </p>
    </template>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, nextTick, ref, watch } from 'vue'
import { PLAN_WATCH_COMPACT_READ_GAP_MS, PLAN_WATCH_MIN_READ_GAP_MS, readPlanWatch } from '@/lib/planWatch'
import { cancelPlanWatchRead, submitPlanWatchRead } from '@/lib/planWatchQueue'
import { rupeesText } from '@/lib/displayFormat'
import { CHECK_STALE_TEXT } from '@/lib/sharedStateText'
import { PAPER_NO_FIGURE } from '@/lib/paperList'
import { saveStamp, savedSince } from '@/lib/planSaveClock'

// strategyId: the saved strategy. readTick: the host's own change signal (its last good book read); stale: the host says its last
// read failed, so every price-derived figure is paused (the one not-live wording of priceState). compact: the Positions row layout.
const props = defineProps({
  strategyId: { type: [Number, String], required: true },
  readTick: { type: null, default: null },
  stale: { type: Boolean, default: false },
  compact: { type: Boolean, default: false },
  // Lane Y item 2 (Lane H's batch route): when the host passes `view` (null while its one batch read is out) this box reads nothing itself
  view: { type: Object, default: undefined },
  outcomeLoading: { type: Boolean, default: false }, // the host's own outcome is still loading: no "Loading the rule check..." line yet
  unwatched: { type: Boolean, default: false }, // REQ-115 AC-6: the host's monitoring answer says the worker is not watching this trade
  closed: { type: Boolean, default: false }, // UX-A06: a settled or closed trade: a calm fact, nothing is read
})
const NO_FIGURE = PAPER_NO_FIGURE
// new wording, pending owner read (27 Nov 2026): a FIRST read is queued or in flight (no catalogue or label had it)
const LOADING_TEXT = 'Loading the rule check...'
// new wording, pending owner read (28 Nov 2026): UX-A06 a closed trade
const EMPTY_TEXT = 'Nothing to watch yet.'
const UPDATING_TEXT = 'Updating the numbers...' // the one existing "updating" wording (LegList); REQ-119 AC-4
const STATE_TEXT = { watching: 'Watching', fired: 'Fired', not_applicable: 'Not applicable', not_computable: 'Not checked', paused: 'Paused' }
// ADR-340 (PROPOSED, pending owner read): the monitor claims the stop, or its claim cannot be read, and no live price is shown.
// The server sends the sentence with the line; this copy serves only when this screen's own read has failed
const MAY_ACT_TEXT = 'Cannot show live price. Your stop may still act.'
// the host's read or this box's own later read failed: an armed line's claim and price are no longer known
const unread = computed(() => props.stale || notCurrent.value)
// an armed stop's words are the server's (the monitor's claim). After a failed read the claim is not readable here: neither
// "Watching" nor "Paused" is said
const armedStateText = (l) => {
  if (l.state === 'fired' || l.state === 'not_applicable') return STATE_TEXT[l.state]
  if (unread.value) return MAY_ACT_TEXT
  return l.state === 'price_unseen' ? l.reason || MAY_ACT_TEXT : STATE_TEXT[l.state]
}
// issue 627: a plan line is the worker's; it never reads "Watching" while the worker is not watching the trade
const planStateText = (l) => STATE_TEXT[props.unwatched && l.state === 'watching' ? 'paused' : l.state]
// The host that says `unwatched` already prints this trade's monitoring badge and reason: the box then adds only the badge words, and only
// when it has no plan line to show; without such a host it prints both.
const notWatchedText = computed(() => {
  const m = view.value?.monitoring
  if (!m) return null
  if (!props.unwatched) return [m.badgeText, m.reasonText].filter(Boolean).join('. ')
  return view.value.planLines.length ? null : m.badgeText
})

// view: the last answer worth showing (null before the first). A slow read (`updating`) or a failed one after a good answer
// (`notCurrent`) keeps the last good rows, marked, with the server's own as-of time; the first-load / not-available states stay
// for a screen that never had an answer.
const own = ref(null) // the box's own last good answer
// Lane Y item 2 (Lane H's batch route): a host that passes `view` (null while its ONE batch read is out) feeds this box;
// then the box reads nothing itself (no queue, no timer); without it the box reads as before
const hosted = () => props.view !== undefined
const view = computed(() => (hosted() ? props.view : own.value))
const updating = ref(false)
const notCurrent = ref(false)
const marked = computed(() => view.value?.state === 'ok' && (updating.value || notCurrent.value))
const markedLine = computed(() => [notCurrent.value ? CHECK_STALE_TEXT : UPDATING_TEXT, view.value?.asOfText].filter(Boolean).join(' '))
let seq = 0
let reading = false // one request at a time per box: asks while it is unanswered are folded into ONE catch-up read (no stacking)
let queued = false // this box has a read waiting in the page queue (lib/planWatchQueue): a second ask is folded into it
let again = false
let againNow = false
let lastStart = null
let lastAnswer = null
let timer = null
let gone = false
const rootEl = ref(null)
const onScreen = ref(!props.compact || typeof IntersectionObserver === 'undefined') // no observer: treat as visible
const tabShown = ref(typeof document === 'undefined' || document.visibilityState === 'visible')
const active = () => !props.compact || (onScreen.value && tabShown.value)
const queueKey = Symbol('plan-watch-box')
let observer = null

// The builder's full box keeps the 15 s gap from the last START; a compact Positions row waits 60 s from its last ANSWER. Every read of
// every box goes through the one page queue (one in flight; compact reads also page-gapped; the full box goes first).
const gapMs = () => (props.compact ? PLAN_WATCH_COMPACT_READ_GAP_MS : PLAN_WATCH_MIN_READ_GAP_MS)
const lastMark = () => (props.compact ? lastAnswer : lastStart)

function clearTimer() { if (timer !== null) { clearTimeout(timer); timer = null } }
function drop() { clearTimer(); if (queued) { cancelPlanWatchRead(queueKey); queued = false; updating.value = false } }

function ask(now) {
  if (gone || hosted() || props.closed || !active()) return // a host-fed box never reads; a closed trade reads nothing
  if (reading) { again = true; againNow = againNow || now; return }
  if (queued) return // coalesced: one queued read per box
  const wait = now || lastMark() === null ? 0 : lastMark() + gapMs() - Date.now()
  if (wait > 0) {
    if (timer === null) timer = setTimeout(() => { timer = null; ask(true) }, wait)
    return
  }
  clearTimer()
  queued = true
  updating.value = true // rows stay, marked "Updating the numbers..." while the read waits in the queue or is in flight
  submitPlanWatchRead(queueKey, props.compact ? 'compact' : 'full', run)
}
async function run() {
  queued = false
  reading = true
  lastStart = Date.now()
  const mine = ++seq
  const id = props.strategyId
  const stamp = saveStamp(id)
  updating.value = true
  try {
    const v = await readPlanWatch(id)
    if (gone || mine !== seq) return // unmounted, or the strategy changed meanwhile: the answer is ignored
    if (savedSince(id, stamp)) { again = true; againNow = true; return } // began before a save: dropped, a fresh read follows (plan-save-1127)
    if (v.state === 'superseded') return
    if (view.value?.state === 'ok' && (v.state === 'failed' || v.state === 'unavailable')) { notCurrent.value = true; return }
    own.value = v
    notCurrent.value = false
  } finally {
    reading = false
    lastAnswer = Date.now()
    if (!gone) updating.value = false
    if (!gone && again) { const now = againNow; again = false; againNow = false; ask(now) }
    else if (!gone && props.compact) ask(false) // the next compact read is due 60 s after this answer
  }
}
function syncActive() {
  if (gone) return
  if (active()) ask(false)
  else drop()
}
function onVisibility() { tabShown.value = document.visibilityState === 'visible'; syncActive() }
onMounted(() => {
  if (props.compact) {
    document.addEventListener('visibilitychange', onVisibility)
    tabShown.value = document.visibilityState === 'visible'
    observe()
  }
  ask(true)
})
// F2 (W-29 step 57): a closed trade draws no box at all; if it is drawn later (the trade opens again) the box is watched from then on
function observe() {
  if (observer || gone || typeof IntersectionObserver === 'undefined' || !rootEl.value) return
  observer = new IntersectionObserver((entries) => {
    const last = entries[entries.length - 1]
    if (last) { onScreen.value = last.isIntersecting; syncActive() }
  })
  observer.observe(rootEl.value)
}
watch(() => props.closed, async (isClosed) => {
  if (isClosed) { if (observer) { observer.disconnect(); observer = null } return }
  await nextTick()
  if (props.compact) observe()
  ask(true)
})
onBeforeUnmount(() => {
  gone = true
  clearTimer()
  cancelPlanWatchRead(queueKey)
  if (observer) observer.disconnect()
  if (props.compact) document.removeEventListener('visibilitychange', onVisibility)
})
watch(() => props.strategyId, () => {
  own.value = null; notCurrent.value = false; seq++
  clearTimer()
  if (queued) { cancelPlanWatchRead(queueKey); queued = false }
  lastAnswer = null; lastStart = null
  ask(true)
})
// a plan save of this strategy was stored: the rows stay marked "Updating" and a read that starts AFTER the save is made at once
watch(() => saveStamp(props.strategyId), () => { if (hosted()) return; updating.value = true; ask(true) })
watch(() => props.readTick, (t, old) => { if (t !== old) ask(false) })

// the server's figure as text in the line's unit: rupees with Indian grouping; index points and percent as sent; null is a dash
const shown = (l, v) => {
  if (v === null) return NO_FIGURE
  if (l.unit === 'pnl_rupees' || l.unit === 'option_price') return rupeesText(v)
  if (l.unit === 'index_points') return `${rupeesText(v).replace('₹', '')} pts`
  if (l.unit === 'percent') return `${v}%`
  return v
}
const distanceText = (l) => {
  if (l.distanceRs === null && l.distancePct === null) return NO_FIGURE
  const rs = l.distanceRs === null ? '' : shown(l, l.distanceRs)
  const pct = l.distancePct === null ? '' : `${l.distancePct}%`
  return rs && pct ? `${rs} (${pct})` : rs || pct
}
// A not-checked line shows the server's own sentence and its next step, placed, never composed. When the line's label already carries the
// sentence ("Stop: not being checked: <what_happened>") it is not repeated: only the next step goes under it.
// TR-071: a host with a failed read says the paused sentence once for the page; no line repeats it (its figures are dashes)
const reasonOf = (l) => (props.stale || (l.reason && l.label.includes(l.reason)) ? null : l.reason)
const nextOf = (l) => (props.stale ? null : l.reasonNext)
</script>

<style scoped>
/* Phone: five columns of rupee figures are wider than the screen, so each trigger is a small block: name and State on top,
   the three figures under it, each with its column's own words. 640 px and wider: the table as before. */
@media (max-width: 639px) {
  .pw-table, .pw-table tbody { display: block; }
  .pw-table thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .pw-table tr { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); column-gap: 0.5rem; padding: 0.25rem 0; border-bottom: 1px solid var(--color-line); }
  .pw-table td { min-width: 0; overflow-wrap: anywhere; }
  .pw-table td[data-testid='pw-label'] { grid-area: 1 / 1 / 2 / 3; font-weight: 500; }
  .pw-table td[data-testid='pw-state'] { grid-area: 1 / 3; }
  .pw-table td[data-col] { grid-row: 2; }
  .pw-table td[data-col]::before { content: attr(data-col); display: block; font-size: 0.75rem; opacity: 0.7; }
}
</style>
