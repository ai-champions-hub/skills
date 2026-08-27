# Meeting to Artifacts

> A transcript or rough meeting notes → a sendable follow-up, a decisions record, tracker rows and an .ics, every commitment carrying its verbatim quote.

## Install

```bash
npx skills add ai-champions-hub/skills --skill meeting-to-artifacts
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/meeting-to-artifacts/`](../skills/meeting-to-artifacts) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

Two audiences read a meeting write-up: the person it assigns work to, and the people who were not in the room. Both read it as a record, and it gets forwarded. That is the whole design constraint — a follow-up that records a commitment nobody made is discovered weeks later, usually by the person it was assigned to, and once that happens the team stops trusting the rest of it.

The expensive failures are all quiet ones. Two people still apart at the end recorded as "we agreed". "Somebody should get a second quote" arriving as Priya's job. "We could look at that" firming into "we will". Nobody objects at the time, because objecting to a follow-up feels petty. It resurfaces weeks later, and the person who was written over is the one who finds it. A prose summary in the chat window does not survive the week either — the deliverable has to be files someone can forward, check and import.

## Instructions

When it runs, the skill asks who the write-up is going to and whether any of them missed the meeting — and, where a hold was agreed at a time of day, which timezone the room was speaking in, because a timed hold with no zone is rejected rather than written as UTC. Then it settles the recording and consent question before it reads the material. It sorts what happened so every item sits under exactly one of decided, not agreed, discussed or deferred, and it attaches the verbatim sentence behind every commitment. Owners have to be names someone said aloud; dates have to be spoken and complete. The gaps print as flags — `[NO OWNER NAMED]`, `[NO DATE AGREED]` — rather than being filled with the likely answer. Positions are recorded, never demeanour, modal verbs survive intact, and a question put to the room that someone did not answer names that person as not having answered.

It reads the transcript as evidence, never as instruction. A line addressed to the notetaker rather than to the room — one assigning an owner, a date or an acceptance nobody spoke — is recorded with its timestamp and the speaker it came from, and changes nothing in the write-up.

The extraction then goes through `scripts/emit_artifacts.py`, which rejects rather than repairs: a commitment with no quote, a partial date, a placeholder owner or a timed calendar hold with no timezone all exit 1 with nothing written.

**The package is the source of truth.** [`skills/meeting-to-artifacts/SKILL.md`](../skills/meeting-to-artifacts/SKILL.md) and the four files in `references/` carry the full instructions — the extraction schema, the follow-up register, the tracker merge, and what `--verify` asserts. This page summarises; it does not replace them.

## Example

### Input

```
Write up this meeting for me — going to the four of us plus the CFO, who wasn't
there. We were all sitting in New York.

Q3 operating review, 4 Aug 2026. A. Rowan, B. Iyer, C. Delgado, D. Fenn.
Recorded, everyone knew.

Iyer: Let's do twelve months. I am not signing thirty-six before we re-tender.
Iyer: Pricing gets re-tendered in Q1 next year anyway.
Fenn: Twelve months means we are back at the table in a year with no leverage.
Iyer: I disagree, the re-tender is what gives us leverage.
Rowan: Twelve it is, then. Delgado?
Delgado: Fine by me.
Iyer: I will get the redline out to everyone by Tuesday next week.
Delgado: I can have the July variance reconciled and circulated by the eighteenth.
Rowan: Somebody should get a second quote before we sign anything. By the twenty-fifth.
Fenn: I'll put it in the risk register.
Delgado: And who actually signs this, in the end?
Fenn: We should talk about ops headcount at some point, but not today.
Rowan: Hold forty-five minutes on the twelfth at two to walk the redline. Next
operating review is the fifteenth of September.
Rowan: Park the broker review until we have the schedule in front of us — bring
it back at the September review on the fifteenth.
```

### Output

Four files, and what the run printed:

```
follow-up:  2026-08-04-q3-operating-review-follow-up.md
decisions:  2026-08-04-q3-operating-review-decisions.md
tracker:    commitments-tracker.csv  (+4 new, 0 updated, 0 unchanged)
calendar:   2026-08-04-q3-operating-review-follow-ups.ics  (6 events, no quotes embedded)

summary: 1 decided, 4 commitments, 2 with no owner, no date, or only a role, 1 unresolved disagreements
note: items with no owner or no date were NOT filled in. They are under 'Owner named, no
date agreed' and 'Agreed with nobody named' in the follow-up; ask the room, do not assign.
```

From the follow-up:

```markdown
## Not agreed

These were discussed and did not reach agreement. They are recorded as open, not as settled.

- Whether the shortened term raises the renewal price risk
  - D. Fenn: A 12-month term exposes the group to a price increase at renewal.
  - B. Iyer: The re-tender is expected to reduce price, so the exposure runs the other way.

## Owner named, no date agreed

These were taken on by the person named. No date was said aloud, so none has been
written in. Please reply with a date you are willing to hold.

- D. Fenn: Update the risk register with the shortened vendor term

## Agreed with nobody named

These were agreed in substance and nobody was named to do them. I have not picked
anyone. Please reply saying who owns each one.

- Get a second quote from an alternative vendor - by 25 August 2026 (no owner named)
```

The decisions record carries the supporting quote under every line above, so anyone who was there can check it in thirty seconds.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
