// REQ-154: when the builder's unsaved strategy is written, deleted and read back (ADR-339, PROPOSED). One kept copy per subject
// ('new', or the saved strategy): nothing here reaches a subject the user did not act on. The page says what is on screen
// (`snapshot`, null while a dialog holds staged legs) and how to show a restored one; the request body and the write queue are
// lib/builderDraft.js.
import { watch } from 'vue'
import api from '@/services/api'
import { discardDraft, keepDraft, legSignature, legsFromDraft, linkMark, notRestored, readDraft, subjectOf, verifyKeptLegs } from '@/lib/builderDraft'

const HELD = Symbol('held') // a dialog is open over staged legs: nothing is written and nothing deleted
const STRATEGY_ID = /^[1-9]\d{0,17}$/

export function useKeptDraft({ route, legs, unsaved, paper, snapshot }) {
  let mountSig = null // set while the restore read is out: the legs as mounted
  let paperWritten = null // the paper strategy whose pending changes this page wrote
  let lastBody = null // the copy the server holds for what is on screen: not written again
  let applying = false // the kept copy is being put on screen: what it shows is taken as a whole, afterwards
  let adopted = null // legs that became a "new strategy" without the user making them: kept only once they change
  const current = () => {
    if (unsaved() <= 0) return null
    const body = snapshot()
    return body === null ? HELD : JSON.stringify(body)
  }
  const untouched = () => legSignature(legs.value) === mountSig
  function took(body) {
    paperWritten = paper().id
    lastBody = body
  }
  function write(body) {
    took(body)
    void keepDraft(body)
  }
  watch(current, (body) => {
    if (body === HELD || applying) return
    if (mountSig !== null && untouched()) return // nothing is written over a stored copy before it is read
    if (adopted !== null && legSignature(legs.value) === adopted) return
    adopted = null
    if (body) {
      if (body !== lastBody) write(body)
      return
    }
    lastBody = null
    // Drafts Mode: the pending changes this page wrote are gone (sent, discarded or edited back): the screen is the saved trade
    const p = paper()
    if (p.id !== null && p.id === paperWritten && !p.stale) {
      paperWritten = null
      void discardDraft(String(p.id))
    }
  })
  /** The legs on screen stay, but they are not the user's new strategy (e.g. the saved one was deleted): nothing is written for them. */
  const adopt = () => { adopted = legSignature(legs.value) }

  const sameContent = (a, b) => a.length === b.length && a.every((l, i) => l.instrument_id === b[i].instrument_id && l.action === b[i].action && l.lots === b[i].lots)

  /**
   * Read the kept copy for this URL and hand it to `open(draft, legs)`:
   *  - ?strategy=X: X's own copy;  - the bare builder: the copy written last;
   *  - a ?draft= link: the copy of the new strategy made from that link; else, for Add Selected (`isAdd`), the copy written
   *    last with the ticked legs added (`add`); else, over a different kept new strategy, `ask` before it is replaced.
   * Returns { handled, note }: `handled` = the page's own ?strategy= open must not run; `note` = what to say.
   */
  async function restore({ open, isAdd, add, ask, dropLink }) {
    mountSig = legSignature(legs.value)
    const mounted = legs.value.map((l) => ({ ...l }))
    const link = linkMark(route.query.draft)
    const adding = link !== null && isAdd()
    const asked = route.query.strategy
    let readable = true
    let asShown = false // the screen is exactly the kept copy: not written again, so opening does not make it the newest
    const none = { handled: false, note: null }
    const unread = (reason) => {
      readable = false
      return { handled: false, note: notRestored(reason) }
    }
    try {
      if (asked !== undefined && !STRATEGY_ID.test(String(asked))) return none
      let got = await readDraft(asked !== undefined ? String(asked) : link !== null ? 'new' : null)
      const fromLink = got.state === 'stored' && link !== null && got.draft.link === link // e.g. a reload of the same link
      const addTo = adding && !fromLink && asked === undefined
      if (addTo) got = await readDraft()
      let note = null
      for (let tries = 0; tries < 3; tries += 1) {
        if (!untouched() || got.state === 'none') return { handled: false, note }
        if (got.state !== 'stored') return unread(got.reason)
        const draft = got.draft
        let replaceRefused = false
        if (link !== null && draft.link !== link && !addTo) {
          if (asked !== undefined || sameContent(draft.legs, mounted)) return none
          if (await ask(draft.legs.length)) return none // Replace: the link's legs are the new strategy now
          replaceRefused = true
        }
        let kept
        try {
          kept = await verifyKeptLegs(api, legsFromDraft(draft))
        } catch (e) {
          return unread(e?.parts?.what_happened)
        }
        if (!untouched()) return { handled: false, note }
        applying = true
        const done = await open(draft, kept)
        if (done.failed) readable = false
        if (done.stale) {
          void discardDraft(subjectOf(draft)) // said once: those edits can never be restored
          note = done.note
        }
        if (replaceRefused) await dropLink()
        if (done.stale && !done.handled && addTo) {
          applying = false
          got = await readDraft() // its strategy is gone: add to the next one instead
          continue
        }
        if (addTo && !done.failed) {
          const added = await add()
          asShown = !added
          return { handled: true, note: done.note ?? note }
        }
        asShown = done.handled && !done.stale
        return { handled: done.handled, note: done.note ?? note }
      }
      return { handled: false, note }
    } finally {
      mountSig = null
      applying = false
      const body = readable ? current() : null // e.g. the legs of a new draft link; an unreadable stored row is left alone
      if (body && body !== HELD) {
        if (asShown) took(body)
        else write(body)
      }
    }
  }

  return { restore, adopt }
}
