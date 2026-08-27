# Adjudicating a candidate passage

Read this when a claim comes back NEEDS ADJUDICATION and the call is not obvious.

## The hedging-strength comparison

Line up the modality of the draft against the modality of the source. If the draft is stronger on any of these axes, the verdict is QUALIFIER DROPPED, not SUPPORTED.

| axis | source | draft | verdict |
|---|---|---|---|
| certainty | "may be associated with" | "causes" | QUALIFIER DROPPED |
| population | "in the UK sample" | "across all markets" | QUALIFIER DROPPED |
| time | "in the 2023 cohort" | present tense, undated | QUALIFIER DROPPED |
| attribution | "management expects" | stated as fact | QUALIFIER DROPPED |
| direction | "fell from 488 to 312" | "fell to 488" | NUMBER MISMATCH |
| scope | "a single site" | "all sites" | QUALIFIER DROPPED |

The repair for QUALIFIER DROPPED is almost always to restore the qualifier in the draft, not to cut the sentence.

The attribution row has a second, harder case. Dropping the attribution — "management expects X", written as "X" — is QUALIFIER DROPPED. **Swapping it is not.** Where the draft names a different party from the one the source records, ask what the source says about the party the draft named: if it says nothing, the verdict is CHECKED — NOT SUPPORTED against that party; if it records them declining to say it, or saying the opposite, the verdict is CONTRADICTED and the repair is to cut the sentence, not to re-hedge it. A borrowed name is the Authority-substitution cross-check arriving inside a single sentence.

## Quote integrity

Rules from professional fact-checking practice. The first two are Knight Science Journalism's; the mid-quotation deletion rule is this skill's extension of them — KSJ addresses rearrangement and quoting out of context, not deletion.

- Removing verbal tics and light grammatical correction inside a quotation is acceptable.
- **Rearranging sentences or words inside quotation marks is not.** Neither is deleting words from the middle. If the draft's quoted span appears in the source only as two separated fragments, that is not a quotation. The script enforces this as `QUOTE ALTERED`: when the draft supplies a `quote` field and the located passage differs by anything carrying word characters or a clause boundary (a colon, semicolon or bracket), the exact and the near-exact branch are both blocked from returning QUOTED and the missing material is named. Clause boundaries are on that list because the search normalisation flattens one to a space, which would otherwise let a span spliced across it read as an exact match. Require an ellipsis or a rewrite as paraphrase.
- Taking a quotation out of context is an integrity problem, not a formatting one. If the located passage is immediately qualified or reversed in the next sentence of the source, quote that sentence too in the ledger. That sentence is nobody's claim, so `check` never prints a locator for it: run `locate --source FILE --text "…"` with the sentence in the source's own words and use the locator it prints. Both quotations and both locators go in the one row. Never write a line number from memory — a remembered one is usually a line or two out, and an invented location is the failure this skill exists to catch.
- The professional method is to mark every fact in the draft and clear each mark individually. Nothing is skipped because it looks obvious. That is where the "never omit a claim" rule comes from.

## Source hierarchy when two supplied sources disagree

Prefer, in order: the primary record (the filing, the transcript, the dataset, the contract), then a document quoting the primary record, then a summary. Say in the ledger which one you used and that the other disagrees. Do not average them, and do not pick the one that helps the draft.

## Worked adjudications

**1. Located, supported.** Draft: "Enterprise customers renewed and expanded through the year." Source, line 13: "Net revenue renewal rate across the enterprise segment finished the year at 118 percent, compared with 111 percent in the prior year." A reader with only this passage can write that sentence. SUPPORTED, quote the passage.

**2. Located, qualifier dropped.** Draft: "Renewal improved across the business." Same source. The source scopes it to the enterprise segment. QUALIFIER DROPPED. Repair: add "in the enterprise segment".

**3. Located, number wrong.** Draft: "Operating cash flow was 6.4 million dollars." Source, line 21: "Operating cash flow was 4.2 million dollars for the year." The script catches this without help. Do not soften it into a rounding note.

**4. On topic, no candidates at all.** Draft: "The policy requires countersignature by a second director before release to a new beneficiary." Cited source is a records-retention note that discusses policy and approvals but says nothing about countersignature. The script returns **no candidates at all** — `NOT FOUND IN SOURCE`, not a low-scoring candidate. Re-run at `--min-score 0.15`; the fixture still returns nothing, because no passage shares distinctive vocabulary. Only then is the verdict `CHECKED — NOT SUPPORTED`. This is the exact shape of the dominant failure mode: right document, wrong claim.

**4b. Quotation with a hole in it.** Draft quotes: "Regulatory approval for the Halden facility was received three weeks after the scheduled date." Source, line 5, reads: "...was received **on 14 March,** three weeks after the scheduled date." The alignment scores 0.94 because the deleted words sit in the middle of the span, where a span-width similarity measure cannot see them. The script returns `QUOTE ALTERED` and names `'on 14 march,'`. A deleted date is not a punctuation difference. Repair: restore the words or mark the cut with an ellipsis.

**5. The paper hedges, the draft does not.** Draft: "Elevated serum ferritin causes the decline in motor function." Source, p.7: "Elevated serum ferritin may be associated with a decline in motor function in this cohort; the design does not permit causal inference." Same topic, same direction, and the script offers it as a candidate. The draft is stronger on certainty and on population. QUALIFIER DROPPED, not SUPPORTED. Repair: "may be associated with, in a single 2023 cohort". The same call decides a wrap deck: source "prompted awareness rose 6 points in the UK", draft "awareness rose across all markets".

**5b. The source records the opposite, in words.** Draft: "Finance confirmed that EMEA pipeline coverage will recover by mid-Q4 once the two delayed public-sector renewals land." The script returns NEEDS ADJUDICATION on the meeting notes at overlap 0.83, offering line 5: "Priya Raman said EMEA pipeline coverage should recover by mid-Q4 if the two delayed public-sector renewals land in the quarter." Three drifts in one sentence — the attribution moved from the EMEA lead to Finance, "should … if" hardened to "will … once", and a hedge became a confirmation. Read on, and line 10 records Tom Alvarez of Finance declining to put a coverage forecast in the Finance pack at all. That last passage is what settles it: this is not CHECKED — NOT SUPPORTED, which reads as a retrieval failure, but **CONTRADICTED** — the named party is on the record declining to say the thing. Quote both passages, `locate` the second for its line, and repair by cutting the sentence. Had the notes simply not mentioned Finance, the verdict would be CHECKED — NOT SUPPORTED: silence is not contradiction.

**6. The figure is real somewhere else.** Draft: "We held 99.95 percent uptime through the quarter." Cited source, the incident log: two entries totalling 41 minutes of downtime against a 99.9 percent commitment. 99.95 appears nowhere in the supplied file, so the script returns NUMBER MISMATCH and prints the nearest candidate. A figure the author read off a dashboard the checker cannot see is not located: the verdict stands until a supplied file carries it, and the repair is to supply the export.

## Tuning the script

- `--min-score` default 0.30. Lower it to 0.15 for short sources or heavily reworded drafts, and run the 0.15 pass as a matter of course whenever anything came back NOT FOUND: the scope overclaim ("in the UK" widened to "across all markets") shares little wording with the passage that disproves it, which is exactly what the 0.30 floor drops. Raise it toward 0.45 for long, repetitive documents that generate noisy candidates. Lowering it produces more NEEDS ADJUDICATION rows and fewer NOT FOUND rows; it never produces a false SUPPORTED, because the script does not assign SUPPORTED.
- Below `--min-score 0.20` the matcher also drops its two-shared-word floor to one, which is what lets a single distinctive noun surface a passage. Above 0.20 a passage needs two shared words before it is scored at all, so raising the floor cannot recover a claim that was already filtered out.
- The script reports a salient figure as NUMBER MISMATCH only when it is a currency amount, a percentage, a decimal, a comma-grouped number, a magnitude word ("4.2 million"), or a value of 1000 or more. Small bare integers are not flagged, so "three directors" against "four directors" must be caught by reading. Check counts by hand.
- `locate --source FILE --text "…"` searches one file for one passage and prints the locator and the passage, using the same three-stage matcher as `check`: exact span, near-exact span, then word overlap. It takes `--min-score` too. Where nothing reaches the near-exact bar it prints the near passages and refuses to name a location for the words you typed, because a locator is only true of the words it was printed against.
- A step-3 `NUMBER MISMATCH` (the figure is absent from the whole source) now reports the nearest candidate's location in the `found at` column. A `NUMBER MISMATCH` with `-` in that column means no candidate passage cleared the floor at all.
- A figure carries its sign and its currency, not just its magnitude. A leading minus and an accounting negative (`(1,234)` is -1234) are both read, `$`, `£` and `€` are never treated as the same currency, and a currency named in words ("4.2 million dollars") is the same currency as its symbol. Where a located passage carries the claim's magnitude under a reversed sign or another currency the verdict is `CONTRADICTED`, never QUOTED, and the row names which of the two differed. Where no passage matched, that figure stays `NUMBER MISMATCH` and the same-magnitude figure the source does carry is named in the detail — the script will not assert that an unmatched sentence is the one being contradicted. Two limits to check by eye: a figure the text marks with **no** currency at all constrains nothing, so a bare "8.5 million" in a source column headed in euros will not clash with "$8.5 million" in the draft; and brackets are read as the accounting minus wherever they wrap a figure alone, so a prose aside — "the largest contract (1.2 million)" — reads as negative. The row says when the minus came from brackets rather than a sign; where it did, look at the source before repairing the draft.
- Tables in .docx are read as `table N row M`. Where python-docx is not installed the script reads the .docx with the standard library instead; paragraph and table locators, tracked deletions and document metadata come out identical, so a ledger written on one machine matches one written on another. Tables in PDFs are read as page text and may interleave columns; check any table-derived number against the PDF by eye before publishing it.

## What already exists, and why this is built anyway

- **receipts** (github.com/JamesWeatherhead/receipts) — Claude Code tool that sends the manuscript and cited PDFs to Claude for judgement. Good verdict categories (VALID / ADJUST / INVALID) and it does catch misstated numbers. Limits: PDF only, whole-document LLM judging, with a per-paper model cost the README's own table puts at **~$0.50 (Haiku 3.5, 10 citations) up to ~$56 (Opus 4.5, 50 citations)** — so "tens of dollars" is true only at the Opus end, and quoting either end alone is a scope drop (README read 7 August 2026; re-check before quoting), no deterministic location, and it does not detect a reference that was never real.
- **fact-check v0.2** (gist by anotherpanacea-eng) — instruction-only skill with the best published taxonomy in this space: Paraphrase Inflation, Citation Padding, Hotspot Cluster, Authority Mask. Its own stated gap is that it assumes web search and external databases and offers no fallback for offline or restricted environments. Its editorial flags are borrowed here as the three cross-claim checks.
- **SemanticCite** (arXiv 2511.16198) — research system: hybrid dense plus BM25 retrieval, cross-encoder reranking, fine-tuned judge. Not installable in this environment, and its reported 66.4% strict accuracy is a reminder not to oversell any automated verdict.
- **Bibliographic checkers** (CrossRef and DOI validators, CheckIfExist) — confirm a reference exists. They cannot tell whether the claim reflects the source, which is the failure the benchmarks measure.

What this skill adds: deterministic location with zero network and zero per-claim model cost, across the four formats a working professional actually has on disk; a script that structurally cannot output "supported", so topical similarity can never be laundered into support; a number check that runs independently of the wording match; and a mandatory verbatim quotation with a page or line reference in every supported row. What it gives up: no semantic retrieval, so a claim supported only by a passage sharing no distinctive vocabulary will come back NOT FOUND. When the draft is heavily reworded, lower `--min-score` to 0.15 and, if the candidate list is still empty, read the source yourself. SKILL.md Step 3 requires this; an empty candidate list is a retrieval result, not a finding.
