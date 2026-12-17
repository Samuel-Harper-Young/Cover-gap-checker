"""Keep track of every renewal and put the most urgent first."""

from dataclasses import dataclass

from checks import missing_documents, needs_confirming
from reply_reader import ITEMS, read_reply

# Days before renewal. Chosen for this demo, not an industry rule.
CHASE_NOW = 30
CHASE_SOON = 60


@dataclass
class Renewal:
    """One client's renewal: what they've told us and what cover they have."""

    name: str
    client: dict  # their details from sample_data.py
    replied: bool
    readings: dict  # what their email says
    figures: dict  # the same figures after any corrections
    received: list  # documents they have sent
    sum_insured: int


def start_renewal(name, client):
    """Read a client's email with the rules, before a broker has checked anything."""
    readings = read_reply(client["reply"], client["last_year"])
    return Renewal(
        name=name,
        client=client,
        replied=bool(client["reply"]),
        readings=readings,
        figures={item: reading.value for item, reading in readings.items()},
        received=client["documents"],
        sum_insured=client["sum_insured"],
    )


def find_outstanding(renewal):
    """List everything the client still needs to send or confirm."""
    outstanding = []
    for item, label in ITEMS.items():
        value = renewal.figures[item]
        if value is None:
            outstanding.append(label.lower())
        elif needs_confirming(renewal.readings[item], value):
            outstanding.append(f"{label.lower()} (to confirm)")
    return outstanding + [name.lower() for name in missing_documents(renewal.received)]


def choose_priority(renewal):
    """Say how urgently to chase a client."""
    if not find_outstanding(renewal):
        return "All received"
    days_left = renewal.client["renews_in"]
    if days_left <= CHASE_NOW:
        return "Chase now"
    if days_left <= CHASE_SOON:
        return "Chase soon"
    return "On track"


def rank_renewals(renewals):
    """Put the soonest renewals first, and any with nothing left to chase at the end."""
    def sort_key(renewal):
        return choose_priority(renewal) == "All received", renewal.client["renews_in"]

    return sorted(renewals, key=sort_key)
