import { describe, expect, it } from 'vitest'
import { exitEndText } from '@/lib/usePaperExit'
import { NOT_SENT_LINE, REAL_EXIT_STORED_TEXT, REAL_HELD_EXIT_STORED_TEXT } from '@/lib/positionKind'

// A position held at the broker keeps its own book in the app (ADR-292 (4)), so its stored exit closes it here: the done line
// must still carry the "Not sent" line (ADR-330 (73)) and must not say the position stays open until Zerodha shows it closed.
describe('done line of a real exit', () => {
  it('held: stored, not sent, place it in Kite; nothing about staying open', () => {
    const line = exitEndText('done', ['A'], { orders: [{ id: 1 }], sent: 1, kind: 'real', held: true })
    expect(line).toBe(`A: ${REAL_HELD_EXIT_STORED_TEXT}`)
    expect(line).toContain(NOT_SENT_LINE)
    expect(line).not.toContain('stays open')
    expect(line).not.toContain('Exit placed on paper')
  })
  it('sent from the app: unchanged', () => {
    expect(exitEndText('done', ['A'], { kind: 'real' })).toBe(`A: ${REAL_EXIT_STORED_TEXT}`)
  })
})
