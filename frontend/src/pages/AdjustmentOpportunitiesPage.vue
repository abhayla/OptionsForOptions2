<!-- GC-ADJ2 step 5 (REQ-162 AC-1..AC-3, REQ-112 AC-2/AC-6, REQ-045 AC-8; ADR-214 (3)): Positions > Adjustment
     opportunities. One read of GET /api/adjustment-opportunities: groups newest first, each with its strategy, time,
     source label, conditions and outcomes; the outcome counts; the empty text. Every word of a row is the server's; the
     browser counts and computes nothing. An open group links to the compare of its strategy (REQ-156). -->
<template>
  <section ref="root" class="p-4" data-testid="opportunities-page">
    <PageHeader parent="Positions" title="Adjustment opportunities" />
    <p v-if="state === 'loading'" class="mt-2 text-sm text-ink-muted" data-testid="opp-loading">Loading.</p>
    <ListLoadFailed v-else-if="state === 'error'" :parts="errorParts" prefix="opp-error" data-testid="opp-error" @retry="load" />
    <template v-else>
      <p v-if="reply.totals" class="mt-2 text-xs text-ink-muted" data-testid="opp-totals">{{ reply.totals.text }}</p>
      <ul class="mt-2 flex flex-wrap gap-2" data-testid="opp-counts">
        <li v-for="c in reply.counts" :key="c.outcome" class="rounded border border-line px-2 py-0.5 text-xs" :data-testid="`opp-count-${c.outcome}`">{{ c.text }}: {{ c.count }}</li>
      </ul>
      <p v-if="reply.empty_text" class="mt-4 text-sm" data-testid="opp-empty">{{ reply.empty_text }}</p>
      <div v-else class="relative mt-3 max-w-full overflow-x-auto" data-testid="opp-scroll">
        <table class="w-full text-sm max-sm:block sm:min-w-[640px]">
          <thead class="max-sm:sr-only">
            <tr class="border-b border-line text-ink-muted">
              <th scope="col" class="py-1.5 text-left font-medium">Time</th>
              <th scope="col" class="py-1.5 text-left font-medium">Strategy</th>
              <th scope="col" class="py-1.5 text-left font-medium">What happened</th>
              <th scope="col" class="py-1.5 text-left font-medium">Source</th>
              <th scope="col" class="py-1.5 text-left font-medium">Outcome</th>
              <th scope="col" class="py-1.5 text-left font-medium"><span class="sr-only">Link</span></th>
            </tr>
          </thead>
          <tbody class="max-sm:block">
            <tr v-for="g in current" :key="g.group" class="border-b border-line align-top max-sm:block max-sm:py-2" data-testid="opp-row" :data-strategy-id="g.strategy_id" :data-picked="picked === String(g.strategy_id) ? 'true' : 'false'">
              <td class="py-1.5 tabular-nums max-sm:block max-sm:py-0.5" data-testid="opp-time">{{ istTime(g.shown_at) }}</td>
              <td class="py-1.5 max-sm:block max-sm:py-0.5"><span data-testid="opp-strategy">{{ plainName(g.strategy_name) }}</span><MonitoringBadge v-if="g.has_open" :entry="monitoring.entryOf(g.strategy_id)" class="mt-1" /></td>
              <td class="py-1.5 max-sm:block max-sm:py-0.5" data-testid="opp-what">
                <p v-if="g.summary" class="font-medium" data-testid="opp-summary">{{ g.summary }}</p>
                <template v-for="r in g.records" :key="r.id">
                  <p data-testid="opp-condition">{{ r.condition }}</p>
                  <!-- I-61: the worker's stored reading with its time (one source for every reader); open records only -->
                  <p v-if="r.can_act" class="text-xs text-ink-muted tabular-nums" data-testid="opp-now">{{ nowText(r) }}</p>
                </template>
              </td>
              <td class="py-1.5 max-sm:block max-sm:py-0.5" data-testid="opp-source">{{ g.label }}</td>
              <td class="py-1.5 max-sm:block max-sm:py-0.5">
                <p v-for="r in g.records" :key="r.id" :data-outcome="r.outcome" data-testid="opp-outcome">
                  <span class="rounded border border-line px-1.5 text-xs">{{ r.outcome_text }}</span>
                  <span v-if="r.closed_at" class="ml-1 text-xs text-ink-muted tabular-nums" data-testid="opp-closed-at">{{ ' ' }}at {{ istTime(r.closed_at) }}</span>
                  <span v-if="typeof r.detail === 'string' && r.detail.trim() !== ''" class="ml-1 text-xs text-ink-muted">{{ ' ' }}{{ r.detail }}</span>
                  <!-- I-201 (F3): a dismissal made with no reason says so (new sentence, pending owner read) -->
                  <span v-else-if="r.outcome === 'dismissed'" class="ml-1 text-xs text-ink-muted" data-testid="opp-no-reason">{{ ' ' }}No reason given</span>
                </p>
              </td>
              <td class="py-1.5 max-sm:block max-sm:py-0.5">
                <RouterLink v-if="g.has_open" :to="linkOf(g)" class="text-accent underline" data-testid="opp-compare">Compare approaches</RouterLink>
                <!-- GC-MU A3 r2 (ADR-230 (2)): Dismiss the group's open records, optional reason from the server's closed list -->
                <div v-if="openIds(g).length" class="mt-1 flex flex-wrap items-center gap-2" data-testid="opp-dismiss-box">
                  <label class="text-sm">Reason
                    <select v-model="reasonOf[g.group]" class="ml-1 rounded border border-line px-1 py-0.5 text-sm" data-testid="opp-dismiss-reason">
                      <option value="">-</option>
                      <option v-for="r in reply.dismiss_reasons ?? []" :key="r.id" :value="r.id">{{ r.text }}</option>
                    </select>
                  </label>
                  <button type="button" class="h-9 rounded-lg border border-line px-3 text-sm font-medium" :disabled="busy[g.group]" data-testid="opp-dismiss" @click="dismiss(g)">Dismiss</button>
                  <ErrorMessage v-if="errorOf[g.group]" :parts="errorOf[g.group]" compact prefix="opp-dismiss-error" data-testid="opp-dismiss-error" />
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="!reply.empty_text" class="mt-2 flex items-center gap-2 text-sm" data-testid="opp-paging">
        <p class="text-ink-muted" data-testid="opp-range">{{ rangeText }}</p>
        <template v-if="pages.length > 1">
          <button type="button" class="h-9 rounded-lg border border-line px-3 font-medium" :disabled="current === pages[0]" data-testid="opp-prev" @click="goTo(pages.indexOf(current) - 1)">Previous</button>
          <button type="button" class="h-9 rounded-lg border border-line px-3 font-medium" :disabled="current === pages.at(-1)" data-testid="opp-next" @click="goTo(pages.indexOf(current) + 1)">Next</button>
        </template>
      </div>
      <!-- GC-IC1 step 10 fix (REQ-170 AC-4): crossings the alert gate held, in the server's words with their time; never a
           record, so no Compare and no Dismiss -->
      <section v-if="reply.held && reply.held.length" class="mt-4" data-testid="opp-held">
        <h2 class="text-sm font-medium">Held crossings</h2>
        <ul class="mt-1 text-sm">
          <li v-for="h in reply.held" :key="h.id" class="border-b border-line py-1" :data-reason="h.reason" data-testid="opp-held-row">
            <span class="tabular-nums" data-testid="opp-held-time">{{ istTime(h.held_at) }}</span>
            <span class="ml-2" data-testid="opp-held-strategy">{{ plainName(h.strategy_name) }}</span>
            <span class="ml-2 rounded border border-line px-1.5 text-xs" data-testid="opp-held-text">{{ h.text }}</span>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>

<script setup>
import MonitoringBadge from '@/components/common/MonitoringBadge.vue'
import { useMonitoringState } from '@/lib/monitoringState'
import { computed, inject, nextTick, onMounted, reactive, ref } from 'vue'
import ListLoadFailed from '@/components/common/ListLoadFailed.vue'
import { RouterLink, routeLocationKey } from 'vue-router'
import ErrorMessage from '@/components/common/ErrorMessage.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import api, { NEUTRAL_PARTS } from '@/services/api'
import { compareAllUrl } from '@/lib/adjustDrawer'
import { TIME_UNAVAILABLE, istTime } from '@/lib/displayFormat'
import { plainName } from '@/lib/saveDraft'
import { OPPORTUNITY_PAGE_SIZE, rowsRangeText } from '@/lib/sharedStateText'

const props = defineProps({
  client: { type: [Object, Function], default: () => api }, // the api module; a test passes a stand-in
})
const state = ref('loading') // loading | ready | error
const reply = ref(null)
const root = ref(null)
const errorParts = ref(NEUTRAL_PARTS)

// u511: pages of 25 cut from the one reply (the server's order, newest first); no arithmetic: a page is a chunk, and the
// range comes from where the page's first and last rows sit in the whole list.
const pageAt = ref(0)
const all = computed(() => reply.value?.groups ?? [])
const pages = computed(() => {
  const out = []
  for (const g of all.value) {
    const last = out.at(-1)
    if (last && last.length < OPPORTUNITY_PAGE_SIZE) last.push(g)
    else out.push([g])
  }
  return out
})
const current = computed(() => pages.value[pageAt.value] ?? pages.value.at(-1) ?? [])
const rangeText = computed(() => rowsRangeText(all.value.indexOf(current.value[0]) + 1, all.value.indexOf(current.value.at(-1)) + 1, all.value.length))
const goTo = (i) => { pageAt.value = i }
// REQ-115 AC-6 (issue 627): a trade with an open record that the worker is not watching says so
const monitoring = useMonitoringState(() => current.value.filter((g) => g.has_open).map((g) => g.strategy_id))

// GC-MU A3: the Live Strategies card links here with ?strategy=<id>; that strategy's first row is scrolled into view
const picked = inject(routeLocationKey, null)?.query?.strategy ?? null
const linkOf = (g) => compareAllUrl(g.strategy_id, g.records.filter((r) => r.can_act).map((r) => r.id))

async function load() {
  state.value = 'loading'
  try {
    reply.value = (await props.client.get('/adjustment-opportunities')).data
    pageAt.value = 0 // the list was replaced: start at its first page, never on a page that may not exist now
    state.value = 'ready'
    return true
  } catch (e) {
    errorParts.value = e?.parts ?? NEUTRAL_PARTS
    state.value = 'error'
    return false
  }
}
onMounted(async () => {
  if (!(await load())) return
  await nextTick()
  root.value?.querySelector('[data-picked="true"]')?.scrollIntoView?.()
})

// GC-MU A3 r2: per-group Dismiss, the drawer's way (AdjustDrawer.vue): one post per open record, the server's refusal shown as it came
const reasonOf = reactive({})
const busy = reactive({})
const errorOf = reactive({})
const openIds = (g) => g.records.filter((r) => r.can_act).map((r) => r.id)
async function dismiss(g) {
  busy[g.group] = true
  errorOf[g.group] = null
  const body = reasonOf[g.group] ? { reason: reasonOf[g.group] } : {}
  let done = 0
  for (const id of openIds(g)) {
    try {
      await props.client.post(`/adjustment-opportunities/${id}/dismiss`, body)
      done += 1
    } catch (e) {
      errorOf[g.group] = e?.parts ?? NEUTRAL_PARTS
    }
  }
  busy[g.group] = false
  if (done) await load() // the list shows the truth: dismissed rows read "You dismissed this"
}

// I-61 (ADR-330 (13), (58); new sentences, pending owner read): "Now <value> as of <time> IST" from the record's stored reading (now_value, now_as_of);
// a value without a readable time, or a time without a value, is not a reading.
const NOW_NOT_READ_TEXT = 'Now: not read yet'
function nowText(r) {
  const at = typeof r.now_as_of === 'string' ? istTime(r.now_as_of) : TIME_UNAVAILABLE
  return typeof r.now_value === 'string' && r.now_value && at !== TIME_UNAVAILABLE ? `Now ${r.now_value} as of ${at}` : NOW_NOT_READ_TEXT
}
</script>
