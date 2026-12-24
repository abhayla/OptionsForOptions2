<!-- REQ-081 AC-1, AC-2: the net premium line (Get / Pay, per unit) and the Charges action. Display only: every figure is the
     server's own string (summary.net_premium, charges_breakdown); the browser parses, adds and compares no money (ADR-008).
     An absent net premium is '-' with the server's reason, never 0.00 and never a partial sum. Net premium: screen 012. -->
<!-- GC-UI step 3b (D-A04 / D-A21, REQ-152 AC-1, AC-2): the net premium total is the server's whole-rupee `amount_display`
     after Get / Pay (the server's side), the per-unit price keeps paise as sent, and the server's exact sentence
     ("Pay ₹5,707.00") is in the net premium "?" (REQ-152 AC-3). An older reply without `amount_display` shows "-". -->
<script setup>
import { computed } from "vue";
import FigureHint from "@/components/common/FigureHint.vue";
import ChargesBreakdown from "@/components/strategy/ChargesBreakdown.vue";
import { displayOrDash } from "@/lib/summaryFigures";
import { UPDATING_NUMBERS_TEXT } from "@/lib/sharedStateText";

const SIDE_WORD = { get: "Get", pay: "Pay" };
const props = defineProps({
  netPremium: { type: Object, default: null }, // summary.net_premium: {amount, side, per_unit, text, reason}; null with no legs
  charges: { type: Object, default: null }, // charges_breakdown; null when no rates or a leg cannot be priced
  basisText: { type: String, default: null }, // summary.price_basis_text: which prices the Get uses ("At plan prices" / "At paper fill prices")
  planLine: { type: String, default: null }, // summary.plan_line: a paper trade's plan credit, the server's one line
  paperCharges: { type: Object, default: null }, // Drafts Mode: the paper reply's charges (paid, cost to close, inside Max Profit); wins over `charges`
  holding: { type: Boolean, default: false }, // the tiles' own hold: the figures here are another leg set's until the reply lands
});
const netText = computed(() => {
  const shown = displayOrDash(props.netPremium?.amount_display);
  const side = SIDE_WORD[props.netPremium?.side];
  return shown !== "-" && side ? `${side} ${shown}` : shown;
});
</script>

<template>
  <div
    v-if="netPremium || charges || paperCharges"
    class="mt-4 px-4 text-sm min-w-0"
    data-testid="money-summary"
  >
    <!-- GC-UI polish D-A20: ONE line (Sensibull screens 011, sb-01): per unit, then the total, then Charges with its icon.
         The words are ours; below 640 px the line may wrap rather than overflow. -->
    <div
      class="flex flex-nowrap items-center gap-x-3 whitespace-nowrap max-[639px]:flex-wrap"
      data-testid="money-line"
    >
      <div v-if="holding" data-testid="net-premium">
        <span class="text-gray-500">Net premium: </span><span class="font-medium" data-testid="net-premium-text">{{ UPDATING_NUMBERS_TEXT }}</span>
      </div>
      <div
        v-else-if="netPremium"
        class="flex items-center gap-1 max-[639px]:flex-wrap max-[639px]:whitespace-normal"
        data-testid="net-premium"
      >
        <span class="text-gray-500">Net premium: </span>
        <template v-if="netPremium.text">
          <span
            v-if="netPremium.per_unit"
            class="text-gray-500"
            data-testid="net-premium-per-unit"
            >({{ netPremium.per_unit_display ?? '—' }} per unit)</span
          >
          <span class="font-medium" data-testid="net-premium-text" :data-raw="netPremium.text">{{
            netText
          }}</span>
          <FigureHint id="net_premium" :lines="[netPremium.text]" />
        </template>
        <template v-else>
          <span class="font-medium" data-testid="net-premium-text">-</span>
          <span
            v-if="netPremium.reason"
            class="whitespace-normal text-gray-500"
            data-testid="net-premium-reason"
            >({{ netPremium.reason }})</span
          >
        </template>
      </div>
      <ChargesBreakdown v-if="!holding && (paperCharges || charges)" :breakdown="paperCharges ? null : charges" :paper="paperCharges" />
    </div>
    <p v-if="basisText && !holding" class="mt-0.5 text-xs text-gray-500" data-testid="money-basis">{{ basisText }}</p>
    <p v-if="planLine && !holding" class="text-xs text-gray-500" data-testid="plan-line">{{ planLine }}</p>
  </div>
</template>
