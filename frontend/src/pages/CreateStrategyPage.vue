<!-- W-119 (REQ-024 AC-1..AC-8, REQ-026 AC-1..AC-7, REQ-028, REQ-068 AC-2/AC-4; ADR-003, ADR-008, ADR-056): Create Strategy.
     Two paths; the guided path runs Step 1 objective -> Step 2 market view -> Step 3 expiry (and, for "Not sure", the
     expected range from pick lists) -> Step 4 strategies you could consider. Each card's legs are the template's default
     shape on listed contracts (never substituted); its planned entries come from POST /api/strategies/planned-entry and
     its max profit, max loss and breakevens from POST /api/strategies/outcome (the one engine), shown exactly as sent.
     The range reading line uses the three ADR-122 texts (rule: ADR-121 (1)); the other range lines (REQ-026 AC-4/AC-8) wait on the legal review Q211/Q261: provisional. -->
<script setup>
import { maxProfitLabel } from '@/lib/adjustCompare'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api, { NEUTRAL_PARTS } from '@/services/api'
import { TIMED_OUT_PARTS } from '@/lib/sharedStateText'
import ErrorMessage from '@/components/common/ErrorMessage.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import MarketClosedBanner from '@/components/states/MarketClosedBanner.vue'
import { UNDERLYINGS } from '@/lib/legPicker'
import { planBasisText } from '@/lib/targetBlock'
import { setShownDate } from '@/lib/displayFormat'
import { useSettingsValues } from '@/stores/settingsValues'
import {
  CARDS_SHOWN, MARKET_VIEWS, OBJECTIVES, PATHS, RANGE_READINGS, expandTemplate, expiryLabels, matchTemplates, RANGE_STEP_KEY, rangeCapKey, rangeLists, readingFromRange,
} from '@/lib/guided'

const TOTAL_STEPS = 4
const NO_LEVEL = 'The current level of this index is not available, so strategies cannot be set up yet.'
const NO_FIT = 'None of the strategies matched both your objective and your market view. These match your market view.'
const NONE_LISTED = 'No strategy in the library can be set up on the listed contracts of this expiry.'
const NOT_PRICED = 'Live data not connected — numbers not available'
const RANGE_NOTE = 'Your expected range is an input, not a prediction.'

const route = useRoute()
const settingsValues = useSettingsValues()
const router = useRouter()
const path = ref(null) // null | 'guided'
const step = ref(1)
const objective = ref(null)
const viewKey = ref(null)
const underlying = ref(UNDERLYINGS[0])
const templates = ref([])
const current = ref(null) // the index level as the server sent it (string) or null; before the open it is the last close (ADR-212)
const closedAt = ref(null) // market closed: the time of that close (ISO), '' when the server named none; null: open or unread
const expiries = ref([])
const expiry = ref('')
const contracts = ref([])
const lower = ref(null)
const readingChoice = ref(null) // the user's own pick (ADR-121 (1): the user can change the reading); null = keep the derived one
const upper = ref(null)
const cards = ref([])
const showAll = ref(false)
const details = ref({})
// #745: one error slot per read (templates, expiries, indices, contracts, entries, outcome); a read that succeeds clears its own slot, so the box
// shows only a read that is still failed (the first one, in this order).
const readErrors = ref({})
const errorParts = computed(() => Object.values(readErrors.value).find((v) => v) ?? null)
const busy = ref(false)

const isKnow = computed(() => objective.value === 'know')
const notSure = computed(() => viewKey.value === 'not-sure')
const lists = computed(() => {
  if (current.value === null || !contracts.value.length) return null
  // the step and cap come from GET /api/settings (null until it answers: the lists are not shown, never a typed number)
  const limit = { step: settingsValues.integer(RANGE_STEP_KEY), cap: settingsValues.integer(rangeCapKey(underlying.value)) }
  try { return rangeLists(current.value, contracts.value, limit) } catch { return null }
})
const shownToday = ref(null) // u510: the server's shown date; a far expiry prints its year against it
const expiryLabel = computed(() => expiryLabels(expiries.value, shownToday.value).find((e) => e.value === expiry.value)?.label ?? '')
const derivedReading = computed(() => {
  if (!notSure.value || current.value === null || lower.value === null || upper.value === null) return null
  try { return RANGE_READINGS.find((r) => r.key === readingFromRange(current.value, lower.value, upper.value)) } catch { return null }
})
const activeReading = computed(() => RANGE_READINGS.find((r) => r.key === readingChoice.value) ?? derivedReading.value)
const viewTag = computed(() => {
  if (isKnow.value) return null
  if (notSure.value) return activeReading.value?.tag ?? null
  return MARKET_VIEWS.find((v) => v.key === viewKey.value)?.tag ?? null
})
const matched = computed(() => (step.value === 4 ? matchTemplates(templates.value, objective.value, viewTag.value) : null))
const shownCards = computed(() => (showAll.value ? cards.value : cards.value.slice(0, CARDS_SHOWN)))
const heading = computed(() => (notSure.value
  ? `Based on your expected range of ${lower.value}–${upper.value} by ${expiryLabel.value}, here are strategies you could consider`
  : 'Strategies you could consider'))

async function read(key, fn) {
  try {
    const out = await fn()
    readErrors.value = { ...readErrors.value, [key]: null }
    return out
  } catch (e) {
    readErrors.value = { ...readErrors.value, [key]: e?.parts ?? (e?.code === 'ECONNABORTED' ? TIMED_OUT_PARTS : NEUTRAL_PARTS) }
    return null
  }
}
function clearReads(prefix) {
  readErrors.value = Object.fromEntries(Object.entries(readErrors.value).filter(([k]) => !k.startsWith(prefix)))
}

// The template list loads once on mount; Show strategies awaits this same load, so a click before the list arrives
// waits for it instead of building cards from an empty list ("none listed" for good; main red 2026-10-21).
let templatesLoad = Promise.resolve()
onMounted(() => {
  settingsValues.load() // the range pick-list step and caps (REQ-167 AC-5)
  templatesLoad = read('templates', async () => (await api.get('/strategy-templates')).data?.templates)
    .then((list) => { if (Array.isArray(list)) templates.value = list })
})

// UX-06 (Lane L): while Show strategies cannot work yet the button is grey AND says why (texts pending owner read)
const showWhy = computed(() => {
  if (!expiry.value) return 'Choose an expiry first.'
  if (!contracts.value.length) return 'Waiting for the contracts to load.'
  if (current.value === null && !readErrors.value.indices) return 'Waiting for the index price.'
  return null
})

function choosePath(key) {
  if (key === 'advanced') { router.push('/strategy/builder'); return } // REQ-024 AC-5: an empty Builder, same engine
  path.value = 'guided'
  step.value = 1
}

function chooseObjective(key) {
  objective.value = key
  step.value = key === 'know' ? 3 : 2 // REQ-024 AC-4: a known strategy skips discovery
  if (key === 'know') loadExpiries()
}

function chooseView(key) {
  viewKey.value = key
  step.value = 3
  loadExpiries()
}

// ADR-212: the same answer also says whether the market is closed and when the held close was made (the one banner)
const readIndices = () => read('indices', async () => {
  const data = (await api.get('/market/indices')).data
  closedAt.value = data?.market_closed === true ? (data.last_price_at ?? '') : null
  return data?.indices
})
const levelOf = (idx) => (Array.isArray(idx) ? (idx.find((i) => i.underlying === underlying.value)?.value ?? null) : null)

const listNotice = ref(null)
async function loadExpiries() {
  const [ex, idx] = await Promise.all([
    read('expiries', async () => (await api.get(`/catalogue/${underlying.value}/expiries`)).data),
    readIndices(),
  ])
  expiries.value = Array.isArray(ex?.expiries) ? ex.expiries : []
  shownToday.value = ex?.today ?? null
  listNotice.value = typeof ex?.list_notice === 'string' && ex.list_notice.trim() ? ex.list_notice.trim() : null // ADR-330 (61): the server's line, as sent
  setShownDate(shownToday.value)
  current.value = levelOf(idx)
  expiry.value = ''
  contracts.value = []
}

async function chooseExpiry() {
  const list = await read('contracts', async () => (await api.get(`/catalogue/${underlying.value}/contracts?expiry=${expiry.value}`)).data?.contracts)
  contracts.value = Array.isArray(list) ? list : []
  lower.value = current.value // REQ-026 AC-3: both levels start at the current level
  upper.value = current.value
  readingChoice.value = null
}

// D-38: the planned entries of every card are asked once, for the distinct contracts of all cards (the route takes at most
// 20 a request), not once per card; each card is then priced by its own outcome request, all started together.
const PLANNED_ENTRY_MAX = 20
async function readEntries(fitting) {
  const rest = [...new Set(fitting.flatMap(([, legs]) => legs.map((l) => l.instrument_id)))]
  const chunks = []
  while (rest.length) chunks.push(rest.splice(0, PLANNED_ENTRY_MAX))
  const answers = await Promise.all(chunks.map((ids, i) => read(`entries-${i}`, async () => (await api.post('/strategies/planned-entry', { underlying: underlying.value, instrument_ids: ids })).data?.entries)))
  return Object.fromEntries(answers.flatMap((entries) => (Array.isArray(entries) ? entries : [])).map((e) => [`${e.exchange_segment}:${e.exchange_token}`, e]))
}

async function priceCard(template, legs, byId) {
  const card = { id: template.id, name: template.name, level: template.level, views: template.views, legs, summary: null, margin: null, entryGuideLine: null, priced: false }
  if (legs.some((l) => !byId[l.instrument_id] || byId[l.instrument_id].planned_entry === null)) return card // never guessed
  card.legs = legs.map((l) => ({ ...l, planned_entry: byId[l.instrument_id].planned_entry, captured_at: byId[l.instrument_id].captured_at, close_at: byId[l.instrument_id].close_at ?? null }))
  const out = await read(`outcome-${template.id}`, async () => (await api.post('/strategies/outcome', {
    underlying: underlying.value,
    legs: card.legs.map((l) => ({ instrument_id: l.instrument_id, action: l.action, lots: l.lots, planned_entry: l.planned_entry, captured_at: l.captured_at })),
  })).data)
  if (out?.summary) { card.summary = out.summary; card.margin = out.margin ?? null; card.entryGuideLine = out.entry_guide_line ?? null; card.priced = true }
  return card
}

// UX-B04 (R2 FC2): step 4 says what it is reading (texts pending owner read). The counts are the page's own; "up to 20 seconds"
// is the longest wait the PC walk of 28 Nov saw, stated as a limit, not as a promise.
const WAIT_NOTE = 'This can take up to 20 seconds.'
const READING_LIST = `Reading the strategy list. ${WAIT_NOTE}`
const readingEntries = (n) => `Reading the planned entry prices of ${n} ${n === 1 ? 'contract' : 'contracts'}. ${WAIT_NOTE}`
const pricing = (done, n) => `Pricing ${n} ${n === 1 ? 'strategy' : 'strategies'}: ${done} of ${n} done. ${WAIT_NOTE}`
const progress = ref('')

async function showStrategies() {
  // #745: the index level failed to read: the click asks again; while it is still failed the box names it (no silent no-op)
  if (current.value === null) { current.value = levelOf(await readIndices()) }
  if (current.value === null) return
  clearReads('entries'); clearReads('outcome')
  step.value = 4
  busy.value = true
  showAll.value = false
  progress.value = READING_LIST
  await templatesLoad
  const fitting = matched.value.list.map((t) => [t, expandTemplate(t, contracts.value, current.value)]).filter(([, legs]) => legs)
  const wanted = new Set(fitting.flatMap(([, legs]) => legs.map((l) => l.instrument_id))).size
  progress.value = readingEntries(wanted)
  const byId = await readEntries(fitting)
  let done = 0
  progress.value = pricing(0, fitting.length)
  cards.value = await Promise.all(fitting.map(([t, legs]) => priceCard(t, legs, byId).then((c) => { progress.value = pricing(++done, fitting.length); return c })))
  progress.value = ''
  busy.value = false
}

function back() {
  if (step.value === 1) { path.value = null; return }
  step.value = step.value === 3 && isKnow.value ? 1 : step.value - 1
}

function openInBuilder(card) {
  router.push({ path: '/strategy/builder', query: { draft: JSON.stringify({ underlying: underlying.value, legs: card.legs }) } })
}

// U25 (REQ-152, ADR-008): the server's own display strings ("+7,114", "−5,886"); the exact value is the fallback only
const money = (display, exact, unlimited) => (unlimited ? 'Unlimited' : display ?? exact ?? '—')
const levels = (s) => (s.breakevens_display?.length ? s.breakevens_display : s.breakevens).join(', ') || '—'
</script>

<template>
  <section data-testid="create-strategy" :data-step="path ? step : 0">
    <PageHeader parent="Strategies" :title="route.meta.title" />
    <!-- Owner 2026-10-30 (Sensibull 117 / 090): the wizard sits in one centred 720 px column; option tiles in a grid,
         pick lists sized to their content (never full width), one accent button per step. -->
    <div class="mx-auto max-w-[720px]">
    <ErrorMessage v-if="errorParts" class="mb-4" :parts="errorParts" prefix="create-error" data-testid="create-error" />

    <div v-if="!path" class="grid gap-3 sm:grid-cols-2">
      <button
v-for="p in PATHS" :key="p.key" type="button" class="min-h-[44px] w-full rounded-lg border border-line bg-surface p-4 text-left hover:border-accent hover:bg-accent-soft"
              :data-testid="`path-${p.key}`" @click="choosePath(p.key)">
        <span class="block font-semibold">{{ p.title }}</span>
        <span class="block text-sm text-ink-muted">{{ p.subtitle }}</span>
      </button>
    </div>

    <template v-else>
      <div class="flex items-center gap-3">
        <button type="button" class="btn min-h-[44px]" data-testid="step-back" @click="back">Back</button>
        <p class="text-sm text-ink-muted" data-testid="step-indicator">Step {{ step }} of {{ TOTAL_STEPS }}</p>
      </div>

      <div v-if="step === 1" class="mt-4" data-testid="step-objective">
        <h2 class="text-base font-semibold">What is your objective?</h2>
        <div class="mt-3 grid gap-2 sm:grid-cols-3">
          <button
v-for="o in OBJECTIVES" :key="o.key" type="button" class="min-h-[44px] w-full rounded-lg border border-line bg-surface p-3 text-left text-sm font-medium hover:border-accent hover:bg-accent-soft"
                  data-testid="objective" :data-key="o.key" @click="chooseObjective(o.key)">{{ o.label }}</button>
        </div>
      </div>

      <div v-else-if="step === 2" class="mt-4" data-testid="step-view">
        <h2 class="text-base font-semibold">What is your market view?</h2>
        <div class="mt-3 grid gap-2 sm:grid-cols-3">
          <button
v-for="v in MARKET_VIEWS" :key="v.key" type="button" class="min-h-[44px] w-full rounded-lg border border-line bg-surface p-3 text-left text-sm font-medium hover:border-accent hover:bg-accent-soft"
                  data-testid="market-view" :data-key="v.key" @click="chooseView(v.key)">{{ v.label }}</button>
        </div>
      </div>

      <div v-else-if="step === 3" class="mt-4 grid justify-items-start gap-4 rounded-lg border border-line bg-surface p-4" data-testid="step-expiry">
        <p v-if="listNotice" class="text-sm text-ink-muted" role="status" data-testid="contract-list-notice">{{ listNotice }}</p>
        <label class="field-label grid gap-1">Index
          <select v-model="underlying" class="field min-h-[44px] w-64" data-testid="pick-underlying" @change="loadExpiries">
            <option v-for="u in UNDERLYINGS" :key="u" :value="u">{{ u }}</option>
          </select>
        </label>
        <label class="field-label grid gap-1">Expiry
          <select v-model="expiry" class="field min-h-[44px] w-64" data-testid="pick-expiry" @change="chooseExpiry">
            <option value="" disabled>Choose an expiry</option>
            <option v-for="e in expiryLabels(expiries, shownToday)" :key="e.value" :value="e.value">{{ e.label }}</option>
          </select>
        </label>
        <MarketClosedBanner v-if="closedAt !== null" :prices-at="closedAt || null" />
        <p v-if="current === null" class="text-sm" data-testid="no-level"><span class="font-semibold text-danger">Not available:</span> {{ NO_LEVEL }}</p>
        <template v-if="notSure && lists">
          <label class="field-label grid gap-1">Expected lower level
            <select v-model="lower" class="field min-h-[44px] w-64" data-testid="pick-lower">
              <option v-for="v in lists.lower" :key="v" :value="v">{{ v }}</option>
            </select>
          </label>
          <label class="field-label grid gap-1">Expected upper level
            <select v-model="upper" class="field min-h-[44px] w-64" data-testid="pick-upper">
              <option v-for="v in lists.upper" :key="v" :value="v">{{ v }}</option>
            </select>
          </label>
          <p class="text-xs text-ink-muted" data-testid="range-note">{{ RANGE_NOTE }}</p>
          <p v-if="derivedReading" class="text-sm font-medium" data-testid="range-reading">{{ derivedReading.text }}</p>
          <label v-if="derivedReading" class="field-label grid gap-1">Strategies will use this view
            <select v-model="readingChoice" class="field min-h-[44px] w-64" data-testid="pick-reading">
              <option :value="null">{{ derivedReading.label }}</option>
              <option v-for="r in RANGE_READINGS.filter((x) => x.key !== derivedReading.key)" :key="r.key" :value="r.key">{{ r.label }}</option>
            </select>
          </label>
        </template>
        <button
type="button" class="btn btn-primary min-h-[44px] w-full sm:w-auto" data-testid="show-strategies"
                :disabled="!!showWhy" @click="showStrategies">Show strategies</button>
        <p v-if="showWhy" class="mt-1 text-xs text-ink-muted" role="status" data-testid="show-strategies-why">{{ showWhy }}</p>
      </div>

      <div v-else class="mt-4" data-testid="step-results">
        <h2 class="text-base font-semibold" data-testid="results-heading">{{ heading }}</h2>
        <p v-if="notSure" class="text-xs text-ink-muted" data-testid="range-note">{{ RANGE_NOTE }}</p>
        <p v-if="matched?.fallback" class="mt-1 text-sm" data-testid="no-fit">{{ NO_FIT }}</p>
        <template v-if="busy">
          <p class="mt-2 text-sm" data-testid="results-loading">Loading…</p>
          <p v-if="progress" class="text-xs text-ink-muted" data-testid="results-progress" role="status">{{ progress }}</p>
        </template>
        <p v-else-if="!cards.length" class="mt-2 text-sm" data-testid="none-listed">{{ NONE_LISTED }}</p>
        <ul class="mt-3 grid gap-3 sm:grid-cols-2">
          <li
v-for="c in shownCards" :key="c.id" class="flex flex-col rounded-lg border border-line bg-surface p-4" data-testid="strategy-card"
              :data-template-id="c.id" :data-legs="JSON.stringify(c.legs)">
            <h3 class="font-semibold" data-testid="card-name">{{ c.name }}</h3>
            <p class="text-xs text-ink-muted" data-testid="card-meta">{{ c.level }} · Market view: {{ c.views.join(', ') }}</p>
            <template v-if="c.priced">
              <p class="mt-3 flex justify-between border-t border-line pt-2 text-sm"><span class="text-ink-muted" data-testid="card-max-profit-label">{{ maxProfitLabel('Max profit', c.summary.max_profit_at_zero) }}:</span> <span class="num font-medium" data-testid="card-max-profit">{{ money(c.summary.max_profit_display, c.summary.max_profit, c.summary.max_profit_unlimited) }}</span></p>
              <p v-if="c.summary.max_profit_note_text" class="mt-1 text-xs text-ink-muted" data-testid="card-max-profit-note">{{ c.summary.max_profit_note_text }}</p>
              <p class="mt-1 flex justify-between text-sm"><span class="text-ink-muted">Max loss:</span> <span class="num font-medium" data-testid="card-max-loss">{{ money(c.summary.max_loss_display, c.summary.max_loss, c.summary.max_loss_unlimited) }}</span></p>
              <p v-if="c.summary.no_cover_text" class="mt-1 text-xs text-ink-muted" data-testid="card-no-cover">{{ c.summary.no_cover_text }}</p>
              <p class="mt-1 flex justify-between gap-3 text-sm"><span class="text-ink-muted">Breakevens:</span> <span class="num text-right font-medium" data-testid="card-breakevens">{{ levels(c.summary) }}</span></p>
              <!-- #951: Max loss is after charges, breakevens before: the builder summary's own basis sentence (S-06) -->
              <p v-if="planBasisText(c.summary)" class="mt-1 text-xs text-ink-muted" data-testid="card-basis">{{ planBasisText(c.summary) }}</p>
              <!-- ADR-300: the server's own line (breaks the entry guide / could not check); none when within. Never blocks. -->
              <p v-if="c.entryGuideLine" class="mt-1 text-xs text-warn" data-testid="card-entry-guide">{{ c.entryGuideLine }}</p>
              <button
type="button" class="link mt-1 min-h-[44px] self-start text-sm" data-testid="card-details-toggle"
                      @click="details[c.id] = !details[c.id]">View details</button>
              <div v-if="details[c.id]" class="text-xs" data-testid="card-details">
                <p>{{ c.summary.what_can_i_lose }}</p>
                <p>{{ c.summary.what_can_i_make }}</p>
                <p>{{ c.summary.where_do_i_start_losing }}</p>
                <p v-if="c.margin">Margin: {{ c.margin.required ?? c.margin.message ?? '—' }}</p>
              </div>
            </template>
            <p v-else class="mt-1 text-sm" data-testid="card-not-priced"><span class="font-semibold text-warn">Not live:</span> {{ NOT_PRICED }}</p>
            <button
type="button" class="btn mt-auto min-h-[44px] w-full" data-testid="open-in-builder"
                    @click="openInBuilder(c)">Open in Strategy Builder</button>
          </li>
        </ul>
        <button
v-if="!showAll && cards.length > CARDS_SHOWN" type="button" class="link mt-3 min-h-[44px]" data-testid="see-more"
                @click="showAll = true">See more</button>
      </div>
    </template>
    </div>
  </section>
</template>
