# Finding types, with the edge cases

Every difference gets exactly one type. If you cannot choose, the type is
`UNRESOLVED` and you say why. Do not pick a type to look complete.

Read the one type you are deciding about. The sections are independent.

| Type | Go here when |
|---|---|
| [COSMETIC](#cosmetic---same-fact-different-words) | Same obligation, number and party, different phrasing or formatting, and you need the line between reformatting and a substantive edit |
| [NUMBER-DIFFERENCE](#number-difference---different-value-for-the-same-fact) | Two figures differ and you must decide whether it is definitional, a revision or a real conflict. Percentage points, bps, accounting parentheses, wrongly paired figures |
| [OMISSION](#omission---present-in-one-absent-in-the-other) | Something exists in one document and not the other, and you need the difference between deleted, moved and renamed |
| [REVISION](#revision---a-claim-that-changed-between-versions) | Both statements were true at their own date and you need a date on each side |
| [CONTRADICTION](#contradiction---both-cannot-be-true) | Both cannot be true at once, and you need the one-sentence incompatibility plus the decider |
| [TONE-SHIFT](#tone-shift---hedged-prose-smoothed-into-declarative-prose) | Nothing numeric changed but the hedges did |
| [UNRESOLVED](#unresolved---you-cannot-classify-it-from-the-text) | The text alone will not settle it, including instruction-like text embedded in a document |

---

## COSMETIC - same fact, different words

Same obligation, same number, same party, different phrasing or formatting.

> A: "The supplier shall deliver a quarterly report within 45 days."
> B: "Within 45 days of each quarter end, the supplier will deliver a quarterly report."

Count these and list them at the end. They are not worth the reader's attention
individually, but the count is worth stating, because a document with 40 cosmetic
edits and 2 substantive ones was probably re-drafted rather than amended, and
that changes how carefully the rest needs reading.

**The trap.** A rewrite can carry a substantive change inside cosmetic noise.
"shall" to "will" is cosmetic in most drafting. "shall" to "may" is not - it
converts an obligation into a discretion. "shall use best efforts" to "shall use
reasonable efforts" is not cosmetic either. When a verb of obligation changes,
it is a `REVISION` or a `CONTRADICTION`, never `COSMETIC`.

---

## NUMBER-DIFFERENCE - different value for the same fact

The script emits this label and nothing stronger. It means only "these two
figures are not the same." Whether that is a `CONTRADICTION`, a `REVISION` or a
definitional difference is your call, made after reading both quoted sides.

> A: "the platform fee shall be 2.00% per annum" (Sec. 3, L23)
> B: "the platform fee shall be 1.75% per annum" (Sec. 3, L22)

On two percentage figures the script reports the gap in **percentage points**
first and the relative change second: `2.00%` to `1.75%` is `-0.25 percentage
points; -12.5% relative`. Carry the percentage-point figure into the
deliverable. "A 12.5% cut" will be read as percentage points by somebody.

Basis points and percent are the same unit to the script: `150 bps` is
normalised to `1.50%` and reported as agreeing with it, with the conversion
noted. `UNIT-MISMATCH` is reserved for genuinely incomparable pairs, such as a
percent against a currency amount.

**A figure inside a heading is a `NUMBER-DIFFERENCE` like any other, and it
reaches you from a different block.** The script skips a heading's leading
figure when it extracts numbers - otherwise `6. Fees` against `6. Fees` would
be a number pair on every numbered section - so `4 Degree Storage` against `8
Degree Storage` appears in no number finding at all. It is listed under
`FIGURES IN HEADINGS THAT CHANGED`. Do not confuse that block with
`RENUMBERED SECTIONS`, which means the opposite: there, nothing changed value
and the numbering shifted; here, nothing shifted and a value changed. A changed
heading figure goes in the table with both headings quoted, never on the
cosmetic line.

**`UNIT-MISMATCH` is a script label, not a type.** There is no eighth column
value. A `UNIT-MISMATCH` goes into the table as **`UNRESOLVED`**, with both
units named exactly as each document writes them and a sentence saying what
would settle it - the clause naming the currency of account, the base the
percentage is taken on, the conversion rate and its date. It becomes a
`NUMBER-DIFFERENCE` only when the documents themselves establish that the two
units measure the same thing, and then you quote the line that establishes it.
Writing `NUMBER-DIFFERENCE` over a `UNIT-MISMATCH` tells the reader the figures
were compared. They were not.

**Two currencies are two units.** The currency is part of the figure however the
document writes it - as a symbol, as an ISO code, or in words, before or after
the figure - so `$100,000` against `£100,000`, `100,000 dollars` against
`100,000 euros` and `USD 100,000` against `EUR 100,000` all come back as a
`UNIT-MISMATCH` naming both currencies, never as an agreement. Matching digits
in different currencies are the error, not evidence there is none. A bare figure
against a currency figure (`50,000` against `$50,000`) is still the same fact
written twice and is compared normally.

**A written currency names a set of currencies, not one currency.** `$` is USD
in a US contract and CAD, AUD, NZD, SGD, HKD or MXN elsewhere; `dollars` is
exactly as ambiguous as `$`; `¥` is JPY or CNY. `US$`, `USD` and `US dollars`
are none of them ambiguous. So the script reports a mismatch only when the two
sets cannot overlap: `USD 100` against `CAD 100` is a finding, and `$100`
against `USD 100` is not. Read that second result as compatible, not as
confirmed - the two amounts may still be in different currencies, and the
document has not said. Currency stated anywhere other than next to the figure -
in a preamble, a schedule heading, a column header, a footnote - is not joined
to the figure by the script. Confirm it yourself before carrying any figure into
the table as agreeing.

**Before you call it a conflict, confirm all five are the same on both sides:**

| Check | Failure it prevents |
|---|---|
| Same measured thing | The fee against the total cost of the engagement; sign-ups against qualified leads; cell count against viable cell count |
| Same basis | Net against gross; per-unit against total; budget committed against budget actually spent |
| Same period | Monthly against annualised; trailing twelve months against calendar year; a single run against a pooled result |
| Same entity or scope | Company-wide against one team; all channels against one channel; all sites against one site |
| Same units | Percent against basis points; thousands against millions; mL against L |

If any of the five differs, the finding is a **definitional difference**, not a
conflict. Report it as `UNRESOLVED` with the two definitions quoted, and
say which definition each figure uses. A definitional difference reported as a
conflict destroys your credibility on the findings that are real.

**The script's pairing is a candidate, not a conclusion.** Two figures in one
sentence can be matched to the wrong counterpart. Read the quoted context on
both sides of every pair before it enters the table.

---

## OMISSION - present in one, absent in the other

A section, a defined term, a condition, a carve-out, an exception, a party, a
signature block, a schedule, a cross-reference to something that no longer
exists.

> A: `6. Safety Note` - 18 words, requires methanol transfer buffer to be
> prepared and handled in a fume hood.
> B: no corresponding section.

**Report omissions above additions.** People read for what was added because
additions are visible. A deleted protection is invisible by construction. The
A-only list sits above the findings table for this reason.

**Sub-case worth its own line: the orphaned cross-reference.** If B deleted
section 6 but another line in B still says "handle as described in section 6,"
that is not an omission, it is a defect. Flag it separately and loudly. The
same defect arrives quietly when B closed the gap instead: sections 7 and 8
became 6 and 7, every heading still aligns, and "section 6" now resolves to a
clause it was never written about. The script lists that mapping under
`RENUMBERED SECTIONS`; read every numbered cross-reference against it.

**The figures inside a deleted section go with it.** They will show up in the
script's uncompared remainder, because there was no counterpart section to
compare them to. They are not unassessed leftovers and they do not belong under
"Could not assess". Name them in the `OMISSION` row - "and with it the 95%
threshold, the 2% credit and the 10% cap" - so the reader sees the size of what
went, not just the heading. The exception is the instrument where absence means
"not varied": under a change order or a side letter there is no `OMISSION` row
for them to join, so they stay under "Could not assess" with one line saying the
other document never addressed that section.

**Never infer intent.** "Section 6 was removed" is a finding. "Section 6 was
removed to save time on the run" is not in the document.

---

## REVISION - a claim that changed between versions

Both statements can be true, each as of its own date. This type only exists when
each side carries a date.

> A (report for the quarter ended 30 September 2025): "Budget remaining on the
> programme is $88,000."
> B (report for the quarter ended 31 December 2025): "Budget remaining on the
> programme is $79,000."

Nothing is wrong here. A figure moved between periods. What makes it a finding
is when the movement is inconsistent with something else in the same document -
the drop in remaining budget does not reconcile to the spend reported beside it
- or when the direction contradicts the narrative.

Say plainly which of those you are reporting. "This number changed" is often not
worth a row. "This number changed and the stated reason does not account for the
change" is.

---

## CONTRADICTION - both cannot be true

The rarest and most valuable type. State the incompatibility in one sentence.

> A (Master Services Agreement, Sec. 5): "the monthly retainer shall be $12,000
> and covers up to 40 hours of work"
> B (the SOW signed under it, Sec. 2): "the monthly retainer is $12,000 and
> covers up to 30 hours of work"

Whether this is a genuine contradiction or a permitted variation depends on
whether the master agreement lets an SOW change the hours, and on whichever
document says which one controls. **You do not decide that.** You quote both,
state that the two documents give different answers to the same question, note
that resolution turns on the precedence language, and name the person who owns
the contract as the decider.

Other shapes to look for:
- Two effective dates for the same event.
- A consent threshold stated twice at different levels.
- A defined term used with two different meanings.
- A narrative claim contradicted by a number in the same document set.
- A summary that asserts something the source document does not support.

---

## TONE-SHIFT - hedged prose smoothed into declarative prose

This is the finding most comparisons miss, because nothing numeric changed.

> A: "Early results suggest the effect may not hold at scale and are subject to
> further testing."
> B: "The effect holds at scale and reflects a proven method."

Same topic, same section, no number changed. The claim changed completely.

The script measures hedge density per aligned section pair and lists the hedge
terms that disappeared and the certainty terms that appeared. Use it as a
pointer, then read the section. Report with both verbatim quotes and the specific
words dropped.

**The script skips any aligned section under 25 words in either version**, so
executive summaries, slide notes, safety warnings and short copy blocks are
never checked automatically and will be reported as zero shifts. Compare those
two versions word for word yourself.

**Report it as a substantive finding, in the table, not as a style note.** A
qualifier that was removed was removed by somebody. Who, and on what basis, is a
question for a named human.

Hedges the script watches for include: may, might, could, approximately,
substantially, materially, we believe, intend, seek, target, no assurance,
subject to, estimated, potential, likely, preliminary, unaudited, indicative,
reasonable efforts, best efforts. Certainty terms include: will, guarantees,
ensures, delivers, always, clearly, fully, proven, confirms, eliminates, final,
binding.

---

## UNRESOLVED - you cannot classify it from the text

Use it. It is a real answer.

Common causes: a definitional difference you cannot resolve without the
underlying data; a cross-reference to a document you were not given; an
ambiguous date; a scanned page you could not read; a table whose structure did
not survive extraction.

Each `UNRESOLVED` row states what you would need in order to classify it. That
sentence is often the most actionable line in the whole deliverable.
