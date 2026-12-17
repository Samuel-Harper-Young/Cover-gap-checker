"""Write the follow-up email, the advice record and the insurer summary as plain text."""

from calculations import cover_ratio, gap_rating, payout_after_average, shortfall, show_percent
from checks import DOCUMENTS, list_big_changes, needs_confirming, percent_change
from reply_reader import ITEMS
from tracker import find_outstanding

# The two decisions that settle what cover to ask insurers for.
INCREASE = "Increase the sum insured"
KEEP = "Keep the current sum insured"

# How to ask the client for each item.
REQUESTS = {
    "rebuild_cost": "the full cost to rebuild the property, including professional fees "
                    "and site clearance (not its market value)",
    "turnover": "your turnover for the last 12 months",
    "payroll": "your total annual payroll",
    "staff": "how many staff you have now",
    "claims": "any claims or incidents since your last renewal, even small ones",
}

# How the record describes where the rebuild cost came from.
SOURCES = {
    "Found": "from the client's email",
    "Approximate": "approximate, from the client's email",
    "Read by AI": "read by AI from the client's email, not yet confirmed",
    "Entered by broker": "entered by the broker",
}


def show_value(item, value):
    """Format a figure as money or as a plain number."""
    return f"{value:,}" if item in ("staff", "claims") else f"£{value:,}"


def bullet_list(heading, lines):
    """Return a heading with bullet points, or nothing if there are no points."""
    if not lines:
        return ""
    return heading + "\n" + "\n".join(f"- {line}" for line in lines) + "\n\n"


def draft_follow_up(contact, readings, figures, questions, documents=(), renews=None):
    """Write an email that asks only for what is still needed.

    Give the renewal date if the client has not replied yet. The email then opens by
    saying why the broker is writing, instead of thanking them for a reply.
    """
    missing, unclear, to_confirm = [], [], []
    for item, reading in readings.items():
        value = figures[item]
        if value is None and reading.status == "Unclear":
            unclear.append(REQUESTS[item])
        elif value is None:
            missing.append(REQUESTS[item])
        elif needs_confirming(reading, value):
            to_confirm.append(f"{ITEMS[item].lower()}: {show_value(item, value)}")

    if renews:
        opening = f"Your policy renews on {long_date(renews)}. "
        reason_ending = "so I need a few details from you."
    else:
        opening = "Thanks for getting back to me. "
        reason_ending = "so there are a few things to check."
    greeting = f"Subject: Your renewal details\n\nHi {contact},\n\n{opening}"
    sign_off = "Thank you,\n[Your name]"
    if not (missing or unclear or to_confirm or questions or documents):
        return greeting + "That's everything I need for now.\n\n" + sign_off

    return (
        greeting
        + "I want to make sure your cover still fits the business before I speak to insurers, "
        + reason_ending + "\n\n"
        + bullet_list("Could you tell me:" if renews else "I still need:", missing)
        + bullet_list("You mentioned these, but I couldn't be sure of the details:", unclear)
        + bullet_list("Please confirm these are right:", to_confirm)
        + bullet_list("Please send a copy of:", [DOCUMENTS[name] for name in documents])
        + bullet_list("I'd also like to check:", questions)
        + sign_off
    )


def explain_claim(rebuild_cost, sum_insured, claim, threshold):
    """Say in one sentence who pays what on a claim."""
    paid = payout_after_average(rebuild_cost, sum_insured, claim, threshold)
    gap = shortfall(rebuild_cost, sum_insured, claim, threshold)
    return f"the policy would pay £{paid:,.0f} and the client would pay £{gap:,.0f}."


def explain_fix(rebuild_cost, extra):
    """Say roughly what insuring the full rebuild cost would add to the premium."""
    if not extra:
        return ""
    return (
        f"Raising the sum insured to £{rebuild_cost:,} could cost about £{extra:,.0f} more a "
        "year. This is an estimate, not a quote."
    )


def long_date(day):
    """Format a date such as 15 December 2026."""
    return f"{day.day} {day:%B %Y}" if day else "not recorded"


def draft_record(client_name, gap, advice):
    """Write a record of what was found, what was explained and what the client decided."""
    figures = (gap["rebuild_cost"], gap["sum_insured"])
    rating, reason = gap_rating(*figures, gap["threshold"])
    claim_result = explain_claim(*figures, gap["claim"], gap["threshold"])
    total_loss_result = explain_claim(*figures, gap["rebuild_cost"], gap["threshold"])
    fix = explain_fix(gap["rebuild_cost"], gap["extra_premium"])
    cost_of_fixing = f"\n{fix}" if fix else ""

    return f"""ADVICE RECORD

Client: {client_name}
Reviewed by: {advice["reviewer"] or "not recorded"}

FIGURES USED
Rebuild cost: £{gap["rebuild_cost"]:,} ({SOURCES[gap["rebuild_status"]]})
Sum insured: £{gap["sum_insured"]:,}
Average applies: {gap["rule"].lower()}

WHAT WAS FOUND
{rating}. {reason}

WHAT IT MEANS
On a £{gap["claim"]:,} claim, {claim_result}
On a total loss, {total_loss_result}{cost_of_fixing}

WHAT HAPPENED
Client told: {long_date(advice["told_on"])}
How: {advice["told_by"] or "not recorded"}
Client's decision: {advice["decision"] or "not recorded"}
Reason and options discussed: {advice["reason"] or "not recorded"}
Follow up on: {long_date(advice["follow_up"])}

Demo record using made-up data. It does not replace a firm's own records.
"""


def describe_figure(renewal, item):
    """Write one line of the insurer summary, comparing a figure with last year."""
    value, old = renewal.figures[item], renewal.client["last_year"][item]
    if value is None:
        return f"{ITEMS[item]}: not known yet (last year {show_value(item, old)})"

    change = percent_change(old, value)
    if change:
        compared = f"{'up' if change > 0 else 'down'} {abs(change)}% from {show_value(item, old)}"
    else:
        compared = "about the same as last year"
    to_confirm = " (to confirm)" if needs_confirming(renewal.readings[item], value) else ""
    return f"{ITEMS[item]}: {show_value(item, value)}, {compared}{to_confirm}"


def describe_cover(rebuild_cost, sum_insured, decision):
    """Say what buildings cover to ask for. Returns the text, and whether it is settled."""
    undecided = f"To be decided. Currently £{sum_insured:,}"
    if not rebuild_cost:
        return f"{undecided}. The rebuild cost isn't known yet.", False
    if sum_insured >= rebuild_cost:
        return f"£{sum_insured:,}, which covers the full rebuild cost.", True
    if decision == INCREASE:
        return f"£{rebuild_cost:,}, the full rebuild cost. Currently £{sum_insured:,}.", True

    share = show_percent(cover_ratio(rebuild_cost, sum_insured))
    if decision == KEEP:
        cover = f"£{sum_insured:,}, which is {share} of the rebuild cost."
        return f"{cover} The client has chosen not to increase it.", True
    return f"{undecided}, which is {share} of the rebuild cost.", False


def draft_summary(renewal, renews, decision, notes):
    """Write a one-page summary of the client for insurers.

    Anything missing or unconfirmed is listed, so a guess never looks like a fact.
    """
    client, figures, claims = renewal.client, renewal.figures, renewal.figures["claims"]
    to_confirm = [point.removesuffix(" (to confirm)") for point in find_outstanding(renewal)]

    reasons = "No big changes since last year."
    if list_big_changes(client["last_year"], figures):
        reasons = notes["changes"] or "Not explained yet."
        if not notes["changes"]:
            to_confirm.append("why the figures have changed")
    elif None in [figures[item] for item in client["last_year"]]:
        reasons = "Not known yet, as some figures are missing."

    claims_text = "Not confirmed yet." if claims is None else "None reported."
    if claims:
        claims_text = f"{claims} reported. {notes['claims'] or 'Details not given yet.'}"
        if not notes["claims"]:
            to_confirm.append("details of the claims")

    cover, settled = describe_cover(figures["rebuild_cost"], renewal.sum_insured, decision)
    if not settled:
        to_confirm.append("buildings sum insured")

    status = "Ready for the broker's final check"
    if to_confirm:
        word = "point" if len(to_confirm) == 1 else "points"
        status = f"DRAFT, with {len(to_confirm)} {word} still to confirm"
    key_figures = "\n".join(describe_figure(renewal, item) for item in client["last_year"])
    still_to_confirm = "\n".join(f"- {point}" for point in to_confirm) or "Nothing outstanding."

    return f"""SUMMARY FOR INSURERS
Status: {status}

Client: {renewal.name} (made up)
Business: {client["business"]}
Renewal date: {long_date(renews)}

KEY FIGURES
{key_figures}

REASONS FOR ANY BIG CHANGES
{reasons}

CLAIMS SINCE LAST RENEWAL
{claims_text}

BUILDINGS COVER WANTED
{cover}

STILL TO CONFIRM
{still_to_confirm}

The client should check this before it goes to insurers.
Demo summary using made-up data.
"""
