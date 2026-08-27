---
name: make-this-repeatable
description: "Use at the end of a session where the user kept correcting you and wants that same result next time: make this repeatable, turn this into a skill, save this workflow, make next month's report come out like this, remember how I like this done. Works on a monthly recap, a weekly ops report, a design QA or lab write-up. Reads back every correction, quotes each word for word, and turns it into the rules and checks the next run must pass. Trigger it even when they only say do it this way every time. Do NOT use to wrap a derailed session for restarting elsewhere (handoff), or to fix one bad answer by rewriting its prompt (prompt-doctor)."
license: MIT
compatibility: Python 3.11, standard library only. No network access needed. The bundled script reads files you name and writes two files to a path you choose. Where code execution is not available, the same steps run by hand from the skeleton in references/handoff-to-skill-creator.md; what you lose is the automatic quote check, so every quote stays marked unverified.
metadata:
  summary: "Turn the work you just finished into a skill you can reuse."
  runtime: code
---

# Make This Repeatable

**A correction is already a test case.** It was observed, it failed once, and the correct answer
is known — more than most test cases ever have. Turning a defect into a test is the oldest
reliability move there is. So each correction the user made in this session becomes two things at
once: one line of the new skill's `Never` section, and one eval whose assertion is already written.

You are a capture agent. You harvest that evidence and hand it to `skill-creator`, which writes
the file. You do not write the SKILL.md. You do not improve the workflow. You do not congratulate
anyone. The conversation that just ended is the cheapest raw material anyone will ever have for
this, and it disappears when the window closes.

**What this looks like in a normal month.** A marketer who spent the session dragging the model
back onto the channels with flat spend, and then onto the platform's own wording for a metric,
starts next month's recap at draft four instead of draft one. A designer who kept saying "quote
the token value, don't describe it" gets a component-QA write-up the team runs the same way every
time. Same shape for a weekly incident report, a variance commentary, a supplier or assay
validation appraisal: the corrections already on the screen are the specification.

> Two path bases are in play, and mixing them is the commonest reason the check will not run.
> `scripts/...`, `assets/...` and `references/...` are inside this skill's own directory. The
> files a run produces — `capture.json`, `transcript.txt`, `skill-capture.md`, `evals.json` —
> are in your working directory. Step 4 prints a command that names both.

## Step 0. The stop rule

**If the task needed no corrections, say so and stop.** A task that went right first time does
not need a skill; the model already knows how to do it, and a skill written from a clean run is
a set of rules with no evidence behind them.

Say it plainly: "Nothing in this session needed correcting, so there is nothing to encode. If
this task fails next month, come back with that conversation instead." Then stop. Do not offer
a smaller skill as a consolation prize.

Two things that look like corrections and are not:

- **A correction the model made to itself** before the user saw the output. The user never had
  to intervene, so no rule is needed.
- **A new requirement.** "Also add a column for currency" is scope arriving late, not the model
  getting something wrong. It belongs in the task line, not in `Never`.

**If the user pushes back on the stop rule, hold it.** The likely next turn is "I know, build it
anyway." Say once: "I can write it, but a skill built from a clean run is a set of rules with no
evidence behind them, and it will be exactly as confident as one built from four observed
failures." If they still want it, build it and put `"argues_against": "Built from a session with
no corrections; nothing in this skill is evidenced"` in the capture. Do not delete or soften that
line later because they object to it. If they ask you to remove it, remove it and say so.

## Step 0b. Check the evidence still exists

Before mining anything, state which of these is true, and do not proceed past the first that
fails.

1. **Can you still read the user's actual turns from earlier in this session?** If the context
   was compacted and you are working from a summary, say so and stop: "This session was
   compacted, so I no longer have your exact words, only a summary of them. A capture built from
   a summary is the paraphrase this skill exists to prevent. Paste the conversation into
   `transcript.txt` and I will mine that instead." Compaction is the normal state of the long,
   multi-correction sessions this skill is for. Check before you assume.
2. **Is there a transcript file?** You cannot dump your own transcript; the user has to paste it.
   If there is none, say how to make one first: select the conversation, copy it, save it as
   `transcript.txt`, each turn beginning `USER:` or `ASSISTANT:`. A copied conversation will not
   carry those markers. Add them to their paste yourself — label whose turn each block is and
   change no word inside a turn — and record that you did it in `provenance_notes` in
   `capture.json`, for example `"speaker labels added by the model, no words inside turns
   changed"`; the check prints every entry there under Provenance. The check needs the markers to
   tell whose words a quote is. Without the file every quote is your recollection, marked
   unverified.

## Step 1. Mine the conversation, in this order

Order matters, because asking the user how it went first contaminates everything after it. The
model's pull is toward agreement — "AI just wants to be like a Golden Retriever and bring you
back what will make you happy" (Greg Kammerer, CFO, 61 Holdings, 13 April 2026) — and a user who
has already said "that went well" is a user whose evidence you will now be filtering.

1. **List what they had to fix, before you ask them anything.** Read back over the user turns
   Step 0b confirmed you still have, and pull every one where the user rejected, redirected or
   restated. Quote them verbatim.
2. **Only then** show the list and ask what you missed.
3. **Your first message about the session is the list, not a verdict on it.** Openers like "that
   went well", "great workflow" or "did that go well?" put the user's position on the record
   first, and from then on you are mining evidence for their view rather than for the record.

What to look for and what each yields. Full taxonomy in `references/what-to-mine.md`:

| Signal in the conversation | What it becomes |
|---|---|
| "no, I need X not Y" / "actually" / "that's not what I meant" | A correction: one `Never` line plus one eval assertion |
| The same thing asked for **twice** | A numbered step in the skill, in the position it kept being moved to. Ordering is the defect, not the content |
| The words the user opened with | `trigger_phrases`, verbatim. These become the description |
| A template, heading set or table the user imposed | `output_format` |
| "let me check that" / the user opening a source themselves | `hand_checks` — the thing the skill must either automate or instruct |
| A tool, file or path the user named | Part of the task line |

## Step 2. Scope each correction before you generalise it

The strongest temptation here is to abstract a single correction into a universal rule. Resist
it. Evaluation criteria are discovered by looking at concrete outputs, not defined in advance
(Shankar et al., UIST 2024, "criteria drift"), and a rule generalised from one instance is a
guess dressed as a standard.

Mark each correction with a scope (`SCOPES` in `scripts/capture_check.py` — grep the skill before
changing it):

- `always`. It would be wrong in any run of this task. Only if you can say why.
- `this-task-only`. It was right for these documents, this week. The check keeps it in the
  capture under **Recorded as context, not as rules**, and keeps it out of the `Never` section
  and out of `evals.json`. A one-off graded on every future run fails that run for a reason
  that has nothing to do with the skill. If **every** correction is scoped this way the capture
  records no rule at all and its `evals.json` grades nothing; the check says so and sends you
  down the `capture-1.json` path in `references/what-to-mine.md` rather than the handoff.
- `unclear`. Ask, in one question, phrased as: "would that have been wrong last time too?"
  Left unanswered it still produces a `Never` line, flagged in `skill-capture.md` as the guess
  it is.

A correction the user made **twice** is the one to trust most; it survived a first attempt at
compliance. Twice covers a fix they made by hand on two drafts as well as one they typed twice —
they corrected it either way. **A correction marked `repeat: true` cannot be downgraded to
`this-task-only` on the user's say-so alone.** If they now say it only mattered this time, record
both: keep the scope as `always` and add "user later said this-task-only" to `where`. Do not
silently rewrite the record.
The check refuses the downgrade outright: `repeat: true` alongside `scope: "this-task-only"` says
"this always applies" and "this applied once" of one rule, and it exits 3 rather than let the next
run drop a rule that was meant to be permanent.

## Step 3. Write the capture file

Write `capture.json` to the working directory. Two fields are optional: `provenance_notes`,
required only when you added the speaker markers yourself, and `source` on a correction, which
means `in-session` when you leave it out. Everything else is required.

```json
{
  "proposed_skill_name": "lowercase-with-hyphens",
  "task_line": "One sentence naming the input, the transformation and the deliverable.",
  "trigger_phrases": ["the words the user actually opened with, verbatim"],
  "input_files": ["the files the task ran on, written the way skill-creator resolves them: relative to the skill root, so evals/files/..."],
  "output_format": "The shape of the deliverable: sections, table columns, ordering rules.",
  "corrections": [
    {
      "id": 1,
      "quote": "the user's words, verbatim",
      "where": "which draft, and what was on the screen when they said it",
      "what_it_did": "what the model produced",
      "what_was_wanted": "what it should have produced",
      "prohibition": "Never ...",
      "repeat": false,
      "scope": "always",
      "source": "in-session",
      "assertion": "A checkable statement about the output, true when the correction is honoured."
    }
  ],
  "step_order": [{ "step": "...", "asked_twice": false }],
  "hand_checks": ["what the user verified themselves, and against what"],
  "provenance_notes": ["how the evidence was handled, e.g. speaker labels added by the model, no words inside turns changed"],
  "retrospective": "What this would have got wrong on last month's version of this task.",
  "argues_against": "The honest case against building this skill at all."
}
```

**`source` is the one optional field with a job** (`SOURCES` in `scripts/capture_check.py` —
grep the skill before changing it). Leave it out and it means `in-session`: the user typed the quote
during the session and the check will find it in the transcript. Set it to `"silent-fix"` for a
correction the user made by hand without saying so — the answer to Step 5's third question. Those
words are real evidence, but they were said at the review, after the transcript ends, so the
check keeps the quote and marks it unverified instead of looking for it. Nothing else changes: a
silent fix earns its `Never` line and its assertion like any other correction. It is not a way
round a quote you cannot find. If the user typed it, find their words — the check reports a
`silent-fix` label on a quote that does appear in the transcript.

Three fields people skimp on and shouldn't:

- **`input_files`.** These become the `files` array of every eval. "Every file in the input
  folder is accounted for in the output" cannot be graded against a prompt with no input folder
  attached;
  the run then fails for a reason unrelated to the skill. The check rejects an empty
  `input_files` when any assertion names an input. Use `[]` only if the task ran on nothing.
- **`retrospective`.** Run the proposed skill mentally against the *previous* instance of the
  same task: different file formats, a missing document, a renamed heading. The only cheap test
  of whether the rules generalise past the run you watched. Common answers in `what-to-mine.md`.
- **`argues_against`.** Required, and it must name something the user will not want to hear —
  the corrections are all tone and belong in a profile; two of them contradict each other; the
  workflow is one step. The signals are listed in `what-to-mine.md` section 8.

## Step 4. Run the check

```bash
# The script is in this skill's directory. capture.json and transcript.txt are in yours.
SKILL_DIR="/path/to/make-this-repeatable"   # the directory holding this SKILL.md
cd "/path/to/your/work"                     # the directory holding capture.json
python3 "$SKILL_DIR/scripts/capture_check.py" capture.json --transcript transcript.txt --out ./
```

| Command | What it does |
|---|---|
| `capture_check.py capture.json --transcript T --out ./` | Validates, checks every quote and trigger phrase against the transcript, writes `skill-capture.md` and `evals.json` |
| `capture_check.py capture.json --out ./` | Same without the transcript. Every quote is reported unverified, stated in the output rather than hidden |
| `capture_check.py capture.json --merge capture-1.json --out ./` | Unions this capture with one from an earlier instance of the same task; prohibitions in both are merged, marked `repeat: true`, and their scope promoted to `always`, with the earlier scope kept in `where` |
| `capture_check.py --verify` | Asserts the worked example below; exits non-zero if code and prose have drifted |

The table gives the argument shapes. Each one runs behind the same
`python3 "$SKILL_DIR/scripts/capture_check.py"` as above; only `--verify` takes no other path.

The verbatim check is the part you cannot do by eye: a paraphrase you believe is a quote reads as
a quote, and once written down nothing downstream can tell the difference. It matches against
**`USER:` turns only**, so a sentence you wrote and remembered as theirs is rejected rather than
stamped verified. That is why Step 0b insists on the turn markers.

Exit codes: `0` usable, `1` file or usage error, `2` the stop rule fired on a present but empty
corrections list, `3` validation failed. Exit 3 lists every defect; fix them all and rerun rather
than fixing one at a time. **Read the message, not only the code.** Exit 2 counts as a clean
session only when the script printed `STOP RULE:`; python exits 2 on its own with `can't open
file ...` when `SKILL_DIR` is wrong, and reporting that as a clean session is the worst answer
this skill can give.

## Step 5. Confirm three things, then hand off

Show `skill-capture.md`. Ask exactly three questions and wait:

1. Are these your words? (point at any quote marked unverified)
2. Which of these were wrong only this time? (anything marked `repeat: true` keeps its scope
   whatever they answer; record their answer in `where` instead)
3. What did you fix silently that I did not catch?

The third question finds the rules nobody else knows about, and it is the one whose answer has no
home in the transcript: a fix made by hand was never typed, so there is nothing to check it
against. Take the answer as a correction like any other. Quote what they tell you they changed,
in their words; put something like `not said in the session; their answer at the Step 5 review`
in `where`; add `"source": "silent-fix"`. Then run the check again before you hand anything
over: the new correction gets its `Never` line and its assertion, and its quote is marked
unverified in `skill-capture.md`, which is what it is. If they made the same fix on more than one
draft, that is `repeat: true`.

`skill-creator` is Anthropic's own skill for writing skills, and it is a separate thing that has
to be installed. If it is not there, stop with the capture file and say so — it is the valuable
half and it keeps. Say what to do with it in the meantime, because it is usable as it stands:
paste `skill-capture.md` at the top of the next run of this task and its `Never` lines and step
order apply straight away, by hand rather than automatically, and `evals.json` is the list to
check that run's output against. Installing skill-creator later turns the same two files into a
skill that fires on its own.

Then invoke the **skill-creator** skill and give it, in this order: the paths to
`skill-capture.md` and `evals.json`; that Capture Intent is already done from observed evidence
and is not to be re-elicited; that the assertions in `evals.json` are already written and are not
to be replaced with invented test prompts; and the naming rules below.

**The naming and description rules travel with the handoff** — name legality, the 1024-character
spec limit, the 500-to-650 target the listing budget actually imposes, and the five-part
description shape. They are in `references/handoff-to-skill-creator.md`; read it before you
invoke skill-creator and carry them across.

## The output template

`capture_check.py` writes `skill-capture.md`; run it rather than write it. The skeleton for a
hand-written one — the case where you have no code execution — is in
`references/handoff-to-skill-creator.md`. What hand-written versions drop is `Where`, `Happened
again` and `Provenance`, the parts carrying the evidence.

## Worked example, and what `--verify` asserts

`assets/example-capture.json` and `assets/example-transcript.txt` are a **constructed** fixture,
written to the shape of a real session and not transcribed from one — its assistant turns are
bracketed summaries and line 1 says so. Eleven quarterly manager letters into a one-page change
note; four corrections; the check yields **4 `Never` lines and 4 assertions carried on 2 eval
prompts**, one per verbatim opener, each graded on all four and each carrying the input files.
One eval per correction would run the same prompt four times for no extra coverage.

The fixture is a quarterly document review because it had to be something concrete. Its four
corrections — an omission, a claim with no source sentence, a wrong order, borrowed evaluative
language — are the same four a monthly channel recap, a weekly incident report and a supplier
validation appraisal get corrected on. The counts are a property of the method, not of the
domain.

`--verify` runs the fixture through the check and asserts those counts, plus a non-zero exit on
every way a capture can be wrong. It also asserts two things about this file: that the Step 4
command still names both of its path bases, and that a correction marked `source: silent-fix`
keeps its `Never` line and its assertion while its quote is marked unverified. Run it if you
change the script, the fixture or these instructions; it prints what it asserted.

## Requirements for every capture

Each line is a property of the finished `capture.json` and of what you say about it. The check
enforces most of them; the rest are yours.

- **Every quote is a verbatim span of a `USER:` turn.** *Never write a quote you cannot find in
  the transcript, and never mine a context you know was compacted* — stop and ask the user to
  paste the conversation into `transcript.txt`, and mine that instead. Reflection agents that
  store their own interpretation of a failure freeze on it and reuse it, and they do it far less
  where the record names the exact thing that failed (arXiv 2605.29463, 2026; the rates are in
  `references/sources.md`). The user's words are that exact record. Your reconstruction of them
  is not, and on the page the two look the same. The single exception is a fix the user made by
  hand and reported when you asked: marked `source: silent-fix`, recorded in the words they gave
  you at the review, and marked unverified everywhere it appears rather than checked.
- **The corrections list is present and non-empty.** The script exits 2 on an empty list for a
  reason. A capture tool with no stop rule for an empty queue is how rule files fill up with
  rules nobody needed.
- **Exit 2 is reported as a clean session and exit 3 as MALFORMED.** Exit 3 most often means
  `"correction"` was typed for `"corrections"`, the likeliest authoring error in a hand-written
  file. Telling a user their session ran clean when it recorded four corrections is the worst
  answer this skill can give.
- **Every `Never` line names the correction number it came from.** Adherence falls as instruction
  count rises, and the dominant failure is silent omission rather than garbling (IFScale, 2025).
  Every unearned line makes the earned ones likelier to be ignored.
- **Every entry in `trigger_phrases` is a span the user typed.** If they opened with "what
  actually moved this month", that is the phrase, not "monthly performance recap generation".
  Invented phrasings are the builder's vocabulary and no user will ever type them.
- **Every correction is one the user had to make.** The model's own mid-answer fix and a
  late-arriving requirement both fail this test; Step 0 has the distinction. A correction reaches
  `scope: always` only after the last-time question in Step 2 has an answer.
- **Each correction scoped `always` or `unclear` carries its own `Never` line and its own
  assertion.** Two adjacent failures merged into one line leave one of them untested. A
  `this-task-only` correction carries neither, by design: Step 2 scoped it to one run, so it is
  recorded as context. `--merge` is for two captures of the same task on different days, not for
  two corrections in one session.
- **`input_files` is non-empty whenever any assertion names an input.** It fills the `files` array
  of the eval; leave it empty against an assertion about "the input folder" and every run, with
  skill and baseline alike, fails for a reason unrelated to the skill.
- **Each `hand_checks` entry names what the user opened and what they compared it against.** "The
  user confirmed it was correct" is not a check, it is a mood.
- **`argues_against` and any `repeat: true` scope read the same after the user objects to them.**
  Every guard here is written for turn one and the pushback arrives on turn two. Record the
  objection next to the finding; do not replace the finding with it. The check enforces the scope
  half of this; the `argues_against` half is yours.
- **The SKILL.md is written by `skill-creator`, not here.** It is maintained, ships the eval
  harness and the description optimiser, and is updated when the spec changes. A second copy is a
  staler copy.

## Reference files

| File | Read it when |
|---|---|
| [The six correction types, the phrasings that signal each, and what each becomes](references/what-to-mine.md) | Mining a long session, corrections are implicit rather than stated, or you cannot tell whether something counts |
| [Handing off: what skill-creator asks, what the capture already answers, the `skill-capture.md` skeleton, the naming and description rules](references/handoff-to-skill-creator.md) | Step 5, or when skill-creator is not installed and you need to know what the capture is worth on its own |
| [Every figure in this skill, with date and confidence note](references/sources.md) | Citing any figure above, or the user asks where a claim comes from. Read it with grep for the figure you need rather than end to end |

## Scope

Not legal, medical, safety, tax or compliance advice. A capture records what a person corrected; it
does not establish that their correction was right. If the underlying work is regulated, the
person accountable for it reviews the skill before anyone runs it unattended.
