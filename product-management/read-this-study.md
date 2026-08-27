# Read This Study

> A study, survey, white paper, benchmark or vendor claim → a one-page appraisal that names the real denominator and settles on one of four verdicts.

## Install

```bash
npx skills add ai-champions-hub/skills --skill read-this-study
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/read-this-study/`](../skills/read-this-study) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

A headline percentage and the sample size almost never share a denominator. "62% of firms" can rest on twenty-two people once you chase the percentage of a percentage back through the survey. "Cuts churn by 30%" can be six-tenths of a percentage point, because the baseline was 2% and any relative change looks large against a small one. Neither figure is a lie. Neither is usable in the form you were handed it. And the sentence everyone repeats is almost never from the results — it is the abstract's conclusion, written after the fact by the people whose results they are, which is where spin lives.

What goes wrong without this is quiet and hard to walk back. The number goes into the deck, the board paper or the pitch, gets attributed to you, and holds until someone asks what n it was based on or whether the study design supports the verb you used. By then it is your number, not the vendor's. The failure has a second form too: two reports quote different figures for the same market and the instinct is to average them or pick the credible-looking one, when the spread is usually definitional — four surveys measured four different things and called them all "using AI".

## Instructions

When the skill runs, it establishes what you actually handed it, then works one source through eight questions answered only from the document: what was measured, on whom, how many sit behind that specific figure, against what comparator, over how long, who funded it, what the headline leaves out, and whether it has since been retracted or superseded. Every percentage that is a share of a group is chased back to the headcounts it can stand for, as a range, because a rounded percentage cannot name an exact count. Relative changes are converted — percentage points where an event is being counted, days or money where it is not. The verb in the claim is matched against the design that produced it. Where two sources disagree, their question wording, populations and field dates go into a table side by side instead of being averaged. Anything the source does not state is marked `[NOT IN SOURCE]` rather than filled in.

Benchmarks get four extra questions; competing surveys get a definition sweep; the adverse read comes before anything favourable. The package is the source of truth — the full method, the output template, the four verdict labels and the worked example live in [`skills/read-this-study/`](../skills/read-this-study), not in this page.

## Example

### Input

```
Vendor sent this for the renewal business case. Can I put it in the deck?

From "Onboarding That Sticks: the Northwind Activation Report 2026", p.2:
"Customers who deployed Northwind Activation cut churn by 30%. In our 2026
customer survey, 62% of teams reported faster time-to-value."

Methodology note, last page: "Survey fielded February 2026 to Northwind's
customer mailing list; 200 responses. Churn figure compares the 12 months
before and after deployment across participating accounts. Average
pre-deployment monthly churn was 2.0%."
```

### Output

The Read, one page. Abridged here: the full template also carries the eight-question table, the adverse read, what the headline leaves out and a `Not in the source` list.

**The honest one-sentence version.** Among 200 respondents from Northwind's own customer mailing list, 62% said yes to a broadly worded item about faster time-to-value, with no comparator and at a single point in time; separately, monthly churn among participating accounts changed alongside deployment from 2.0% to 1.4% over 12 months. Cross-sectional survey plus an uncontrolled before-and-after, published by the vendor that sells the product.

**The denominator.** 62% of 200 is 123 to 125 teams, not one number — 62% rounded covers 61.5% to 62.5%. Whether the item went to all 200 or to a screened subgroup is `[NOT IN SOURCE]`. No margin of error applies: a customer mailing list is a non-probability sample.

**Absolute vs relative.** A 30% cut off a 2.0% baseline is **0.6 percentage points**, 2.0% against 1.4%, NNT 167 — one retained account for every 167 you put through it. Lead with 0.6 points, then ask what the licence costs.

**Design vs claim.** Before-and-after with no control supports *changed alongside*. It does not support *cut*, *drove* or *delivered*.

**Verdict: supports a narrower claim only.** The narrower claim in full: *among Northwind accounts that deployed Activation, monthly churn was 0.6 percentage points lower in the 12 months after than the 12 months before.* "Cuts churn by 30%" is not that sentence.

**What would change this read.** The churn figure for accounts that did not deploy over the same 12 months, and the base n behind the 62%.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
