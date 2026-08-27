# Sources

Every figure quoted in `SKILL.md` and in the other reference files, with the date and a
confidence note. Checked 7 August 2026. Anything not listed here should not be asserted. Grep this
file for the figure you need rather than reading it end to end.

## Contents

1. [The method: corrections as test material](#the-method-corrections-as-test-material) — SPADE,
   criteria drift
2. [Sycophancy, and why the adverse pass comes first](#sycophancy-and-why-the-adverse-pass-comes-first) — the evidence that asking "how did that go" first contaminates the mining
3. [The failure modes behind the requirements](#the-failure-modes-behind-the-requirements) —
   IFScale instruction-adherence decay, reflection-agent freezing, verbatim-quote drift
4. [The existing public tools](#the-existing-public-tools) — `claude-reflect`, `claude-meta`, and
   what they do on empty input
5. [The platform rules](#the-platform-rules) — frontmatter allowlist, the 1024 character limit,
   the listing budget

## The method: corrections as test material

**SPADE: Synthesizing Data Quality Assertions for LLM Pipelines.** Shankar, Parameswaran et al.,
VLDB 2024 (arXiv 2401.03038). Generates assertions from *prompt version history* — the deltas
between successive prompt versions — on the argument that what a developer edits in reveals a
requirement they could not state upfront. Taxonomy of deltas: inclusion, exclusion, qualitative
assessment, count, format. Measured: 14 percent fewer assertions and 21 percent lower false
failure rate than the baseline, working from roughly 75 labelled examples per pipeline.
https://arxiv.org/abs/2401.03038 · https://www.vldb.org/pvldb/vol17/p4173-shankar.pdf
*Confidence: high, peer reviewed. Four of the six types in `what-to-mine.md` are adapted from it.
"Evidence" and "Order" are our additions and are named as ours there; neither appears in SPADE's
taxonomy, so "SPADE's six correction types" is not a thing anyone should say.*

**Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human
Preferences.** Shankar et al., UIST 2024 (arXiv 2404.12272). Names **criteria drift**: people
cannot finalise evaluation criteria before seeing outputs, and grading itself refines the
criteria. Direct quote from the paper: "it is impossible to completely determine evaluation
criteria prior to human judging of LLM outputs." Participants who graded before writing criteria
still drifted. https://arxiv.org/abs/2404.12272
*Confidence: high. This is the argument for scoping corrections rather than abstracting them,
and also the reason skill-creator's defer-the-assertions default is reasonable in general.*

## Sycophancy, and why the adverse pass comes first

**"AI just wants to be like a Golden Retriever and bring you back what will make you happy."**
Greg Kammerer, CFO, 61 Holdings, speaking at the Family Wealth Report Fintech Forum, New York,
13 April 2026. The countermeasure named alongside it: ask for the bear case first, separately,
before revealing your own view. That is exactly the ordering in Step 1 — list the corrections
before asking the user how the session went — and the reason `argues_against` is a required
field rather than an optional one.
*Confidence: high that the quotation and attribution are correct; it is a practitioner
observation at a conference, not a measurement. Quoted for the mechanism, not as evidence of a
rate.*

## The failure modes behind the requirements

**How Many Instructions Can LLMs Follow at Once? (IFScale).** Jaroslawicz et al., July 2025
(arXiv 2507.11538), 20 models, up to 500 keyword-inclusion instructions. Accuracy is near perfect
to roughly 150 instructions, then degrades: at 500, Gemini 2.5 Pro 68.9 percent, o3 62.8 percent,
Grok-3 61.9 percent, Claude 3.7 Sonnet 52.7 percent. Errors shift overwhelmingly toward
**omission** as density rises. Omission-to-modification ratios at 500 instructions span roughly 5
to 35 depending on the model — grok-3-beta 5.58, o3 6.27, up to llama-4-scout at 34.88, which the
paper singles out as an extreme rather than the norm. Primacy
bias peaks at moderate density, so later instructions are dropped first.
https://arxiv.org/abs/2507.11538 · https://distylai.github.io/IFScale/
*Confidence: high for the degradation curve. The models tested are older than current frontier
models, so treat the absolute numbers as dated and the direction as durable. This is why an
unearned Never line is not free.*

**Honest Lying: Understanding Memory Confabulation in Reflexive Agents.** arXiv 2605.29463, 2026.
Reflection-based agents write "confident but incorrect interpretations of the task" into memory
and reuse them across trials despite contradictory evidence. Measured frozen-memory rates: 82
percent of WebShop environments and 32 percent of ALFWorld environments under binary pass/fail
feedback, falling to 17 percent on HumanEval where unit tests name the exact failing assertion.
In 16 frozen ALFWorld environments, 0 of 121 reflections mentioned the correct target object.
https://arxiv.org/html/2605.29463v1
*Confidence: medium. Recent, and the environments are agent benchmarks rather than professional
document work. The mechanism is the relevant part: a specific failure signal beats a
self-authored interpretation of the failure. That is the case for keeping quotes verbatim.*

## The existing public tools

**BayramAnnakov/claude-reflect.** A self-learning system that captures corrections, positive
feedback and preferences during a session and syncs them to CLAUDE.md and AGENTS.md. Hooks queue
corrections to a JSON queue; `/reflect` applies them. Good: the correction-pattern detectors
("no, use X", "actually", "X not Y", explicit "remember:") and the routing between global,
project and machine-local destinations. Missing: no stop rule for an empty queue, no eval or
assertion output, no distinction between a verbatim quote and a summary, no deduplication or
conflict resolution between contradictory learnings. Checked August 2026; v2 added
`/reflect-skills`, which mines session history for repeating tasks. Re-read the repo before
repeating any of this.
https://github.com/BayramAnnakov/claude-reflect

**aviadr1/claude-meta.** Meta-rules plus a reflection prompt: "Reflect on this mistake. Abstract
and generalize the learning. Write it to CLAUDE.md." Good: the anti-bloat meta-rules, and the
insistence that a human decides what is worth keeping. The instruction to *abstract and
generalize* is the point of disagreement — generalising from one instance is exactly what the
criteria-drift finding warns against, and this skill scopes each correction instead.
https://github.com/aviadr1/claude-meta

**Various `/reflect` slash commands** in community Claude Code configurations do the same job in
one paragraph. All of them target persistent memory files. None of them produce eval cases, and
none of them stop when there is nothing to learn.

*How this skill differs, stated plainly: it refuses to run on a clean session, it keeps the
user's exact words rather than the model's summary of them, it emits an eval case with a written
assertion alongside every prohibition, it scopes each correction before generalising it, and it
hands the material to the maintained authoring skill rather than writing a rules file itself.*

## The platform rules

**Agent Skills specification** — frontmatter allowlist, the 1024-character description limit, the
name constraints. https://agentskills.io/specification

**Anthropic skill-authoring best practices** — including the guidance that Claude under-triggers
skills and descriptions should be a little pushy.
https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices

**Authoring Agent Skills: A Software-Engineering Approach**, arXiv 2607.25032, July 2026.
Prescriptive rather than empirical — no measured results. Recommends writing evaluations before
the skill: "Run the model on representative tasks without the skill and record where it fails or
lacks context." That is the same claim this skill makes, arrived at from the other direction.
https://arxiv.org/html/2607.25032v1
*Confidence: medium. Guidance, not evidence.*

**The 200-character description claim, resolved.** The specification, the reference validator
(`MAX_DESCRIPTION_LENGTH`) and every installed skill use or permit **1024**; `xlsx` ships 948. The
200 figure comes from claude.ai product documentation describing the in-UI "Create skill" form
field, not uploaded frontmatter, and `short_description` is not in the frontmatter allowlist.
*Confidence: high. 1024 is the limit. Write to 500-650 anyway — that is a listing-budget
decision, not a spec one.*

**The listing budget.** The whole skill listing is injected into every query and capped at roughly
1 percent of the model's context window; when it overflows, Claude Code shortens or drops
descriptions starting with the least-invoked skills, which strips the keywords needed to match a
request. Anthropic's 17 shipped skills total 7,616 characters of name plus description, averaging
448. https://code.claude.com/docs/en/skills
*Confidence: high for the mechanism, documented. The 448 average is measured from the shipped
`anthropics/skills` repository.*
