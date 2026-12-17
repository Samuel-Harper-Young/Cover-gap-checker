"""Tests for the AI reader. They use pretend AI answers, so they cost nothing to run."""

import json

import pytest
import requests

import ai_reader
from ai_reader import AIError, ask_ai, check_answers
from reply_reader import ITEMS, read_reply

LAST_YEAR = {"staff": 8}
MISSING = {"value": None, "kind": "missing", "quote": ""}


def check(email, item, value, kind, quote):
    """Return the figure and status after checking one pretend AI answer."""
    answers = {name: MISSING for name in ITEMS}
    answers[item] = {"value": value, "kind": kind, "quote": quote}
    reading = check_answers(answers, email, read_reply(email, LAST_YEAR), LAST_YEAR)[item]
    return reading.value, reading.status


@pytest.mark.parametrize(
    "email, item, value, kind",
    [
        ("We did about a million last year.", "turnover", 1_000_000, "approximate"),
        ("We took half a million last year.", "turnover", 500_000, "total"),
        ("Last year turnover was £1m, this year it's £1.4m.", "turnover", 1_400_000, "total"),
        ("There are nine of us now.", "staff", 9, "total"),
        ("Nobody's had to claim, thankfully.", "claims", 0, "total"),
    ],
)
def test_ai_can_add_figures_the_rules_miss(email, item, value, kind):
    assert check(email, item, value, kind, email) == (value, "Read by AI")


def test_leavers_are_taken_off_last_year():
    email = "Two of our staff have left."
    assert check(email, "staff", 2, "decrease", email) == (6, "Read by AI")


def test_agreement_keeps_the_rules_reading():
    email = "Turnover was £1.4m."
    assert check(email, "turnover", 1_400_000, "total", email) == (1_400_000, "Found")
    email = "We've taken on two more staff."
    assert check(email, "staff", 2, "increase", email) == (10, "Worked out")


@pytest.mark.parametrize(
    "email, item, value, kind, quote",
    [
        # An invented quote
        ("Business is good.", "turnover", 1_400_000, "total", "Turnover was £1.4m."),
        # A real quote that doesn't contain the figure
        ("Business is good.", "turnover", 1_400_000, "total", "Business is good."),
        # A calculated figure
        ("Payroll is £20k a month.", "payroll", 240_000, "total", "Payroll is £20k a month."),
        # "A million and a half" is not a million
        ("We did a million and a half.", "turnover", 1_000_000, "total", "a million and a half"),
        # The AI and the rules disagree
        ("Turnover was £1.4m. The van cost £20k.", "turnover", 20_000, "total", "The van cost £20k."),
        # The rules found a figure but the AI wasn't sure
        ("Turnover was £1.4m.", "turnover", None, "unclear", "Turnover was £1.4m."),
        # "No claims" with an incident in the email
        ("No claims. We had a small leak.", "claims", 0, "total", "No claims."),
    ],
)
def test_anything_that_fails_a_check_is_not_used(email, item, value, kind, quote):
    assert check(email, item, value, kind, quote) == (None, "Unclear")


class PretendResponse:
    def __init__(self, status_code, data=None):
        self.status_code, self.data = status_code, data

    def json(self):
        return self.data


def test_the_answer_is_read_from_the_response(monkeypatch):
    sent = {}
    text = json.dumps({item: MISSING for item in ITEMS})
    data = {"output": [
        {"type": "reasoning", "summary": []},
        {"type": "message", "content": [{"type": "output_text", "text": text}]},
    ]}

    def pretend_post(url, **details):
        sent.update(details)
        return PretendResponse(200, data)

    monkeypatch.setattr(ai_reader.requests, "post", pretend_post)
    assert ask_ai("Hello", "key")["staff"] == MISSING
    assert sent["json"]["input"] == "Hello"
    assert sent["json"]["store"] is False


@pytest.mark.parametrize(
    "status, data, message",
    [
        (401, None, "API key"),
        (429, None, "credit"),
        (500, None, "code 500"),
        (200, {"output": []}, "couldn't be read"),
    ],
)
def test_problems_are_explained(monkeypatch, status, data, message):
    monkeypatch.setattr(ai_reader.requests, "post", lambda *a, **k: PretendResponse(status, data))
    with pytest.raises(AIError, match=message):
        ask_ai("Hello", "key")


def test_no_connection_is_explained(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(ai_reader.requests, "post", fail)
    with pytest.raises(AIError, match="reach the AI"):
        ask_ai("Hello", "key")
