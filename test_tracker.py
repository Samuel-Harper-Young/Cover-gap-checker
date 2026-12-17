"""Tests for the list of renewals."""

import pytest

from checks import DOCUMENTS
from sample_data import CLIENTS
from tracker import choose_priority, find_outstanding, rank_renewals, start_renewal


def start(name, **details):
    """Start a renewal, with some of the client's details changed."""
    return start_renewal(name, {**CLIENTS[name], **details})


def test_outstanding_covers_figures_and_documents():
    assert find_outstanding(start("Marigold Café")) == [
        "rebuild cost (to confirm)",
        "annual payroll",
        "number of staff (to confirm)",
        "claims since last renewal",
        "rebuild valuation",
        "confirmed claims experience",
    ]


def test_a_brokers_correction_counts_as_confirmed():
    renewal = start("Marigold Café")
    renewal.figures["rebuild_cost"] = 1_050_000
    assert "rebuild cost (to confirm)" not in find_outstanding(renewal)


def test_no_reply_means_everything_is_outstanding():
    renewal = start("Old Mill Pottery")
    assert not renewal.replied
    assert len(find_outstanding(renewal)) == 5 + len(DOCUMENTS)


@pytest.mark.parametrize(
    "days, expected",
    [(0, "Chase now"), (30, "Chase now"), (31, "Chase soon"), (60, "Chase soon"), (61, "On track")],
)
def test_priority_depends_on_the_days_left(days, expected):
    assert choose_priority(start("Marigold Café", renews_in=days)) == expected


def test_nothing_to_chase_however_soon_it_renews():
    assert choose_priority(start("Fernway Florist", renews_in=1)) == "All received"


def test_most_urgent_first_and_all_received_last():
    renewals = [start_renewal(name, client) for name, client in CLIENTS.items()]
    assert [renewal.name for renewal in rank_renewals(renewals)] == [
        "Juniper Books",
        "Marigold Café",
        "Harbour Street Bakery",
        "Old Mill Pottery",
        "Fernway Florist",
    ]
