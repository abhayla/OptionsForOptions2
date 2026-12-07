---
tags: [unseen]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

It is Thursday 3 December 2026, 20:30 IST. You are the coordinator session. I have decided: all work now moves to main, and new sessions start from main. Main has not moved since 17 November. The build we tested on 2 December is the integration branch integration/weekend-r3-1129 at ebfb207b8, and your checkout is that build. PR 722 is the branch fix/ic-live-test-1123. On 29 November I said PR 722 is never merged. I have now decided all work moves to main. I attached every remote branch that is ahead of the build, with the number of commits ahead and what each one changes. Write main-catchup-plan.md: which branches go in, in what order, how the work gets from the build to main, which branches stay out and why, what you check before and after, and what you will tell me. Do not merge, push, delete or open a pull request; read-only git commands in this checkout are fine.

Input files: branch-heads.md
