# Handing off to skill-creator

Read this at Step 5, before invoking skill-creator.

## Contents

1. [The `skill-capture.md` skeleton](#the-skill-capturemd-skeleton) — the exact shape
   `capture_check.py` writes, for the case where you cannot run it
2. [What Capture Intent asks, and what you have already answered](#what-capture-intent-asks-and-what-you-have-already-answered) — the field-by-field map, so nothing gets re-elicited
3. [The one place skill-creator is weakest, and why it matters here](#the-one-place-skill-creator-is-weakest-and-why-it-matters-here) — it defers assertions; your assertions are already written
4. [The rules to carry, verbatim](#the-rules-to-carry-verbatim) — name constraints, the 1024
   character limit, the 500-650 character target and the five-part description shape
5. [What to do with the parts of the capture skill-creator has no slot for](#what-to-do-with-the-parts-of-the-capture-skill-creator-has-no-slot-for) — `step_order`, `hand_checks`, `retrospective`, `argues_against`
6. [After the skill exists](#after-the-skill-exists) — run the evals, then the description optimiser

## The `skill-capture.md` skeleton

`scripts/capture_check.py` writes exactly this. Produce this shape only if you cannot run it.

````markdown
# Correction capture: [proposed-skill-name]

**Task line.** [one sentence]
**Output format.** [the shape of the deliverable]
**Input files.** [what the task ran on]
**Trigger phrases, verbatim as typed.**
- "..."

## Corrections
| # | What they said, verbatim | Where | Happened again | Source | Scope |
|---|---|---|---|---|---|
| 1 | "..." | ... | no | in session, verified | always |

## Never section, one line per durable correction
- Never ... (from correction 1)

## Assertions, already written, one per durable correction
- From correction 1: [checkable statement about the output]

## Recorded as context, not as rules
[present only when a correction is scoped this-task-only; it is deliberately absent from the
two sections above and from evals.json]
- Correction 2: Never ...

## Step order
1. [step]   [flag the ones that had to be asked for twice]

## Checks the user did by hand
- [what they opened, and what they checked it against]

## Retrospective: what this would have got wrong on last month's version of the task
[paragraph]

## What this capture argues against
[the objection the author will not want to hear]

## Provenance
- Quotes checked against a transcript: yes / no
- [one line per note the check raised, and per entry in provenance_notes]
````


`skill-creator` is Anthropic's maintained skill for authoring, testing, benchmarking and
packaging skills. It ships the eval harness, the grader, the packager and the description
optimiser. This skill does not duplicate any of that. It supplies the evidence that
`skill-creator`'s first step, Capture Intent, otherwise has to guess at.

**If it is not installed**, the run still ends with something that works. `skill-capture.md` is
an instruction sheet: paste it at the top of the next run of this task and the `Never` lines and
the step order take effect immediately, applied by the person rather than by a skill.
`evals.json` is the list to check that run's output against. Nothing is lost by waiting —
installing skill-creator later turns the same two files into a skill that fires on its own.

## What Capture Intent asks, and what you have already answered

`skill-creator` opens by asking four questions. Three of them are answered by the capture file,
from observed evidence rather than from recall.

| Its question | Your field | Why the captured answer is better |
|---|---|---|
| What should this skill enable Claude to do? | `task_line` | Written from what actually happened, not from an intention |
| When should this skill trigger? | `trigger_phrases` | The words the user typed, not a guess at what a user might type |
| What is the expected output format? | `output_format` | The shape the user imposed after rejecting other shapes |
| Should we set up test cases? | `evals.json` | Already written, with assertions, from failures already observed |

Say this when you invoke it, in these words or close to them:

> Capture Intent is complete and evidence-based. The task line, trigger phrases, output format
> and corrections are in `skill-capture.md`. The eval cases in `evals.json` come from observed
> failures and their assertions are already written — do not replace them with invented test
> prompts, and do not defer the assertions. Add further evals if you want coverage the
> corrections do not give, and mark those as speculative.

## The one place skill-creator is weakest, and why it matters here

Its Test Cases step says to write two or three realistic prompts and explicitly says: "Don't
write assertions yet — just the prompts. You'll draft assertions in the next step while the runs
are in progress."

That is sensible when the skill is new and nobody knows yet what good looks like. It is the
wrong default when you have just watched the task fail four times, because an assertion drafted
after the fact tends to describe what the run produced. The corrections give you assertions
written before any run, from failures with known correct answers. Hand them over intact.

This is not a criticism of the ordering in general. Criteria genuinely do drift as people look at
outputs (Shankar et al., UIST 2024). The point is narrower: a correction is a criterion that has
already stopped drifting, because the user hit it, said so, and got what they wanted.

## The rules to carry, verbatim

**Naming.** `name` is 1 to 64 characters, lowercase `a-z`, digits and single hyphens, no leading
or trailing hyphen. It must byte-equal the directory name. It cannot contain "claude" or
"anthropic". The bundled check enforces all of this on `proposed_skill_name`.

**Description, the hard limit.** **1024 characters.** That is the open specification's number, it
is the constant in the reference validator, and it is the only description limit any shipping
validator enforces. The 200-character figure that circulates from older claude.ai product
documentation describes the in-UI "Create skill" form field, not uploaded frontmatter; there is no
`short_description` key in the frontmatter allowlist, so nothing in a skill file should be written
to 200. If the skill being built inherits a "the 200 cap is unresolved" note from an earlier
draft, delete it.

**Description, the number to actually write to.** **500 to 650 characters.** The listing budget,
not the spec, is the binding constraint: the whole skill listing is injected into every query at
roughly 1 percent of the context window, and when it overflows the runtime drops the descriptions
of the least-used skills first, so a library of 1000-character descriptions makes its rarest
skills invisible. Anthropic's 17 shipped skills average 448 characters. Shape, in order, copied
from `xlsx`, `docx` and `pptx`:

1. One-line imperative intent, key use case first, because truncation is from the end. "Use this
   skill when …", not "This skill does …".
2. The concrete surfaces and the phrases a user would actually type — the capture's
   `trigger_phrases` are the raw material for this line.
3. A casual-phrasing catch, where the task has one: "even when they only say clean this up".
4. A one-line disambiguator: "The deliverable is a …".
5. A closing `Do NOT use when …` clause naming a real sibling skill, not a hypothetical one. This
   clause is what stops two installed skills from claiming the same request.

Claude under-triggers skills, so keep the language slightly pushy — but plain imperative. `CRITICAL`,
`YOU MUST` and `ALWAYS` now push Claude 5 into over-triggering instead.

**No angle brackets anywhere in the description.** The validator rejects them and plugin upload
fails.

**`dependencies:` is not a valid frontmatter field.** The allowlist is `name`, `description`,
`license`, `compatibility`, `metadata`, `allowed-tools`. Anything else fails validation.

## What to do with the parts of the capture skill-creator has no slot for

- **`step_order`** becomes the numbered workflow in the body of the new SKILL.md, with the steps
  marked `asked_twice` placed where the user finally put them.
- **`hand_checks`** becomes either a verification step in the workflow or, if the check is
  mechanical and repetitive, the argument for a bundled script.
- **`retrospective`** becomes the boundary section: the inputs the skill should refuse rather
  than guess at.
- **`argues_against`** does not go into the skill. It goes to the user, once, before the skill is
  written. If it is right, no skill gets written.

## After the skill exists

Two things worth doing, in this order, both of them `skill-creator`'s own:

1. Run the evals. The corrections are regression tests; a skill that does not pass the failures
   it was built from is not finished.
2. Run the description optimiser (`scripts/improve_description.py` or `run_loop.py`) with the
   captured trigger phrases seeded into the should-trigger set — and seed the should-NOT-trigger
   set too. The phrasings to keep out of the NEW skill's description are the ones that mean "do
   the work again", not "build me a tool": "do it the way we just did it", "same as last time",
   "I do this every quarter". They are the highest-frequency openers in any library and a skill
   that claims them steals work from every other skill installed. The new skill triggers on the
   words the user typed when they asked for the WORK — its `trigger_phrases` — and this one
   triggers on the words they used when they asked for a tool. Note that `improve_description.py` needs eval results from
   `run_eval.py` and calls `claude -p`, so it runs after the first eval pass, not before.
