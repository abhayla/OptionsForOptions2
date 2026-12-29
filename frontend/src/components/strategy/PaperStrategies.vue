<!-- GC-BP step 6 (ADR-201 (2); REQ-109 AC-2, AC-3, AC-4), rebuilt by GC-TP step 4b (ADR-207; RD-121; Sensibull Positions 050-053
     and Draft Portfolios 090-092): the user's paper strategies from GET /paper/strategies (newest first) - a totals strip
     (Total P&L, Booked, Unbooked, Total Decay), a "Show closed positions" toggle (off), and per strategy a card with
     "N of M positions", Total / Booked / Unbooked and one row per contract (Lots, Avg, LTP, Booked, Unbooked, P&L) with
     Open in Builder, Add orders, Exit (n) and Stops. Shown in the Positions page's Paper tab and the builder's Tracked tab.
     The browser computes no money (ADR-008): every figure is the server's text. After a failed or unreadable refresh the list keeps its structure
     and open panels but every price-derived figure is paused (a dash) and no exit can be opened from the old prices (REQ-109 AC-5).
     Nothing here reaches Execute (REQ-109 AC-3): an exit is a paper order and sends nothing to Zerodha. -->
<template>
  <section class="rounded-lg border-2 border-dashed border-accent text-sm" :class="compact ? 'p-2' : 'p-3'" data-testid="paper-strategies">
    <p v-if="!hasNotPaper && !realOnly" class="mb-2 rounded bg-accent-soft px-2 py-1 text-xs font-semibold text-accent" data-testid="paper-mode-header">Paper mode</p>
    <p class="rounded bg-amber-50 px-2 py-1 font-medium" data-testid="paper-banner">{{ hasReal || realStops || confirmKind === 'real' ? MIXED_BANNER : BANNER }}</p>
    <p v-for="l in noteLines" :key="l.key" class="mt-2 text-xs text-ink-muted" data-testid="paper-exit-link-note">{{ l.text }}</p>
    <p v-if="loading" class="mt-2" data-testid="paper-loading">Reading your paper strategies.</p>
    <!-- D-05 r3: a failed refresh is a banner above the last loaded list, whose figures are paused (full-page error only when nothing ever loaded), so an open Stops panel and what was typed in it stay -->
    <!-- R2 F1, #884: while an order is stored but unread, or its result is unknown, a failed read of the list never says "Nothing was changed" (unreadOrderLine, with Retry) -->
    <LoadFailed v-if="!loading && errorParts && unreadOrderLine" class="mt-2" :text="unreadOrderLine" prefix="paper-error" @retry="onRetry" />
    <ListLoadFailed v-else-if="!loading && errorParts" class="mt-2" :parts="errorParts" compact prefix="paper-error" @retry="onRetry" />
    <p v-if="pageLine" class="mt-2 text-sm text-ink-muted" role="status" data-testid="paper-paused-notice">{{ pageLine }}</p>
    <div v-if="realStops && !exitOnlyFor" class="mt-3 rounded-lg border border-line p-3" data-testid="real-stops-panel" :data-strategy="realStops.id">
      <p class="font-semibold" data-testid="real-stops-title"><span class="mr-1 rounded bg-surface-muted px-1 text-xs font-semibold" data-testid="paper-real-tag">REAL</span>Stops, strategy {{ realStops.id }}</p>
      <PaperStops :kind="'real'" :strategy-id="realStops.id" :underlying="realStops.underlying" :legs="realStops.legs" :leg-names="realStops.legNames" :good-read-token="goodReadToken" />
    </div>
    <p v-if="!exitOnlyFor && !loading && items && !items.length && !realOnly" class="mt-2" data-testid="paper-empty">{{ EMPTY }}</p>
    <template v-else-if="!exitOnlyFor && !loading && items">
      <!-- Sensibull 050-053: the totals sit above the rows. A figure the reply omits is a dash with the server's reason. -->
      <dl v-if="totals && !compact && !realOnly" class="mt-2 flex flex-wrap gap-6 rounded bg-surface-muted px-3 py-2" data-testid="paper-totals">
        <div v-for="f in totalFigures.filter((x) => !(headlineAbove && x.id === 'total'))" :key="f.id" class="text-right">
          <dt class="text-xs text-ink-muted" :data-testid="`totals-${f.id}-label`">{{ shownFig(totals, f).label }}</dt>
          <dd class="text-lg font-semibold" :class="f.id === 'charges' ? '' : toneOf(shownFig(totals, f).text)" :data-testid="`totals-${f.id}`"><AfterChargesTap :breakdown="shownFig(totals, f).breakdown ?? null">{{ pnlText(shownFig(totals, f).text) }}</AfterChargesTap></dd>
          <p v-if="shownFig(totals, f).reason" class="text-xs text-ink-muted" :data-testid="f.reasonId">{{ shownFig(totals, f).reason }}</p>
        </div>
      </dl>
      <!-- D-68 (ADR-320 point 6): the Today total (trades opened or closed today, no scenario strategies): the server's figure, paused like the others -->
      <div v-if="today && !compact && !realOnly" class="mt-1 rounded bg-surface-muted px-3 py-2 text-right" data-testid="paper-today">
        <template v-if="today.count > 0 || stale">
          <p class="text-xs text-ink-muted" data-testid="totals-today-label">{{ shownFig(today, TODAY_FIGURE).label }}</p>
          <p class="text-lg font-semibold" :class="toneOf(shownFig(today, TODAY_FIGURE).text)" data-testid="totals-today"><AfterChargesTap :breakdown="shownFig(today, TODAY_FIGURE).breakdown ?? null">{{ pnlText(shownFig(today, TODAY_FIGURE).text) }}</AfterChargesTap></p>
          <p v-if="shownFig(today, TODAY_FIGURE).reason" class="text-xs text-ink-muted" data-testid="totals-today-reason">{{ shownFig(today, TODAY_FIGURE).reason }}</p>
        </template>
        <template v-else>
          <p class="text-xs text-ink-muted" data-testid="totals-today-label">{{ TODAY_FIGURE.label }}</p>
          <p class="text-sm" data-testid="totals-today-empty">{{ today.emptyText }}</p>
        </template>
      </div>
      <!-- ADR-330 (15): the server's line under the Paper total ("Includes N closed strategies"), printed as sent, only when served -->
      <p v-if="totals && !compact && !realOnly && !headlineAbove && totals.closedNote" class="mt-1 text-xs text-ink-muted" data-testid="totals-closed-note">{{ totals.closedNote }}</p>
      <p v-if="totals && !compact && !realOnly && totals.leftOut" class="mt-1 text-xs text-ink-muted" data-testid="totals-left-out">{{ totals.leftOut }}</p>
      <p v-if="totals && !compact && !realOnly && !headlineAbove && totals.storedAsOf && !stale" class="mt-1 text-xs text-ink-muted" data-testid="totals-as-of">{{ totals.storedAsOf }}</p>
      <label class="mt-2 flex items-center gap-2"><input v-model="showClosed" type="checkbox" data-testid="show-closed" /> {{ SHOW_CLOSED_LABEL }}</label>
      <p v-if="!shown.length && !realOnly" class="mt-2" data-testid="paper-all-closed">{{ ALL_CLOSED_TEXT }}</p>
      <!-- GC-UI 6b D-C14 (ADR-201 (2); S-118): the builder's Paper tab is a compact list - name, positions count, the server's paper total
           (a dash and the reason when there is none), a link to Positions > Paper for that strategy. The full cards stay on Positions. -->
      <ul v-if="compact" class="mt-2" data-testid="paper-compact">
        <li v-for="g in shown" :key="g.id" class="border-b border-line py-2" data-testid="paper-compact-row" :data-strategy="g.id">
          <p v-if="!g.readable" data-testid="paper-unreadable">{{ g.text }}</p>
          <RouterLink v-else :to="{ path: '/positions/current-positions', query: { tab: 'paper', strategy: String(g.id) } }" class="flex items-center gap-2" :data-testid="`paper-compact-link-${g.id}`">
            <span class="flex-1" :class="NAME_FLOOR_CLASS">
              <span class="block truncate font-medium" :title="groupLabel(g)" data-testid="paper-group-name">{{ groupLabel(g) }}</span>
              <span class="block text-xs text-ink-muted" data-testid="paper-compact-legs">{{ legsText(g) }}</span>
            </span>
            <span class="shrink-0 text-right">
              <span class="block font-semibold" :class="toneOf(g.totalAfter.text)" data-testid="paper-total">{{ stale ? '-' : g.totalAfter.text ?? '-' }}</span>
              <span v-if="!stale && g.totalAfter.label" class="block text-xs text-ink-muted" data-testid="paper-total-label">{{ g.totalAfter.label }}</span>
              <span v-for="(r, n) in compactReasons(g)" :key="n" class="block text-xs text-ink-muted" :data-testid="r.id">{{ r.text }}</span>
            </span>
          </RouterLink>
        </li>
      </ul>
      <template v-else>
        <div v-for="g in listed" :key="g.id" :ref="(el) => (cards[g.id] = el)" class="mt-3 rounded-lg border border-line p-3" :class="greyOf(g)" data-testid="paper-group" :data-strategy="g.id">
          <p v-if="!g.readable" data-testid="paper-unreadable">{{ g.text }}</p>
          <template v-else>
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <!-- ADR-330 (10): every paper group in the one Positions list is tagged PAPER -->
                <span v-if="gk(g) === 'real'" class="mr-1 rounded bg-surface-muted px-1 text-xs font-semibold" data-testid="paper-real-tag">REAL</span>
                <span v-else-if="gk(g) === 'paper'" class="mr-1 rounded bg-accent-soft px-1 text-xs font-semibold text-accent" data-testid="paper-tag">PAPER</span>
                <h2 class="font-semibold" data-testid="paper-group-name">{{ groupLabel(g) }}</h2>
                <span class="text-ink-muted" data-testid="paper-group-underlying">{{ g.underlying }}</span>{{ ' ' }}<span v-if="g.statusWord" class="text-xs text-ink-muted" data-testid="paper-status-word">{{ g.statusWord }}</span>
                <p class="text-xs text-ink-muted" data-testid="paper-count">{{ g.openCount }} of {{ g.positionCount }} positions</p>
                <HeldNote :held="g.held" />
              </div>
              <dl class="flex flex-wrap gap-6" data-testid="paper-figures">
                <div v-for="f in figures" :key="f.field" class="text-right">
                  <dt class="text-xs text-ink-muted" :data-testid="f.field === 'total' ? 'paper-total-label' : 'paper-figure-label'">{{ shownFig(g, f).label }}</dt>
                  <dd class="text-lg font-semibold" :class="f.field === 'charges' ? '' : toneOf(shownFig(g, f).text)" :data-testid="f.testid"><AfterChargesTap :breakdown="shownFig(g, f).breakdown ?? null">{{ pnlText(shownFig(g, f).text) }}</AfterChargesTap></dd>
                  <p v-if="shownFig(g, f).reason" class="text-xs text-ink-muted" :data-testid="f.reasonId">{{ shownFig(g, f).reason }}</p>
                </div>
              </dl>
            </div>
            <!-- owner 28 Nov: a REAL group is the same card; its row line says the actions are only stored, and a stored action says it was not sent. It never changes a figure above. -->
            <p v-if="gk(g) === 'real'" class="mt-1 text-xs text-ink-muted" data-testid="paper-real-line">{{ g.positionKindText ?? REAL_ROW_TEXT }}</p>
            <p v-else-if="gk(g) === 'unknown'" class="mt-1 text-xs text-ink-muted" data-testid="paper-unknown-kind-line">{{ g.positionKindText ?? KIND_UNREAD_LINE }}</p>
            <p v-if="gk(g) === 'real' && groupRecordLine(g)" class="mt-1 text-sm font-semibold" role="status" data-testid="paper-record-line">{{ groupRecordLine(g) }}</p>
            <!-- GC-TP R-19b (Sensibull 090): Breakeven, Max Profit and Max Loss on the card, and a Greeks toggle (off) with per-leg and
                 net Greeks. All server texts; a figure the reply lacks is a dash with its reason, never 0. -->
            <dl class="mt-2 flex flex-wrap items-start gap-6" data-testid="paper-summary">
              <div v-for="f in summaryFigures.filter((x) => !x.only || x.only(g))" :key="f.id" class="min-w-0">
                <dt class="text-xs text-ink-muted">{{ typeof f.label === 'function' ? f.label(g) : f.label }}</dt>
                <dd class="font-semibold" :data-testid="`paper-${f.id}`">{{ pnlText(f.value(g)) }}</dd>
                <p v-if="f.value(g) === null && f.reason(g) && !quiet(f.reason(g))" class="text-xs text-ink-muted" :data-testid="`paper-${f.id}-reason`">{{ f.reason(g) }}</p>
                <p v-if="f.id === 'max-profit' && g.extremesBasis && g.maxProfit !== null && g.state === 'PAUSED'" class="max-w-xs text-xs text-ink-muted" data-testid="paper-max-profit-basis">{{ g.extremesBasis }}</p>
                <p v-if="f.id === 'max-profit' && g.maxProfit !== null && g.maxProfitNote" class="max-w-xs text-xs text-ink-muted" data-testid="paper-max-profit-note">{{ g.maxProfitNote }}</p>
                <!-- ADR-341: a Max Loss above zero says what it is, in the server's sentence; not while the list is stale -->
                <p v-if="f.id === 'max-loss' && g.worstText && !stale" class="max-w-xs text-xs text-ink-muted" data-testid="paper-worst-result">{{ g.worstText }}</p>
                <p v-if="f.id === 'max-loss' && g.noCover && !stale" class="max-w-xs text-xs text-ink-muted" data-testid="paper-no-cover">{{ g.noCover }}</p>
              </div>
              <button type="button" class="rounded border border-line px-2 py-1" :aria-pressed="!!greeksOpen[g.id]" :data-testid="`greeks-toggle-${g.id}`" @click="greeksOpen = { ...greeksOpen, [g.id]: !greeksOpen[g.id] }">Greeks</button>
            </dl>
            <div v-if="greeksOpen[g.id]" class="mt-2" :data-testid="`paper-greeks-${g.id}`">
              <p v-if="stale || !g.greeks" class="text-xs text-ink-muted" data-testid="paper-greeks-reason">{{ PAPER_NO_FIGURE }} {{ stale || quiet(g.greeksReason) ? '' : g.greeksReason }}</p>
              <div v-else class="overflow-x-auto" data-h-scroll>
              <table class="w-full text-left">
                <thead><tr><th>Instrument</th><th v-for="c in GREEK_COLUMNS" :key="c.key">{{ c.key === 'theta' && g.decayLeftToday ? DECAY_LEFT_TODAY_HEADING : c.label }}</th></tr></thead>
                <tbody>
                  <tr v-for="l in g.greeks.legs" :key="l.contractId" data-testid="paper-greeks-leg">
                    <td>{{ legName(g, l.contractId) }}</td>
                    <td v-for="c in GREEK_COLUMNS" :key="c.key" :data-testid="`paper-greeks-leg-${c.key}`">{{ l[c.key] }}</td>
                  </tr>
                  <tr class="font-semibold" data-testid="paper-greeks-net">
                    <td>Net</td>
                    <td v-for="c in GREEK_COLUMNS" :key="c.key" :data-testid="`paper-greeks-net-${c.key}`">{{ g.greeks.net[c.key] }}</td>
                  </tr>
                </tbody>
              </table>
              </div>
              <p v-if="g.greeks && g.greeks.basis" class="mt-1 text-xs text-ink-muted" data-testid="paper-greeks-basis">{{ g.greeks.basis }}</p>
            </div>
            <p v-if="g.closedText" class="mt-1 font-semibold" data-testid="paper-closed-result">{{ g.closedText }}</p>
            <p v-if="g.planFinalText" class="mt-1 text-xs text-ink-muted" data-testid="paper-plan-final">{{ g.planFinalText }}</p>
            <p v-if="g.stateText && !quiet(g.stateText)" class="mt-1" data-testid="paper-state">{{ g.stateText }}</p>
            <!-- ADR-311: the open legs with no price, named by the server; the totals above stay paused -->
            <p v-if="g.afterCloseText" class="mt-1 text-xs text-ink-muted" data-testid="paper-after-close">{{ g.afterCloseText }}</p>
            <p v-if="g.unpricedText" class="mt-1 text-xs text-ink-muted" data-testid="paper-unpriced">{{ g.unpricedText }}</p>
            <!-- Phone (REQ-149 AC-3): the actions sit under the table, and only the table scrolls sideways, in its own box. -->
            <div class="mt-2 flex flex-col gap-3 md:flex-row">
              <div v-if="g.positions.length || g.closed.length" class="flex min-w-0 overflow-x-auto md:flex-1" data-h-scroll data-testid="paper-table-scroll">
              <table class="w-full text-left">
                <thead>
                  <tr><th class="w-6"><span class="sr-only">Select</span></th><th>Instrument</th><th>Lots</th><th>Avg / entry</th><th>LTP / exit</th><th>Booked</th><th>Unbooked</th><th>P&amp;L</th></tr>
                </thead>
                <tbody>
                  <tr v-for="p in g.positions.filter((x) => x.open)" :key="p.key" data-testid="paper-leg" :data-leg="p.contractId">
                    <td>
                      <input v-if="canExit(p)" type="checkbox" :checked="isTicked(g.id, p.contractId)" :data-testid="`select-leg-${g.id}-${p.contractId}`" :aria-label="`Select ${p.name}`" @change="tick(g.id, p.contractId, $event.target.checked)" />
                    </td>
                    <td data-testid="paper-instrument"><span v-if="p.side" class="mr-1 rounded bg-surface-muted px-1 font-semibold">{{ p.side }}</span> <span>{{ p.name }}</span></td>
                    <td data-testid="paper-qty">{{ p.qtyText }}<span v-if="p.qtyNote" class="block text-xs text-ink-muted" data-testid="paper-qty-note">{{ p.qtyNote }}</span></td>
                    <td data-testid="paper-avg">{{ pnlText(p.averageText) }}</td>
                    <td data-testid="paper-ltp">{{ pnlText(p.ltpText) }}<span v-if="p.ltpText !== null" class="block text-xs text-ink-muted" data-testid="paper-ltp-at">{{ istStamp(p.priceAt) ?? QUOTE_TIME_UNAVAILABLE_TEXT }}</span><span v-if="!stale && p.ltpReason && p.ltpText === null && !quiet(p.ltpReason)" class="block text-xs text-ink-muted" data-testid="paper-ltp-reason">{{ p.ltpReason }}</span></td>
                    <td data-testid="paper-leg-booked">{{ pnlText(p.booked) }}</td>
                    <td data-testid="paper-leg-unbooked" :class="toneOf(p.unbooked)">{{ stale ? pnlText(null) : p.noPrice ?? pnlText(p.unbooked) }}</td>
                    <td data-testid="paper-leg-pnl" :class="toneOf(p.total)">{{ pnlText(p.total) }}</td>
                  </tr>
                  <!-- D-10 (ADR-207 (2)): each closed lifecycle: its entry and exit price and its own booked; no Lots 0 row -->
                  <tr v-for="c in g.closed" :key="c.key" class="text-ink-muted" data-testid="paper-closed-leg" :data-leg="c.contractId">
                    <td></td>
                    <td data-testid="paper-closed-instrument"><span class="mr-1 rounded bg-surface-muted px-1 font-semibold">{{ c.side }}</span> <span>{{ c.name }}</span> <span>(closed)</span></td>
                    <td data-testid="paper-closed-qty">{{ c.qtyText }}</td>
                    <td data-testid="paper-closed-entry">{{ pnlText(c.entryText) }}</td>
                    <td data-testid="paper-closed-exit">{{ pnlText(c.exitText) }}<span v-if="c.reasonText" class="block text-[11px] text-ink-muted" data-testid="paper-closed-reason">{{ c.reasonText }}</span></td>
                    <td data-testid="paper-closed-booked">{{ pnlText(c.booked) }}</td>
                    <td data-testid="paper-closed-unbooked">{{ pnlText(null) }}</td><td data-testid="paper-closed-pnl">{{ pnlText(null) }}</td>
                  </tr>
                </tbody>
              </table>
              </div>
              <!-- D-C50 / Sensibull 090-092: the action column. No Convert To Real Trades (ADR-165). Add orders opens the builder on
                   the strategy, where its paper position is Drafts Mode (GC-TP step 3c). -->
              <div class="flex flex-wrap items-start gap-2 md:w-36 md:shrink-0 md:flex-col md:flex-nowrap md:items-stretch" data-testid="paper-actions">
                <HeldNote :held="g.held" note-only />
                <RouterLink :to="builderLink(g)" class="rounded border border-line px-2 py-1 text-center text-accent" data-testid="paper-open-builder">Open in Builder</RouterLink>
                <RouterLink v-if="g.statusWord !== 'Completed'" :to="builderLink(g)" class="rounded border border-line px-2 py-1 text-center text-accent" data-testid="paper-add-orders">Add orders</RouterLink>
                <!-- ADR-330 (54): the Plan button, beside Stops and Exit; the same plan sheet as the builder's Edit plan -->
                <PlanDoor v-if="g.openCount" :strategy-id="g.id" tag="paper" />
                <button v-if="g.openCount && isActionableKind({ position_kind: gk(g) })" type="button" class="rounded border border-line px-2 py-1" :aria-expanded="!!stopsOpen[g.id]" :data-testid="`stops-open-${g.id}`" @click="stopsOpen = { ...stopsOpen, [g.id]: !stopsOpen[g.id] }">Stops</button>
                <ExitButton v-if="g.openCount && isActionableKind({ position_kind: gk(g) })" :blocked="(exitGate.blocked.value && !exitGate.notLive.value) || listStale" :reason="exitGate.reason.value ?? (listStale ? staleText : null) ?? noPriceLine(g) ?? (tickedOpen(g).length ? null : EXIT_TICK_TEXT)" :extra-disabled="!tickedOpen(g).length" class="rounded border border-line px-2 py-1" :data-testid="`exit-selected-${g.id}`" @click="ask(g, tickedOpen(g))">Exit ({{ tickedOpen(g).length }})</ExitButton>
                <p v-if="exitGate.reason.value === NOT_LIVE_EXIT && lastGoodClock" class="text-xs text-ink-muted" data-testid="paper-exit-asof">Last prices: {{ lastGoodClock }} IST.</p>
              </div>
            </div>
            <!-- P10 (ADR-330 (13)): the Plan watch of an open strategy; it re-reads on this list's own good-read token -->
            <MonitoringBadge v-if="g.openCount" :entry="monitoring.entryOf(g.id)" class="mt-2" />
            <PlanWatch :strategy-id="g.id" :unwatched="unwatched(g.id)" :read-tick="goodReadToken" :stale="stale" :view="g.openCount ? planViews.get(String(g.id)) ?? null : undefined" :closed="!g.openCount" compact class="mt-2" />
            <PaperStops v-if="stopsOpen[g.id] && isActionableKind({ position_kind: gk(g) })" :kind="gk(g)" :strategy-id="g.id" :underlying="g.underlying" :legs="stopLegs(g)" :leg-names="legNamesOf(g)" :good-read-token="goodReadToken" @changed="onStopsChanged" />
          </template>
        </div>
      </template>
    </template>
    <!-- GC-TP step 4b round 2 (REQ-109 AC-4; Sensibull 166-173): every exit goes through the shared confirm list, in lots -->
    <PaperConfirmDialog :open="!!confirm" :held-position="!!confirm?.held" :not-live-line="heldNotLiveLine" :kind="confirmKind" :orders="confirm ? confirm.orders : []" :strategy-id="confirm ? confirm.id : ''" :busy="busy" :cancel-off="busy && !!exitOnlyFor" :blocked="exitGate.notLive.value || listStale" :error="dialogError || (confirm && exitGate.notLive.value ? dialogNotLiveText() : '') || (confirm && listStale ? staleText : '')" :state="dialogState" :locked="!!(confirm && isUnknown(confirm.id))" :locked-at-ms="confirm && isUnknown(confirm.id) ? (exitRec.cur(confirm.id)?.at ?? 0) : 0" @confirm="doExit" @cancel="userCancelExit" @orderbook="openOrderbook" />
  </section>
</template>

<script setup>
import { maxProfitLabel } from '@/lib/adjustCompare'
import { NAME_FLOOR_CLASS } from '@/lib/nameFloor'
import { fetchSavedDraft, strategyListLabel } from '@/lib/saveDraft'
import { istClock, istStamp } from '@/lib/displayFormat'
import { PAPER_REREAD_FAILED_TEXT, QUOTE_TIME_UNAVAILABLE_TEXT } from '@/lib/sharedStateText'
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import api, { NEUTRAL_ERROR, NEUTRAL_PARTS } from '@/services/api'
import ListLoadFailed from '@/components/common/ListLoadFailed.vue'
import LoadFailed from '@/components/common/LoadFailed.vue'
import PaperStops from '@/components/strategy/PaperStops.vue'
import PlanWatch from '@/components/strategy/PlanWatch.vue'
import MonitoringBadge from '@/components/common/MonitoringBadge.vue'
import { rulesUnwatched, useMonitoringState } from '@/lib/monitoringState'
import { PLAN_WATCH_BATCH_MAX_ROWS, readPlanWatchBatch } from '@/lib/planWatchBatch'
import { cancelPlanWatchRead, submitPlanWatchRead } from '@/lib/planWatchQueue'
import PlanDoor from '@/components/strategy/PlanDoor.vue'
import AfterChargesTap from '@/components/common/AfterChargesTap.vue'
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import HeldNote from '@/components/strategy/HeldNote.vue'
import { HELD_NOT_CONNECTED_TEXT, HELD_PAUSED_TEXT, PRICE_GREYED_CLASS, notLiveEntryLine, pausedOnce, pausedText, priceScope } from '@/lib/priceState'
import { ALL_CLOSED_TEXT, DECAY_LEFT_TODAY_HEADING, GREEK_COLUMNS, PAPER_NO_FIGURE, PAPER_NOT_CONNECTED, PAPER_PAUSED, SHOW_CLOSED_LABEL, exitRowsFor, isOpenGroup, realExitRowsFor, readPaperList, visibleGroups } from '@/lib/paperList'
import { usePriceFreshness } from '@/lib/priceState'
import { createExitRecords } from '@/lib/exitRecord'
import { NOT_LIVE_EXIT } from '@/lib/priceState'
import { EXIT_TICK_TEXT, exitEndText, exitLegsNotLive, legsNoPrice, usePaperExit } from '@/lib/usePaperExit'
import ExitButton from '@/components/strategy/ExitButton.vue'
import { usePaperRefresh } from '@/lib/usePaperRefresh'
import { EXITED_NOW_LABEL, HELD_TO_EXPIRY_LABEL } from '@/lib/paperDrafts'
import { KIND_UNREAD_LINE, REAL_ROW_TEXT, expiredZeroOf, expiredZeroOfSig, isActionableKind, realNotRefreshedText, recordLineOf } from '@/lib/positionKind'
import { PAPER_CHANGED_ELSEWHERE_TEXT, PAPER_PLACED_NOT_REFRESHED_TEXT, PAPER_STATE, PAPER_UNKNOWN_TEXT, addToPaper, exitStopLines, isOpenChangedRefusal, paperPostOutcome } from '@/lib/tracking'
import { addLockIds, onAddLocksChanged, sameLock, adoptedExitLock, bookOfPositions, decideLock, dropExitLock, dropOrderKey, exitLockFor, exitLockIds, exitUnitsOf, expectedKeyOf, canPersistLocks, lockPersisted, LOCK_STORAGE_REFUSED_TEXT, lockDecidedElsewhere, onExitLocksChanged, orderKeyFor, saveExitLock, sentNow } from '@/lib/unknownLocks'
import { useRouter } from 'vue-router'
import { signOf } from '@/lib/chartCard'

// ADR-330 (10): headlineAbove = the Positions page shows the Paper total in its own header, so this list omits its Total P&L figure
// (and the closed-strategies line that goes with it); it emits `summary` so that header prints the server's figure, never a sum.
// W2-B (ADR-330 (3), (12)): `exitOnlyFor` = a strategy id: the Alerts page mounts this same door for ONE exit, drawing only the
// banner, the door's note and the shared confirm list (no list, no totals). The id is one-shot, acted on by the first good read
// by the same rule as the `exit=` link (open legs, gate not blocked); `exit-closed` is emitted when its dialog ends (confirmed, cancelled or
// closed by the page, with that close's sentence), `exit-not-opened` when the door's first read ends with no dialog.
// D-11: the reasons under one compact row, the paused sentence once.
const compactReasons = (g) => {
  const out = []
  if (!stale.value && g.totalAfter.reason) out.push({ id: 'paper-total-reason', text: g.totalAfter.reason })
  if (!stale.value && g.totalAfter.text === null) out.push({ id: 'paper-compact-reason', text: g.stateText || NO_TOTAL }) // TR-071: a failed refresh says so once, on top
  const keep = pausedOnce(out.map((o) => o.text))
  return out.filter((o) => !quiet(o.text)).filter((o, i) => keep.includes(o.text) && out.findIndex((x) => x.text === o.text) === i)
}
const props = defineProps({ compact: { type: Boolean, default: false }, headlineAbove: { type: Boolean, default: false }, exitOnlyFor: { type: String, default: null }, exitAlertId: { type: Number, default: null }, exitLeg: { type: [Number, Array], default: null }, noticeUp: { type: Boolean, default: false }, only: { type: String, default: null } })
const emit = defineEmits(['summary', 'exit-closed', 'exit-done', 'exit-placed', 'exit-read-stored', 'exit-not-opened', 'watcher'])
let exitForPending = props.exitOnlyFor
// GC-TRACK1 k27: the OPEN leg count; an unreadable open_count shows nothing (never the total). "open" only when closed ones exist.
const legsText = (g) => {
  const n = g.openCount
  if (!Number.isInteger(n) || n < 0) return ''
  const word = n === 1 ? 'leg' : 'legs'
  return n === g.positionCount ? `${n} ${word}` : `${n} open ${word}`
}
const NO_TOTAL = 'No paper total yet: prices are not live'
const BANNER = 'Paper trades - not real money'
const MIXED_BANNER = 'Paper trades are not real money. A real position here only stores your actions; nothing is sent to Zerodha.' // pending owner read
const groupRecordLine = (g) => recordLineOf({ stored_not_sent: g.storedNotSent, record: g.record })
// R1's contract keeps `position_kind` off GET /paper/strategies: a group without the field takes its kind from the strategy list (GET /strategies), else unknown (fail closed)
const kindsById = ref(new Map())
const kindWord = (k) => (k === 'paper' || k === 'real' ? k : 'unknown')
const gk = (g) => (g?.positionKind != null ? g.positionKind : kindWord(kindsById.value.get(String(g?.id))?.position_kind))
async function readKinds() {
  try {
    const rows = (await api.get('/strategies')).data?.strategies
    kindsById.value = new Map(Array.isArray(rows) ? rows.map((r) => [String(r.id), r]) : [])
  } catch { kindsById.value = new Map() } // unreadable: every group without its own field reads unknown
}
const hasReal = computed(() => (items.value ?? []).some((g) => g.readable && gk(g) === 'real'))
// ADR-330 (73): the "Paper mode" box and the Positions "no real positions" sentence are true only when every row is paper (an unread kind is not)
const hasNotPaper = computed(() => (items.value ?? []).some((g) => g.readable && gk(g) !== 'paper'))
// the kind is taken when the dialog opens (ask) and kept on `confirm`, so a later list read cannot re-word an exit in flight; no fallback to paper
const kindOfId = (id) => (confirm.value && String(confirm.value.id) === String(id) ? confirm.value.kind : gk((items.value ?? []).find((g) => g.readable && String(g.id) === String(id)) ?? {})) ?? 'unknown'
const heldOfId = (id) => !!(items.value ?? []).find((g) => g.readable && String(g.id) === String(id))?.held
const confirmKind = computed(() => (confirm.value ? confirm.value.kind ?? 'unknown' : 'paper')) // the kind passes through unchanged: an unknown kind locks the dialog (no fallback to paper)
// ADR-330 (80): the Positions filter. Real = the positions held at the user's broker; Paper = everything that is not real. A row a
// link asked for (?exit= / ?strategy=) stays drawn under Paper, so its exit's result is never out of sight.
const realOnly = computed(() => props.only === 'real')
const linkedId = ref(null)
const inFilter = (g) => (props.only === 'real' ? g.readable && gk(g) === 'real' : props.only !== 'paper' || !g.readable || gk(g) !== 'real' || String(g.id) === linkedId.value)
const EMPTY = 'No paper strategies yet. Build a strategy, then press Add to Paper.'
const figures = [
  { field: 'total', label: 'Total P&L', testid: 'paper-total', reason: 'pauseReason', reasonId: 'paper-total-reason' },
  { field: 'unbooked', label: 'Unbooked P&L', testid: 'paper-unbooked', reason: 'pauseReason', reasonId: 'paper-unbooked-reason' },
  { field: 'booked', label: 'Booked P&L', testid: 'paper-booked', reasonId: 'paper-booked-reason' },
  { field: 'charges', label: 'Charges paid', testid: 'paper-charges', reason: 'chargesReason', reasonId: 'paper-charges-reason' }, // beside, never subtracted
]
// GC-TP R-19b: the card's summary line; each reads one server text and says why when it is absent
const summaryFigures = [
  { id: 'breakeven', label: 'Breakeven', value: (g) => (g.breakevens ? g.breakevens.join(', ') : null), reason: (g) => g.breakevensReason },
  // D-14 (ADR-320 (2)): on the expiry day of the trade the server sends the held figure too; both are labelled, else unchanged
  { id: 'max-profit-hold', label: (g) => maxProfitLabel('Max Profit ' + HELD_TO_EXPIRY_LABEL.toLowerCase(), g.maxProfitAtZero), value: (g) => g.maxProfitHold, reason: () => null, only: (g) => g.maxProfitHold !== null },
  { id: 'max-profit', label: (g) => maxProfitLabel(g.maxProfitHold !== null ? 'Max Profit ' + EXITED_NOW_LABEL.toLowerCase() : 'Max Profit', g.maxProfitAtZero), value: (g) => g.maxProfit, reason: (g) => g.maxProfitReason },
  { id: 'max-loss', label: 'Max Loss', value: (g) => g.maxLoss, reason: (g) => g.maxLossReason },
]
const greeksOpen = ref({})
// ADR-330 (19) (g.name is already unquoted and the label maker unquotes once, so it is wrapped again): name, then (#id, expiry): one distinct expiry among the group's positions prints it, several or none print only the number
const groupLabel = (g) => strategyListLabel({ name: typeof g.name === 'string' ? `"${g.name}"` : null, id: g.id, expiries: g.expiries ?? [], fallback: `Strategy ${g.id}` })
const legName = (g, contractId) => g.positions.find((p) => p.contractId === contractId)?.name ?? String(contractId)
const totalFigures = [
  { id: 'total', field: 'total', reason: 'totalReason', reasonId: 'totals-reason', label: 'Total P&L' },
  { id: 'booked', field: 'booked', reason: 'totalReason', reasonId: 'totals-booked-reason', label: 'Booked P&L' },
  { id: 'unbooked', field: 'unbooked', reason: 'totalReason', reasonId: 'totals-unbooked-reason', label: 'Unbooked P&L' },
  { id: 'decay', field: 'decay', reason: 'decayReason', reasonId: 'totals-decay-reason', label: 'Total Decay' },
  { id: 'charges', field: 'charges', reason: 'chargesReason', reasonId: 'totals-charges-reason', label: 'Charges paid' }, // D-14: says which charges
]
// the server's text, printed as sent (a missing figure is a dash); the colour follows the server's sign, read from its text
// GC-ICFIX u123 (ADR-263): the Total P&L figure is the reply's after-charges text with "(after charges)", or the before text with
// "(before charges)" and the reason (lib/tracking afterFigure); every other figure is its own text and reason, unchanged
const TODAY_FIGURE = { id: 'today', field: 'total', label: 'Today' } // D-68
const AFTER_OF = { total: 'totalAfter', booked: 'bookedAfter', unbooked: 'unbookedAfter' } // u124: Booked / Unbooked follow the same rule
const shownFig = (src, f) => {
  if (stale.value) return { label: f.label, text: null, reason: null, breakdown: null } // TR-071: the dash here, the sentence once (pageLine)
  if (AFTER_OF[f.field]) {
    const a = src[AFTER_OF[f.field]]
    return { label: `${f.label} ${a.label}`.trim(), text: a.text, reason: quiet(a.reason) ? null : a.reason, breakdown: a.breakdown }
  }
  const r = f.reason && src[f.field] === null ? src[f.reason] : null
  return { label: f.label, text: src[f.field], reason: quiet(r) ? null : r }
}
const pnlText = (v) => (v === null || v === undefined || stale.value ? PAPER_NO_FIGURE : v)
const toneOf = (v) => stale.value ? '' : ({ profit: 'text-profit', loss: 'text-loss' })[signOf(String(v ?? '').replace(/,/g, '').replace('−', '-'))] ?? ''
const builderLink = (g) => ({ path: '/strategy/builder', query: { strategy: String(g.id) } })

const items = ref(null)
const totals = ref(null)
const today = ref(null)
const heldTotals = ref(null) // ADR-330 (80): the server's "Held at my broker P&L"; null while nothing is held
const showClosed = ref(false)
const shown = computed(() => visibleGroups(items.value ?? [], showClosed.value))
const listed = computed(() => shown.value.filter(inFilter)) // ADR-330 (80): the cards the Positions filter draws
const unwatched = (id) => rulesUnwatched(monitoring.entryOf(id)) // issue 627
const monitoring = useMonitoringState(() => shown.value.filter((g) => g.openCount).map((g) => g.id)) // Lane Y item 1: one read for every open row
const errorParts = ref(null)
// D-05 r3: a failed or unreadable refresh with a list on screen: figures paused, no exit from old prices
const { readOk } = usePriceFreshness({ readFailed: errorParts, held: items })
const stale = computed(() => !readOk.value)
// UX-A09 (ADR-330 (56), R2 FC2): when two or more open strategies are paused the PAGE says so once; no tile, figure or total repeats the
// sentence. One paused strategy: its own tile carries the line (unchanged). A failed refresh (stale) keeps its own banner and rules.
const scope = computed(() => priceScope(shown.value.filter((g) => g.readable && g.openCount > 0), (g) => g.state === 'PAUSED' || g.state === 'NOT_CONNECTED'))
const many = computed(() => !stale.value && scope.value.scope === 'many')
const quiet = (t) => many.value && typeof t === 'string' && (t.includes(HELD_PAUSED_TEXT) || t.includes(HELD_NOT_CONNECTED_TEXT)) // the paper lines contain the held ones
// FJ2-1 (TG D-TG-5): a strategy with no broker session (NOT_CONNECTED) counts too, and the server words its reasons "prices not live": the page prints the paused sentence once, with its time.
const pageLine = computed(() => {
  // TR-071: a failed refresh pauses every figure; the sentence is said once: by the totals strip above this list (headlineAbove), else here
  // ADR-330 (81): a page line that speaks for a held position carries no "Paper"
  const forHeld = shown.value.some((g) => g.held && (stale.value || scope.value.ids.has(g.id)))
  const unpapered = (l) => (forHeld && typeof l === 'string' ? l.replace(/^Paper (?=P&L paused)/, '') : l)
  if (stale.value) return props.headlineAbove || props.exitOnlyFor ? null : unpapered(pausedNow.value)
  if (!many.value || props.noticeUp) return null
  const lines = pausedOnce(shown.value.filter((g) => scope.value.ids.has(g.id)).flatMap((g) => [g.stateText, g.pauseReason]))
  return unpapered(lines.find((l) => l.includes(HELD_PAUSED_TEXT)) ?? lines[0] ?? PAPER_PAUSED)
})
const greyOf = (g) => (many.value && scope.value.ids.has(g.id) ? PRICE_GREYED_CLASS : '')
// Phase 4 (F2): the Exit gate of the page, the same one as the builder's book panel (no contracts-changed mark on this list)
// Lane U hotfix 27 Nov (A-H #209): the open dialog's own legs are judged on the LATEST GOOD read too (exitLegsNotLive, the one rule), not only a failed read
const dialogLegsNotLive = () => {
  const c = confirm.value
  if (!c) return false
  if (c.held) return false // ADR-330 (79): the user types a held exit's price, so no live leg price is waited for
  if (c.kind === 'real') return false // a real position has no paper legs to price: the server stores the record and refuses a closed market (ADR-330 (60)) before it stores anything
  const g = (items.value ?? []).find((x) => String(x.id) === String(c.id))
  return exitLegsNotLive(g?.state, g?.positions?.map((p) => ({ id: p.contractId, live: p.live })), c.orders.map((o) => o.contract_id))
}
// TD O-3: the ticked legs of a group (or of the open dialog) that have no price, by name; null when the block is not about named legs (a failed read keeps the general sentence)
const noPriceIdsOf = (g, ids) => (stale.value ? null : legsNoPrice(g?.state, g?.positions?.map((p) => ({ id: p.contractId, live: p.live })), ids))
const namesOfIds = (g, ids) => ids.map((id) => g.positions.find((p) => p.contractId === id)?.name).filter(Boolean)
const noPriceNames = (g) => { const ids = noPriceIdsOf(g, tickedOpen(g).map((p) => p.contractId)); return ids ? namesOfIds(g, ids) : null }
const noPriceLine = (g) => { const n = g.held ? null : noPriceNames(g); return n ? exitEndText('no_price', n) : null } // a held exit needs no app price (ADR-330 (79))
function dialogNotLiveText() {
  const c = confirm.value
  const g = (items.value ?? []).find((x) => String(x.id) === String(c?.id))
  const ids = g ? noPriceIdsOf(g, c.orders.map((o) => o.contract_id)) : null
  return ids ? exitEndText('no_price', namesOfIds(g, ids)) : exitEndText('not_live', c.names)
}
// Lane F1c (29 Nov 2026, review round 2 F2): another tab decided an unknown exit of a strategy this page holds, so the rows on screen are OLDER than the book. `listStale` is set at that release
// (releaseForeignDecided) and cleared only by a good read that STARTED after it (`staleFrom`: a read already in flight when the flag was set may carry the old book) and has landed (show()).
// It feeds the gate as `pending` (blocked, no sentence of its own: the page shows PAPER_PLACED_NOT_REFRESHED_TEXT, the builder's line for the same wait), and ask() / doExit() check it themselves: the one path every press passes.
const listStale = ref(false)
let staleFrom = 0
const staleZero = ref(null) // ADR-362: that action recorded an expired leg at 0.00 ('all' / 'some')
const staleReal = ref(false) // this tab's own stored action was a REAL position's: never "placed" wording
const staleOwn = ref(false) // why: this tab's own 201 ("Placed on paper..." is true) or another tab's decision (owner 29 Nov: its own sentence; the placed words could be false there)
const ownNotReadText = computed(() => (staleReal.value ? realNotRefreshedText(staleZero.value) : PAPER_PLACED_NOT_REFRESHED_TEXT))
const staleText = computed(() => (staleOwn.value ? ownNotReadText.value : PAPER_CHANGED_ELSEWHERE_TEXT))
// #884: what a failed read says when the page may not claim "nothing was changed": this tab's stored exit, another tab's decision (ADR-330 (75)),
// or an order of unknown result, held by this page or by this browser (ADR-330 (74)). '' = the usual failed-list message.
const lockTick = ref(0) // the browser's locks are not reactive: bumped when another tab writes one and on every failed read
const unreadOrderLine = computed(() => {
  if (listStale.value) return staleOwn.value ? (staleReal.value ? realNotRefreshedText(staleZero.value) : PAPER_REREAD_FAILED_TEXT) : PAPER_CHANGED_ELSEWHERE_TEXT
  if (Object.values(exitRec.recs).some((r) => r.state === 'unknown')) return PAPER_UNKNOWN_TEXT
  if (!errorParts.value || lockTick.value < 0) return ''
  // only an order of a strategy this list holds (all of them when nothing loaded): never a basket preparation (`execute:<id>`) or a strategy no longer listed
  const listed = items.value === null ? null : new Set(items.value.map((g) => String(g.id)))
  return [...exitLockIds(), ...addLockIds()].some((id) => (listed ? listed.has(String(id)) : /^\d+$/.test(String(id)))) ? PAPER_UNKNOWN_TEXT : ''
})
// ADR-330 (79), (28): a held exit is saved like a held entry: with prices not live the user ticks the line first (a roll or a
// part exit stores the index value the app last held; the server refuses it without the tick)
const heldNotLiveLine = computed(() => {
  const c = confirm.value
  if (!c?.held) return ''
  const g = (items.value ?? []).find((x) => String(x.id) === String(c.id))
  return g && g.state !== 'LIVE' ? notLiveEntryLine(lastGoodAt.value) : ''
})
const exitGate = usePaperExit({ readFailed: errorParts, held: items, busy: () => busy.value, pending: () => listStale.value, changed: false, notLive: dialogLegsNotLive })
const loading = ref(true)
const lastGoodAt = ref(null)
const pausedNow = computed(() => pausedText(lastGoodAt.value))
// ADR-340: the page says the line once, and only when this whole list is read (a failed or unreadable read, or a row that
// cannot be read, may hide a trade nobody asked about)
const listRead = computed(() => !loading.value && !errorParts.value && !stale.value && !!items.value && items.value.every((g) => g.readable))
watch(() => [monitoring.asking.value, monitoring.watcherLine.value, listRead.value], ([asking, line, loaded]) => emit('watcher', { asking, line, loaded }), { immediate: true })
const summary = computed(() => ({
  totalAfter: totals.value ? (quiet(totals.value.totalAfter.reason) ? { ...totals.value.totalAfter, reason: null } : totals.value.totalAfter) : null, // UX-A09: the page notice says it once
  held: heldTotals.value ? { totalAfter: quiet(heldTotals.value.totalAfter.reason) ? { ...heldTotals.value.totalAfter, reason: null } : heldTotals.value.totalAfter, closedNote: heldTotals.value.closedNote, leftOut: heldTotals.value.leftOut, storedAsOf: heldTotals.value.storedAsOf ?? null } : null,
  closedNote: totals.value ? totals.value.closedNote : null,
  storedAsOf: totals.value ? totals.value.storedAsOf ?? null : null, // F3 MUST: the oldest stored-close time, with its date, for the totals strip
  stale: stale.value || (!loading.value && !!errorParts.value), // a failed FIRST read (no list held) is paused too, with the same reason as the list (ADR-330 (10))
  pausedLine: pausedNow.value, // FJ2-1: the paused sentence with the time of the last good prices, for the totals strip
  heldPausedLine: pausedText(lastGoodAt.value, true), // ADR-330 (81): the same for the held total
  loaded: !loading.value && items.value !== null,
  affected: scope.value.count, // ADR-330 (56): the page's price notice decides by this count
  hasNotPaper: hasNotPaper.value,
}))
watch(summary, (v) => emit('summary', v), { immediate: true, flush: 'sync' })
// goodReadToken: the token of the last good read; an open Stops panel reads its own list again when it changes (S-23)
const goodReadToken = shallowRef(null)
// Lane Y item 2: ONE Plan watch request for the rows shown (Lane H's batch route), 1 to 20 ids; more rows: more batches through the
// page-wide queue (one read in flight). A bad row's view is its own: the others are untouched. Nothing is computed here.
const planViews = shallowRef(new Map())
const planIds = computed(() => shown.value.filter((g) => g.openCount).map((g) => g.id).sort((a, b) => a - b))
const batchKeys = []
// Lane FJ r3 (PC W-03): a row the batch answers "not_read" is no answer yet: it shows "Updating the numbers..." (view.retrying) and is asked again in the next
// batch through the same page-wide queue, alone, at most NOT_READ_RE_ASKS times per good read; after that the plain not-read line shows. The other rows are untouched.
const NOT_READ_RE_ASKS = 3
const reAsks = new Map() // id -> re-asks made since the last good read
function readPlanBatches() {
  reAsks.clear()
  while (batchKeys.length) cancelPlanWatchRead(batchKeys.pop())
  askBatches(planIds.value, 'positions-batch')
}
const retryRounds = []
function askBatches(ids, name) {
  for (let i = 0; i < ids.length; i += PLAN_WATCH_BATCH_MAX_ROWS) {
    const chunk = ids.slice(i, i + PLAN_WATCH_BATCH_MAX_ROWS)
    const key = `${name}-${i}`
    batchKeys.push(key)
    submitPlanWatchRead(key, 'compact', async () => {
      const got = await readPlanWatchBatch(chunk)
      const next = new Map(planViews.value)
      const again = []
      for (const [id, v] of got) {
        if (v.state === 'superseded') continue
        const made = reAsks.get(id) ?? []
        if (v.state === 'not_read' && made.length < NOT_READ_RE_ASKS) { reAsks.set(id, [...made, 'ask']); again.push(id); next.set(id, { ...v, retrying: true }) } else next.set(id, v)
      }
      planViews.value = next
      if (again.length) askBatches(again.sort((a, b) => a - b), `positions-retry-${retryRounds.push('r')}`)
    })
  }
}
watch([() => planIds.value.join(','), goodReadToken], readPlanBatches, { immediate: true })
onBeforeUnmount(() => { while (batchKeys.length) cancelPlanWatchRead(batchKeys.pop()) })
const stopsOpen = ref({})
// R-10: a Stop row for each OPEN contract, keyed by the contract id the reply carries (a digit string sent as is)
const legNamesOf = (g) => Object.fromEntries(g.positions.map((p) => [p.contractId, p.name])) // D-44: the one leg label, for the form and the list
const stopLegs = (g) => g.positions.filter((p) => p.open).map((p) => ({ index: p.contractId, label: legNamesOf(g)[p.contractId], contractId: String(p.contractId), ...(stale.value ? {} : { ltpText: p.ltpText }) })) // a failed read shows no leg cost (no field, no line)

const ticks = ref({})
const isTicked = (id, c) => !!ticks.value[id]?.includes(c)
function tick(id, c, on) {
  const rest = (ticks.value[id] ?? []).filter((x) => x !== c)
  ticks.value = { ...ticks.value, [id]: on ? [...rest, c] : rest }
}
const canExit = (p) => p.open && p.lots !== null // a quantity that is not whole lots cannot be exited in lots
const tickedOpen = (g) => g.positions.filter((p) => canExit(p) && isTicked(g.id, p.contractId))

const confirm = ref(null)
// Lane U hotfix (27 Nov, ADR-016..019; PC T1-22): the ONE record of every strategy's latest exit attempt (lib/exitRecord.js). Every writer of a
// final sentence goes through it; the dialog shows the record's refusal / "not stored" sentence while open, the note lines show the rest.
const exitRec = createExitRecords()
const isUnknown = (id) => exitRec.cur(id)?.state === 'unknown'
const inDialog = (r) => !!confirm.value && String(confirm.value.id) === r.key && (r.state === 'refused' || r.state === 'not_stored')
const noteLines = computed(() => exitRec.lines(inDialog))
// Lane U r1 (ADR-016/017/019): the ONE rule of an unknown outcome. `unresolved[strategyId]` = { names, units, seq } is set when a POST
// ends unknown (503 / no answer / 408 / 429 / superseded). While it stands: Confirm of that strategy is off (never on a timer), a re-opened
// Exit shows the unknown sentence, and only a good re-read that STARTED after the reply decides it (stored -> done note; legs unchanged
// -> "not stored", Confirm may be on; anything else -> the usual changed-elsewhere end). `readSeq` counts reads as they start.
let readSeq = 0
const busy = ref(false)
const dialogError = computed(() => { const r = confirm.value ? exitRec.cur(confirm.value.id) : null; return r && (r.state === 'refused' || r.state === 'not_stored') ? r.text : '' }) // the record's sentence, shown inside the confirm list
const dialogState = ref(PAPER_STATE.READY) // fix/paper-dialog-safe: the dialog's answer state (tracking.js PAPER_STATE)
const router = useRouter()

// O-1: the paused sentence of a failed read carries the time of the last good prices (the one formatter, priceState.pausedText); none known: the sentence alone
const lastGoodClock = computed(() => (lastGoodAt.value ? istClock(lastGoodAt.value) : null)) // never a load time: the answer's own
function show({ data, token }) {
  const hadExit = !props.compact && router?.currentRoute.value.query.exit !== undefined
  const exitId = takeExitParam() ?? takeExitFor()
  const read = readPaperList(data)
  if (read === null) {
    if (props.exitOnlyFor && exitId !== null) emit('exit-not-opened')
    errorParts.value = NEUTRAL_PARTS // the open dialog stays, blocked with the not-live line (hotfix 27 Nov) // an unreadable answer keeps the last loaded list, like a failed read
  } else {
    items.value = read.groups
    if (listStale.value && (token?.seq ?? 0) >= staleFrom) { listStale.value = false; staleOwn.value = false } // F1c: a read that started after the release has LANDED: the rows are the book again
    totals.value = read.totals
    heldTotals.value = read.heldTotals
    today.value = read.today
    errorParts.value = null
    if (dialogState.value === PAPER_STATE.REFUSED) dialogState.value = PAPER_STATE.READY // a good read unlocks a refused, unchanged Confirm; the server's text stays
    lastGoodAt.value = typeof data?.answered_at === 'string' ? data.answered_at : null // UX-A01: the time of the prices the page still shows
    goodReadToken.value = token // the token travels with the answer from the read that made it
    settle(items.value, token?.seq ?? 0, token?.sentAt ?? NaN) // Opus round 2 (R2-6, Lane F3): no send time = no decision (decideLock keeps the lock), never the answer's time
    const act = () => { const opening = openExitFromLink(exitId); if (props.exitOnlyFor && exitId !== null) Promise.resolve(opening).then(sayIfNotOpened); if (!hadExit && !props.exitOnlyFor) openStopsFromLink() }
    if (read.groups.some((g) => g.readable && g.positionKind === null) || exitId !== null || router?.currentRoute.value.query.strategy !== undefined) readKinds().then(act, act) // the exit link of a real position names no paper group: its kind comes from the same read
    else act()
  }
  loading.value = false
}
// S-14 (ADR-330 (10)): the Live card's Exit links here with `exit=<strategy id>` (Positions list only, never the compact one).
// The parameter is ONE-SHOT: consumed (dropped from the route) on the first answer of any kind, acted on only if that answer is good,
// so a later timer read or a back-navigation never opens the dialog without a new click. It acts only when `strategy` is absent or
// equal, and only on a group the list itself draws as open (isOpenGroup, the list's own rule). It never throws into show().
const EXIT_NOTE = 'This strategy has no open paper legs to exit.'
function takeExitFor() { const id = exitForPending; exitForPending = null; return id === null ? null : String(id) }
// #761: the Alerts door was asked for its dialog and drew a note instead (the page frees its Exit buttons)
function sayIfNotOpened() { if (!confirm.value) emit('exit-not-opened') }
function takeExitParam() {
  if (props.compact || !router) return null
  const q = router.currentRoute.value.query
  if (q.exit === undefined) return null
  const { exit, ...rest } = q
  try { router.replace({ query: rest }) } catch { /* the route stays as it is; the parameter was read once */ }
  const id = String(Array.isArray(exit) ? exit[0] : exit)
  const strategy = q.strategy === undefined ? undefined : String(Array.isArray(q.strategy) ? q.strategy[0] : q.strategy)
  return strategy !== undefined && strategy !== id ? null : id
}
// ADR-330 (21): the Live card's "Stops" link (`strategy=<id>`, no `exit`) opens that trade's Stops panel and scrolls to its card, once
// (the first good answer); an id the list does not show opens nothing and says nothing; the list is never filtered.
let stopsLinkDone = false
function openStopsFromLink() {
  if (stopsLinkDone || props.compact || !router) return
  stopsLinkDone = true
  const q = router.currentRoute.value.query.strategy
  const id = q === undefined ? null : String(Array.isArray(q) ? q[0] : q)
  const g = id === null ? null : (items.value ?? []).find((x) => x.readable && x.openCount && String(x.id) === id) // Stops is drawn only for open legs
  if (!g) { if (id !== null) openRealStops(id); return } // a REAL position has no paper group: its Stops panel is drawn from its saved legs
  linkedId.value = id
  stopsOpen.value = { ...stopsOpen.value, [g.id]: true }
  scrollTo.value = g.id
}
const cards = {} // the drawn card element of each group, by strategy id (a function ref)
const scrollTo = ref(null) // the strategy id whose card is scrolled to once it is drawn
watch(scrollTo, (id) => { if (id !== null) { cards[id]?.scrollIntoView?.({ block: 'start' }); scrollTo.value = null } }, { flush: 'post' })
const isExitLeg = (contractId) => props.exitLeg === null || [props.exitLeg].flat().map(String).includes(String(contractId))
function openExitFromLink(id) {
  if (id === null) return // no new request: an earlier note stays until the user leaves
  linkedId.value = id
  exitRec.clear(id)
  if (confirm.value || busy.value) return
  try {
    const g = (items.value ?? []).find((x) => isOpenGroup(x) && String(x.id) === id)
    if (!g) { return openRealExit(id) } // no open paper group: a REAL position has no paper book, its legs are its saved plan's (R1: the exit is stored as a record)
    if (g && !isActionableKind({ position_kind: gk(g) })) { exitRec.note(id, g.positionKindText ?? KIND_UNREAD_LINE); return } // fail closed: the link and the alert door obey the same gate as the buttons
    const rows = g ? g.positions.filter((p) => canExit(p) && isExitLeg(p.contractId)) : [] // a leg stop's alert offers its own leg only, never another
    if (!rows.length) exitRec.note(id, EXIT_NOTE)
    else if (exitGate.blocked.value && !exitGate.notLive.value) exitRec.note(id, exitGate.reason.value ?? EXIT_NOTE)
    else ask(g, rows)
  } catch {
    exitRec.note(id, EXIT_NOTE)
  }
}
const realStops = ref(null) // { id, underlying, legs, legNames } of the REAL position whose Stops panel is open (no paper group to hang it on)
async function openRealStops(id) {
  try {
    const row = kindsById.value.get(String(id))
    if (!row || row.position_kind !== 'real') return // paper with no open legs, unknown, none, missing: nothing is drawn (fail closed)
    const legs = realExitRowsFor((await fetchSavedDraft(api, row.id)).legs, row.underlying)
    if (legs === null) return
    realStops.value = { id: row.id, underlying: row.underlying, legs: legs.map((o) => ({ index: o.contract_id, label: o.text, contractId: String(o.contract_id) })), legNames: Object.fromEntries(legs.map((o) => [o.contract_id, o.text])) }
  } catch { realStops.value = null }
}
async function openRealExit(id) {
  try {
    const row = kindsById.value.get(String(id))
    if (!row || row.position_kind !== 'real') { exitRec.note(id, EXIT_NOTE); return } // paper with no open legs, unknown, none, missing: nothing to offer (fail closed)
    if (exitGate.blocked.value && !exitGate.notLive.value) { exitRec.note(id, exitGate.reason.value ?? EXIT_NOTE); return }
    const saved = await fetchSavedDraft(api, row.id)
    const orders = realExitRowsFor(saved.legs, row.underlying)?.filter((o) => isExitLeg(o.contract_id)) ?? null
    if (orders === null || !orders.length) { exitRec.note(id, EXIT_NOTE); return }
    if (confirm.value || busy.value) return
    exitRec.clear(id)
    dialogState.value = isUnknown(row.id) ? PAPER_STATE.UNKNOWN : PAPER_STATE.READY
    confirm.value = { id: row.id, kind: 'real', orders, names: orders.map((o) => o.text), units: [] }
  } catch {
    exitRec.note(id, EXIT_NOTE)
  }
}
// D-05 r2: a failed read keeps the last loaded list (and any open Stops panel) under an error banner marked as last loaded
function fail(e) {
  if (takeExitFor() !== null) emit('exit-not-opened')
  takeExitParam() // one-shot: a failed first read consumes the parameter and opens nothing
  errorParts.value = e?.parts ?? NEUTRAL_PARTS
  lockTick.value++
  loading.value = false
}

const { refresh, refreshNow } = usePaperRefresh({
  key: () => 'list',
  read: async () => { const token = { seq: ++readSeq, sentAt: sentNow() }; return { data: (await api.get('/paper/strategies')).data, token } },
  onData: show,
  onError: fail,
})
onMounted(refresh)
// N-21: a Save / Cancel / fired stop in the Stops panel: read the list now, not at the next tick (no new timer)
// FJ2-9 (T3-10): the one failed-load rule: a Retry under the failed read (the list, if one is held, stays under the banner)
function onRetry() { try { refreshNow() } catch { /* the list says its own read failed */ } }
function onStopsChanged() { try { refreshNow() } catch { /* the list says its own read failed */ } }

let keptRefusal = null // #731: the strategy whose dialog shows an "open quantity changed" refusal
// a read that changes the open contracts of the group being exited ends the exit's open question
function settle(now, seq = 0, sentAt = NaN) {
  adoptLocks(now, seq)
  decideUnresolved(now, seq, sentAt)
  const c = confirm.value
  if (c) {
    if (busy.value || isUnknown(c.id)) return // a difference is the pending exit's own doing: wait for the reply, then decide (Lane U r1)
    const g = now.find((x) => x.id === c.id)
    const stillOpen = g && g.readable && c.units.every((u) => g.positions.some((p) => p.contractId === u.id && p.units === u.units))
    if (!stillOpen && keptRefusal !== c.id) endExit('changed', c.names)
  }
}
// a good read that started after the unknown reply decides it: stored (every exited leg reduced), unchanged, or something else.
// A "not stored" is only the page's guess: a later good read showing the legs reduced replaces it with placed (the server is the authority).
function decideUnresolved(now, seq, sentAt = NaN) {
  for (const r of Object.values(exitRec.recs)) {
    if ((r.state !== 'unknown' && r.state !== 'not_stored') || seq <= r.readSeq) continue // started before the reply: it may predate the exit
    const id = r.key
    const g = now.find((x) => String(x.id) === id)
    if (!g || !g.readable) { if (r.state === 'unknown') exitRec.drop(id); continue } // the usual changed-elsewhere end follows (the stored lock stays: only a good read of its book ends it)
    if (r.state === 'unknown' && exitLockFor(id)) { // F3: decide the lock that is STORED now: another tab's newer lock (its post still out or not) replaces this page's copy and keeps blocking
      const stored = adoptedExitLock(id, Date.now())
      if (stored && !sameLock(stored, r.lock)) { r.lock = stored; r.at = Number.isFinite(stored.at) ? stored.at : r.at }
    }
    const d = decideLock(r.lock, bookOfPositions(g.positions), sentAt) // the ONE decision (lib/unknownLocks.js): the whole book, the exited legs' units, never money
    const open = !!confirm.value && String(confirm.value.id) === id
    if (d.verdict === 'stored') {
      dropExitLock(id, r.lock); dropOrderKey(id, 'exit') // the server's book decided it: the action is over, its key with it
      exitRec.settle(id, r.id, 'placed', exitEndText('done', r.names, { kind: kindOfId(id), held: heldOfId(id), expiredZero: expiredZeroOfSig(r.lock?.sig) }, NEUTRAL_ERROR))
      // an EARLIER exit read back as stored: the server answered its alert in that exit's own transaction. It may not be the open door's
      if (props.exitOnlyFor === id) emit('exit-read-stored')
      if (open) { ticks.value = { ...ticks.value, [id]: [] }; cancelExit() }
    } else if (r.state === 'unknown' && d.verdict === 'not_stored') {
      // Lane FJ item 1: unchanged proves "not stored" only for a read SENT more than UNKNOWN_EXIT_READ_AFTER_MS after the client gave up (the first request can still commit);
      // never a timer: until such a read answers, the lock stays and so does its key. The key is kept for the resend (a late commit then answers it as placed).
      dropExitLock(id, r.lock)
      exitRec.settle(id, r.id, 'not_stored', exitEndText('not_stored', r.names, null, NEUTRAL_ERROR), { readSeq: seq })
      if (open) dialogState.value = PAPER_STATE.READY
    } else if (r.state === 'unknown' && d.verdict === 'changed') { dropExitLock(id, r.lock); dropOrderKey(id, 'exit'); exitRec.drop(id) } // the book changed in some other way: the changed-elsewhere end follows
  }
}
// Lane FJ item 1 (c): the lock of this BROWSER (lib/unknownLocks.js, localStorage): a list opened (or reloaded, or a second tab) while an exit of unknown outcome is undecided
// gets the lock back as an unknown record; this very read, which started after the reply, may decide it. A lock the page holds already is left as it is.
function adoptLock(id, seq, now) {
  const stored = exitLockFor(id)
  if (!stored) return false
  const cur = exitRec.cur(id)
  if (cur && cur.state === 'pending') return true // this very instance's post is out
  if (cur && cur.state === 'unknown') { // F4: a lock another tab rewrote later (it gave up later) moves the give-up time on
    if (!sameLock(stored, cur.lock)) { const fresh = adoptedExitLock(id, Date.now()); if (fresh) { cur.lock = fresh; cur.at = Number.isFinite(fresh.at) ? fresh.at : cur.at } } // F3: the stored lock is the one decided
    return true
  }
  const lock = adoptedExitLock(id, Date.now()) // a lock written by another tab or an earlier instance: the 130 s rule counts from its give-up (or, for a post that was still out, from now)
  const g = (now ?? items.value ?? []).find((x) => String(x.id) === String(id))
  const names = lock.names.length ? lock.names : g?.positions?.filter((p) => p.open).map((p) => p.name) ?? []
  const attempt = exitRec.begin(id, names, lock.units ?? [])
  exitRec.settle(id, attempt, 'unknown', '', { readSeq: seq, at: lock.at ?? Date.now(), lock }) // Group A R1 (b): the adopting read is NOT "after the reply" (no reply exists for an adopted lock): only a later read decides
  return true
}
function adoptLocks(now, seq) { for (const id of new Set([...exitLockIds(), ...(now ?? []).map((g) => String(g.id))])) adoptLock(id, seq, now) } // every listed strategy too: an unreadable store locks them all
// Lane W2 (I-139) + Lane F1b item 1 (Opus review): a lock that vanished from the store is NOT a decision: another tab's decision and a WIPE (site data cleared) look the same, and a wipe takes the
// request key too. So nothing is released here. The record this page holds keeps its own copy of the lock (`r.lock`, never written back: two tabs would pass it to each other), the list is read
// again, and `decideUnresolved` decides it as for any lock: a book that moved is "stored" at once (the usual case of another tab's stored exit), an unchanged one only past the window
// counted on this page's monotonic clock. Until then the dialog stays on the unknown sentence and Confirm sends nothing.
function releaseForeignDecided() {
  const gone = (items.value ?? []).map((g) => String(g.id)).filter((id) => exitRec.cur(id)?.state === 'unknown' && !exitLockFor(id))
  if (!gone.length) return
  let reread = false
  for (const id of gone) {
    const rec = exitRec.cur(id)
    if (!lockDecidedElsewhere(id, rec.lock)) { reread = true; continue } // no marker: a wipe or an unknown removal; the held lock waits for a deciding read
    listStale.value = true
    staleOwn.value = false // another tab decided: a foreign reason wins over an own one
    // F1c: the book moved or may have moved under these rows: no exit from them until a read that starts now has landed
    staleFrom = readSeq + 1
    if (confirm.value && String(confirm.value.id) === id) endExit('changed', confirm.value.names, null, id)
    else exitRec.drop(id) // another page said it DECIDED this very lock
    reread = true
  }
  if (reread) { try { refreshNow() } catch { /* the list says its own read failed */ } }
}
let offLocks = null
let offAddLocks = null
onMounted(() => {
  offAddLocks = onAddLocksChanged(() => { lockTick.value++ })
  offLocks = onExitLocksChanged(() => { // another tab of this browser wrote a lock: it holds here too, an open dialog of that strategy turns to the unknown sentence at once
    lockTick.value++
    if (!items.value) return
    adoptLocks(items.value, readSeq + 1)
    if (confirm.value && isUnknown(confirm.value.id)) dialogState.value = PAPER_STATE.UNKNOWN
    releaseForeignDecided()
  })
})
onBeforeUnmount(() => { offLocks?.(); offAddLocks?.() })
// #762: a dialog the page closed (or a decided exit) carries its sentence to the door's page, which outlives this door; a Cancel has none
watch(confirm, (now, was) => { if (was && !now && props.exitOnlyFor) emit('exit-closed', exitRec.cur(was.id)?.text ?? '') })
// Hotfix 27 Nov (ADR-016..019, ADR-328 (4), owner T1-02): endExit is the ONE door of an Exit that ends without an order or with a
// refusal; it always leaves a sentence naming the leg(s). 'changed': the legs really changed (or the group cannot be read): the dialog
// closes, the ticks go (N-04, ADR-330 (17): nothing staged outlives it, and it never comes back by itself) and the note says why.
// 'not_live': a failed read does NOT close an open dialog: it stays, Confirm is blocked, the line is in the dialog (computed from `stale`).
// 'refused': the server's four parts in the dialog. 'busy': a note. With no dialog open every reason is the note.
function endExit(reason, legNames, parts = null, key = confirm.value?.id ?? '*') {
  if (reason === 'unknown') { exitRec.put(key, 'unknown', '', { names: legNames, readSeq }); return } // its sentence is the dialog's (PAPER_UNKNOWN_TEXT)
  const text = exitEndText(reason, legNames, parts, NEUTRAL_ERROR)
  if (reason === 'changed') { closeByPage(); exitRec.put(key, 'changed', text, { names: legNames }); return }
  if (reason === 'done') { exitRec.put(key, 'placed', text); return }
  if (confirm.value && reason === 'refused') { exitRec.put(key, 'refused', text); return }
  if (confirm.value && reason === 'not_live') return // shown in the dialog while stale
  exitRec.note(key, text)
}
function closeByPage() {
  const c = confirm.value
  if (c) ticks.value = { ...ticks.value, [c.id]: [] }
  cancelExit()
}
// ADR-330 (78)(b): through a page's Exit door, Cancel waits for the reply of a sent exit: closing would lose the accepted answer the page stores
function userCancelExit() {
  if (busy.value && props.exitOnlyFor) return
  cancelExit()
}
function cancelExit() {
  if (confirm.value) { const r = exitRec.cur(confirm.value.id); if (r && (r.state === 'refused' || r.state === 'not_stored')) exitRec.drop(confirm.value.id) } // Cancel clears the dialog's own sentence
  confirm.value = null
  keptRefusal = null
  dialogState.value = PAPER_STATE.READY
}

function ask(g, rows) {
  if (listStale.value) return // F1c: the rows are older than another tab's decision; the Exit control says so (PAPER_PLACED_NOT_REFRESHED_TEXT), nothing opens
  // ADR-330 (60): the Exit control always opens the dialog and the dialog decides (an unresolved unknown outcome, a not-live read or a leg without a price show their sentence there, Confirm off). ask() returns early only when the gate is blocked for busy or checking (not for not-live; this page's usePaperExit gets no `pending` or `unresolved` input, so the gate never blocks for those); a busy post or unreadable rows end below with their note, and an unresolved unknown outcome is read from the lock (isUnknown, the dialog's UNKNOWN state, Confirm off), not from the gate.
  if (exitGate.blocked.value && !exitGate.notLive.value) return
  adoptLock(g.id, readSeq + 1) // a lock of another tab or an earlier page instance comes back before anything is offered
  const orders = exitRowsFor(rows)
  const names = rows.map((p) => p.name)
  if (busy.value) return endExit('busy', names, null, g.id)
  if (orders === null || !orders.length) return endExit('changed', names, null, g.id)
  exitRec.clear(g.id)
  dialogState.value = isUnknown(g.id) ? PAPER_STATE.UNKNOWN : PAPER_STATE.READY // an unresolved unknown outcome shows its sentence again, Confirm off
  confirm.value = { id: g.id, kind: gk(g), held: !!g.held, orders, names, units: rows.map((p) => ({ id: p.contractId, units: p.units })) }
}

// the dialog posts the rows as edited (lots x lot size, the typed price); a refusal stays in the dialog with the server's text
// Lane FJ item 1: ONE key rule (lib/unknownLocks.js orderKeyFor): the key is the dialog's, made at this Confirm press; the same orders of the same strategy while their
// record is open (unknown, or "not stored") send the key already held; a lock of an undecided exit (this tab, another tab, an earlier instance) sends nothing.
async function doExit(orders, _held = null, ticked = false, dialogKey = null) {
  const c = confirm.value
  if (!c) return endExit('changed', [])
  if (busy.value) return endExit('busy', c.names)
  if (listStale.value) return // F1c: no order on rows older than another tab's decision; the dialog shows the reused sentence, Confirm is off
  if (exitGate.notLive.value) return endExit('not_live', c.names) // prices paused (a failed read, or a leg of this dialog not live on the last good read): no POST; the dialog says which leg and why
  if (isUnknown(c.id) || adoptLock(c.id, readSeq + 1)) { dialogState.value = PAPER_STATE.UNKNOWN; return } // F6: this instance's own unknown record counts, whatever storage says; fail closed: an exit of unknown outcome is undecided: nothing is sent until a good re-read decides it
  if (!canPersistLocks()) { exitRec.put(c.id, 'refused', LOCK_STORAGE_REFUSED_TEXT); dialogState.value = PAPER_STATE.READY; return } // F1b F-E: a lock this browser cannot keep is lost by a reload and the next Confirm would send a second order: nothing is sent
  const sig = JSON.stringify(orders)
  const key = orderKeyFor(c.id, sig, dialogKey, 'exit')
  const attempt = exitRec.begin(c.id, c.names, c.units) // ONE record per attempt: every answer below goes through it
  busy.value = true
  dialogState.value = PAPER_STATE.READY
  const g = (items.value ?? []).find((x) => String(x.id) === String(c.id))
  const book = g ? bookOfPositions(g.positions) : null // the WHOLE book the orders go against (one key for every page), the exited legs' signed units, and the book they should leave
  const lock = { at: Date.now(), out: true, before: book?.key ?? null, units: exitUnitsOf(orders, book) ?? c.units, expected: expectedKeyOf(orders, book), names: c.names, key, sig, seen: book ? null : Date.now() } // `seen`: a lock whose book could not be read counts from the post
  saveExitLock(c.id, lock)
  if (!lockPersisted('exit', c.id, key)) { // F1b (Opus review): the real write is the check; a lock or key only this page's memory holds is lost by a reload
    dropExitLock(c.id, { key, at: lock.at }); dropOrderKey(c.id, 'exit')
    exitRec.settle(c.id, attempt, 'refused', LOCK_STORAGE_REFUSED_TEXT)
    busy.value = false
    return
  }
  // written BEFORE the post goes out (`out`: `at` is when it went out): a list left, reloaded or opened in a second tab meanwhile is covered too; a definite answer removes it
  let reply = null
  try {
    reply = await addToPaper(api, c.id, orders, [], null, null, null, c.held && ticked, key, props.exitAlertId) // no suggestion ids: { orders, client_request_id } plus exit_alert_id from the Alerts door
  } catch (e) {
    const outcome = paperPostOutcome(e)
    dialogState.value = outcome
    if (outcome === PAPER_STATE.UNKNOWN && c.kind === 'real' && !c.held) {
      // a HELD position keeps its own book, so its stored exit or roll does move the legs: it takes the lock below, as paper does.
      // A real position with no book: its answer is always definite (201 + record = stored, a refusal = nothing stored); a lost reply is NEVER decided by the legs (they never move):
      // the lock ends, the order key stays, so Confirm again re-sends the SAME key and the server answers the first result (R1)
      dropExitLock(c.id, { key, at: lock.at })
      exitRec.drop(c.id)
    } else if (outcome === PAPER_STATE.UNKNOWN) {
      const gaveUp = Date.now()
      const gave = { ...lock, at: gaveUp, out: false, seen: book ? null : gaveUp } // `at` is now when the client gave up
      saveExitLock(c.id, gave)
      exitRec.settle(c.id, attempt, 'unknown', '', { readSeq, at: gaveUp, lock: exitLockFor(c.id) ?? gave })
    }
    if (outcome === PAPER_STATE.REFUSED) { // a definite answer (a 4xx, 580 too; 581 and 583 are UNKNOWN, see paperPostOutcome): nothing stored, the lock and the key end; the next attempt is a new action
      dropExitLock(c.id, { key, at: lock.at }); dropOrderKey(c.id, 'exit')
      exitRec.settle(c.id, attempt, 'refused', exitEndText('refused', c.names, e?.parts, NEUTRAL_ERROR)) // all four parts + the legs
      if (isOpenChangedRefusal(e)) keptRefusal = c.id // #731: the next read must not close the dialog over it
    }
    busy.value = false
    return
  }
  dropExitLock(c.id, { key, at: lock.at }); dropOrderKey(c.id, 'exit') // stored (a repeat of the same key answered 201 too): the action is over
  // STORED (201): the server answered, so the order exists: placed replaces whatever the page guessed meanwhile (unknown / not stored / changed)
  if (props.exitOnlyFor) emit('exit-placed')
  if (confirm.value && String(confirm.value.id) === String(c.id)) confirm.value = null
  ticks.value = { ...ticks.value, [c.id]: [] }
  busy.value = false
  // ADR-355 (5): the reply names the stops this exit removed, a waiting one included (pending owner read)
  const doneText = [exitEndText('done', c.names, { orders: reply?.orders, sent: orders.length, kind: c.kind ?? 'unknown', held: !!c.held, expiredZero: expiredZeroOf(orders) }, NEUTRAL_ERROR), ...exitStopLines(reply?.cancelled_stops)].join(' ')
  exitRec.settle(c.id, attempt, 'placed', doneText)
  if (props.exitOnlyFor) emit('exit-done', doneText) // the Alerts page keeps the done line after this door closes (a real exit says "Not sent to Zerodha")
  if (!listStale.value) staleOwn.value = true // F1c (owner 29 Nov, review finding 2): this tab's own 201: the rows on screen are older than the book until a read that starts now has landed
  listStale.value = true
  staleReal.value = c.kind === 'real'
  staleZero.value = c.kind === 'real' && c.held ? expiredZeroOf(orders) : null
  staleFrom = readSeq + 1
  try { refreshNow() } catch { /* the list says its own read failed */ }
}
// the unknown-outcome link: the strategy's builder shows its book (Orderbook) read from the server
function openOrderbook() {
  const c = confirm.value
  cancelExit()
  if (c && router) router.push({ path: '/strategy/builder', query: { strategy: String(c.id) } })
}
</script>
