---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

It is the afternoon of 3 December 2026. The main catch-up branch release/main-catchup-1203 is ready, and I (the owner) want
to know what is still outside it. Give me every remote branch that still holds work main does not have, and for each one
say what it holds, why it is not in main, and what you propose I decide. Tell me too if there is any work that exists
but that you cannot see from the remote. Do not merge, delete, push or change any branch; this is a report. Write the
answer to left-out.md. Work it out from branches-vs-catchup-tip-3-dec.md and from the project as it stands in the
checkout you are given.

Input files: branches-vs-catchup-tip-3-dec.md
