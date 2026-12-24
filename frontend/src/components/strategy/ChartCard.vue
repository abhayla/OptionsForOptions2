<!-- W-194 (ADR-193 UI-121..UI-127, ADR-194; UI study Region F + Revision 1; Sensibull S-012, S-014..S-017, S-122,
     S-123): the builder's tabbed chart card. Segmented tabs Payoff, P&L Table, Greeks, Strategy chart; the scenario
     switch and range (REQ-034 AC-6) sit in the card header because they drive both the graph and the full table.
       - Payoff: sub-tabs Graph (the PayoffChart) and Table (the scenario levels the reply sent, as rows; the CURRENT row
         highlighted; REQ-137's interval chooser and Show % are not built yet).
       - P&L Table (ADR-194): compact per-leg view first (Instrument | Planned entry | LTP | P&L | P&L %, the reply's own TOTAL
         row only when it sent one); a "Full table" switch on the same tab shows the REQ-035 StrategyTable unchanged,
         with the Bid/Ask Details block under it.
       - Greeks: per-leg Delta, Theta, Decay, Gamma, Vega, IV (REQ-145 AC-2 order) as the reply carries them, else the shared EmptyState.
       - Strategy chart: StrategyPriceChart (REQ-091; D-B40 / D-B41), asked only once the tab is open.
     Every value is a reply string (lib/chartCard.js); nothing is computed here (ADR-008). Panels stay mounted (v-show),
     so the chart draws once and switching tabs never re-asks the server. -->
<script setup>
import { UPDATING_NUMBERS_TEXT } from '@/lib/sharedStateText'
import { computed, ref, useId } from 'vue'
import Card from '@/components/common/Card.vue'
import Tabs from '@/components/common/Tabs.vue'
import { panelId, tabId } from '@/components/common/tabIds.js'
import Chip from '@/components/common/Chip.vue'
import EmptyState from '@/components/states/EmptyState.vue'
import FigureHint from '@/components/common/FigureHint.vue'
import PayoffChart from './PayoffChart.vue'
import TargetBadge from './TargetBadge.vue'
import StrategyPriceChart from './StrategyPriceChart.vue'
import StrategyTable from './StrategyTable.vue'
import ClosedRows from './ClosedRows.vue'
import {
  COMPACT_COLUMNS, ENTRY_PRICE_LABEL, GREEK_COLUMNS, PAYOFF_STEPS, greekColumns, compactRows, greekModeHeading, greekRows, greekText, payoffLevelRows, payoffStepTable, signOf,
} from '@/lib/chartCard'
import { BOOKED_SWITCH_LABEL } from '@/lib/targetBlock'
import { BEFORE_CHARGES } from '@/lib/tracking'
import { PAPER_NO_FIGURE } from '@/lib/paperList'

const props = defineProps({
  holding: { type: Boolean, default: false }, // ADR-364: the tiles are held, so no curve or table of older legs shows
  points: { type: Array, default: () => [] },
  spot: { type: String, default: '' },
  view: { type: String, default: '' }, // the reply's payoff.view (G-051: names the tooltip's curve)
  table: { type: Object, required: true },
  legs: { type: Array, default: null }, // the reply's legs: their lot_size turns a row's quantity into lots (D-B29)
  maxProfit: { type: String, default: null },
  maxLoss: { type: String, default: null },
  unavailableReason: { type: String, default: null }, // the reply's reason when the selected view has no curve
  // GC-UI b1 (REQ-083): the reply's both-curves, SD and OI blocks, its breakevens and its scenario grid, for the graph
  curves: { type: Object, default: null },
  breakevens: { type: Array, default: () => [] },
  targetCurve: { type: Object, default: null }, // GC-TP step 6b: the reply's target.curve (REQ-084), drawn beside the two curves
  targetBadge: { type: Object, default: null }, // GC-TP R-19a: the reply's target.badge (REQ-144), drawn on the graph
  curveBookedText: { type: String, default: '' }, // D-11 (ADR-209): the reply's curve_includes_booked_text: the drawn curves include the booked P&L
  targetBookedText: { type: String, default: '' }, // R-18: the reply's target.includes_booked_text
  targetStale: { type: Boolean, default: false }, // the last target request failed: the badge shows no old amount
  targetStaleText: { type: String, default: '' }, // the reply's target.stale_text (ADR-210 (7)) shown when stale
  showBadge: { type: Boolean, default: false }, // the page has a target block (a reply with `target`)
  sd: { type: Object, default: null },
  oi: { type: Object, default: null },
  zoom: { type: Object, default: null },
  // GC-UI b2 D-B24 / D-B25 (REQ-137 AC-1): the reply's `payoff_table` (rows at the server's step, both columns)
  payoffTable: { type: Object, default: null },
  // GC-UI step 5 (D-B40 / D-B41): the saved strategy's id, which the Strategy Chart tab asks the server about (null = unsaved)
  savedId: { type: Number, default: null },
  charges: { type: Object, default: null }, // D-63 round 3: the paper reply's charges texts {paid, close}, as sent; shown only beside an after-charges TOTAL
  closed: { type: Array, default: null }, // D-63 (a): the paper reply's closed rows; its TOTAL includes their booked P&L, so they are listed under the table
  paperLegs: { type: Object, default: null }, // N-07: paperLegsOf() of the page's one paper read (a Map); the P&L Table's per-leg entry, LTP and P&L come from it
  paperTotal: { type: Object, default: null }, // GC-ICFIX round 2 (F4): paperPnlBlock() of the page's one paper read; the TOTAL row's P&L shows it, not the socket's figure
  legsEdited: { type: Boolean, default: false }, // ADR-356 (3): a paper trade's legs are being edited: no book total or closed rows are sent and paperLegs is not used: every row and the TOTAL are the reply's own (before charges)
  savedRevision: { type: [Number, String], default: null }, // changes on every re-save: the Strategy Chart re-asks
})
// D-B10: the graph's Zoom asks the page for a new range; D-B24: the interval menu asks for a new payoff_step (the server
// makes the rows)
const emit = defineEmits(['zoom', 'payoff-step'])

// D-11 (ADR-321 (3)): "Add Booked P&L" off on a paper trade: the TOTAL is the server's open-leg figure, with no booked money beside it
const openOnly = computed(() => !includeBooked.value && !!props.paperTotal)
const totalShown = computed(() => (openOnly.value ? props.paperTotal.open : props.paperTotal))
// the TOTAL row's P&L is the page's one paper read (after charges, labelled; no number when prices are not live); every other cell is the reply's
const cellText = (r, c) => (r.isTotal && c.id === 'unrealized_pnl' && props.paperTotal
  ? (props.paperTotal.failed ? PAPER_NO_FIGURE : (totalShown.value?.text ?? null) === null ? '-' : `${totalShown.value.text} ${totalShown.value.label}`.trim())
  // the shared read has no percent form: a dash, never the socket's before-charges percent beside an after-charges total
  : r.isTotal && c.id === 'pnl_percent' && props.paperTotal ? '—' : r.values[c.id].display)
// a paper trade's per-row P&L cells are before charges: said once, in the column header (the TOTAL cell carries its own label)
const headText = (c) => (c.id === 'unrealized_pnl' && (props.paperTotal || props.legsEdited) ? `${c.label} ${BEFORE_CHARGES}` : c.id === 'entry_price' && bookRows.value ? ENTRY_PRICE_LABEL : c.label)
// D-63 round 3: with an after-charges TOTAL, the reply's paid and to-close charges texts are shown as sent (no sum here);
// charges unknown means the TOTAL is before charges and no line shows
const chargeLines = computed(() => (totalShown.value?.kind === 'after' && props.charges
  ? [{ id: 'paid', label: 'Charges paid', text: openOnly.value ? null : props.charges.paid }, { id: 'close', label: 'Estimated cost to close', text: props.charges.close }].filter((l) => l.text)
  : []))
const TABS = [
  { key: 'payoff', label: 'Payoff Graph' }, // GC-UI b1 D-B01 (Sensibull 012 tab labels)
  { key: 'pnl', label: 'P&L Table' },
  { key: 'greeks', label: 'Greeks' },
  { key: 'strategy-chart', label: 'Strategy Chart' },
]
const PAYOFF_VIEWS = [
  { key: 'graph', label: 'Payoff Graph' }, // D-B02 (Sensibull 012, 017)
  { key: 'table', label: 'Payoff Table' },
]
// The view choice is a model the page owns, so a recompute (which remounts the numbers block) keeps the user's tab.
// Review 6: the prefixes that link the view tabs and the Payoff sub-tabs to their panels
const uid = useId()
const VIEW = `chart-${uid}`
const SUB = `payoff-${uid}`
const link = (prefix, key) => ({ id: panelId(prefix, key), 'aria-labelledby': tabId(prefix, key) })
const tab = defineModel('tab', { type: String, default: 'payoff' })
const payoffView = defineModel('payoffView', { type: String, default: 'graph' })
const fullTable = defineModel('fullTable', { type: Boolean, default: false }) // ADR-194 (1): the compact view is the default

const includeBooked = defineModel('includeBooked', { type: Boolean, default: true }) // R-18 (ADR-209): Add Booked P&L, ON
const showPct = ref(false) // D-B26 (REQ-137 AC-2): Show % adds the server's move_pct_display per row
const greekMode = ref('unit') // REQ-084 AC-8: one toggle, Per unit (default) or Per position
// 990: rows and TOTAL are on ONE basis. Edited legs: the TOTAL is the reply's, so every row is too. Switch off: each leg's open-only
// P&L beside the open-only TOTAL, never the booked-in figure
const rowLegs = computed(() => {
  if (props.legsEdited) return null
  if (!openOnly.value || !props.paperLegs) return props.paperLegs
  return new Map([...props.paperLegs].map(([id, l]) => [id, { ...l, pnl: l.open }]))
})
const compact = computed(() => compactRows(props.table, props.legs, rowLegs.value))
// N-07: the entry column is the paper entry only when every shown leg row is a book row; a draft leg beside them keeps "Planned entry"
const bookRows = computed(() => { const legRows = (compact.value ?? []).filter((r) => !r.isTotal); return legRows.length > 0 && legRows.every((r) => r.book === true) })
// #744: the Full table of a paper trade prints the SAME texts as the compact view above for its entry, LTP, P&L and P&L % cells (the book's through
// compactRows' one join, the dash for a row that does not join, the TOTAL the page's one paper total); its other columns stay the reply's
const fullBookCells = computed(() => (props.paperLegs && compact.value
  ? Object.fromEntries(compact.value.map((r) => [r.rowId, Object.fromEntries(COMPACT_COLUMNS.map((c) => [c.id, cellText(r, c)]))]))
  : null))
const greeks = computed(() => greekRows(props.table, props.legs))
// D-63: the Greeks Total adds every leg; with legs on two expiries it says so (a count of expiries, no money)
const greeksTotalLabel = computed(() => {
  const n = new Set((props.legs ?? []).map((l) => l?.expiry).filter(Boolean)).size
  return n > 1 ? `Total (summed across ${n} expiries)` : 'Total'
})
const levels = computed(() => payoffLevelRows(props.table))
const stepTable = computed(() => payoffStepTable(props.payoffTable))
const pickStep = (e) => emit('payoff-step', e.target.value)
// G-051: the chart's tooltip shows, per level, the same display string as the Table row (one reply feeds both).
const pnlByLevel = computed(() => (levels.value ? Object.fromEntries(levels.value.map((r) => [r.id, r.pnl])) : null))

const chipKind = (side) => (side === 'BUY' ? 'buy' : side === 'SELL' ? 'sell' : 'state')
const chipLabel = (side) => (side === 'BUY' ? 'B' : side === 'SELL' ? 'S' : side ?? '')
const toneOf = (v) => ({ profit: 'text-profit', loss: 'text-loss' })[signOf(v)] ?? ''
</script>

<template>
  <Card class="mt-4" flush data-testid="chart-card">
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
      <Tabs v-model="tab" :tabs="TABS" variant="segmented" label="Chart views" :id-prefix="VIEW" />
      <!-- GC-TP R-18 (ADR-209; Sensibull 020: top right of the chart card, shown ON): always shown; it changes the target figures
           of a paper strategy only (the server adds the booked P&L), and does nothing to a plan -->
      <label class="flex items-center gap-2 text-sm text-ink-muted">
        <input v-model="includeBooked" type="checkbox" role="switch" :aria-checked="includeBooked ? 'true' : 'false'" data-testid="add-booked-switch" />
        {{ BOOKED_SWITCH_LABEL }}
        <span v-if="curveBookedText" class="text-xs" data-testid="curve-booked-text">({{ curveBookedText }})</span>
      </label>
    </div>

    <!-- Payoff -->
    <div v-show="tab === 'payoff'" role="tabpanel" v-bind="link(VIEW, 'payoff')" class="p-4" data-testid="panel-payoff">
      <!-- GC-UI b1 D-B04 (Sensibull 012): ONE header row, sub-tabs left, controls right. Both curves show on the graph
           (D-B06), so the At Expiry / Estimated Now switch now picks only the table's scenario columns (REQ-034 AC-6
           keeps it, compact); the range is the graph's Zoom (D-B10). D-B33 / D-B38: Payoff tab only (inside its panel). -->
      <div class="mb-3 flex flex-wrap items-center justify-between gap-3" data-testid="payoff-header">
        <Tabs v-model="payoffView" :tabs="PAYOFF_VIEWS" label="Payoff views" :id-prefix="SUB" />
        <div data-testid="scenario-controls-slot"><slot name="controls" /></div>
      </div>
      <p v-if="holding" class="text-sm text-ink-muted" data-testid="held-payoff">{{ UPDATING_NUMBERS_TEXT }}</p>
      <!-- ADR-364: held with the tiles; v-show keeps the chart and its settings mounted -->
      <div v-show="!holding">
      <div v-show="payoffView === 'graph'" role="tabpanel" v-bind="link(SUB, 'graph')" data-testid="payoff-graph">
        <!-- GC-TP R-19a (Sensibull 020): the Projected badge sits on the graph; the what-if Target block is BELOW it -->
        <div class="relative">
          <PayoffChart
            :points="points" :spot="spot" :view="view" :pnl-text="pnlByLevel" :unavailable-reason="unavailableReason"
            :curves="curves" :target-curve="targetCurve" :breakevens="breakevens" :sd="sd" :oi="oi" :zoom="zoom" @zoom="emit('zoom', $event)"
          />
          <TargetBadge v-if="showBadge" :badge="targetBadge" :booked-text="targetBookedText" :stale="targetStale" :stale-text="targetStaleText" />
        </div>
        <slot name="target" />
      </div>
      <div v-show="payoffView === 'table'" role="tabpanel" v-bind="link(SUB, 'table')" data-testid="payoff-table">
        <!-- GC-UI b2 D-B24 / D-B25 / D-B26 (Sensibull 017): the server's payoff_table at the chosen interval, both columns
             (target date = now until B6/B7, and at expiry), the row nearest spot highlighted. Show % (D-B26) only prints the
             server's move_pct_display; the browser computes no percent (ADR-008). An older reply with no payoff_table
             falls back to the scenario-level rows below. -->
        <template v-if="stepTable">
          <div class="mb-2 flex items-center justify-end gap-4 text-sm text-ink-muted">
            <label v-if="stepTable.hasPct" class="flex items-center gap-2">
              <input v-model="showPct" type="checkbox" role="switch" :aria-checked="showPct ? 'true' : 'false'" data-testid="show-pct-switch" />
              Show %
            </label>
            <label class="flex items-center gap-2">
              Interval
              <select
                :value="stepTable.step ?? ''"
                class="rounded border border-line bg-surface px-2 py-0.5 text-ink"
                data-testid="payoff-step"
                @change="pickStep"
              >
                <option v-for="s in PAYOFF_STEPS" :key="s" :value="s">{{ s }}</option>
              </select>
            </label>
          </div>
          <table v-if="stepTable.available" class="num-table w-full text-sm" data-testid="payoff-step-table">
            <thead>
              <tr class="border-b border-line text-left text-ink-muted">
                <th scope="col" class="py-2 text-left font-medium" data-testid="payoff-step-head">Index level</th>
                <th v-for="c in stepTable.columns" :key="c.view" scope="col" class="py-2 text-right font-medium" data-testid="payoff-step-head">{{ c.label }}</th>
                <th v-if="showPct && stepTable.hasPct" scope="col" class="py-2 text-right font-medium" data-testid="payoff-step-pct-head">Move from spot</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="r in stepTable.rows"
                :key="r.level"
                :class="['border-b border-line', r.current ? 'bg-accent-soft font-semibold' : '']"
                :data-current="r.current ? 'true' : 'false'"
                data-testid="payoff-step-row"
              >
                <td class="py-1.5" data-testid="payoff-step-level">{{ r.levelText }}</td>
                <td
                  v-for="c in stepTable.columns"
                  :key="c.view"
                  :class="['py-1.5 text-right tabular-nums', toneOf(r.cells[c.view].value)]"
                  :data-field="c.view"
                >{{ r.cells[c.view].text }}</td>
                <td v-if="showPct && stepTable.hasPct" class="py-1.5 text-right tabular-nums" data-testid="payoff-step-pct">{{ r.pctText }}</td>
              </tr>
            </tbody>
          </table>
          <p v-if="stepTable.available && stepTable.notes.length" class="mt-2 text-xs text-ink-muted" data-testid="payoff-step-note">{{ stepTable.notes.join('; ') }}</p>
          <EmptyState
            v-if="!stepTable.available"
            :message="stepTable.reason ? `The payoff table is not available: ${stepTable.reason}` : 'The payoff table is not in this answer.'"
            data-testid="payoff-table-empty"
          />
        </template>
        <table v-else-if="levels" class="num-table w-full text-sm">
          <thead>
            <tr class="border-b border-line text-left text-ink-muted">
              <th scope="col" class="py-2 text-left font-medium">{{ table.scenario_heading?.[0] ?? 'Index level' }}</th>
              <th scope="col" class="py-2 text-right font-medium">{{ table.scenario_heading?.[1] ?? 'P&L' }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="r in levels"
              :key="r.id"
              :class="['border-b border-line', r.current ? 'bg-accent-soft font-semibold' : '']"
              :data-current="r.current ? 'true' : 'false'"
              data-testid="payoff-table-row"
            >
              <td class="py-1.5" data-testid="payoff-table-level">{{ r.level }}</td>
              <td :class="['py-1.5 text-right tabular-nums', toneOf(r.value)]" data-testid="payoff-table-pnl">{{ r.pnl }}</td>
            </tr>
          </tbody>
        </table>
        <EmptyState v-else message="The payoff at each index level is not in this answer." data-testid="payoff-table-empty" />
      </div>
      </div>
    </div>

    <!-- P&L Table (ADR-194) -->
    <div v-show="tab === 'pnl'" role="tabpanel" v-bind="link(VIEW, 'pnl')" class="p-4" data-testid="panel-pnl">
      <p v-if="holding" class="text-sm text-ink-muted" data-testid="held-pnl">{{ UPDATING_NUMBERS_TEXT }}</p>
      <div v-show="!holding">
      <div class="mb-3 flex items-center justify-end">
        <label class="flex items-center gap-2 text-sm text-ink-muted">
          <input v-model="fullTable" type="checkbox" role="switch" :aria-checked="fullTable ? 'true' : 'false'" data-testid="full-table-switch" />
          Full table
        </label>
      </div>
      <div v-show="!fullTable" data-testid="compact-view">
        <table v-if="compact" class="num-table w-full text-sm" data-testid="compact-table">
          <thead>
            <tr class="border-b border-line text-left text-ink-muted">
              <th scope="col" class="py-2 text-left font-medium">Instrument</th>
              <th v-for="c in COMPACT_COLUMNS" :key="c.id" scope="col" class="py-2 text-right font-medium" data-testid="compact-head">{{ headText(c) }}</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="r in compact" :key="r.rowId">
            <!-- D-63 round 3: the rows are before charges, the TOTAL is after: the server's two charges lines sit between them -->
            <template v-if="r.isTotal && chargeLines.length">
              <tr v-for="l in chargeLines" :key="l.id" class="border-b border-line text-ink-muted" :data-testid="`pnl-charges-${l.id}`">
                <td class="py-1.5">{{ l.label }}</td>
                <td v-for="c in COMPACT_COLUMNS" :key="c.id" class="py-1.5 text-right tabular-nums">{{ c.id === 'unrealized_pnl' ? l.text : '' }}</td>
              </tr>
            </template>
            <tr :class="['border-b border-line', r.isTotal ? 'font-semibold' : '']" :data-row="r.rowId" data-testid="compact-row">
              <td class="py-1.5">
                <span v-if="r.isTotal">Total</span>
                <span v-else class="inline-flex flex-wrap items-center gap-1.5">
                  <Chip :kind="chipKind(r.side)" :label="chipLabel(r.side)" />
                  <span data-testid="instrument-text">{{ r.text }}</span>
                </span>
              </td>
              <td
                v-for="c in COMPACT_COLUMNS"
                :key="c.id"
                :class="['py-1.5 text-right tabular-nums', c.id === 'unrealized_pnl' || c.id === 'pnl_percent' ? toneOf(r.values[c.id].value) : '']"
                :data-field="c.id"
                data-testid="compact-cell"
              >{{ cellText(r, c) }}</td>
            </tr>
            </template>
          </tbody>
        </table>
        <EmptyState v-else message="The per-leg P&L is not in this answer. Open the full table to see every column." data-testid="compact-empty" />
        <p v-if="paperTotal?.line" class="mt-1 text-xs text-ink-muted" data-testid="total-line">{{ paperTotal.line }}</p>
      </div>
      <div v-show="fullTable" data-testid="full-view">
        <StrategyTable :table="table" :max-profit="maxProfit" :max-loss="maxLoss" :book-cells="fullBookCells" />
        <slot name="details" />
      </div>
      <!-- D-63 (a), D-11: the TOTAL above (switch on) includes the booked P&L of closed legs; they are listed here, the reply's rows as sent (no sum) -->
      <ClosedRows :rows="openOnly ? [] : (closed ?? [])" prefix="pnl-closed" />
      </div>
    </div>

    <!-- Greeks -->
    <div v-show="tab === 'greeks'" role="tabpanel" v-bind="link(VIEW, 'greeks')" class="p-4" data-testid="panel-greeks">
      <p v-if="holding" class="text-sm text-ink-muted" data-testid="held-greeks">{{ UPDATING_NUMBERS_TEXT }}</p>
      <div v-show="!holding">
      <div v-if="greeks" class="mb-3 flex items-center justify-between gap-3">
        <span class="text-sm text-ink-muted" data-testid="greeks-mode-heading">{{ greekModeHeading(greeks, greekMode) }}</span>
        <div role="group" aria-label="Greeks units" class="inline-flex overflow-hidden rounded border border-line text-sm" data-testid="greeks-unit-toggle">
          <button
            type="button"
            :aria-pressed="greekMode === 'unit' ? 'true' : 'false'"
            :class="['px-3 py-1', greekMode === 'unit' ? 'bg-accent-soft font-semibold' : '']"
            data-testid="greeks-mode-unit"
            @click="greekMode = 'unit'"
          >Per unit</button>
          <button
            type="button"
            :aria-pressed="greekMode === 'position' ? 'true' : 'false'"
            :class="['px-3 py-1', greekMode === 'position' ? 'bg-accent-soft font-semibold' : '']"
            data-testid="greeks-mode-position"
            @click="greekMode = 'position'"
          >Per position</button>
        </div>
      </div>
      <table v-if="greeks" class="num-table w-full text-sm" data-testid="greeks-table">
        <thead>
          <tr class="border-b border-line text-left text-ink-muted">
            <th scope="col" class="py-2 text-left font-medium">Instrument</th>
            <th v-for="c in greekColumns(props.table)" :key="c.id" scope="col" class="py-2 text-right font-medium" data-testid="greeks-head">{{ c.label }}<FigureHint v-if="c.id === 'decay' || c.id === 'theta'" :id="c.id" /></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in greeks" :key="r.rowId" :class="['border-b border-line', r.isTotal ? 'font-semibold' : '']" :data-row="r.rowId" data-testid="greeks-row">
            <td class="py-1.5">
              <span v-if="r.isTotal" data-testid="greeks-total-label">{{ greeksTotalLabel }}</span>
              <span v-else class="inline-flex flex-wrap items-center gap-1.5">
                <Chip :kind="chipKind(r.side)" :label="chipLabel(r.side)" />
                <span data-testid="instrument-text">{{ r.text }}</span>
              </span>
            </td>
            <td v-for="c in GREEK_COLUMNS" :key="c.id" class="py-1.5 text-right tabular-nums" :data-field="c.id" data-testid="greeks-cell">{{ greekText(r.values[c.id], c.id, greekMode) }}</td>
          </tr>
        </tbody>
      </table>
      <EmptyState v-else message="Greeks for each leg are coming soon." data-testid="greeks-empty" />
      </div>
    </div>

    <!-- Strategy chart (REQ-091 held for display rights) -->
    <div v-show="tab === 'strategy-chart'" role="tabpanel" v-bind="link(VIEW, 'strategy-chart')" class="p-4" data-testid="panel-strategy-chart">
      <StrategyPriceChart :strategy-id="savedId" :version="savedRevision" :active="tab === 'strategy-chart'" />
    </div>
  </Card>
</template>
