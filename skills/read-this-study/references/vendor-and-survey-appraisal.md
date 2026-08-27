# Vendor white papers and industry surveys

Most of what a working professional reads is not peer-reviewed. It is a vendor white paper, an industry survey, an analyst report or a benchmark study — the martech platform's annual "state of the industry" deck, the design tool's productivity claim, the instrument or reagent supplier's validation note, the ATS vendor's time-to-hire benchmark, the consultancy's maturity index. These are not worthless. They are frequently the only data that exists about a market. But they are governed by no reporting standard, so the reader has to supply the standard.

Checked 7 August 2026.

**Contents**

1. [What actually differs](#1-what-actually-differs) — peer-reviewed study versus vendor survey, field by field
2. [The disclosure checklist](#2-the-disclosure-checklist) — the AAPOR items to demand of any survey
3. [The Definition Sweep](#3-the-definition-sweep) — the full method for surveys that disagree, worked on four surveys of one market that disagree by a factor of seven
4. [Fast triage for a white paper](#4-fast-triage-for-a-white-paper) — what to check in the first two minutes
5. [What a good vendor report looks like](#5-what-a-good-vendor-report-looks-like)

---

## 1. What actually differs

| | Peer-reviewed study | Vendor white paper / industry survey |
|---|---|---|
| Who chose the question | Researcher | Marketing, usually with a thesis already |
| Methods disclosure | Required by the journal, enforced unevenly | Optional. Often a single line, or a footnote, or nothing |
| Sample frame | Stated | Frequently "our customers," "our webinar list," "our panel" |
| Response rate | Usually reported | Almost never reported |
| Question wording | Available on request or in an appendix | Almost never published |
| Null results | Sometimes published | Never published |
| Pre-registration | Sometimes | Never |
| Peer review | Yes, of variable value | No |
| Correction mechanism | Retraction, erratum | None. The PDF is silently replaced |

**The asymmetry that matters most:** a vendor survey that found no demand for the vendor's product does not get published. You are always reading a filtered set. This is publication bias with a single publisher and no registry.

**The counterweight, and it is real:** industry funding shifts conclusions inside peer review too. Lundh et al. (Cochrane methodology review MR000033) found industry-sponsored drug and device studies were more likely to report efficacy results favouring the sponsor (RR 1.27, 95% CI 1.17-1.37) and more likely to reach favourable conclusions (RR 1.34, 95% CI 1.19-1.51). Standard risk-of-bias tools did not explain the gap, because they assess design features, not question selection and framing. Judge disclosure, not venue.

---

## 2. The disclosure checklist

Adapted from the AAPOR Code of Professional Ethics and Practices, section III.A. Score each item present or absent. Absence is the finding.

| # | Element | Present? |
|---|---|---|
| 1 | Who sponsored the research and who conducted it | |
| 2 | Population under study, with the decision rules that define it | |
| 3 | Sampling method: probability or non-probability, and the sampling frame | |
| 4 | Sample size, by frame if multiple frames were used | |
| 5 | Exact question wording, in order, for every released result | |
| 6 | Field dates | |
| 7 | Weighting procedures and the variables used | |
| 8 | Response or completion rate | |
| 9 | Data processing and quality-assurance procedures | |
| 10 | A limitations statement acknowledging unmeasured error | |

**The margin-of-error rule, verbatim from AAPOR:** reports of non-probability sample surveys "will only provide measures of precision if they are defined and accompanied by a detailed description of how the underlying model was specified, its assumptions validated, and the measure(s) calculated."

In practice: a self-selected online panel or an opt-in customer list has no margin of error. If a white paper prints one anyway, that is a methodological error you can name specifically, and it tells you how much care went into the rest.

---

## 3. The Definition Sweep

The single highest-yield check when two sources disagree about the same market. The check does not change with the market: two "state of martech" spend surveys, two design-system maturity reports, two vendors' counts of how many labs have automated a workflow, two ATS vendors' time-to-hire benchmarks and two consultancies' estimates of adoption in your own category all fail in the same way.

**Procedure.** For every source, fill this row before writing a word of comparison.

| Source | Headline number | n | Population definition | Exact question wording | Field dates | Sponsor | Non-response |
|---|---|---|---|---|---|---|---|

Then ask, in order:

1. **Is the population the same?** Enterprises over 1,000 employees and "companies" are not the same population. Nor are marketing teams and marketers, design teams and designers, labs and institutions, buyers and users, or licence holders and active seats. Each of those swaps is usually made in the write-up rather than in the survey.
2. **Is the verb the same?** "Has piloted," "is using," "has deployed in production," "has integrated into firm strategy," and "has a subscription" measure five different things and are all reported as "adoption."
3. **Is the unit the same?** Percent of firms, percent of employees, percent of workflows, percent of spend.
4. **Is the time the same?** "Currently uses," "used in the past 12 months," and "plans to use within 12 months" are routinely conflated in write-ups even when the survey itself was careful.
5. **Only then**, and **only if both sources are probability samples with a stated sampling frame**, is the residual gap outside sampling noise? Run `scripts/denominator.py interval --sample probability --basis proportion`. For opt-in panels, customer lists and vendor surveys there is no margin of error and this interval does not exist: say so and stop at step 4. The script requires `--sample` and exits 3 on `nonprobability` rather than printing a number that AAPOR does not permit, and its refusal names what to write in The Read instead. It also requires `--basis`, and refuses `measure` outright: a Wilson or Newcombe interval is defined for a share of a counted group, never for a difference between two averages. Newcombe's interval also assumes two independent samples from the same population; across two different vendors' reports it is undefined, not merely inadmissible.

**Worked example: four surveys of one market, two and a half years, a seven-fold spread.** The market is family offices, kept because every figure is readable from its primary source and the spread is unusually clean — read the columns, not the industry. Two "state of martech" spend surveys, two design-system maturity reports, two lab-automation adoption studies or two analyst estimates of your own category break in exactly this way. All four are non-probability industry panels, so no margin of error applies to any of them — and they were fielded between September 2023 and February 2026, so time is a live explanation alongside definition.

| Source | Headline number | n | Population definition | Exact question wording | Field dates | Sponsor | Non-response |
|---|---|---|---|---|---|---|---|
| Ocorian Global Family Office Report 2026 | 86% | 200 | people in the family office sector | `[NOT IN SOURCE]`; described as "using AI technology to improve their operations and data insights" | fielded Feb 2026 by PureProfile | Ocorian | `[NOT IN SOURCE]` |
| Simple (andsimple.co), Family Office Software and Technology Report 2025 | 34% | `[NOT IN SOURCE]` | family offices | `[NOT IN SOURCE]`; described as "now using AI tools" | published 12 Nov 2025; fielding `[NOT IN SOURCE]` | Simple | `[NOT IN SOURCE]` |
| Citi Wealth / Citi Institute, "AI in the Family Office" | 22% | 346, in the underlying 2025 Global Family Office Report | family offices | `[NOT IN SOURCE]`; described as "had automated some operational tasks or are doing investment analysis or forecasts with the help of AI" — the report adds "up from around 13% in 2024" | underlying survey fielded Jun-Jul 2025 | Citi | `[NOT IN SOURCE]` |
| Deloitte Family Office Insights Series, *Digital Transformation of Family Office Operations* | 12% | 354 | single family offices (SFOs) | `[NOT IN SOURCE]`; described as "have begun to use AI-driven solutions" | fielded Sep-Dec 2023 | Deloitte | `[NOT IN SOURCE]` |

Exact question wording is `[NOT IN SOURCE]` for all four, and so is every non-response figure; the quoted phrases are the reports' own descriptions of what they measured, not the survey items. Both columns stay in the table rather than being dropped for being unfillable, which is the whole point of the prescribed row.

Separately, Deloitte reported that 86% of **family businesses** are "actively or selectively using" AI (1,587 firms, 35 countries, over US$100M revenue, fielded March-June 2025). That is a different population entirely, and the coincidence of 86% with Ocorian's figure is why it is routinely quoted as if it were a family-office number.

There is no single contradiction to resolve. There are four measurements of four different constructs, taken at four different times. The honest output is the range with the definition and the field date attached to each figure:

> Reported AI adoption among family offices ranges from 12% to 86% depending on what counts as "using" and on when the question was asked. The strictest definition and the oldest fieldwork sit low (Deloitte, "begun to use AI-driven solutions," 12%, fielded late 2023; Citi, "automated some operational tasks or... investment analysis or forecasts," 22%, fielded mid-2025); the broadest definition and the newest fieldwork sit at the top (Ocorian, "to improve their operations and data insights," 86%, fielded February 2026). No single figure is correct. Cite the definition and the field date alongside the number, or do not cite the number.

Separate the two effects where you can. Citi's own report puts its 22% against around 13% a year earlier — real movement, but nothing like a seven-fold gap, and neither wave's wording is published. Definition explains most of this spread; it does not explain all of it.

**Reusable form of the check:** whenever a range of published figures for one phenomenon spans more than about a factor of two, stop looking for the right number. The spread is almost always definitional, temporal, or both, and separating those two is the more useful output. Published figures for "teams using AI in production," "companies with a design system," "labs running automated assays" and "recruiters using AI screening" spread this way for the same two reasons.

---

## 4. Fast triage for a white paper

Ten minutes, in this order:

1. **Find the methodology.** Usually a footnote on the last page or a fine-print box under the first chart. If there is none, stop and say so.
2. **Find the n, then find the n for the specific chart.** Charts frequently report a filtered subgroup against the headline n.
3. **Ask who is missing.** A survey of a vendor's customers cannot tell you anything about the firms that evaluated the vendor and declined, or the ones that bought it and churned. An analytics platform's own users are not "marketers," and a consultancy's client list is not "the industry."
4. **Read the question if it is printed.** Leading wording ("How much time do you save using AI?") does not admit "none."
5. **Check whether the benchmark and the sales pitch are the same claim.** If the report concludes that the reader needs the sponsor's category of product, treat every number as an input to that conclusion.
6. **Look for the null.** A credible industry survey reports at least one finding its sponsor would rather not publish. Its complete absence is a signal.
7. **Check the date on every chart, not just the cover.** Republished charts from earlier waves are common.
8. **Note whether numbers are percentages of respondents or percentages of a weighted market estimate.** These get mixed within a single deck.

---

## 5. What a good vendor report looks like

Not everything unpublished is weak. Signals of a report worth citing:

- A named research partner, and a methodology page with field dates, n, frame and weighting.
- Question wording in an appendix.
- Year-over-year comparisons run on the same question wording, with a note when wording changed.
- At least one finding unflattering to the sponsor.
- Raw counts alongside percentages.
- An explicit statement that the sample is non-probability and therefore has no margin of error.

Cite these. Say what they are: "an industry survey of n respondents drawn from a non-probability panel, sponsored by a vendor in the category, fielded in [month]." That sentence is not a criticism. It is the correct citation.
