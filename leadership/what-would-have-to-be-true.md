# What Would Have to Be True

> A proposal you are about to commit to → a ranked ledger of what would have to hold, and the one thing to go test first.

## Install

```bash
npx skills add ai-champions-hub/skills --skill what-would-have-to-be-true
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/what-would-have-to-be-true/`](../skills/what-would-have-to-be-true) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

Arguing about whether a plan is a good idea trades opinion for opinion, and the person with more conviction usually wins. This inverts the question. Grant the plan: assume it worked, then write down what the world had to look like for that to be so. What falls out is usually a handful of dull, cheap facts nobody has checked — a licence clause, a notice period, a count of accounts, a lease break — and one or two things nobody could check at all.

Without the split between those two piles, a decision gets signed off as though all of it had been verified. The checkable conditions stay unchecked because checking them means reading a contract rather than having a view, and the unknowable ones get discussed as if more research would settle them. The result is a plan that has been debated thoroughly and tested not at all. This skill produces the list and names the first test; it never produces a verdict.

## Instructions

When it runs, it restates your proposal as a dated claim with one observable sentence for what success would mean, then forces at least one condition out of each of seven angles — including the one people skip, what is true today and has to stay true. Each condition is written so a reasonable person could call it true or false, then graded on what it costs if it turns out false, whether it can be settled before the money moves, the observation that would settle it, and what that observation costs. What you believe is recorded and deliberately kept out of the sort order. Your own hoped-for answer is asked for last, after the ledger exists, so it cannot steer it.

The full instructions — the seven generators, the grading rules, the anti-sycophancy rules for the conversation after, two rendered worked examples and the optional ranking script — live in the package. [`skills/what-would-have-to-be-true/`](../skills/what-would-have-to-be-true/) is the source of truth; this page is a summary of it.

## Example

### Input

```
Two of us own a dental practice in Ridgeway and we want to open a second site in
Elmwood in Q2 2029. The lease is on the table. It needs to cover its own operating
costs within about 14 months without pulling chair utilisation down at Ridgeway.
We think we can hire a hygienist and an associate there at the rates we pay now.
There are two other practices within a mile of the site. Decision due 15 January —
talk me out of it.
```

### Output

```markdown
# What would have to be true

**Proposal.** Open a second clinic in Elmwood in the second quarter of 2029.

**Success means.** The Elmwood site covers its own operating costs within 14 months and does not reduce chair utilisation at Ridgeway.

**Decided by.** The two owner-partners. Decision due 2029-01-15.

This is not a verdict on the proposal. It is the list of things the world would have to look like for it to work, ordered by what it costs you to be wrong and how cheaply you can find out.

## Go test this first

**C3 - At least 40 percent of current patients live nearer to Elmwood than to the Ridgeway site.**

- Why this one: it is fatal and it can be settled before the decision, and it is the cheapest such condition on the ledger at hours.
- Test: Geocode the existing patient roster against both addresses and count.
- Standard of proof: Counted from the patient list, not estimated from the front desk's impression.
- Owner: Practice manager

If this comes back false, stop. Do not test the rest of the ledger.

## Conditions, ordered

| # | Condition | If false | Knowable | Test | Cost | Owner |
|---|---|---|---|---|---|---|
| C3 | At least 40 percent of current patients live nearer to Elmwood than to the Ridgeway site. | fatal | now | Geocode the existing patient roster against both addresses and count. | hours | Practice manager |
| C1 | A hygienist and an associate dentist can be hired in Elmwood at or below the rate currently paid at Ridgeway. | fatal | now | Post both roles at the Ridgeway rate for three weeks and count qualified applicants. Do not use a recruiter's market estimate. | days | Practice manager |
| C5 | The two competing practices within a mile of Elmwood do not respond by cutting private fees or extending hours. [assumed] | fatal | later | Watch their published fee lists and opening hours monthly from the day the lease is signed. | weeks | Owner-partner |

## What you are betting on

These conditions are fatal and cannot be settled before you commit. They are the bet.

- **C5** The two competing practices within a mile of Elmwood do not respond by cutting private fees or extending hours. (later) Earliest signal: Watch their published fee lists and opening hours monthly from the day the lease is signed.

Stated plainly: proceeding means betting that one thing you cannot check will go your way. That may be a fine bet. It is still a bet, and the person who signs is the person making it.

## Objection to this ledger

C3 has been available since the day the idea was raised. The patient list is already in the practice software and geocoding it is an afternoon, and nobody has run it in four months of discussion. That is the strongest argument against this document: it names nothing the partners could not have found out for themselves, and if the afternoon still does not get spent, the ledger has changed nothing. The second objection is that C5 is carrying the whole residual bet on its own. A competing practice cutting its fees is on the list because it is easy to name, not because it is the largest unknown.
```

Three of the six conditions are shown, and four sections are cut: *Notes on this ledger*, which records that belief was captured on five conditions and kept out of the sort key; *Position on record*, taken after the ledger existed; an empty *Regrade log*; and *Flags*, which says two of the six rows are `[assumed]`. The whole document is rendered by the script from `assets/examples/clinic-second-location.yaml` in the package, and the package pins it byte for byte.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
