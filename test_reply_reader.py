"""Tests for reading client emails. The main rule: if in doubt, say so and never guess."""

import random

import pytest

from reply_reader import read_reply

LAST_YEAR = {"staff": 8}


def read(text, item):
    """Return the figure and status read for one item."""
    reading = read_reply(text, LAST_YEAR)[item]
    return reading.value, reading.status


@pytest.mark.parametrize(
    "text, item, expected",
    [
        ("It would cost £1.1 million to rebuild.", "rebuild_cost", (1_100_000, "Found")),
        ("Rebuild cost: £750,000.00", "rebuild_cost", (750_000, "Found")),
        ("Turnover is up to £1.4m.", "turnover", (1_400_000, "Found")),
        ("Our wage bill is £265k.", "payroll", (265_000, "Found")),
        ("There are now 10 staff.", "staff", (10, "Found")),
        ("We have 5 zero-hours staff.", "staff", (5, "Found")),
        ("We made 2 claims totalling £5,600.", "claims", (2, "Found")),
        ("No claims in the last five years.", "claims", (0, "Found")),
        ("We haven’t had any claims.", "claims", (0, "Found")),
    ],
)
def test_clear_figures_are_found(text, item, expected):
    assert read(text, item) == expected


def test_two_items_in_one_sentence_are_matched_in_order():
    text = "Turnover was £1.05m and payroll came to £270,000."
    assert read(text, "turnover") == (1_050_000, "Found")
    assert read(text, "payroll") == (270_000, "Found")


@pytest.mark.parametrize(
    "text",
    [
        "Rebuild is about £1m.",
        "Rebuild is approx. £1m.",
        "Rebuild is ~£1m.",
        "Rebuild is £1m I think.",
    ],
)
def test_rough_figures_are_marked_approximate(text):
    assert read(text, "rebuild_cost") == (1_000_000, "Approximate")


@pytest.mark.parametrize(
    "text", ["We've taken on two more staff.", "We hired 2 staff.", "We have two new staff."]
)
def test_new_starters_are_added_to_last_year(text):
    assert read(text, "staff") == (10, "Worked out")


@pytest.mark.parametrize(
    "text, item",
    [
        ("The rebuild cost is between £900k and £1m.", "rebuild_cost"),  # a range
        ("Last year turnover was £1m, this year it's £1.4m.", "turnover"),  # two years
        ("Turnover's up £400k.", "turnover"),  # a change, not a total
        ("Payroll is £20k a month.", "payroll"),  # not a yearly figure
        ("The rebuild cost is £1m but that's from 2019.", "rebuild_cost"),  # out of date
        ("The rebuild cost is £1m plus VAT.", "rebuild_cost"),  # incomplete
        ("The rebuild cost is £750.000", "rebuild_cost"),  # £750 or £750,000?
        ("The rebuild cost is £1 400 000", "rebuild_cost"),  # not £1
        ("Turnover is £1,4m", "turnover"),  # £1.4m or £14m?
        ("Turnover is £1,025m", "turnover"),  # not a billion
        ("The rebuild cost is €1m.", "rebuild_cost"),  # not pounds
        ("We have 8 full-time and 3 part-time staff.", "staff"),  # two numbers
        ("Two of our staff have left.", "staff"),  # leavers
        ("We're down two staff.", "staff"),  # a change, not a total
        ("No changes to staff.", "staff"),  # no number given
        ("No claims, apart from the leak in March.", "claims"),  # an exception
        ("No claims. There was a small fire in the kitchen.", "claims"),  # an incident
        ("The café was broken into in May.", "claims"),  # an incident
    ],
)
def test_anything_doubtful_is_unclear(text, item):
    assert read(text, item) == (None, "Unclear")


def test_two_different_figures_are_unclear():
    assert read("Turnover is £1.4m. Turnover was £1.5m.", "turnover") == (None, "Unclear")


def test_items_the_client_did_not_mention_are_missing():
    for reading in read_reply("Thanks, speak soon!", LAST_YEAR).values():
        assert (reading.value, reading.status) == (None, "Missing")


def test_the_clients_own_words_are_kept():
    reading = read_reply("Hi. Turnover's £1.4m now. Thanks!", LAST_YEAR)["turnover"]
    assert reading.words == "Turnover's £1.4m now."


def test_a_list_style_reply():
    readings = read_reply(
        "Turnover: £1.1m\nPayroll: £280k\nStaff: 9\nClaims: none\nRebuild: £900,000", LAST_YEAR
    )
    values = {item: reading.value for item, reading in readings.items()}
    assert values == {
        "rebuild_cost": 900_000,
        "turnover": 1_100_000,
        "payroll": 280_000,
        "staff": 9,
        "claims": 0,
    }


def test_random_figures_are_never_misread():
    # However a figure is written, the reader must get it right or ask. Never a wrong number.
    random.seed(1)
    for _ in range(3_000):
        figure = random.randint(100, 5_000) * 1_000
        in_millions = f"{figure / 1_000_000:g}"
        written = random.choice(
            [
                f"£{figure:,}",
                f"£{figure}",
                f"£{figure // 1_000}k",
                f"£{in_millions}m",
                f"£{in_millions} million",
                f"£{figure:,}".replace(",", "."),
                f"£{figure:,}".replace(",", " "),
                f"£{in_millions}m".replace(".", ","),
            ]
        )
        value, status = read(f"Turnover was {written} this year.", "turnover")
        assert value == figure or status == "Unclear", written
