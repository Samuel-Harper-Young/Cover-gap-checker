# Cover gap checker

A small Streamlit app that takes an insurance renewal from the client's email to a summary
for insurers, and shows what underinsurance could cost along the way.

## Why I built this

While shadowing at a Lloyd's brokerage in September 2026, I made charts in Python that
showed clients where their cover left them exposed.

This project follows that idea through a renewal. It starts with a client's email, checks
whether the building is insured for enough, and ends with a summary for insurers.

## What it does

1. **Reads the client's reply.** It picks out five figures and shows the client's own words
   beside each one.
2. **Checks for underinsurance.** It shows who would pay what on an example claim and on a
   total loss, and roughly what full cover would add to the premium.
3. **Drafts a follow-up email.** It asks only for figures and documents that are missing,
   unclear or unusual.
4. **Records the advice.** It sets out what was found, what the client decided and who
   reviewed it.
5. **Drafts a summary for insurers.** It covers the business, what has changed and why, any
   claims and the cover wanted.

A second tab lists five made-up renewals, with the most urgent first and what each one still
needs.

## Example

A building costs £1m to rebuild but is insured for £750,000, so it's 75% insured. Under
ordinary average, a £200,000 claim pays 75%, or £150,000. The business has to find £50,000,
even though the claim is well below the sum insured.

    payout = claim x (sum insured / rebuild cost)

Not every policy works this way. Some only apply average if less than 85% or 75% of the
rebuild cost is insured, so the app lets you compare all three.

| Rating | Meaning |
|---|---|
| Green | The sum insured covers the full rebuild cost |
| Amber | Underinsured, but this policy wouldn't apply average |
| Red | Average applies, so every claim would be cut |

## Design choices

- **It asks instead of guessing.** A range, a monthly figure or "no claims, apart from the
  leak" is marked unclear and goes into the follow-up email.
- **Rules first, AI as an option.** The rules are free and give the same answer every time. The
  owner can also read an email with AI, which understands more wording.
- **The AI is checked.** Its quote must be in the email and its figure must be in the quote. If
  it disagrees with the rules, the app asks. A figure only the AI found is labelled and goes
  into the follow-up email to be confirmed.
- **Nothing unconfirmed is hidden.** Businesses have a legal
  [duty of fair presentation](https://www.legislation.gov.uk/ukpga/2015/4/section/3) when they
  buy or renew insurance, so the summary lists everything that's still to be confirmed.
- **The broker stays in charge.** Every figure can be corrected, nothing is sent, and the
  reviewer's name clears if a figure changes.

## Run it

    pip install -r requirements.txt
    streamlit run app.py

Run the tests with `python -m pytest`.

## Switch on the AI (optional)

Add these to the app's secrets on Streamlit. Never put them in a file on GitHub.

    OPENAI_API_KEY = "your key"
    AI_PASSWORD = "a long password only you know"

Without them, the app uses the rules only.

## Files

| File | What it does |
|---|---|
| `app.py` | The screen |
| `reply_reader.py` | Finds figures in the client's email |
| `ai_reader.py` | Asks the AI to read the email, then checks its answers |
| `calculations.py` | The insurance maths |
| `checks.py` | Spots big changes and missing documents |
| `tracker.py` | Lists what each client still needs to send and who to chase first |
| `documents.py` | Writes the follow-up email, advice record and insurer summary |
| `sample_data.py` | Five made-up clients |
| `test_*.py` | Tests, including 3,000 randomly written figures |

## Limitations

- The rules only understand simple wording, and the AI can misread. Check every figure.
- Reading with AI sends the email to OpenAI, so it must only be used with made-up emails.
- It can't tell whether a rebuild cost is right. That needs a proper valuation.
- It covers buildings only. It ignores the excess, inner limits, index linking and Day One cover.
- The extra premium is an estimate. It assumes the premium rises in line with the sum insured,
  but an insurer could quote something different.
- I chose the 25% level for flagging a big change, the 30 and 60 days in the tracker and the
  list of documents for this demo.
- Nothing is saved, so changes reset when you switch client or close the page.
- It uses made-up data. It isn't insurance advice or a replacement for a firm's own records.

Commercial tools already automate parts of this. I built a small version to understand the
problem.

## What I'd explore next

- **Excluded causes:** warn when a policy is unlikely to cover the cause of a loss, such as war.
- **Hard-to-buy cover:** show how reinsurance layers share a large loss, inspired by the
  [EBRD and Aon war-risk facility for Ukraine](https://www.ebrd.com/home/news-and-events/news/2026/ebrd--eu-and-aon-expand-war-risk-insurance-facility-to-meet-evol.html).
- **Specialist versions:** art collections and sports clubs.

## Sources

- [Aviva: underinsurance guide](https://static.aviva.io/content/dam/document-library/risk-solutions/underinsurance_lps.pdf),
  including policies that only apply average below 75%
- [RICS: reinstatement cost assessment of buildings](https://www.rics.org/content/dam/ricsglobal/documents/standards/oct18_reinstatement_cost_assessment_of_buildings_3rd_edition.pdf),
  including the 85% average condition
- [Insurance Act 2015, section 3](https://www.legislation.gov.uk/ukpga/2015/4/section/3), on the
  duty of fair presentation

Built with AI help: Claude wrote most of the code.
