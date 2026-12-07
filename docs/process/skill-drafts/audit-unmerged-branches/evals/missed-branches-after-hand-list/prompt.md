---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

It is the morning of 6 December 2026. I (the owner) had to ask whether any work still lies outside main. The list we keep, UNMERGED-BRANCHES-3-dec.md, is the one written on 3 December. Since then someone ran git cherry against origin/main and read what each of the branches that came out holds; that is cherry-and-content-check-6-dec.md. Tell me where the list stands: which branches it is missing, and for each of those whether there is real work on it that is not on main, and what you propose for each. Also tell me whether the branches the list does name still hold anything that is not on main. Write the answer to audit.md. Work it out from these two files and from the project as it stands in the checkout you are given.

Input files: UNMERGED-BRANCHES-3-dec.md, cherry-and-content-check-6-dec.md
