# Appraisal by design

Checked 7 August 2026. Re-verify anything you quote.

**Contents**

1. [The design ladder](#1-the-design-ladder) — what each design licenses you to say, and how each one fails
2. [GRADE, the five reasons to downgrade](#2-grade-the-five-reasons-to-downgrade)
3. [CONSORT 2025, the items worth checking as a reader](#3-consort-2025-the-items-worth-checking-as-a-reader) — randomised trials
4. [STROBE, for observational studies](#4-strobe-for-observational-studies)
5. [Subgroups](#5-subgroups) — ICEMAN credibility criteria
6. [Replication base rates](#6-replication-base-rates-how-much-to-discount-a-single-novel-finding) — how much to discount a single novel finding
7. [Spin](#7-spin) — how a null result becomes a positive headline

---

## 1. The design ladder

Ordered by what the design can license you to say, not by prestige.

| Design | What it can establish | The specific way it fails |
|---|---|---|
| Randomised controlled trial | That the intervention caused the difference, in this population, over this follow-up | Narrow eligibility, short follow-up, surrogate outcomes, undisclosed protocol changes |
| Cluster-randomised trial | Same, at group level | Analysing individuals as if independent inflates significance |
| Quasi-experiment / difference-in-differences | Causal, conditional on parallel trends holding | Trends were not parallel before the intervention and nobody showed you the pre-period |
| Prospective cohort | Association, with correct time ordering | Unmeasured confounding; loss to follow-up correlated with outcome |
| Case-control | Association where the outcome is rare | Control selection; recall bias |
| Cross-sectional survey | What people report, at one moment | Cannot establish time order at all. "Firms using AI are more profitable" cannot distinguish cause from selection |
| Before-and-after, no control | That something changed | Regression to the mean, secular trend, seasonality, Hawthorne effect |
| Modelled / simulated result | What follows from the assumptions | The assumptions are the finding. Ask for the sensitivity table |
| Case study, testimonial, pilot | That it happened once | Survivorship. You are not shown the deployments that failed |

**Test to apply:** rewrite the headline using only the verbs the design supports. If the headline collapses, the headline was the finding.

---

## 2. GRADE: the five reasons to downgrade

GRADE rates certainty in a body of evidence, not a single study, but the domains work as a one-study checklist. Randomised evidence starts at high certainty; observational evidence starts at low.

| Domain | Question to ask |
|---|---|
| Risk of bias | Allocation concealment, blinding, attrition, selective outcome reporting |
| Inconsistency | Do comparable studies disagree, and is the disagreement explained? |
| Indirectness | Different population, different comparator, or a surrogate outcome standing in for the one you care about |
| Imprecision | Wide interval, few events. An interval spanning both meaningful benefit and meaningful harm is imprecise regardless of its p-value |
| Publication bias | Small positive studies, no registry entry, no null results anywhere in the literature |

Three reasons to upgrade observational evidence: large effect, dose-response gradient, and plausible confounding that would work against the observed effect.

Source: Cochrane Handbook ch.14; ACIP GRADE Handbook chs.7-8.

---

## 3. CONSORT 2025: the items worth checking as a reader

CONSORT 2025 (published April 2025, simultaneously in BMJ, JAMA, Lancet, Nature Medicine and PLOS Medicine) is a 30-item checklist, replacing CONSORT 2010. Seven items are new. It is a reporting standard, but it doubles as a reader's checklist: if a required item is absent, that absence is itself information.

New or revised items most useful to a non-specialist reader.

| Item | What it requires | Why you care |
|---|---|---|
| 3 | Protocol **and statistical analysis plan** accessibility | Lets you check whether the primary outcome changed |
| 4 | Data sharing: de-identified participant data and statistical code | Non-sharing is not disqualifying but is worth noting |
| 5 | Funding **and conflicts of interest**, including for authors (5b is new) | See sponsorship section below |
| 8 | Patient and public involvement in design and conduct | New in 2025 |
| 10 | Changes to outcomes or analyses **after the trial began** | The single highest-yield item. Compare against the registry entry |
| 15 | How harms and unintended effects were assessed | New in 2025. Benefit is measured carefully and harm often is not |
| 21a-21d | Analysis population definition, group assignment, missing-data handling and analysis methods | Per-protocol instead of intention-to-treat inflates effects |
| 26 | Numbers analysed and data availability | Reconcile against the number randomised |
| 30 | Limitations. Generalisability was deleted as a standalone item in 2025 and folded in here | If limitations are one hedged sentence, that is a signal |

**Practical move:** find the trial registration number, open the registry record, and compare the registered primary outcome against the reported one. A changed primary outcome that is not disclosed under item 10 is the most common serious defect a lay reader can actually detect unaided.

---

## 4. STROBE: for observational studies

STROBE is a 22-item checklist for cohort, case-control and cross-sectional studies. The items that most often expose a weak paper:

- **Item 6**: eligibility criteria and methods of selection. Who could not enter the sample?
- **Item 7**: clear definitions of outcomes, exposures and **confounders**. If confounders are not enumerated, adjustment cannot be assessed.
- **Item 12**: which confounders were adjusted for, and why those. Watch for a list of controls chosen after seeing results.
- **Item 12e**: sensitivity analyses. Absence means the result was never stress-tested.
- **Item 13**: participant flow. How many eligible, how many included, how many with complete data.
- **Item 16**: unadjusted **and** adjusted estimates. If only the adjusted estimate appears, you cannot see how much the adjustment moved it.
- **Item 21**: generalisability.

**The trap STROBE cannot fix:** adjustment does not remove confounding, it removes the confounding you measured. Every observational estimate has an unmeasured-confounding term you cannot see. State it.

---

## 5. Subgroups

A subgroup finding is a hypothesis, not a result. ICEMAN (Schandelmaier et al., CMAJ 2020) gives the criteria:

1. Was the **direction** of the effect modification hypothesised in advance?
2. Is it supported by prior evidence?
3. Does a **test for interaction** make chance an unlikely explanation? (Not: is the effect significant within one subgroup and not the other. That comparison is invalid.)
4. Were only a small number of modifiers tested, or was multiplicity accounted for?
5. If the modifier is continuous, were arbitrary cut points avoided?

The teaching case: ISIS-2 reported, deliberately, that aspirin's benefit did not reach significance in patients born under Gemini or Libra. The point was that with enough subgroups you will always find one.

A systematic review of subgroup analyses in stroke trials found their credibility to be low as a class (Ademola et al., *International Journal of Stroke*, 2023).

---

## 6. Replication base rates: how much to discount a single novel finding

- **Psychology, 2015.** Open Science Collaboration replicated 100 studies. 97 of the originals reported significant effects; **36% of replications did.** Replication effect sizes were consistently smaller.
- **Cancer biology, 2021.** Reproducibility Project: Cancer Biology selected 193 experiments from 53 papers and could complete **50 experiments from 23 papers**. **None of the 193 could be repeated from the published methods alone**: every one required contacting the original authors, and 32% of authors were unhelpful or did not respond. Replication effect sizes were reported as roughly 85% smaller on average [figure read from a secondary summary of the companion meta-analysis — verify before quoting].
- **Preregistration** reduces but does not eliminate p-hacking and publication bias (Brodeur et al., *JPE Micro* 2024, analysing 15,992 test statistics). Treat "preregistered" as a meaningful positive signal, not a guarantee. [VERIFY the effect magnitude before quoting a number; it was not independently confirmed here.]

**Practical discount:** a single novel finding, not yet replicated, from a study whose analysis plan was not registered, should be reported as "one study found" and never as "research shows."

---

## 7. Spin

- Boutron et al. (JAMA 2010) examined 72 trials with statistically non-significant primary outcomes. Spin appeared in **18% of titles, 29% of main-text results sections, 43% of discussions and 50% of main-text conclusions**; more than 40% of reports contained spin in at least two of the three main-text sections. The gradient is the finding: spin rises the further you move from the numbers toward the interpretation.
- Yavchitz et al. (PLOS Medicine 2012) traced spin from trial report to press release to news. Roughly half of press releases and half of news items contained spin, and **spin in the press release, or in the abstract's conclusion, was the dominant predictor of spin in the news story.**

The operational consequence: the further from the methods section you read, the more spin you are reading. Appraising from a press release is appraising the press office.
