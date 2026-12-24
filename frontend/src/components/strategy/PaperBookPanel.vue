<!-- GC-TP step 3b2 (ADR-207 (2), REQ-109 AC-9; Sensibull Drafts Mode 274-279): the paper book under the Drafts Mode legs, with a
     Net Positions | Orderbook switch. Net Positions: per OPEN contract Lots, Avg, LTP, Booked, Unbooked, P&L (the book reply's
     texts as sent; lots = the net leg's whole lots, a count), an Exit with a lots box (1..open lots: a partial exit), and the
     closed contracts below with their booked P&L. Orderbook: the reply's orders in the reply's order (newest last): time IST,
     B/S, contract, lots, price, kind (lots = the reply's `lots`, ADR-330 (23): units / lot size computed by the server; "-" when the
     units are not whole lots; no division here). "Exit all" and "Exit" only EMIT: the page turns them into edited legs, so the orders still
     come from paperOrdersFor (no second order-building path). No money is formed here (ADR-008). -->
<template>
  <section class="mt-3 text-sm" data-testid="paper-book">
    <div class="flex items-center gap-2">
      <div class="inline-flex rounded-md border border-line text-xs" role="group" aria-label="Paper book view" data-testid="paper-book-switch">
        <button type="button" class="rounded-l-md px-2 py-1" :class="view === 'net' ? 'bg-accent-soft font-medium text-accent' : ''" :aria-pressed="view === 'net' ? 'true' : 'false'" data-testid="book-tab-net" @click="view = 'net'">{{ NET_POSITIONS_LABEL }}</button>
        <button type="button" class="rounded-r-md px-2 py-1" :class="view === 'orders' ? 'bg-accent-soft font-medium text-accent' : ''" :aria-pressed="view === 'orders' ? 'true' : 'false'" data-testid="book-tab-orders" @click="view = 'orders'">{{ ORDERBOOK_LABEL }}</button>
      </div>
      <span class="flex-1"></span>
      <!-- Phase 4 (D-05, ADR-328 (4)): no exit from old prices, none from an old net; the one sentence says which -->
      <div v-if="open.length" class="flex flex-col items-end gap-1">
        <ExitButton :blocked="exitGate.blocked.value" :reason="exitGate.reason.value" class="h-8 rounded-lg border border-line px-3 font-medium disabled:opacity-50" data-testid="paper-exit-all" @click="emit('exit-all')">{{ EXIT_ALL_LABEL }}</ExitButton>
      </div>
    </div>
    <!-- ADR-019 Q201 / ADR-017: the builder (this panel's only page) still shows the book from before an exit of unknown outcome: said here, beside the exit's own line -->
    <p v-if="exitUnresolved" class="mt-2 text-right text-sm font-medium text-warn" role="status" data-testid="book-exit-unconfirmed">{{ EXIT_UNCONFIRMED_VIEW_TEXT }}</p>

    <!-- GC-TP step 8b (REQ-109 AC-10; Sensibull Drafts Mode 278-279): the strategy's Charges beside its P&L, each the book reply's
         text as sent; the Charges are never added to or taken from the P&L, and an absent one is a dash (never 0). -->
    <HeldNote class="mt-2" :held="book.held" note />
    <p v-if="asOfLine" class="mt-2 text-xs text-ink-muted" data-testid="book-as-of">{{ asOfLine }}</p>
    <!-- u126 (REQ-109 AC-5): the read time of the answer these figures come from (the reply's answered_at, never the browser clock) -->
    <p v-if="contractsChanged" class="mt-2 text-xs text-red-700" data-testid="book-contracts-changed">{{ CONTRACTS_CHANGED_TEXT }}</p>
    <p v-if="pricesAsOf" class="mt-2 text-xs text-ink-muted" data-testid="book-prices-as-of">Prices as of {{ pricesAsOf }}</p>
    <p v-if="checkedAt" class="mt-2 text-xs text-ink-muted" data-testid="book-read-at">Checked at {{ checkedAt }}</p>
    <dl class="mt-2 flex gap-6 text-xs" data-testid="book-strip">
      <!-- GC-ICFIX u123 (ADR-263): the headline total is the server's after-charges text, labelled; else the before text, labelled, with the reason -->
      <div>
        <dt class="text-ink-muted" data-testid="book-total-label">Total P&amp;L {{ readFailed ? '' : total.label }}</dt>
        <dd class="num text-sm font-semibold" data-testid="book-total"><template v-if="readFailed">{{ PAPER_NO_FIGURE }}</template><AfterChargesTap v-else :breakdown="total.breakdown">{{ total.text ?? '-' }}</AfterChargesTap></dd>
        <p v-if="total.reason && !readFailed" class="max-w-xs text-ink-muted" data-testid="book-after-reason">{{ total.reason }}</p>
      </div>
      <!-- D-14: the line says which charges it shows: those paid, and beside them the estimate to close now (both inside the total) -->
      <div>
        <dt class="text-ink-muted" data-testid="book-charges-label">Charges paid</dt>
        <dd class="num text-sm font-semibold" data-testid="book-charges">{{ book.charges_text ?? '-' }}</dd>
      </div>
      <div v-if="book.charges_to_close_text">
        <dt class="text-ink-muted" data-testid="book-charges-close-label">Estimated cost to close</dt>
        <dd class="num text-sm font-semibold" data-testid="book-charges-close">{{ book.charges_to_close_text }}</dd>
      </div>
    </dl>

    <div v-if="view === 'net'" class="mt-2 overflow-x-auto" data-h-scroll>
      <table class="num-table w-full text-xs" data-testid="net-table">
        <thead class="text-ink-muted">
          <!-- GC-ICFIX round 2 (F2): the server sends no after-charges form per contract: Booked / Unbooked / P&L are before charges, said once -->
          <tr><th colspan="4"></th><th colspan="3" class="text-center font-normal" data-testid="net-basis">(before charges)</th><th></th></tr>
          <tr><th class="whitespace-nowrap text-left font-normal">Contract</th><th class="text-center font-normal">Lots</th><th class="text-right font-normal">Avg</th><th class="text-right font-normal">LTP</th><th class="text-right font-normal">Booked</th><th class="text-right font-normal">Unbooked</th><th class="text-right font-normal">P&amp;L</th><th></th></tr>
        </thead>
        <tbody>
          <tr v-for="p in open" :key="p.contract_id" class="border-t border-line" data-testid="net-row" :data-contract-id="p.contract_id">
            <td class="whitespace-nowrap py-1 pr-2" data-testid="net-contract">{{ p.contract_text }}</td>
            <td class="num text-center" data-testid="net-lots">{{ lotsOf(p) }}</td>
            <td class="num text-right" data-testid="net-avg">{{ readFailed ? PAPER_NO_FIGURE : (p.average_text ?? '-') }}</td>
            <td class="num text-right"><span data-testid="net-ltp">{{ readFailed ? PAPER_NO_FIGURE : (p.ltp_text ?? '-') }}</span><span v-if="p.ltp_text && !readFailed" class="block text-[11px] text-ink-muted" data-testid="net-ltp-at">{{ istClock(p.price_at ?? null) ?? 'time n/a' }}</span></td>
            <td class="num text-right" data-testid="net-booked">{{ readFailed ? PAPER_NO_FIGURE : p.booked_text }}</td>
            <td class="num text-right" data-testid="net-unbooked">{{ readFailed ? PAPER_NO_FIGURE : (p.unbooked_text ?? '-') }}</td>
            <td class="num text-right" data-testid="net-pnl">{{ readFailed ? PAPER_NO_FIGURE : (p.total_text ?? '-') }}</td>
            <td class="whitespace-nowrap pl-2 text-right">
              <input
                v-model="exitText[p.contract_id]" type="text" inputmode="numeric" class="h-7 w-10 rounded border border-line px-1 text-right"
                :aria-label="`Lots to exit for ${p.contract_text}`" data-testid="net-exit-lots"
              />
              <ExitButton :blocked="exitGate.blocked.value" :extra-disabled="!exitLotsOk(exitText[p.contract_id], lotsOf(p)) || changeWaiting(p)" :show-reason="false" :title="changeWaiting(p) ? EXIT_BLOCKED_BY_CHANGE : undefined" class="ml-1 h-7 rounded border border-line px-2 disabled:opacity-50" data-testid="net-exit" @click="exitOne(p)">{{ EXIT_LABEL }}</ExitButton>
              <p v-if="changeWaiting(p)" class="text-xs text-ink-muted" data-testid="net-exit-reason">{{ EXIT_BLOCKED_BY_CHANGE }}</p>
            </td>
          </tr>
        </tbody>
      </table>
      <!-- D-10 (ADR-207 (2)): the Closed section: each closed lifecycle with its entry, exit and its own booked P&L (before charges);
           a contract bought back and opened again has a row here AND its open row above, whose Booked starts at 0 -->
      <ClosedRows :rows="closedRows" />
      <p v-if="book.closed_text" class="mt-2 text-xs font-semibold" data-testid="closed-result">{{ book.closed_text }}</p>
      <!-- ADR-330 (57): the one read-only line of what the plan was and how the trade ended, built by the server and printed as sent -->
      <p v-if="book.closed_text && book.plan_final_text" class="mt-1 text-xs text-ink-muted" data-testid="plan-final">{{ book.plan_final_text }}</p>
    </div>

    <!-- S-25: every cell has px-2 and Qty / Price are right-aligned tabular figures, so "65" and "101.20" never read as 65101.20 -->
    <table v-else class="num-table mt-2 w-full text-xs" data-testid="order-table">
      <thead class="text-ink-muted">
        <tr><th class="px-2 text-left font-normal">Time</th><th class="px-2 text-center font-normal">B/S</th><th class="px-2 text-left font-normal">Contract</th><th class="px-2 text-right font-normal">Lots</th><th class="px-2 text-right font-normal">Price</th><th class="px-2 text-center font-normal">Kind</th></tr>
      </thead>
      <tbody>
        <tr v-for="o in book.orders" :key="o.id" class="border-t border-line" data-testid="order-row">
          <td class="num px-2 py-1" data-testid="order-time">{{ istClock(o.placed_at) ?? '-' }}</td>
          <td class="px-2 text-center" data-testid="order-side">{{ o.side === 'BUY' ? 'B' : 'S' }}</td>
          <td class="px-2" data-testid="order-contract">{{ o.contract_text }}<span v-if="o.reason_text" class="block text-[11px] text-ink-muted" data-testid="order-reason">{{ o.reason_text }}</span></td>
          <td class="num px-2 text-right tabular-nums" data-testid="order-qty">{{ o.lots ?? '-' }}</td>
          <td class="num px-2 text-right tabular-nums" data-testid="order-price">{{ o.price_text }}</td>
          <td class="px-2 text-center" data-testid="order-kind">{{ kindText(o.kind) }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { TIME_UNAVAILABLE, istClock, istStamp, istTime } from '@/lib/displayFormat'
import { CONTRACTS_CHANGED_TEXT, afterFigure } from '@/lib/tracking'
import { bookNotLive, pausedText } from '@/lib/priceState'
import { EXIT_UNCONFIRMED_VIEW_TEXT, usePaperExit } from '@/lib/usePaperExit'
import ExitButton from '@/components/strategy/ExitButton.vue'
import AfterChargesTap from '@/components/common/AfterChargesTap.vue'
import { PAPER_NO_FIGURE, STORED_CLOSE_PREFIX, withAsOf } from '@/lib/paperList'
import ClosedRows from '@/components/strategy/ClosedRows.vue'
import HeldNote from '@/components/strategy/HeldNote.vue'
import { EXIT_ALL_LABEL, EXIT_BLOCKED_BY_CHANGE, EXIT_LABEL, NET_POSITIONS_LABEL, ORDERBOOK_LABEL, exitLotsFrom, exitLotsOk, openLots, paperKindLabel } from '@/lib/paperDrafts'

const props = defineProps({
  exitUnresolved: { type: Boolean, default: false }, // Lane U2 (ADR-017): an exit's outcome is unknown; no second exit until a re-read has decided it
  book: { type: Object, required: true }, // GET /paper/strategies/{id} as sent
  net: { type: Array, required: true }, // the net legs (netLegsFromBook): whole lots per open contract
  readFailed: { type: Boolean, default: false },
  contractsChanged: { type: Boolean, default: false },
  changedIds: { type: Array, default: () => [] }, // D-48 review: contracts with a staged change other than an Exit (stagedChangeIds): their row Exit is off
  showOrders: { type: Number, default: 0 }, // fix/paper-dialog-safe: a bump switches to the Orderbook view (the unknown-outcome link)
})
const emit = defineEmits(['exit', 'exit-all'])

// GC-ICFIX round 2 (F4): this panel no longer reads. The page makes the ONE read (usePaperBookRead) and passes the reply as `book`,
// the same reply the tracking box's total and the P&L table TOTAL row show. `readFailed`: the last read failed (the figures stay).
// `contractsChanged`: the new reply's open contracts differ from the shown ones (it is taken; the net legs need a reload).
// the paused sentence (REQ-109 AC-5) from the book's as_of; a failed read says the same with the last good answer's time
const asOfLine = computed(() => {
  if (props.readFailed) return pausedText(props.book.answered_at ?? null, !!props.book.held)
  if (bookNotLive(props.book)) return pausedText(props.book.as_of ?? null, !!props.book.held)
  // F3 MUST (RA2 stored close): a LIVE book with an as_of is priced from the stored close: its time, with its date, beside the P&L
  const at = props.book.as_of
  return props.book.state === 'LIVE' && typeof at === 'string' && istTime(at) !== TIME_UNAVAILABLE ? `${STORED_CLOSE_PREFIX} ${istTime(at)}` : null
})

// Phase 4 (F2): the Exit gate of this panel (a failed read: no exit from old prices; the contracts changed: no exit from an old net)
const exitGate = usePaperExit({ readFailed: () => props.readFailed, held: () => props.book, changed: () => props.contractsChanged, unresolved: () => props.exitUnresolved })

// ADR-330 (56), FJ r3 (b): the PRICE's time (last_price_at) reads "Prices as of", the time of the read (answered_at) only "Checked at"; both through the one stamp formatter
// (istStamp: the clock alone on the day of the answer, the whole date otherwise); a time that cannot be read prints no line
const pricesAsOf = computed(() => { // no answer time to name "today": the whole date (never the browser's day)
  const at = props.book.last_price_at ?? null
  if (props.book.answered_at) return istStamp(at, props.book.answered_at)
  const full = typeof at === 'string' ? istTime(at) : TIME_UNAVAILABLE
  return full === TIME_UNAVAILABLE ? null : full
})
const checkedAt = computed(() => (props.book.answered_at ? istStamp(props.book.answered_at, props.book.answered_at) : null))

const pausedSentence = () => { const s = props.book.pause_reason_text; return typeof s === 'string' && s.trim() !== '' ? withAsOf(s.trim(), props.book.as_of) : null }
const total = computed(() => afterFigure(props.book, props.book.total_text ?? null, pausedSentence()))

const view = ref(props.showOrders > 0 ? 'orders' : 'net')
watch(() => props.showOrders, (n) => { if (n > 0) view.value = 'orders' })
const open = computed(() => props.book.positions.filter((p) => p.net_quantity !== 0))
const closedRows = computed(() => (Array.isArray(props.book.closed) ? props.book.closed : []))
const lotsOf = (p) => openLots(props.net, p.contract_id)
// the order's own kind in words ('open' is the first add)
const kindText = (kind) => (kind === 'open' ? 'Open' : paperKindLabel(kind))
// each lots box starts at the full open lots; a new book resets them
const exitText = ref({})
watch(() => props.net, (net) => { exitText.value = Object.fromEntries(net.map((l) => [l.contract_id, String(l.lots)])) }, { immediate: true })
const changeWaiting = (p) => props.changedIds.includes(p.contract_id)
function exitOne(p) {
  if (changeWaiting(p)) return
  const lots = exitLotsFrom(exitText.value[p.contract_id], lotsOf(p)) // a count of lots, never money
  if (lots !== null) emit('exit', p.contract_id, lots)
}
</script>
