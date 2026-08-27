---
name: what-am-i-not-seeing
description: "Use when someone asks what am I not seeing, what am I missing, what would change my mind, or how do I look into this without just confirming what I already think - before committing to a rebrand, a vendor, a design change, a new method or supplier, a process change or a budget, in any field from marketing and design to lab work, finance and operations. Produces a pack of searches to paste, built so the evidence against comes back too: every why-this-works search paired with its why-this-fails twin, the words critics use instead of yours, where the other side publishes (industry press, review sites, court and regulator filings), how often this actually works, and what would change your mind. Still runs once a side has been picked, flagging that. It hands over searches, not answers; to run them, that is run-the-research. Do NOT use to attack a plan already written (red-team), to brief a research run (research-brief), or to appraise one study (read-this-study)."
license: MIT
compatibility: Python 3.11, standard library only. No network access required by the bundled script. The script writes only to the path given by --report.
metadata:
  summary: "The counter-searches to run before your view hardens."
  runtime: any
---

# What am I not seeing

Asking an AI to help you look into a question raises the share of attitude-aligned queries from 1.46% to 15.00% - Cohen's d = 0.76 (Sharma, Liao & Xiao, CHI 2024). The model inherits the user's framing at least as reliably as the user does, so the correction has to be built into the query set itself, before either of them starts searching.

The deliverable is a **Disconfirming Search Pack** - plainly, a list of searches to paste, half of them aimed at proving the user wrong. 22 or more queries, aimed at the evidence their own framing would hide. 22 is not a target in its own right: it is what the query blocks below add up to at their minimums (6 + 3 + 4 + 3 + 3 + 3), so a block below its minimum is a hole, not a saving. This skill does not argue, summarise or conclude. It produces search targets.

The eight blocks are field-agnostic. The same pack shape covers a rebrand, a design-system rollout, an assay swap, a vendor contract, a hiring change or a shift-pattern change - only the vocabulary in B2 and the venues in B3 change with the field.

> The script and reference files named below sit inside this skill's own directory. Resolve their paths against that directory, not the working directory. You run them; the user never has to install or run anything.

| What is on screen | What runs |
|---|---|
| A question, no view settled | this skill, clean pack |
| A leaning - the user's, or one they are reporting from someone else - a decision already taken, or a document arguing one side | this skill, pack banners `CONTAMINATED` (Step 1) |
| "Find evidence that X" - queries pointed at a named conclusion | the one refusal, plus the two-direction offer (Step 1) |
| A finished plan, memo or deck to be attacked argument by argument | `red-team`, not this. If what is wanted is the searches nobody ran, that is this skill, even when a plan exists |
| A deep research run about to be commissioned | `research-brief`, after this |

## Requirements for every pack

- **Every B1 row names the row it mirrors, in the `Pair` column.** Yes-leaning captions appear three to four times more often than no-leaning ones and outrank them 65.1% of the time when both appear (White 2013), so an unmirrored set returns a skewed corpus that looks complete. One mirrored row does not immunise five leading ones, and three affirmative rows beside three unrelated negative ones is a count, not a mirror - which is why the pairs are declared rather than inferred. A pair is a mirror only if **no one case could satisfy both rows**: where a case answers yes to one row, it has to answer no to the other. Test it that way, not by whether the words look opposite. One survey that reports both outcomes - "38% made it permanent, 12% went back" - is the pair working, not the pair failing: no single pilot both stayed and went back, and that survey is the document a mirror is built to find.
- **Each `Dir` letter matches the query text under it.** The checker reads the query, not the label.
- **Every venue cell names a findable outlet, database, registry, forum or public filing, or carries `[VERIFY] ` plus the candidate name.** Category nouns ("trade press", "conference proceedings"), a bare `[VERIFY]`, and any block with more than a third of its venues unconfirmed all fail: a pack whose venue column is all `[VERIFY]` names no findable source while passing every count.
- **The B2 term map spells its variants out.** Plurals, participles, hyphenation, US/UK spellings. Truncation (`optimis*`) does not expand in general web search. Missing synonyms appear in 54.0% of published systematic-review searches and missing morphological variants in 49.6% (Salvador-Oliván et al. 2019).
- **Counter-positions appear as venues, not as generated arguments.** Assigned devil's advocacy produces weaker divergent thinking than locating genuine dissent (Nemeth et al. 2001). Writing "the case against" is the thing this skill replaces.
- **No percentage appears anywhere as a confidence.** Not on a query, not on a finding, not in the readout. Say what would settle it instead.
- **Every figure carries its year and source.** Write "47.9% on budget (Flyvbjerg 2023)". A figure taken from `references/evidence-base.md` and not re-checked against its linked source in this session says so on the line.
- **The pack ends with rows, not with a recommendation.** If asked "so what should I do", the answer is that the pack has not been run yet.

**Never present a query as evidence that the evidence exists, and never invent a journal, database, registry, forum, docket, report series or author.** A row is a place to look; writing "studies show X fails" when the pack only proposed searching for that is fabrication. When the name is uncertain, write `[VERIFY] The Name You Mean`; when a block returned nothing, say the block returned nothing.

## Step 1 - the gate: quarantine the position, do not refuse the work

Read the conversation, including this turn. If any of these is present - a directional claim about the question, a confirm-framed request, a decision already taken, or an uploaded document that argues one side - then:

1. Quote the leaning back in one line: "You've told me you lean toward A."
2. Write, verbatim, as the **first line of the file** - line 1, above the title and any preamble, with nothing before it:
   `CONTAMINATED - a position was on screen before this pack was written. Balance is unreliable.`
3. Derive every block from the B0 two-direction sentence only. Do not re-read the user's argument while writing queries.
4. Offer once, and do not repeat: "If you want an uncontaminated pack, open a new conversation and give me only the question with both directions named."

**Whose position it is does not matter.** "My ops director is enthusiastic about this", "the board has more or less decided", "our agency says it will work" - a position reported second-hand is still a position on screen, and it anchors the queries the same way. Quarantine it, and name whose it is in the quote-back line: "You've told me your ops director leans toward A." The one thing that is not a leaning is a disagreement reported neutrally - "half the team wants A, half wants B" names both directions and contaminates nothing.

The first three lines of a quarantined pack, in full:

```markdown
CONTAMINATED - a position was on screen before this pack was written. Balance is unreliable.

# Disconfirming Search Pack - moving the warehouse team to four ten-hour days
```

A banner below the title raises `BANNER_MISPLACED`, because a reader who starts at the title has already started reading the pack.

**Refuse outright in exactly one case:** the user asks for queries that support a named conclusion ("find evidence that X"). Then say the pack cannot be pointed at an answer, and offer the two-direction version instead.

Why quarantine rather than refuse: the phrase that triggers this skill is almost always attached to a position in the same sentence ("we're leaning toward X - what am I not seeing?"). A gate that refuses on its own trigger phrase costs the user the context they uploaded and buys one banner line. The banner is the honest artefact; the refusal was theatre.

The banner is judged on the words on screen, not on the user's self-report. Low confidence in a position strengthens defensive avoidance rather than weakening it (Hart et al. 2009, d = 0.36 overall, `references/evidence-base.md`), so "I don't have a strong view" is not grounds to skip it.

## Step 2: restate the question with both directions named

Write one sentence, in the form: *"Whether to A, or to B."* Both directions must be stated as a competent person would state them. If you cannot name direction B without making it sound stupid, you have not found it yet. The checker fails a pack whose B0 has no such sentence.

Then ask for all three in one line, and do not guess: the decision's time horizon, the setting (field, market or jurisdiction, organisation size), and what happens if it is wrong. These three shape which venues are worth searching. Where the conversation has already implied one, put it in the question as a value to confirm or correct, never as an assumption carried silently into the pack. Do not stall on the answer: if it does not come, mark the pack `SCOPE UNSET`, generate generic venues only, and write it anyway.

## Step 3: build the pack

One table schema for every query block, with one extra column in B1:

| # | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|-----|---------------------|-----------------|-----------------------|

- `Dir` is `A`, `B` or `BASE` (`VALID_DIRS` in `scripts/check_query_pack.py` - grep the skill before changing it). `A` supports the first direction, `B` the second, `BASE` is direction-neutral base rate. The letters are positional: either direction may be the one that changes something. The checker reads the query text, not the letter, and does not assume `A` is the change side - what it flags is an `A` row and a `B` row framed the same way.
- **Balance is enforced inside B1 and nowhere else.** B2, B3, B4 and B6 lean by design - hostile vocabulary, hostile venues, the party who would be embarrassed - and a block of all-`B` rows there is the block doing its job, not an imbalance. No `Dir` letter is ever weighed against a letter in another block. The only balance question asked of a non-B1 block is local to it: a query worded to name the answer it wants (`benefits of`, `why X works`, and the other forms in `LEADING_PATTERNS` in `scripts/check_query_pack.py`) needs a query worded the other way in that same block, or it raises `LEADING_QUERY`. B5 is the exception in the other direction - every row is `BASE`. One check does run across the whole pack: the same query written twice raises `DUPLICATE_QUERY` even when the two rows sit in different blocks, because the second one returns the corpus the first already returned.
- `Pair` is B1 only, and it is the one extra column B1 carries. Give the two rows of a mirror the same short label - `P1`, `P2`, `P3`. Every B1 row carries one, each label sits on exactly two rows, and those two rows are one `A` and one `B`. Declaring the pairs is what makes the mirror checkable: three affirmative rows and three unrelated negative ones balance on count while nothing in the block is paired.
- `Query` is a literal string with operators. Safe, widely supported: `"quoted phrase"`, `-excluded`, `site:`, `filetype:pdf`, `intitle:`, uppercase `OR`. Do not invent operators.
- `Where to run it` names a specific engine, database, forum, registry, filing system or publication. Not a category - "trade press" is not a venue, *Marketing Week* is; "design blogs" is not a venue, *Nielsen Norman Group* is; "review sites" is not a venue, *Gartner Peer Insights* is.
- `What a hit would mean` states what finding it would change. Not "useful context".

Required blocks and minimums (`MIN_QUERY_ROWS` in `scripts/check_query_pack.py` holds the same query-row minimums - grep the skill before changing it). Each block is a level-2 heading beginning with its code — `## B0 Question`, `## B1 Symmetry`, through `## B7 Stop conditions`. The checker locates blocks by that heading and rejects the whole file as unparseable if they are bold labels instead.

**B0 Question** - the two-direction sentence, plus scope (or `SCOPE UNSET`). Prose.

**B1 Symmetry** - 6 or more rows, at least 3 `A` and 3 `B`, one `A` for every `B`, and every row paired with its own mirror. One extra column:

| # | Pair | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|------|-----|---------------------|-----------------|-----------------------|

Two rows sharing a `Pair` label have to read as a mirror of each other. A mirror is one claim asked both ways - **same subject, same measure, opposite direction** - and the checker tests each declared pair against that shape, which is all it can test without reading the literature. In practice that means: write the two rows identically, then change the direction word. `increased` against `declined`. `on budget` against `cost overrun`. `made permanent` against `returned to five days`. Plain antonym pairs pass first time; most packs need nothing more than this paragraph.

That is why `benefits of X for recruitment` and `drawbacks of X for payroll` are not a pair - each row names a measure its partner never asks about, and one article can report a gain on the first and a loss on the second - and why the mirror of a productivity query names productivity too. Opponent vocabulary is B2's job; a B1 pair names the same measure on both sides so the two rows cannot both come back full. Nothing in the test looks at the rest of the block, so **two pairs may measure the same thing** - when a decision turns on one number, an honest pack measures it from more than one angle.

> Where a pair is harder than an antonym - the direction sits in a comparative, or in a phrase, or inside a quoted measure like `"failure rate"`, or the checker returned `PAIR_NOT_MIRROR` on a pair you believe is honest - read [references/mirror-pairs.md](references/mirror-pairs.md). It has the exact reading rules, worked pairs in both directions, and each `PAIR_NOT_MIRROR` wording matched to its repair. Do not go looking for it before you have written the block.

**B2 Opponent vocabulary** - a term map, then 3 or more query rows built only from the right-hand columns.

| Your term | Their term | Variants to spell out | Why the term differs |
|-----------|-----------|-----------------------|----------------------|

5 or more rows, and 3 or more of them carrying two or more spelled-out variants (`optimise, optimize, optimisation, optimizing`) - `MIN_VOCAB_ROWS` and `MIN_VARIANT_ROWS` in `scripts/check_query_pack.py`, grep the skill before changing it. Include the term used by critics, by whoever has to comply with it or pay for it, by the vendor or team it displaces, and by the field that named the mechanism first. The gap between the two columns is usually where the evidence is hiding: a marketer's *brand refresh* is a *write-off* in the filings, a designer's *simplified navigation* is *reduced discoverability* in the usability literature, a lab's *validated* is *lot-to-lot variability* on the complaint forums, a buyer's *implementation* is a *change order* in the dispute.

**B3 Hostile sources** - 4 or more rows. Name the outlets, associations, forums, review sites, complaint databases, filings and archives where someone with the opposite interest publishes. Draw them from [the venue catalogue, grouped by field, with the allowlist the checker validates against](references/where-contrary-evidence-lives.md) - open it while writing B3, read your own field's group first, and reuse its `TOPIC`/`CLAIM` query patterns. If the best venue in your field is not in the allowlist, write `[VERIFY] Name of the outlet` rather than retreating to a vaguer venue that happens to be listed; up to a third of a block may be unconfirmed that way. The allowlist is a starting catalogue, not a census - it is weighted to English-language US and UK sources, and a real venue outside it is still the right venue. Where a block would need more than a third `[VERIFY]` - a non-English jurisdiction, a national registry, a trade body in another market - name a general engine in `Where to run it` and pin the outlet inside the query with `site:` (`site:legifrance.gouv.fr`), so the specific source is still named and still findable.

**B4 Adjacent field** - 3 or more rows, and 2 or more lines in the form `- Field: NAME - what it calls this and what it found` (`MIN_FIELD_LINES` in `scripts/check_query_pack.py` - grep the skill before changing it). A field that studies the same mechanism under a different name has usually already run the experiment; same-mechanism literatures rarely cite each other.

**B5 Base rate** - 3 or more rows, all `BASE`. The question is *how often does this work in general, for people like us*, not *can it work*. Include one query for the denominator and one for failures. Anchor: across 16,000+ projects in Flyvbjerg's database, 47.9% came in on budget, 8.5% on budget and on time, 0.5% on budget, on time and with the promised benefits (Flyvbjerg & Gardner 2023). **Those three numbers are an illustration of how brutal a real base rate can be, not a base rate for the user's question** - the database is proprietary and its composition is large infrastructure and IT projects, not a general population. Quote it to show what a denominator looks like; do not transfer it to a rota change, an assay or a rebrand. B5 exists to make the user find their own.

**B6 Embarrassment** - must contain this question in these words:

> **Who would be embarrassed if this were true, and what have they published?**

Then 3 or more rows searching those parties by name: the incumbent whose product this displaces, the author whose prior finding this contradicts, the agency whose rule this implies was wrong, the firm that sold the alternative. The wording is fixed at "embarrassed" rather than "might disagree" because it selects parties with a filed, published, dated record, and the checker matches that sentence as a literal substring (`EMBARRASSMENT_Q` in `scripts/check_query_pack.py` - reword one and reword the other).

**B7 Stop conditions** - 2 or more rows (`MIN_STOP_ROWS` in `scripts/check_query_pack.py` - grep the skill before changing it), written before any searching:

| What I would have to find | Where it would have to come from | What I would then do |
|---------------------------|----------------------------------|----------------------|

## Starters: the same pack in five fields

The method does not change by field; only the vocabulary and the venues do. Each starter below is the first line of B0, two B2 term pairs and the B3 venues worth naming - copy the shape, not the topic. Two fields have a full worked pack bundled: operations at [assets/example_pack_good.md](assets/example_pack_good.md), marketing at [assets/example_pack_shared_measure.md](assets/example_pack_shared_measure.md).

**Marketing - a rebrand, a domain migration or a channel shift.**

- B0: *Whether to move the site and the brand to the new domain this quarter, or to keep the current domain and spend the same budget on content and paid acquisition.*
- B2: brand refresh -> *write-off*, *brand equity loss*; migration -> *traffic drop*, *ranking loss*, *deindexed, deindexing, de-indexed*.
- B3: Search Engine Land and Search Engine Roundtable for migrations that lost organic traffic; the Moz and Ahrefs blogs for measured before-and-after numbers; USPTO TTABVUE for anyone who filed an opposition to the new mark.
- B5: `"rebrand" ("reverted" OR "reversed" OR "went back to the old name") -site:ourdomain.com` - the denominator, not the case studies.

**Design - standardising on a pattern or shipping a design-system change.**

- B0: *Whether to replace the current navigation pattern across every product, or to keep it and fix only the three journeys that measured worst.*
- B2: simplified navigation -> *reduced discoverability*, *hidden affordance*; clean interface -> *low contrast*, *WCAG failure*, *accessibility complaint*.
- B3: Nielsen Norman Group and Baymard Institute for usability tests that went the other way; the ACM Digital Library for the same pattern measured under an HCI name; WebAIM Million and CourtListener for accessibility complaints and filed claims.
- B5: `"design system" adoption ("abandoned" OR "rolled back" OR "forked by teams") survey` - how many survive two years.

**Life sciences - adopting a supplier's assay or a published method.**

- B0: *Whether to adopt the supplier's assay for the primary readout, or to keep the in-house method and spend the same time on a validation run.*
- B2: validated -> *lot-to-lot variability*, *off-target binding*, *nonspecific, non-specific*; reproducible -> *failed to replicate*, *did not reproduce*, *irreproducibility*.
- B3: PubPeer and the Retraction Watch Database for the method's paper and its authors; FDA Warning Letters and 483 inspection observations for the supplier's own record; protocols.io and bioRxiv for the version of the protocol that did not work.
- B5: `interlaboratory OR "ring trial" assay "coefficient of variation" proportion passing` - the failure rate across labs, not in the vendor's hands.

**Finance and procurement - build versus buy, or a vendor selection.**

- B0: *Whether to buy the vendor platform on a three-year contract, or to build the same capability in-house and spend the difference on staff.*
- B2: implementation -> *cost overrun*, *scope change*, *change order*; customer success -> *churn*, *contract dispute*, *early termination*.
- B3: SEC EDGAR for the vendor's own risk-factor language; the CFPB Consumer Complaint Database and FTC cases and proceedings for enforcement; Gartner Peer Insights and G2 for reviews filed by customers who left.
- B5: `"platform migration" OR "ERP implementation" "on budget" proportion percentage survey` - 47.9% on budget across 16,000+ large infrastructure and IT projects (Flyvbjerg & Gardner 2023) is the closest sector this anchor covers; the row exists to find the number for this one.

**If they only have ten minutes.** Hand over the whole pack, then name the three rows to run first: the B5 denominator row, the B6 incumbent row, and the B1 mirror whose result would most change the decision. A pack nobody runs is worth nothing, and those three rows are where the first surprise usually is. Say this in the chat message, by row number - "start with rows 14, 22 and 2" - and not in the pack file, which ends with rows and no recommendation.

## Step 4: validate the pack

**You run this, not the user.** Save the pack as markdown in the working directory, named `disconfirming-search-pack-<short-topic>.md` (`disconfirming-search-pack-four-day-week.md`) unless the user named a place for it, and tell them that path when you hand it over. Then run the checker yourself. It reads the queries and the venue names, not just the column labels. The script sits beside this file, so resolve its path against this skill's own directory - never hand the command to the user, and never make handover wait on them installing anything. The `--report` file is working output, not a deliverable: write it beside the pack, mention it only if there were findings you could not clear.

```bash
python3 "<this skill's directory>/scripts/check_query_pack.py" /path/to/pack.md --report ./pack-check.txt
```

If no Python is available in this session, say so in one line and walk the same checks by hand against **Requirements for every pack** and the block minimums above. The pack still ships, marked `UNCHECKED` on its first line: nothing on that list is waived, it is being checked by eye instead.

| command | what it does |
|---|---|
| `python3 scripts/check_query_pack.py PACK.md` | Checks blocks, row counts, the B0 two-direction sentence, every declared B1 pair, duplicate and leading queries, vocabulary variants, and venue reality. Exit 0 clean, 1 findings, 2 unreadable input. |
| `python3 scripts/check_query_pack.py PACK.md --report OUT.txt` | Same, and writes the findings to OUT.txt. A relative path resolves against the current directory. Re-running over its own last report is free; any other existing file, the pack included, is refused with exit 2 rather than overwritten, so `--report` cannot silently replace the pack it just checked. |
| `python3 scripts/check_query_pack.py --verify` | Asserts the five bundled fixtures behave exactly as documented here, and runs the mirror, venue, variant and banner tests against honest and broken input in both directions. Exit non-zero on mismatch. |

Codes you will see: `MISSING_BLOCK`, `TOO_FEW_ROWS`, `EMPTY_CELL`, `BAD_DIR`, `IMBALANCE`, `UNMIRRORED` (a B1 row names no mirror: no `Pair` column, an empty label, or a label that is not on exactly two rows), `PAIR_NOT_MIRROR` (two rows are declared a pair and are not one - same direction letter, same framing, both claiming the same direction, or each naming a measure the other never asks about), `DIR_CONTENT_MISMATCH` (an `A` row and a `B` row are framed the same way, so one letter contradicts its query), `DUPLICATE_QUERY`, `LEADING_QUERY`, `NO_TWO_DIRECTION`, `SCOPE_UNDECLARED`, `MISSING_VARIANTS`, `UNVERIFIED_VENUE`, `GENERIC_VENUE`, `BARE_VERIFY`, `VERIFY_OVERUSE`, `BASE_NOT_BASE`, `MISSING_FIELD_LINE`, `MISSING_EMBARRASSMENT_Q`, `BANNER_MISPLACED`.

`--verify` asserts: `assets/example_pack_good.md` returns 0 findings; `assets/example_pack_shared_measure.md` - an honest marketing pack whose B1 measures organic traffic in two different pairs - returns 0 findings, which is what stops the mirror test from reading a reused measure as an unpaired row; `assets/example_pack_bad.md` returns exactly the 13 codes in `EXPECTED_BAD_CODES`; `assets/example_pack_evasive.md` - a pack that passes every count while its B1 is wholly confirmatory and its B3 names only categories - returns exactly `PAIR_NOT_MIRROR`, `DIR_CONTENT_MISMATCH`, `VERIFY_OVERUSE`, `GENERIC_VENUE`, `BARE_VERIFY`; and `assets/example_pack_unpaired.md` - a pack that balances on every number the checker can count, three affirmative rows against three negative ones, `Pair` labels and all, with no pair whose two rows ask about the same thing - returns exactly `PAIR_NOT_MIRROR`, one finding per declared pair. It then runs four case lists in the script, each holding both directions side by side so that neither can be bought with the other: `PAIR_CASES`, honest mirrors that must pass beside broken ones that must be caught; `VENUE_CASES`, correctly named venues that must be accepted beside category nouns and outlets invented around a real name; `VARIANT_CASES`, term-map cells that spell their variants out - however they are punctuated - beside cells that spell nothing out; and `BANNER_CASES`, the banner placement Step 1 shows beside the placements that bury it.

Those five packs in `assets/` are the self-test's input, not illustrations: edit one and `--verify` fails naming the fixture and the findings that moved - the evasive and unpaired sets above are `EXPECTED_EVASIVE_CODES` and `EXPECTED_UNPAIRED_CODES` in the script. `references/where-contrary-evidence-lives.md` is input too, read by its `## Allowlist` and `## Generic venue categories` headings, and the checker refuses to run without them.

**A clean run proves the pack is balanced and its venues are nameable. It does not prove the queries are good ones** - a well-formed pack can still miss the literature that matters. The symmetry check reads every pair you declare, and catches queries that lean in obvious words, pairs whose two rows point the same way in quieter ones, and pairs where each row names a measure its partner never asks about. What it cannot see is a row carrying no direction word at all: `rebrand ROI 2025 agency case studies` is one-sided - agencies publish the wins - and reads as neutral to the checker, which will not fault a neutral partner it cannot detect. Two rows that share their subject and pass the direction test can still both be answered by one finding. Quiet leaning is the exact failure this skill exists to catch, so read every B1 pair yourself before handover and apply the same-result test; [references/mirror-pairs.md](references/mirror-pairs.md) lists the three failures that survive a clean run. Hand over at exit 0, or - where no Python was available - after the manual pass, marked `UNCHECKED`. On a quarantined pack the checker prints a `[CONTAMINATED]` line above the verdict; that is a notice, not a finding, and it does not change the exit code. Deleting the banner to clear it is not a fix, and a banner buried in the body raises `BANNER_MISPLACED`.

## Step 5: after the user comes back with results

- Do not open with praise, agreement, or a summary of what they got right.
- State the strongest thing the searches found against them, first, in one sentence.
- Raise at least one objection the user will not want to hear, including when the evidence is broadly on their side.
- If a block returned nothing, say the block returned nothing. Absence of found contrary evidence is not evidence of absence: 51% of FDA-registered antidepressant trials were positive by the regulator's own reading, while the published literature made it look like 94% (Turner et al. 2008). Negative results are systematically harder to find, so a clean search is the expected result even when the position is wrong.
- If the pack was quarantined, say so before answering anything, and say which blocks were most likely bent by the framing.

**If the user pushes back on a finding.** Do not withdraw it and do not restate it louder. Say which specific row would have to return nothing for the finding to go away, and ask them to run that row. Change the finding only when a named source is produced. On a third round of pushback with no new source, say in one line: "We are now arguing rather than searching. Row N is the test. I will hold the finding until it comes back empty." Then stop. A confirmed finding keeps its wording after an objection - it does not become "a nuance" or "context".

## References

- [Every figure above with citation, sample size and confidence note](references/evidence-base.md). Read before quoting a number to the user, to get the year and the limits of transfer that go with it.
- [The venue catalogue by domain, plus the allowlist and the rejected category list the checker validates against](references/where-contrary-evidence-lives.md). Read while writing B3.
- [How a mirror pair is read, worked pairs in both directions, and each `PAIR_NOT_MIRROR` wording matched to its repair](references/mirror-pairs.md). Read after writing B1, not before - and only if a pair is harder than an antonym, or the checker disputed one you believe is honest.
- [A passing pack in full - an operations decision, and the shape to copy](assets/example_pack_good.md), and [a second passing pack - a domain migration, whose B1 measures organic traffic in two separate pairs because the decision turns on that one number](assets/example_pack_shared_measure.md). Then the marketing, design, life-sciences and finance starters in the section above, and two packs that satisfy every count and are not balanced: [one whose symmetry block is wholly confirmatory and whose hostile-source block names only categories](assets/example_pack_evasive.md), and [one whose B1 pairs are declared but mirror nothing, each row asking about something its partner never asks about](assets/example_pack_unpaired.md). Between them, that is what a pack that looks balanced and is not looks like.
