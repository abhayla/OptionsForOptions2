// Issue 953: a leg id names ONE leg for the whole page life. The edit queue, the typed price boxes and the capture replies all
// find a leg by its id, so every source of legs takes its ids here (the counter outlives any component or route change).
let last = 0
export const newLegId = (prefix) => {
  last += 1
  return prefix ? `${prefix}-${last}` : last
}
/** The legs with no id missing and none shared; the SAME array when nothing had to change. */
export function uniqueLegIds(legs) {
  const used = new Set()
  let changed = false
  const out = legs.map((l) => {
    const keep = l.id !== undefined && l.id !== null && !used.has(l.id)
    const id = keep ? l.id : newLegId('leg')
    used.add(id)
    changed ||= !keep
    return keep ? l : { ...l, id }
  })
  return changed ? out : legs
}
