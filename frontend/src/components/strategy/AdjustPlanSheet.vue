<!-- GC-ADJ2 step 4 (REQ-161 AC-1..AC-4, REQ-158 AC-5; mockup screen 4 "When tracking starts: this strategy's plan"): the plan
     sheet. It opens after the paper orders are placed (or from the tracking panel's Plan entry, `edit`), pre-filled from the
     server: the strategy plan if it has one, else the type's active playbook. "Use playbook as is" accepts in one click;
     picking another playbook refills every field from the server's prefill for it; Save sends the fields as typed and the
     server names the one that is not valid. A shape with no playbook shows the server's generic text and Close only.
     Every word is the server's; the browser computes nothing. -->
<template>
  <Modal :open="open" :title="labels.title || ' '" @close="emit('close')">
    <div data-testid="plan-sheet">
      <LoadFailed v-if="loadError && !sheet" :text="loadError" prefix="plan-sheet" @retry="load()" />
      <p v-else-if="loading && !sheet" class="text-sm text-ink-muted" data-testid="plan-sheet-loading">{{ PLAN_LOADING_TEXT }}</p>
      <template v-else-if="sheet && sheet.kind === 'generic'">
        <p class="text-sm" data-testid="plan-sheet-generic">{{ sheet.text }}</p>
      </template>
      <template v-else-if="sheet && sheet.kind === 'sheet'">
        <p v-if="loadError" class="text-sm" role="alert" data-testid="plan-sheet-pick-error">{{ loadError }}</p>
        <p class="text-sm text-ink-muted" data-testid="plan-sheet-type">{{ sheet.typeName }}</p>
        <label class="mt-3 block text-sm font-medium">{{ labels.playbook }}
          <select class="mt-1 h-10 w-full rounded border border-line px-2" data-testid="plan-playbook" :value="form.playbookId" :disabled="busy" @change="pick($event.target.value)">
            <option v-for="p in sheet.playbooks" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
        </label>
        <p v-if="refilledFrom" class="mt-1 text-xs text-ink-muted" data-testid="plan-refilled">{{ PLAN_REFILLED_TEXT(refilledFrom) }}</p>
        <p v-if="derived.target || derived.stop" class="mt-1 text-xs text-ink-muted" data-testid="plan-derived-reason">{{ LEVEL_DERIVED_TEXT }}</p>
        <p v-if="clash" class="mt-1 text-sm" role="alert" data-testid="plan-levels-clash">{{ LEVEL_CLASH_TEXT }}</p>
        <!-- issue 953: while a save or reset is out no box can change, so what the sheet shows when it closes is what was sent -->
        <fieldset :disabled="busy" class="mt-3 grid grid-cols-2 gap-3" data-testid="plan-fields">
          <label class="block text-sm font-medium">{{ labels.target }}
            <input v-model="form.target" class="mt-1 h-10 w-full rounded border border-line px-2 disabled:cursor-not-allowed disabled:opacity-50" inputmode="decimal" data-testid="plan-target" :disabled="derived.target === 'percent'" @input="typed('target')" />
            <span v-if="form.targetWords" class="mt-1 block text-xs font-normal text-ink-muted" data-testid="plan-target-words">{{ form.targetWords }}</span>
          </label>
          <label class="block text-sm font-medium">{{ labels.target_rupees }}
            <input v-model="form.targetRupees" class="mt-1 h-10 w-full rounded border border-line px-2 disabled:cursor-not-allowed disabled:opacity-50" inputmode="decimal" data-testid="plan-target-rupees" :disabled="derived.target === 'rupees'" @input="typed('target_rupees')" />
            <span v-if="form.targetRupeeWords" class="mt-1 block text-xs font-normal text-ink-muted" data-testid="plan-target-rupee-words">{{ form.targetRupeeWords }}</span>
          </label>
          <label class="block text-sm font-medium">{{ labels.stop }}
            <input v-model="form.stop" class="mt-1 h-10 w-full rounded border border-line px-2 disabled:cursor-not-allowed disabled:opacity-50" inputmode="decimal" data-testid="plan-stop" :disabled="derived.stop === 'percent'" @input="typed('stop')" />
            <span v-if="form.stopWords" class="mt-1 block text-xs font-normal text-ink-muted" data-testid="plan-stop-words">{{ form.stopWords }}</span>
            <!-- F7: the server's reason when no stop can be shown (expiry kind not known); nothing when it sent none -->
            <span v-if="sheet.stopKindReason" class="mt-1 block text-xs font-normal text-ink-muted" data-testid="plan-stop-kind-reason">{{ sheet.stopKindReason }}</span>
          </label>
          <label class="block text-sm font-medium">{{ labels.stop_rupees }}
            <input v-model="form.stopRupees" class="mt-1 h-10 w-full rounded border border-line px-2 disabled:cursor-not-allowed disabled:opacity-50" inputmode="decimal" data-testid="plan-stop-rupees" :disabled="derived.stop === 'rupees'" @input="typed('stop_rupees')" />
            <span v-if="form.stopRupeeWords" class="mt-1 block text-xs font-normal text-ink-muted" data-testid="plan-stop-rupee-words">{{ form.stopRupeeWords }}</span>
            <span v-if="form.stopWarning" class="mt-1 block text-xs font-normal text-ink-muted" data-testid="plan-stop-warning">{{ form.stopWarning }}</span>
          </label>
          <!-- ADR-377: the server's sentence when no loss stop of the plan can work; nothing when it sent none -->
          <p v-if="sheet.noStopWords" class="col-span-full rounded border border-line p-2 text-sm font-medium" role="status" data-testid="plan-no-loss-stop">{{ sheet.noStopWords }}</p>
          <label class="block text-sm font-medium">{{ labels.max_adjustments }}
            <input v-model="form.maxAdjustments" class="mt-1 h-10 w-full rounded border border-line px-2" inputmode="numeric" data-testid="plan-max" />
          </label>
          <label class="block text-sm font-medium">{{ labels.time_exit }}
            <input v-model="form.timeExit" type="time" class="mt-1 h-10 w-full rounded border border-line px-2" data-testid="plan-time" />
          </label>
          <label class="block text-sm font-medium">{{ labels.time_exit_on }}
            <input v-model="form.timeExitOn" type="date" class="mt-1 h-10 w-full rounded border border-line px-2" data-testid="plan-time-on" />
          </label>
        </fieldset>
        <button type="button" class="mt-3 text-sm font-semibold text-accent underline" data-testid="plan-customise" :disabled="busy" @click="customise">{{ labels.customise }}</button>
        <button v-if="canReset" type="button" class="ml-4 mt-3 text-sm font-semibold text-accent underline" data-testid="plan-reset" :disabled="busy" @click="resetAsking = true">{{ labels.reset }}</button>
        <div v-if="resetAsking" class="mt-2 rounded border border-line p-2" data-testid="plan-reset-confirm">
          <p class="text-sm">{{ labels.reset_confirm }}</p>
          <div class="mt-2 flex gap-2">
            <button type="button" class="rounded border border-line px-2 py-1 text-sm" :disabled="busy" data-testid="plan-reset-yes" @click="reset">{{ labels.reset }}</button>
            <button type="button" class="rounded border border-line px-2 py-1 text-sm" :disabled="busy" data-testid="plan-reset-no" @click="resetAsking = false">Cancel</button>
          </div>
        </div>
        <div v-if="resetDone" class="mt-2 text-xs text-ink-muted" data-testid="plan-reset-markers">
          <p v-if="!resetDone.changed.length && !resetDone.off.length">{{ labels.reset_put_back_none }}</p>
          <p v-if="resetDone.changed.length">{{ labels.reset_put_back }} {{ markerNames(resetDone.changed, resetDone.names).join(', ') }}</p>
          <p v-if="resetDone.off.length">{{ labels.reset_put_back_off }} {{ markerNames(resetDone.off, resetDone.names).join(', ') }}</p>
        </div>
      </template>
      <AlertStylePicker v-if="open && sheet" :strategy-id="strategyId" />
    </div>
    <template v-if="errorParts || notConfirmed" #status>
      <ErrorMessage v-if="errorParts" :parts="errorParts" compact prefix="plan-error" data-testid="plan-error" />
      <p v-else class="text-sm" role="alert" data-testid="plan-not-confirmed">{{ PLAN_NOT_CONFIRMED_TEXT }}</p>
    </template>
    <template #actions>
      <button type="button" class="h-10 rounded-lg border border-line px-3 font-medium" data-testid="plan-close" @click="emit('close')">{{ labels.close }}</button>
      <template v-if="sheet && sheet.kind === 'sheet'">
        <button type="button" class="h-10 rounded-lg border border-line px-3 font-medium disabled:opacity-50" data-testid="plan-save" :disabled="busy || loading || clash" @click="save">{{ labels.save }}</button>
        <button type="button" class="h-10 rounded-lg bg-accent px-3 font-medium text-white disabled:opacity-50" data-testid="plan-use-as-is" :disabled="busy || loading" @click="useAsIs">{{ labels.use_as_is }}</button>
      </template>
    </template>
  </Modal>
</template>

<script setup>
import { computed, inject, ref, watch } from 'vue'
import { getActivePinia } from 'pinia'
import { routerKey } from 'vue-router'
import Modal from '@/components/common/Modal.vue'
import LoadFailed from '@/components/common/LoadFailed.vue'
import ErrorMessage from '@/components/common/ErrorMessage.vue'
import AlertStylePicker from '@/components/strategy/AlertStylePicker.vue'
import { useBuilderHold } from '@/stores/builderHold'
import api from '@/services/api'
import { PLAN_LOADING_TEXT, PLAN_LOAD_FAILED_TEXT, PLAN_NOT_CONFIRMED_TEXT, PLAN_PICK_TIMED_OUT_TEXT, PLAN_REFILLED_TEXT, PLAN_TIMED_OUT_TEXT } from '@/lib/sharedStateText'
import { planSaveResult } from '@/lib/planSaveResult'
import { asIsBody, customiseUrl, fetchLevels, fetchTriggerLabels, markerNames, fetchPlan, formOf, resetPlan, saveBody, sendPlan } from '@/lib/adjustPlan'
import { saveStamp, savedSince } from '@/lib/planSaveClock'

const props = defineProps({
  open: { type: Boolean, default: false },
  strategyId: { type: Number, default: null },
  // true: the strategy already has a plan and Save edits it (PUT); false: the first plan is accepted (POST)
  edit: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'saved'])
const router = inject(routerKey, null)
// S-11: the unsaved form is held in the builder-hold store while Customise triggers is open; no store (no pinia) = behave as before
const planHold = () => { try { return getActivePinia() ? useBuilderHold() : null } catch { return null } }
let baseKey = '' // the server's reading as this sheet loaded it (equality only)

const sheet = ref(null)
const form = ref(formOf(null))
const busy = ref(false)
const loadError = ref('')
const loading = ref(false)
const errorParts = ref(null)
const labels = computed(() => sheet.value?.labels ?? {})
// P8 (ADR-330 (9), (32)): Reset to playbook shows only for a saved plan whose playbook is still listed, with the server's own words for it
const resetAsking = ref(false)
const resetDone = ref(null) // T2-19: what the reset put back (the server's put_back / put_back_off of the reply, as sent)
const canReset = computed(() => {
  const s = sheet.value
  const id = s?.plan?.playbookId
  return props.edit && s?.kind === 'sheet' && Number.isInteger(id) && s.playbooks.some((p) => p.id === id) &&
    !!labels.value.reset && !!labels.value.reset_confirm
})
async function reset() {
  if (busy.value) return
  const id = props.strategyId
  busy.value = true
  errorParts.value = null
  notConfirmed.value = false
  try {
    const out = await planSaveResult(() => resetPlan(api, props.strategyId), { readable: (r) => r.kind === 'sheet' })
    resetAsking.value = false
    if (out.kind === 'refused') { errorParts.value = out.parts; return } // a refusal (playbook deleted): the server's sentence
    if (out.kind === 'not_confirmed') { notConfirmed.value = true; return }
    const read = out.value
    sheet.value = read
    picked.value = false // the sheet now shows the saved plan again; an untouched Save is no new choice
    form.value = { ...read.prefill }
    resetDone.value = { changed: read.putBack, off: read.putBackOff, names: {} }
    if (read.putBack.length || read.putBackOff.length) { // D-TG2-1: name the triggers in words (never the raw key)
      const names = await fetchTriggerLabels(api, props.strategyId)
      if (id === props.strategyId && resetDone.value) resetDone.value = { ...resetDone.value, names }
    }
    resetAsking.value = false
    emit('saved', read)
  } finally {
    busy.value = false
  }
}
const refilledFrom = ref('') // the playbook name the fields were just refilled from; empty on open, reopen and failed reads
const picked = ref(false) // #753: the user chose a playbook in the selector (a new acceptance); false on open and on every plain read

async function load(pickId = null, pickName = '') {
  const id = props.strategyId
  loadError.value = ''
  refilledFrom.value = ''
  resetAsking.value = false
  resetDone.value = null
  errorParts.value = null
  loading.value = true
  const stamp = saveStamp(id)
  try {
    const read = await fetchPlan(api, id, pickId)
    if (id !== props.strategyId) return // another strategy was opened while this read was out
    if (savedSince(id, stamp)) return // began before a save of this strategy: it must not put the old plan back (plan-save-1127)
    if (read.kind === 'invalid') {
      sheet.value = null
      loadError.value = PLAN_LOAD_FAILED_TEXT
      return
    }
    sheet.value = read
    if (read.kind === 'sheet') {
      form.value = { ...read.prefill }
      baseKey = JSON.stringify([read.prefill, read.plan])
      if (pickId === null) {
        // S-11: the form held while Customise triggers was open comes back, if the server's plan is as it was; else the server's wins
        const held = planHold()?.takePlan(id) ?? null
        if (held && held.base === baseKey) form.value = { ...read.prefill, ...held.form }
      } else planHold()?.clearPlan()
      picked.value = pickId !== null
      if (pickId !== null) refilledFrom.value = pickName
    }
  } catch (e) {
    if (id !== props.strategyId) return
    const timedOut = e?.code === 'ECONNABORTED'
    if (pickId !== null && sheet.value?.kind === 'sheet') { // D-38: a pick that failed leaves the sheet and what was typed as they are
      loadError.value = timedOut ? PLAN_PICK_TIMED_OUT_TEXT : PLAN_LOAD_FAILED_TEXT
      return
    }
    sheet.value = null
    loadError.value = timedOut ? PLAN_TIMED_OUT_TEXT : PLAN_LOAD_FAILED_TEXT
  } finally {
    if (id === props.strategyId) loading.value = false
  }
}
// TR-074 / ADR-330 (5) "either ... or": a level is typed in ONE box. Once the server has worked out the other box of a pair, that box
// is read-only (shown, not editable) until the typed box is cleared; two boxes the user typed (server could not reconcile them)
// block Save with one line. Nothing the user typed is overwritten or emptied by the other box.
const LEVEL_DERIVED_TEXT = 'The greyed box is worked out from the box you typed. To type in it, clear the box you typed.'
const LEVEL_CLASH_TEXT = 'Both boxes of one level are filled in. Clear one of them to save.'
const pairState = (f, typedFlags, last, percent, rupees) => {
  const reconciled = percent.trim() !== '' && rupees.trim() !== '' && !typedFlags.percent && !typedFlags.rupees
  return reconciled ? (last === 'rupees' ? 'percent' : 'rupees') : null
}
const derived = computed(() => ({
  target: pairState(form.value, form.value.targetTyped, form.value.targetLast, form.value.target, form.value.targetRupees),
  stop: pairState(form.value, form.value.stopTyped, form.value.stopLast, form.value.stop, form.value.stopRupees),
}))
const clash = computed(() => !!(form.value.targetTyped.percent && form.value.targetTyped.rupees) ||
  !!(form.value.stopTyped.percent && form.value.stopTyped.rupees))
const levelsRun = { target: 0, stop: 0 } // per level, only the newest reply is applied (a slow earlier one never overwrites a later one)
/** ADR-330 (5) / S-12: typing in one box of a percent / rupee pair asks the server for both figures and the hint words;
 *  the other box and the hints are filled from the reply (the browser computes nothing). The typed box is the one saved. */
async function typed(field) {
  const isTarget = field.startsWith('target')
  const rupees = field.endsWith('_rupees')
  const f = form.value
  if (isTarget) f.targetLast = rupees ? 'rupees' : 'percent'
  else f.stopLast = rupees ? 'rupees' : 'percent'
  // I-208: which boxes of the pair hold what the user typed (a box the server filled in is not one); Save sends both when both are
  const flagKey = isTarget ? 'targetTyped' : 'stopTyped'
  f[flagKey] = { ...f[flagKey] } // own copy: the prefill's object is shared with the server reading
  const mine = f[flagKey]
  const side = rupees ? 'rupees' : 'percent'
  const otherSide = rupees ? 'percent' : 'rupees'
  mine[side] = true
  const own = isTarget ? (rupees ? f.targetRupees : f.target) : (rupees ? f.stopRupees : f.stop)
  const other = isTarget ? (rupees ? 'target' : 'targetRupees') : (rupees ? 'stop' : 'stopRupees')
  const words = isTarget ? ['targetWords', 'targetRupeeWords'] : ['stopWords', 'stopRupeeWords', 'stopWarning']
  const level = isTarget ? 'target' : 'stop'
  const run = ++levelsRun[level]
  const stamp = saveStamp(props.strategyId)
  const otherTyped = mine[otherSide] // the other box holds what the user typed: it is never emptied or overwritten here
  if (own.trim() === '') { // nothing typed in this box
    mine[side] = false
    if (otherTyped) { if (isTarget) f.targetLast = otherSide; else f.stopLast = otherSide } // the typed box left is the one saved
    if (!otherTyped) { f[other] = ''; mine[otherSide] = false; words.forEach((k) => { f[k] = '' }) }
    return
  }
  // issue 953: until the server answers for this figure, a box it filled itself (and every hint of the old figure) shows nothing: Save records
  // the typed box only, so an old number beside it would not be what is saved
  if (!otherTyped) { f[other] = ''; words.forEach((k) => { f[k] = '' }) }
  try {
    const got = (await fetchLevels(api, props.strategyId, { [field]: own }, f.playbookId, picked.value))[level]
    if (run !== levelsRun[level] || form.value !== f || savedSince(props.strategyId, stamp)) return
    if (!got) { // the server could not work out the other box
      if (!mine[otherSide]) { f[other] = ''; f[words[rupees ? 0 : 1]] = '' } // a figure the SERVER filled earlier is stale beside the new one (D-TG-4): gone
      return // a box the USER typed stays as typed; if both are typed Save is blocked with the clash line (TR-074)
    }
    if (otherTyped) return // both boxes are the user's: keep both as typed, Save is blocked and says why (TR-074)
    mine.percent = false; mine.rupees = false // the pair now agrees by the server's figures: neither box is an unreconciled typed value
    f[other] = rupees ? got.percent : got.rupees
    f[words[0]] = got.words
    f[words[1]] = got.rupeeWords
    if (!isTarget) f.stopWarning = got.warning
  } catch {
    if (run !== levelsRun[level]) return
    if (otherTyped) return // a box the user typed is never emptied, even when the read fails (TR-074); Save names the clash
    f[other] = '' // a level the server will not read shows no figure (fail closed); Save names the field
    mine[otherSide] = false
    words.forEach((k) => { f[k] = '' })
  }
}
function pick(value) {
  const chosen = sheet.value?.playbooks.find((p) => String(p.id) === value)
  if (chosen) load(chosen.id, chosen.name) // every field refills from the server's prefill for that playbook (REQ-161 AC-2)
}
// Hotfix plan-save-1127: a save ends on EXACTLY one sentence, chosen by the shared planSaveResult (saved / the server's reason /
// "Not confirmed: reload to see whether it was saved."). Never re-sent here; the typed values stay.
const notConfirmed = ref(false)
async function send(body) {
  if (busy.value) return
  busy.value = true
  errorParts.value = null
  notConfirmed.value = false
  try {
    const out = await planSaveResult(() => sendPlan(api, props.strategyId, body, props.edit), { readable: (r) => r.kind !== 'invalid' })
    if (out.kind === 'saved') {
      planHold()?.clearPlan()
      emit('saved', out.value)
      emit('close')
    } else if (out.kind === 'refused') errorParts.value = out.parts
    else notConfirmed.value = true // a 200 the browser cannot read is not confirmed either
  } finally {
    busy.value = false
  }
}
const useAsIs = () => send(asIsBody(form.value.playbookId))
const save = () => send(saveBody(form.value, picked.value))
function customise() {
  const url = customiseUrl(props.strategyId)
  if (sheet.value?.kind === 'sheet') planHold()?.holdPlan(props.strategyId, { base: baseKey, form: form.value }) // S-11
  emit('close')
  router?.push(url)
}

watch(() => [props.open, props.strategyId], ([isOpen, id]) => {
  if (isOpen && Number.isInteger(id)) load()
}, { immediate: true })
</script>
