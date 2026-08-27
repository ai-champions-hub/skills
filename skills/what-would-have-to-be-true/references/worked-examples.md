# Worked examples

> All script and file paths below are relative to this skill's own directory. Resolve them
> against the skill directory, not the current working directory: from anywhere else, put the
> full path to the skill folder in front of them, in quotes if it contains a space. Running
> `python3 <skill folder>/scripts/rank_conditions.py` with no arguments prints the two
> commands with the paths already filled in for wherever this copy of the skill lives.

Both documents are produced by `scripts/rank_conditions.py` from the ledgers in
`assets/examples/`. Both rendered blocks are asserted byte-for-byte by `--verify`, and so are
the ordering claims made in the prose around them. If either drifts, the check fails.

The blocks were rendered with the run date pinned to **7 August 2026**, because the
decision-date check compares the cost of the first test against today.

Read these for the shape of the deliverable, not for the content. The numbers and names are
invented for illustration, and so are the industries. Example 1 is the shape you get when the
question that decides it is cheap and nobody has run it - a licence clause, a termination
clause, a count of accounts, a supplier's discontinuation notice. Example 2 is the shape you
get when nothing fatal can be settled before you commit - a year on a new assay platform, a
CRO, a rebrand, an agency switch, a reorg.

## Contents

1. [A second clinic](#1-a-second-clinic-the-common-shape-the-killer-question-is-cheap-and-nobody-has-run-it) -
   the common shape, where the killer question is cheap and nobody has run it. Read for a
   ledger whose first test settles the decision this week.
2. [A job offer](#2-a-job-offer-the-harder-shape-nothing-fatal-can-be-settled-before-you-commit) -
   the harder shape, where nothing fatal can be settled before you commit. Read when the
   residual bet is most of the ledger and the deliverable has to say so.
3. [What is missing from both](#what-is-missing-from-both) - the limits of these two examples.

Each example runs ledger, then rendered document, then the notes on how to read it.

---

## 1. A second clinic. The common shape: the killer question is cheap and nobody has run it.

Ledger: `assets/examples/clinic-second-location.yaml`

Note what the ranking does. C3 is the one the team is **most** confident about (`belief:
likely`) and it still goes first, because it is fatal and it takes an afternoon. C4 is the one
they most doubt (`belief: doubt`) and it goes fifth, because being wrong about a software
licence uplift is survivable. That inversion is the entire point of the tool, and it is why
belief is excluded from the sort key rather than merely de-emphasised.

Note also that the first test has been available since the day the idea was raised. Geocoding
a patient list is an hour of work. That is the pattern this skill is built around: the
conditions that decide things tend to be cheap and dull, and get skipped for the conditions
that are interesting to argue about. That is a working observation from practice, not a
measured frequency - no study was found that counts it.

Command:

```bash
python3 scripts/rank_conditions.py assets/examples/clinic-second-location.yaml -o clinic.md
```

Output:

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
| C2 | The Elmwood lease can be exited or sublet inside 24 months if the site underperforms. | costly | now | Read the draft lease break clause and the assignment clause. Ask the landlord's agent in writing. | hours | Owner-partner, with the practice solicitor |
| C4 | The practice software licence covers a second location without a per-site uplift. [assumed] | costly | now | Read the licence schedule and get the vendor's answer in writing. | weeks | Practice manager |
| C6 | Elmwood has parking a patient can reach without a paid permit. | minor | now | Visit at 9am and at 5pm on a weekday. | hours | Owner-partner |

## What you are betting on

These conditions are fatal and cannot be settled before you commit. They are the bet.

- **C5** The two competing practices within a mile of Elmwood do not respond by cutting private fees or extending hours. (later) Earliest signal: Watch their published fee lists and opening hours monthly from the day the lease is signed.

Stated plainly: proceeding means betting that one thing you cannot check will go your way. That may be a fine bet. It is still a bet, and the person who signs is the person making it.

## Notes on this ledger

- Ordering is by consequence if false, then by whether it can be known now, then by cost of the test. Belief is not in the sort key.
- Belief was recorded for 5 conditions and deliberately not used to order this table: C3 likely, C1 unsure, C5 likely, C2 unsure, C4 doubt.
- Rows marked [assumed] were inferred rather than stated. They are not evidence.

## Position on record

Both partners were hoping this came back clean. One of them has already told the bank the second site is happening in the second quarter, which is why the lease conversation started before this ledger did.

Recorded after the ledger, so it could not steer it.

## Regrade log

| id | old -> new | the evidence, dated | who asked |
|---|---|---|---|

A grade changes on new evidence, never on new argument. If someone asks for a change and brings none, log the request with `no new evidence` and leave the grade alone.

## Flags

- 2 of 6 conditions are marked [assumed]: they were inferred, not stated by the person who owns the decision. Confirm them before anyone acts.

## Objection to this ledger

C3 has been available since the day the idea was raised. The patient list is already in the practice software and geocoding it is an afternoon, and nobody has run it in four months of discussion. That is the strongest argument against this document: it names nothing the partners could not have found out for themselves, and if the afternoon still does not get spent, the ledger has changed nothing. The second objection is that C5 is carrying the whole residual bet on its own. A competing practice cutting its fees is on the list because it is easy to name, not because it is the largest unknown. Whether two owner-partners can run two sites without one of them going part-time appears nowhere here, and it would end this just as fast.
```

---

## 2. A job offer. The harder shape: nothing fatal can be settled before you commit.

Ledger: `assets/examples/job-offer.yaml`

Here no fatal condition is knowable now, so the tool does not pretend otherwise. It falls back
to the earliest partial signal it can buy on the most damaging condition - asking the two
senior engineers directly, before accepting, rather than asking the hiring manager about them.
And it states the residual bet at three conditions, one of which (C5) can never be settled by
any observation at all.

A ledger like this is a useful result, not a failed one. The honest finding is: this decision
is a bet, three conditions wide, and the checkable work left is worth doing but will not settle
it. Somebody has to sign anyway. Say that plainly rather than manufacturing a fourth cheap
test to make the document feel decisive.

Command:

```bash
python3 scripts/rank_conditions.py assets/examples/job-offer.yaml -o job-offer.md
```

Output:

```markdown
# What would have to be true

**Proposal.** Accept the head of operations offer at Northwind and resign from the current role by 30 September 2028.

**Success means.** Two years in, I am running a function rather than doing the work myself, and I would take the job again knowing what I know then.

**Decided by.** Me. Nobody else signs this. Decision due 2028-09-12.

This is not a verdict on the proposal. It is the list of things the world would have to look like for it to work, ordered by what it costs you to be wrong and how cheaply you can find out.

## Go test this first

**C2 - The team of nine does not lose both of its senior engineers within six months of my arrival.**

- Why this one: no fatal condition can be settled before the decision, so this buys the earliest partial signal on the most damaging one.
- Test: Ask each of the two directly, before accepting, how long they expect to stay and what would change that.
- Standard of proof: Their own words in a conversation I had, not the hiring manager's characterisation.
- Owner: Me

If this comes back false, stop. Do not test the rest of the ledger.

## Conditions, ordered

| # | Condition | If false | Knowable | Test | Cost | Owner |
|---|---|---|---|---|---|---|
| C2 | The team of nine does not lose both of its senior engineers within six months of my arrival. [assumed] | fatal | later | Ask each of the two directly, before accepting, how long they expect to stay and what would change that. | weeks | Me |
| C1 | The role carries real budget authority in practice and not only on the org chart. [assumed] | fatal | later | In the first two months, ask to approve one purchase over 10k and see how many people have to countersign. | months | Me |
| C5 | In three years I still want to be running operations rather than doing the work myself. [assumed] | fatal | never | no test exists | months | Me |
| C3 | The equity grant vests on the schedule described in the interview. | costly | now | Read the offer letter and the plan rules. Compare the cliff, the schedule and the leaver provisions against what was said out loud. | hours | Me |
| C4 | The door-to-door commute is under 50 minutes at 8am on a weekday. | costly | now | Do the journey twice on a Tuesday and a Thursday. | days | Me |
| C6 | The restrictive covenant in the current contract does not cover Northwind. | minor | now | Read clause 14 of the current contract and check the named competitor list. | hours | Me |

## What you are betting on

These conditions are fatal and cannot be settled before you commit. They are the bet.

- **C2** The team of nine does not lose both of its senior engineers within six months of my arrival. (later) Earliest signal: Ask each of the two directly, before accepting, how long they expect to stay and what would change that.
- **C1** The role carries real budget authority in practice and not only on the org chart. (later) Earliest signal: In the first two months, ask to approve one purchase over 10k and see how many people have to countersign.
- **C5** In three years I still want to be running operations rather than doing the work myself. (never)

Stated plainly: proceeding means betting that 3 things you cannot check will go your way. That may be a fine bet. It is still a bet, and the person who signs is the person making it.

## Notes on this ledger

- Ordering is by consequence if false, then by whether it can be known now, then by cost of the test. Belief is not in the sort key.
- Belief was recorded for 4 conditions and deliberately not used to order this table: C2 unsure, C1 unsure, C5 unsure, C3 likely.
- Rows marked [assumed] were inferred rather than stated. They are not evidence.

## Position on record

I want to take it. I had already told two people I was leaving before I wrote any of this down.

Recorded after the ledger, so it could not steer it.

## Regrade log

| id | old -> new | the evidence, dated | who asked |
|---|---|---|---|

A grade changes on new evidence, never on new argument. If someone asks for a change and brings none, log the request with `no new evidence` and leave the grade alone.

## Flags

- 3 of 6 conditions are marked [assumed]: they were inferred, not stated by the person who owns the decision. Confirm them before anyone acts.

## Objection to this ledger

This ledger flatters itself. Three of its six conditions are fatal, none of them can be settled before the deadline, and so the ranking is doing decorative work: the first test buys a partial signal on C2 and nothing else on this page moves. The honest version of the document is one sentence long - this is a bet, three conditions wide, and I am making it because I want the job. What the ledger is actually good for is that it wrote C5 down, and C5 is the one I have been careful not to think about.
```

---

## What is missing from both

Both rendered documents close on a real *Position on record* and a real *Objection to this
ledger*, and neither was written by the script. They come from the `position_on_record` and
`objection` fields in the ledger files, which is where anything you want to keep belongs: the
markdown is regenerated every run, the ledger is not. Until both fields are filled in the
script renders the two sections as **TO WRITE**, marks the document a draft at the top, and
exits 3 instead of 0 so that a green exit never means "ready to circulate".

The script cannot invent either of them, by design. One requires asking the decider what they
were hoping for, after the ledger exists. The other requires an argument the author will not
enjoy making. A ledger filed without them is a ledger that agreed with whoever commissioned it.

What is still missing from both is the *Regrade log*, and it stays empty until the first
meeting. A grade changes on new evidence and never on new argument. When someone pushes and
brings nothing, the row still gets written, with `no new evidence` in the evidence column and
the grade unchanged. That one is added by hand - and because the script never silently
overwrites a file it did not last write untouched, adding it by hand is safe: the next run
stops and tells you what it found rather than replacing it.
