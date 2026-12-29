// GC-TP step 6b (REQ-084 AC-1, AC-2; ADR-208): the what-if Target block's request side. The browser sends only
// `target_level` (whole index points, as typed or as the slider's value) and `target_at` (an ISO time with +05:30); every
// figure it shows comes from the reply's `target` block (see TargetBlock.vue). Nothing here touches money (ADR-008): the
// date slider's stops are clock times (a position on a slider), and the level slider takes its limits and step from the reply.
export const TARGET_DEBOUNCE_MS = 250 // REQ-084: a drag sends one request, 250 ms after the last move
const MIN = 60000
const IST_OFFSET = 330 * MIN // India time is a fixed UTC+05:30
const DAY = 24 * 60 * MIN
const OPEN = 9 * 60 + 15 // the last day's 15-minute steps run from the 09:15 open
const CLOSE = 15 * 60 + 30 // to the 15:30 close
const STEP_MIN = 15
const pad = (n) => String(n).padStart(2, '0')

/** An instant (ms) as 'YYYY-MM-DDTHH:MM:SS+05:30'. */
function istIso(ms) {
  const d = new Date(ms + IST_OFFSET)
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}+05:30`
}

/** The earliest expiry (a 'YYYY-MM-DD' text) among the reply's legs, or null. */
export function firstExpiry(legs) {
  const dates = (legs ?? []).map((l) => l?.expiry).filter((e) => typeof e === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(e))
  return dates.length ? [...dates].sort()[0] : null
}

/** The date slider's stops from now (the reply's valuation time, stop 0 = no target date) to the first expiry's 15:30 IST:
 *  daily at the valuation's time of day before the expiry day, then 15-minute steps on the expiry day. Each stop is the ISO
 *  text sent as `target_at`; the server clamps anything outside (target.clamp). [] when the reply gives no usable time. */
export function dateStops(valuation, expiry) {
  const start = Date.parse(valuation)
  const day = typeof expiry === 'string' ? Date.parse(`${expiry}T00:00:00+05:30`) : NaN
  if (!Number.isFinite(start) || !Number.isFinite(day)) return []
  const stops = [valuation]
  const local = new Date(start + IST_OFFSET)
  const startMinute = local.getUTCHours() * 60 + local.getUTCMinutes() // minute of the IST day
  const startDay = local.setUTCHours(0, 0, 0, 0) - IST_OFFSET // that day's 00:00 IST
  for (let d = startDay + DAY; d < day; d += DAY) stops.push(istIso(d + startMinute * MIN))
  for (let m = OPEN; m <= CLOSE; m += STEP_MIN) {
    const ms = day + m * MIN
    if (ms > start) stops.push(istIso(ms))
  }
  return stops
}

/** The request fields for a pick { level, dateIndex }: only what the user moved. Nothing moved (or Reset on both): no
 *  target field at all; the plain reply still carries the slider limits. */
export function targetFields(pick, stops) {
  const out = {}
  if (pick?.level) out.target_level = String(pick.level)
  if (pick?.dateIndex > 0 && stops[pick.dateIndex]) out.target_at = stops[pick.dateIndex]
  return out
}

/** GC-TP R-18 (ADR-209): the request fields of the chart card's "Add Booked P&L" switch. Only a paper strategy (Drafts Mode,
 *  `paperId` set) names itself; the server reads its booked P&L (nothing is computed here). A plan sends nothing. */
export const BOOKED_SWITCH_LABEL = 'Add Booked P&L' // Sensibull screen 020, catalogue line 46
/** S-06 (ADR-321 (3)): the plan summary's basis sentences, the one home of the wording (the card and the open-legs lines use them). */
export const PLAN_BASIS_AFTER_CHARGES_TEXT = 'Max Profit and Max Loss are after charges estimated at entry prices; breakevens are before charges.'
export const PLAN_BASIS_BEFORE_CHARGES_TEXT = 'Max Profit, Max Loss and breakevens are before charges.'
/** #951 (ADR-321 (3), ADR-330 (17)): the basis sentence of an outcome reply's `summary` on a card that shows its breakevens
 *  beside its maximums; null when there is no summary or neither maximum is a figure (legs on more than one expiry). */
export function planBasisText(summary) {
  const shown = (side) => summary[`max_${side}_unlimited`] === true || (summary[`max_${side}_display`] ?? summary[`max_${side}`] ?? null) !== null
  if (!summary || (!shown('profit') && !shown('loss'))) return null
  return summary.charges != null ? PLAN_BASIS_AFTER_CHARGES_TEXT : PLAN_BASIS_BEFORE_CHARGES_TEXT
}
export const OPEN_LEGS_PREFIX = 'Open legs only: the booked P&L is not included. '
/** D-11 (ADR-209): the line under the tiles of a paper trade with the Add Booked switch OFF: they are the open legs alone. */
export const OPEN_LEGS_ONLY_TEXT = OPEN_LEGS_PREFIX + PLAN_BASIS_AFTER_CHARGES_TEXT
/** The same line when the served summary has no charges figure (no rates, a futures leg): the tiles are before charges. */
export const OPEN_LEGS_ONLY_BEFORE_CHARGES_TEXT = OPEN_LEGS_PREFIX + PLAN_BASIS_BEFORE_CHARGES_TEXT
export function bookedFields(paperId, includeBooked) {
  if (!paperId) return {}
  return includeBooked ? { paper_strategy_id: paperId } : { paper_strategy_id: paperId, include_booked: false }
}

/** True for a whole number of index points (the only form the route accepts). */
export const isWholePoints = (text) => /^[1-9]\d{0,6}$/.test(String(text).trim())

/** A debounced caller: runs `fn` once, `ms` after the last call. */
export function debounced(fn, ms = TARGET_DEBOUNCE_MS) {
  let timer = null
  const call = (...args) => {
    clearTimeout(timer)
    timer = setTimeout(() => { timer = null; fn(...args) }, ms)
  }
  call.cancel = () => { clearTimeout(timer); timer = null }
  return call
}
