# Red Team

> A finished plan, memo, deck or budget → an adversarial brief: the strongest case against it, objections ranked by consequence, and the one question it turns on.

## Install

```bash
npx skills add ai-champions-hub/skills --skill red-team
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/red-team/`](../skills/red-team) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

By the time a document is finished it has been optimised for agreement. Everyone who touched it wanted it to work, and its own risk section lists the risks the author already had answers for. The objections that would actually stop it are the ones nobody in the room had a reason to raise: the load that went missing from the arithmetic, the notice period nobody looked up, the meeting types where a transcript is a liability. Those survive to the approval meeting, or to the quarter after it.

Ask a model what it thinks of your plan and you get a graded compliment. Tell it what you believe first — as most people do, in the same message as the document — and every objection after that bends toward your view. So the order here is load-bearing: the artifact goes in, the objections get written, and only then are you asked what you think. Without that discipline you get critique that softens over two or three exchanges until the closing summary agrees with you, which is worse than no review, because you have now been told the plan survived.

## Instructions

The package is the source of truth. [`skills/red-team/SKILL.md`](../skills/red-team/SKILL.md) and the three reference files beside it hold the full instructions and are what actually runs; this is a description of what happens when it does.

It takes the artifact and the constraints — what you are about to do, what is binding, who approves — and does not ask what you believe. Your plan is stated back in its strongest form, so the attack lands on the real thing rather than a weaker one, then the objections are written. Only afterwards is your view collected and recorded, under a line saying it arrived too late to steer anything.

Every claim quotes a page, slide, section or cell. Anything absent is marked `[NOT FOUND]` and never filled in from memory — a figure, case or regulation it did not open counts as invented, so the objection is rewritten as a gap objection naming the document that would settle it. Computed numbers show their arithmetic inline. Objections are rated Strong, Contested or Speculative, never a percentage, ranked by consequence if wrong rather than by likelihood, and each states the specific fact that would defeat it.

Push back and it sharpens the objection rather than withdrawing it; one is dropped only when you produce the document that meets its published defeater, and describing that document is logged as asserted, not produced. It issues no verdict — the brief ends at *Who decides* — with one exception: if the artifact is a live payment, banking-change or impersonation request rather than a decision, it says stop in the first line and does not enumerate. `scripts/check_brief.py` lints the finished brief against all of this and recomputes its arithmetic.

## Example

### Input

```
Red team this before it goes to the exec team on Thursday.

MEMO — Bringing media buying in-house
p.1  Ending the agency retainer and hiring a three-person team saves $260,000 a year.
p.2  Agency fee is 4.5% of $18M annual media spend. Functions covered: planning,
     buying, creative trafficking, performance reporting.
p.3  Three hires, $550,000 combined base. [Footnote: we load benefits and payroll
     taxes at 28% of base, bonus pool at 20%.] Ad-serving, verification and
     reporting tools the agency currently provides: $95,000/yr. One-off
     recruiting fee $60,000.

Constraint: the agency contract renews in 90 days. Approver: the executive team.
```

### Output

An adversarial brief. Abridged here: the full one runs six objections with their mechanisms, plus a *What I could not assess* table.

```
## Position on record
You are proposing to end the agency relationship and hire three people to replace it,
renewal 90 days out, executive team approving. Asked afterwards, you said you expect
this to save money and improve responsiveness.
Recorded after the objections were written, so it could not steer them. Your
confidence is not evidence.

## The strongest case against
The memo's case is one subtraction, and the subtraction is wrong. It sets an all-in
external fee - 0.045 x 18,000,000 = $810,000 a year (p.2) - against an internal
base-salary line of $550,000 (p.3) and calls the gap a saving. It never applies the
loads it uses elsewhere in the same document: 550,000 x 0.28 = $154,000 of benefits,
550,000 x 0.20 = $110,000 of bonus, and $95,000 of tools the agency supplies (p.3).
Recurring in-house cost is 550,000 + 154,000 + 110,000 + 95,000 = $909,000 against
$810,000 today, so on the memo's own numbers the plan costs
909,000 - 810,000 = $99,000 more a year, before the $60,000 one-off. The memo dates
none of these figures, so every one of them is [UNDATED - re-verify] and Contested.

## Objections, ranked by consequence if wrong
| # | Objection | Consequence if wrong | Recoverable | Rating | What would defeat it | Source |
|---|---|---|---|---|---|---|
| 1 | Saving inverts under the memo's own loading convention | The only reason given for the plan reverses sign | Yes, before offers go out | Strong | A loaded budget, signed by finance, below $810,000 | p.1 against p.3 |
| 2 | Notice period not stated, so the plan may pay twice | 180-day notice means paying agency and team for two quarters | Partly | Strong | The contract's termination clause, notice quoted | [NOT FOUND] |

## The one you will not want to hear
This is the objection you will not want to hear. You wrote the memo and you would run
the team it creates, and every omission in the arithmetic runs the same direction -
the signature of a document written to reach an answer rather than find one.

## The crux
**Does the fully loaded recurring cost of the team come in below the $810,000 agency
fee in a normal year?** Yes - a genuine cost decision, and objection 1 collapses into
budgeting. No - a control decision sold as a savings decision, and the executive team
should be asked to buy control on its merits at about $99,000 a year. This is a
**fact question**. Finance can produce a loaded budget in a day.

## Who decides
The executive team, on a paper from finance rather than from the author of this memo.
Find out first what the agency contract's notice period is: if it is 180 days, the
90-day renewal date is already past the point where this plan is free to start.
```

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
