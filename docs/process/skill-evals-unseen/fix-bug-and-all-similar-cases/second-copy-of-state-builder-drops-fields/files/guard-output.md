# Guard run, 2026-11-01 06:24 (build/gcmu-bg, after the step 4 round 1 work)

Command: `python -m pytest tests/test_no_order_placement.py -q -x`

```
.F
__________________ test_every_backend_module_passes_the_scan ___________________

    def test_every_backend_module_passes_the_scan() -> None:
        assert len(_modules_under(BACKEND)) > 50, "the scan must actually see the backend"  # noqa: PLR2004
>       assert scan_tree(BACKEND) == []
E       assert ['ofo_app/bac...eck._tighten'] == []
E
E         Left contains 5 more items, first extra item: "ofo_app/background.py:208: uses another module's private name ofo_app.routes.adjustment_check._sync_records"

tests/test_no_order_placement.py:217: AssertionError
FAILED tests/test_no_order_placement.py::test_every_backend_module_passes_the_scan
1 failed, 1 passed
```

Full list the scan returns for the tree (printed by calling `scan_tree(BACKEND)`):

```
ofo_app/background.py:208: uses another module's private name ofo_app.routes.adjustment_check._sync_records
ofo_app/background.py:59: uses another module's private name ofo.outcome.service._solved_iv
ofo_app/background.py:59: uses another module's private name ofo.outcome.service._unit_greeks
ofo_app/background.py:66: uses another module's private name ofo_app.adjustment_check._engine_legs
ofo_app/background.py:66: uses another module's private name ofo_app.adjustment_check._tighten
```
