<!-- ADR-340 (PROPOSED; REQ-115 AC-6, REQ-165 AC-6): one plain line saying the background watcher is running, printed exactly as
     the server sent it (its time is the worker's own heartbeat). No health colour and no dot (REQ-049 reserves those). `text`
     null = the server did not positively say it: nothing is shown. -->
<script setup>
defineProps({ text: { type: String, default: null } })
</script>

<template>
  <p v-if="text" class="text-xs text-ink-muted" data-testid="watcher-running-line">{{ text }}</p>
</template>
