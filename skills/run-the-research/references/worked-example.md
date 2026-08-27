# Worked example

Three things: a gallery of sweep plans from four different jobs, then two dossiers — the
good one for shape, the bad one for the failure modes.

The dossiers are fixtures, and each is about one subject. The part that transfers to *your*
question is the sweep plan, so that comes first.

## Five modalities, four different desks

This is Step 2's output — the plan you write before you search — for four questions from
four different jobs. The five passes never change. Only the vocabulary does.

**Marketing — "Is the competitor's headline number real, before we position against it?"**
- *Claim*: `<competitor> "<the claimed number>" case study` — their exact wording, and where it first appeared
- *Opponent*: `"we stopped using" <competitor>` · `<competitor> "why we moved off"` — the customers who left
- *Record*: their filing or annual return, and the archived version of the claim page from a year ago
- *Time*: when the number first appeared, and whether it has quietly changed since
- *Practitioner*: the verbatim complaints on review sites and in the discipline's own forum, not the star rating

**Life sciences — "Is this reagent, assay or technique dependable enough to build six months of work on?"**
- *Claim*: `<technique> review OR "state of the art"`, plus the supplier's validation page (mark it promotional)
- *Opponent*: `<technique> "failed to replicate"` · `<reagent> non-specific OR retraction OR correction`
- *Record*: the preprint and the published version and the difference between them, the validation data, the retraction database, the data availability statement
- *Time*: `<technique> superseded OR "no longer recommended"` — what the field used before, and why it moved
- *Practitioner*: protocol forums, `"wish I had known" <technique>`, the supplier's own issue threads

**Operations — "Should we move the team onto this tool or supplier?"**
- *Claim*: the category write-ups and the vendor's own comparison page (promotional)
- *Opponent*: `<vendor> migration OR "why we left" OR complaint OR lawsuit`
- *Record*: the contract and terms of service and their diff, the incident and status history, the changelog, procurement awards, any regulator register
- *Time*: `<vendor> discontinued OR sunset OR deprecated`, and the base rate — `"success rate"` with a denominator
- *Practitioner*: the admin forum, postmortems, and job ads naming the tool, which reveal what it actually takes to run

**Finance, HR, anyone spending money on a promise — "Does this programme deliver what it claims, for a population like ours?"**
- *Claim*: the programme's own evidence page, and any meta-analysis
- *Opponent*: `<programme> criticism OR overhyped OR "did not work"`
- *Record*: the trial registration or evaluation report, the contract, the regulator or registry entry
- *Time*: the base rate, with the denominator in the same sentence as the rate
- *Practitioner*: the people who ran it and wrote it up — lessons-learned and incident posts

Design, sales, legal, teaching: the same five. Write yours out before the first search.

## The two fixtures

Run the linter over both to see what it catches and what it cannot.

```bash
python3 scripts/check_dossier.py assets/example-dossier.md       # exit 0
python3 scripts/check_dossier.py assets/example-dossier-bad.md   # exit 1, 11 findings
```

## [`assets/example-dossier.md`](../assets/example-dossier.md) — what to notice

**The short answer does not answer the question.** It says the evidence splits by who is
measuring what, and names the reason. That is the honest result of the sweep, and a dossier
that manufactured a cleaner answer would be worse. If the record is genuinely divided, the
division *is* the finding.

**Every sentence of it names its findings.** The last clause is the one to look at: it rests
on the absence of evidence, so in place of a finding number it says so and points at *What we
could not establish*. A sentence that could do neither would not belong in the dossier.

**Finding 4 is marked `promotional` and used anyway.** A vendor benchmark is real evidence
about what the vendor measured. It is weak evidence about whether the claim generalises. The
type column is what lets the reader apply that discount without having to guess.

**The disagreement is not resolved.** Both positions carry their quotes, and the "why they
may differ" column explains the mechanism — different populations, different tasks — without
declaring a winner. Note that it explicitly hands the methods appraisal to `read-this-study`
rather than performing it inline.

**"What we could not establish" has three real entries**, and one of them ("the Record
modality returned nothing") is an admission that a whole modality came back empty. That is
more useful to the reader than any of the positive findings, because it tells them where the
question is still open.

**The Coverage block is auditable.** 14 of 31 sources opened, 3 rounds, and all five findings
flagged as single-sourced — no claim in the table is stated by a second source, which a reader
can check row by row. Just over half the material was left unread, and the block says so, so
the whole document can be weighted accordingly.

## [`assets/example-dossier-bad.md`](../assets/example-dossier-bad.md) — the eleven defects

| Defect | Why it matters |
|---|---|
| The short answer's second sentence names no findings | The recommendation everyone repeats, sitting beside a cited sentence and resting on nothing a reader can trace. One uncited sentence in a paragraph of cited ones is the version of this that survives review |
| Finding 1 cites "Vendor X marketing site" with no URL | Unverifiable. A source you cannot open is not a source |
| Finding 2 typed `blog` | Outside the three types, so the reader cannot apply the right discount |
| Finding 3 read "last week" | Undateable, so it can never be re-checked |
| Finding 4 states `4800 / 12 = 400` as if quoted | The arithmetic is the analyst's, not the source's, and is unlabelled |
| Finding 5 quotes the single word "great" | Not a passage. Quoting one adjective is how a testimonial becomes a finding |
| The disagreement concludes | "we conclude the correct figure is closer to 40%" — the dossier decided, which is not its job |
| Nothing left unestablished | A four-source sweep that answered everything did not look |
| Two modalities of five | And presented in the Coverage line as if that were the plan |
| 9 sources opened of 4 found | Internally impossible; someone wrote the block without counting |
| Coverage lists finding 4 as derived, the row does not | The two halves of the document disagree |

## What a real quote looks like

Both fixtures paraphrase — see the note at the top of each — and that is the one place they
depart from the rule they exist to teach. In a real dossier the Quote column holds the
source's own words, in this shape:

- **Enough of them to carry the claim alone.** One adjective ("great") is a testimonial, not
  a passage. Roughly a sentence is the floor.
- **And no more than that.** The shortest span that carries the claim on its own is the span
  you take. Pasting three paragraphs to be safe buries the load-bearing words and reproduces
  more copyrighted or confidential material than the finding needs.
- **Exactly as written, hedge included.** "May reduce" is not "reduces", and the hedge is
  usually the most load-bearing word in the sentence.
- **`…` where you cut, `[square brackets]` around any word you added** to make a fragment
  read.
- **If the claim rests on a number, the number is inside the quote**, with whatever the
  source attached to it — the denominator, the year, the sample.

If you cannot produce that, you do not have a finding. You have a memory of a search result.

## What the linter cannot catch

It is worth being explicit about this, because a clean lint reads like a guarantee and is
not one.

The linter checks that a quote **exists**, not that it is **real**. A fabricated passage in
a well-formed row passes every check. It checks that a URL is present and that it is not a
general search results page, not that the page says what the row claims — a real URL beside
an invented quote is invisible to it. It checks that every sentence of *The short answer*
ends with finding numbers — or points at *What we could not establish* — not that those
findings support the sentence they are attached to, and not that a sentence pointing at the
gap list really rests on an absence. It finds those sentences by punctuation, so a claim
spliced onto a cited one with a semicolon — "we should commit this quarter; the trials found
no speed-up (findings 1, 2)" — travels on its neighbour's citation, and so does one whose
own full stop is hidden behind an abbreviation. It reads the *Read* column for a date and
does not read *As of* at all, so a claim's period can quietly repeat the read date and pass.
It checks that five modalities are listed, not that five were run — the *Coverage* block is
self-reported, and inflating it is a defect nothing here will find.

It catches derived arithmetic only where the row shows the sum — `4800 / 12 = 400`, or a bare
`= 37%`. Written out in words it passes silently: "works out at 400 a month", "4800 annual
divided by 12 seats", "14 of 42 respondents", or a number taken from one source and divided by
a denominator taken from another — and that last form is the one the main skill calls the most
common way a research run invents something. Labelling a derived figure is on you, not on the
check. In the *Coverage* block the linter reads `Modalities run:`, `Sources opened:` and
`Derived figures:`; `Rounds:` and `Single-sourced findings:` it does not read at all. It
cross-checks `Sources opened:` against the distinct pages the Findings table cites, so a
count written without counting usually shows up — but only downwards. Inflating *found* is
still free, because nothing outside your own notes knows what your searches returned.

That is the honest limit of the tool. It removes the failures that come from haste, and it
leaves the failures that come from dishonesty to the human whose name goes on the dossier.
