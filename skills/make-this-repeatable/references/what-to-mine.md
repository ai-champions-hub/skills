# What to mine, and what each signal becomes

Read this when the conversation is long, when the corrections are implicit rather than stated,
or when you are unsure whether something counts.

## Contents

1. The six kinds of correction
2. Phrasings that signal a correction
3. What is not a correction
4. Turning a correction into an assertion
5. Ordering defects
6. Hand checks
7. The retrospective question
8. When the capture argues against building the skill

---

## 1. The six kinds of correction

Four of these six are SPADE's (Shankar et al., VLDB 2024), a study of prompt version histories
which found that what a person edits into a prompt over successive versions falls into a small
number of types — inclusion, exclusion, count and format among them. Evidence and Order are
ours, added because they are the two that recur most in document work.

| Type | What the user is fixing | Example prohibition | Example assertion |
|---|---|---|---|
| **Inclusion** | Something required was missing | Never drop a channel because its spend was flat; list it under No change | Every channel in the input appears in the output, including the unchanged ones |
| **Exclusion** | Something present should not have been | Never restate a vendor's characterisation of its own performance outside quotation marks | No evaluative adjective about performance appears outside a quotation |
| **Evidence** | A claim arrived without its source | Never characterise what a document says without the quoted sentence and the file it came from | Every claim is followed by a quoted sentence and a named source |
| **Format** | Right content, wrong shape | Never return prose where the user supplied a table | The output is a table with the columns the user named |
| **Count** | Too long, too many, too few | Never exceed one page; cut the least load-bearing row, not the evidence | The output fits one page |
| **Order** | Right parts, wrong sequence | Never lead with a summary; the breaches come first | The first section is headed Breaches, before any summary |

Evidence corrections are the ones worth most in a professional setting and the ones most often
recorded as a vague style note. "Give me the actual sentence" is not a preference. It is a
verification rule, and it converts cleanly into an assertion.

## 2. Phrasings that signal a correction

High confidence, treat as a correction:

- "no," / "actually" / "that's not what I meant" / "I said X not Y"
- "X, not Y" as a bare contrast
- "you dropped" / "you missed" / "where is"
- "don't" / "stop" / "I don't want"
- a rejected tool call or a reverted edit
- the user pasting back the model's own output with parts deleted

Medium confidence, ask before recording:

- "can you also" — usually scope, occasionally a correction
- "hmm" / "that's interesting, but"
- a second attempt at the same request with more detail. The added detail is the correction;
  quote the added detail, not the whole message.

Low confidence, do not record without asking:

- silence followed by a different request
- the user rewriting the output themselves and moving on. Ask what they changed. It is often
  the most valuable correction in the session and it never got typed. Record it as an ordinary
  correction with `"source": "silent-fix"`, quoting what they tell you they changed; the check
  keeps that quote and marks it unverified instead of hunting for it in the transcript.

## 3. What is not a correction

- **A self-correction by the model** before the user saw it. No intervention, no rule.
- **A new requirement.** Scope arriving late. It goes in the task line.
- **A restatement of a correction already recorded.** Increment `repeat` to true; do not add a
  second entry. Two near-identical prohibitions dilute each other and the check rejects them.
- **A preference expressed about a different task.** Note it and leave it out.
- **An environment failure.** A file that would not open is not a rule; it is a precondition,
  and it belongs in the skill's first step as a check.

## 4. Turning a correction into an assertion

An assertion is a statement about the **output**, verifiable by someone who was not in the room,
in under a minute. Write it about the artefact, never about the process.

| Weak | Strong |
|---|---|
| "The model quotes properly" | "Every claim about what a document says is followed by a quoted sentence and a named source file" |
| "The output is complete" | "Every file in the input folder appears in the output, including under No change" |
| "The tone is right" | "No evaluative adjective about performance appears outside a quotation" |
| "It follows the structure" | "The first section is headed Exceptions, before any summary" |

Test each one by asking: could a hallucinated but well-formed output pass this? If yes, tighten
it. `skill-creator`'s own grader flags exactly this defect — an assertion that checks presence
rather than correctness.

If a correction genuinely cannot be turned into a checkable statement about the output, it is a
matter of taste. Record it in `output_format` as a style note and do not give it a `Never` line;
an untestable prohibition takes up instruction budget and nothing will ever detect its breach.

## 5. Ordering defects

Anything the user asked for twice is an ordering defect until proven otherwise. The first
request was understood and complied with in the wrong place, which is why it had to be repeated.

Record it in `step_order` with `asked_twice: true` and place the step where the user finally put
it. In the generated skill this becomes a numbered step rather than a prohibition — an ordering
rule expressed as a `Never` line ("never put the summary first") is weaker than the same rule
expressed as step 1 of a sequence, because the model reads the sequence while planning and reads
the prohibitions while checking.

## 6. Hand checks

What the user verified themselves is the most under-recorded signal in any session. It tells you
two things:

1. **What they do not trust.** That is where the skill needs either an instruction to show the
   working, or a script.
2. **What the accepted evidence is.** "Checked the spend figure against the platform's own
   export", "checked the yield against the run sheet" — each names the authoritative source for
   that number. Put the source in the capture; the next run should cite it without being asked.

Record what they opened and what they compared it against. Do not record the outcome as
validation of the output.

## 7. The retrospective question

Ask, and answer in the capture: **what would this have got wrong on last month's version of this
task?**

It is the only cheap generalisation test available. The run you just watched is one sample, and
rules fitted to one sample are indistinguishable from rules that work. Common answers:

- the input arrived in a different format, or as a scan with no text layer
- a document was missing entirely and the skill has no instruction for absence
- a heading was renamed, and a rule keyed to the heading breaks
- the volume was three times larger and the one-page limit forces different cuts
- a person named in the rule has left

Each answer is either a step the skill needs or a boundary the skill should refuse to cross.

## 8. When the capture argues against building the skill

Write this section honestly. The signals that a skill is the wrong artefact:

- **All the corrections are about tone or format.** That is a profile or style preference applied
  across every task, not a skill for one task.
- **Two corrections contradict each other.** Something changed mid-session, or two people were
  in the conversation. Resolve it before encoding either.
- **The workflow is one step.** A skill adds an activation decision and a context load to
  something the model already does. Simple one-step tasks often do not trigger a skill at all.
- **The corrections are all about a specific document.** They will not survive next month.
- **Only one correction, scoped `this-task-only`.** There is nothing durable here yet. Save this
  capture as `capture-1.json` and stop. When the task recurs, run the skill again and merge them:

  ```bash
  python3 "$SKILL_DIR/scripts/capture_check.py" capture-2.json --merge capture-1.json --out ./
  ```

  `SKILL_DIR` is this skill's own directory, as in Step 4 of SKILL.md; the two capture files are
  in your working directory. Corrections whose prohibitions appear in both are promoted to
  `repeat: true` and are the durable ones. Everything appearing once survives as itself, still
  unproven.
