"""The screen for the cover gap checker. Run with: streamlit run app.py"""

import hmac
import re
from datetime import date, timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from ai_reader import AIError, ask_ai, check_answers
from calculations import (
    cover_ratio, extra_premium, gap_rating, payout_after_average, shortfall, show_percent
)
from checks import DOCUMENTS, find_questions, list_big_changes, missing_documents
from documents import (
    INCREASE, KEEP, draft_follow_up, draft_record, draft_summary, explain_claim, long_date,
    show_value,
)
from reply_reader import ITEMS, read_reply
from sample_data import CLIENTS
from tracker import Renewal, choose_priority, find_outstanding, rank_renewals, start_renewal

# When a policy applies average: the share of the rebuild cost that must be insured.
AVERAGE_RULES = {
    "Any underinsurance": 100,
    "Only if less than 85% is insured": 85,
    "Only if less than 75% is insured": 75,
}
DECISIONS = [
    INCREASE,
    "Get a valuation first",
    KEEP,
    "Still deciding",
    "No change needed",
]
STATUS_COLOURS = {
    "Found": "green",
    "Approximate": "orange",
    "Worked out": "orange",
    "Read by AI": "violet",
    "Unclear": "red",
    "Missing": "red",
    "Entered by broker": "blue",
}
PRIORITY_COLOURS = {
    "Chase now": "red",
    "Chase soon": "orange",
    "On track": "blue",
    "All received": "green",
}


def plain(text):
    """Stop symbols in the client's email being treated as formatting."""
    return re.sub(r"([\\`*_\[\]()#~$<>|:])", r"\\\1", text)


def show_why():
    """Show the 'Why I built this' section of the README, so there is one place to edit."""
    readme = Path(__file__).with_name("README.md")
    if not readme.exists():
        return
    text = readme.read_text(encoding="utf-8")
    after_heading = text.partition("## Why I built this")[2]
    section = after_heading.partition("\n## ")[0].strip()
    if section:
        with st.expander("Why I built this"):
            st.markdown(section)


def choose_client():
    """Let the user pick a client, and return their name, details and renewal date."""
    name = st.selectbox("Client", list(CLIENTS))
    client = CLIENTS[name]
    renews = date.today() + timedelta(days=client["renews_in"])
    st.caption(f"{client['business']}. Renews on {long_date(renews)}.")
    return name, client, renews


def show_reply(name, client):
    """Show the client's email, which can be edited, and return its text."""
    st.subheader("1. Read the client's reply")
    return st.text_area(
        "Client's email (edit it, then tap outside the box)",
        value=client["reply"],
        height=190,
        max_chars=3000,
        placeholder="No reply yet. You can paste a made-up one here.",
        key=f"reply-{name}",
        help="Use made-up emails only. Never paste real client details.",
    )


def get_secret(name):
    """Return a private setting, or nothing if it has not been set."""
    try:
        return st.secrets.get(name, "")
    except FileNotFoundError:
        return ""


def show_ai_button(reply):
    """Let the owner read the email with AI. Returns the AI's answers, or None.

    The password stops visitors spending the owner's credit. Answers are kept for
    this visit, so reading the same email twice only costs once.
    """
    api_key, password = get_secret("OPENAI_API_KEY"), get_secret("AI_PASSWORD")
    saved = st.session_state.setdefault("ai_answers", {})
    if not (api_key and password):
        return None

    with st.expander("Read it with AI (password needed)"):
        st.write("This sends the email to OpenAI. Use made-up emails only.")
        typed = st.text_input("Password", type="password")
        if st.button("Read with AI") and reply not in saved:
            if not hmac.compare_digest(typed.encode(), password.encode()):
                st.error("That password isn't right.")
            elif not reply.strip():
                st.error("There's no email to read.")
            else:
                try:
                    with st.spinner("Reading the email..."):
                        saved[reply] = ask_ai(reply, api_key)
                except AIError as error:
                    st.error(str(error))
    return saved.get(reply)


def show_figures(name, last_year, readings, email_key):
    """Show each figure in a box the broker can correct, beside the client's words."""
    st.write("Check each figure against the client's words. Type over anything that's wrong.")
    figures = {}
    for item, label in ITEMS.items():
        reading = readings[item]
        is_money = item not in ("staff", "claims")
        box, notes = st.columns([2, 3])
        # The key changes with the client, the email and the AI, which resets the boxes.
        figures[item] = box.number_input(
            f"{label} (£)" if is_money else label,
            min_value=0,
            value=reading.value,
            step=10_000 if is_money else 1,
            placeholder="Not given",
            key=f"{item}-{name}-{email_key}",
        )

        value = figures[item]
        status = reading.status if value == reading.value else "Entered by broker"
        details = [f":{STATUS_COLOURS[status]}[**{status}**]"]
        if value is not None:
            details.append(f"**{show_value(item, value)}**")
        if item in last_year:
            details.append(f"last year {show_value(item, last_year[item])}")
        notes.markdown(" · ".join(details))
        if reading.words:
            notes.caption(f"“{plain(reading.words)}”")
    return figures


def show_documents(name, client):
    """Let the broker tick the documents the client has sent, and return those."""
    st.write("**Documents received**")
    return [
        document for document in DOCUMENTS
        if st.checkbox(document, value=document in client["documents"], key=f"{document}-{name}")
    ]


def draw_chart(rebuild_cost, sum_insured, claim, threshold):
    """Draw a bar for each loss, split into what the policy pays and what the client pays."""
    rows = []
    for name, loss in {"Example claim": claim, "Total loss": rebuild_cost}.items():
        policy = payout_after_average(rebuild_cost, sum_insured, loss, threshold)
        client = shortfall(rebuild_cost, sum_insured, loss, threshold)
        rows.append({"Loss": name, "Paid by": "Policy", "Pounds": policy})
        rows.append({"Loss": name, "Paid by": "Client", "Pounds": client})

    # Show axis labels as £200k or £1m.
    axis = alt.Axis(labelExpr="'£' + lower(format(datum.value, '~s'))", tickCount=5, tickMinStep=1)
    colours = alt.Scale(domain=["Policy", "Client"], range=["#257de0", "#e76624"])
    return (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(height=26)
        .encode(
            x=alt.X("Pounds:Q", title=None, axis=axis),
            y=alt.Y("Loss:N", title=None, sort=None),
            color=alt.Color("Paid by:N", scale=colours, legend=alt.Legend(orient="bottom")),
            order=alt.Order("Paid by:N", sort="descending"),
            tooltip=["Loss", "Paid by", alt.Tooltip("Pounds:Q", format=",.0f")],
        )
        .properties(height=190)
    )


def show_cost_of_fixing(name, client, rebuild_cost, sum_insured, claim, threshold):
    """Compare the extra premium with what the client risks, and return the extra premium."""
    if sum_insured >= rebuild_cost:
        return 0
    st.write("**What would it cost to fix?**")
    premium = st.number_input(
        "Current buildings premium (£ a year)",
        min_value=0, value=client["premium"], step=100, key=f"premium-{name}",
    )
    extra = extra_premium(premium, sum_insured, rebuild_cost)
    if extra is None:
        st.info("Enter the current premium and sum insured to estimate this.")
        return None

    on_claim = shortfall(rebuild_cost, sum_insured, claim, threshold)
    on_total_loss = shortfall(rebuild_cost, sum_insured, rebuild_cost, threshold)
    left, right = st.columns(2)
    with left.container(border=True):
        st.markdown(f"**Raise cover to £{rebuild_cost:,}**")
        st.markdown(
            f"About **£{extra:,.0f}** more a year, so about **£{premium + extra:,.0f}** in total"
        )
    with right.container(border=True):
        st.markdown("**Leave it as it is**")
        st.markdown(
            f"Client pays **£{on_claim:,.0f}** on this claim, "
            f"or **£{on_total_loss:,.0f}** on a total loss"
        )
    st.caption(
        "This assumes the premium rises in line with the sum insured. "
        "An insurer's quote could be different."
    )
    return extra


def show_gap_check(name, client, rebuild_cost, rebuild_status):
    """Show what underinsurance would cost.

    Returns the sum insured, and the figures used (or None if there is no rebuild cost).
    """
    st.subheader("2. Check for underinsurance")
    left, right = st.columns(2)
    sum_insured = left.number_input(
        "Sum insured (£)",
        min_value=0, value=client["sum_insured"], step=10_000, key=f"insured-{name}",
    )
    rule = right.selectbox(
        "When does this policy apply average?", list(AVERAGE_RULES), key=f"rule-{name}"
    )
    threshold = AVERAGE_RULES[rule]

    if not rebuild_cost:
        st.info("There's no clear rebuild cost yet. Ask the client, then type it in step 1.")
        return sum_insured, None

    claim = st.number_input(
        "Example claim (£)",
        min_value=0,
        max_value=rebuild_cost,
        value=min(200_000, rebuild_cost),
        step=10_000,
        key=f"claim-{name}-{rebuild_cost}",
    )

    rating, reason = gap_rating(rebuild_cost, sum_insured, threshold)
    box = {"Green": st.success, "Amber": st.warning, "Red": st.error}[rating]
    box(f"**{rating}.** {reason}")

    paid = payout_after_average(rebuild_cost, sum_insured, claim, threshold)
    unpaid = shortfall(rebuild_cost, sum_insured, claim, threshold)
    first, second, third = st.columns(3)
    first.metric("Example claim", f"£{claim:,.0f}")
    second.metric("Policy pays", f"£{paid:,.0f}")
    third.metric("Client pays", f"£{unpaid:,.0f}")

    st.altair_chart(draw_chart(rebuild_cost, sum_insured, claim, threshold))
    total_loss = explain_claim(rebuild_cost, sum_insured, rebuild_cost, threshold)
    st.caption(f"On a total loss of £{rebuild_cost:,}, {total_loss} Figures are before any excess.")
    extra = show_cost_of_fixing(name, client, rebuild_cost, sum_insured, claim, threshold)

    return sum_insured, {
        "rebuild_cost": rebuild_cost,
        "rebuild_status": rebuild_status,
        "sum_insured": sum_insured,
        "claim": claim,
        "threshold": threshold,
        "rule": rule,
        "extra_premium": extra,
    }


def show_follow_up(renewal, renews):
    """Show a draft email asking for whatever is still needed."""
    st.subheader("3. Ask for what's missing")
    st.write("Check the draft, then copy it into your own email. This app can't send anything.")
    client, figures = renewal.client, renewal.figures
    email = draft_follow_up(
        client["contact"],
        renewal.readings,
        figures,
        questions=find_questions(client["last_year"], figures, renewal.sum_insured),
        documents=missing_documents(renewal.received),
        renews=None if renewal.replied else renews,
    )
    st.code(email, language=None, wrap_lines=True)


def show_advice_record(name, gap):
    """Let the broker record what the client was told, and return the client's decision."""
    st.subheader("4. Record the advice")
    if gap is None:
        st.info("Finish step 2 first. There's no result to record yet.")
        return None

    # Two rows of two, so the boxes stay in a sensible order on a phone.
    top_left, top_right = st.columns(2)
    low_left, low_right = st.columns(2)
    advice = {
        "told_on": top_left.date_input(
            "Client told on", value=None, format="DD/MM/YYYY", key=f"told-on-{name}"
        ),
        "told_by": top_right.selectbox(
            "How", ["Email", "Phone", "Meeting"],
            index=None, placeholder="Choose one", key=f"told-by-{name}",
        ),
        "decision": low_left.selectbox(
            "Client's decision", DECISIONS,
            index=None, placeholder="Choose one", key=f"decision-{name}",
        ),
        "follow_up": low_right.date_input(
            "Follow up on", value=None, format="DD/MM/YYYY", key=f"follow-up-{name}"
        ),
        "reason": st.text_input(
            "Reason and options discussed", max_chars=500, key=f"reason-{name}"
        ).strip(),
        # The key includes the figures, so changing any of them clears the name.
        "reviewer": st.text_input(
            "Reviewed by",
            max_chars=100,
            key=f"reviewer-{name}-{hash(tuple(gap.values()))}",
            help="This clears if a figure changes, so nobody signs off old numbers.",
        ).strip(),
    }

    needed = {
        "told_on": "the date the client was told",
        "told_by": "how they were told",
        "decision": "the client's decision",
        "reviewer": "the reviewer's name",
    }
    blanks = [text for field, text in needed.items() if not advice[field]]
    if blanks:
        st.caption(f"Still needed before you can download it: {', '.join(blanks)}.")

    record = draft_record(f"{name} (made up)", gap, advice)
    st.code(record, language=None, wrap_lines=True)
    st.download_button(
        "Download record",
        data=record,
        file_name="advice-record.txt",
        mime="text/plain",
        disabled=bool(blanks),
    )
    return advice["decision"]


def show_summary(renewal, renews, decision):
    """Show a draft summary of the client for insurers."""
    st.subheader("5. Present it to insurers")
    st.write(
        "By law, a business must give insurers a fair presentation of its risk. "
        "This draft lists what's still unconfirmed, so a guess never looks like a fact."
    )
    notes = {"changes": "", "claims": ""}
    changes = list_big_changes(renewal.client["last_year"], renewal.figures)
    if changes:
        notes["changes"] = st.text_area(
            "Why have the figures changed?",
            height=90, max_chars=500, key=f"why-{renewal.name}",
        ).strip()
        st.caption(" ".join(changes))
    if renewal.figures["claims"]:
        notes["claims"] = st.text_area(
            "What were the claims, and what's been done to stop them happening again?",
            height=90, max_chars=500, key=f"claims-note-{renewal.name}",
        ).strip()

    summary = draft_summary(renewal, renews, decision, notes)
    st.code(summary, language=None, wrap_lines=True)
    st.download_button(
        "Download summary", data=summary, file_name="insurer-summary.txt", mime="text/plain"
    )


def work_on_renewal():
    """Run the five steps for one client, and return where their renewal has got to."""
    name, client, renews = choose_client()
    last_year = client["last_year"]

    reply = show_reply(name, client)
    readings = read_reply(reply, last_year)
    answers = show_ai_button(reply)
    if answers:
        readings = check_answers(answers, reply, readings, last_year)
        st.success("Read with AI, then checked against the email and the rules.")
    figures = show_figures(name, last_year, readings, email_key=hash((reply, bool(answers))))
    received = show_documents(name, client)

    rebuild = readings["rebuild_cost"]
    changed = figures["rebuild_cost"] != rebuild.value
    rebuild_status = "Entered by broker" if changed else rebuild.status
    sum_insured, gap = show_gap_check(name, client, figures["rebuild_cost"], rebuild_status)

    renewal = Renewal(
        name=name,
        client=client,
        replied=bool(reply.strip()),
        readings=readings,
        figures=figures,
        received=received,
        sum_insured=sum_insured,
    )
    show_follow_up(renewal, renews)
    decision = show_advice_record(name, gap)
    show_summary(renewal, renews, decision)
    return renewal


def show_tracker(current):
    """List every client's renewal, using the latest changes for the one being worked on."""
    renewals = rank_renewals(
        current if name == current.name else start_renewal(name, client)
        for name, client in CLIENTS.items()
    )
    priorities = [choose_priority(renewal) for renewal in renewals]
    st.write(
        f"**{priorities.count('Chase now')}** to chase now, "
        f"**{priorities.count('Chase soon')}** to chase soon and "
        f"**{priorities.count('All received')}** with everything received."
    )

    for renewal, priority in zip(renewals, priorities):
        days = renewal.client["renews_in"]
        rebuild_cost = renewal.figures["rebuild_cost"]
        with st.container(border=True):
            st.markdown(f"**{renewal.name}** · :{PRIORITY_COLOURS[priority]}[**{priority}**]")
            renews = long_date(date.today() + timedelta(days=days))
            st.markdown(f"Renews on {renews}, in {days} days")
            if not renewal.replied:
                st.markdown("Still needed: everything, as there's no reply yet")
            elif find_outstanding(renewal):
                st.markdown(f"Still needed: {', '.join(find_outstanding(renewal))}")
            if rebuild_cost and rebuild_cost > renewal.sum_insured:
                share = show_percent(cover_ratio(rebuild_cost, renewal.sum_insured))
                st.markdown(f":orange[Only insured for {share} of the rebuild cost]")
    st.caption(
        f"{current.name} includes your changes from the other tab. They reset if you switch "
        "client, because this demo doesn't save anything."
    )


def main():
    """Run the page from top to bottom."""
    st.set_page_config(page_title="Cover gap checker")
    st.title("Cover gap checker")
    st.write(
        "A £200,000 claim on a building insured for £750,000 can still be cut. This demo takes "
        "a renewal from the client's email to a summary for insurers, and shows what "
        "underinsurance could cost along the way."
    )
    show_why()

    one_renewal, all_renewals = st.tabs(["One renewal", "All renewals"])
    with one_renewal:
        renewal = work_on_renewal()
    with all_renewals:
        show_tracker(renewal)
    st.caption("All clients are made up. Not insurance advice. This app doesn't save what you type.")


if __name__ == "__main__":
    main()
