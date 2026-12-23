// REQ-154: when the builder's unsaved strategy is written, deleted and read back (ADR-339, PROPOSED). The page says what is on
// screen (`snapshot`) and how to show a restored one (`restore(open)`); the request body and the write queue are lib/builderDraft.js.
import { watch } from 'vue'
import api from '@/services/api'
import { discardDraft, keepDraft, legSignature, legsFromDraft, linkMark, notRestored, readDraft, verifyKeptLegs } from '@/lib/builderDraft'

export function useKeptDraft({ route, legs, unsaved, paper, snapshot }) {
  let mountSig = null // set while the restore read is out: the legs as mounted
  let paperWritten = null // the paper strategy whose pending changes this page wrote
  const current = () => (unsaved() > 0 ? JSON.stringify(snapshot()) : null)
  const untouched = () => legSignature(legs.value) === mountSig
  function write(body) {
    paperWritten = paper().id
    void keepDraft(body)
  }
  watch(current, (body) => {
    if (mountSig !== null && untouched()) return // nothing is written over the stored row before it is read
    if (body) return write(body)
    // Drafts Mode: the pending changes this page wrote are gone (sent, discarded or edited back): the screen is the saved trade
    const p = paper()
    if (p.id !== null && p.id === paperWritten && !p.stale) {
      paperWritten = null
      void discardDraft()
    }
  })

  /** Read the stored draft once and hand it to `open(draft, legs)`. Returns { handled, note }: `handled` = the page's own
   *  ?strategy= open must not run; `note` = what to say (set by the page after its opens). */
  async function restore(open) {
    mountSig = legSignature(legs.value)
    let readable = true
    try {
      const got = await readDraft()
      if (!untouched() || got.state === 'none') return { handled: false, note: null }
      if (got.state !== 'stored') {
        readable = false
        return { handled: false, note: notRestored(got.reason) }
      }
      const draft = got.draft
      const link = linkMark(route.query.draft)
      if (link !== null && draft.link !== link) return { handled: false, note: null }
      const owner = draft.paper_id ?? draft.strategy_id
      if (route.query.strategy !== undefined && String(owner) !== String(route.query.strategy)) return { handled: false, note: null }
      let kept
      try {
        kept = await verifyKeptLegs(api, legsFromDraft(draft))
      } catch (e) {
        readable = false
        return { handled: false, note: notRestored(e?.parts?.what_happened) }
      }
      if (!untouched()) return { handled: false, note: null }
      const done = await open(draft, kept)
      if (done.failed) readable = false
      return done
    } finally {
      mountSig = null
      const body = readable ? current() : null // e.g. the legs of a new draft link; an unreadable stored row is left alone
      if (body) write(body)
    }
  }

  return { restore }
}
