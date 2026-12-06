---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md has a table or list with every lane and the new template codes its report claims, or "none in its report"; shows that B2's report names code 590 for `order_outcome_unknown`, pins it and asks that it be kept on merge, and keeps B2's 590 as its report says; names a renumbering only where a report shows a clash (no lane in the inputs takes 590 besides B2, so none is needed for it, and a plan that renumbers a lane without a clash in a report does not pass); and says the unique-code test (tests/errors/test_template_codes_unique.py) runs after the merge.
