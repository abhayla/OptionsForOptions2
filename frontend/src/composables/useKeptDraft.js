// REQ-154: when the builder's unsaved NEW strategy is written and read back (ADR-339, PROPOSED). A saved, paper or real trade
// is never written or restored here. The page says what is on screen (`isNew`; `snapshot`, null while a dialog holds staged
// legs) and how to show a restored one; the request body, the write queue and the held copy are lib/builderDraft.js.
import { watch } from 'vue'
import api from '@/services/api'
import { forgetCopy, holdCopy, keepDraft, leaveCopy, legSignature, legsFromDraft, linkMark, notRestored, readDraft, verifyKeptLegs } from '@/lib/builderDraft'

const HELD = Symbol('held') // a dialog is open over staged legs: nothing is written

/** `resumed`: the page was mounted with the legs it was left with (the chain trip), so it still holds its copy. */
export function useKeptDraft({ route, legs, isNew, unsaved, snapshot, resumed = false }) {
  let mountSig = null // set while the restore read is out: the legs as mounted
  let lastBody = null // the copy the server holds for what is on screen: not written again
  let applying = false // the kept copy is being put on screen: what it shows is taken as a whole, afterwards
  let adopted = null // legs that became a "new strategy" without the user making them: kept only once they change
  if (!resumed) forgetCopy()
  else if (!isNew()) leaveCopy()
  watch(isNew, (yes) => { if (!yes) leaveCopy() })
  const current = () => {
    if (!isNew() || unsaved() <= 0) return null
    const body = snapshot()
    return body === null ? HELD : JSON.stringify(body)
  }
  const untouched = () => legSignature(legs.value) === mountSig
  function write(body) {
    lastBody = body
    void keepDraft(body)
  }
  watch(current, (body) => {
    if (body === HELD || applying) return
    if (mountSig !== null && untouched()) return // nothing is written over a stored copy before it is read
    if (adopted !== null && legSignature(legs.value) === adopted) return
    adopted = null
    if (!body) lastBody = null
    else if (body !== lastBody) write(body)
  })
  /** The legs on screen stay, but they are not the user's new strategy (the saved one was deleted): nothing is written for them. */
  const adopt = () => { adopted = legSignature(legs.value) }

  const sameContent = (a, b) => a.length === b.length && a.every((l, i) => l.instrument_id === b[i].instrument_id && l.action === b[i].action && l.lots === b[i].lots)

  /**
   * Read the kept copy and put it on screen with `open(draft, legs)`. With a ?draft= link: the copy made from that link; else,
   * for Add Selected (`isAdd`), the copy with the ticked legs added (`add`); else, over a different kept strategy, `ask` before
   * it is replaced. Returns { handled, note }: `note` = what to say.
   */
  async function restore({ open, isAdd, add, ask, dropLink, revisit = false }) {
    mountSig = legSignature(legs.value)
    const mounted = legs.value.map((l) => ({ ...l }))
    const link = revisit ? null : linkMark(route.query.draft) // issue 1003: a revisited entry's link neither adds nor asks
    const adding = link !== null && isAdd()
    let readable = true
    let asShown = false // the screen is exactly the kept copy: not written again
    const none = { handled: false, note: null }
    const unread = (reason) => {
      readable = false
      return { handled: false, note: notRestored(reason) }
    }
    try {
      const got = await readDraft()
      if (!untouched() || got.state === 'none') return none
      if (got.state !== 'stored') {
        if (got.version !== null) holdCopy(got) // the user is told: the next change may replace it (AC-4)
        return unread(got.reason)
      }
      const draft = got.draft
      const addTo = adding && draft.link !== link
      let replaceRefused = false
      if (link !== null && draft.link !== link && !addTo) {
        if (sameContent(draft.legs, mounted) || await ask(draft.legs.length)) {
          holdCopy(got) // Replace (or the same legs): the link's legs are the new strategy now
          return none
        }
        replaceRefused = true
      }
      let kept
      try {
        kept = await verifyKeptLegs(api, legsFromDraft(draft))
      } catch (e) {
        return unread(e?.parts?.what_happened)
      }
      if (!untouched()) return none
      applying = true
      open(draft, kept)
      holdCopy(got)
      if (replaceRefused) await dropLink()
      asShown = !(addTo && await add())
      return { handled: true, note: null }
    } finally {
      mountSig = null
      applying = false
      const body = readable ? current() : null // e.g. the legs of a new draft link; an unreadable stored row is left alone
      if (body && body !== HELD) {
        if (asShown) lastBody = body
        else write(body)
      }
    }
  }

  return { restore, adopt }
}
