"""Tests for the insurance maths. Run everything with: python -m pytest"""

import pytest

from calculations import (
    average_applies,
    cover_ratio,
    extra_premium,
    gap_rating,
    payout_after_average,
    shortfall,
    show_percent,
)


def test_underinsured_claim_is_cut():
    # £750k / £1m = 75%, so a £200k claim pays £150k.
    assert payout_after_average(1_000_000, 750_000, 200_000) == pytest.approx(150_000)
    assert shortfall(1_000_000, 750_000, 200_000) == pytest.approx(50_000)


def test_fully_insured_claim_is_paid_in_full():
    assert payout_after_average(1_000_000, 1_000_000, 200_000) == 200_000


def test_overinsurance_does_not_pay_more_than_the_loss():
    assert cover_ratio(1_000_000, 1_500_000) == 1
    assert payout_after_average(1_000_000, 1_500_000, 200_000) == 200_000


def test_no_insurance_pays_nothing():
    assert payout_after_average(1_000_000, 0, 200_000) == 0


def test_same_claim_under_two_policy_wordings():
    # 90% insured. Ordinary average cuts the claim, but an 85% threshold does not.
    assert payout_after_average(1_000_000, 900_000, 300_000) == pytest.approx(270_000)
    assert payout_after_average(1_000_000, 900_000, 300_000, threshold=85) == 300_000


def test_below_the_threshold_the_cut_is_based_on_the_full_rebuild_cost():
    # 60% insured with a 75% threshold pays 60%, not 60/75.
    assert payout_after_average(1_000_000, 600_000, 100_000, threshold=75) == pytest.approx(60_000)


@pytest.mark.parametrize("threshold", [100, 85, 75])
def test_a_total_loss_never_pays_more_than_the_sum_insured(threshold):
    for sum_insured in (0, 600_000, 800_000, 900_000):
        paid = payout_after_average(1_000_000, sum_insured, 1_000_000, threshold)
        assert paid == pytest.approx(sum_insured)


@pytest.mark.parametrize(
    "sum_insured, threshold, expected",
    [
        (999_999, 100, True),
        (1_000_000, 100, False),
        (849_999, 85, True),
        (850_000, 85, False),
        (749_999, 75, True),
        (750_000, 75, False),
    ],
)
def test_average_starts_just_below_the_threshold(sum_insured, threshold, expected):
    assert average_applies(1_000_000, sum_insured, threshold) is expected


@pytest.mark.parametrize(
    "sum_insured, threshold, expected",
    [
        (1_000_000, 100, "Green"),
        (900_000, 100, "Red"),
        (900_000, 85, "Amber"),
        (840_000, 85, "Red"),
    ],
)
def test_ratings(sum_insured, threshold, expected):
    assert gap_rating(1_000_000, sum_insured, threshold)[0] == expected


@pytest.mark.parametrize(
    "rebuild_cost, sum_insured, claim",
    [(0, 100, 0), (100, -1, 50), (100, 100, -1), (100, 100, 101)],
)
def test_bad_inputs_are_rejected(rebuild_cost, sum_insured, claim):
    with pytest.raises(ValueError):
        payout_after_average(rebuild_cost, sum_insured, claim)


def test_extra_premium_rises_with_the_sum_insured():
    # £3,000 covers £750k, so £1m would cost a third more: £4,000.
    assert extra_premium(3_000, 750_000, 1_000_000) == pytest.approx(1_000)


def test_no_extra_premium_when_fully_insured():
    assert extra_premium(3_000, 1_000_000, 1_000_000) == 0
    assert extra_premium(3_000, 1_200_000, 1_000_000) == 0


def test_extra_premium_needs_a_current_premium_and_cover():
    assert extra_premium(3_000, 0, 1_000_000) is None
    assert extra_premium(0, 750_000, 1_000_000) is None


def test_percentages_are_easy_to_read():
    assert show_percent(0.75) == "75%"
    assert show_percent(0.6818) == "68.2%"
