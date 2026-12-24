"""Issue 805: every refused strategy save that a request can cause says its own cause, never only "cannot be saved as
sent" (27 Nov 2026 gave that to two legs on one contract; these are the others). ADR-003: cause and next step, no
advice."""
import ast
import datetime
import inspect
from decimal import Decimal

import pytest
from ofo.engine.legs import Action, Instrument
from ofo.strategy import definition as sd
from ofo.strategy import stored_form as sf
from ofo_app.routes.strategies import StrategyCreateIn, refused_answer

EXPIRY = datetime.date(2025, 12, 1)
LOT = 75
GENERIC = "This strategy definition cannot be saved as sent."


def _terms(instrument=Instrument.CE, strike=Decimal("25900")):
    return sf.CatalogueTerms("NIFTY", instrument, strike, EXPIRY, LOT, True)


def _by_id(contract_id):
    return _terms(strike=Decimal(20000 + 50 * contract_id))


def _leg(contract_id=1, quantity=LOT):
    return sf.LegChoice(contract_id, Action.SELL, quantity)


def _build(choices, resolve=_by_id, underlying="NIFTY"):
    with pytest.raises(sf.StoredFormError) as err:
        sf.build_from_catalogue(underlying, choices, resolve)
    return refused_answer(err.value, 422).message


@pytest.mark.parametrize(("message", "cause"), [
    (lambda: _build([]), "This strategy has no legs."),
    (lambda: _build([_leg(i) for i in range(1, sd.MAX_LEGS + 2)]),
     "This strategy has 21 legs. A strategy holds at most 20."),
    (lambda: _build([_leg(1), _leg(2)], lambda i: {1: _by_id(1), 2: _terms(Instrument.FUT)}[i]),
     "Leg 2 is a futures leg with a strike price. A futures contract has no strike price."),
    (lambda: _build([_leg()], lambda _i: _terms(strike=None)), "Leg 1 has a strike price that cannot be saved."),
    (lambda: _build([_leg()], lambda _i: _terms(strike=Decimal("2.59E+4"))),
     "Leg 1 has a strike price that cannot be saved."),
    (lambda: _build([_leg(1), _leg(2, LOT * 20000)]), "Leg 2 has a quantity outside 1 to 1000000 units."),
    (lambda: _build([_leg()], lambda _i: _terms(instrument="CE")),
     "Leg 1 has a side, instrument or expiry that cannot be saved."),
    (lambda: _build([_leg()], lambda _i: sf.CatalogueTerms("BANKEX", Instrument.CE, Decimal(1), EXPIRY, LOT, True),
                    "BANKEX"), "The underlying of this strategy is not supported."),
])
def test_each_cause_has_its_own_sentence(message, cause):
    shown = message()
    assert shown.what_happened == cause
    assert shown.next_action and shown.impact == "The draft was not saved or changed."


def test_a_request_with_no_legs_reaches_the_domain_and_its_sentence():
    assert StrategyCreateIn.model_validate({"underlying": "NIFTY", "legs": []}).legs == []


def test_two_legs_on_one_catalogue_contract_and_a_repeated_limit_name_say_so():
    leg = sd.DefinitionLeg(Action.SELL, Instrument.CE, Decimal("25900"), EXPIRY, LOT)
    other = sd.DefinitionLeg(Action.BUY, Instrument.CE, Decimal("26000"), EXPIRY, LOT)
    with pytest.raises(sf.StoredFormError) as err:
        sf.SavedDefinition(sd.StrategyDefinition("NIFTY", (leg, other)), (7, 7))
    assert refused_answer(err.value, 422).message.what_happened == "Two legs are on the same contract."
    with pytest.raises(sd.DefinitionError) as repeated:
        sd.StrategyDefinition("NIFTY", (leg,), risk_limits=(("max_loss", Decimal(1)), ("max_loss", Decimal(2))))
    assert refused_answer(sf._definition_refused(repeated.value), 422).message.what_happened != GENERIC


#: Type guards a request cannot reach (a caller's programming error); they keep the generic sentence.
_PROGRAMMER_ERRORS = {"definition must be a StrategyDefinition", "to_document needs a SavedDefinition",
                      "must be a LegChoice", "legs must be a tuple", "every leg must be a DefinitionLeg"}


@pytest.mark.parametrize(("module", "names"), [(sf, ("StoredFormError",)), (sd, ("DefinitionError",))])
def test_every_refusal_of_a_definition_names_its_cause(module, names):
    """A new raise site without a cause fails here (the class of issue 805, not its listed cases)."""
    source = inspect.getsource(module)
    missing = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ClassDef | ast.FunctionDef) and node.name in ("change_items", "render_change_items"):
            continue
        if not (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)
                and getattr(node.exc.func, "id", None) in names):
            continue
        text = ast.get_source_segment(source, node.exc)
        if module is sf and "INVALID_DEFINITION" not in text:
            continue
        if "cause=" in text or "change item" in text or "change_items" in text or "changes_from" in text \
                or "from_engine" in text or "summary holds" in text:
            continue
        if not any(known in text for known in _PROGRAMMER_ERRORS):
            missing.append(f"line {node.lineno}: {text}")
    assert missing == []
