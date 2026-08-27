---
name: negotiation-prep
description: "Use this skill when prepping one negotiation with a named counterparty and a number in it - a salary, a raise or a pay rise, a job offer, a client or agency contract renewal, a supplier, vendor or platform quote, a freelance rate and scope, a lease, a big purchase or a settlement. Triggers on what should I ask for, how much should I ask for, how do I push back on this price, they want more scope for the same fee, opening number, walk-away, BATNA or ZOPA, or a pasted offer letter, proposal, statement of work or renewal quote. The deliverable is a nine-block prep sheet: their alternative steelmanned, the zone, an opening, a walk-away. Do NOT use to compare offers (scorecard-before-you-look), to decide whether to do the deal at all (what-would-have-to-be-true), or to pressure-test a plan (red-team)."
license: MIT
compatibility: The audit script runs on any Python 3 and uses the standard library only. Nothing to install.
metadata:
  summary: "Their alternative steelmanned, the zone, your opening and your walk-away."
  runtime: any
---

# Negotiation prep

The centre of a prep sheet is not your position. It is block 4: the other side's
alternative, written by their advocate, at full strength. The failure this skill exists to
prevent is asymmetric effort — a page on your own alternative, three lines on theirs, and a
zone drawn from the flattering version. One artifact comes out: a **prep sheet**, nine
blocks, fixed order, fixed headings.

| What the user brings | Where to start |
|---|---|
| "Prep me for X", no documents | The five questions below, then blocks 1–5 |
| An offer letter, proposal, quote or renewal notice | Read it first; pull block 5 rows straight out of it |
| A sheet they wrote themselves | Audit it: `python3 scripts/check_prep.py SHEET.md` |
| "Just tell me what to open with" | Blocks 3, 4 and 5 first; `references/pressure-lines.md` §5 |
| Pushback on block 4 | The pushback sequence below, and `references/pressure-lines.md` |

> Script and file paths here are relative to this skill's own directory. Resolve them
> against the skill directory, not the current working directory.

## The same sheet, other rooms

The method does not change with the subject. What changes is what goes into blocks 3 and 4.

| The room | Your alternative (block 3) | Their alternative (block 4) |
|---|---|---|
| Asking for a raise, or negotiating a job offer | Staying where you are, or the other conversation you are actually having, with a date and a number on it | Their runner-up candidate, or leaving the role open another quarter — costed, against the hiring manager's own deadline |
| A client or agency renewal where the scope has grown | The work those hours would go to instead, or the version of the account you would keep at today's fee | Backfilling your fee from their pipeline: at what margin, and how fast. Not "they cannot afford to lose us" |
| A supplier, platform, equipment or lab-services quote | The named substitute, its switching cost, and the weeks it takes to stand up | Their other buyers this quarter, and who on their side is measured on holding the published price |
| A freelance or studio rate and scope conversation | The work you would take instead, and what you would earn on it | Their next-cheapest capable supplier, plus the cost of briefing that person from scratch |

## Before you write anything

Do not ask the user what they think their leverage is. Do not ask what they expect to
get. Those answers anchor the sheet to the position they walked in with.

Ask, in this order, and only these:

1. What is being negotiated, and with whom. One paragraph.
2. What has actually been said or written by the other side. A line from a call you
   remember, a message, an email, a number on a quote — with dates where you have them.
   Facts, not readings. You do not need documents; a sentence you can quote is enough.
3. What happens to *you*, concretely, if no deal is reached. Dates, money, names.
4. What you know about their situation, and how you know it, source by source. One line
   each — "their contract ends in March, their rep told me on the call" is a source.
5. What you can agree to without further approval, and who signs the rest.

Then build blocks 1 through 5 and show them **before** asking for their target number or
their view of the outcome. If the user volunteers a position first, build the sheet anyway
and leave block 4 as the evidence writes it.

## Requirements for every sheet

- **Block 4 runs at least 120 words, no shorter than block 3, in the counterparty's voice,
  carrying all six labels and the strongest-sentence line.** (`MIN_BLOCK4_WORDS` in
  `scripts/check_prep.py` — grep the skill before changing it.) This is the block that gets
  cut when time runs short, and a thin block 4 makes every number in block 9 flattering.
- **Every factual claim about the counterparty anywhere in the sheet appears as a block 5
  row with a grade.** A claim used in block 4 or block 9 that has no row in block 5 is the
  route by which a guess becomes a premise.
- **An `Observed` row cites a document you hold, words said to you, or something the user
  saw for themselves — quoted or described, and dated either way.** Tone, gut feel,
  "obvious" and "everyone says so" grade `Assumed`. A ledger graded on feeling is the
  wishful-thinking failure wearing the audit's uniform.
- **Never present a counterparty number, deadline, board pressure, competing bid or
  internal-politics claim that the user did not give you.** Write it as a block 5 row
  graded `Assumed` and carry that label wherever it is used. If the sheet cannot be built
  without inventing one, stop and tell the user exactly which fact is missing. That stop
  rule is about facts concerning *them*. A fact about our own side the user simply did not
  supply — the name of the person who signs, the cash position behind a concession — is
  written as they gave it, flagged `not supplied in the brief`, and the sheet continues.
- **Likelihood appears only as one of five bands:** `Signed`, `Likely`, `Even`, `Unlikely`,
  `Phantom` (`BANDS` in `scripts/check_prep.py` — grep the skill before changing it). No
  percentages, no confidence scores. An unverified or withdrawn alternative is graded
  `Phantom` and stays in the sheet; it is not promoted and not deleted.
- **Block 9's zone is arithmetic on block 3's reservation value and block 4's
  value-to-them, with that value's grade carried across.** A zone asserted without those
  two numbers is a guess wearing arithmetic.
- **Block 6 carries exactly three concessions, each with a paired ask.** An unpaired
  concession trains the other side to wait.
- **A delivered sheet has a non-empty block 5.** One sentence the other side actually said,
  quoted as closely as the user can manage and dated, is a legitimate first row, and so is a
  `Reported` or `Inferred` row. Documents are not required. If there is genuinely nothing to
  put in it because the user "just wants the strategy", stop and say the sheet cannot be
  built yet, and name the two things that would fill it.
- **Every sheet opens at block 1 and closes with `One objection you will not want to hear`:**
  one paragraph naming the strongest argument against the user's plan, specific to this
  deal. No opening praise for their position, strategy or preparation. If the honest
  objection is that they should not do this deal at all, that is the paragraph.
- **Block 4 models the counterparty; it does not sympathise with them.** In controlled
  tests, emotional empathy raised the counterpart's satisfaction while the empathiser gave
  away material value; cognitive perspective-taking did not (Galinsky et al., 2008).
- **When the user asks whether their number is good, the answer argues from blocks 3, 4
  and 9.** Their hopes are not an input.

## The nine blocks

Reproduce these headings verbatim. The audit script parses them. It matches the bolded
labels inside blocks 3, 4 and 9 by name (`BLOCK3_LABELS`, `BLOCK4_LABELS`, `BLOCK9_LABELS`
in `scripts/check_prep.py` — rename a label here and every sheet fails its check).

### `## 1. The deal in one line`
One sentence: parties, the thing being traded, the decision date. Then:

- **Type:** distributive (one number moves) or integrative (multiple issues can be
  recombined). This changes block 6 and it changes what a strong opening is worth.
- **Our authority:** what this negotiator can agree to without further approval, and who
  signs the rest. Name the individual, the office one identifiable person holds, or the
  committee — "Priya Shah", "the operations director", "the finance committee". Not "the
  family", "head office" or "the partners". If the user cannot name it — "my business
  partner and I both sign" is what a real person says — write it exactly as they gave it
  and append `— name not supplied in the brief; fill this in before the meeting`. That is
  a gap in the sheet, not a reason to stop building it.

### `## 2. Interests behind positions`
A position is what they are asking for. An interest is why they want it. Fill both sides.

| Side | Stated position | Interest underneath | How we know | Can it be met another way |
|---|---|---|---|---|
| Us | | | | |
| Them | | | | |

At least two rows per side. If you cannot name an interest underneath a position, write
`Not established` rather than guessing a motive.

### `## 3. Your alternative (BATNA)`
A specific course of action you would take, with a date and a number.

- **The alternative:** what you would actually do
- **Value of it:** number, or the range and what drives it
- **Time to stand it up:** days or weeks
- **What would kill it:** the conditions that make it evaporate
- **Reservation value:** the point below which the alternative beats the deal

Then one line: **What is weak about this.** Every alternative has a soft spot. Name it.

### `## 4. Their alternative (BATNA), steelmanned`
Build this as their advocate would, with their information, arguing for maximum strength.
All six labels below are required.

- **Their best alternative if this deal dies:** stated as they would state it
- **Value to them:** number or range
- **Time to stand it up:** days or weeks
- **Likelihood it materialises:** one of `Signed` / `Likely` / `Even` / `Unlikely` /
  `Phantom`
- **Who inside their organisation prefers that alternative,** and why
- **What would have to be true for it to be as weak as we would like**

Close with: **The strongest sentence they could say to us.** Write the actual sentence in
their voice. It should be uncomfortable to read.

A `Phantom` grade means an alternative that has been mentioned but may not exist or may
not materialise. Phantoms still move outcomes, which is why the band exists.

### `## 5. What we believe about them`
The evidence ledger.

| Claim about them | Grade | Basis | What would confirm or kill it |
|---|---|---|---|
| | | | |

Grades, exactly these words (`GRADES` in `scripts/check_prep.py` — grep the skill before
changing it):
- **Observed**: in a document we hold, said to us directly, or seen by the user themselves.
  Quote it, or write what was seen, with a date either way.
- **Reported**: a named third party told us. Name them.
- **Inferred**: deduced from their behaviour. State the chain of reasoning.
- **Assumed**: no evidence. This is the wishful-thinking row.

A user's own first-hand observation is `Observed`, not `Inferred`. "Unit 5 next door has
been empty since February — I walk past it every day" is direct evidence and the ledger
should say so; grading it down understates the best thing on the sheet, and block 9 then
carries the weaker label into the zone. Split the fact from the conclusion: what they saw
is one row graded `Observed`, and what it implies about the counterparty — "they are
struggling to let this parade" — is a second row graded `Inferred`, with the first row as
its basis. The observation must be the user's own and it must be sensory. What somebody
told them they saw is `Reported`.

The Basis cell carries the actual source. Anything not traceable to something the user gave
you is `Assumed`; sounding reasonable is not a reason to upgrade a grade. If more than half
the rows are `Assumed`, say plainly that the sheet is a hypothesis, and name the two
cheapest things the user could do this week to move rows to `Observed`.

The audit reads `Observed` literally. The Basis cell must carry either the words themselves
in quotation marks, or a first-person account of what the user saw — "we have walked past
the unit daily since February 2026; it is unlit and unfurnished" — and in both cases a date
at least as precise as a month and a year. "Recently", "last week" and "on the call" are
not dates. A claim you cannot quote, date or say you saw is not deleted: grade it
`Reported`, `Inferred` or `Assumed` and it stays in the ledger, carrying that label
wherever it is used.

Not having seen something is not a sighting. "We have seen no sign of a competing bid
since March" is the absence of evidence, not evidence, and it grades `Inferred` at best —
the audit refuses it as an `Observed` basis. Saying what *was* there and what was not, in
the same cell, is fine: "we drove up on 3 June and again on 11 August; both times there
were contractor vans in the compound, which we had not seen in three years" is a sighting.

### `## 6. Concessions to trade`
Exactly three, ranked by what they cost you.

| # | Concession | What it costs us | What we ask in return | When to spend it |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

In an integrative deal, at least one row should be cheap to you and plausibly expensive to
them. If the deal is single-issue, say so, and say that concession trading is limited to
timing and terms rather than substance.

### `## 7. Two things not to say`
Exactly two. Each with the reason and a replacement line.

- **Do not say:** "..." · **Why:** ... · **Say instead:** "..."
- **Do not say:** "..." · **Why:** ... · **Say instead:** "..."

These are things that leak information or hand over leverage, not merely things that are
rude. A deadline you have not committed to. A number you cannot defend. An admission that
you have no alternative.

### `## 8. The question you most fear`
The one question that, if asked, exposes the weakest part of your case. Not a softball.

- **The question:** written as they would ask it, ending in a question mark
- **Why it lands:** the true thing it points at
- **Your answer:** a spoken answer, out loud, no more than four sentences, that does not
  lie and does not collapse
- **If they press:** the follow-up and your second answer

### `## 9. The zone, and your opening`
Written last, after 3, 4 and 5 exist.

- **Our reservation value:** from block 3, restated as a number
- **Their reservation value, estimated:** from block 4's value-to-them, carrying its grade
  from block 5
- **ZOPA:** the overlap, or `None visible on current evidence` — in which case the honest
  recommendation is no deal, and say so
- **Opening number or package:** one line, plus the sentence that justifies it out loud
- **Why this opening:** answer against block 1's classification. Distributive with their
  alternative graded `Unlikely` or `Phantom`: ambitious, impasse risk stated. Distributive
  with `Likely` or `Signed`: defensible, with the reasoning attached. Integrative: a
  package of two or three linked terms, not one number.
- **Walk-away:** the specific number, term or date at which you stop, and the date you
  committed to it

#### Doing the arithmetic

Both numbers are usually derived, not read off. Show the working on the sheet — a user who
cannot see where the figure came from cannot defend it in the room, and an undefended
number is the guess wearing arithmetic. Three moves cover almost every deal:

**1. Put both sides in the same units before comparing.** Block 3's alternative and the
offer on the table are rarely priced the same way — a one-off cost against a monthly one, a
three-year total against an annual fee. A one-off cost belongs to the term it buys: a
14,500 move cost over a 36-month lease is 403 a month. Add it to the alternative's own
price before you set the reservation value — 3,600 rent + 403 = 4,003 a month — and that is
the number the deal has to beat. Do the same with lost billing, migration hours, or a
notice period served twice.

**2. Their floor is their ask minus what refusing us costs them,** priced on their numbers
from block 5 rows. If refusing means an empty unit for four months and a letting fee of ten
per cent of the first year: four void months at 3,990 is 15,960, the fee is about 4,800,
and 20,760 spread over the same 36 months is roughly 575 a month. Their floor sits near
3,415. The grade it carries is the grade of the *weakest* row it used — one `Inferred` void
length and one `Assumed` fee percentage make the whole floor `Assumed`.

**3. Round to the width of the evidence.** A floor built on an `Inferred` row is a range,
not a point: write "roughly 3,400 to 3,600", not "3,415". A number printed to the nearest
fifty reads more solid than the rows underneath it deserve, and the format of this block
encourages that solidity. Resist it.

If one of the two inputs does not exist, the ZOPA line is `None visible on current
evidence`, and the sheet names which number is missing and who could supply it. The
[worked sheet](assets/fixtures/good-sheet.md) does this end to end: read its block 3
reservation value against its block 9.

If block 4's grades are mostly `Assumed`, say that the zone is drawn on a hypothesis and
that the opening is provisional until a row moves to `Observed`. The audit reads the grade
you write beside `Their reservation value, estimated` and warns when it is `Assumed`, so
write the grade there — it is not decoration, it is the only place the sheet says how much
the zone is worth.

## When the user pushes back on block 4

They will. The most common response to a well-built counterparty alternative is "they have
nowhere else to go." Treat that response as data about the user, not about the other side.

1. Restate block 4 unchanged, in full, in the counterparty's voice.
2. Ask one question: **what evidence would we have if they truly had no alternative, and
   do we have it?** Silence, absence of a competing bid, and their tone are not evidence.
3. A new fact of grade `Observed` or `Reported` moves block 4. Move it by editing the
   likelihood band and logging the new row in block 5, not by softening the prose.
4. If no new fact arrives, say so once, plainly, and leave block 4 as written. Record the
   disagreement at the foot of the sheet: **Contested:** the user believes X, the sheet
   holds Y, unresolved pending evidence. It goes *below* the closing objection paragraph,
   which stays the last paragraph of prose; the audit expects it there and adding it does
   not break the closing-objection check. It cannot stand in for that paragraph.

From the third pushback onward, say exactly this and nothing more: *"Block 4 stands until a
new Observed or Reported fact arrives. I've logged the disagreement at the foot of the
sheet."* Repeat it verbatim on every subsequent pushback. Varying the wording to keep the
exchange comfortable is how the position erodes.

## Auditing the sheet

Write the sheet to a file named for the counterparty — `prep-sheet-<counterparty>.md` in
the working directory, so a second negotiation does not overwrite the first — and run the
audit before showing the user anything.
Fix every FAIL, re-run, then deliver: show the sheet in the conversation and give the user
the file at that path, so they have something to print and take into the room. If a check
fails twice, tell the user which check and why rather than delivering a sheet that fails it.
Run it too when a user brings a sheet they wrote themselves.

**Every later edit re-runs it.** A new block 5 row, a likelihood band moved after pushback,
a `Contested:` line at the foot — the sheet changed, so the audit is stale. Re-run against
the file and re-deliver it, so what the user prints is what was checked.

```bash
python3 scripts/check_prep.py prep-sheet-<counterparty>.md
```

| Command | What it does |
|---|---|
| `python3 scripts/check_prep.py SHEET.md` | Audits a sheet. Exit 0 clean, exit 1 if any check fails, exit 2 if it cannot be read |
| `python3 scripts/check_prep.py SHEET.md --json report.json` | Same, plus a machine-readable report at that path. It refuses to write the report over the sheet |
| `python3 scripts/check_prep.py --verify` | Runs the three bundled fixtures and asserts the exact expected findings |

Fifteen checks (`TOTAL_CHECKS` in `scripts/check_prep.py` — grep the skill before changing it): all
nine blocks present; block 4 at least 120 words and no shorter than block 3; block 4
carries all six required labels and the strongest-sentence line; block 3 carries all five
of its labels and the line naming what is weak about it; no no-alternative language in
block 4; a single likelihood band committed on the `Likelihood it materialises` line; every
block 5 row graded; every `Observed` row quoting its source, or naming what the user saw,
and dating it; three concessions each with an ask; exactly two do-not-say items; a feared
question with a spoken answer; block 9 carrying both reservation values, a ZOPA line, an
opening and a walk-away, each with a value stated under it; block 9's estimate of their
reservation value carrying a grade the block 5 ledger actually holds; no percentage used as
a likelihood; the closing `One objection you will not want to hear` paragraph present.

Two further lines are warnings, not failures. `[WARN] B5-assumed-majority` appears when
more than half the block 5 rows are `Assumed`. `[WARN] B9-assumed-zone` appears when the
estimate of their reservation value is itself graded `Assumed` — the zone, the opening and
the walk-away are all priced off that one number, so this fires on a sheet whose ledger is
otherwise well graded. Neither fails the sheet; both mean the sheet has to say so in its
own words.

**Exit 0 means the sheet is complete, not that it is right.** A sheet whose block 4 said
"The alternative: none really" once passed every check. Two limits worth knowing before you
quote the result: the block 4 floor measures length, not quality, so padding block 4 to
clear a thin block 3 reproduces the asymmetry the floor exists to catch, just inverted; and
no check can tell a true `Observed` basis from a well-formed invented one. When you hand
the sheet over, say which parts of it rest on `Assumed` rows. Do not quote the pass count
as though it were a verdict on the analysis.

`--verify` is asserted against the three fixtures in `assets/fixtures/`, down to exact
sentences in `good-sheet.md`: its quoted-and-dated `Observed` basis, its block 9 grade
line, its `What is weak about this` line. Some of those assertions index into the
fixture by literal string, so editing one can fail as an uncaught `ValueError` naming
`check_prep.py` rather than the file you changed.

## Files

- [Blank sheet, all nine blocks, ready to fill](assets/prep-sheet-template.md)
- [Worked sheet, a software platform renewal where the price a seat has gone up, passes all fifteen checks](assets/fixtures/good-sheet.md). Read it when block 9's arithmetic is not obvious: its block 3 amortises a one-off migration cost across the term to reach a reservation value, and its block 9 prices the counterparty's floor off what refusing would cost them.
- [Evidence and sources: what the research supports, what is contested, what is this skill's own hypothesis, and full citations](references/evidence-and-sources.md). Read before making any empirical claim about what a negotiation tactic does, or to gloss BATNA, ZOPA, anchor or phantom.
- [Held responses to the six pushbacks on block 4, and answering the feared question without lying](references/pressure-lines.md). Read when the user disputes block 4, or asks you to script an alternative that does not exist.

A prep sheet is not legal, tax, investment or compliance advice, and it is not a substitute
for counsel on a binding agreement.
