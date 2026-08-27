# Evidence base

Every figure quoted in SKILL.md, with source, sample and confidence. All are pre-2026. Re-check a figure against its linked source before quoting it to a client or in writing.

## Contents

1. [People prefer congenial information](#1-people-prefer-congenial-information---the-size-of-the-effect) - Hart 2009 meta-analysis, d = 0.36. Why low stated confidence does not excuse the gate.
2. [The search engine is not neutral on yes/no questions](#2-the-search-engine-is-not-neutral-on-yesno-questions) - White 2013. The 3-4x yes-caption skew and the 65.1% / 62.4% figures, and which is which.
3. [Conversational search makes it worse](#3-the-20242026-change-conversational-search-makes-it-worse) - Sharma 2024. 1.46% to 15.00% attitude-aligned queries; citations increased the bias.
4. [Professional searchers get strategies wrong at a high rate](#4-professional-searchers-get-search-strategies-wrong-at-a-high-rate) - Salvador-Oliván 2019, 92.7% error rate. Basis for B2.
5. [Negative results are systematically harder to find](#5-negative-results-are-systematically-harder-to-find) - Turner 2008, 51% versus 94%. Basis for the absence rule in Step 5.
6. [Assigned devil's advocacy is weaker than locating real dissent](#6-assigned-devils-advocacy-is-weaker-than-locating-real-dissent) - Nemeth 2001. Why the output is queries, not arguments.
7. [Base rates beat inside-view estimates](#7-base-rates-beat-inside-view-estimates) - Flyvbjerg 2023, the 47.9% / 8.5% / 0.5% anchor and its limits.
8. [The backfire effect mostly did not replicate](#8-a-correction-to-standard-advice-the-backfire-effect-mostly-did-not-replicate) - Wood & Porter 2019. Why Step 5 leads with the worst finding.
- [What already exists, and what this adds](#what-already-exists-and-what-this-adds) - neighbouring public skills and the three checkable differences.

## 1. People prefer congenial information - the size of the effect

**Hart, W., Albarracín, D., Eagly, A. H., Brechan, I., Lindberg, M. J., & Merrill, L. (2009). "Feeling validated versus being correct: A meta-analysis of selective exposure to information." *Psychological Bulletin*, 135(4), 555–588.**

- Overall congeniality bias **d = 0.36**, 95% CI 0.34–0.39.
- 67 reports, 91 studies, 300 independent groups, ~8,000 participants.
- **Strengthens** the bias: high commitment to the belief, high value relevance, closed-mindedness, **low confidence in one's own position**, and - counterintuitively - availability of high-quality information.
- **Weakens** it: high utility of the uncongenial information for a goal the person actually has, prior receipt of supportive information, low commitment, high confidence, open-mindedness.
- Defence-motivation moderators explained 13% of variance; accuracy-motivation moderators a further 7%.

Why it drives the design: the "low confidence strengthens the bias" result is the reason this skill does not accept "I haven't made up my mind" as grounds to skip the gate. It is also the reason the pack must make the contrary evidence *useful* - utility is the strongest documented lever against the bias.

Confidence: high. Large, well-cited meta-analysis. Contested at the margins on whether selective exposure translates into attitude change; not on whether the selection itself occurs.

https://socialactionlab.org/wp-content/uploads/2024/01/Hart_Feeling-Validated-Versus-Being-Correct-A-Meta-Analysis-of-Selective-Exposure-to-Information_2009.pdf

## 2. The search engine is not neutral on yes/no questions

**White, R. W. (2013). "Beliefs and biases in web search." *SIGIR '13*, 3–12.**

- Survey of **198 Microsoft employees who had issued such a question to a web search engine in the two weeks before the survey** (23.1% of all respondents); 1,000 medical yes/no questions from Bing logs covering 2.3M users in September 2012, narrowed to 674 where two physicians agreed on the answer; 6,740 crowd-labelled captions and their landing pages.
- Before searching, **58% leaned yes, 21% leaned no**, 21% equal.
- Yes-only captions appeared **3–4x more often** than no-only captions regardless of the true answer.
- Where both appeared, the top yes **caption** outranked the top no caption **65.1%** of the time (mean rank 2.66 vs 2.98). At the full-**result** level the figure is **62.4%** (2.17 vs 2.98). Do not cross the two: 2.15 is the rank of yes-only results in a different comparison.
- **71.6%** of clicked captions were yes-only.
- Physicians judged **55.2%** of the 674 questions truly yes and **44.8%** truly no - near parity - yet of respondents who believed yes and no equally beforehand, **36% believed yes afterwards against 21% who believed no**.
- Post-search accuracy: **45%** from the top-ranked result, **52.3%** from the final satisfied click. Roughly coin-flip, and asymmetric: 66.2% correct when the true answer was yes, 29.4% when it was no.

Why it drives the design: B1 (symmetry) exists because the retrieval layer itself supplies the confirmation. Mirroring must be explicit and per-claim.

Confidence: high for the search corpus studied (Bing, medical yes/no, 2013). Medium for transfer to 2026 engines and to non-medical questions. The direction of the effect has not been shown to reverse.

https://doi.org/10.1145/2484028.2484053 — open copy: https://www.microsoft.com/en-us/research/publication/beliefs-biases-web-search/
(The author-hosted PDF at ryenwhite.com still serves the file but only over plain HTTP; its TLS certificate expired in 2019, so any HTTPS-upgrading client fails to reach it. Figures above re-checked against the PDF, August 2026.)

## 3. The 2024–2026 change: conversational search makes it worse

**Sharma, N., Liao, Q. V., & Xiao, Z. (2024). "Generative Echo Chamber? Effects of LLM-Powered Search Systems on Diverse Information Seeking." *CHI '24*.**

- Study 1: N = 115, three conditions - conventional web search, conversational search, conversational search with references. Controversial topics: healthcare, sanctuary cities, student loans.
- Share of **attitude-aligned queries**: web search **1.46%** (SD 14.60), conversational **15.00%** (SD 20.62), conversational with references **16.15%** (SD 31.58). F(2,100) = 4.71, p = 0.01. **Cohen's d = 0.76** and **0.60** against web search.
- Preference for consonant articles: 0.80 / 1.79 / 1.89 across the three conditions. F(2,100) = 6.61, p = 0.002, d = 0.63–0.78.
- Trust bias highest in the with-references condition (p = 0.04, d = 0.65) - citations increased the bias rather than checking it.
- Attitude change itself did not differ significantly between conditions.
- Study 2 (N = 213): an LLM expressing opinions **consonant** with the participant produced the highest polarization.

Why it drives the design: this is the strongest single argument for the skill. The tool the user is holding while they ask the question is the amplifier, and the amplification is largest when the system also shows sources. Note the honest limit: the study found no significant effect on measured attitude change or on essay argument balance (~35% confirmatory language across all groups). The demonstrated harm is to the *search behaviour*, not yet to the conclusion.

Confidence: high on the querying result (pre-registered hypothesis, confirmed, moderate-to-large d). Medium-low on downstream consequence - two of five hypotheses were not supported and the authors report that.

https://dl.acm.org/doi/10.1145/3613904.3642459 · preprint: https://arxiv.org/html/2402.05880v2

**Related, 2026, weaker evidence:** Aral, S., Li, H., & Zuo, R. (2026). "The Rise of AI Search: Implications for Information Markets and Human Judgement at Scale." arXiv:2602.13415. 24,000 queries across 243 countries, 2.8M AI and traditional search results, 2024–2025. Reports that AI search surfaces significantly fewer long-tail information sources, lower response variety, and significantly more low-credibility sources than traditional search. Preprint, not peer-reviewed; the credibility and political-lean measures are the authors' own classifications. https://arxiv.org/abs/2602.13415

## 4. Professional searchers get search strategies wrong at a high rate

**Salvador-Oliván, J. A., Marco-Cuenca, G., & Arquero-Avilés, R. (2019). "Errors in search strategies used in systematic reviews and their effects on information retrieval." *Journal of the Medical Library Association*, 107(2).**

- 137 systematic reviews with reproducible MEDLINE/PubMed strategies.
- **92.7%** contained at least one error.
- **78.1%** of errors affected recall.
- Missing synonyms **54.0%**; missing morphological variants **49.6%**; no or misplaced truncation **48.2%**; missing MeSH terms **21.9%**.

**PRESS 2015 (McGowan et al., *Journal of Clinical Epidemiology*)** defines the six things a peer reviewer checks: translation of the question into concepts; Boolean and proximity operators; subject headings; free-text terms; spelling, syntax and line numbers; limits and filters. B1 and B2 of this skill are the general-purpose versions of elements 1, 3 and 4.

Why it drives the design: if trained information specialists publishing in peer-reviewed venues miss synonyms half the time, an unaided professional typing one query into a chat box will do worse. B2 is not optional vocabulary decoration.

Confidence: high for the medical systematic-review context; the error taxonomy transfers, the exact percentages do not.

https://jmla.pitt.edu/ojs/jmla/article/view/567 · https://www.jclinepi.com/article/S0895-4356(16)00058-5/fulltext

## 5. Negative results are systematically harder to find

**Turner, E. H., Matthews, A. M., Linardatos, E., Tell, R. A., & Rosenthal, R. (2008). "Selective publication of antidepressant trials and its influence on apparent efficacy." *New England Journal of Medicine*, 358, 252–260.**

- 74 FDA-registered trials, 12,564 patients.
- FDA judged **38 of 74 (51%)** positive.
- The published literature made it appear that **94%** were positive.
- Effect size inflation in the published record: **32% overall**, range 11–69% by drug.
- 31% of trials were never published; some negative trials were published emphasising secondary outcomes.

Why it drives the design: a first-pass search that finds nothing against the position is the *expected* result even when the position is wrong. This is the empirical basis for the "absence is not absence" rule in Step 5 and for B3's emphasis on registries, dockets and regulator archives rather than journals.

Confidence: high, and replicated in other therapeutic areas. Directly generalises to any field with a filing requirement and a publication incentive; generalises by analogy elsewhere.

https://www.nejm.org/doi/full/10.1056/NEJMsa065779

## 6. Assigned devil's advocacy is weaker than locating real dissent

**Nemeth, C. J., Brown, K., & Rogers, J. (2001). "Devil's advocate versus authentic dissent: stimulating quantity and quality." *European Journal of Social Psychology*, 31(6), 707–720.**

- Authentic minority dissent produced more and better divergent thinking than role-played devil's advocacy. Assigned advocacy in some conditions strengthened the original position rather than loosening it.

Why it drives the design: this is why the skill produces *search targets* rather than counterarguments. A model writing "the case against" is performing assigned advocacy - the weaker intervention, with the added defect of being unsourced.

Confidence: medium-high. Well-cited, modest lab samples, part of a broader minority-influence literature.

https://onlinelibrary.wiley.com/doi/abs/10.1002/ejsp.58

## 7. Base rates beat inside-view estimates

**Flyvbjerg, B., & Gardner, D. (2023). *How Big Things Get Done*.** Database of 16,000+ projects: **47.9%** on budget, **8.5%** on budget and on time, **0.5%** on budget, on time and delivering the promised benefits.

Confidence: medium-high. The database is proprietary and the composition (large infrastructure and IT projects) is not a general population. Use it as an illustration of how brutal a real base rate can be, not as the base rate for the user's question. B5 exists to make them find their own.

## 8. A correction to standard advice: the backfire effect mostly did not replicate

**Wood, T., & Porter, E. (2019). "The elusive backfire effect: mass attitudes' steadfast factual adherence." *Political Behavior*, 41, 135–163.** Across 52 issues and more than 10,000 subjects, corrections generally moved beliefs toward the evidence; backfire was not observed in the great majority of cases.

Why it matters: older advice says exposing people to contrary evidence hardens them, and therefore counsels indirection. That advice is largely unsupported. Delivering disconfirming evidence plainly and early is defensible. This is the basis for the "state the strongest thing against them, first" rule in Step 5.

Confidence: medium-high, and contested. The original Nyhan–Reifler backfire finding stands in specific narrow conditions. Do not tell the user backfire "does not exist"; tell them it is rarer than the folklore says.

https://link.springer.com/article/10.1007/s11109-018-9443-y

## What already exists, and what this adds

Public Claude/LLM skills covering neighbouring ground, reviewed August 2026:

- **`techiejd/claude-skill-steelman`** - pressure-tests a decision by arguing 2–3 alternatives at full strength. Explicitly *requires* the user to state a direction first: "'Should I use X or Y?' isn't a steelman input - pick one and then invoke." It generates no searches.
- **`wanikua/thinking-skills`** - 20 thinking frameworks as slash commands including Red Team, Steelman, Premortem, Inversion. Usage examples all take the form `/critical-thinking Should we switch...`, i.e. the position precedes the analysis. No search output.

Both are competent at what they do. Both share the architectural defect this skill exists to fix: they run *downstream* of a stated position, which is precisely the point at which Sharma et al. (2024) measured the tenfold rise in attitude-aligned querying. And both produce prose arguments - the assigned-advocacy mode that Nemeth et al. (2001) found weaker than locating genuine dissent.

This skill differs in three checkable ways: it still runs after a position is stated but banners the pack `CONTAMINATED` and derives every block from the two-direction sentence alone; its output is pasteable queries and named venues rather than generated arguments; and the output is machine-checked for A/B balance, duplicate queries, leading phrasing and unverifiable venue names.
