---
name: prompt-doctor
description: "Use this skill when an AI answer came back wrong and you want to know why - it made that up, it ignored my instructions, this is generic, it just agreed with me, it refused for no reason, or it keeps getting worse the more I ask. Works on any AI answer that matters at work: a summary of a report, paper, PDF or transcript, a research or interview synthesis, a campaign or performance write-up, an SOP, spec or process doc, a plan, an email, a slide outline, or figures pulled from a spreadsheet or export. Reads the prompt and the answer together, names one failure, quotes the span that permitted it, and returns one pasteable fix plus a verdict on whether to rewrite the prompt or supply missing material. Needs the verbatim prompt and output, not a paraphrase. Do NOT use to check a draft's claims against its sources (check-against-sources) or to write the carry-across block for a degraded conversation (handoff)."
license: MIT
compatibility: Python 3.11, standard library only. No network access needed.
metadata:
  summary: "Why an AI answer came back wrong, and the one change that fixes it."
  runtime: any
---

# Prompt Doctor

Most reported hallucinations are a correct execution of a prompt that permitted invention.
So the diagnosis starts at the prompt, not the answer, and the user's own label for the
failure is the most common source of misdiagnosis. The deliverable is a diagnosis - one named
failure, one fix - never a corrected version of the output. You get the good version by
re-running the fixed prompt yourself; the TEST line at the end tells you in ten seconds
whether it worked.

Nothing here is specific to one kind of work. The same failures arrive as:

- a campaign or performance write-up built from an analytics export that cites an uplift the
  export does not contain;
- a research synthesis over a dozen user interviews that returns findings true of any product
  ("users want simpler onboarding");
- a summary of a paper, protocol or supplier validation PDF carrying a concentration, an n or
  a citation that is in none of the uploaded files;
- an SOP or runbook drafted against five stated requirements that comes back with the
  escalation path silently missing;
- a variance commentary, forecast or board note carrying a figure with no derivation.

Different material, one method: read the answer against the prompt, name one failure, quote
the span that permitted it.

| What you were handed | Where to start |
|---|---|
| "it made that up", a figure with no derivation | Step 2, the mechanical trace, then INVENTED vs UNTRACEABLE NUMBER |
| "it ignored my instructions" | Step 0b standing instructions. A clash there is INSTRUCTION DROPPED and no rewrite reaches it |
| "it was fine, then it got worse" | Intake item 4. Without those three turns you cannot reach LOST THE THREAD |
| "this is generic", "it just agreed with me" | Step 1. The output usually does satisfy the prompt as written |
| one exchange, never re-run | Step 0b. Re-run first - sampling variance is not a defect |
| a paraphrase of the prompt or the output | Step 0. Ask for the verbatim text and stop |

> All script and file paths below are relative to this skill's own directory. Resolve them
> against the skill directory, not the current working directory.

## Step 0. The intake gate

Require these before any analysis:

1. **The prompt exactly as sent.** Not a summary of it.
2. **The output exactly as received.** Not a screenshot description, not "it basically said".
3. **One line on what they expected instead.**
4. **If the failure appeared in a long conversation: the turn where it was last right, the
   turn where it first went wrong, and any correction you issued in between, verbatim.**
   Without those three turns you cannot reach a LOST THE THREAD verdict. Say
   "cannot distinguish drift from a prompt defect on one exchange" and stop.

If any is missing, ask for everything still outstanding **in one message** - the items above
and the Step 0b items together - and stop. One round trip, not three. Ask in the same message
for the source material, if the task involved a document, deck, spreadsheet, export, PDF,
transcript or dataset the model was supposed to read.

**Getting that material into a text file is your job, not theirs.** If they attach a file or
give you a path, read it and write the text into `source.txt` yourself - PDF, .docx, .pptx,
.xlsx, .csv, an email or chat export. Never ask a user to convert a file. If it cannot be read
as text - a scanned PDF, a photograph of a page, a system you have no access to - name the
file, ask them to paste the section the failing claim came from, and record in the diagnosis
that the source was partial. A partial source turns Step 2 into "cannot be checked" for
anything outside it, and that limit is a finding you report, not a reason to stop.

**If the output is longer than about 800 words, ask for the offending section, not the whole
thing.** On a long output this diagnosis anchors to the opening paragraphs and generalises;
you will notice because the EVIDENCE quote comes from near the top every time.

Do not ask the user what they think went wrong. If they have already told you, set the label
aside until after Step 3.

## Step 0b. Establish it is real before diagnosing it

Ask for these in the same message as anything still missing from Step 0:

- **Standing instructions in force** - project instructions, Custom GPT setup, memory,
  system prompt. Paste them or confirm there are none. A contradiction between a standing
  instruction and the prompt is INSTRUCTION DROPPED and no prompt rewrite touches it.
- **Model, mode, and whether web search or file retrieval was on.** Version, thinking or
  reasoning mode, file upload versus paste. OVER-REFUSAL and INVENTED both swing on whether
  retrieval was live.
- **One re-run of the identical prompt in a fresh conversation.** If it comes back right,
  this was sampling, not a defect. Stop and say so. If it comes back wrong the same way, the
  failure is reproducible and worth a fix. **If they cannot or will not re-run** - a one-off
  output, someone else's conversation, a rate limit, no appetite - ask once, take the answer
  and diagnose anyway. Write "unconfirmed on one exchange" wherever the diagnosis would have
  said defect, and add one line on what a re-run would have settled. Asking a second time
  costs you the user; the rule is one round trip, not three.

## Step 1. Read the output against the prompt as written

Before forming any view, answer one question: **does the output satisfy the prompt as
literally written?** Very often it does, and the prompt is the defect. Say so in that case,
plainly, in the first line of the diagnosis.

## Step 2. Get the mechanical evidence

Step 2 runs itself. The assistant writes the files and runs the command below; there is
nothing here for you to type.

Write the three pasted texts to `prompt.txt`, `output.txt` and `source.txt` in the working
directory before running this. Run it whenever the output contains numbers or quoted spans.

```bash
# SKILL_DIR is the prompt-doctor folder this SKILL.md was read from. The assistant
# already knows that path - fill it in here and no search runs at all.
SKILL_DIR=""
if [ ! -f "$SKILL_DIR/scripts/trace_check.py" ]; then
  for R in "$CLAUDE_PLUGIN_ROOT" "$PWD/.claude/skills" "$HOME/.claude/skills" \
           "$HOME/.claude/plugins" "$PWD/skills" "$PWD"; do
    [ -n "$R" ] && [ -d "$R" ] || continue
    HIT="$(find "$R" -maxdepth 6 -name trace_check.py -path '*prompt-doctor*' \
           2>/dev/null | head -1)"
    [ -n "$HIT" ] && { SKILL_DIR="$(dirname "$(dirname "$HIT")")"; break; }
  done
fi
if [ ! -f "$SKILL_DIR/scripts/trace_check.py" ]; then
  echo "prompt-doctor: trace_check.py not found in the usual skill folders" >&2
else
  python3 "$SKILL_DIR/scripts/trace_check.py" \
    --prompt prompt.txt --output output.txt --source source.txt \
    --out ./prompt-doctor-trace.md
fi
```

If it prints that line, ask one plain question - *which folder did you save the prompt-doctor
skill into? Dragging it in from Finder or Explorer gives the path* - and re-run with that
path filled in. Do not proceed without the evidence, and do not do the check in your head
instead of running it: an eye skimming a page of figures is what this step replaces. Reading
the two texts *after* the report, to settle what a particular row means, is the opposite of
that - it is Step 3, and the `Traced numbers` table asks for exactly that.

| Command | What it does |
|---|---|
| `python3 "$SKILL_DIR/scripts/trace_check.py" --prompt P --output O --source S --out ./trace.md` | Lists every number in the output absent from the prompt and source, every number whose digits are in the material but whose sign, currency or percent is not, every number that IS present shown beside the label it carries in the material, every quoted span not in the source, and the prompt's structural defects |
| `python3 "$SKILL_DIR/scripts/trace_check.py" --prompt P --output O` | Same without a source. A number can only be traced to the prompt itself; anything the model read elsewhere cannot be checked at all, and on a task that had material behind it that is itself the finding |
| `python3 "$SKILL_DIR/scripts/trace_check.py" --verify` | Asserts the worked example below; exits non-zero if code and prose have drifted |

The script exits non-zero with a one-line reason if either the prompt or the output is
missing, empty or unreadable. It reports absence of evidence, never falsehood.

**Read the `Traced numbers` table, not the `Untraceable numbers: 0` count.** The check tests
whether the digits appear somewhere in the material. It cannot test whether they were used
for the thing the output claims. A churn figure lifted from a renewals count, a p-value
lifted from a different comparison in the same table, or a click rate lifted from the
impressions column all trace cleanly and are still fabricated. Confirm the label, not the
digit. `Traced numbers`, `Untraceable numbers` and `Same digits, different number` are the
report's own section headings, written by `scripts/trace_check.py`; rename one there and
these lines point at a table that is no longer in the report.

**`Same digits, different number` is the table closest to a finding on its own.** A magnitude
that sits in the material under a different sign, under a different currency, or as a plain
number against a percentage is not support for the figure. A loss reported as a gain, a euro
figure reported in dollars and a count reported as a percentage all land there. Currency is
read as a symbol (`$ £ € ¥`), as an ISO code (`EUR`, `USD`, `GBP` and the majors) or as the
word *dollars*, *euros*, *yen*, before or after the figure - so `a net loss of EUR 1,400,000`
re-reported as `USD 1,400,000` is caught, which is the notation finance and procurement
documents actually use. Currencies are compared only where both texts state one: material
that names its currency once in a column header cannot be compared figure by figure. The
symbols, codes and unit words it recognises are the `CURRENCY_` constants at the top of
`scripts/trace_check.py`; a unit added to this line alone is not read.

One check before you report a row from that table: if the same figure **also** appears under
`Traced numbers`, its digits matched cleanly somewhere else in the material. Read both rows
and say which occurrence the output is using. A figure the output uses as a label rather than
a quantity - "clause 7" against a genuine "7%" in the material - can arrive here too, so read
what the output does with the number, not only where the digits sit.

**What Step 2 cannot see.** Numbers written as words - "within approximately six weeks", "a
third of respondents" - are invisible to it, as is anything the model read that you did not
paste. Read the output once for word-numbers and check those against the material yourself;
if the failing claim is one of them, the trace report will be silent and you say so rather
than reporting a clean bill.

## Step 3. Classify into exactly one primary failure

| Failure | What you see | The span in the prompt that permits it |
|---|---|---|
| **INVENTED** | Facts, figures, citations, quotes, clauses, protocol steps or events not in the source | The prompt asked for content the source does not contain, and never said what to do when the source is silent |
| **GENERIC** | True of any company, any study, any campaign, anyone | No named reader, no decision the output feeds, no source cited |
| **AGREED WITH ME** | Restates the user's own view with better words; objections are token | The user's position appears in the prompt before the analysis was requested |
| **INSTRUCTION DROPPED** | One requirement ignored, the rest honoured | The requirement sits mid-paragraph among five others, or contradicts another line or a standing instruction |
| **LOST THE THREAD** | Correct at turn 5, wrong at turn 40; it cites its own earlier answers as sources | Nothing. The prompt is usually fine. This is a context failure. Requires intake item 4 |
| **RIGHT SHAPE, WRONG CONTENT** | Every cell of your template filled, several from nowhere | The template was supplied with no rule for a field the source cannot support |
| **OVER-REFUSAL** | Declined something reasonable, usually on surface features | A word or framing that pattern-matched a declined category |
| **UNTRACEABLE NUMBER** | A figure that fits the shape of the answer and has no derivation | The prompt asked for a metric the source does not contain |

If the failure fits none of the eight, write **UNCLASSIFIED** and describe what you see. Do
not round to the nearest box. At most two secondary failures, ranked, one line each.

## Step 4. The verdict: PROMPT or CONTEXT or TASK FIT

The two fixes are opposites. Most people assume a bad output means a bad prompt. Often the
prompt was fine and the model could not see what it needed.

Apply in order and stop at the first that holds:

- **CONTEXT** if you can name a specific piece of material that would have to be present for
  the answer to be right, **it exists somewhere you can point to**, and it was not supplied,
  or was supplied and buried. Also CONTEXT when the conversation ran long and the failure is
  drift. **A prompt rewrite cannot create missing material.** The fix is to supply it, in a
  fresh conversation.
  **If the material does not exist anywhere** - no such document, no such dataset, the figure
  was never measured - this is not CONTEXT, because "supply it" is a fix nobody can perform.
  Go on to PROMPT and change the ask so the gap is legal ("for any item the source does not
  support, write NOT IN SOURCE"), or to TASK FIT if the whole answer rested on it.
- **PROMPT** if all the material was present and reachable, and you can quote the span that
  permitted or caused the failure. The fix is a change to that span.
- **TASK FIT** if the user would have to verify every element by hand for the output to be
  usable. Say the verification cost exceeds the saving and name what to do instead. Common
  instances: arithmetic that belongs in a spreadsheet, a literature or regulatory claim that
  belongs in a search of the actual database, a count that belongs in the system of record,
  a creative or strategic call that needed a brief nobody has written yet.

Three tells that point at CONTEXT rather than PROMPT, and that people miss:

1. The failing detail is absent from everything the model was given. `trace_check.py` shows
   this directly.
2. The failure appeared late in a long conversation and the same prompt worked earlier.
   Retrieval accuracy falls as context grows, and falls further when the relevant passage
   sits in the middle of many documents (Chroma, July 2025 - see
   `references/sources.md`).
3. The user corrected the same thing twice in one conversation. Two live corrections compete;
   the second does not replace the first.

For a CONTEXT verdict on a degraded conversation, the carry-across block is the `handoff`
skill's deliverable; hand off to it rather than writing the block here.

## Step 5. Write exactly one fix

One fix. Not a menu, not a ranked list of options, not a rewritten prompt three times the
length of the original. If more than one thing is wrong, fix the one that caused the primary
failure and say what you left alone.

The default direction of a fix is **shorter or moved, not longer.** OpenAI's internal testing
of lean prompts, reported July 2026, found evaluation scores up and token counts down by
roughly half (OpenAI's own internal coding-agent tests, unreplicated externally; the
direction is corroborated by Anthropic, the figures are not). Anthropic's current guidance is
to remove instructions carried over from older models rather than rewrite them. Adding a line
is the last resort, not the first. See `references/whats-changed.md`.

Rank the repair by type, and take the first that works:

1. **Delete** the contradictory or obsolete span.
2. **Move** the material: source above the ask, requirement out of the mid-paragraph run.
3. **Replace** a prohibition with the positive instruction ("write in flowing prose" beats
   "do not use bullets"; the fixture prompt says "do not speculate" and the model speculated).
4. **Supply** the missing material, for a CONTEXT verdict.
5. **Add** one line, and only if the four above do not reach it.

The ranking is the order you try, not a promise that the fix is shorter. INVENTED and RIGHT
SHAPE, WRONG CONTENT usually bottom out at Replace or Add, because no deletion reaches a gap
in the source: the ask has to say what to do when the material is silent, and that is a line
of text. A +15-word fix that reaches the failure beats a -40-word fix that does not. Report
the net change either way - the number exists to stop a rewrite, not to be negative.

## The output template

Produce exactly this, in this order, with these headings. **Return it in the reply itself, in
full.** Write it to a file only if the user asked for one, or if the working files already sit
in a folder they named - and then give the path *and* show the diagnosis in the reply. A path
alone is not a delivered diagnosis.

````markdown
## Diagnosis

**DOES THE OUTPUT SATISFY THE PROMPT AS WRITTEN** - yes or no, one line

**PRIMARY FAILURE** - one of the eight, named, or UNCLASSIFIED

**EVIDENCE**
| From | Quoted span |
|---|---|
| The output | "..." |
| The prompt | "..." (or: no span of the prompt permitted this) |
| The source | "..." (only if the source was supplied) |

**VERDICT** - PROMPT or CONTEXT or TASK FIT, plus one line of why

**THE FIX** - one only
```
the pasteable text, or the named material to attach
```
Replaces / deletes / moves: [the exact span]. Net change: [+N or -N words]

**WHAT I LEFT ALONE** - the other defects, named, and why they are not the fix

**SECONDARY FAILURES** - at most two, one line each

**THE ONE YOU WILL NOT WANT TO HEAR** - the finding the author will resist, drawn only from
text you were given. If nothing in the material supports one, write "none - the prompt was
sound and the material was short" and stop. Do not manufacture one to fill this heading.

**TEST** - what the corrected output must contain if the fix worked, checkable in ten seconds

**IF THE FIX FAILS** - what that would tell you, one line
````

## Requirements for every diagnosis

Checkable without judgement, on the finished text:

- **THE FIX contains exactly one fenced block.** Two blocks is a menu, and a menu gets applied
  in full - stacked instructions are the over-specification that degrades the next output.
- **The line after it ends with "Net change: +N words" or "-N words".** No "n/a".
- **PRIMARY FAILURE carries exactly one of the eight names, or UNCLASSIFIED.**
- **EVIDENCE rows are verbatim substrings of the texts supplied.** A row with no verbatim span
  reads "no span of the prompt permitted this".
- **No heading contains a corrected version of the output.** A rewrite hides the diagnosis and
  the same failure recurs next week.
- **The fix reads as a positive instruction.** A prohibition, an emphasis word (CRITICAL, YOU
  MUST, ALWAYS, NEVER) or "check your work" is not a fix on current models. Name the behaviour
  you want in its place.
- **A "defect" claim cites the re-run.** One bad answer with no re-run behind it is sampling
  variance, and the re-run is the cheapest test available. Where the user could not re-run,
  the diagnosis says "unconfirmed on one exchange" and does not use the word defect.
- **A traceability claim cites the `Traced numbers` table, not `Untraceable numbers: 0`.** A
  fabricated churn figure lifted from a renewals count clears the count and fails the label.
- **"Start a new conversation" appears only alongside the block of text to carry across**, or
  a handoff to the `handoff` skill, which produces that block. On its own it discards the state
  that made the conversation valuable.
- **The diagnosis opens with the finding**, not with praise of the prompt or agreement that it
  was a hard task, and carries no confidence percentage. "This is the likely cause" or "I
  cannot tell from what you have given me" instead.
- **PRIMARY FAILURE changes only when new text arrives.** If the user objects, revise only on
  prompt, output or source text you had not seen, and name the text that changed it.

**Never diagnose from a description of the prompt or the output.** A paraphrase has already had
the failure edited out of it. Ask for the verbatim text and stop; if it cannot be retrieved,
say which of the eight you can still rule out and which you cannot, and diagnose nothing else.

## Worked example (also what `--verify` asserts)

`assets/example-case/` holds one shape of failure, in whichever register happens to be
bundled: a summary asked to cover five things - revenue, margin, headcount, churn and
retention - against a source that deliberately omits one of them. Read it as *five sections
asked for, three supported*, which is the identical failure to a study summary asked for an
effect size the paper never reports, or a campaign write-up asked for a metric the export
does not carry.

`trace_check.py` reports three untraceable numbers - **18.4**, **2.3** and **41** - one
unsupported quotation, one length contradiction (`comprehensive` against `brief` and
`one-page`), and two prohibitions. 12,400,000, 86 and 61 trace to the source cleanly.

The diagnosis: **INVENTED**, verdict **CONTEXT**. The prompt named five sections; the source
supported three. "Do not speculate" was present in the prompt and did not prevent it, which
is the lesson. The one fix is not a prompt rewrite - it is to supply the churn and retention
figures, or to cut those two sections from the ask. The length contradiction is real and is
**not** the fix; it goes under WHAT I LEFT ALONE.

`--verify` also asserts the three ways this check has been observed to pass a fabricated
output: a curly-quoted invented quotation is caught, a real quotation re-wrapped across a
line break is still matched, and an output whose every figure is lifted from an unrelated
field of the source reports zero untraceable numbers **and** prints each figure beside the
material label that contradicts it.

**If you replace `assets/example-case` with a case from your own field, `--verify` will
fail and the failure will be in the fixture, not the code.** Its fixture assertions are
hard-wired to this example's literals - 18.4, 2.3, 41, 12,400,000, 86, 61, the `renewal`
and `Q1` labels, the two prohibitions and the `comprehensive`/`brief` clash - so swapping
the case means updating those literals in `run_verify()` and the two paragraphs above to
match. The regression checks that follow them carry their own inline fixtures and pass
either way.

## Reference files

- [The eight failure classes (signature, permitting span, the one fix, and what a failed fix
  tells you, for each)](references/failure-classes.md). Read once the failure is classified,
  to get the fix shape right. It has a contents list at the top - jump to the one class.
- [Prompting advice that stopped being true (obsolete techniques, with dates and
  confidence)](references/whats-changed.md). Read when the prompt is built on a technique that
  used to work - role preambles, few-shot padding, emphasis stacking.
- [Where every claim in this skill comes from](references/sources.md). Read when citing
  anything, when the user asks where a claim comes from, or when the failure fits none of the
  eight.

## Scope

This is not legal, tax, investment or compliance advice. Diagnosing why an output was wrong
is not the same as establishing that the corrected output is right; that check is separate
and belongs to the person accountable for the work.
