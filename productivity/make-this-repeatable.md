# Make This Repeatable

> A session you spent correcting → every correction quoted and scoped, as the rules and checks the next run has to pass.

## Install

```bash
npx skills add ai-champions-hub/skills --skill make-this-repeatable
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/make-this-repeatable/`](../skills/make-this-repeatable) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script runs on Python 3.11 with the standard library. Nothing to install.

## Context

A correction is a test case you already own. The failure was observed and the right answer is known, which is more than most test cases ever have. But corrections live inside one conversation and die with it. Next month you open the same task, and you drag the model back over the same four things, in the same order, starting again at draft one — the monthly recap, the weekly ops report, the design QA pass, the supplier or lab write-up.

What goes wrong without a capture is not that you forget the corrections; it is that you remember them approximately. You write down what you think you said, and a paraphrase you believe is a quote reads exactly like a quote once it is on the page — nothing downstream can tell the difference. The other failure is the opposite one: writing rules from a session that went fine, which produces a confident-looking file with no evidence behind any line in it. Adherence falls as the instruction count rises, so every unearned rule makes the earned ones likelier to be skipped.

## Instructions

When it runs, the skill:

- Stops if nothing needed correcting, and says so, rather than writing rules from a clean run. It also stops if the conversation has been compacted and asks you to paste the transcript, because a capture built from a summary is the paraphrase it exists to prevent.
- Reads back over your turns and pulls every place you rejected, redirected or restated, quoting each word for word — and shows you that list before asking how you thought the session went, since an opinion given first filters everything after it.
- Scopes each correction: wrong in any run of this task, or right only for this week's documents. The durable ones become a `Never` line and a checkable assertion; the one-offs become neither and stay in the file as context.
- Runs `capture_check.py`, which matches every quote against `USER:` turns in the transcript and marks anything it cannot find as unverified, then writes `skill-capture.md` and `evals.json`.
- Asks three questions, then hands both files to `skill-creator`. It does not write the SKILL.md itself.

The package is the source of truth. Read [`skills/make-this-repeatable/SKILL.md`](../skills/make-this-repeatable/SKILL.md) and its `references/` for the full instructions — the summary above is not maintained in step with it.

## Example

### Input

```
Make this repeatable — I do these every quarter and it takes most of a Saturday.

transcript.txt:
USER: can you go through these manager letters and tell me what actually
changed. there are eleven of them in the folder, Q2.
ASSISTANT: [one-page summary organised by manager, in its own words. Nine covered.]
USER: no, I need the actual sentence they used, not your summary of it.
ASSISTANT: [reissued with quoted sentences and letter names.]
USER: you dropped the two that didn't change anything.
ASSISTANT: [added a No change section listing the remaining two.]
USER: put the contradictions first, that's the whole point of the exercise.
ASSISTANT: [moved a Notable items section to the top.]
USER: I said contradictions, not notable items.
ASSISTANT: [restructured with Contradictions vs last quarter as section one.]
USER: and don't tell me it's solid performance, that's their words not yours.
ASSISTANT: [removed evaluative language outside quotations.]
USER: ok this is close. I opened three of the letters and checked the quotes were
real. what changed since last quarter is basically the question I ask every time.
```

### Output

`skill-capture.md` and `evals.json` in your working directory: four corrections, four `Never` lines, four assertions, carried on two eval prompts — one per phrase you actually opened with. Extract:

```
| # | What they said, verbatim | Where | Happened again | Source | Scope |
|---|---|---|---|---|---|
| 1 | "no, I need the actual sentence they used, not your summary of it" | immediately after the first draft, which paraphrased all eleven letters | no | in session, verified | always |
| 3 | "put the contradictions first, that's the whole point of the exercise" | third draft, and again on the fourth when the section came back as Notable items | yes | in session, verified | always |

## Never section, one line per durable correction

- Never characterise what a manager said without the quoted sentence and the
  name of the letter it came from. (from correction 1)
- Never lead with a summary; the first section is Contradictions vs last
  quarter, under that exact heading. (from correction 3)

## What this capture argues against

Three of the four corrections are about evidence discipline rather than about
manager letters. If the same corrections show up on the next document task, the
right artefact is one evidence rule applied across tasks, not a manager-letter
skill. Correction 3 is also the only one the user had to make twice, which means
it is the ordering that fails.
```

Then three questions — are these your words, which were wrong only this time, and what did you fix silently that I did not catch — and the two files go to `skill-creator`. If that is not installed, they work by hand: paste `skill-capture.md` at the top of next quarter's run and grade the result against `evals.json`.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
