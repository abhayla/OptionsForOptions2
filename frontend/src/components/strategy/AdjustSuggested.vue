<!-- "Suggested for you" (ADR-248, ADR-249, ADR-365): one or two approaches in the order of the user's own setting, above the
     Compare table, which keeps its own order (REQ-156 AC-4). Every word and figure is the server's; nothing is worked out or
     sorted here. -->
<template>
  <section class="min-w-0 rounded-lg border border-line bg-surface p-3" data-testid="adjust-suggested">
    <h3 class="text-sm font-semibold" data-testid="adjust-suggested-title">{{ block.title }}</h3>
    <p class="mt-1 text-xs text-ink-muted" data-testid="adjust-suggested-intro">{{ block.intro }}</p>
    <p v-if="block.order_text" class="mt-1 text-sm" data-testid="adjust-suggested-order">{{ block.order_text }}</p>
    <p v-if="block.message" class="mt-1 text-sm" role="status" data-testid="adjust-suggested-message">{{ block.message }}</p>
    <div v-if="block.cards.length" class="mt-2 grid min-w-0 grid-cols-1 gap-3 min-[900px]:grid-cols-2">
      <article v-for="c in block.cards" :key="c.id" class="min-w-0 rounded border border-line p-3" :data-testid="`adjust-suggested-card-${c.id}`">
        <h4 class="text-sm font-semibold">{{ c.name }}</h4>
        <p class="mt-1 text-xs text-ink-muted">{{ c.explanation }}</p>
        <dl class="mt-2 flex flex-col gap-1 text-sm">
          <div v-for="r in c.rows" :key="r.id" class="flex flex-wrap justify-between gap-x-3" :data-testid="`adjust-suggested-row-${c.id}-${r.id}`">
            <dt class="text-ink-muted">{{ r.label }}<span v-if="r.order_note" class="text-xs"> ({{ r.order_note }})</span></dt>
            <dd class="text-right tabular-nums">
              {{ r.text }}
              <div v-if="r.at_index_zero" class="text-xs text-ink-muted">{{ MAX_PROFIT_AT_ZERO_LABEL }}</div>
              <div v-if="r.unavailable_reason" class="text-xs text-ink-muted" data-testid="adjust-suggested-reason">{{ r.unavailable_reason }}</div>
            </dd>
          </div>
        </dl>
        <h5 class="mt-2 text-xs font-semibold">{{ block.shaped_title }}</h5>
        <ul class="text-xs text-ink-muted" :data-testid="`adjust-suggested-shaped-${c.id}`"><li v-for="t in c.shaped_by" :key="t">{{ t }}</li></ul>
        <p v-for="n in c.notes" :key="n.what_happened" class="mt-1 text-xs text-warn" data-testid="adjust-suggested-note">{{ n.what_happened }}</p>
      </article>
    </div>
    <p v-if="block.more_text" class="mt-2 text-xs text-ink-muted" data-testid="adjust-suggested-more">{{ block.more_text }}</p>
    <p v-if="block.rest_text" class="mt-1 text-xs text-ink-muted" data-testid="adjust-suggested-rest">{{ block.rest_text }}</p>
    <div v-if="block.not_offered.length" class="mt-2" data-testid="adjust-suggested-not-offered">
      <h4 class="text-xs font-semibold">{{ block.not_offered_title }}</h4>
      <ul class="text-xs">
        <li v-for="n in block.not_offered" :key="n.id" :data-testid="`adjust-suggested-not-${n.id}`"><span class="font-semibold">{{ n.name }}</span>: {{ n.reason }}</li>
      </ul>
    </div>
  </section>
</template>

<script setup>
import { MAX_PROFIT_AT_ZERO_LABEL } from '@/lib/adjustCompare'

defineProps({ block: { type: Object, required: true } }) // the reply's `suggested`
</script>
