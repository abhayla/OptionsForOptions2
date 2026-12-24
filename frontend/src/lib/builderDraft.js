// REQ-154 (issue 751) and REQ-138 AC-2 (issue 750): the builder's unsaved strategy and its Lots / Quantity choice, kept on the
// server per user (ADR-339, PROPOSED). The one home of the request body (a whitelist: only what the user chose, strings stay
// strings, never a live price or a computed figure, AC-3), of the write queue and of the reads. No money is computed here.
import { reactive } from 'vue'
import api, { NEUTRAL_PARTS } from '@/services/api'
import { newLegId } from '@/lib/legIds'
import { PAYOFF_STEPS } from '@/lib/scenarioChoice'
import { isWholePoints } from '@/lib/targetBlock'

export const DRAFT_PATH = '/builder/draft'
export const SETTINGS_PATH = '/builder/settings'
/** ADR-329 (the sentence Drafts Mode already says). */
export const DRAFT_CHANGED_TEXT = 'The strategy changed while you were away. Your unsaved edits were not restored.'
/** REQ-154 AC-4, verbatim, followed by the reason. */
export const NOT_RESTORED_TEXT = 'Your unsaved strategy could not be restored'
export const notRestored = (reason) => `${NOT_RESTORED_TEXT}: ${reason || NEUTRAL_PARTS.what_happened}`
export const SETTING_NOT_SAVED_TEXT = 'This choice could not be saved for your next visit.'
/** A removal that failed (pending owner read, ADR-339): said while it is tried again. */
export const NOT_REMOVED_TEXT = 'The kept copy of these legs could not be removed yet, so they may come back after a reload. Trying again.'

/** What a kept strategy belongs to, the server's own rule: its saved (or paper) strategy, else 'new'. For a stored draft. */
export const subjectOf = (draft) => String(draft?.paper_id ?? draft?.strategy_id ?? 'new')
/** The same for what the builder holds ({ paperId, openStrategy }). */
export const subjectOfHeld = (held) => String(held?.paperId ?? held?.openStrategy?.id ?? 'new')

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

function legBody(l, fills, fillKey) {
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
    fill: !!fillKey && fills.includes(fillKey(l)),
  }
}

/** The one request body. `fills` / `fillKey`: Drafts Mode's own fill legs; `net`: the book's net the edits were made on. */
export function toDraftBody({ legs, strategyId = null, strategyRevision = null, paperId = null, net = null, fills = [], fillKey = null, choice, targetLevel = '', targetAt = null, includeBooked = true, link = null }) {
  const paper = paperId ?? null
  return {
    legs: legs.map((l) => legBody(l, fills, fillKey)),
    strategy_id: paper === null ? whole(strategyId) : null,
    strategy_revision: paper === null ? whole(strategyRevision) : null,
    paper_id: whole(paper),
    net_key: paper === null || !Array.isArray(net) ? null : net.map((l) => ({ contract_id: l.contract_id, action: l.action, lots: l.lots })),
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
  return draft.legs.map(({ fill: _fill, base_lots: base, ...l }) => ({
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

/** { state: 'none' | 'stored' | 'unreadable', draft, reason }. `subject` null: the one written last. A failed or unknown answer
 *  reads as unreadable, with its reason. */
export async function readDraft(subject = null) {
  await draftSettled() // a write of this page load still on its way is read after it lands
  try {
    const d = (await api.get(subject === null ? DRAFT_PATH : `${DRAFT_PATH}?subject=${subject}`)).data
    if (d?.state === 'none') return { state: 'none', draft: null, reason: null }
    if (d?.state === 'stored' && Array.isArray(d.draft?.legs)) return { state: 'stored', draft: d.draft, reason: null }
    return { state: 'unreadable', draft: null, reason: typeof d?.reason === 'string' ? d.reason : null }
  } catch (e) {
    return { state: 'unreadable', draft: null, reason: e?.parts?.what_happened ?? null }
  }
}

// ---- the writes: one at a time, the latest of each subject wins; a reload right after a click is covered by the flush on pagehide.
// Every write names this page load (`writer`) and its increasing counter (`seq`), so the server drops one that arrives late.
const WRITER = `w-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`
let lastSeq = 0
const nextSeq = () => {
  const now = Date.now()
  lastSeq = now > lastSeq ? now : lastSeq + 1
  return lastSeq
}
/** True while the last write of a kept copy failed: `write` = the legs are not kept; `remove` = a removed copy is still there. */
export const draftFailed = reactive({ write: false, remove: false })
export const RETRY_DELAYS_MS = [2000, 5000, 15000, 30000]
const waiting = new Map() // subject -> the newest write not sent yet: { subject, seq, body } (null body = delete)
const failed = new Map() // subject -> a write that failed and is tried again
let sending = null // the write in flight
let running = null
let retryTimer = null
let retries = 0

const pathOf = (w) => `${DRAFT_PATH}?${w.body === null ? `subject=${w.subject}&` : ''}writer=${WRITER}&seq=${w.seq}`
const said = () => {
  const all = [...failed.values()]
  draftFailed.write = all.some((w) => w.body !== null)
  draftFailed.remove = all.some((w) => w.body === null)
}
function retryLater() {
  if (retryTimer !== null || !failed.size) return
  retryTimer = setTimeout(() => {
    retryTimer = null
    retries += 1
    for (const [subject, w] of failed) if (!waiting.has(subject)) waiting.set(subject, w)
    void pump()
  }, RETRY_DELAYS_MS[retries] ?? RETRY_DELAYS_MS.at(-1))
}
function pump() {
  if (running) return running
  running = (async () => {
    await null // `running` is set before anything can end it
    while (waiting.size) {
      const [subject, next] = waiting.entries().next().value
      waiting.delete(subject)
      sending = next
      try {
        if (next.body === null) await api.delete(pathOf(next))
        else await api.put(pathOf(next), JSON.parse(next.body))
        failed.delete(subject)
        if (!failed.size) retries = 0
      } catch {
        if (!waiting.has(subject)) failed.set(subject, next)
      }
      said()
    }
    sending = null
    running = null
    retryLater()
  })()
  return running
}
function enqueue(subject, body) {
  waiting.delete(subject) // the newest write goes to the back of the queue: it is also the last one the server takes
  waiting.set(subject, { subject, seq: nextSeq(), body })
  return pump()
}
/** Keep this draft (the body as JSON text) under its subject. */
export function keepDraft(body) {
  return enqueue(subjectOf(JSON.parse(body)), body)
}
/** End ONE subject's unsaved strategy: a save of it, Clear all / its last leg removed, the leave dialog's "Leave", or a stale one. */
export function discardDraft(subject) {
  if (!subject) throw new Error('a draft is removed by its subject')
  return enqueue(String(subject), null)
}
export const draftSettled = () => running ?? Promise.resolve()

function flush() {
  if (typeof fetch !== 'function') return
  const last = new Map(failed)
  if (sending) last.set(sending.subject, sending)
  for (const [subject, w] of waiting) last.set(subject, w)
  for (const w of last.values()) {
    const init = w.body === null ? { method: 'DELETE' } : { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: w.body }
    void fetch(`/api${pathOf(w)}`, { ...init, keepalive: true, credentials: 'same-origin' }).catch(() => {})
  }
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
