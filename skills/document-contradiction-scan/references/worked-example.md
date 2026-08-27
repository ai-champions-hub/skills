# Worked examples: two completed deliverables

| Section | Read it when |
|---|---|
| [The short example: an SOP against its next version](#the-short-example-an-sop-against-its-next-version) | The shape of the deliverable is in doubt. Four rows, the ordinary case |
| [The long example: a statement of work against its change order](#the-long-example-a-statement-of-work-against-its-change-order) | You need a ten-row table to hold its discipline on a dense document, and absence from B does not mean deletion |
| [The two shipped fixtures](#the-two-shipped-fixtures) | A `--verify` or `--verify-full` run failed and you need to know what it was asserting, or you want the list of silent failures the script is pinned against |

Two finished scans, end to end, so the shape is not in doubt.

**Start with the short one** - an SOP against its next version, four rows, the
shape most comparisons take. Read the long one after, or when you need to watch
a ten-row table hold its discipline on a dense document.

Neither example depends on your industry. Substitute your own pairing: a
supplier contract against its renewal quote, a policy against its revision,
brand guidelines v2 against v1, a study protocol against its amendment. The rows
change; the rules do not.

---

## What is in this file

- [The short example - an SOP against its next version](#the-short-example-an-sop-against-its-next-version): the whole run in miniature, when you want the shape before the detail
- [The long example - a statement of work against its change order](#the-long-example-a-statement-of-work-against-its-change-order): a real pair, with the money and the dates that move
- [What the script returned](#what-the-script-returned): the raw findings, before anyone judged them
- [The deliverable](#the-deliverable): what the reader actually receives, written out in full
- [What this example is meant to teach](#what-this-example-is-meant-to-teach): the four judgements the script cannot make for you
- [The two shipped fixtures](#the-two-shipped-fixtures): what `--verify-full` runs, and what each one is guarding

## The short example: an SOP against its next version

`wb_sop_v1.txt` against `wb_sop_v2.txt`, eight sections in v1. No fixtures ship
with this one and `--verify-full` does not assert it; it is here because it is
the ordinary case - two versions of the same document, where absence from B is a
candidate deletion rather than a term left unvaried.

Script output, abbreviated:

```
Sections: 8 in A, 7 in B, 7 aligned, 1 A-only, 0 B-only
Numbers: 15 in A, 15 in B, 12 paired, 10 agree, 2 differ
COVERAGE: 12 of 15 figures in A were actually compared (80.0%). The remaining 3
were NOT compared to anything. Do not describe this document as checked.
Hedge-density shifts: 0
Shared ambiguous dates (identical in both, still unresolved): 1
```

### Contradiction scan: wb_sop_v1.txt against wb_sop_v2.txt

Coverage: 8 of 8 sections visible in A, 7 of 7 in B. The script compared 12 of
15 figures in A (80.0%); the three it did not pair were read by hand and are
listed under Could not assess.
Scan run 25 August 2026. Valid only for these exact files.

B is the later version of the same document, so absence from B is a candidate
deletion, not "unchanged". The A-only list is therefore read first.

### Present in A only (candidate deletions - read first)

- `6. Safety Note` (L41, 18 words) - fume-hood handling of methanol transfer
  buffer. Written up as row 1.

### Findings

| # | Type | A: verbatim quote and location | B: verbatim quote and location | What changed | Why it matters | Who decides |
|---|---|---|---|---|---|---|
| 1 | OMISSION | "6. Safety Note. Methanol transfer buffer must be prepared and handled in a fume hood." (L41-42) | No safety section anywhere in B | The whole safety section is absent from v2 | v2 is the version at the bench. Nothing in it tells the operator to use a fume hood, and neither file records why the section went. **No number changed, so nothing automated surfaces this** | Lab manager, with whoever owns safety |
| 2 | NUMBER-DIFFERENCE | "dilute primary antibody 1:1000 in blocking buffer" (4. Immunoblotting, L26) | "dilute primary antibody 1:500 in blocking buffer" (4. Immunoblotting, L25) | 1:1000 to 1:500, twice the antibody | Doubles antibody used per run, and images taken under v1 were exposed at the other dilution. No revision note anywhere in v2 records the change | Protocol owner |
| 3 | TONE-SHIFT | "Membranes may be incubated overnight at 4C; results are approximately reproducible and could vary with antibody lot" (5. Incubation, L33) | "Membranes are incubated overnight at 4C; results are fully reproducible and will not vary with antibody lot" (5. Incubation, L32) | "may" to "are"; "approximately" to "fully"; "could vary" to "will not vary" | v2 states as fact what v1 held open, and the lot-to-lot caveat is gone. **The section is 24 words, so the script skipped it and reported 0 hedge shifts; this came from reading** | Protocol owner |
| 4 | UNRESOLVED | "Version 1.0, approved 03/04/2026" (title block, L3) | "Version 2.0, approved 03/04/2026" (title block, L3) | Nothing. Both dates read identically | 03/04/2026 is day/month ambiguous and both versions carry it, so v2 appears approved on the same day as v1. Either the date was copied forward or the approval record is wrong. I did not guess the convention | Whoever holds document control |

### Present in B only (candidate additions)

- None.

### Differences you predicted that I did not find

- You expected the centrifuge speed to have moved. Both versions read
  `12,000 x g for 10 minutes` (3. Lysis, L19 in A, L18 in B). No difference.

### Differences I found that you did not predict

- Rows 1, 3 and 4.

### Could not assess

- The three figures in A the script did not pair: the `1.5 mL` tube volume, the
  `20 mL` wash volume and the `2 h` room-temperature alternative. Read by hand,
  all three are unchanged in B - but the script did not check them, and neither
  did anything else until now.
- Whether the deletion at row 1 was deliberate. Neither file carries a revision
  history.

### Cosmetic differences: 6. Listed in full at the end.

No renumbering: v2 left the surviving sections at their v1 numbers, so the gap
where `6.` used to be is visible in the file. Had it closed the gap, the script
would have listed the mapping under `RENUMBERED SECTIONS` and every reference to
a section by number - in the file, and in the training deck that cites it -
would have needed checking.

### Filtered out before the table: 1

- One of the two number differences the script reported is `Version 1.0`
  against `Version 2.0`, printed as `1 -> 2 (+100.0 percent relative)`. A
  version number is not a fact the document asserts, so it does not get a row.
  What did survive the filter is row 4: the version moved and the approval date
  did not, which is a records finding rather than a number one.

**What the short example is for.** The deleted safety section is finding number
one, and no automated diff would have ranked it first: a deletion produces no
changed line to look at. Row 3 is a tone shift in a 24-word section, which the
script does not check at all. Row 4 is not a difference and is still a finding.
And nothing here resolves anything - rows 1 and 3 name the protocol owner and
the lab manager, because that call is not the analyst's to make.

---

## The long example: a statement of work against its change order

`sow_v3.txt` against `change_order_2.txt` - an agency statement of work,
twelve sections, against the change order that varies it for the renewal
period. No fixtures ship with this one either. It is here because it is the
hardest shape to report honestly: the change order does not replace the SOW, it
varies it, so absence from B is not a deletion, and the whole A-only list has to
be read with that in mind.

Read the *rows* rather than the subject matter: a term in one document and not
the other, a number restated differently, a timing change with no number in it,
an arithmetic consequence nobody wrote down. Each has an equivalent in a
supplier contract against its renewal quote, brand guidelines v1 against v2, or
a study protocol against its amendment, and the deciders named in the table
("Commercial lead", "Account director") are whoever plays that role where you
work.

Nothing in this example is asserted mechanically. A separate, deliberately
dense pair of documents ships with the skill for that, and is described in
[the two shipped fixtures](#the-two-shipped-fixtures) at the end of this file.

| Section | What it shows |
|---|---|
| [What the script returned](#what-the-script-returned) | The raw run output, and the coverage line to read before anything else |
| [Present in A only](#present-in-a-only-candidate-deletions---read-first) | Why absence from a change order is not a deletion, and how to say so. It sits above the table, where deletions belong |
| [The findings table](#the-deliverable) | Ten rows, each with both sides quoted and a named decider. It sits below the A-only list, as the template requires |
| [Present in B only](#present-in-b-only-candidate-additions) | Terms the change order adds |
| [Predicted and not found / found and not predicted](#differences-you-predicted-that-i-did-not-find) | How the pre-registered expectation list is reported back |
| [Could not assess](#could-not-assess) | Ambiguous dates, unpaired figures, documents referenced but not provided |
| [What this example is meant to teach](#what-this-example-is-meant-to-teach) | The three rows an automated diff would miss, and why no row resolves anything |

## What the script returned

```
Sections: 12 in A, 10 in B, 8 aligned, 4 A-only, 2 B-only
Numbers: 14 in A, 10 in B, 9 paired, 3 agree, 6 differ
COVERAGE: 9 of 14 figures in A were actually compared (64.3%). The remaining 5
were NOT compared to anything. Do not describe this document as checked.
Dates: 1 in A, 1 in B, 1 paired, 1 agree, 0 differ
Hedge-density shifts: 0
Shared ambiguous dates (identical in both, still unresolved): 1
Unpaired numbers inside aligned sections: A 2, B 0
UNACCOUNTED FIGURES: 2 in A and 0 in B sit inside an ALIGNED section and have no
figure of the same value in the section they align with. The section matched, so
nothing above counts them. These are candidate omissions - read them.
Total candidate findings: 15
```

Run time under one second. Exit code 1, meaning candidates were found.

**Read the coverage line before anything else.** 64.3% is what the script
compared. The other five figures in A were not compared to anything, and three of
the ten rows below came from reading, not from the script.

---

## The deliverable

### Contradiction scan: sow_v3.txt against change_order_2.txt

Coverage: 12 of 12 sections visible in A, 10 of 10 in B. No section gap. The
script compared 9 of 14 figures in A (64.3%); the unpaired five were read
manually and two of them together produced row 10.
Scan run 25 August 2026. Valid only for these exact files.

A is the governing document. B is the change order. Absence from B therefore
means "not varied," not "deleted." Every row below is a variation, not a
deletion, unless it says otherwise.

### Present in A only (candidate deletions - read first)

Under a change order these are terms the change order does not vary, so they
remain in force. Listed first anyway, because if this document were a
restatement of the whole SOW rather than a change order, every one of them would
be a deletion - and the reader needs to have made that determination
consciously, before reading a single row.

- `8. Named Team` (L57, 34 words) - names 3 individuals and gives the client a
  30-day replacement window if one of them leaves. Unvaried, so it continues to
  apply - and row 6 halves the senior-designer commitment without touching it.
- `9. Subcontracting` (L61, 26 words) - no subcontracting without the client's
  written consent, to be given or withheld within 10 business days. Unvaried.
  Notable because the change order grants commercial concessions and no
  subcontracting relief.
- `11. Governing Law` (L66, 12 words) - England and Wales. Unvaried, and the
  change order states no governing law of its own.
- `STATEMENT OF WORK` (L1, title block) - a title, not a term.

### Findings

| # | Type | A: verbatim quote and location | B: verbatim quote and location | What changed | Why it matters | Who decides |
|---|---|---|---|---|---|---|
| 1 | CONTRADICTION | "the Monthly Retainer shall be $48,000 per month for the Services described in Section 2" (3. Fees, L23) | "the Monthly Retainer shall be $42,000 per month with respect to the Renewal Period" (3. Fees, L21) | $48,000 to $42,000, a cut of $6,000 a month | Two documents give different answers to the same question: what the client pays each month. Which controls turns on precedence language that appears in neither file | Commercial lead |
| 2 | CONTRADICTION | "the Agency is paid a commission of 12.0% of gross media spend" (3. Fees, L26) | "the Agency is paid a commission of 9.5% of gross media spend during the Renewal Period" (3. Fees, L24) | 12.0% to 9.5%: 2.5 percentage points, 20.8% relative | Same as row 1. The script paired these two at a context match of only 0.44, barely above the 0.34 default, because the sentences were rewritten; a stricter setting would have dropped the pair and left this to be found by reading | Commercial lead |
| 3 | CONTRADICTION | "ending on the second anniversary of the Effective Date" (1. Term, L8) | "ending on the third anniversary of the Effective Date" (1. Term, L7) | Engagement extended by one year | The two documents give different answers to the same question: when the engagement ends. It also extends the period the retainer is payable over. **The script did not find this: the numbers are spelled out as words** | Commercial lead, then legal |
| 4 | CONTRADICTION | "invoiced monthly in advance on the first business day of each month" (3. Fees, L28) | "invoiced monthly in arrears on the last business day of each month" (3. Fees, L26) | Advance to arrears | A cash-timing change worth roughly one month of fees at the start of the renewal, and it moves when the work can be billed. **No number changed, so no automated check catches this** | Finance, with the commercial lead |
| 5 | NUMBER-DIFFERENCE | "any change increasing the Monthly Retainer by more than 10% requires written approval from the Client's Marketing Director" (5. Client Approvals, L44) | "any change increasing the Monthly Retainer by more than 25% requires written approval from the Client's Marketing Director" (5. Client Approvals, L37) | 10% to 25%, 15 percentage points | Not a price change: an approval threshold. It lets roughly a quarter of the retainer be added in scope before anyone on the client side has to sign | Marketing Director, then procurement |
| 6 | NUMBER-DIFFERENCE | "the Agency shall assign not less than 2.0 full-time equivalent senior designers" (2. Scope and Deliverables, L18) | "the Agency shall assign not less than 1.0 full-time equivalent senior designer" (2. Scope and Deliverables, L16) | 2.0 FTE to 1.0 FTE | Halves the senior staffing behind a deliverables list Section 2 did not otherwise change. Unlike rows 1 and 2 this sentence is not scoped to the Renewal Period, so a change order restating it differently is more likely an error than an override | Account director, then the commercial lead |
| 7 | NUMBER-DIFFERENCE | "total fees payable under this Statement of Work shall not exceed $750,000" (3. Fees, L35) | "total fees payable under this Statement of Work shall not exceed $900,000" (3. Fees, L29) | $750,000 to $900,000 ceiling | A whole-engagement cap restated differently in a document that varies one period. Either the SOW was amended elsewhere or one of these is stale | Commercial lead |
| 8 | NUMBER-DIFFERENCE | "a campaign performance report within 30 days of each month end" (6. Reporting, L49) | "a campaign performance report within 15 days of each month end" (6. Reporting, L42) | 30 days to 15 days | Favourable to the client. Confirm the agency can actually meet it before anyone plans around it; the same section still puts the annual summary at 60 days | Account director |
| 9 | UNRESOLVED | "\"Effective Date\" means 03/04/2026." (1. Term, L11) | "\"Effective Date\" means 03/04/2026." (1. Term, L10) | Nothing. Both documents agree | The date is day/month ambiguous and could be 3 April or 4 March 2026. Both documents inherit the ambiguity, and every deadline keyed to it - including the anniversary at row 3 - inherits it too. The script refused to normalise it and listed it as a shared ambiguity | Whoever signed, in writing |
| 10 | OMISSION | "out-of-scope work is billed at a blended rate of $145 per hour, derived from the Schedule B rate card" (3. Fees, L31-32) | No hourly or blended rate anywhere in B | The rate card is not addressed | The $145 blend was derived from a staffing mix that assumed two senior designers at $180 per hour. Row 6 halves that and nothing recomputes the blend. Both figures sat in the script's unpaired list, which is where this was found | Commercial lead and account director, jointly |

### Present in B only (candidate additions)

- `12. Most-Favoured Pricing` (L49, 23 words) - election right over any lower
  Monthly Retainer the Agency grants a client of comparable annual spend, being
  $250,000 or less. No counterpart in the SOW. Whether the SOW's change-control
  clause lets a term of this scope enter by change order is a question I did not
  answer.
- `CHANGE ORDER NO. 2` (L1, title block).

### Differences you predicted that I did not find

- You expected the revision limit to have dropped. Both documents read
  "three (3) rounds of revisions per deliverable" (2. Scope and Deliverables,
  L15 in A, L14 in B). No difference - it is one of the three figures the script
  paired and found in agreement.

### Differences I found that you did not predict

- Rows 3, 4, 6, 7 and 10. Row 4, the shift from fees invoiced in advance to
  fees invoiced in arrears, involves no changed number and no changed section
  heading and would not appear in any automated comparison.

### Could not assess

- No precedence or order-of-priority clause appears in either file. Every row
  above that says "which controls" depends on language I was not given. Ask for
  the signed SOW and anything it sits under.
- The 03/04/2026 ambiguity in row 9.
- Whether the SOW's change-control clause permits a change order to vary the
  whole-engagement cap at row 7 or the approval threshold at row 5. Section 4 is
  one sentence and refers to "the process set out in the Master Services
  Agreement", which I was not given.
- The five figures in A the script did not pair. Two of them are row 10. The
  other three are the `3` named individuals and the `30`-day replacement window
  in Section 8 and the `10` business days in Section 9, none of which has any
  counterpart in B.

### Cosmetic differences: 0. Every difference between these two files is
substantive. Nothing here differs by wording or formatting alone, which is
itself worth stating - a pairing with no cosmetic noise was drafted, not
re-drafted. No renumbering either: the change order carries its own numbering
and does not restate the SOW's, so the script reported none and none was
expected.

### Filtered out before the table: 0

Every one of the script's six number differences is in the table, and the one
date pair it found agrees. Neither document carries a version block or a
preparation date, so there was nothing of that kind to discard. Say the count
even when it is zero - a reader who knows nothing was filtered does not have to
wonder what you dropped.

---

## What this example is meant to teach

**Three of the ten rows would not survive an automated diff.** Rows 3 and 4
involve no changed digits. Row 10 is an arithmetic consequence of a change
rather than a change itself, and was found in the unpaired-number list.

The script's job was to locate candidate differences and hand over the
locations, within the coverage percentage it prints. **It does not guarantee
completeness.** It compared 9 of 14 figures here. The reading was the work.

**No row resolves anything.** Row 1 does not say the change order controls. Row
9 does not pick a date. Row 10 does not recompute the blended rate. Each names a
decider instead. That is the constraint that makes the output usable by a
professional and it is the first thing an unconstrained model breaks.

---

## The two shipped fixtures

Two different pairings, verified two different ways. Their headline
counts coincide - both read `11 in A, 8 in B, 7 paired, 63.6%` - and
that is a coincidence, not a discrepancy to chase.

### The built-in fixture: an advisory agreement and its restatement

Compiled into the script itself, so it needs no files on disk. `--verify`
asserts every number below and exits 3 if any stops being true.

- Sections: **8 in A, 8 in B, 7 aligned**. A only: **`4. Termination`**. B only:
  **`8. Arbitration`**. The deleted termination article is the finding a reader
  scanning for changed numbers would miss.
- Numbers: **11 in A, 8 in B, 7 paired, 2 agree, 5 differ** - **63.6% coverage
  of A**, which is typical and is why the coverage line exists. The five: term
  `24` to `36` months, management fee `1.25%` to `1.45%` (+0.20 percentage
  points), minimum fee `$50,000` to `$75,000`, performance fee `10%` to `15%`,
  reporting window `45` to `60` days. The `6%` hurdle and the `90`-day annual
  window agree.
- Dates: **2 differ**, both effective dates, `2026-01-15` to `2026-03-01`.
- Hedge-density shift: **1**, on `5. Performance Discussion`, **23.26 hedges per
  100 words in A against 3.12 in B**. Dropped: `no assurance`, `approximately`,
  `could`, `may`, `subject to`. Certainty added: `clearly`, `confirms`,
  `delivers`, `ensures`, `fully`, `proven`. Both versions state 8% annually.
  Only one of them qualifies it.
- Unpaired numbers inside aligned sections: **1 in A, 1 in B**, **0 of them
  unaccounted for** - the two `8%` figures, unpairable because the sentences
  around them were rewritten, but each stated by the section the other aligns
  with. Unpaired numbers inside an aligned section are prime reading targets,
  not leftovers. The ones the matching section never states are counted
  separately as `UNACCOUNTED FIGURES` and they carry the exit code, so a
  numbered obligation that survives only as an unpaired figure cannot exit 0.

`--verify` also asserts the cases that once failed silently: `-500,000` against
`500,000` is one difference, not "2 agree"; `(1,234,567.00)` equals
`-1,234,567.00`; `150 bps` equals `1.50%`; a currency counts however the
document writes it, so `$100,000` against `£100,000`, `100,000 dollars` against
`100,000 euros`, `USD 100,000` against `EUR 100,000` and `$100,000` against
`100,000 euros` are each a `UNIT-MISMATCH` naming both currencies and never an
agreement, and `USD 100` against `CAD 100` is one too - while `$100` against
`USD 100` still agrees, because a bare dollar sign genuinely might be that USD,
`$25,000` against `$30,000` is still an ordinary difference and `$10,000`
against `10,000 dollars` still agrees; a dropped `$2,500` late fee that shows up
only as an unpaired figure inside an aligned section exits 1, and a document
compared with itself still exits 0; `2026-02-29` is `DATE-INVALID`;
`2. Management Fee` aligns with `2. Management Fees and Expenses`; a deleted
`Schedule C` is named as the deletion rather than the surviving `Schedule D`;
`0.125` is a US figure and not a European `125`; a tracked change in a .docx is
read and warned about; a table keeps its own heading; embedded "SYSTEM:" text
is reported, not obeyed.

---

### The fund agreement and its side letter

Neither worked example above ships as files. Two documents do, for machine
verification only: `assets/fixtures/lpa_original.txt` (63 lines) and
`assets/fixtures/lpa_side_letter.txt` (46 lines) - a synthetic
investment-fund agreement and the letter that varies it for one investor. They
are not a model deliverable. They are the regression case, deliberately dense
because a pairing that stresses every part of the script at once is what a
regression case is for.

```bash
python3 "$SCRIPT_DIR/align_documents.py" --verify-full
```

runs the script over those two files and exits 3 unless it still returns
exactly this:

```
Sections: 10 in A, 8 in B, 6 aligned, 4 A-only, 2 B-only
Numbers: 11 in A, 8 in B, 7 paired, 1 agree, 6 differ
COVERAGE: 7 of 11 figures in A were actually compared (63.6%). The remaining 4
were NOT compared to anything. Do not describe this document as checked.
Dates: 1 in A, 1 in B, 1 paired, 1 agree, 0 differ
Hedge-density shifts: 0
Shared ambiguous dates (identical in both, still unresolved): 1
Unpaired numbers inside aligned sections: A 2, B 0
UNACCOUNTED FIGURES: 2 in A and 0 in B sit inside an ALIGNED section and have no
figure of the same value in the section they align with. The section matched, so
nothing above counts them. These are candidate omissions - read them.
Total candidate findings: 14
```

Six number pairs are asserted alongside those counts: `2.00%` to `1.75%`, `20%`
to `17.5%`, `75%` to `66.7%`, `$750,000,000` to `$900,000,000`, `60` days to
`45` days, and `2.0%` to `1.0%`. Edit either fixture and `--verify-full` fails
until the counts and pairs printed here are updated to match what the script
returns. Nothing else in this file is asserted mechanically.
