// Review-adjustment drawer (GC-ADJ1 step 3; REQ-046 AC-1..AC-3, REQ-045 AC-5; ADR-214 (1), ADR-003, ADR-008).
// Pure helpers. Display only: every figure is a text the server sent, "-" when absent. Nothing is computed here.
// The generic approaches carry NO figure (REQ-045 AC-5): the numbers appear only in the compare, after a pick. Their names,
// one-line texts and whether each applies come from the server (`available`); no approach text is kept in the browser.
import { MAX_PROFIT_AT_ZERO_LABEL, NO_CHANGE_ID } from '@/lib/adjustCompare'
import { rupeesText } from '@/lib/displayFormat'
import { afterFigure } from '@/lib/tracking'

export const REVIEW_BUTTON_TEXT = 'Review adjustment'
export const PICK_NOTE = 'Pick any to compare. No change is always included.'
export const LAPSED_TEXT = 'The condition no longer holds. You can still compare the approaches.'
export const LOADING_TEXT = 'Reading the current position.'
export const NONE = '-'

const isOpen = (l) => l && (l.exited_at === null || l.exited_at === undefined) && l.pnl_kind !== 'booked'
const text = (v) => (typeof v === 'string' && v.trim() !== '' ? v.trim() : NONE)

/** The body of the drawer's one read: the server builds ONLY No change (the current position, allowed before a pick,
 *  REQ-045 AC-5) and sends `available` (every generic approach, no figure) plus the current state's figures. */
export const CURRENT_STATE_BODY = Object.freeze({ approaches: [NO_CHANGE_ID] })

/** REQ-046 AC-2 Layer 2, the part the card already has (tracking reply). A value it does not have reads "-". */
export function cardRows(body, kind = 'paper') {
  const open = Array.isArray(body?.legs) ? body.legs.filter(isOpen).length : null
  // GC-ICFIX (ADR-263): the after-charges figure, labelled; else the before figure, labelled (no label on a dash)
  const pnl = afterFigure(body, typeof body?.paper_pnl_text === 'string' && body.paper_pnl_text.trim() !== '' ? body.paper_pnl_text.trim() : null)
  return [
    { id: 'pnl', label: `${kind === 'paper' ? 'Paper P&L (not real)' : 'P&L'} ${pnl.label}`.trim(), value: text(pnl.text), breakdown: pnl.breakdown },
    { id: 'booked', label: 'Booked', value: text(body?.booked_text) },
    { id: 'unbooked', label: 'Not yet booked', value: text(body?.unbooked_text) },
    { id: 'index', label: 'Index', value: text(body?.index?.level) },
    { id: 'open_legs', label: 'Open legs', value: open === null ? NONE : String(open) },
  ]
}

// ADR-366 (proposed): delta is summed over lots x lot size, so it is rupees per index point for the whole position
export const NET_DELTA_LABEL = 'Net delta (Rs per index point, whole position)'

// The compare criteria that describe the CURRENT position (No change = the position as it stands).
const REPLY_ROWS = Object.freeze([
  ['max_profit', 'Max profit'], ['breakevens', 'Breakevens'],
  ['delta', NET_DELTA_LABEL], ['gamma', 'Gamma'], ['theta', 'Theta'], ['vega', 'Vega'],
])

/** REQ-046 AC-2 Layer 2, the part from the No-change-only reply: figures, Greeks, margin, days to expiry, each as the
 *  server's text; "-" when the reply (or the cell) has none. */
const thetaLabel = (reply) => text(reply?.criteria?.find((c) => c.id === 'theta')?.label)

export function replyRows(reply) {
  const cell = (id) => {
    const v = reply?.criteria?.find((c) => c.id === id)?.values?.[NO_CHANGE_ID]
    return v && v.unavailable_reason == null ? text(v.text) : NONE
  }
  const atZero = reply?.criteria?.find((c) => c.id === 'max_profit')?.values?.[NO_CHANGE_ID]?.at_index_zero === true
  const margin = reply?.approaches?.find((a) => a.id === NO_CHANGE_ID)?.margin
  // GC-ICGUIDE g16/g20: max loss, margin utilisation and each option's IV / OI / LTP are the server's `current` texts
  // (one sign, every missing figure worded there as "not available: <reason>"); nothing in the reply reads "-"
  const cur = reply?.current
  const fig = (f) => text(f?.text ?? f?.reason)
  return [
    ...REPLY_ROWS.slice(0, 1).map(([id, label]) => ({
      id, label: atZero ? MAX_PROFIT_AT_ZERO_LABEL : label, value: cell(id),
    })),
    // ADR-364 (5): beside a figure the reason is the server's count of units with no cover
    { id: 'max_loss', label: 'Max loss', value: [text(cur?.max_loss?.text), text(cur?.max_loss?.reason)].filter((x) => x && x !== NONE).join('. ') || fig(cur?.max_loss) },
    // D-12 (ADR-320 (1)): on expiry day the server renames the Theta row ("Decay left today (Rs)"); its label as sent
    ...REPLY_ROWS.slice(1).map(([id, label]) => ({ id, label: id === 'theta' ? (thetaLabel(reply) ?? label) : label, value: cell(id) })),
    { id: 'margin_utilisation', label: 'Margin utilisation', value: fig(cur?.margin_utilisation) },
    ...(Array.isArray(cur?.legs) ? cur.legs : []).map((l) => ({ id: `leg-${l.tradingsymbol}`, label: text(l.label), value: text(l.text) })),
    { id: 'margin', label: 'Margin needed', value: margin?.state === 'stated' ? rupeesText(text(margin.value)) : NONE },
    { id: 'days_left', label: 'Days to expiry', value: Number.isInteger(reply?.days_to_expiry) ? String(reply.days_to_expiry) : NONE },
  ]
}

export const stateRows = (body, reply, kind = 'paper') => [...cardRows(body, kind), ...replyRows(reply)]

/** The server's `available` list as the drawer reads it; anything that is not a list is no approaches. */
export const availableOf = (reply) => (Array.isArray(reply?.available) ? reply.available : [])

/** The compare address for a strategy and the ids picked in the drawer; No change is always among them. */
const OPP_ID = /^[1-9]\d{0,17}$/ // a suggestion record id (BIGSERIAL)

// Only the drawer calls this: it knows what the user ticked. Every other link uses compareAllUrl (tests/compare-url-callers.test.js).
export const compareUrl = (strategyId, ids, opportunities = []) => buildCompareUrl(strategyId, [...new Set([NO_CHANGE_ID, ...ids])], opportunities)
/** A link with no ticks (inbox, Alerts, pop-up): no pick is sent, so the compare shows every approach (ADR-308 (4)). */
export const compareAllUrl = (strategyId, opportunities = []) => buildCompareUrl(strategyId, [], opportunities)

function buildCompareUrl(strategyId, picks, opportunities) {
  const opp = [...new Set(opportunities.map(String).filter((x) => OPP_ID.test(x)))]
  // GC-ADJ2 step 5: the open suggestion records this compare answers (REQ-162 AC-3); its prepare marks them acted on
  const tail = opp.length ? `&opp=${opp.join(',')}` : ''
  const pickPart = picks.length ? `&pick=${picks.map(encodeURIComponent).join(',')}` : ''
  return `/strategy/builder?adjust=${encodeURIComponent(String(strategyId))}${pickPart}${tail}`
}

// GC-ADJ2 step 5: the `opp` address part back to suggestion ids (whole positive numbers only; anything else dropped)
export function opportunitiesFromQuery(value) {
  const raw = Array.isArray(value) ? value[0] : value
  if (typeof raw !== 'string' || raw === '') return []
  return [...new Set(raw.split(',').filter((x) => OPP_ID.test(x)))] // ids stay strings: nothing is computed on them
}

/** The ids in a `pick` query value; an unknown or empty value is no pick (the compare then shows everything). */
export function picksFromQuery(value) {
  const raw = Array.isArray(value) ? value[0] : value
  return typeof raw === 'string' && raw !== '' ? [...new Set(raw.split(',').filter((x) => /^A-\d{2}$/.test(x)))] : []
}
