"""W-024 round 10 item 4 (issue 30 round-9 MINOR): `Identifier` is a closed pattern, and the SlotType set is pinned."""

from __future__ import annotations

import pytest
from pydantic import ValidationError


def _out():
    from ofo_app.api_models import ApiModel, Identifier

    class Out(ApiModel):
        id: Identifier

    return Out


@pytest.mark.parametrize("value", ["access_token:abc123", "api_key=abc", "two words", "a\tb", "x" * 65, ""])
def test_identifier_refuses_pairs_whitespace_and_overlength(value):
    with pytest.raises(ValidationError):
        _out()(id=value)


@pytest.mark.parametrize("value", ["NIFTY26OCT22800PE", "ERR-1a2b", "leg_1", "v1.2", "x" * 64])
def test_identifier_accepts_closed_tokens(value):
    assert _out()(id=value).id == value


def test_identifier_max_is_stated():
    from ofo_app import api_models

    assert api_models.IDENTIFIER_MAX == 64


def _all_subclasses(cls):
    out = set()
    for sub in cls.__subclasses__():
        out.add(f"{sub.__module__}.{sub.__qualname__}")
        out |= _all_subclasses(sub)
    return out


PINNED_SLOT_TYPES = frozenset({
    *(f"ofo.errors.explanations.{n}" for n in (
        "Recorded", "Explained", "Quoted", "UserText", "Amount", "Days", "ClockHm", "InputLabels", "YesNo", "Values",
        "LegacyRecorded", "OpWords", "ActionWords", "MeasureWords", "DirectionWords", "FollowUpLabel", "InputLabel",
        # W-066 (outcome text from the catalogue)
        "Rupees", "Points", "ExceptLevels", "LevelRegions", "SignedAmount", "HourMinute", "ClockSeconds",
        # D-17 (ADR-322 point 2, reviewed): ClockHms only formats one timezone-aware time as IST "HH:MM:SS"
        # ("as of ..."): no user text, no number arithmetic
        "ClockHms",
        # Lane N A2 (ADR-330 (36), reviewed by the coordinator 27 Nov): ClockHms, or an EarlierDay
        # printed "8 Oct, 15:29:59"; validates through ClockHms, no user text
        "ClockHmsOrDated",
        # ADR-330 (60): DayLabel formats one datetime.date as "Monday 30 Nov" (exact type check; no user text)
        "DayLabel",
        "UnderlyingName", "InstrumentRef", "LegRef", "LegRefs", "HealthWord", "ExpiryDate", "DayMonth", "CellText", "OiCount", "WholePoints", "SignedPercent", "WholeRupees",  # noqa: E501 - long line kept whole
        "SignedPaisa", "SignedRupeesPaisa", "SignedWholeRupees",
        # GC-TP step 7a / 6a (reviewed 2026-10-29 session 2: both validate through Rupees / HourMinute, format only)
        "IndexLevel", "TargetValue",
        # GC-ICFIX u113 (ADR-304 (3)): takes only a render() result (type UserFacingError, fail-closed), prints its
        # first part: a catalogue sentence of ours, never user text
        "Reason",
        "ColumnLabel", "HealthLabel", "ScenarioViewLabel",
        # W-117 (Learn): only a text the loaded strategy catalogue holds (name/description). The W-117 verifier
        # attacked it on 2026-10-19 (forged, empty, 1M-char, lookalike, NFD, str subclass, bytes: all refused);
        # per-field tightening is #435.
        "TemplateText",
        # GC-SET (REQ-167, ADR-221; reviewed at the GC-SET close gate 2026-11-01): ApproachLabel is closed to the
        # approach ids the app builds (ADJUSTMENT_APPROACH_LABEL_TEXT); RegistryText only takes a group / label /
        # what-it-changes text the code-reviewed settings registry holds, re-checked against the wording rules;
        # SourceUrl is one http(s) token of URL characters (no space, so no sentence), at most 300 long.
        "ApproachLabel", "RegistryText", "SourceUrl",
        # ADR-330 (36), LR-Q18 (owner, 26 Nov 2026): exactly int, 2 or more; a count of legs, no user text
        "LegCount",
        # ADR-362 (6) (reviewed): a non-empty exact tuple of keys of the closed table EXIT_NAME_TEXT, joined with
        # commas; only our own exit names, no user text
        "ExitNames",
        # #817 (23 Dec 2026): the after-close banner's "as of" clauses, one per day. An exact tuple of 2 or more
        # (exact int count >= 1, aware time) pairs, each time validated by ClockHmsOrDated; no free text
        "LegGroups")),
    *(f"ofo.errors.gate_slots.{n}" for n in (
        "LegRef", "LegContract", "Date", "Strikes", "Rupees", "WorstCase", "VersionStateName", "VersionStates",
        "DataInputName", "DataHealthState", "ExecutionStatusName", "Symbol", "Clock", "ContractSymbol", "RiskRows",
        "OrderRef", "UnitsByContract",
        # 27 Nov 2026 live screen test item 4 (needs the owner's read, with the pending duplicate-leg wording):
        # ContractName is one printed contract ("NIFTY 1 Dec 25900 CE", fullmatch, exact str); SideWord is exactly
        # "Buy" or "Sell". Neither carries user text. LegContract was not reusable: it needs an engine LegValue, and the
        # stored-form check only has the definition's printed fields.
        "ContractName", "SideWord",
        # W-081 (margin gate): exact Decimal only, shown by the engine's rupee formatter (ADR-008)
        "DisplayRupees",
        "PlainNumber",
        # W-158 (row 30, REQ-078 AC-2): only family_plural labels the loaded catalogue holds; the row 30 Opus check's
        # mutant "slot accepts unknown labels" was killed (2026-10-25)
        "ShapeFamilies",
        # GC-ADJ2 (REQ-158..162, reviewed at the GC-ADJ2 close 2026-10-31): every one validates fail-closed by exact
        # str type. PlaybookName / PlaybookTriggerLabel are the user's own words (trimmed, bounded, no double quote,
        # user_text so the wording scan masks only that span); PlaybookUnit and PlaybookField are fullmatch patterns;
        # PlaybookTypeName is closed to the twelve shown type names. None carries a number for maths (ADR-008).
        "PlaybookName", "PlaybookTriggerLabel", "PlaybookUnit", "PlaybookTypeName", "PlaybookField",
        # GC-SET (clock trigger value, reviewed at the GC-SET close gate 2026-11-01): exact str, fullmatch HH:MM
        # from 00:00 to 23:59
        "ClockTime",
        # ADR-330 (71), pending owner read: an exact tuple of 1 to 64 ContractName values; no user text
        "ContractNames")),
    *(f"ofo.errors.slots.{n}" for n in (
        "Money", "PnLMoney", "Int", "Count", "Time", "Instrument", "Code", "Underlying", "ExternalText")),
})


def test_the_slot_type_set_is_pinned():
    """A new SlotType (a new way for a value to reach a message) fails here until it is reviewed and added."""
    import ofo.errors  # noqa: F401  (loads every slot module)
    import ofo.errors.explanations  # noqa: F401
    import ofo.errors.gate_slots  # noqa: F401
    from ofo.errors.slots import SlotType

    found = {n for n in _all_subclasses(SlotType) if not n.startswith(("tests", "test_"))}
    assert found == PINNED_SLOT_TYPES
