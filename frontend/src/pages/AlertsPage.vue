<!-- W-117 (REQ-009 AC-6; ADR-114, ADR-003): the Alerts pages - Active, History, Notification settings.
     ADR-330 (3), (4): Active lists exactly the server's unanswered actionable alerts (GET /alerts/active), the same read the header
     bell counts; opening it writes nothing. Each row: "Fired at HH:MM", "no longer true since HH:MM" when set, one button per server
     answer. The alert only informs and asks: it never exits by itself. History = the answered rows (GET /alerts/answered) plus D-22 /
     D-71 every fired stop and every expiry settlement (GET /paper/alerts/records). Notification settings stays an honest empty state. -->
<script setup>
import MonitoringBadge from '@/components/common/MonitoringBadge.vue'
import { useMonitoringState } from '@/lib/monitoringState'
import { EXIT_DONE_TEXT } from '@/lib/usePaperExit'
import ListLoadFailed from '@/components/common/ListLoadFailed.vue'
import { KIND_UNREAD_LINE, NOT_SENT_LINE, isActionableKind, isRealKind, recordLineOf, rowLineOf } from '@/lib/positionKind'
import PageHeader from '@/components/common/PageHeader.vue'
import EmptyState from '@/components/states/EmptyState.vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ErrorMessage from '@/components/common/ErrorMessage.vue'
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'
import { istHm, istTime } from '@/lib/displayFormat'
import { plainName } from '@/lib/saveDraft'
import { NEUTRAL_PARTS } from '@/services/api'
import { builderLinkOf } from '@/lib/strategyLinks'
import { STILL_LOADING_TEXT, useStillLoading } from '@/lib/useStillLoading'
import { RECORDS_EMPTY, PAPER_ALERTS_EMPTY, activeAlerts, alertHistory, answerAlert, dropActive, loadAlertHistory, loadPaperRecords, paperRecords, readActive, takeActive } from '@/lib/paperAlerts'

// U23: the title shows once; an older stored body still opens with it, so that repeat is dropped (display only)
const alertBody = (a) => (a.body.startsWith(`${a.title}: `) ? a.body.slice(a.title.length + 2) : a.body)

const NO_CHANNELS = 'No notification channels are set up yet.'

const route = useRoute()
const router = useRouter()
const isActive = computed(() => route.path.endsWith('/active'))
// the third tab is the one that is neither Active nor Notification settings (no path literal: ADR-066's scan)
const isRecords = computed(() => !isActive.value && !route.path.endsWith('/notification-settings'))
const line = computed(() => (route.path.endsWith('/notification-settings') ? NO_CHANNELS : isRecords.value ? RECORDS_EMPTY : PAPER_ALERTS_EMPTY))
// issue 758 (ADR-330 (3)(b)): History is ONE list, newest first: an answered alert by when it fired, a record by its own time
const historyRows = computed(() => [
  ...alertHistory.items.map((h) => ({ key: `h${h.id}`, at: Date.parse(h.fired_at) || 0, h })),
  ...paperRecords.records.map((r, n) => ({ key: `${r.kind}${n}`, at: Date.parse(r.at) || 0, r })),
].sort((a, b) => b.at - a.at))

// the server's reason for a refused answer, per alert id; the row stays
const answerError = ref({})
const busy = ref(false)
const exitCode = 'exit'
const LEG_CLOSED_LINE = 'The leg of this stop is already closed.' // pending owner read
// W2-B (ADR-330 (3), (12), (78)(b)): Exit opens the ONE shared paper exit confirmation (the Paper list's door: usePaperExit gate +
// PaperConfirmDialog + the one addToPaper post) for that strategy, here on this page. Nothing exits before the user confirms in it,
// and the alert is answered only when that exit order is accepted: Cancel, a refusal or an unknown result leave it open.
const exitFor = ref(null)
const exitDone = ref('') // the done line of the last exit stored from this page (a real one says it was not sent to Zerodha); cleared when a new Exit opens
const exitAlert = ref(null) // the alert the open door belongs to
const exitLeg = ref(null) // a reached leg stop: the one contract the door offers; an index exit: the open ones; null = all
// #761 (ADR-330 (3), (12); ADR-019): one open exit at a time, from the click until the door's dialog ends or the door says it will not
// open one. A second Exit would replace the door and lose the first exit's answer, or offer the same legs again.
const exitOpen = ref(false)
/** The door's dialog ended. `why` (#762): the sentence of a dialog the page itself closed (or the done line); a Cancel has none. */
function exitClosed(why) {
  exitFor.value = null
  exitOpen.value = false
  if (why) exitDone.value = why
}

// P7 (ADR-330 (2)(b), (33)): a side_closed row. "Add the legs again" stores add_legs then opens that strategy's builder (the builder
// cannot be told a side: it shows the strategy and the server's notice). "Confirm the new shape" first shows the server's sentence
// naming the shape that remains (the row's own text); only its Confirm stores confirm_new_shape; Cancel stores nothing and the row stays asking.
const confirming = ref(null) // the alert id whose confirmation sentence is showing
const isSideClosed = (a) => a.kind === 'side_closed'
// Owner 28 Nov (withdraws ADR-330 (64)): "Exit the position" for a paper OR a real position (a real one only stores a record, nothing is
// sent to Zerodha); the server leaves it out for unknown / none, and this re-checks (fail closed)
const answersOf = (a) => (a.answers ?? []).filter((x) => x.code !== exitCode || isActionableKind(a))
const kindLineOf = (a) => (isRealKind(a) ? rowLineOf(a) : isActionableKind(a) || a.position_kind === 'none' ? null : a.position_kind_text || KIND_UNREAD_LINE)
// a real alert says it is not sent: before the answer (the Exit button's own note) and after it (the stored record's line)
const recordLineOfAlert = (a) => (isRealKind(a) ? recordLineOf(a) : null)
const notSentNote = (a) => (isRealKind(a) && (a.answers ?? []).some((x) => x.code === exitCode) ? NOT_SENT_LINE : null)

// REQ-115 AC-6 (issue 627): an open alert's trade that the worker is not watching says so, once per trade
const monitoring = useMonitoringState(() => (isActive.value ? activeAlerts.alerts.map((a) => a.strategy_id) : []))
const firstOfTrade = (a) => activeAlerts.alerts.find((x) => x.strategy_id === a.strategy_id)?.id === a.id

async function answer(a, code) {
  if (busy.value) return
  if (isSideClosed(a) && code === 'confirm_new_shape' && confirming.value !== a.id) {
    if (typeof a.text !== 'string' || a.text === '') { // no sentence from the server: store nothing (fail closed)
      answerError.value = { ...answerError.value, [a.id]: NEUTRAL_PARTS }
      return
    }
    answerError.value = { ...answerError.value, [a.id]: null }
    confirming.value = a.id
    return
  }
  confirming.value = null
  if (code === exitCode && isActionableKind(a)) {
    if (exitOpen.value) return
    exitOpen.value = true
    answerError.value = { ...answerError.value, [a.id]: null }
    exitDone.value = ''
    exitFor.value = null
    await nextTick()
    exitAlert.value = a.id
    exitLeg.value = a.exit_leg ?? a.exit_open_legs ?? null
    exitFor.value = String(a.strategy_id)
    return
  }
  await store(a, code)
}

/** The exit order of the open door was accepted: now the alert is answered (ADR-330 (78)(b)). */
function exitPlaced() {
  const id = exitAlert.value
  exitAlert.value = null
  const a = activeAlerts.alerts.find((x) => x.id === id) ?? (id === null ? null : { id })
  if (a) void store(a, exitCode, true)
}

/** An exit whose reply was lost reads as stored: the server answered that alert with it, so only the list is read again (never the open door's alert). */
async function exitReadStored() {
  try {
    takeActive(await readActive())
  } catch (err) {
    dropActive(err)
  }
}

async function store(a, code, afterExit = false) {
  busy.value = true
  answerError.value = { ...answerError.value, [a.id]: null }
  try {
    await answerAlert(a.id, code)
  } catch (e) {
    // after an accepted exit the shared "no order was placed" parts would be false: say what is true, in sentences the app already has
    const parts = afterExit
      ? { text: `${EXIT_DONE_TEXT}. ${(e?.parts ?? NEUTRAL_PARTS).what_happened}` }
      : e?.parts ?? NEUTRAL_PARTS
    answerError.value = { ...answerError.value, [a.id]: parts }
    busy.value = false
    // ADR-330 (3): a refusal 404 / 409 means the server's list moved on (answered elsewhere, gone): re-read Active at once so the row and bell follow it
    if (e?.status === 404 || e?.status === 409) {
      try {
        takeActive(await readActive())
      } catch (err) {
        dropActive(err)
      }
    }
    return
  }
  busy.value = false
  if (isSideClosed(a) && code === 'add_legs') {
    const to = builderLinkOf(a.strategy_id)
    if (to) router.push(to)
    return
  }
}

async function loadTab() {
  if (isRecords.value) { await Promise.all([loadAlertHistory(), loadPaperRecords()]); return }
  if (!isActive.value) return
  try {
    takeActive(await readActive())
  } catch (e) {
    dropActive(e)
  }
}
const stillLoading = useStillLoading(() => (isActive.value ? !activeAlerts.loaded : !alertHistory.loaded || !paperRecords.loaded))
onMounted(loadTab)
</script>

<template>
  <section data-testid="alerts">
    <!-- Owner 2026-10-30 (Sensibull 171 / 172): shared header; alerts as one card with a row each; empty = shared empty state -->
    <PageHeader parent="Alerts" :title="route.meta.title" />
    <template v-if="isRecords">
      <!-- headings only when one of the two reads failed: they say which part of the list is missing -->
      <template v-if="alertHistory.parts">
        <h2 class="mb-2 text-sm font-semibold text-ink-muted" data-testid="alerts-answered-heading">Answered alerts</h2>
        <ListLoadFailed :parts="alertHistory.parts" compact prefix="answered-error" @retry="loadTab" />
      </template>
      <h2 v-if="alertHistory.parts && !paperRecords.parts" class="mb-2 text-sm font-semibold text-ink-muted" data-testid="alerts-records-heading">Stops and expiry settlements</h2>
      <h2 v-if="!alertHistory.parts && paperRecords.parts" class="mb-2 text-sm font-semibold text-ink-muted" data-testid="alerts-answered-heading">Answered alerts</h2>
      <ul v-if="historyRows.length" class="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface" data-testid="alerts-one-list">
        <template v-for="row in historyRows" :key="row.key">
          <li v-if="row.h" class="px-4 py-3 hover:bg-surface-muted" data-testid="answered-row">
            <p class="font-medium" data-testid="answered-strategy">{{ plainName(row.h.strategy_name) ?? `Strategy ${row.h.strategy_id}` }}</p>
            <p class="mt-1 text-sm">{{ row.h.text }}</p>
            <p class="text-xs text-ink-muted">{{ row.h.fired_line }}<template v-if="row.h.closed_reason"> - {{ row.h.closed_reason }}</template><template v-else-if="row.h.answer_label"> - {{ row.h.answer_label }} at {{ istHm(row.h.answered_at) }}</template></p>
            <p v-if="row.h.worse_line" class="text-xs text-ink-muted" data-testid="answered-worse">{{ row.h.worse_line }}</p>
            <p v-if="recordLineOf(row.h)" class="text-sm font-semibold" data-testid="answered-not-sent">{{ recordLineOf(row.h) }}</p>
          </li>
          <li v-else class="px-4 py-3 hover:bg-surface-muted" data-testid="record-row">
            <p class="font-medium" data-testid="record-title">{{ row.r.title }}</p>
            <p class="text-xs text-ink-muted"><span data-testid="record-time">{{ istTime(row.r.at) }}</span> - <span data-testid="record-strategy">{{ plainName(row.r.strategy_name) ?? `Strategy ${row.r.strategy_id}` }}</span></p>
            <p class="mt-1 text-sm" data-testid="record-body">{{ alertBody({ title: row.r.title, body: row.r.body }) }}</p>
            <p v-if="recordLineOf(row.r)" class="mt-1 text-sm font-semibold" data-testid="record-not-sent">{{ recordLineOf(row.r) }}</p>
          </li>
        </template>
      </ul>
      <template v-if="paperRecords.parts">
        <h2 class="mb-2 text-sm font-semibold text-ink-muted" data-testid="alerts-records-heading">Stops and expiry settlements</h2>
        <ListLoadFailed :parts="paperRecords.parts" compact prefix="records-error" @retry="loadTab" />
      </template>
      <p v-if="!alertHistory.loaded || !paperRecords.loaded" class="text-sm text-ink-muted" data-testid="alerts-loading">Loading...<span v-if="stillLoading" class="block" data-testid="alerts-still-loading">{{ STILL_LOADING_TEXT }}</span></p>
      <EmptyState v-else-if="!alertHistory.items.length && !alertHistory.parts && !paperRecords.records.length && !paperRecords.parts" :message="line" icon="bell" data-testid="alerts-empty" />
    </template>
    <template v-else-if="isActive && activeAlerts.parts">
      <ListLoadFailed :parts="activeAlerts.parts" compact prefix="alerts-error" @retry="loadTab" />
    </template>
    <ul v-else-if="isActive && activeAlerts.alerts.length" class="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface" data-testid="alerts-attention">
      <li v-for="a in activeAlerts.alerts" :key="a.id" class="px-4 py-3 hover:bg-surface-muted" data-testid="alert-row">
        <p class="font-medium" data-testid="alert-strategy">{{ plainName(a.strategy_name) ?? `Strategy ${a.strategy_id}` }}</p>
        <MonitoringBadge v-if="firstOfTrade(a)" :entry="monitoring.entryOf(a.strategy_id)" class="mt-1" />
        <p class="mt-1 text-sm" data-testid="alert-text">{{ a.text }}</p>
        <p class="text-xs text-ink-muted"><span data-testid="alert-fired">{{ a.fired_line }}</span><span v-if="a.no_longer_true_line" data-testid="alert-no-longer"> - {{ a.no_longer_true_line }}</span></p>
        <p v-if="a.worse_line" class="text-xs text-ink-muted" data-testid="alert-worse">{{ a.worse_line }}</p>
        <p v-if="a.exit_leg_closed" class="mt-1 text-sm" data-testid="alert-leg-closed">{{ LEG_CLOSED_LINE }}</p>
        <p v-if="kindLineOf(a)" class="mt-1 text-xs text-ink-muted" data-testid="alert-position-kind-line">{{ kindLineOf(a) }}</p>
        <p v-if="recordLineOfAlert(a)" class="mt-1 text-sm font-semibold" role="status" data-testid="alert-record-line">{{ recordLineOfAlert(a) }}</p>
        <p v-else-if="notSentNote(a)" class="mt-1 text-sm font-semibold" data-testid="alert-not-sent-line">{{ notSentNote(a) }}</p>
        <div class="mt-2 flex flex-wrap gap-2">
          <button v-for="x in answersOf(a)" :key="x.code" type="button" class="rounded border border-line px-2 py-1 text-sm" :disabled="busy || (exitOpen && x.code === exitCode)" :data-testid="`alert-answer-${x.code}`" @click="answer(a, x.code)">{{ x.label }}</button>
        </div>
        <div v-if="confirming === a.id" class="mt-2 rounded border border-line p-2" data-testid="side-closed-confirm">
          <p class="text-sm">{{ a.text }}</p>
          <div class="mt-2 flex gap-2">
            <button type="button" class="rounded border border-line px-2 py-1 text-sm" :disabled="busy" data-testid="side-closed-confirm-yes" @click="answer(a, 'confirm_new_shape')">{{ a.answers.find((x) => x.code === 'confirm_new_shape')?.label }}</button>
            <button type="button" class="rounded border border-line px-2 py-1 text-sm" :disabled="busy" data-testid="side-closed-confirm-no" @click="confirming = null">Cancel</button>
          </div>
        </div>
        <div v-if="answerError[a.id]" class="mt-2" data-testid="alert-answer-error">
          <p v-if="answerError[a.id].text" role="alert" class="rounded-md border-l-4 border-error bg-error-soft p-2 text-[13px] font-semibold text-ink" data-testid="alert-answer-what">{{ answerError[a.id].text }}</p>
          <ErrorMessage v-else :parts="answerError[a.id]" compact prefix="alert-answer" />
        </div>
      </li>
    </ul>
    <p v-else-if="isActive && !activeAlerts.loaded" class="text-sm text-ink-muted" data-testid="alerts-loading">Loading...<span v-if="stillLoading" class="block" data-testid="alerts-still-loading">{{ STILL_LOADING_TEXT }}</span></p>
    <EmptyState v-else :message="line" icon="bell" data-testid="alerts-empty" />
    <PaperStrategies v-if="exitFor !== null" :key="exitFor" :exit-only-for="exitFor" :exit-alert-id="exitAlert" :exit-leg="exitLeg" class="mt-3" data-testid="alerts-exit-door" @exit-placed="exitPlaced" @exit-read-stored="exitReadStored" @exit-closed="exitClosed" @exit-not-opened="exitOpen = false" @exit-done="exitDone = $event" />
    <p v-if="exitDone" class="mt-3 text-sm font-semibold" role="status" data-testid="alerts-exit-done">{{ exitDone }}</p>
  </section>
</template>
