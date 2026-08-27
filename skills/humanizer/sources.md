# Sources and verification status — Humanizer

Compiled **30 July 2026**. Every non-obvious factual claim in `references/` appears below with its source and a verification label.

**Labels**
- **VERIFIED** — I read the primary source myself and the claim is stated there, quoted below.
- **PARTIAL** — the claim rests on a source I read at second hand (a summarizer's extraction rather than the full text), or on a secondary source describing a primary one I could not open, or it is an inference from a source that does not state it in that form.
- **UNVERIFIED** — could not confirm. Nothing in this category is asserted as fact in the skill; where it appears at all, it is hedged in the text.

**How the research was done, across three passes.** The first pass used direct URL fetches only, because the session's `WebSearch` budget was exhausted (200/200), and it wrongly recorded that as a hard limit — a headless browser was available throughout. The **second pass** used one to run real searches and materially changed this file. A **third pass** (`out-humanizer-refresh.md`, web-enabled, 21 VERIFIED / 5 PARTIAL / 5 UNVERIFIED findings) closed the gap §7 had flagged as the weakest part of the research, and reversed or reframed four things the skill was teaching. Where a label changed between passes, it says so.

Two method notes worth keeping: `curl` alone does not work for search — the major engines return a JavaScript shell — and a real browser does. And the pattern across all three passes is that **the errors were never in what I could not find; they were in what I asserted without checking.**

---

## Primary sources

| Ref | Source | How I read it |
|---|---|---|
| `A` | **Wikipedia: Signs of AI writing** — https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing | **Read in full**, as raw wikitext via the MediaWiki `action=raw` endpoint (1,662 lines, 205 KB). Not a summary. |
| `B` | **Tropes — AI Writing Pattern Directory** — https://tropes.fyi/directory | Fetched and extracted by a summarizer, not read in full. All 34 pattern names and one-line descriptions returned. |
| `C` | **Kobak, González-Márquez, Horvát & Lause**, "Delving into LLM-assisted writing in biomedical publications through excess vocabulary," *Science Advances* 11(27), 2 July 2025 — read via PMC12219543 | Fetched and extracted by a summarizer. Direct quotes returned; full text not read. (science.org returned 403.) |
| `D` | **Hollis Robbins**, "How to Tell if Something is AI Written," *Anecdotal Value* | Fetched and extracted by a summarizer. |
| `E` | **Jill Walker Rettberg**, "Genre glitches and unexpected promotional phrases as a sign of AI writing," jilltxt.net | Fetched and extracted by a summarizer. |
| `F` | **Wikipedia: Signs of AI-generated comments** — companion page | Fetched raw; section outline read, body skimmed. Almost entirely Wikipedia-process-specific; contributed nothing to this skill. |
| `G` | **Marina Adami**, "How AI-generated prose diverges from human writing and why it matters," Reuters Institute for the Study of Journalism, 9 December 2025 | **Read in full** in a real browser. Interviews Dr Tom S. Juzek (computational linguistics, Florida State), Dr Karolina Rudnicka (Gdańsk), and Alex Mahadevan (Poynter/MediaWise). The single most valuable source found in the second pass. |
| `H` | **Liang, Yuksekgonul, Mao, Wu & Zou**, "GPT detectors are biased against non-native English writers," *Patterns* (Cell Press), 2023 — read via PMC10382961 | **Read in full** in a real browser, including the figures in text. Primary source. |
| `I` | **The Economist**, "How to spot AI writing," 30 July 2026 | **Paywalled after the first paragraph.** I have the headline, subhead, and the search-result extract verbatim; the body was not read. Labelled accordingly wherever used. |

### Third pass (`out-humanizer-refresh.md`)

Gathered by a web-enabled research pass, not read by me directly except where noted. **I did not re-open these primaries**, so every claim resting on them is second-hand at my end even where the report labelled it VERIFIED against the primary — that distinction is the whole point of this file and it applies to me here.

| Ref | Source | URL |
|---|---|---|
| `J` | Curfman, "Three Corridors, Not One" — 384 essays, identical prompts, provider-specific lexical corridors (2026 preprint) | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7031138 |
| `K` | Padilla & Ramirez-Perez, "It cannot be that suddenly all research is more transformative…" — *J Appl Physiol*, 2026 vs 2020 | https://doi.org/10.1152/japplphysiol.00359.2026 |
| `L` | Vansteenhuyse, "ChatGPT, is this real?" — four security venues, 2000–2025 (preprint) | https://arxiv.org/abs/2604.09316 |
| `M` | Mıhcı, "Every Model Has an Accent" — 510-passage paired corpus; em dash as a Claude tell (preprint; **author associated with a humanizing service**) | https://www.researchgate.net/publication/407469089 |
| `N` | Terčon & Dobrovoljc, "Linguistic Characteristics of AI-Generated Text: A Survey" | https://arxiv.org/pdf/2510.05136 |
| `E2` | Russell, Karpinska & Iyyer, ACL 2025 — expert detection; vocabulary false positives, quotation uniformity, informality misfire. (Cited second-hand as "Russell et al." in pass one; now has a ref.) | https://aclanthology.org/2025.acl-long.267/ |
| `O` | Russell et al., "StoryScope" — 61,608 stories; over-explanation (preprint, **fiction**) | https://arxiv.org/abs/2604.03136 |
| `P` | Zhao, Tang & Qian, "Do Deployment Constraints Make LLMs Hallucinate Citations?" — 17,443 citations (preprint) | https://arxiv.org/abs/2603.07287 |
| `Q` | Zhao et al., "LLM hallucinations in the wild" — 111M references audited (preprint) | https://arxiv.org/abs/2605.07723 |
| `R` | "Phantom References: Hallucinated Citations That Survive Peer Review" (July 2026 preprint) | https://arxiv.org/abs/2607.00738 |
| `S` | Blankespoor, deHaan & Li, "Generative AI in Financial Reporting" — **peer-reviewed**; the specificity reversal | https://doi.org/10.1111/1475-679x.70050 |
| `T` | Li et al., "Emails by LLMs" — workplace email comparison | https://koustuv.com/papers/WebSci25_EmailLLM.pdf |
| `U` | Ben-Zion & Lazebnik, "Playful AI in Professional Email" — 16,880 real emails, July 2026 | https://arxiv.org/pdf/2607.11749 |
| `V` | Fortune, "Your shareholder letter sounds like ChatGPT wrote it" — the Barron's negative-parallelism count. **PARTIAL**: underlying methodology and denominator unavailable | https://fortune.com/2026/04/24/ai-shareholder-letters-ceo-phrase-chatgpt/ |

**Evidence-quality note.** Of the fourteen, only `S` is stated to be peer-reviewed; `K` is an editorial in a peer-reviewed journal; the rest are preprints or journalism. `M` carries a conflict of interest on the one claim it is cited for. This is a young literature and the skill's numbers should be read as the current best available, not as settled.

Sources cited **inside** `A` that I did **not** open, and which therefore reach this skill at one remove: Reinhart et al. (PNAS 2025), Juzek & Ward (ACL 2025; arXiv 2508.01930), Russell, Karpinska & Iyyer (ACL 2025), Merrill et al. (*Washington Post*, Nov 2025), Kriss (*NYT Magazine*, Dec 2025), Huang et al., Geng & Trotta, Cheng et al. (*Advances in Simulation* 2025), Fiedler & Döpke (2025), Sun et al. (arXiv 2502.12150), Edwards (*Ars Technica*, Nov 2025). Claims resting on these are **PARTIAL** throughout — `A` is a well-referenced tertiary source, not a primary one.

**Attempted and failed:** arstechnica.com (fetch blocked); science.org (403); WebSearch (budget exhausted).

---

## 1. Provenance and currency of source `A`

**VERIFIED.** Fetched 30 July 2026. The MediaWiki revisions API gives the page's latest revision as **revid 1366799915, 2026-07-30T08:51:18Z** — the copy I read is the live version as of the day of writing, not a cached or archived one. The page is maintained by WikiProject AI Cleanup and carries its own caveats, which the skill reproduces rather than papers over:

> "this list is *descriptive*, not *prescriptive*; it consists of observations, not rules."

> "**The patterns listed here are also only potential *signs* of a problem, not *the problem itself*.** … **Please do not merely treat these signs as the problems to be fixed; that could just make detection harder.**"

That second quote is the direct basis for the "tells are symptoms" argument in `SKILL.md` Step 2, `tells.md` (header), `over-correction.md` ("The deeper point"), and `README.md`. It is the single most load-bearing borrowing in the skill.

**A caveat the skill states and should keep stating:** `A` is written to detect *undisclosed AI content on Wikipedia*, and says so — "some of the signs may be broadly applicable, some may not apply in a non-Wikipedia context." Roughly half the page (markup bugs, citation templates, AfC submission statements, edit summaries, permissions gaming, `oaicite`/`[cite: 1]`/`grok_card` artifacts) is Wikipedia-process-specific and was deliberately excluded. What was carried over is the language, style, and content material.

## 2. The individual tells in `tells.md` §A

**VERIFIED against `A`** — each of these is a named section of the page with worked examples, and the "words to watch" lists in `tells.md` are drawn from its `tmbox` word lists:

| `tells.md` | Section in `A` |
|---|---|
| A1 Significance inflation | "Undue emphasis on significance, legacy, and broader trends" (WP:AILEGACY) |
| A2 The participial tail | "Superficial analyses" — attributing analysis via a trailing present-participle phrase |
| A3 Copula avoidance | "Avoidance of basic copulatives ('is'/'are' phrases)" |
| A4 AI-vocabulary density | "High density of 'AI vocabulary' words" (WP:AIVOCAB) |
| A5 Negative parallelism | "Negative parallelisms" + the three sub-shapes: "Not just X, but also Y", "Not X, but Y", "X rather than Y" |
| A6 Rule-of-three padding | "Rule of three" (WP:RO3) |
| A7 Elegant variation | "Lexical diversity/elegant variation" (WP:AIELEVAR) |
| A8 Vague attribution | "Vague attributions and overgeneralization of opinions" (WP:AIWEASEL) |
| A10 Challenges-and-prospects arc | "Outline-like conclusions about challenges and future prospects" |
| A13 Promotional adjectives | "Promotional and advertisement-like language" (WP:AIPUFFERY) |
| A15 Knowledge-gap hedges | "Knowledge-cutoff disclaimers and speculation about gaps in sources" |
| A18 Fractal summarizing | "Section summaries" (listed under *Historical indicators*) |
| A19 Em dashes | "Overuse of em dashes" (WP:AIDASH) |
| §C formatting tells | "Title case", "Overuse of boldface", "Inline-header vertical lists", "Emoji as formatting", "Unusual use of tables", "Curly quotation marks", "Skipping heading levels", "Thematic breaks before headings", "Use of Markdown" |
| §B (partly) and §D | "Signs of human writing" §Syntax; "Ineffective indicators" |

**Three tells in §A are NOT from `A`:**

- **A9 False balance** — **PARTIAL.** From `D` (Robbins), who names "Unnaturally Perfect Balance — every point has a counterpoint; every advantage has a corresponding challenge mentioned" and "Computational Hedging" ("it's not just X, but also Y" / "rather than A, we should focus on B" as constructions that avoid falsifiable claims). Read at second hand. `B` has no direct equivalent; `A` has "Outline-like conclusions" which is adjacent but is about a closing formula, not about pervasive both-sidesing. **The claim that false balance is the most damaging tell for family-office writing is my own editorial judgement, not a sourced finding** — it is argued in `genres.md`, not asserted as research.
- **A14 Genre glitch** — **PARTIAL.** From `E` (Rettberg), read at second hand, and cross-referenced in `A`'s promotional-language section which cites the same post. The two examples used in `tells.md` (the NYT tomato piece, "tart bursts of flavor in salads and sandwiches"; a legal memorandum describing an Amtrak route as "famous for its scenic views") come from the summarizer's extraction of `E`. **I did not verify either example against the original NYT or court document.** They are presented in `tells.md` as documented examples, which is accurate as to `E` and unverified as to the underlying artifacts.
- **A16 Invented concept labels** and **A17 False ranges** — **PARTIAL.** From `B`: "Invented Concept Labels — compound labels ('supervision paradox') sounding analytical but undefined" and "False Ranges — 'From X to Y' constructions where items aren't actually on a spectrum." Read at second hand from the directory listing only; I did not open the individual pattern pages.

**A11 (hollow openers/closers) and A12 (the "worth noting" family)** — **PARTIAL, composite.** `A` covers the closer half directly under *Historical indicators* → "Didactic disclaimers (November 2022–2024)", words to watch *"it's important/critical/crucial to note/remember/consider, worth noting, may vary"*, and "Section summaries", words to watch *"In summary, In conclusion, Overall"*. `B` supplies the opener half and the modern framing: "'It's Worth Noting' — filler transitions signaling nothing substantive", "The Signposted Conclusion", "'Imagine a World Where…'", "'Here's the Kicker'", "'Let's Break This Down'". The specific opener list in `tells.md` ("In today's rapidly evolving landscape," "As we look ahead to," "I wanted to take a moment to") is **my own composition in the same family** and is not quoted from either source.

**Note on A12's currency:** `A` files the didactic-disclaimer form under *Historical indicators* (2022–2024), i.e. largely trained out. `tells.md` reflects that — it says the older form appears mostly in older drafts while the family survives. **PARTIAL**, since `A` does not itself claim the shorter modern variants persist; that is inference supported by `B`'s inclusion of "It's Worth Noting" as a current pattern.

**A5's corporate-prose counts** — **PARTIAL**, from `V`. The tell itself is VERIFIED against `A` in the table above; the figures beside it are not. `tells.md` §A5 reports a count of large-company filings and shareholder letters finding the construction in **49 documents in 2023, 100 in 2024, and 208 in 2025**, that several of the named companies acknowledged AI assistance, and that **Schwab said its flagged example was written entirely by a human**. `V` is Fortune reporting a count made by Barron's; the methodology and the denominator are unavailable — how the documents were selected, and out of how many, is unstated — so the direction is usable and the rate is not. That is why §A5 presents the counts as a density flag on corporate prose and never as evidence about a particular sentence.

## 3. The AI-vocabulary word list and its era breakdown

**VERIFIED against `A`** for the list and the eras. `A`'s box carries a footnote requiring each word to be corroborated by at least one reliable external source. Its era breakdown, reproduced in condensed form in `tells.md` §A4:

- 2023 – mid-2024 (GPT-4): *Additionally, boasts, bolstered, crucial, delve, emphasizing, enduring, garner, intricate/intricacies, interplay, key, landscape, meticulous, pivotal, underscore, tapestry, testament, valuable, vibrant*
- Mid-2024 – mid-2025 (GPT-4o): *align with, bolstered, crucial, emphasizing, enhance, enduring, fostering, highlighting, pivotal, showcasing, underscore, vibrant*
- Mid-2025 on (GPT-5): *emphasizing, enhance, highlighting, showcasing*, plus the notability/attribution vocabulary

Also **VERIFIED from `A`**, and reproduced as the "one instance is not a pattern" rule: *"One or two of these words appearing in an edit may be coincidental, but an edit (post-2022) introducing lots of them, lots of times, is one of the strongest tells for AI use."* And the literalism rule: *"a word being overused by AI does not imply that its synonyms are also overused."*

**Third pass: the single pooled list was removed, because it is not defensible.** `tells.md` §A4 no longer carries a "current core list" to strike from. `J` generated 384 essays from identical prompts and found **provider-specific corridors** — ChatGPT *educational/lead/enhance/ensure/additionally*; Claude *people/important/meaningful/genuine/understand/simply*; Gemini *powerful/direct/fundamentally/prominent* — with *additionally, potential, navigate, significantly, foster* and *vital* **overused by one model and underused by another**, *additionally* most starkly (heavy in ChatGPT, avoided by Gemini). **VERIFIED**, with the caveat that `J` is a 2026 preprint naming products rather than exact model-version identifiers.

That finding also demotes several second-pass entries. *navigate* was upgraded in pass two from "my own guess" to VERIFIED on `G` (Juzek: "semi-formal and corporate or academic-sounding, such as 'delve', 'resonate', 'navigate', and 'commendable'"); pass three shows it is **model-specific**, so it is evidence about which model, not whether a model. Same for *foster*. The other pass-two additions — *resonate, commendable* (`G`), *comprehend, swift* (`G`, reporting Yakura), *nuanced* (`G`, via the RLHF replication) — stand as observed overuse but are no longer presented as a checklist.

***holistic* is now cut**, not merely flagged. Pass three (`out-humanizer-refresh.md` item 23) found no primary corpus evidence for it; it was the last UNVERIFIED word in the list and it is gone rather than shipped with an asterisk.

**What survives as a shared signal is the register, not the words** — and that is what §A4 now teaches. **VERIFIED** from `K` (86 *J Appl Physiol* articles from 2026 vs 2020: top-twenty AI-associated words up an average **207%**; 462 matched NIH grant abstracts each year, up **115%**; concern focused on *transforms, shifts, reshapes*) and `L` (NDSS, USENIX Security, IEEE S&P, ACM CCS, 2000–2025: "pronounced post-2022 increase" in marker words across all four venues). **Both caveats are carried in `tells.md` itself:** `K`'s authors call their work "exploratory and descriptive," and their 50-word candidate set was chosen with help from ChatGPT 5.4, which is circular; `L` is a preprint measuring publications through 2025, not July-2026 model output. Neither establishes authorship — they establish a corpus shift.

**The false-positive number now in §A4 is VERIFIED** from `E2` (Russell, Karpinska & Iyyer): 31% of the explanations attached to experts' *incorrect* calls cited vocabulary, on human-written articles that happened to contain *delve* and *crucial*. This is the strongest available argument for the density rule and against striking isolated words.

### 3a. Why the words are overused — the RLHF mechanism

**VERIFIED from `G`**, and new in the second pass. This replaces the thinner explanation `tells.md` §A1 originally carried.

Juzek and Ward locate the cause in reinforcement learning from human feedback: human annotators rank candidate outputs, and the researchers hypothesised that the annotators' own subtle preferences become amplified into the model's biases. They then **replicated the stage themselves**, recruiting English-speaking testers from the Global South (paying $15/hour rather than the sub-$2 typical of the outsourced work), and found their testers "did prefer outputs that contained AI buzzwords."

Two consequences the skill uses:

- `tells.md` §A1 now says the inflation "is what somebody, somewhere, ranked higher" — that is this finding, not a metaphor.
- **The famous words are decaying fastest.** `G` reports that the same testers, while favouring buzzwords generally, "tended not to prefer texts containing 'delve' and 'nuanced', possibly because they're so often talked about as hallmarks of ChatGPT." `tells.md` §A4 carries this. It predicts the list hollows out from the famous end.

`G` also notes that different models have different idiolects: Rudnicka compared ChatGPT and Gemini on the same topic and found ChatGPT more formal (*glucose*) and Gemini more accessible (*blood sugar*) — distinct enough to read as different authorship.

## 4. The quantitative claims

Three numbers appear in `references/`. All three:

- **"66% verbs, 14% adjectives" and "almost entirely style words"** (`tells.md` §A4) — **VERIFIED from `C`**, quoted from the paper: *"the 2023–2024 excess words were not content-related nouns but rather style-affecting verbs and adjectives"*; *"Among 379 excess style words in 2024, verbs dominated at 66%, with adjectives comprising 14%."* The paper also gives frequency ratios — *delves* 28.0, *underscores* 13.8, *showcasing* 10.7 — and estimates *"at least 13.5% of 2024 PubMed abstracts were processed with LLMs."* The 13.5% figure is **not** used anywhere in the skill; it is about biomedical abstracts and would not transfer to letters. Read at second hand (`C` label above).
- **"roughly 57% accuracy on AI texts and 64% on human ones"** (`limits.md` §3) — **PARTIAL.** `A` reports this from Fiedler & Döpke, *International Review of Economics Education* 49 (2025), on excerpts from German theses. I did not open the study. The domain (German academic theses) is remote from family-office correspondence and the number should be read as illustrative of the general finding, not as a rate applying to letters.
- **"around 90% … for heavy LLM users"** (`limits.md` §3) — **PARTIAL.** `A` reports this from a 2025 preprint (Russell, Karpinska & Iyyer), including the framing that tagging ten pages would yield roughly one false positive. Not opened. `A` also cites Cheng et al. (*Advances in Simulation*, 2025) for humans performing at chance generally. The direction of all three findings is consistent; the exact figures are second-hand.

## 5. Detection tools

**VERIFIED from `A`** (WP:AIDETECTION), and the basis for `limits.md` §2 and `tells.md` §D: detectors *"perform better than random chance"* but have *"non-trivial error rates"*, and *"can be susceptible to factors such as text modifications (e.g. paraphrasing, markup, and spacing changes) and the use of models not seen during detector training."* `A` cites Dik et al. on GPTZero and the RAID benchmark (Dugan et al., ACL 2024) for this.

**VERIFIED — upgraded from UNVERIFIED in the second pass, and now the best-sourced claim in the skill.** In the first pass I recorded that false positives fall hardest on non-native English writers as unverifiable and hedged it in `limits.md`. It took one search to find the peer-reviewed primary source, `H` (Liang et al., *Patterns*, Cell Press). Quoted findings, all read directly:

- Seven widely used GPT detectors, run over 91 TOEFL essays by non-native speakers and 88 US eighth-grade essays (Hewlett ASAP dataset). The detectors "accurately classified the US student essays" but "incorrectly labeled more than half of the TOEFL essays as 'AI-generated' (average false-positive rate: 61.3%)."
- 19.8% of the human-written TOEFL essays were flagged by **all seven**; 97.8% by at least one.
- **The diagnostic result:** enriching the TOEFL essays' vocabulary with ChatGPT dropped the average false-positive rate "by 49.7% (from 61.3% to 11.6%)". Text perplexity rose correspondingly. The paper states the general form directly: "more literary language was classified as more 'human': enhancement of word choice in non-native English writing samples reduced misclassification, while simplifying native writing samples increased it, suggesting that GPT detectors are inadvertently penalizing individuals with limited linguistic proficiency."

`limits.md` §2 now carries all of this under "What detectors actually measure," with three consequences drawn out — most importantly that **the enrichment result is evidence the detectors are broken, not a technique to use.** Following it would mean adding back exactly the vocabulary inflation the skill removes (`tells.md` §A4, §A13): a worse letter for a better score. The skill says so explicitly so the finding cannot be quietly repurposed.

The third consequence is uncomfortable and worth keeping visible: **this skill makes prose plainer, and plainer prose scores worse on detectors.** That is stated in `limits.md` rather than buried.

## 6. Em dashes — the folklore correction

**Rewritten in the third pass, from "handle carefully" to an explicit correction**, because two independent findings cut against the folklore and clients arrive believing it.

- **VERIFIED (`M`)** — a June-2026 paired corpus of 510 passages found the dash concentrated in Claude at roughly **5.4 per 1,000 words against 1.1** for the tested GPT models, with vendor identifiable from prose style alone at **ROC-AUC 0.96**. The em dash is a *Claude* tell, not an *AI* tell. **Three caveats are carried in `tells.md` §A19 itself**, because they matter: 510 passages is small; `M` is an independent preprint by a researcher associated with a humanizing service, which is a live conflict of interest for this exact claim; and its GPT set was GPT-3.5/4o-mini/4o, so it says nothing about GPT-5 punctuation.
- **VERIFIED (`N`)** — a survey synthesizing linguistic-comparison studies reports AI text using a *less* varied punctuation set than human text, with **fewer** dashes, question marks, parentheses, semicolons and colons.

Together these confirm the rule §A19 already used — compare frequency and function against the author's own baseline, never strip the punctuation — so the skill now says so explicitly and cites it rather than presenting it as editorial caution.

**One first-pass claim was retracted, not merely softened.** §A19 previously said models "tend to produce spaced ` — `" contrary to typographic practice. That came from `A`. Pass three found **no primary current-model measurement of dash spacing at all** — the comparative work counts dashes, not the spaces around them (item 24, UNVERIFIED). The assertion is gone; spacing is now treated purely as an author fingerprint.

**A second first-pass claim was narrowed.** §A19 previously said vendors had "tuned the dash down" in GPT-5.1 (late 2025), sourced to `A` citing Edwards, *Ars Technica*, which no pass could fetch. What OpenAI announced in November 2025 was em-dash *instruction-following* — ChatGPT now honours a custom instruction to avoid them — not a measured drop in default output. §A19 now says that instead, which supports the same conclusion (absence proves nothing) on a claim that can be checked. **VERIFIED** as to the instruction-following; the baseline-rate claim is withdrawn.

## 7. Structural tells — now the load-bearing half

The third pass's central strategic finding: **structural signals survived vocabulary drift better than lexical ones.** `SKILL.md` Principles and `tells.md` §A4 now say so, and three new entries carry it.

- **§A21 uniform quotation handling — VERIFIED (`E2`).** Expert annotators flagged quotations in **33.8%** of their explanations for paraphrased AI articles; close reading found quotes "always in the same format and style," commonly at paragraph ends. The investment-writing application (manager quotes, meeting notes and expert comments all flattened into one template) is my extension, not a finding.
- **§A20 over-explanation — VERIFIED (`O`), transferred with an explicit caveat.** StoryScope analysed 61,608 ~5,000-word stories: AI dialogue served philosophical debate in **59%** of stories vs **34%** human, and AI stories explicitly explained their themes **77%** vs **52%**. **This is fiction.** `tells.md` §A20 says so in bold and limits the transfer to the narrative-shaped parts of business writing — anecdotal openings, reconstructed conversations, founder stories — explicitly excluding ordinary board prose. A reviewer should check I held that line.
- **§A22 citations — VERIFIED (`P`, `Q`, `R`) plus PARTIAL (`A`).** Across 17,443 model-generated citations no model exceeded a **47.5%** verified-existence rate, worsening under recency constraints while staying format-compliant (`P`). An audit of 111 million references found non-existent citations rising sharply from mid-2024, conservatively >146,932 hallucinated references in 2025, correlating with estimated LLM-writing intensity at r=0.441, p<0.001 (`Q`). Roughly **one in twenty** 2025 NeurIPS and USENIX Security papers carried at least two likely-hallucinated references *after peer review* (`R`). The second failure mode — a real source attached to a claim it never made — is **PARTIAL**, resting on `A`'s maintained-editor observation rather than a controlled entailment study, and it is the more dangerous one because existence-checking passes.

All three citation sources are preprints, and `P`'s task explicitly forced citation generation without retrieval. `tells.md` §A22 therefore instructs **flag, do not fix** — it routes citations to the Questions section rather than pretending prose editing can verify them.

## 7a. The finding that reversed an assumption

**VERIFIED (`S`), peer-reviewed, and the most consequential single item in the third pass.** A 2026 study of earnings releases, prepared call remarks, risk factors, MD&A and IPO filings found passages with higher detected GenAI use were **more readable, more positively toned, and more specific** — the authors attributing the specificity to careful prompting and human editing rather than raw model tendency.

The skill had been leaning on "AI prose is vague" as though it were diagnostic. In this audience's own genre, it is not. Three files changed: `tells.md` (header rule), `SKILL.md` Step 1 and Principles, and `limits.md` §4. The distinction now drawn everywhere is that **vagueness diagnoses the sentence, never the author** — which leaves the editing advice intact and removes only the provenance inference.

Two caveats: authorship in `S` is inferred via a validated commercial detector rather than disclosed, and the corpus ends in 2024. Also from `S`, and the basis for the new block-level instruction in `SKILL.md` Step 1: detected GenAI reached only **up to 4.5%** of new text in some disclosure types by 2024, spread thinly across many reports and probably understated because final documents are human-edited. Real documents are human with AI islands, not synthetic wholes.

## 7b. Business-message effects — `genres.md`

All **VERIFIED**, all with their genre attached because none of them was measured on a family-office document.

- **`T` (workplace email, controlled comparison):** GPT-4 replies ran **129.2% more sentences**; **10.5% fewer** first-person-singular and **142% more** first-person-plural pronouns; fewer past/present/future temporal references; 19% more prepositions, 43% more conjunctions. **82.9%** of participants picked the AI reply as most unnecessarily wordy, describing it as "robotically warm-hearted" and "excessively polite and positive." Caveat carried: GPT-3.5/GPT-4, Llama 2, Mistral 7B — not 2026 frontier models.
- **`U` (field experiment, 16,880 real work emails, 121 employees, six companies, July 2026):** GPT-5 "professional" rewriting **decreased** measured positivity; playful rewriting increased it; neither changed open rates, reply rates, or response time. This is why `genres.md` says to compare against *the sender's own* warmth — both excess warmth and sterile professionalism are artifacts of the rewrite instruction.

The applications to LP letters and board notes (*we believe* erasing who decided; polished timelessness erasing the quarter's sequence) are my extensions of `T`, reasoned not measured.

## 7c. What the third pass told me to stop claiming

Recorded because it changed shipped text:

- **Short punchy fragments as a 2026 model tell — UNVERIFIED (item 25).** `over-correction.md` §1 called this "a recognized AI tell in its own right," sourced only to `B`, a dateless directory. No primary corpus establishes it. The advice stands — it is bad prose — but the claim is now marked unverified in the file itself.
- **Informality as a human counter-signal — CONTRADICTED (`E2`, item 8).** Pass two added a note that models strip contractions. Pass three found an expert annotator repeatedly misclassifying a reasoning model *because* it used contractions, slang, *just* and *actually*; the paper's verdict is that they "relied too much on signs of informality." `tells.md` §B now runs the inference one way only: restore an author's contractions, never read them as proof of human authorship.
- **Perfect grammar — CONTRADICTED / VERIFIED (item 26).** Already in §D as a weak signal; now supported rather than asserted.
- **Bold-first bullets / parallel lists — UNVERIFIED (item 18).** No current-model corpus isolates parallel bullet structure. `tells.md` §C keeps them as a paste-and-genre diagnosis, which is what they were already framed as.
- **The Economist (`I`) stays PARTIAL and is not used as quantitative evidence** — body and method inaccessible in both passes that tried.

## 8. Language convergence

**Upgraded from PARTIAL to substantially VERIFIED in the second pass.** `A` cited four studies for the claim that human writing is absorbing LLM patterns; I opened none of them in the first pass. `G` reports the strongest of them at first hand:

> Research led by Dr Hiromu Yakura at the Max-Planck Institute for Human Development in Berlin found that words overused by ChatGPT — the famous 'delve', as well as 'comprehend', 'boast', 'swift', and 'meticulous' — saw a spike in usage in conversational podcasts and academic YouTube talks after ChatGPT's release.

The authors' own framing, quoted in `G`: *"machines, originally trained on human data and subsequently exhibiting their own cultural traits, can, in turn, measurably reshape human culture."* A student-led FSU project reached similar conclusions.

Two important qualifications, both in `G` and both reflected in the skill:

- **Juzek is careful about causation.** "Especially in the popular discourse, there is a lot of jumping to conclusions, but causality is really hard to show." He and Rudnicka both think LLMs are more likely *accelerating* changes already underway than driving them alone.
- **This is why researchers use podcasts.** Written text can no longer be assumed to reflect unaided human language choices, so unscripted speech has become the control. That is a striking methodological consequence and it is why the convergence evidence is credible: podcast speech is not where you would expect chatbot vocabulary to leak.

`I` adds a July-2026 data point (convergence increasing with every model update) but is PARTIAL — paywalled.

## 9. Two named-practitioner observations the skill leans on

**VERIFIED from `G`**, quoting Alex Mahadevan, director of MediaWise at the Poynter Institute. These are testimony, not research, but they are the closest thing found to independent confirmation of the skill's central thesis — and they were found *after* the thesis was written, not used to build it:

> "If you put AI-generated text in front of most editors, they will shake their heads, because it is empty. The dead giveaway for me is just that it's a lot of words that don't say anything. In journalism, we always say, 'Show, don't tell.'"

That is `SKILL.md`'s "specificity is the actual cure" and `over-correction.md`'s "the deeper point," arrived at independently. `G` also gives a clean real-world instance of negative parallelism plus significance inflation in one sentence — Mahadevan's example of ChatGPT's "broad, sweeping, emotional statements": *"AI in journalism isn't just a tool, it's a revolution."*

Juzek supplies the other line worth keeping: *"In the past, people were too quick to make the link between quality of form and quality of content, and ChatGPT broke that."*

Also from `G`, and relevant to `voice.md`'s insistence on preserving idiosyncrasy — Mahadevan's worry that default AI style "tends to smooth out dialects, activist language and ways specific communities actually talk." Homogenisation is a live concern, though `G` records that hard evidence for it is not yet in.

## 10. Two things found but deliberately not used

- **"I rise to speak."** `G` reports UK MPs and political journalists noticing a rise in parliamentary speeches opening this way, attributed to ChatGPT speechwriting. Genuinely interesting, genre-specific to Westminster, and useless for family-office correspondence. Not added.
- **Prevalence figures.** `G` cites ChatGPT at 800 million weekly users and Common Crawl data suggesting "a narrow majority of new articles on the web are authored by generative AI." Both are second-hand in `G` and neither changes any editing decision, so neither is in the skill.

## 11. What the second pass found I had stated backwards

Recorded prominently because it is the kind of error the rest of this file exists to catch.

**`tells.md` §B originally listed actor-hiding passive voice among the problems to fix without noting its direction — and the direction is the opposite of what a reader would assume.** `G` reports Rudnicka's finding that when asked to review drafts, ChatGPT and Grammarly both **avoid the passive voice**, along with slang, contractions, and colloquial language, and both strip *in order to* in favour of concision. So heavy passive voice points *toward* a human writer. Listing it near a catalogue of AI tells invited exactly the wrong inference. §B now states the direction explicitly, and §D lists the passive among the signals that point the other way. **VERIFIED from `G`.**

The same finding produced a genuine improvement rather than just a correction. Because models *remove* contractions and colloquialisms, an author whose own writing has them will find them gone from an AI draft — so **restoring them is voice restoration, not the forced informality that `over-correction.md` §2 warns against.** Both files now carry that distinction, with the voice sample as the arbiter. The first-pass skill would have told an editor to leave the contractions out.

## 12. Claims in the skill that are NOT research findings

Flagged so they are not mistaken for sourced material. These are editorial judgement, and a reviewer should treat them as arguable:

- **The whole of `genres.md`.** Which tell is worst in an LP update versus a condolence note; the three-or-four-sentence condolence rule; "if there is no specific memory, the note gets shorter, not longer"; that bold-first bullets are legitimate in an IC memo and fatal in a condolence note. Reasoned from the tell catalogue and from what the documents are for. **No source.** The same applies to everything added later in that file: the four questions in "If your document is not listed" and the neighbours it suggests, and every ruling in "Social or public post" — that hashtags and emoji are platform conventions the author's own previous posts decide, that a one-sentence paragraph is native there rather than an over-correction, and where the line falls between a real question to the comments and a hollow closer in call-to-action costume. Editorial judgement, arguable, no source. No number in that entry is claimed as measured: character caps and truncation folds are named without figures on purpose, because they are platform settings that move.
- **The carve-outs in `SKILL.md`'s output contract.** Where the line falls between a claim and a tell ("a number, a commitment, an attribution, a disclaimer, an assurance" against significance inflation and a participial tail), and the two cases in which a name or an entity may leave the revision at all — a collapsed elegant variation (`tells.md` §A7) and a paragraph cut for emptiness. Both are drawn from what the worked example already does rather than from any source, and both are arguable: a stricter reading would log every cut assurance, and a looser one would let any name go unnamed. **No source.**
- **The two-question limit in `voice.md`**, and the specific pair chosen. Judgement about what people actually answer.
- **"Check the voice sample against the tells before calibrating to it"** (`voice.md`). Not in any source; it follows from the tells being learnable, and it is one of the more consequential design choices in the skill.
- **The ranking in `SKILL.md` Step 1** — that the participial tail and significance inflation cost the reader most. `A` calls vocabulary density "one of the strongest tells" for *detection*; ranking by *cost to the reader* is a different axis and is mine. **The five-entry reading order** in `tells.md` ("Where to start on a short draft" — §A1, §A2, §A9, §A11, §A13) sits on the same axis and is the same judgement: no corpus measured which tells appear most often in business prose, and §4 of this file explains why none could have.
- **The entire worked example** in `assets/example/`. Fictional, written for this skill. The Onboarding Redesign program, R. Osei-Lowe, the vendor, and every figure in it are invented.
- **`over-correction.md` as a whole.** `B` supplies two of the ten moves (fragments, false vulnerability); the other eight — forced colloquialism, inserted anecdote, punctuation stripping, vocabulary substitution as the whole edit, length as proxy, uniform sentence length, the one-sentence paragraph, register drift — are observed failure modes, not sourced findings.

## 13. What still needs doing

Closed since the first pass: the 2026-currency gap (§7, §7a–§7c), the non-native-speaker detector claim (§5), and *holistic* (§3, cut). What remains, in order of value:

1. **Open the third-pass primaries myself** (`J`–`V`). Fourteen sources reached this file through a research report I did not independently re-read. The report is well-labelled and I have no reason to doubt it, but the discipline this file exists to enforce says second-hand is second-hand — and `M`'s conflict of interest and `K`'s acknowledged circularity are exactly the kind of thing worth confirming at the source.
2. **Open the two remaining second-hand figures** in §4 — Fiedler & Döpke (57%/64%), Russell et al. (~90%). Note that `E2` now has a URL, so the second is one click away.
3. **Get the body of `I`** (*The Economist*, 30 July 2026). Paywalled in two passes; `archive.ph` timed out. Their own study is the most current thing anyone found and its method is still unseen.
4. **Verify the two genre-glitch examples** (§2, A14) against the original NYT piece and the original filing, or attribute them explicitly to Rettberg's account.
5. **Re-fetch source `A`** and diff the era lists. They turned over twice between 2023 and 2026; assume they have moved again.
6. **Watch `J` specifically.** The provider-corridor finding now shapes how `tells.md` §A4 is written. It is a single 2026 preprint identifying products rather than model versions. If it does not replicate, that section needs rewriting again.

**A method note for whoever does this.** Three passes, and the pattern held every time: **the errors were not in what I could not find, they were in what I asserted without checking.** Pass one declared research impossible because one tool's budget was exhausted — a fact about which tool I reached for, not about the world. Pass two fixed that and still shipped a pooled word-list, a spaced-em-dash claim, and an implicit vagueness-means-AI inference, none of which survived pass three. Each was checkable at the time. Before recording something as unverifiable, exhaust the routes; before recording something as true, notice that you have not checked it.
