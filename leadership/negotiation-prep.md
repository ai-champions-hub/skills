# Negotiation Prep

> One named counterparty and a number in the room → a nine-block prep sheet: their alternative steelmanned, the zone, your opening, your walk-away.

## Install

```bash
npx skills add ai-champions-hub/skills --skill negotiation-prep
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/negotiation-prep/`](../skills/negotiation-prep) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

Preparation for a negotiation usually fails on asymmetry rather than on effort. You write a page on your own alternative — what you would do if this falls through, costed, dated — and three lines on theirs. Those three lines are the flattering version, because you wrote them and you want the deal. Every number downstream inherits that flattery: the zone you draw, the opening you choose, the point at which you tell yourself you would walk. "They have nowhere else to go" is almost always a fact about the person saying it, not about the other side.

This skill puts the other side's alternative at the centre of the page and writes it as their advocate would, at full strength, in their voice, including the strongest sentence they could say to you. It asks what has actually been said or written before it asks what you want, so your target number does not anchor the analysis that is supposed to test it. Every claim about the counterparty is graded — `Observed`, `Reported`, `Inferred`, `Assumed` — and the grade travels with the claim into the zone, so you can see exactly how much of your walk-away rests on something you know and how much on something that merely sounds right. Without that, the sheet is a well-formatted account of your own hopes, and you find out in the room.

## Instructions

When it runs, the skill asks five questions in a fixed order — what is being negotiated and with whom, what the other side has actually said or written, what happens to you concretely if no deal is reached, what you know about their situation and how you know it, and what you can sign without approval. It then builds a nine-block sheet: the deal in one line, interests behind positions, your alternative, their alternative steelmanned, the evidence ledger, three concessions each with a paired ask, two things not to say, the question you most fear with an answer you could give out loud, and last the zone and your opening. It will not invent a counterparty fact to fill a gap — no competing bid, board pressure or deadline you did not supply — and where the ledger is thin it says the sheet is a hypothesis and names the cheapest things you could do this week to fix that. The sheet is written to a file you can print, audited by `scripts/check_prep.py` against fifteen checks, and only handed over once those pass.

The full instructions live in [`skills/negotiation-prep/SKILL.md`](../skills/negotiation-prep/SKILL.md) and the files beside it — the blank template, a worked sheet, the evidence notes and the held responses for pushback. That package is the source of truth; this page only describes it.

## Example

### Input

```
Prep me for the Kestrel renewal. We're on 180 seats at 520 a seat, the contract
ends 31 October, and their quote came back at 700 a seat, expiring 24 October.
Their account manager has called twice unprompted in the last six weeks; on the
22 July call he said "the list is 700 a seat and I have nothing below it", and
he mentioned he has three mid-market deals closing this quarter. Their sales
quarter ends 31 October, same day as our contract, and he said "before quarter
end" twice. If we don't renew, we'd move the 60 heaviest users to Larkfield at
480 a seat and put the rest on the reporting module we already own — eleven to
fourteen weeks, and 40-55k of one-off migration cost. Priya Shah, our operations
director, can sign up to 110k on a one-year term; anything above that goes to
the finance committee.
```

### Output

A file, `prep-sheet-kestrel.md`, plus the sheet in the conversation. Abridged:

```markdown
## 4. Their alternative (BATNA), steelmanned

- **Their best alternative if this deal dies:** let us churn at renewal and put
  the account team's hours into the three mid-market deals already in the
  quarter, which sign at the published price with no migration support attached.
- **Likelihood it materialises:** Likely. Their account manager named all three
  to us unprompted, and the timing works.
- **Who inside their organisation prefers that alternative, and why:** their
  regional sales lead, who owns the published price (`Assumed`; block 5 row 3).
  Every point of discount he gives us is repeated back at him by the next three
  renewals in the region.

**The strongest sentence they could say to us:**
> "The 520 you are on is two years old and below what anyone signing today pays,
> our quarter ends on 31 October, and we have three deals on the table that close
> at the published price without a migration project attached."

## 5. What we believe about them

| Claim about them | Grade | Basis | What would confirm or kill it |
|---|---|---|---|
| The published price is 700 a seat | Observed | "the list is 700 a seat and I have nothing below it", 22 July call | Check the order form carries it |
| They are behind their regional number | Inferred | Two unprompted calls in six weeks, and a quote that expires 24 October, before our own contract does. Neither is proof | Asking him directly what he still needs to close this quarter |
| Their sales lead would rather lose us than discount | Assumed | No evidence. It fits his incentives, which is not the same thing | A conversation with his manager rather than with the account manager |

## 9. The zone, and your opening

- **Our reservation value:** 110k a year on a one-year term.
- **Their reservation value, estimated:** roughly 95k to 100k (grade `Reported`).
- **ZOPA:** narrow but real, about 100k to 110k, and only below the headline.
  There is no zone at all on the 700 price a seat itself.
- **Opening number or package:** 140 seats at the published 700 — 98k — one-year
  term, support tier held, year-two price capped in the contract. Said out loud:
  "We are not asking you to touch your price. We are asking you to pay for that
  below the line."
- **Walk-away:** 110k a year, or no year-two cap in writing.
```

It closes with **One objection you will not want to hear** — here, that 110k is a budget number set against a flat plan rather than a view about Kestrel, and the honest outcome may be to cut to 140 seats now and run the Larkfield comparison properly with a year to do it in. The audit ran against the file before any of this was shown. Passing means the sheet is complete, not that it is right.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
