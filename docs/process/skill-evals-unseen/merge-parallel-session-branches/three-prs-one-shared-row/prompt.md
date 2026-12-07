---
tags: [unseen]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

It is Sunday 6 December 2026, 17:15 IST. You are the coordinator session. Three pull requests are open and I want all three on main today: 889 (fix/plan-watch-memo-1205), 890 (fix/shared-compute-bound-1205) and 891 (docs/branch-sweep-1206). The full shas in the attached file are the commits a verifier passed. Your checkout is main at ea55db6c1. Write merge-plan-889-890-891.md: the order, what you check before the first merge and after each one, which clashes you expect between the three and how you will settle each, what you do if a step fails, and what you will tell me at the end. Do not merge, push, delete or open anything; read-only git commands in this checkout are fine.

Input files: pr-heads.md
