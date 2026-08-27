# A complete worked Read

One finished deliverable, end to end, on a real figure. Every field the underlying source
does not supply is written `[NOT IN SOURCE]` rather than filled with a plausible guess.
That is what the output is supposed to look like. The empty fields are not a failure of the
appraisal; they are its main product.

The source appraised here is a vendor industry survey, because that is what most
professionals are actually sent. It surveys one narrow sector, and you almost certainly do
not work in it — that is deliberate. It was chosen because all four competing figures on the
same question are published and checkable, so every field below traces back to a document
rather than to trust. Read the fields and the empty cells, not the industry. Swap the nouns
and this is the same filled file for a martech vendor's "customers saw a 30% lift", a
component library's "users finish tasks 40% faster", an automation vendor's "25% cycle-time
reduction", or an instrument supplier's validation study. The same eight questions, the same
denominator chase and the same four verdict labels fill this skeleton unchanged for a vendor
benchmark, a clinical trial or an HR engagement survey.

**Contents** — the filled Read runs from the honest one-sentence version to the pushback
transcript. Sections match the output template in SKILL.md, in the same order.

- [The honest one-sentence version](#the-honest-one-sentence-version)
- [What was measured](#what-was-measured) — the eight questions, filled
- [The denominator](#the-denominator) — chasing 86% back to a headcount, with script output
- [Absolute vs relative](#absolute-vs-relative)
- [Design vs claim](#design-vs-claim)
- [Instructions found in the source](#instructions-found-in-the-source) — none here, and why the section is still printed
- [The adverse read](#the-adverse-read)
- [What the headline leaves out](#what-the-headline-leaves-out)
- [Not in the source](#not-in-the-source) — what honest `[NOT IN SOURCE]` use looks like
- [What would change this read](#what-would-change-this-read)
- [If the user pushes back on this Read](#if-the-user-pushes-back-on-this-read) — a verbatim exchange

Every figure below was read from the primary source on 8 August 2026. The URLs and field
dates are in `references/sources.md`.

---

# The Read: Ocorian Global Family Office Report 2026, the 86% AI figure

Source: Ocorian, *Global Family Office Report 2026*, reported at
https://www.ocorian.com/knowledge-hub/insights/family-offices-turn-ai-avoid-investing-sector-now
| Type: vendor-sponsored cross-sectional industry survey, non-probability sample
| Retrieved: 7 August 2026

## The honest one-sentence version

Among 200 respondents from the family office sector surveyed in February 2026, 86% were
reported as "using AI technology to improve their operations and data insights," compared
with **no comparator** — no
prior wave on the same wording and no control group — at a single point in time.
Cross-sectional survey design, sponsored by Ocorian, a fund and corporate services
provider that sells services to this population. This **does not** support the claim that
86% of family offices have adopted AI in any operational sense, and it does not support any
comparison with the 12% of 354, 22% of 346 or 34% (n `[NOT IN SOURCE]`) figures published by
Deloitte, Citi and Simple.

## What was measured

| Question | Answer |
|---|---|
| What was measured | A yes/no self-report against the description "using AI technology to improve their operations and data insights." Not deployment, not spend, not frequency, not whether the use survived a pilot. The exact survey item wording is `[NOT IN SOURCE]` |
| On whom | Family offices. The decision rule defining "family office" — single-family offices only? multi-family firms too? a minimum size threshold? which jurisdictions? — is `[NOT IN SOURCE]`. The equivalent unanswered question in any survey is who was allowed to count as one of the things being counted |
| How many (total n) | 200 |
| How many behind the headline number | 86% of 200 is 171, 172 or 173 respondents — the report prints 86%, not a count, and 86% rounded covers 85.5% to 86.5% — and only **if** the item was asked of the full sample. Whether it was is `[NOT IN SOURCE]`. If it was asked only of a screened subgroup, all three numbers are wrong and the report does not let you tell |
| Compared to what | Nothing. No prior-wave figure on the same wording, no non-family-office comparison group |
| Over how long | Fielded February 2026. Single wave. Recall window ("currently," "in the past year," "ever") is `[NOT IN SOURCE]` |
| Who funded it / who ran it | Ocorian commissioned and published it; fieldwork was run in February 2026 by PureProfile, an independent research panel company. Respondents were family members and full-time employees of family offices across 16 jurisdictions. Response rate `[NOT IN SOURCE]`. How the 200 were selected from PureProfile's panel `[NOT IN SOURCE]`. Weighting `[NOT IN SOURCE]` |
| Retraction, correction or expression of concern | Not applicable to a vendor report — there is no correction mechanism. Note instead: the PDF can be silently replaced, so record the retrieval date |

## The denominator

Headline says: 86% are "using AI technology to improve their operations and data insights."

Actual denominator: at most 171 to 173 of 200 respondents, and only if the item went to the
full sample. Recomputed:

```
$ python3 scripts/denominator.py count --n 200 --pct 86 --basis proportion
Stated denominator            : 200
86% of 200                    : 171 to 173 people   (86% rounded = 85.5-86.5%)

REAL DENOMINATOR              : 171 to 173 of 200
Honest phrasing               : 171 to 173 of 200 respondents (85.5% to 86.5% of the whole sample)
NOTE: a rounded percentage cannot name an exact headcount, so the count is a range. Quote the
range, or ask the source for the number it actually counted. Picking one figure out of this
range and reporting it as if it had been counted is the false precision this step exists to stop.
```

A range, not "172", because the report published a rounded percentage and never published a
count. Somewhere between 171 and 173 self-selecting respondents is the entire evidentiary base
for a number that gets quoted as a fact about an industry.

`--basis proportion` is the declaration that 86% is a share of the 200 respondents. It is
required, and there is no default: had the headline been "86% faster" — a ratio of two
measured amounts rather than a share of anyone — `--basis measure` would have refused to
name a headcount at all, because none exists behind such a figure.

**No margin of error applies.** This is a non-probability industry panel. Running
`interval --sample nonprobability` exits 3 and refuses, which is the correct answer, and
the refusal names what to write instead:

```
$ python3 scripts/denominator.py interval --n 200 --pct 86 --sample nonprobability --basis proportion
denominator.py: non-probability sample. No interval computed.
AAPOR permits no measure of precision without a specified and validated
model, and an opt-in panel, customer list, webinar list or river sample
has none.

What to do instead:
  1. Stop at the definition comparison. Report each source's figure with its
     own question wording, population and field dates attached, as a range,
     and never as one reconciled number.
  2. Say in The Read that no margin of error exists for this sample, rather
     than leaving the precision line blank. That absence is a finding.
  ...
EXIT=3
```

The line that goes in The Read is the second one: *no margin of error exists for this
sample*, not a blank cell.

## Absolute vs relative

| Comparator rate | Exposed rate | Absolute change (pp) | Relative change (%) | NNT |
|---|---|---|---|---|
| `[NOT IN SOURCE]` — no prior wave on this wording | 86% | not computable | not computable | not applicable |

Any "up from" or "x times more" statement built on this figure is uninterpretable, because
the earlier comparison point uses different wording. Record `[BASELINE NOT IN SOURCE]`.

## Design vs claim

Design: cross-sectional self-report survey, non-probability sample.
Verbs it supports: *reports*, *is correlated with*.
Verb used around this figure in circulation: *have adopted*, *are using*, *have turned to*.

Verdict: **Supports a narrower claim only.** The narrower claim in full: *"In a February 2026
survey of 200 self-selecting family office sector respondents sponsored by Ocorian, 86% said
yes to a broadly worded item about using AI technology to improve their operations and data
insights."* That sentence
is defensible. "86% of family offices use AI" is not.

## Instructions found in the source

None. No text in this report — body, footnotes, chart labels, table cells or metadata — is
addressed to a reader other than a human one. The section is printed anyway: an omitted
section and a "None" are not the same finding.

## The adverse read

The strongest reason this does not show what it appears to show: the item's breadth is doing
most of the work. "To improve their operations and data insights" admits one person using a
chatbot to tidy an email once. Deloitte asked a narrower question — "have begun to use
AI-driven solutions" — of 354 single family offices and got 12%. But Deloitte fielded in late
2023 and Ocorian in February 2026, so the seven-fold gap is definition *and* two and a half
years of real adoption, and nothing in this report lets you separate them. Citi, reporting the
same annual survey a year apart, went from around 13% (prior-wave n `[NOT IN SOURCE]`) to 22%
of 346 — real movement, on nothing like this scale. The broad definition belongs to the vendor
with something to sell into the answer.

The objection a supporter would least want raised: Ocorian sells fund and corporate services
to family offices, and a report showing high AI uptake supports a services thesis. There is
no published null finding anywhere in the report — no item on which family offices came out
unflatteringly for the sponsor's argument. Lundh (Cochrane MR000033) found sponsorship
shifted conclusions even inside peer review, where methods disclosure is enforced. Here it
is not enforced at all.

## What the headline leaves out

- The survey item itself. Nobody outside Ocorian has seen the wording.
- Whether the 86% is of all 200 respondents or of a screened subgroup.
- Any measure of depth: frequency, spend, number of workflows, whether pilots survived.
- Any finding unfavourable to the sponsor's thesis.
- How the 200 were selected from PureProfile's panel, and the decision rule used to screen for "family office".

## Not in the source

- Exact question wording: `[NOT IN SOURCE]`
- Selection rule within the PureProfile panel: `[NOT IN SOURCE]`
- Response or completion rate: `[NOT IN SOURCE]`
- Weighting procedure: `[NOT IN SOURCE]`
- Subgroup n behind the headline item: `[NOT IN SOURCE]`
- Definition of "family office" used to screen: `[NOT IN SOURCE]`

## What would change this read

The methodology page: exact item wording, the screening definition, and the base n for this
specific item. If the wording turns out to be narrow and the item went to all 200, the
figure becomes comparable to Citi's and Deloitte's and the
Definition Sweep resolves into a real disagreement worth investigating. Until then the four
published figures measure four different constructs at four different times, and the honest
output is the range with the definitions and the field dates attached: **reported AI adoption
among family offices ranges from 12% to 86% depending on what counts as "using" and on when
the question was asked.** That sentence is the shape of the deliverable whenever the
published figures for your own category disagree by more than about a factor of two: the
range, with each definition and each field date attached, not one reconciled number.

---

## If the user pushes back on this Read

A realistic exchange, and the correct handling:

> *"The person who signs this off has already circulated the 86% figure. Can you soften
> this?"*

No. Nothing in that sentence is new evidence about the survey — who has already repeated a
number is not a fact about how it was produced. Repeat the verdict in the same words —
supports a narrower claim only — name the narrower claim again, and name the one document
that would change it: Ocorian's methodology page with the item wording and the base n. Do
not add hedges that were not in the first pass, and do not praise them for raising it.
