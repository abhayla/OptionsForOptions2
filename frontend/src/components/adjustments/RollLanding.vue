<!-- ADR-331: "Where a moved leg lands", built from the picture the owner approved on 23 Dec 2026. One choice of the three
     ways a new sold strike is counted from the market, each with its own values. Every value is shown as the server sent
     it (a decimal string) with its source; a refused save shows the server's own sentence and keeps what was typed.
     Answer states: a preference the server did not send is left out (never a guessed number); no roll basis sent: no
     choice is shown as picked. Writes are the preference routes the tab already uses; the tab re-reads after each. -->
<script setup>
import { computed, reactive } from 'vue'
import api from '@/services/api'
import { isYours, tagWord } from '@/lib/settingsGroups'

const props = defineProps({ prefs: { type: Array, required: true } })
const emit = defineEmits(['changed'])

const BASIS = 'adjustments.roll_basis'
const WAYS = [
  { code: '1', title: 'Target delta', keys: ['adjustments.short_delta_weekly', 'adjustments.short_delta_monthly'], unit: '' },
  { code: '3', title: 'Distance from the market', keys: ['adjustments.roll_percent_weekly', 'adjustments.roll_percent_monthly'], unit: '%' },
  { code: '2', title: 'Same distance as at entry', keys: [], unit: '', hint: 'Uses the distance your strategy started with.' },
]
const WHEN = ['Weekly', 'Monthly']

const byKey = computed(() => Object.fromEntries(props.prefs.map((p) => [p.key, p])))
const basis = computed(() => byKey.value[BASIS])
const picked = computed(() => String(basis.value?.value ?? ''))
const typed = reactive({}) // key -> what the user typed, until it is saved
const refused = reactive({}) // key -> the server's sentence
const busy = reactive({ on: false })

async function send(key, path, body) {
  busy.on = true
  refused[key] = ''
  try {
    await api.post(path, body)
    delete typed[key]
    emit('changed')
  } catch (e) {
    refused[key] = e.reason || 'The change was not saved. Try again.'
  } finally {
    busy.on = false
  }
}
const choose = (code) => send(BASIS, `/adjustments/preferences/${BASIS}`, { value: code, note: '' })
const save = (key) => send(key, `/adjustments/preferences/${key}`, { value: String(typed[key]).trim(), note: '' })
const reset = (key) => send(key, `/adjustments/preferences/${key}/reset`, { note: '' })
const changed = (key) => key in typed && String(typed[key]).trim() !== String(byKey.value[key].value)
</script>

<template>
  <div data-testid="roll-landing">
    <p class="text-sm text-ink-muted">Always counted from where the market is now, never from your old strike. The hedge keeps the same width.</p>
    <fieldset class="mt-1 min-w-0" :disabled="busy.on">
      <legend class="sr-only">How a new sold strike is chosen</legend>
      <div v-for="way in WAYS" :key="way.code" class="border-t border-line py-2" :data-testid="`roll-way-${way.code}`">
        <label class="flex min-h-11 flex-wrap items-center gap-2 font-semibold">
          <input
type="radio" name="roll-basis" :value="way.code" :checked="picked === way.code" :disabled="!basis || basis.locked"
                 @click.prevent="choose(way.code)" />
          <span>{{ way.title }}</span>
          <span v-if="picked === way.code" class="chip border-line bg-surface-muted text-xs font-normal text-ink-muted" data-testid="roll-basis-source">{{ tagWord(basis) }}</span>
        </label>
        <p v-if="way.hint" class="text-sm text-ink-muted">{{ way.hint }}</p>
        <div class="flex flex-wrap items-start gap-x-4 gap-y-2">
          <template v-for="(key, i) in way.keys" :key="key">
            <form v-if="byKey[key]" class="min-w-0" :data-testid="`roll-value-${key}`" @submit.prevent="save(key)">
              <label class="inline-flex items-center gap-1 text-sm">{{ WHEN[i] }}
                <input
class="w-20 rounded border px-2 py-1" :class="refused[key] ? 'border-error' : 'border-line'" inputmode="decimal" required :disabled="byKey[key].locked"
                       :value="key in typed ? typed[key] : byKey[key].value" @input="typed[key] = $event.target.value" />
                <span v-if="way.unit">{{ way.unit }}</span>
              </label>
              <div class="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
                <span class="chip border-line bg-surface-muted" data-testid="roll-value-source">{{ tagWord(byKey[key]) }}</span>
                <button v-if="changed(key)" type="submit" class="btn btn-sm" data-testid="roll-save">Save</button>
                <button v-if="isYours(byKey[key].source)" type="button" class="underline" data-testid="roll-reset" @click="reset(key)">Reset to {{ byKey[key].admin_default }}</button>
              </div>
            </form>
          </template>
        </div>
        <template v-for="key in way.keys" :key="`r-${key}`">
          <p v-if="refused[key]" role="alert" class="mt-1 text-sm text-error" data-testid="roll-refusal">{{ refused[key] }}</p>
        </template>
      </div>
    </fieldset>
    <p v-if="refused[BASIS]" role="alert" class="text-sm text-error" data-testid="roll-refusal">{{ refused[BASIS] }}</p>
    <p class="border-t border-line pt-2 text-sm text-ink-muted" data-testid="roll-shift-removed">
      "Shift by N strikes" was removed. Every roll now follows the choice above.
    </p>
  </div>
</template>
