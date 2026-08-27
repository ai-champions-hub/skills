# Find the Crux

> An argument two people or two teams keep rerunning → the factual question an observation could settle, separated from the values trade-off no evidence ever will.

## Install

```bash
npx skills add ai-champions-hub/skills --skill find-the-crux
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/find-the-crux/`](../skills/find-the-crux) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

An argument that will not die is usually two disagreements wearing one coat. One is factual, and some observation could settle it. One is a values trade-off, and no observation ever will. Every round of evidence answers the first and leaves the second untouched, which is why the same meeting happens three times. People also overestimate how far apart they are, and the effect is largest among the most informed and most engaged, so part of what reads as deadlock is a misread of the other side that nobody has checked.

Without something that separates the halves, the room keeps sending data at a question data cannot reach. The loaded words in each side's framing — reckless, precious, obviously not ready — keep both people defending an identity rather than a claim. Motives get guessed at and then written down as findings, and the guess is always more hostile for the side that is not in the room. Whoever ends up arbitrating picks a side without anyone having named the trade being made, or gets handed a summary that closes on "both sides have merit", which tells them nothing they can act on. The brief this skill produces states no lean at all — no ranking, no stronger case, no middle ground — because a brief that leans gets read as a verdict, and the person who is losing stops reading at the point it does.

## Instructions

The skill runs on one person's account of the argument pasted into the chat — no documents, no interviews, no access to the other side, which is the normal case — and takes the thread, the email or the ticket where those exist. Before writing anything it asks one question: are you a party to this disagreement, and if so which side. The absent or minority side is then written first in every table, because whichever side comes first anchors every row after it. Then it:

- Labels the brief `SOURCED` or `UNSOURCED` and `ONE-SIDED` or `BOTH-SIDED`, so a reader knows what it was built from.
- Sizes the gap before naming it — what each side is *said* to believe against what each side is *recorded* saying — because the argument is often smaller than the room believes. Your retelling of what the other side said is not a record of that side, however verbatim it sounds, so on a pasted account both cells read `NO RECORD SUPPLIED` and the brief asks you for the two messages that would fill them.
- Restates the dispute as one question both sides could read aloud without flinching, and tables every loaded word beside its neutral replacement so you can audit the swaps.
- Separates each side's position from its interest, tags anything inferred rather than heard `[INFERRED]` and turns it into a question for you to go and ask, and records what each person loses personally if their side loses.
- Splits the crux in two — the factual half with who could produce the settling observation, by when and at what cost, and the values half named as the trade it is — then gives the reason the argument survived the evidence, from a fixed list of five causes.
- Closes with options for a named decision owner, every row carrying who has to accept losing.

Two stops are built in. If the material contains contempt or bad-faith motive talk, it stops before writing, quotes the line, and waits for you to say carry on. And nothing goes in quotation marks without a locator on the same line; `scripts/check_brief.py` audits the finished brief for unlocated quotes, confidence scores, lean idioms, and missing fields.

The package is the source of truth. [`skills/find-the-crux/SKILL.md`](../skills/find-the-crux/SKILL.md) carries the full method and the output template, with a complete worked brief in `assets/` and the evidence behind the design rules in `references/`. This page summarises it; it does not replace it.

## Example

### Input

```
We keep having the same argument about the onboarding release. The project lead wants to
ship to everyone on 30 September. I don't want to release until we know why tickets went
up in the week the early group started. Three rounds of this in eleven weeks. I sent him
the ticket numbers and nothing moved. In our thread he said "I am not saying ignore the
tickets, I am saying show me which ones the new flow caused" (msg 7) and I said "I'd want
the ticket breakdown before I sign off on a full release" (msg 6). He keeps saying we are
walking away from a date we gave people. I'm the support lead, so I'm one of the two.
```

### Output

A `crux-brief.md` in the working directory, checked by the script before you see it. Sections 3, 6 and 8 are cut here and the rest abridged.

```markdown
# CRUX BRIEF: Ship on 30 September, or pilot
Source mode: UNSOURCED
Version: ONE-SIDED
Prepared: 25 August 2026

## 1. The question, neutrally stated
Do we release the new onboarding flow to every customer on 30 September, or release it
to a limited group first?

| Original wording | Used by | Loaded because | Neutral replacement |
|---|---|---|---|
| "walking away from a date we gave people" | Project lead [user summary] | Frames moving the date as a breach rather than a decision | "moving the 30 September release date" |

## 2. Size check
| | Side A: project lead | Side B: support lead (requester) |
|---|---|---|
| Said to believe | The tickets are not the new flow's and the date holds | The full release waits until the tickets are attributed |
| Recorded as saying | NO RECORD SUPPLIED | NO RECORD SUPPLIED |
| Gap | Unmeasurable | Unmeasurable |

Already agreed: NONE FOUND

Neither party's own words were supplied — a retelling in your message is your account of
them, not their record — so the gap cannot be measured. Paste msg 6 and msg 7 out of the
thread and this section becomes the cheapest upgrade this brief has.

## 4. The split
FACTUAL CRUX: Is the rise in support tickets since the early group started caused by the
new onboarding flow, or by the two other changes released the same week?
- Observation that would settle it: the early group's tickets, tagged by step, against the
  same period on the old flow. Support operations, one query, inside two weeks.

VALUES CRUX: Holding a date the team committed to in public, weighed against releasing in
a form the team can reverse before it reaches everyone.
- No amount of research resolves this. It is a choice.

## 5. Why it survived the evidence
Cause: 4 — an interest is served by leaving the question open. Observation supporting it:
across eleven weeks and three rounds neither party has asked support operations for the
ticket breakdown, though both name it as the thing in dispute. `[INFERRED]` on the motive.

## 7. Options for the decision-maker
Decision owner: the department head both leads report to.

| Option | Settles factual crux? | Settles values crux? | Who accepts losing |
|---|---|---|---|
| Pull the breakdown, decide 15 September | Yes, or shows the tags were never set | No | Nobody yet; defers the choice two weeks |
| Move the date, release once tickets are attributed | No | Yes, for reversibility | The project lead, publicly |

CRUX: Whether the new flow caused the rise in tickets, or the two other changes released
the same week did. FACTUAL: settleable in two weeks from a breakdown neither party has
requested. VALUES: a committed date against a release that can still be reversed. This
brief states no lean. Decision owner: the department head both leads report to.
```

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
