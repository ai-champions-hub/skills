# Recipes by document pair

What to look for, and the failure specific to each pairing. Run the script on
every pair regardless; these are what you read for afterwards.

Go to your pairing. The sections do not build on each other.

| Pairing | What this section is for |
|---|---|
| [A contract or SOW against its renewal, amendment or variation](#a-contract-or-sow-against-its-renewal-amendment-or-variation) | Absence means deletion in a replacement and unchanged in an amendment - opposite readings. Precedence clauses, renumbering, redefined terms, redlined Word files |
| [This period's report against the last one](#this-periods-report-against-the-last-one) | Narrative reversals, tone laundering, disappeared sections, restated prior-period figures, changed benchmarks or definitions |
| [A summary against its source](#a-summary-against-its-source) | The asymmetry: the source is A, the summary is B. What the summary asserts and the source does not support |
| [Two versions of a policy, SOP, protocol or spec](#two-versions-of-a-policy-sop-protocol-or-spec) | Scope, obligations, thresholds and spec values that moved between versions - plus the limit: this reads the written spec, never the artwork or the file |
| [A proposal against the RFP or brief it answers](#a-proposal-against-the-rfp-or-brief-it-answers) | Requirements with no response, responses that restate without committing, added conditions |
| [An invoice or statement against the agreement that governs it](#an-invoice-or-statement-against-the-agreement-that-governs-it) | Amount charged against amount permitted, notice periods, entity names. Payment instructions are out of scope and must not be verified here |
| [Three or more documents](#three-or-more-documents) | Reading order across pairs, and why findings from different pairs never merge into one row |

---

## A contract or SOW against its renewal, amendment or variation

**Order the documents deliberately.** A is the agreement in force. B is the one
that replaces or modifies it. The A-only list is then a list of things the new
document did not carry forward, which is the question the reader actually has.

Look for:
- Terms in A with no counterpart in B. In a replacement or a renewal, absence
  usually means deletion. In an amendment or a variation letter that sits on top
  of the original, absence usually means unchanged.
  **These are opposite meanings. Establish which instrument you are holding
  before you interpret a single omission**, and say which reading you applied.
- The precedence clause. Which document controls where they differ. Quote it.
  Then still refuse to resolve the conflict.
- Renumbering. If B renumbers, section numbers are not a reliable key - which is
  what the alignment step is for, and why the script matches on heading wording
  rather than on the number. It lists what moved under `RENUMBERED SECTIONS`.
  Put that mapping in the deliverable with the warning attached: purchase
  orders, SOPs, training decks and side letters that cite this agreement by
  section number now point at a different clause, and none of them will error.
  Two things that are not renumbering and that the script keeps separate: a
  restyled label (`1. Definitions` against `Section 1 Definitions`) moves
  nothing and is not reported at all; and a heading whose leading figure is a
  value rather than a label (`4 Degree Storage` against `8 Degree Storage`)
  appears under `FIGURES IN HEADINGS THAT CHANGED` and is a `NUMBER-DIFFERENCE`
  for the table, never a cosmetic line.
- Defined terms redefined. A changed definition silently changes every clause
  that uses the term. Check whether the definition of a changed term appears in
  the A-only or B-only lists.
- Approval thresholds, notice and termination periods, the basis a fee or rate
  is charged on, service levels and the credits attached to them, named people
  or roles the contract depends on, who owns the work produced, liability caps,
  auto-renewal windows.
- Orphaned cross-references to sections that no longer exist.

**Redlined Word files.** Every finding taken from a .docx with live tracked
changes is untrustworthy, because the script reads the draft and the markup as
one document. Resolve the changes in Word before comparing.

---

## This period's report against the last one

Any recurring report: a quarterly business review, a campaign wrap-up, a study
or trial report, a board update, a monthly ops report. The highest-value and
least-obvious use of cross-document comparison, and the one most likely to be
handled by nobody today.

Look for:
- **Narrative reversals.** A priority described as central last time and not
  mentioned this time. A risk flagged then and silent now.
- **Tone laundering.** Hedged language in the older report, declarative in the
  newer. Run the script and read every section it flags for hedge-density shift.
- **Sections that disappeared.** A risk register, a limitations paragraph, an
  open-issues list. Deletion of a section is a decision somebody made.
- **Attribution claims that changed for the same period.** Last quarter's report
  and this quarter's report describing the same prior quarter differently.
- **Restated prior-period figures.** A number for a closed period that is not
  the same number it was. Always a finding, sometimes routine, never silent.
- **Benchmarks or definitions that changed** without the change being disclosed.

Ask for three periods rather than two where you can. The script takes up to six
documents and compares every pair.

---

## A summary against its source

Here the asymmetry is the whole point. The summary is B. The source is A.

Look for:
- **Claims in B not supported by A.** Quote the claim and state that you searched
  A and found nothing supporting it. This is the highest-severity finding class
  in this pairing.
- **Material in A absent from B.** Every summary omits. The question is whether
  what was omitted changes the conclusion. Report the omissions that do.
- **Hedges in A that are gone in B.** Summaries strip qualifiers by nature. Each
  stripped qualifier is a finding, not a style choice.
- **Numbers in B that do not appear in A**, or appear with a different basis,
  rounding, or period.
- **Causal claims in B where A only shows correlation or sequence.**

Say what fraction of A you actually read. A faithfulness check on a source you
half-read is worthless.

---

## Two versions of a policy, SOP, protocol or spec

Covers a policy revision, a lab or manufacturing SOP, a study protocol and its
amendment, a brand or accessibility guideline, an engineering or product spec.

Look for:
- **Scope changes**: who or what the document applies to, and what it now does
  not cover.
- **Obligation verbs**: shall, must, will, should, may. A change in the verb is
  a change in the policy even when the sentence looks the same.
- **Exceptions and carve-outs added or removed.**
- **The approval or escalation path**: who signs off, at what threshold.
- **Retention periods, notification windows, review frequencies.**
- **Definitions**, which quietly change scope.
- **Values that carry a spec**: hex codes, minimum sizes and clear space,
  contrast ratios, dilutions, concentrations, temperatures, speeds, timings,
  tolerances. A changed spec value with no note is the finding.
- Whether the effective date, version number and approval record changed
  consistently with the content. A content change with no version bump is a
  records finding on its own.

**The limit, stated plainly.** This compares the written document. It cannot see
a Figma file, an image, a layout comp, a CAD drawing or a chart. If a change
exists in the artwork and not in the written spec, the two versions will be
reported as agreeing - which is itself worth saying out loud: "the written specs
agree; whether the files agree is not something I can check."

---

## A proposal against the RFP or brief it answers

A is the RFP, brief or requirements list. B is the proposal, pitch or response.
The same reading works for a vendor quote against your requirements, an agency
pitch against the brief, and a contract lab's final report against the protocol
it was supposed to run.

Look for:
- **Requirements in A with no response in B.** These are the findings. Build the
  A-only list into a requirement-by-requirement coverage list.
- **Responses in B that restate the requirement without committing to it.** Quote
  both. A response that echoes the requirement in the future tense with no
  named deliverable, date, or owner is a non-response.
- **Numbers that differ**: term, price basis, service levels, headcount,
  timelines, penalties.
- **Conditions the proposal adds** that the RFP did not contemplate.
- **Hedge density in the sections that carry commitments.** A commitment section
  written in hedged prose is a finding.

---

## An invoice or statement against the agreement that governs it

A is the agreement. B is the invoice, statement, renewal notice or usage bill.

Look for:
- The amount actually charged against the amount the agreement permits, on the
  same basis and period - rate, unit count, overage, discount, currency.
- Dates against the notice periods the agreement requires, including the window
  for cancelling before an auto-renewal.
- The entity named on the invoice against the entity party to the agreement.
- Thresholds, minimums and included volumes.
- Anything on the invoice with no basis anywhere in the agreement.

**Wire and remittance instructions are out of scope for this skill and must not
be verified here.** Changed payment instructions are one of the most common
frauds run on businesses of every size, and the control is mandatory
out-of-band verification by a human, calling a known contact on a number they
already had. If the two documents show different payment instructions, report it
as a finding, state that it must be verified out of band by a person, and do not
compare the digits as if that were the check.

---

## Three or more documents

The script compares every pair. Read them in this order:

1. The governing document against each of the others.
2. The others against each other, looking for terms granted to one party and not
   another.

Do not merge findings across pairs into one row. A difference between A and B is
a different fact from a difference between A and C, even when the same clause is
involved.
