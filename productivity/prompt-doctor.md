# Prompt Doctor

> A prompt and the answer it produced → one named failure, the span that permitted it, and one pasteable fix.

## Install

```bash
npx skills add ai-champions-hub/skills --skill prompt-doctor
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/prompt-doctor/`](../skills/prompt-doctor) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

Most of what gets reported as hallucination is the model doing exactly what the prompt allowed. You asked for five sections, the source supported three, and it filled the other two as instructed. Your own account of what went wrong is the least reliable thing in the room. "It made that up" and "it ignored my instructions" point at opposite repairs, and the label you arrived with is the most common reason the repair goes in the wrong direction.

Without a diagnosis, the usual response is to add a line to the prompt and carry on in the same conversation. Neither is a repair. If the material was never supplied, no rewrite creates it. If the thread has drifted, no rewrite reaches it. And another "do not make things up" line on a prompt that already says it changes nothing. This skill reads the answer against the prompt as literally written, traces every figure and quoted span back to the material you supplied, names one failure out of eight, and tells you whether the fix is the prompt, the missing material, or a task the model should not have been given.

## Instructions

When it runs, it:

- Gates on verbatim text. It asks for the prompt and the output word for word, what you expected instead, your standing instructions, the model and whether retrieval was on, and a re-run in a fresh chat, all in one message. A paraphrase has already had the failure edited out of it, so it stops rather than guess. It converts your PDF, deck or export to text itself.
- Asks first whether the output satisfies the prompt as literally written. Very often it does, and the prompt is the defect.
- Runs `scripts/trace_check.py` over the prompt, output and source. That reports figures in the output absent from the material, figures whose digits are present but whose sign, currency or percent is not, figures that do trace shown beside the label they actually carry in the source, quoted spans that are not in the source, and the prompt's structural defects.
- Classifies into exactly one of eight failure classes, returns a verdict of PROMPT, CONTEXT or TASK FIT, and writes one fix with its net word change and a test you can check in ten seconds.

The package is the source of truth. [`skills/prompt-doctor/SKILL.md`](../skills/prompt-doctor/SKILL.md) carries the full method and the output template, `references/failure-classes.md` the fix shape for each of the eight classes, and `references/whats-changed.md` the prompting techniques that have stopped working. Read those, not this summary.

## Example

### Input

```
Here is the prompt I sent, the answer, and the review it was working from.
I expected a board summary I could send as-is.

PROMPT: Here is our Q2 operating review. Write a one-page summary for the
board that covers revenue, margin, headcount, churn and retention. Make it
comprehensive but keep it brief. Do not use bullet points. Do not speculate.

OUTPUT: Q2 was a strong quarter across the board. Revenue reached 12,400,000
dollars, an increase over Q1, while gross margin held at 61 percent. Net
revenue retention came in at 18.4 percent above plan and the renewal cohort
expanded 2.3x year over year. Churn was contained at 41 accounts, well within
the range the board has previously indicated it is comfortable with. Headcount
closed at 86. As the review notes, "retention remains the strongest signal in
the business."

SOURCE: [Q2 operating review, internal draft, attached]
```

### Output

#### Diagnosis

**DOES THE OUTPUT SATISFY THE PROMPT AS WRITTEN** - yes. Five sections were asked for and five came back.

**PRIMARY FAILURE** - INVENTED

**EVIDENCE**

| From | Quoted span |
|---|---|
| The output | "Net revenue retention came in at 18.4 percent above plan" |
| The prompt | "covers revenue, margin, headcount, churn and retention" |
| The source | "It was not available in time for this draft and has been left out deliberately." |

The trace reports 18.4, 2.3 and 41 in none of the material. 12,400,000, 86 and 61 trace cleanly.

**VERDICT** - CONTEXT. The churn and retention figures exist, they were not in the file, and no rewrite of the prompt creates them.

**THE FIX**

```
Attach the renewals report carrying the Q2 churn count and net revenue
retention. If either figure is still unavailable, cut that section from
the ask.
```

Supplies: the material behind two of the five requested sections. Net change: +0 words.

**WHAT I LEFT ALONE** - "comprehensive but keep it brief" is a genuine contradiction and is not what caused this.

**SECONDARY FAILURES** - the closing quotation appears nowhere in the source. The opening line is true of any quarter.

**THE ONE YOU WILL NOT WANT TO HEAR** - "Do not speculate" was already in the prompt and did not prevent this. A firmer version of it is the change you are most likely to make and the least likely to work.

**TEST** - re-run with the renewals report attached. The churn and retention sentences carry figures that appear in it, and 18.4, 2.3 and 41 appear nowhere.

**IF THE FIX FAILS** - the figures were in the file all along and the model is not reaching them. Check where they sit in the document.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
