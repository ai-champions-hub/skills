# Handoff

> A long conversation that has stopped working → the compressed block that opens the fresh one, with the unverified claim named first.

## Install

```bash
npx skills add ai-champions-hub/skills --skill handoff
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/handoff/`](../skills/handoff) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

A long conversation stops working well before it stops answering. It keeps producing fluent, confident text while a constraint you set forty turns ago quietly disappears from the output, its own earlier answers become the source it cites, and each revision hedges a little more than the last. The research is unambiguous: models score 39% lower when a task is revealed over several turns instead of stated at once, and recall degrades as input length grows across every model tested. Interface-side compaction helps the token count and takes an unpublished slice of your material with it.

The two usual responses both lose something. Start over and you re-explain three hours of decisions, in worse words than the first time. Paste the transcript across and you carry the exact material that degraded the thread into the fresh one — including the model's earlier summaries, which is where the drift compounded. What should survive is the compression: your constraints in your own words, the corrections you already fought for, the dead ends nobody should rediscover, and an honest mark on which lines anything in the conversation actually verifies. Without that mark, the moment the audit trail is discarded is the moment an assumption gets laundered into a fact.

## Instructions

When it runs, it first tests whether the thread is genuinely degraded, against eight named signals; two or more are needed, and finding only one gets you a targeted in-place fix instead — even if you asked for a handoff outright. It checks whether your documents are still in view by asking the model to list their headings and the first six words of each. Then it harvests before it asks your opinion, because your recollection of what was settled degraded along with the thread: constraints copied verbatim, every correction, decisions and their basis, rejected approaches, current state. Every decision and every line of current state is tagged VERIFIED or ASSUMED, and insisting does not upgrade a tag. The block is capped at 900 tokens and validated by a bundled checker before you paste it anywhere.

The package is the source of truth. The full procedure, the output template, the eight signals, the sources behind the figures, a worked block and the validator all live in [`skills/handoff/`](../skills/handoff/).

## Example

### Input

```
This chat has gone off the rails. Four hours into a payroll vendor memo for the
ops committee on the 21st. I've told it three times the memo is two pages, and
it keeps handing me four. It just offered me "next steps" while the
recommendation section is still empty. And when I asked it to check the Ceridian
proposal it quoted a migration figure that isn't in there.

Starting a new chat. Carry this over.
```

### Output

Three signals confirmed — repeat correction, premature closure, and a failed visibility test on the proposal PDFs — so it hands off rather than patching in place. The adverse line comes first, outside the block:

```
THE ONE YOU WILL NOT WANT TO CARRY: you are treating the incumbent's migration
cost as settled. It is a placeholder nobody has confirmed — ASSUMED. A written
migration quote from the incumbent verifies it in one step.

# HANDOFF - payroll vendor recommendation memo - 2026-08-19

## 1. THE JOB
A two-page recommendation memo naming one payroll vendor, for the operations
committee on 21 August.

## 2. CONSTRAINTS (VERBATIM)
- "two pages, and the recommendation has to be on page one" - stated early
- "use the quoted prices from the proposals, not the website" - stated mid

## 4. CORRECTIONS ALREADY MADE - DO NOT REGRESS
| I did this | You corrected it to | Still binding |
|---|---|---|
| Opened with market background | "start with the recommendation, I know the market" | yes |

## 7. OPEN AND CONTRADICTORY
| Item | Status |
|---|---|
| "two pages" vs "add the migration timeline as an appendix" | CONFLICT - appendix asked for later, page limit never withdrawn |

## 8. NEXT STEP
Write the recommendation paragraph on page one, naming one vendor and the
three-year number.
```

Sections 3, 5, 6, 9 and 10 are shown here only by number; the block ships all ten. Section 10 lists the three proposal PDFs to re-attach, and makes the visibility test the first move of the new conversation. Saved to a file and run through `scripts/check_handoff.py`: ten sections present and in order, every constraint quoted, every decision and state line tagged, one next step, 640 tokens against a 900 budget.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
