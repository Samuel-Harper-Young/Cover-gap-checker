"""Tests for the broker's questions, the emails, the advice record and the insurer summary."""

from datetime import date

import pytest

from checks import find_questions, missing_documents, percent_change
from documents import INCREASE, KEEP, draft_follow_up, draft_record, draft_summary
from sample_data import CLIENTS
from tracker import find_outstanding, start_renewal

LAST_YEAR = CLIENTS["Marigold Café"]["last_year"]
RENEWS = date(2027, 1, 10)
NO_NOTES = {"changes": "", "claims": ""}
SAME_AS_LAST_YEAR = {**LAST_YEAR, "claims": 0}
GAP = {
    "rebuild_cost": 1_000_000,
    "rebuild_status": "Approximate",
    "sum_insured": 750_000,
    "claim": 200_000,
    "threshold": 100,
    "rule": "Any underinsurance",
    "extra_premium": 1_000,
}
ADVICE = {
    "told_on": date(2026, 12, 15),
    "told_by": "Email",
    "decision": "Get a valuation first",
    "reason": "Wants a surveyor to confirm the figure",
    "follow_up": date(2027, 1, 14),
    "reviewer": "A. Broker",
}


def questions_for(sum_insured=1_000_000, **changes):
    """Return the questions raised when some of last year's figures change."""
    return " ".join(find_questions(LAST_YEAR, {**SAME_AS_LAST_YEAR, **changes}, sum_insured))


def renewal_for(name, **changes):
    """Return a client's renewal, with any figures changed as if by a broker."""
    renewal = start_renewal(name, CLIENTS[name])
    renewal.figures.update(changes)
    return renewal


def email_for(name):
    """Return the email the app would draft for one of the made-up clients."""
    renewal = renewal_for(name)
    client = renewal.client
    return draft_follow_up(
        client["contact"],
        renewal.readings,
        renewal.figures,
        find_questions(client["last_year"], renewal.figures, renewal.sum_insured),
        missing_documents(renewal.received),
        renews=None if renewal.replied else RENEWS,
    )


def test_percent_change():
    assert percent_change(1_000_000, 1_400_000) == 40
    assert percent_change(1_000_000, 700_000) == -30


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"rebuild_cost": 750_000}, "same as last year"),
        ({"rebuild_cost": 75_000}, "rebuild cost is down 90%"),
        ({"turnover": 1_400_000}, "Turnover is up 40%"),
        ({"turnover": 600_000}, "Turnover is down 40%"),
        ({"payroll": 390_000}, "Payroll is up 50%"),
        ({"staff": 6}, "6 staff, down from 8"),
        ({"staff": 10}, "payroll has not gone up"),
        ({"claims": 1}, "date, cause and cost"),
    ],
)
def test_changes_a_broker_should_ask_about(changes, expected):
    assert expected in questions_for(**changes)


def test_underinsurance_is_raised_with_the_client():
    assert "insured for £750,000" in questions_for(sum_insured=750_000, rebuild_cost=1_000_000)


def test_missing_figures_do_not_raise_questions():
    nothing = dict.fromkeys(SAME_AS_LAST_YEAR)
    assert find_questions(LAST_YEAR, nothing, 750_000) == []


def test_follow_up_asks_only_for_what_is_needed():
    email = email_for("Marigold Café")
    assert "- your total annual payroll" in email
    assert "- rebuild cost: £1,000,000" in email  # approximate, so ask to confirm
    assert "- number of staff: 10" in email  # worked out, so ask to confirm
    assert "your turnover for the last 12 months" not in email  # already given
    assert "- your latest rebuild valuation" in email  # document not received
    assert "fire risk assessment" not in email  # document already received


def test_follow_up_asks_again_when_a_figure_is_unclear():
    email = email_for("Harbour Street Bakery")
    assert "couldn't be sure of the details:\n- the full cost to rebuild" in email


def test_follow_up_is_short_when_nothing_is_needed():
    email = email_for("Fernway Florist")
    assert "That's everything I need for now." in email
    assert "I still need" not in email


def test_record_shows_the_figures_and_the_decision():
    record = draft_record("Test Café", GAP, ADVICE)
    for expected in (
        "Rebuild cost: £1,000,000 (approximate, from the client's email)",
        "Red. The building is insured for 75% of its rebuild cost, which is £250,000 too low.",
        "On a £200,000 claim, the policy would pay £150,000 and the client would pay £50,000.",
        "On a total loss, the policy would pay £750,000 and the client would pay £250,000.",
        "Raising the sum insured to £1,000,000 could cost about £1,000 more a year.",
        "Client told: 15 December 2026",
        "Client's decision: Get a valuation first",
        "Follow up on: 14 January 2027",
        "Reviewed by: A. Broker",
    ):
        assert expected in record


def test_blank_details_are_never_filled_in():
    record = draft_record("Test Café", GAP, dict.fromkeys(ADVICE))
    assert record.count("not recorded") == 6


def test_record_leaves_out_the_cost_when_there_is_no_gap():
    record = draft_record("Test Café", {**GAP, "sum_insured": 1_000_000, "extra_premium": 0}, ADVICE)
    assert "more a year" not in record


def test_first_email_explains_why_the_broker_is_writing():
    email = email_for("Old Mill Pottery")
    assert "Your policy renews on 10 January 2027." in email
    assert "Thanks for getting back to me" not in email
    assert "Could you tell me:\n- the full cost to rebuild" in email


def test_summary_lists_everything_unconfirmed():
    summary = draft_summary(renewal_for("Marigold Café"), RENEWS, None, NO_NOTES)
    for expected in (
        "Status: DRAFT, with 8 points still to confirm",
        "Rebuild cost: £1,000,000, up 33% from £750,000 (to confirm)",
        "Annual turnover: £1,400,000, up 40% from £1,000,000\n",
        "Annual payroll: not known yet (last year £260,000)",
        "REASONS FOR ANY BIG CHANGES\nNot explained yet.",
        "Not confirmed yet.",
        "To be decided. Currently £750,000, which is 75% of the rebuild cost.",
        "- rebuild cost\n",
        "- why the figures have changed",
        "- buildings sum insured",
    ):
        assert expected in summary


def test_summary_is_ready_when_nothing_is_outstanding():
    renewal = renewal_for("Fernway Florist")
    summary = draft_summary(renewal, RENEWS, None, NO_NOTES)
    assert find_outstanding(renewal) == []
    assert "Status: Ready for the broker's final check" in summary
    assert "£400,000, which covers the full rebuild cost." in summary
    assert "Nothing outstanding." in summary


@pytest.mark.parametrize(
    "decision, expected",
    [
        (INCREASE, "£1,000,000, the full rebuild cost. Currently £750,000."),
        (KEEP, "£750,000, which is 75% of the rebuild cost. The client has chosen not to"),
        ("Still deciding", "To be decided."),
    ],
)
def test_summary_follows_the_clients_decision(decision, expected):
    summary = draft_summary(renewal_for("Marigold Café"), RENEWS, decision, NO_NOTES)
    assert expected in summary
    assert ("- buildings sum insured" in summary) == (decision == "Still deciding")


def test_summary_includes_the_brokers_notes():
    notes = {"changes": "Opened a second seating area.", "claims": "Leak in March, pipe replaced."}
    summary = draft_summary(renewal_for("Marigold Café", claims=1), RENEWS, None, notes)
    assert "REASONS FOR ANY BIG CHANGES\nOpened a second seating area." in summary
    assert "1 reported. Leak in March, pipe replaced." in summary
    assert "- why the figures have changed" not in summary


@pytest.mark.parametrize("name", ["Old Mill Pottery", "Harbour Street Bakery"])
def test_missing_figures_are_not_reported_as_unchanged(name):
    summary = draft_summary(renewal_for(name), RENEWS, None, NO_NOTES)
    assert "Not known yet, as some figures are missing." in summary
    assert "No big changes" not in summary
    assert "None reported" not in summary


def test_claims_without_details_are_flagged():
    summary = draft_summary(renewal_for("Marigold Café", claims=2), RENEWS, None, NO_NOTES)
    assert "2 reported. Details not given yet." in summary
    assert "- details of the claims" in summary
