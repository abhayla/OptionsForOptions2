<!-- Strategy Builder adjust mode (GC-ADJ1 step 3; REQ-156 AC-1..AC-5, REQ-157 AC-1..AC-5; ADR-214 (2a)(2b), ADR-003, ADR-008).
     Reads POST /api/strategies/{id}/adjustment-approaches ONCE and draws the reply: the whole-trade payoff chart (Before dashed,
     one line per approach, legend chips hide / show), the filter panel (choices and ranges built from the reply's approaches),
     the criteria table (leader cells, "Leads on N of M"), refused approaches with their reason, and the approach to prepare.
     No figure is computed here. The app picks no overall approach for you. -->
<template>
  <section class="mt-3 flex min-w-0 flex-col gap-4" data-testid="adjust-compare" :data-state="state">
    <h2 class="text-lg font-semibold" data-testid="adjust-title">Compare possible approaches{{ name ? `: ${name}` : '' }}</h2>
    <p class="text-sm text-ink-muted" data-testid="adjust-intro">{{ INTRO }}</p>
    <!-- ADR-272: stale prices are said once at the top, in the server's words -->
    <p v-if="stale" role="alert" class="rounded-lg border border-line bg-surface-muted p-3 text-sm font-semibold text-warn" data-testid="adjust-stale-banner">{{ prices.banner }}</p>
    <p v-else-if="prices?.label" class="text-xs text-ink-muted" data-testid="adjust-prices-label">{{ prices.label }}</p>
    <template v-if="state === 'error'">
      <ErrorMessage :parts="errorParts" compact prefix="adjust-error" data-testid="adjust-error" />
      <!-- GC-ICFIX 21 (X-7, ADR-259): a closed trade has nothing to compare; its history is still there, never a dead end. The link shows only when the
           strategy itself reads back (the refusal text carries no code, so the strategy read tells exists-and-yours) -->
      <router-link v-if="isMine" :to="{ path: '/strategy/builder', query: { strategy: String(strategyId) } }" class="text-sm underline" data-testid="adjust-steps-link">See this strategy's adjustment history</router-link>
    </template>
    <p v-else-if="state === 'loading'" class="text-sm text-ink-muted" data-testid="adjust-loading">Working out the approaches...</p>

    <!-- REQ-156 AC-1 / REQ-155 AC-5: no usable spot -> nothing is priced, so only this and each source's reason (no figures) -->
    <div v-else-if="reply && noSpot" class="rounded-lg border border-line bg-surface p-3" data-testid="adjust-no-spot">
      <p class="text-sm font-semibold">Spot not available</p>
      <ul class="mt-1 text-sm">
        <li v-for="r in spotReasons" :key="r.source" data-testid="adjust-no-spot-reason">{{ r.label }}: {{ r.reason }}</li>
      </ul>
    </div>

    <template v-else-if="reply">
      <!-- ADR-297 (D4): the server's sentence at the plan's adjustment maximum; only exit and reduce are offered then -->
      <p v-if="reply.limit" role="status" class="rounded-lg border border-line bg-surface-muted p-3 text-sm font-semibold text-warn" data-testid="adjust-limit">{{ reply.limit.text }}</p>
      <div v-if="picked.length" class="flex flex-wrap items-center gap-2 text-sm" data-testid="adjust-scope">
        <label class="flex min-w-0 max-w-full flex-wrap items-center gap-2">Approaches in the compare
          <select v-model="scope" class="h-9 max-w-full rounded border border-line px-2" data-testid="adjust-scope-select">
            <option value="all">All {{ allCount }} that apply</option>
            <option value="picked">Only the ones picked in the drawer</option>
          </select>
        </label>
      </div>
      <div v-if="why" class="rounded-lg border border-line bg-surface p-3" data-testid="adjust-why">
        <h3 class="text-sm font-semibold">Why detected · current state</h3>
        <p v-for="l in why.lines" :key="l" class="mt-1 text-sm" data-testid="adjust-why-line">{{ l }}</p>
        <dl class="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-sm min-[700px]:grid-cols-4">
          <template v-for="r in why.rows" :key="r.id"><dt class="text-ink-muted">{{ r.label }}</dt><dd class="tabular-nums" :data-testid="`adjust-why-${r.id}`">{{ r.value }}</dd></template>
        </dl>
      </div>
      <AdjustControls :strategy-id="strategyId" :client="client" :delta-neutral="reply.delta_neutral ?? null" :prices="prices" />
      <div class="grid min-w-0 grid-cols-1 gap-4 min-[1100px]:grid-cols-2">
        <div class="min-w-0 rounded-lg border border-line bg-surface p-3" data-testid="adjust-chart-card">
          <h3 class="mb-1 text-sm font-semibold">Payoff at expiry, whole trade</h3>
          <AdjustPayoffChart :lines="chartLines" :hidden="hiddenLines" @toggle="toggleLine" />
          <p v-if="reply.curves_estimate_note" class="mt-1 text-xs text-ink-muted" data-testid="adjust-estimate-note">{{ reply.curves_estimate_note }}</p>
          <p class="mt-1 text-xs text-ink-muted" data-testid="adjust-chart-note">Dashed grey = no change. Tap a name to hide or show its line.</p>
          <p class="mt-1 text-xs text-ink-muted" data-testid="adjust-spot">{{ spotLine }}</p>
        </div>

        <div class="flex min-w-0 flex-col gap-4">
          <div class="rounded-lg border border-line bg-surface p-3" data-testid="adjust-filters">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h3 class="text-sm font-semibold">Filter approaches</h3>
              <span class="text-sm" data-testid="adjust-showing">{{ showingText(kept.length, allCount) }}</span>
              <button type="button" class="rounded border border-line px-2 py-0.5 text-xs" data-testid="adjust-clear" @click="clearFilters">Clear filters</button>
            </div>
            <p class="mt-1 text-xs text-ink-muted" data-testid="adjust-filter-note">{{ FILTER_NOTE }}</p>
            <fieldset v-if="facets.kinds.length" class="mt-2" data-testid="adjust-kinds">
              <legend class="text-xs font-semibold">Kind of action</legend>
              <button
                v-for="k in facets.kinds" :key="k.id" type="button" class="mr-1 mt-1 rounded border px-2 py-0.5 text-xs" :class="filters.kinds.includes(k.id) ? 'border-accent bg-accent-soft' : 'border-line'"
                :aria-pressed="filters.kinds.includes(k.id) ? 'true' : 'false'" :data-testid="`adjust-kind-${k.id}`" @click="flip('kinds', k.id)"
              >{{ KIND_TITLES[k.id] ?? k.id }} ({{ k.count }})</button>
            </fieldset>
            <fieldset v-if="facets.sides.length" class="mt-2" data-testid="adjust-sides">
              <legend class="text-xs font-semibold">Side it touches</legend>
              <button
                v-for="k in facets.sides" :key="k.id" type="button" class="mr-1 mt-1 rounded border px-2 py-0.5 text-xs" :class="filters.sides.includes(k.id) ? 'border-accent bg-accent-soft' : 'border-line'"
                :aria-pressed="filters.sides.includes(k.id) ? 'true' : 'false'" :data-testid="`adjust-side-${k.id}`" @click="flip('sides', k.id)"
              >{{ SIDE_TITLES[k.id] ?? k.id }} ({{ k.count }})</button>
            </fieldset>
            <fieldset v-if="facets.risk.length" class="mt-2" data-testid="adjust-risk">
              <legend class="text-xs font-semibold">Risk after</legend>
              <button
                v-for="k in facets.risk" :key="k.id" type="button" class="mr-1 mt-1 rounded border px-2 py-0.5 text-xs" :class="filters.risk.includes(k.id) ? 'border-accent bg-accent-soft' : 'border-line'"
                :aria-pressed="filters.risk.includes(k.id) ? 'true' : 'false'" :data-testid="`adjust-risk-${k.id}`" @click="flip('risk', k.id)"
              >{{ k.label }} ({{ k.count }})</button>
            </fieldset>
            <div v-for="r in RANGES.filter((x) => facets.ranges[x.id])" :key="r.id" class="mt-2" :data-testid="`adjust-range-${r.id}`">
              <label class="flex flex-wrap items-center gap-2 text-xs">
                <span class="font-semibold">{{ rangeLabel(reply, r) }}</span>
                <span class="text-ink-muted" :data-testid="`adjust-range-${r.id}-min`">{{ rangeEndText(r, facets.ranges[r.id].min) }}</span>
                <input
                  type="range" step="any" class="min-w-0 flex-1" :min="facets.ranges[r.id].min" :max="facets.ranges[r.id].max"
                  :value="filters.limits[r.id] ?? (r.at === 'most' ? facets.ranges[r.id].max : facets.ranges[r.id].min)" :data-testid="`adjust-range-${r.id}-input`"
                  @input="setLimit(r, $event.target.value)"
                />
                <span class="text-ink-muted" :data-testid="`adjust-range-${r.id}-max`">{{ rangeEndText(r, facets.ranges[r.id].max) }}</span>
              </label>
            </div>
          </div>
        </div>
      </div>

      <div class="min-w-0 overflow-x-auto rounded-lg border border-line bg-surface" data-testid="adjust-table-scroll">
        <table class="w-full border-collapse text-sm" data-testid="adjust-table">
          <thead>
            <tr>
              <th scope="col" class="p-2 text-left text-xs">Criterion</th>
              <th v-for="x in kept" :key="x.a.id" scope="col" class="min-w-[140px] p-2 text-right" :data-testid="`adjust-col-${x.a.id}`">
                <div class="font-semibold">{{ x.a.name ?? x.a.id }}</div>
                <div v-if="x.unavailable.length" class="text-xs font-normal text-ink-muted" :data-testid="`adjust-unavailable-${x.a.id}`">{{ UNAVAILABLE_FOR_FILTER }}</div>
                <div v-if="x.a.take_profit" class="text-xs font-normal text-ink-muted" :data-testid="`adjust-take-profit-${x.a.id}`">{{ x.a.take_profit.text }}</div>
              </th>
            </tr>
          </thead>
          <tbody>
            <template v-for="g in groups" :key="g.id">
              <!-- D-45: the column names repeat under every group title, so a row far down the table is still labelled -->
              <tr class="bg-surface-muted">
                <th scope="colgroup" class="p-2 text-left text-xs font-semibold" :data-testid="`adjust-group-${g.id}`">{{ GROUP_TITLES[g.id] ?? g.id }}</th>
                <th v-for="x in kept" :key="x.a.id" scope="col" class="p-2 text-right text-xs font-normal text-ink-muted" :data-testid="`adjust-group-colname-${g.id}-${x.a.id}`">{{ x.a.name ?? x.a.id }}</th>
              </tr>
              <template v-for="c in g.rows" :key="c.id">
              <tr :data-testid="`adjust-row-${c.id}`">
                <th scope="row" class="p-2 text-left font-normal">
                  <div>{{ c.label }}</div>
                  <div v-if="c.hint" class="text-xs text-ink-muted">{{ c.hint }}</div>
                  <button
                    v-if="c.id === 'cost' && hasBreakdown(c)" type="button" class="mt-1 rounded border border-line px-2 py-0.5 text-xs"
                    :aria-expanded="showBreakdown ? 'true' : 'false'" aria-controls="adjust-cost-breakdown" data-testid="adjust-cost-toggle" @click="showBreakdown = !showBreakdown"
                  >{{ showBreakdown ? BREAKDOWN_HIDE : BREAKDOWN_SHOW }}</button>
                </th>
                <td v-for="x in kept" :key="x.a.id" class="p-2 text-right align-top tabular-nums" :class="isLeader(c, x.a.id) ? 'bg-profit-soft' : ''" :data-leader="isLeader(c, x.a.id) ? 'true' : 'false'" :data-testid="`adjust-cell-${c.id}-${x.a.id}`">
                  <template v-if="cellOf(c, x.a.id)?.text != null && cellOf(c, x.a.id)?.unavailable_reason == null">
                    <div class="font-medium" data-testid="adjust-cell-value">{{ cellOf(c, x.a.id).text }}</div>
                    <div v-if="cellOf(c, x.a.id).at_index_zero" class="text-xs text-ink-muted" data-testid="adjust-cell-at-zero">{{ MAX_PROFIT_AT_ZERO_LABEL }}</div>
                    <!-- ADR-364 (5): the max loss row only: the server's count of units with no cover -->
                    <div v-if="cellOf(c, x.a.id).no_cover_text" class="text-xs text-ink-muted" data-testid="adjust-cell-no-cover">{{ cellOf(c, x.a.id).no_cover_text }}</div>
                    <div v-if="stale && c.group === 'money_now' && prices.as_of_note" class="text-xs text-ink-muted" data-testid="adjust-cell-asof">{{ prices.as_of_note }}</div>
                    <div v-if="isLeader(c, x.a.id)" class="mt-0.5 inline-block rounded border border-line px-1 text-xs text-ink-muted" data-testid="adjust-leader-label">{{ c.leader_label }}</div>
                    <!-- REQ-159 AC-6: the server's judgement of the cost % against the playbook's warning level (numbers only) -->
                    <div v-if="cellOf(c, x.a.id).warning" class="text-xs text-warn" data-testid="adjust-cell-warning">{{ cellOf(c, x.a.id).warning }}</div>
                    <div v-else-if="cellOf(c, x.a.id).warning_off" class="text-xs text-ink-muted" data-testid="adjust-cell-warning-off">{{ cellOf(c, x.a.id).warning_off }}</div>
                  </template>
                  <template v-else>
                    <div>{{ UNAVAILABLE_VALUE }}</div>
                    <div v-if="cellOf(c, x.a.id)?.unavailable_reason" class="text-xs text-ink-muted" data-testid="adjust-cell-reason">{{ cellOf(c, x.a.id).unavailable_reason }}</div>
                  </template>
                </td>
              </tr>
              <tr v-if="c.id === 'cost' && showBreakdown && hasBreakdown(c)" id="adjust-cost-breakdown" data-testid="adjust-cost-breakdown">
                <th scope="row" class="p-2 text-left text-xs font-normal text-ink-muted">{{ BREAKDOWN_NOTE }}</th>
                <td v-for="x in kept" :key="x.a.id" class="p-2 align-top text-xs" :data-testid="`adjust-breakdown-${x.a.id}`">
                  <dl v-if="cellOf(c, x.a.id)?.breakdown" class="grid grid-cols-[1fr_auto] gap-x-2 gap-y-0.5">
                    <template v-for="l in cellOf(c, x.a.id).breakdown" :key="l.id"><dt class="text-ink-muted">{{ l.label }}</dt><dd class="tabular-nums" :data-testid="`adjust-breakdown-${x.a.id}-${l.id}`">{{ l.text }}</dd></template>
                  </dl>
                </td>
              </tr>
              </template>
            </template>
            <tr class="bg-surface-muted">
              <th scope="colgroup" class="p-2 text-left text-xs font-semibold" data-testid="adjust-group-summary">Summary</th>
              <th v-for="x in kept" :key="x.a.id" scope="col" class="p-2 text-right text-xs font-normal text-ink-muted" :data-testid="`adjust-group-colname-summary-${x.a.id}`">{{ x.a.name ?? x.a.id }}</th>
            </tr>
            <tr data-testid="adjust-row-leads">
              <th scope="row" class="p-2 text-left font-normal"><div>Leads on</div><div class="text-xs text-ink-muted">count of the lines above</div></th>
              <td v-for="x in kept" :key="x.a.id" class="p-2 text-right tabular-nums" :data-testid="`adjust-leads-${x.a.id}`">{{ leadsText(x.a.id) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- D-21 (ADR-320 (3)): what each approach changes, before against after; the server's block, no verdict -->
      <div v-if="whatChanges.length" class="grid min-w-0 grid-cols-1 gap-3 min-[1100px]:grid-cols-2" data-testid="adjust-what-changes">
        <AdjustWhatChanges v-for="x in whatChanges" :id="x.a.id" :key="x.a.id" :name="x.a.name ?? x.a.id" :block="x.block" />
      </div>

      <!-- ADR-331 (7): every roll says which setting picked its strike; the words are the server's -->
      <div v-if="picks.length" class="rounded-lg border border-line bg-surface p-3" data-testid="adjust-picks">
        <h3 class="text-sm font-semibold">How each strike was picked</h3>
        <ul class="mt-1 text-sm">
          <li v-for="p in picks" :key="p.id" :data-testid="`adjust-pick-how-${p.id}`">
            <span class="font-semibold">{{ p.name }}</span>: {{ p.words }}<span v-for="n in p.notes" :key="n" class="block text-ink-muted">{{ n }}</span>
          </li>
        </ul>
      </div>

      <div v-if="refused.length || notOffered.length" class="rounded-lg border border-line bg-surface p-3" data-testid="adjust-refused">
        <h3 class="text-sm font-semibold">Not offered for this strategy now</h3>
        <ul class="mt-1 text-sm">
          <li v-for="a in notOffered" :key="a.id" :data-testid="`adjust-not-offered-${a.id}`"><span class="font-semibold">{{ a.name ?? a.id }}</span>: {{ a.reason }}</li>
          <li v-for="a in refused" :key="a.id" :data-testid="`adjust-refused-${a.id}`"><span class="font-semibold">{{ a.name ?? a.id }}</span>: {{ refusalText(a) }}<span v-if="a.refusal?.next_action" class="text-ink-muted"> {{ a.refusal.next_action }}</span></li>
        </ul>
      </div>

      <div class="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-surface p-3" data-testid="adjust-prepare">
        <label class="flex min-w-0 max-w-full flex-wrap items-center gap-2 text-sm">Approach to prepare
          <select v-model="pick" class="h-9 max-w-full rounded border border-line px-2" :disabled="!pickable.length" data-testid="adjust-pick">
            <option v-if="!pick && pickable.length" value="" disabled>{{ PICK_ONE }}</option>
            <option v-for="x in pickable" :key="x.a.id" :value="x.a.id">{{ x.a.name ?? x.a.id }}</option>
          </select>
        </label>
        <button type="button" class="h-9 rounded-lg bg-accent px-3 font-medium text-white disabled:opacity-50" :disabled="!pick || stale" :title="stale ? prices.prepare_blocked_reason : null" data-testid="adjust-open" @click="openInBuilder">Open in builder and prepare basket</button>
        <span v-if="stale" class="text-sm text-ink-muted" data-testid="adjust-prepare-wait">{{ prices.prepare_blocked_reason }}</span>
        <span v-if="!pickable.length" class="text-sm text-ink-muted" data-testid="adjust-pick-empty">{{ NONE_TO_PREPARE }}</span>
        <ErrorMessage v-if="prepareError" :parts="prepareError" compact prefix="adjust-prepare-error" data-testid="adjust-prepare-error" />
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import api, { NEUTRAL_PARTS } from '@/services/api'
import ErrorMessage from '@/components/common/ErrorMessage.vue'
import AdjustControls from '@/components/strategy/AdjustControls.vue'
import AdjustPayoffChart from '@/components/strategy/AdjustPayoffChart.vue'
import AdjustWhatChanges from '@/components/strategy/AdjustWhatChanges.vue'
import { istTime } from '@/lib/displayFormat'
import { plainName } from '@/lib/saveDraft'
import { readTracking } from '@/lib/tracking'
import { stateRows } from '@/lib/adjustDrawer'
import {
  EMPTY_FILTERS, GROUP_TITLES, KIND_TITLES, MAX_PROFIT_AT_ZERO_LABEL, NO_CHANGE_ID, RANGES, SIDE_TITLES, UNAVAILABLE_FOR_FILTER, UNAVAILABLE_VALUE,
  applyFilters, buildFacets, cmpDecimal, rangeLabel, isNoChange, exitLegsFromApproach, isFullExit, legsFromApproach, rangeEndText, refusalText, refusedApproaches, showingText, tableApproaches,
} from '@/lib/adjustCompare'

const props = defineProps({
  strategyId: { type: [String, Number], required: true },
  client: { type: [Object, Function], default: () => api }, // the api module; a test passes a stand-in
  picked: { type: Array, default: () => [] }, // the approach ids ticked in the drawer (`pick` in the address); none = all
  opportunities: { type: Array, default: () => [] }, // GC-ADJ2 5: the open suggestion records this compare answers (`opp`)
  kind: { type: String, default: 'paper' }, // ADR-330 (73): only 'paper' carries paper wording
})
const emit = defineEmits(['prepare']) // { legs, underlying }: the chosen approach's legs as builder legs (no order is placed)

const INTRO = 'Each approach is shown as the whole trade, including P&L already booked. The green cells mark which approach leads on each line. The app picks no overall approach for you; you decide.'
const FILTER_NOTE = 'The choices and ranges come from this strategy\'s approaches right now, so they change as the market moves. "No change" stays in the table as the baseline.'
const NOT_A_BASKET = 'This approach could not be turned into a basket.' // nothing was asked of the server
const PICK_ONE = 'Choose an approach'
const NONE_TO_PREPARE = 'No approach is left to prepare: the filters keep only "No change". Clear the filters to choose one.'
const PALETTE = ['#2563eb', '#16a34a', '#d97706', '#9333ea', '#0891b2', '#db2777', '#65a30d', '#ea580c']

const BREAKDOWN_SHOW = 'Show the charges breakdown'
const BREAKDOWN_HIDE = 'Hide the charges breakdown'
const BREAKDOWN_NOTE = 'Charges are approximate; the lines add up to the cost above.' // ADR-230 (3)
const showBreakdown = ref(false)
const hasBreakdown = (c) => Object.values(c.values ?? {}).some((v) => v?.breakdown?.length)

// live test 2026-11-06 issue 29: the approaches call took 9.5 s against the client's shared 10 s timeout
const APPROACHES_TIMEOUT_MS = 30000
const state = ref('loading') // loading | ready | error
const reply = ref(null)
const name = ref(null)
const underlying = ref(null)
const errorParts = ref(NEUTRAL_PARTS)
const isMine = ref(false) // the refused compare's strategy reads back for this user
const prepareError = ref(null)
const filters = ref(EMPTY_FILTERS())
const hiddenLines = ref([])
const pick = ref('')
const scope = ref(props.picked.length ? 'picked' : 'all') // 'all' | 'picked'
const why = ref(null) // the drawer's layers 1-2 again: { lines, rows } from a tracking read, null when it cannot be read

async function load() {
  state.value = 'loading'
  try {
    const res = await props.client.post(`/strategies/${props.strategyId}/adjustment-approaches`, {}, { timeout: APPROACHES_TIMEOUT_MS })
    reply.value = res.data
    state.value = 'ready'
  } catch (e) {
    errorParts.value = e?.parts ?? NEUTRAL_PARTS
    state.value = 'error'
    try { await props.client.get(`/strategies/${props.strategyId}`); isMine.value = true } catch { isMine.value = false }
    return
  }
  try { // layers 1-2 again (display only); a strategy that is not tracked simply shows no card
    const body = (await props.client.get(`/strategies/${props.strategyId}/tracking`)).data
    const t = readTracking(body)
    why.value = { lines: t.detections.map((d) => d.line), rows: stateRows(body, reply.value, props.kind) } // the reply already carries layer 2's figures
  } catch { why.value = null }
  try { // the name and underlying are a convenience: the compare works without them
    const s = (await props.client.get(`/strategies/${props.strategyId}`)).data
    name.value = plainName(s?.name)
    underlying.value = s?.definition?.underlying ?? null
  } catch { /* the heading then names no strategy */ }
}
onMounted(load)

// Which approaches the compare covers: all that apply, or only the ones picked in the drawer (No change is always in).
// A picked approach the server refused stays listed with its reason; a refused one nobody picked is not mentioned.
const view = computed(() => {
  const r = reply.value
  if (!r || scope.value !== 'picked' || !props.picked.length) return r
  // ADR-361 (6): a pick covers both side entries of an approach ("A-28.call", "A-28.put") when the sides are equally near
  return { ...r, approaches: (r.approaches ?? []).filter((a) => isNoChange(a) || props.picked.includes(a.id.split('.')[0])) }
})
const facets = computed(() => (view.value ? buildFacets(view.value) : { kinds: [], sides: [], risk: [], ranges: {} }))
// REQ-157 AC-2: when the approaches are recomputed, a choice or limit that is no longer offered is dropped.
watch(facets, (f) => {
  const keep = (sel, list) => sel.filter((s) => list.some((x) => x.id === s))
  const cur = filters.value
  const limits = Object.fromEntries(Object.entries(cur.limits).filter(([k, v]) => f.ranges[k] && cmpDecimal(v, f.ranges[k].min) >= 0 && cmpDecimal(v, f.ranges[k].max) <= 0))
  filters.value = { kinds: keep(cur.kinds, f.kinds), sides: keep(cur.sides, f.sides), risk: keep(cur.risk, f.risk), limits }
})

const all = computed(() => (view.value ? tableApproaches(view.value) : []))
const kept = computed(() => (view.value ? applyFilters(view.value, filters.value) : []))
// ADR-308: M in "Showing N of M" = every approach the server says applies (No change counts, as a column), not the ticked set
const allCount = computed(() => (reply.value ? tableApproaches(reply.value).length : 0))
const refused = computed(() => (view.value ? refusedApproaches(view.value) : []))
// ADR-297: approaches withheld at the adjustment limit; they are not in the table, so they take no part in "Showing N of M"
const notOffered = computed(() => reply.value?.not_offered ?? [])
const pickable = computed(() => kept.value.filter((x) => !isNoChange(x.a)))
const picks = computed(() => kept.value.map(({ a }) => ({ id: a.id, name: a.name ?? a.id, words: a.setting_words ?? '', notes: (a.warnings ?? []).map((w) => w?.what_happened).filter(Boolean) }))
  .filter((p) => p.words || p.notes.length))
// ADR-361 (6): a side entry of a tie ("A-28.call") is never preselected; the user picks the side
const preselect = (id) => (!id || /\.(call|put)$/.test(id) ? '' : id)
watch(pickable, (list) => { if (!list.some((x) => x.a.id === pick.value)) pick.value = preselect(list[0]?.a.id) }, { immediate: true })

const chartLines = computed(() => {
  const curves = reply.value?.curves ?? {}
  const estimated = reply.value?.curves_estimated ?? {} // C12: id -> the server's label for a nearer-expiry estimate
  const named = (id, name) => (estimated[id] ? `${name} (${estimated[id]})` : name)
  const out = []
  if (curves.before) out.push({ id: 'before', name: named('before', 'Before'), colour: '#6b7280', dashed: true, estimate: !!estimated.before, points: curves.before })
  kept.value.forEach((x, i) => {
    if (curves[x.a.id]) out.push({ id: x.a.id, name: named(x.a.id, x.a.name ?? x.a.id), colour: PALETTE[i % PALETTE.length], dashed: false, estimate: !!estimated[x.a.id], points: curves[x.a.id] })
  })
  return out
})
const toggleLine = (id) => { hiddenLines.value = hiddenLines.value.includes(id) ? hiddenLines.value.filter((x) => x !== id) : [...hiddenLines.value, id] }

const groups = computed(() => {
  const order = []
  for (const c of reply.value?.criteria ?? []) {
    let g = order.find((x) => x.id === c.group)
    if (!g) order.push((g = { id: c.group, rows: [] }))
    g.rows.push(c)
  }
  return order
})
// D-21: one block per approach in the table, in the table's order; an approach without a block (refused, or an older reply) draws none
const whatChanges = computed(() => kept.value.map((x) => ({ a: x.a, block: reply.value?.what_changes?.[x.a.id] })).filter((x) => x.block))
const cellOf = (c, id) => c.values?.[id]
const isLeader = (c, id) => (c.leaders ?? []).includes(id) && cellOf(c, id)?.unavailable_reason == null && cellOf(c, id)?.text != null
const prices = computed(() => reply.value?.prices ?? null)
const stale = computed(() => prices.value?.stale === true) // ADR-272: nothing is ranked or prepared on stale prices
const leadsText = (id) => { const l = reply.value?.leads?.[id]; return l && !stale.value ?`${l.n} of ${l.m}` : UNAVAILABLE_VALUE }

const SPOT_SOURCES = [['feed', 'Live feed'], ['rest_quote', 'One-time price request'], ['last_close', 'Last close']]
const noSpot = computed(() => !!reply.value && (!reply.value.spot || reply.value.spot.value == null))
const spotReasons = computed(() => {
  const given = reply.value?.spot?.reasons ?? []
  const text = (r) => { const v = r?.reason_text; return typeof v === 'string' && v.trim() ? v : 'reason not given' }
  const known = SPOT_SOURCES.map(([source, label]) => ({ source, label, reason: text(given.find((r) => r.source === source)) }))
  const extra = given.filter((r) => !SPOT_SOURCES.some(([s]) => s === r.source)).map((r) => ({ source: r.source, label: String(r.source), reason: text(r) }))
  return [...known, ...extra]
})

const spotLine = computed(() => {
  const s = reply.value?.spot
  if (!s || s.value == null) return `Spot not available${s?.text ? `: ${s.text}` : ''}`
  const src = s.source_text ?? s.source ?? ''
  const at = s.at ? istTime(s.at) : ''
  return [`Spot ${s.value}`, src, at].filter(Boolean).join(' · ')
})

function flip(group, id) {
  const cur = filters.value[group]
  filters.value = { ...filters.value, [group]: cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id] }
}
function setLimit(r, v) {
  const span = facets.value.ranges[r.id]
  const end = r.at === 'most' ? span.max : span.min
  const limits = { ...filters.value.limits }
  if (cmpDecimal(v, end) === 0) delete limits[r.id]
  else limits[r.id] = v
  filters.value = { ...filters.value, limits }
}
const clearFilters = () => { filters.value = EMPTY_FILTERS() }

// Live test 27 Nov 2026 item 10 (REQ-112 AC-2): preparing a basket is NOT "Acted on". Nothing is marked here; the ids of
// the records the basket answers travel with it (REQ-163 AC-1) and the server marks each one "Acted on" only when a paper
// order of that basket is accepted. A basket staged and then cancelled leaves them "Open". Ids stay strings
// (opportunitiesFromQuery); the server's model reads them as whole numbers.
const answeredIds = () => [...props.opportunities]

const LOCAL_FAILURE = { ...NEUTRAL_PARTS, what_happened: NOT_A_BASKET } // a failure that never called the server says so
async function openInBuilder() {
  prepareError.value = null
  const a = all.value.find((x) => x.id === pick.value && x.id !== NO_CHANGE_ID)
  if (!a || !underlying.value) { prepareError.value = LOCAL_FAILURE; return }
  try {
    const exit = isFullExit(a) // nothing stays open: the basket is the closing trades of every open leg
    const expiries = [...new Set((exit ? (a.trades ?? []) : (a.after_legs ?? [])).map((l) => l.expiry))]
    const contracts = []
    for (const e of expiries) contracts.push(...(await props.client.get(`/catalogue/${underlying.value}/contracts?expiry=${e}`)).data.contracts)
    const at = reply.value.spot?.at ?? null
    const legs = exit ? exitLegsFromApproach(underlying.value, a, contracts, at) : legsFromApproach(underlying.value, a, contracts, at)
    if (!legs) { prepareError.value = LOCAL_FAILURE; return }
    emit('prepare', { legs, underlying: underlying.value, suggestionIds: answeredIds(), basketLegs: (a.trades ?? []).length, exit, approachId: a.id })
  } catch (e) {
    prepareError.value = e?.parts ?? NEUTRAL_PARTS
  }
}
</script>
