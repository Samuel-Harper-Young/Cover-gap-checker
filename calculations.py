"""Insurance maths for the cover gap checker.

Nothing in this file knows about Streamlit, so every rule can be tested alone.
"""


def check_inputs(rebuild_cost, sum_insured, claim):
    """Reject figures that would make the calculation meaningless."""
    if rebuild_cost <= 0:
        raise ValueError("Rebuild cost must be more than £0.")
    if sum_insured < 0 or claim < 0:
        raise ValueError("Sum insured and claim cannot be negative.")
    if claim > rebuild_cost:
        raise ValueError("The claim cannot be more than the full rebuild cost.")


def cover_ratio(rebuild_cost, sum_insured):
    """Return the share of the rebuild cost that is insured, capped at 1 (100%)."""
    return min(sum_insured / rebuild_cost, 1)


def show_percent(share):
    """Format a share such as 0.75 as 75%, or 0.682 as 68.2%."""
    return f"{share:.1%}".replace(".0%", "%")


def average_applies(rebuild_cost, sum_insured, threshold=100):
    """Say whether the policy would cut claims because of underinsurance.

    The threshold is a percentage. At 100, any shortfall counts (ordinary average).
    At 75, average only applies if less than 75% of the rebuild cost is insured.
    """
    return sum_insured * 100 < rebuild_cost * threshold


def payout_after_average(rebuild_cost, sum_insured, claim, threshold=100):
    """Return what the policy pays on a claim, before any excess."""
    check_inputs(rebuild_cost, sum_insured, claim)
    if average_applies(rebuild_cost, sum_insured, threshold):
        return claim * cover_ratio(rebuild_cost, sum_insured)
    return min(claim, sum_insured)


def shortfall(rebuild_cost, sum_insured, claim, threshold=100):
    """Return the part of the loss the client pays."""
    return claim - payout_after_average(rebuild_cost, sum_insured, claim, threshold)


def gap_rating(rebuild_cost, sum_insured, threshold=100):
    """Return a rating and the reason for it.

    Green: fully insured. Amber: underinsured, but average does not apply.
    Red: average applies, so every claim would be cut.
    """
    if sum_insured >= rebuild_cost:
        return "Green", "The sum insured covers the full rebuild cost."

    share = show_percent(cover_ratio(rebuild_cost, sum_insured))
    gap = f"£{rebuild_cost - sum_insured:,.0f}"
    reason = f"The building is insured for {share} of its rebuild cost, which is {gap} too low. "
    if average_applies(rebuild_cost, sum_insured, threshold):
        return "Red", reason + "Average applies, so every claim would be cut."
    return "Amber", reason + "Average does not apply, but a total loss would not be paid in full."


def extra_premium(premium, sum_insured, rebuild_cost):
    """Estimate the extra yearly premium for insuring the full rebuild cost.

    This assumes the premium rises in line with the sum insured. A real quote could differ.
    Returns None if there is no current premium or cover to base the estimate on.
    """
    if rebuild_cost <= sum_insured:
        return 0
    if not (premium and sum_insured):
        return None
    return premium * (rebuild_cost - sum_insured) / sum_insured
