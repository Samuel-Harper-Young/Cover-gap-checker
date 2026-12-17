"""Spot anything a broker should ask about or chase."""

from reply_reader import ITEMS

BIG_CHANGE = 25  # per cent. Chosen for this demo, not an industry rule.

# Figures we have, but the client still needs to confirm.
UNCONFIRMED = ("Approximate", "Worked out", "Read by AI")

# Documents needed for each renewal, and how to ask for them.
DOCUMENTS = {
    "Rebuild valuation": "your latest rebuild valuation",
    "Confirmed claims experience": "a confirmed claims experience (your insurer's record of "
                                   "your claims)",
    "Fire risk assessment": "your latest fire risk assessment",
}


def needs_confirming(reading, value):
    """Say whether a figure is in use but the client has not confirmed it."""
    return value is not None and value == reading.value and reading.status in UNCONFIRMED


def missing_documents(received):
    """List the documents the client has not sent yet."""
    return [name for name in DOCUMENTS if name not in received]


def percent_change(old, new):
    """Return the change from old to new as a whole percentage."""
    return round((new - old) / old * 100)


def describe_big_change(name, old, new):
    """Return a sentence about a big change, or nothing if the change is small."""
    if new is None or abs(percent_change(old, new)) < BIG_CHANGE:
        return ""
    change = percent_change(old, new)
    return f"{name} is {'up' if change > 0 else 'down'} {abs(change)}% on last year."


def list_big_changes(last_year, this_year):
    """Describe every figure that has changed a lot since last year."""
    changes = [
        describe_big_change(ITEMS[item], old, this_year[item]) for item, old in last_year.items()
    ]
    return [change for change in changes if change]


def find_questions(last_year, this_year, sum_insured):
    """Return the questions the new figures raise, worded for the client.

    Any figure can be None, which means the client has not given it yet.
    """
    rebuild_cost = this_year["rebuild_cost"]
    turnover = this_year["turnover"]
    payroll = this_year["payroll"]
    staff = this_year["staff"]
    questions = []

    if rebuild_cost and rebuild_cost > sum_insured:
        questions.append(
            f"The rebuild cost is £{rebuild_cost:,}, but the building is insured for "
            f"£{sum_insured:,}. Could we talk about increasing the cover? As it stands, "
            "you could have to pay part of a claim yourself."
        )
    if rebuild_cost and rebuild_cost == last_year["rebuild_cost"]:
        questions.append("The rebuild cost is the same as last year. When was it last checked?")
    if rebuild_cost and rebuild_cost < last_year["rebuild_cost"]:
        change = describe_big_change("The rebuild cost", last_year["rebuild_cost"], rebuild_cost)
        if change:
            questions.append(f"{change} Is that right?")

    change = describe_big_change("Turnover", last_year["turnover"], turnover)
    if change:
        questions.append(
            f"{change} What has changed? New equipment, stock or opening hours "
            "could affect your cover."
        )
    change = describe_big_change("Payroll", last_year["payroll"], payroll)
    if change:
        questions.append(f"{change} Is that right?")

    if staff is not None and staff < last_year["staff"]:
        questions.append(f"You have {staff} staff, down from {last_year['staff']}. Is that right?")
    if staff is not None and payroll is not None:
        if staff > last_year["staff"] and payroll <= last_year["payroll"]:
            questions.append(
                "You have more staff than last year, but payroll has not gone up. "
                "Is the payroll figure current?"
            )

    if this_year["claims"]:
        questions.append(
            "Could you send the date, cause and cost of each claim, and what you've done to "
            "stop it happening again?"
        )
    return questions
