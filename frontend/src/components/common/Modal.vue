<!-- ADR-193 UI-018: a modal dialog (Save, Charges; S-116). 420 px wide, 12 px radius, 32 px padding, 20 px/600 title,
     close "x" top right, the `actions` slot as a full-width pair at the bottom (secondary left, primary right).
     Esc, the "x" and an overlay click emit `close`; focus moves into the dialog and returns on close. -->
<script setup>
import { inject, nextTick, ref, watch } from "vue";
import Icon from "./Icon.vue";
import { trapTab } from "./focusTrap.js";

const props = defineProps({
  open: { type: Boolean, required: true },
  title: { type: String, required: true },
  // where focus goes on close when the opener is hidden by then (a menu item the menu hides): a visible element
  fallbackFocus: { type: String, default: "" },
  closeDisabled: { type: Boolean, default: false }, // the caller ignores `close` for now: the "x" looks it
});
// W-195 review 1: the root is teleported to <body>, so a sticky or transformed ancestor (the Builder's left column)
// can never trap it under another stacking context; attributes go to the root element, not the teleport.
defineOptions({ inheritAttrs: false });
// Unit tests render in place (tests/setup.js provides false): a stubbed Teleport would remount the content on every render.
const teleportOn = inject("dialog-teleport", true);
const emit = defineEmits(["close"]);
const dialog = ref(null);
let returnTo = null;

watch(
  () => props.open,
  async (isOpen) => {
    if (isOpen) {
      returnTo = document.activeElement;
      await nextTick();
      // a field marked data-autofocus takes focus (typing works at once); otherwise the frame does
      const first = dialog.value?.querySelector('[data-autofocus]');
      (first ?? dialog.value)?.focus();
    } else {
      const visible = returnTo && returnTo.isConnected && (returnTo.offsetParent !== null || returnTo.getClientRects().length > 0);
      const target = visible ? returnTo : props.fallbackFocus ? document.querySelector(props.fallbackFocus) : returnTo;
      if (target && typeof target.focus === "function") target.focus();
      returnTo = null;
    }
  },
  { immediate: true },
);
function onKey(e) {
  if (e.key === "Escape") {
    e.preventDefault();
    emit("close");
    return;
  }
  trapTab(e, dialog.value);
}
</script>

<template>
  <Teleport to="body" :disabled="!teleportOn">
    <div
      v-if="open"
      class="fixed inset-0 z-[60] flex items-center justify-center p-4"
      data-testid="modal-root"
      v-bind="$attrs"
      @keydown="onKey"
    >
      <div
        class="absolute inset-0 bg-ink/30"
        data-testid="modal-overlay"
        @click="emit('close')"
      />
      <div
        ref="dialog"
        role="dialog"
        aria-modal="true"
        :aria-label="title"
        tabindex="-1"
        class="relative flex max-h-[calc(100dvh-2rem)] w-[420px] max-w-full flex-col rounded-xl bg-surface p-8 shadow-drawer focus:outline-none"
        data-testid="modal"
      >
        <button
          type="button"
          class="absolute top-4 right-4 flex h-8 w-8 items-center justify-center rounded-md text-ink-muted hover:bg-surface-muted hover:text-ink disabled:opacity-50"
          :disabled="closeDisabled"
          aria-label="Close"
          data-testid="modal-close"
          @click="emit('close')"
        >
          <Icon name="close" :size="18" />
        </button>
        <h2 class="shrink-0 pr-8 text-xl font-semibold text-ink" data-testid="modal-title">
          {{ title }}
        </h2>
        <!-- GC-ICFIX Issue 6: the frame is capped to the window; only this body scrolls, the actions below stay pinned -->
        <div class="-mx-1 mt-4 min-h-0 flex-1 overflow-y-auto px-1 text-sm text-ink" data-testid="modal-body"><slot /></div>
        <!-- a result/error line after a button press goes in the `status` slot: pinned with the buttons, own small scroll if tall -->
        <div v-if="$slots.status" class="mt-3 max-h-32 shrink-0 overflow-y-auto" data-testid="modal-status"><slot name="status" /></div>
        <div
          v-if="$slots.actions"
          class="mt-6 grid shrink-0 grid-cols-2 gap-3"
          data-testid="modal-actions"
        >
          <slot name="actions" />
        </div>
      </div>
    </div>
  </Teleport>
</template>
