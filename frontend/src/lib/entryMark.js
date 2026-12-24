// Issue 1003: a history revisit (browser Back / Forward, a reload) must not apply an entry's ?draft= again: that adds or changes
// legs the user did not ask for. The entry itself is marked the first time the builder shows it, so the mark lives exactly as
// long as the entry does. Each Add Selected and each draft link is a new entry, so a new one is never mistaken for a revisit.

const LOAD = `${Date.now()}-${Math.random()}` // this page load: a mark from another one is a reload

/** Marks the current history entry and says what it was: 'new' (never shown), 'seen' (shown since this page load: a history
 *  revisit) or 'earlier' (shown before a reload, which empties the app's memory). A history that keeps no state (memory
 *  history) and a page mounted without a router are always 'new'. */
export function takeEntry(history) {
  const taken = history?.state.draftTaken
  if (history && taken !== LOAD) history.replace(history.location, { ...history.state, draftTaken: LOAD })
  return taken === undefined ? 'new' : taken === LOAD ? 'seen' : 'earlier'
}
