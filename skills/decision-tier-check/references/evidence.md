# Evidence behind this skill

Everything the skill asserts, with a date and a confidence mark. Anything not listed here
is reasoning, not evidence, and should be argued with rather than cited.

Confidence marks: **Established** - replicated or large-sample. **Single study** - one
result, take directionally. **Contested** - the authors themselves qualify it, or later
work moves it. **Heuristic** - a practitioner framework, not a measurement.

**Traceability marks, added after an adversarial review found fabricated figures in an
earlier version of this file.** `[BRIEF]` = the figure appears in the workshop research
brief this skill was built from. `[FETCHED date]` = the primary source was opened and
the figure read off it on that date. `[NOT IN BRIEF - VERIFY]` = the source is real and the
figure is reported here in good faith, but it was not re-fetched during hardening. Do not
quote a `[NOT IN BRIEF - VERIFY]` figure to an outside audience without opening the source
first.

Re-verify every figure before relying on it.

## Contents

Jump to the claim being challenged; the sources named are what that section actually rests on.

| Section | Rests on |
|---|---|
| [Why "checkable" is the first question](#why-checkable-is-the-first-question) | Dell'Acqua et al. jagged frontier (BCG, 758 consultants); Lee et al. critical thinking (MSR/CMU) |
| [Why measured speed is not assumed speed](#why-measured-speed-is-not-assumed-speed) | METR developer RCT and its Feb 2026 update; Humlum and Vestergaard; Section AI Proficiency Report |
| [Why a fluent draft is not evidence](#why-a-fluent-draft-is-not-evidence) | BetterUp Labs with Stanford Social Media Lab, "workslop" |
| [Why "a human will review it" is not a gate](#why-a-human-will-review-it-is-not-a-gate) | Mosier and Skitka automation bias; Bainbridge, Ironies of Automation; Dinstein and Kim |
| [Why the ruling names a stage, not a yes or no](#why-the-ruling-names-a-stage-not-a-yes-or-no) | Parasuraman, Sheridan and Wickens, four-stage model |
| [Why reversibility is on the list](#why-reversibility-is-on-the-list) | Bezos one-way vs two-way doors |
| [Why the ruling is a record, and where it goes](#why-the-ruling-is-a-record-and-where-it-goes) | Advisers Act Rule 204-2; recording-consent law |
| [Why privilege and MNPI are hard stops](#why-privilege-and-mnpi-are-hard-stops-not-exposure-to-be-managed) | Waiver by disclosure to a third party; securities law on MNPI |
| [Domain failure cases used in the skill](#domain-failure-cases-used-in-the-skill) | The AMT/ISO miss, the wire-change case, the false-premise IPO memo |
| [What is deliberately not claimed](#what-is-deliberately-not-claimed) | The limits of everything above |

---

## Why "checkable" is the first question

**Dell'Acqua et al., "Navigating the Jagged Technological Frontier"** `[NOT IN BRIEF - VERIFY]` (HBS working paper
September 2023; published version *Organization Science*, 2025). 758 Boston Consulting
Group consultants, randomised. On tasks inside the model's capability the treated group
completed **12.2% more tasks, 25.1% faster**, at measurably higher rated quality. On one
task designed to sit outside it, consultants with the model were **about 19 percentage
points less likely to reach the correct answer** (the paper reports a 13.9 percentage-point drop for the model-only
arm and 24.5 points for the model-plus-training arm, from an 84.5% control baseline). The
authors document overreliance: performance fell where closer supervision was needed.
**Confidence: Established.** This is the strongest single result behind the whole skill. The
same task, same people, same tool, opposite sign - so the property that matters is not "is
this task hard" but "can you tell which side of the line you are on". A mechanical
acceptance test is how you tell.
https://pubsonline.informs.org/doi/10.1287/orsc.2025.21838

**Lee et al., "The Impact of Generative AI on Critical Thinking"** `[NOT IN BRIEF - VERIFY]` (Microsoft Research and
Carnegie Mellon, January 2025). Survey of 319 knowledge workers, 936 task examples. Higher
confidence in the tool predicted **less** critical effort; higher confidence in one's own
expertise predicted **more**. Work shifted from gathering information to verifying it, from
solving problems to integrating answers, from doing to stewarding. High-stakes tasks drew
more scrutiny. **Confidence: Single study, self-reported.** Used here for one design
decision only: the check has to be a named external test, because self-reported diligence
falls exactly where trust in the tool is highest.
https://www.microsoft.com/en-us/research/publication/the-impact-of-generative-ai-on-critical-thinking-self-reported-reductions-in-cognitive-effort-and-confidence-effects-from-a-survey-of-knowledge-workers/

## Why measured speed is not assumed speed

**METR, "Measuring the Impact of Early-2025 AI on Experienced Open-Source Developer
Productivity"** `[FETCHED 7 Aug 2026]` (10 July 2025). Randomised, 16 experienced developers on their own
repositories, 246 real issues. Tasks took **19% longer** with AI available. Developers
forecast a 24% speed-up beforehand and still believed they had been sped up by 20%
afterwards. **Confidence: Contested, and deliberately so.** METR's own follow-up
(24 February 2026) `[FETCHED 7 Aug 2026]` reports returning developers at **-18%** (CI -38%
to +9%) and newly recruited developers at **-4%** (CI -15% to +9%), says selection effects
have become severe as refusal to work without AI rose, and states that developers are
**likely more sped up now** while calling its own data **"only very weak evidence"** for the
size. Cite the felt-versus-measured gap, which survives; do not cite "19%
slower" as a current fact.
https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/ and
https://metr.org/blog/2026-02-24-uplift-update/

**Humlum and Vestergaard, "Large Language Models, Small Labor Market Effects"** `[FETCHED
7 Aug 2026]` (NBER working paper w33777; April 2025 preprint). About 25,000 workers across
roughly 7,000 Danish workplaces, 11 occupations, administrative data through June 2024.
Average time saving **2.8% of work hours** for users. Precise null effects on earnings and
recorded hours, **"ruling out effects larger than 2% two years after the launch of
ChatGPT"** (current NBER abstract; the April 2025 preprint said 1% - the revision is the
figure to quote). Chatbots **created new workloads for 17% of users**. In the paper's own
taxonomy of those new AI-related tasks, about **42% are content generation** (ideation,
drafting, data insights) and about **35% are AI quality review plus AI ethics and
compliance**; AI integration is the single largest category at about **26% of all new
tasks** `[FETCHED 8 Aug 2026]`. **Confidence: Established for that period and country.** That
oversight-and-integration majority is the reason this skill treats the gate as a real cost
rather than a free safety blanket. An earlier hardening pass of this file recorded the
oversight share as fabricated. It is not: the split is in the paper, and the correction is
recorded here rather than silently repaired.
https://www.nber.org/papers/w33777

**Section, AI Proficiency Report** `[BRIEF]` (5,000 workers, US, UK and Canada, firms of 1,000+): 68%
of knowledge workers using AI save four hours a week or less. **Confidence: Single study,
vendor-published.** Pair it with any vendor time-saving claim.

## Why a fluent draft is not evidence

**"AI-Generated Workslop Is Destroying Productivity"** (BetterUp Labs with Stanford Social
Media Lab, *Harvard Business Review*, September 2025) `[FETCHED 7 Aug 2026, via Axios
reporting of the study]`. Survey of **1,150** US full-time desk workers, August-September
2025. **40% had received workslop in the past month** - AI output that looks complete
and lacks the substance to advance the task. Mean **1 hour 56 minutes** spent on each
instance; an estimated **~$186 per worker per month**. Managers reported receiving it more
than individual contributors. **Confidence: Single study, self-reported prevalence.** The
mechanism is what matters, and it is the only part of this study the skill body uses: the
cost lands on the recipient, not the sender, so the sender never sees the evidence that the
routing was wrong. An earlier version of this file said 1,004 workers and 1 hour 51 minutes,
and put both numbers in the skill's `## Never` section. Both were wrong and neither appears
in the research brief. They are corrected here, and deleted from the skill body, because a
rule against fabrication does not need a statistic to stand up.
https://hbr.org/2025/09/ai-generated-workslop-is-destroying-productivity

## Why "a human will review it" is not a gate

**Mosier, Skitka and colleagues, automation bias programme** `[NOT IN BRIEF - VERIFY]` (NASA Ames and UIC, 1996-2000).
Established the two error types: **omission**, missing an event the aid does not flag, and
**commission**, following an aid's incorrect directive against contrary evidence. Also found
that accountability increases verification behaviour, and that crews were not reliably
better than individuals. **Confidence: Established, replicated across domains.** This is why
the skill demands that the gate can independently detect the error class, and why the gate
is named in a written record - accountability is the manipulable variable.
https://journals.sagepub.com/doi/10.1177/154193129604000413

**Bainbridge, "Ironies of Automation"** `[NOT IN BRIEF - VERIFY]` (*Automatica*, 1983). Automating the easy parts
leaves the human the residue that could not be automated, while removing the routine
practice that keeps them able to supervise it. **Confidence: Established, foundational.**
Read as a warning about GATE mode specifically: a gate that never does the work by hand
gradually stops being able to check it.

**Dinstein and Kim, "Human in the loop in AI risk management - not a cure-all"** `[NOT IN BRIEF - VERIFY]` (IAPP,
21 August 2024). Names the conditions under which human oversight is theatre: undefined
purpose, oversight applied to immaterial decisions, expertise mismatched to the error type,
no authority to intervene. **Confidence: Practitioner analysis, not measurement.** The
three-part gate test in this skill comes from here.
https://iapp.org/news/a/-human-in-the-loop-in-ai-risk-management-not-a-cure-all-approach

## Why the ruling names a stage, not a yes or no

**Parasuraman, Sheridan and Wickens, "A Model for Types and Levels of Human Interaction with
Automation"** `[NOT IN BRIEF - VERIFY]` (*IEEE Transactions on Systems, Man and Cybernetics*, 2000). Automation applies
independently at four stages - information acquisition, information analysis, decision
selection, action implementation - each at a variable level. **Confidence: Established as a
framework; it is a taxonomy, not an effect size.** It is the reason this skill refuses the
question "should we use AI for this task" and answers "at which stage, at what level,
checked by whom".

## Why reversibility is on the list

**Bezos, Amazon shareholder letters (2015, restated 2016)** `[FETCHED 8 Aug 2026]`: type 1 decisions are one-way doors and
should be made slowly and with consultation; type 2 are two-way doors and should be made
fast by individuals. **Confidence: Heuristic.** No effect size exists and none is claimed.
It earns its place because reversibility is cheap to assess and is absent from every
enterprise AI use-case prioritisation framework surveyed (which score value, feasibility,
ROI, data availability and effort).

## Why the ruling is a record, and where it goes

**Advisers Act Rule 204-2 (17 CFR 275.204-2)** `[BRIEF]`, via Cooley, "AI Notetakers and the
Books and Records Rule", 24 April 2026. The rule captures "transcribed information of any
type, whether expressed in ordinary or machine language" - machine authorship is not an
exemption. Records evidencing investment advice, recommendations or transactions are
required records: **two years in the adviser's office, five years total in an easily
accessible place**. **Confidence: Established, it is the text of the rule; the application to
any one document is a question for your CCO.** The counterintuitive risk named in the same
source is over-retention: once a required record exists, deleting it is itself a violation.
This is why the ruling template has a `Where this record lives` section rather than assuming
a file. **FINRA's 2026 Annual Regulatory Oversight Report** `[BRIEF]` states that "GenAI does
not alter firms' existing obligations around recordkeeping, supervision, outsourcing, or
fair dealing with customers", and adds explicit 2026 attention to AI agents acting without
human validation.

## Why privilege and MNPI are hard stops, not exposure to be managed

`[BRIEF]`, from the brief's list of what must never enter a consumer AI account.
**Privilege**: pasting privileged material into a third-party service can waive privilege,
and the brief calls this the most under-appreciated risk in the list. The consequence for
routing is specific and is why S4b exists as a separate stop: the remedy for
`personal_data_in_consumer_tool` is "change the tool", and that remedy is **wrong** for
privileged material, because waiver turns on disclosure to a third party, not on the terms
of the data agreement. **MNPI**: unannounced M&A or liquidity-event information about a
family operating business is securities law, not privacy, and it is invisible to all four
questions - an MNPI task can be mechanical, cheap to undo, named and nuisance-grade and
still be unroutable. **Confidence: Practitioner and statutory framing, not measurement.
Counsel decides; this skill only stops.**

## Domain failure cases used in the skill

From the workshop research brief `[BRIEF]`, compiled 6 August 2026. Re-verify before citing
publicly.

- **VibeQuant test of the viral "12 prompts that replace Goldman analysts"**: all 12 run
  against NVIDIA, no A grades, one F - 276 lines recommending IPO pricing strategy for a
  company public since 1999, premise never rejected. Practitioner line worth quoting:
  "the verification work required to trust these outputs would take longer than building the
  analysis myself." This is the R2 rule.
- **Three governance failures** (*Advisor Perspectives*, 24 June 2026, "3 AI Governance
  Failures in Financial Advisory") `[FETCHED 8 Aug 2026]`: a modelled AMT crossover missed on
  an ISO exercise, tax bill six figures higher, tool and prompt unreconstructable because the
  account was personal and the conversation deleted; an unsupervised rebalancing workflow
  whose prompts left with the departing manager; a fully compliant firm unable to reproduce a
  recommendation years later because the vendor had upgraded the model four times. **These are
  composites, not incidents.** The article states: "The scenarios above are hypothetical
  illustrations, not descriptions of actual firms or proceedings." Cite them as a compliance
  lawyer's worked illustrations. Do not call any of them a documented case.
- **Deloitte Australia**: AU$440,000 government report containing fabricated citations,
  invented quotes attributed to real scholars and a non-existent court judgment; final
  instalment refunded.
- **AI notetaker accuracy**: key data points 85-96%, action items 62-87% (Oasis Group study
  of six advisor notetakers, via Kitces). No human-notetaker baseline was measured, so these
  are absolute error rates and not a comparison with a person taking the same notes. The
  illustrative failure is a client recorded as agreeing to sell employer stock when she
  declined.
- **Crisis24 on impersonation of trusted people** ("Trusted Person Impersonation: Social
  Engineering Risks for Ultra-High-Net-Worth Individuals and Family Offices", 19 March 2026):
  "mandatory out-of-band verification is the most effective control against
  impersonation-based financial fraud". The article's spoofed-number and cloned-voice
  scenarios are labelled by Crisis24 as hypothetical composite illustrations based on
  documented attack patterns, not accounts of specific incidents. Quote the control, not the
  story.
- **Recording consent**: at least 10 US states require all-party consent; a putative
  nationwide class action over undisclosed meeting recording was filed 30 July 2026.
- **Sycophancy**, quoted by a family-office CFO at an industry forum, 13 April 2026: "AI
  just wants to be like a Golden Retriever and bring you back what will make you happy."
  The countermeasure named in the same source is to ask for the adverse case first, before
  revealing your own view. That is why the four questions come before the position on
  record.

## What is deliberately not claimed

- No claim that AI is net positive or net negative for professional work. The evidence is
  task-dependent and that dependence is the whole subject of the skill.
- No claim about any specific vendor's accuracy, and no vendor comparison.
- No claim that the four questions are exhaustive. They are the four that are cheap to ask
  before work starts and that predict the documented failures. Cost, data residency,
  licensing and confidentiality are real and belong in a policy, not in a routing rule.
- No claim that a GATE ruling makes an output safe. It makes one named person answerable.
- No claim that 180 days is a measured safe interval. It is this library's conservative
  default, a policy judgement pinned to a rough model-release cadence. Nothing here measures
  how long a routing decision stays correct, and no source is cited for six months.
