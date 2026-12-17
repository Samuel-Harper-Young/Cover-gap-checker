"""Read a client's renewal reply using simple rules.

The rules never guess. If a figure is missing, or could mean two things,
the reader says so and leaves it to the broker.
"""

import re
from dataclasses import dataclass

ITEMS = {
    "rebuild_cost": "Rebuild cost",
    "turnover": "Annual turnover",
    "payroll": "Annual payroll",
    "staff": "Number of staff",
    "claims": "Claims since last renewal",
}

# Words that show which item a sentence is about.
MONEY_ITEMS = {
    "rebuild_cost": r"rebuild\w*|rebuilt|reinstat\w*",
    "turnover": r"turnover|revenue|takings|sales",
    "payroll": r"payroll|wages?|wageroll|salar\w+",
}
COUNT_ITEMS = {
    "staff": r"staff|employees?|team of",
    "claims": r"claims?|incidents?",
}

MULTIPLIERS = {
    "k": 1_000, "thousand": 1_000, "grand": 1_000,
    "m": 1_000_000, "mn": 1_000_000, "mil": 1_000_000, "mill": 1_000_000,
    "million": 1_000_000, "bn": 1_000_000_000, "billion": 1_000_000_000,
}
SMALLEST_AMOUNT = 1_000  # A yearly figure below this is probably a typo.
NUMBER_WORDS = {
    "no": 0, "none": 0, "nil": 0, "zero": 0, "one": 1, "two": 2, "three": 3,
    "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12,
}


def pattern(text):
    """Build a search pattern that ignores capital letters and layout spaces."""
    return re.compile(text, re.IGNORECASE | re.VERBOSE)


# "no" only counts as zero in phrases such as "no claims" or "no new staff".
NUMBER = r"""(\d+|none|nil|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve
    |no(?=\s+(?:new\s+|recent\s+)?(?:staff|employees?|claims?|incidents?)\b))"""
ROUGHLY = r"""(?:(~|\b(?:about|around|roughly|approximately|approx|circa|c|nearly|almost
    |over|under)\b)\s*)?"""

AMOUNT = pattern(ROUGHLY + r"(£?)\s?(\d[\d,]*\.?\d*)\s?([a-z]*)")
COUNT = pattern(ROUGHLY + rf"\b{NUMBER}\b")

NEW_STAFF = pattern(rf"""
    \b(?:hired|recruited|taken\ on|took\ on|added)\s+{NUMBER}\b
    | \b{NUMBER}\s+(?:more|extra|additional|new)\b""")

# Wording that makes an exact-looking figure approximate.
HEDGES = pattern(r"""\b(?:i\ think|probably|maybe|perhaps|not\ sure|guess\w*|estimat\w*|or\ so
    |ish|ballpark|thereabouts|give\ or\ take|should\ be|expect\w*|forecast\w*|projected)\b""")

# Wording that changes what a figure means, so a person should read it.
WARNING_WORDS = pattern(rf"""
    \b(?:but|apart\ from|except|other\ than|although|though|however)\b   # No claims, but...
    | \b(?:left|leaving|lost|fewer|less)\b                               # Two staff have left
    | \b(?:plus|excl|exclud\w*|not\ including)\b                         # £1m plus VAT
    | \b(?:up|down|by|another|further|extra)\s+(?:about\s+)?£?{NUMBER}   # Up £400k
    | \d\w*(?:\s+(?:a|per|each|every)\s+|/)(?:day|week|month|quarter)\b  # £20k a month
    | \b(?:daily|weekly|monthly|quarterly)\b
    | [€$]""")

# Numbers that are not a count of staff or claims.
NOT_A_COUNT = pattern(rf"""
    £\s?[\d,.]+\s?(?:thousand|million)?\w*                     # £1.4m
    | \b[\d,.]+\s?(?:(?:k|m|thousand|million)\b|%)             # 900k or 40%
    | \b{NUMBER}\s+(?:years?|months?|weeks?|days?)\b           # five years
    | \b(?:19|20)\d\d\b                                        # 2026
    | \b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*
    | \b(?:one\ of|no\ one|zero[-\ ]hours?)\b""")

# Things a client may mention without calling them a claim.
INCIDENTS = pattern(r"""
    \b(?:leak\w*|flood\w*|thefts?|stolen|burgl\w*|break-?\ ?in|broken\ into
        |accidents?|injur\w*|damage\w*)\b
    | \bfire\b(?!\s+(?:alarm|door|exit|extinguisher|risk|safety))""")


@dataclass
class Reading:
    """One figure from the reply, how sure we are, and the client's own words."""

    value: int | None
    status: str  # Found, Approximate, Worked out, Unclear or Missing
    words: str = ""


def split_sentences(text):
    """Split an email into sentences and lines."""
    text = text.replace("’", "'")
    text = re.sub(r"\b(approx|est|c|inc|incl|excl)\.", r"\1", text, flags=re.IGNORECASE)
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [part.strip(" -•*\t\r") for part in parts if part.strip(" -•*\t\r")]


def items_in_order(sentence, item_words):
    """List the items a sentence mentions, in the order they appear."""
    places = {}
    for item, words in item_words.items():
        match = re.search(rf"\b(?:{words})\b", sentence, re.IGNORECASE)
        if match:
            places[item] = match.start()
    return sorted(places, key=places.get)


def find_amounts(sentence):
    """Return each money amount in a sentence, and whether it is approximate."""
    amounts = []
    for roughly, pound, digits, suffix in AMOUNT.findall(sentence):
        digits = digits.rstrip(".,")
        multiplier = MULTIPLIERS.get(suffix.lower())
        if not pound and not multiplier:
            continue  # a plain number, such as 8 staff
        good_commas = re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", digits)
        if "," in digits and (multiplier or not good_commas):
            continue  # £1,400,000 is fine, but £1,4m could mean two things
        value = round(float(digits.replace(",", "")) * (multiplier or 1))
        if value < SMALLEST_AMOUNT:
            continue  # £1.4 or £750.000 has probably lost a "k", an "m" or a comma
        amounts.append((value, bool(roughly or HEDGES.search(sentence))))
    return amounts


def find_counts(sentence):
    """Return each plain number in a sentence, and whether it is approximate."""
    sentence = NOT_A_COUNT.sub(" ", sentence)
    # "We haven't had any claims" means the same as "no claims".
    sentence = re.sub(
        r"(?:n't|\bnot|\bnever)\b.*?\b(?:any|an?)\s+(?:new\s+)?(claims?|incidents?)\b",
        r" no \1", sentence, flags=re.IGNORECASE,
    )
    counts = []
    for roughly, number in COUNT.findall(sentence):
        number = number.lower()
        value = int(number) if number.isdigit() else NUMBER_WORDS[number]
        counts.append((value, bool(roughly or HEDGES.search(sentence))))
    return counts


def read_item(item, sentences, item_words, find_figures):
    """Find one clear figure for an item, or say it is unclear or missing.

    A sentence is only trusted if it has exactly one figure for each item it mentions.
    """
    figures, quotes = {}, []
    for sentence in sentences:
        mentioned = items_in_order(sentence, item_words)
        if item not in mentioned:
            continue
        quotes.append(sentence)
        found = find_figures(sentence)
        if not found:
            continue
        if len(found) != len(mentioned) or WARNING_WORDS.search(sentence):
            return Reading(None, "Unclear", sentence)
        value, approximate = found[mentioned.index(item)]
        figures[value] = approximate

    words = " ".join(quotes)
    if len(figures) == 1:
        value, approximate = figures.popitem()
        return Reading(value, "Approximate" if approximate else "Found", words)
    return Reading(None, "Unclear" if quotes else "Missing", words)


def read_reply(text, last_year):
    """Read all five items from a client's reply."""
    sentences = split_sentences(text)
    readings = {}
    for item in ITEMS:
        if item in MONEY_ITEMS:
            readings[item] = read_item(item, sentences, MONEY_ITEMS, find_amounts)
        else:
            readings[item] = read_item(item, sentences, COUNT_ITEMS, find_counts)

    # "Two more staff" is a change, so add it to last year's total.
    staff = readings["staff"]
    if staff.value is not None and NEW_STAFF.search(staff.words):
        readings["staff"] = Reading(last_year["staff"] + staff.value, "Worked out", staff.words)

    # A client may say "no claims" but still mention a leak or a theft.
    incidents = [sentence for sentence in sentences if INCIDENTS.search(sentence)]
    if incidents and not readings["claims"].value:
        readings["claims"] = Reading(None, "Unclear", " ".join(incidents))
    return readings
