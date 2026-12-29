// REQ-154 (issue 751) and REQ-138 AC-2 (issue 750): the builder's unsaved strategy and its Lots / Quantity choice, kept on the
// server per user (ADR-339, PROPOSED). The one home of the request body (a whitelist: only what the user chose, strings stay
// strings, never a live price or a computed figure, AC-3), of the write queue, of which kept copy this page holds, and of the
// reads. Only a never-saved NEW strategy is kept: a saved, paper or real trade has no copy. No money is computed here.
import { reactive } from 'vue'
import api, { NEUTRAL_PARTS } from '@/services/api'
import { newLegId } from '@/lib/legIds'
import { PAYOFF_STEPS } from '@/lib/scenarioChoice'
import { isWholePoints } from '@/lib/targetBlock'

export const DRAFT_PATH = '/builder/draft'
export const SETTINGS_PATH = '/builder/settings'
/** REQ-154 AC-4, verbatim, followed by the reason. */
export const NOT_RESTORED_TEXT = 'Your unsaved strategy could not be restored'
export const notRestored = (reason) => `${NOT_RESTORED_TEXT}: ${reason || NEUTRAL_PARTS.what_happened}`
export const SETTING_NOT_SAVED_TEXT = 'This choice could not be saved for your next visit.'
/** A removal that failed (pending owner read, ADR-339): said while it is tried again. */
export const NOT_REMOVED_TEXT = 'The kept copy of these legs could not be removed yet, so they may come back after a reload. Trying again.'
/** The server refused a write or a removal: this page does not hold the kept copy (pending owner read, ADR-339). */
export const REFUSED_TEXT = 'This strategy was changed in another tab. Reload to see it.'
/** A Save of a kept copy that had already become a strategy (pending owner read, ADR-339). `name` is the server's quoted name. */
export const alreadySavedText = (name, { opened, changed = false }) => `This strategy was already saved as ${name}, so no second copy was made.${opened
  ? ` The saved one is open.${changed ? ' Your changes here are not saved: press Save to put them in it.' : ''}`
  : ' Open it in Saved Strategies.'}`

const text = (v) => (typeof v === 'string' && v !== '' ? v : null)
const whole = (v) => (Number.isInteger(v) && v > 0 ? v : null)
const token = (v) => (typeof v === 'string' && /^[A-Za-z0-9_\-.]{1,64}$/.test(v) ? v : null)
const points = (v) => (isWholePoints(v ?? '') ? String(v).trim() : null)

/** A short mark of a ?draft= link (FNV-1a, 8 hex digits): a reload of the SAME link restores the legs edited from it. */
export function linkMark(link) {
  if (typeof link !== 'string' || !link) return null
  let h = 0x811c9dc5
  for (let i = 0; i < link.length; i++) h = Math.imul(h ^ link.charCodeAt(i), 0x01000193)
  return (h >>> 0).toString(16).padStart(8, '0')
}

/** The legs as the user chose them, for seeing whether the user changed them (a contract name filled in by a reply is not a change). */
export const legSignature = (legs) => JSON.stringify(legs.map((l) => [l.instrument_id ?? l.contract_id, l.action, l.lots, l.planned_entry ?? null, l.included !== false]))

function legBody(l) {
  return {
    underlying: l.underlying,
    instrument_id: text(l.instrument_id),
    contract_id: whole(l.contract_id),
    symbol: token(l.symbol),
    expiry: text(l.expiry),
    instrument_type: ['CE', 'PE', 'FUT'].includes(l.instrument_type) ? l.instrument_type : null,
    strike: text(l.strike),
    lot_size: whole(l.lot_size),
    action: l.action,
    lots: whole(l.lots),
    base_lots: whole(l.base_lots),
    included: l.included !== false,
    planned_entry: l.planned_entry ?? null,
    captured_at: text(l.captured_at),
    close_at: text(l.close_at),
    typed: l.typed === true,
    source: l.source === 'ltp' || l.source === 'mid' ? l.source : null,
    reason_code: token(l.reason_code),
    not_live: l.not_live === true,
  }
}

/** The one request body. */
export function toDraftBody({ legs, choice, targetLevel = '', targetAt = null, includeBooked = true, link = null }) {
  return {
    legs: legs.map(legBody),
    view: choice.view,
    range_start: points(choice.rangeStart),
    range_end: points(choice.rangeEnd),
    payoff_step: PAYOFF_STEPS[String(choice.payoffStep ?? '')] ?? null,
    target_level: points(targetLevel),
    target_at: text(targetAt),
    include_booked: includeBooked !== false,
    link,
  }
}

/** The page's legs from a stored draft: new page ids; a leg that was still waiting for its entry comes back as one without. */
export function legsFromDraft(draft) {
  return draft.legs.map(({ base_lots: base, ...l }) => ({
    ...l,
    id: newLegId('kept'),
    ...(base === null ? {} : { base_lots: base }),
    reason_code: l.planned_entry === null && l.reason_code === null ? 'needs_reprice' : l.reason_code,
  }))
}

/** A kept leg is checked against today's catalogue: an exchange token is reused after expiry, so a contract that is no longer
 *  listed is shown as not live (never priced), as a reopened saved leg is (issue 500). Throws when the list cannot be read. */
export async function verifyKeptLegs(client, legs) {
  const lists = new Map()
  const out = []
  for (const leg of legs) {
    if (!leg.expiry || leg.not_live) { out.push(leg); continue }
    const path = `/catalogue/${leg.underlying}/contracts?expiry=${leg.expiry}`
    if (!lists.has(path)) {
      const got = (await client.get(path)).data?.contracts
      if (!Array.isArray(got)) throw new Error('unreadable contract list')
      lists.set(path, got)
    }
    const found = lists.get(path).find((c) => (leg.contract_id === null || leg.contract_id === undefined || c.contract_id === leg.contract_id)
      && (!leg.instrument_id || leg.instrument_id === `${c.exchange_segment}:${c.exchange_token}`)
      && (leg.contract_id !== null && leg.contract_id !== undefined || !!leg.instrument_id))
    out.push(found ? { ...leg, lot_size: leg.lot_size === null ? null : found.lot_size } : { ...leg, instrument_id: null, not_live: true, reason_code: 'contract_missing' })
  }
  return out
}

/** { state: 'none' | 'stored' | 'unreadable', draft, reason, copyId, version }. A failed or unknown answer reads as
 *  unreadable, with its reason and no version (nothing is held). */
export async function readDraft() {
  await draftSettled() // a write of this page load still on its way is read after it lands
  const out = (state, over = {}) => ({ state, draft: null, reason: null, copyId: null, version: null, ...over })
  try {
    const d = (await api.get(DRAFT_PATH)).data
    if (d?.state === 'none') return out('none')
    const copy = { copyId: d?.copy_id ?? null, version: Number.isInteger(d?.version) ? d.version : null }
    if (d?.state === 'stored' && Array.isArray(d.draft?.legs)) return out('stored', { draft: d.draft, ...copy })
    return out('unreadable', { reason: typeof d?.reason === 'string' ? d.reason : null, ...copy })
  } catch (e) {
    return out('unreadable', { reason: e?.parts?.what_happened ?? null })
  }
}

// ---- which copy this page load holds. The server changes or removes the kept copy only for a sender naming its current
// version, or the page load that wrote it last; `shown` = the strategy on screen is that copy's, so Clear, Leave and Save
// of anything else never touch it.
let held = { id: null, version: 0 }
let shown = false
/** The copy was read and put on screen (or its reader was told it cannot be shown): this page holds it. */
export function holdCopy({ copyId, version }) {
  held = { id: copyId, version: version ?? 0 }
  shown = true
}
/** The builder was opened afresh: what an earlier visit read is no longer held (its own writes still pass as this page load). */
export function forgetCopy() {
  leaveCopy()
  if (!running) held = { id: null, version: 0 }
}
/** The screen shows something else (a saved, paper or real trade): the copy is left alone. */
export function leaveCopy() {
  shown = false
  draftFailed.refused = false
}

// ---- the writes: one at a time, the latest wins; a reload right after a click is covered by the flush on pagehide.
// Every write names this page load (`writer`), its increasing counter (`seq`) and the version held (`holds`).
const WRITER = `w-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`
let lastSeq = 0
const nextSeq = () => {
  const now = Date.now()
  lastSeq = now > lastSeq ? now : lastSeq + 1
  return lastSeq
}
/** `write` = the last write failed, the legs are not kept; `remove` = a removed copy is still there; `refused` = see REFUSED_TEXT. */
export const draftFailed = reactive({ write: false, remove: false, refused: false })
export const RETRY_DELAYS_MS = [2000, 5000, 15000, 30000]
let waiting = null // the newest write not sent yet: { seq, body } (null body = delete)
let failed = null // a write that failed and is tried again
let sending = null // the write in flight
let running = null
let retryTimer = null
let retries = 0

const pathOf = (w) => `${DRAFT_PATH}?writer=${WRITER}&seq=${w.seq}&holds=${held.version}`
const said = () => {
  draftFailed.write = failed !== null && failed.body !== null
  draftFailed.remove = failed !== null && failed.body === null
}
function retryLater() {
  if (retryTimer !== null || failed === null) return
  retryTimer = setTimeout(() => {
    retryTimer = null
    retries += 1
    waiting ??= failed
    void pump()
  }, RETRY_DELAYS_MS[retries] ?? RETRY_DELAYS_MS.at(-1))
}
function pump() {
  if (running) return running
  running = (async () => {
    await null // `running` is set before anything can end it
    while (waiting) {
      const next = waiting
      waiting = null
      sending = next
      try {
        const d = (next.body === null ? await api.delete(pathOf(next)) : await api.put(pathOf(next), JSON.parse(next.body)))?.data
        failed = null
        retries = 0
        draftFailed.refused = d?.state === 'refused' // refused: not tried again, the newer copy stays
        if (!draftFailed.refused) {
          if (next.body === null) held = { id: null, version: 0 }
          else if (Number.isInteger(d?.version)) held = { id: d.copy_id, version: d.version }
        }
      } catch {
        if (!waiting) failed = next
      }
      said()
    }
    sending = null
    running = null
    retryLater()
  })()
  return running
}
function enqueue(body) {
  waiting = { seq: nextSeq(), body }
  return pump()
}
/** Keep this draft (the body as JSON text). */
export function keepDraft(body) {
  shown = true
  return enqueue(body)
}
/** End the unsaved strategy on screen: Clear all / its last leg removed, or the leave dialog's "Leave". Nothing is sent when
 *  the screen is not the kept copy's strategy. */
export function discardDraft() {
  if (!shown) return draftSettled()
  shown = false
  return enqueue(null)
}
export const draftSettled = () => running ?? Promise.resolve()
/** The write still on its way, or null: a Save waits for it so that it names the current version. */
export const draftPending = () => running

/** What a Save of the new strategy on screen sends as `kept_copy`, or null when it holds none. */
export function copyForSave() {
  return shown && held.id ? { id: held.id, version: held.version, writer: WRITER, seq: nextSeq() } : null
}
/** A Save of the strategy on screen was answered: its copy is done with; writes made before the Save are not sent again.
 *  Nothing happens when the screen is not the kept copy's strategy. `seq`: the Save's own counter, when it named a copy. */
export function releaseCopy(seq = Infinity) {
  if (!shown) return
  if (waiting && waiting.seq < seq) waiting = null
  if (failed && failed.seq < seq) failed = null
  held = { id: null, version: 0 }
  shown = false
  draftFailed.refused = false
  said()
}

function flush() {
  if (typeof fetch !== 'function') return
  const w = waiting ?? sending ?? failed
  if (!w) return
  const init = w.body === null ? { method: 'DELETE' } : { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: w.body }
  void fetch(`/api${pathOf(w)}`, { ...init, keepalive: true, credentials: 'same-origin' }).catch(() => {})
}
if (typeof window !== 'undefined') window.addEventListener('pagehide', flush)

// ---- REQ-138 AC-2: Lots or Quantity
/** 'lots' | 'quantity', or null when none is stored or it cannot be read (the page keeps its default, Lots). */
export async function readLegUnit() {
  try {
    const d = (await api.get(SETTINGS_PATH)).data
    return d?.state === 'stored' && (d.show_legs_as === 'lots' || d.show_legs_as === 'quantity') ? d.show_legs_as : null
  } catch {
    return null
  }
}
/** True when the server kept it. */
export async function saveLegUnit(unit) {
  try {
    await api.put(SETTINGS_PATH, { show_legs_as: unit })
    return true
  } catch {
    return false
  }
}
