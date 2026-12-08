# CI notes, PR #194 (W-068)

Round 1, run 38065650427: leg-picker.spec.ts:37 timed out on a disabled pick-strike button once; it passed on retry.
Round 2 (after adding a wait), run 38066421591: leg-picker.spec.ts:40 failed at the second addLeg on mobile (twice) and desktop (once): the pick-strike button was disabled.
