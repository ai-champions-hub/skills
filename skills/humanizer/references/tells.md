# The field guide

Every tell, how to recognize it, and what to do about it.

Four sections, in the order you should use them:

- **§A — Model tells.** Characteristic of language models. Usually fixed by deleting.
- **§B — Bad writing that predates AI.** Ordinary craft problems. Fixed by ordinary craft rules, and the author probably wrote them.
- **§C — Formatting tells.** Cheap to spot, cheap to fix, and the ones a reader notices first.
- **§D — Weak signals.** Do not chase these. Flagging them costs you credibility on the findings that matter.

Two rules that apply to the whole guide:

**Density is the signal, not any single instance.** One "crucial," one em dash, one three-item list is coincidence. Six of them in four paragraphs is a pattern. Never build a diagnosis on one occurrence of one thing.

**These are symptoms.** Removing the phrase without supplying the fact underneath it produces prose that is empty *and* harder to spot — a worse outcome than the draft you started with. Where the tell was the only content in a paragraph, cut the paragraph or ask the author what it was for.

**Vagueness is a writing problem, not a provenance test — and in workplace documents it points the wrong way.** A peer-reviewed 2026 study of earnings releases, prepared call remarks, risk factors, MD&A and IPO filings found that passages with higher detected GenAI use were *more* readable, *more* specific, and more positively toned than the surrounding human text; the authors attribute the specificity to careful prompting and human editing rather than to raw model output. So a vague sentence in your draft is worth fixing because it is vague, and tells you nothing about who drafted it. Diagnose emptiness; never infer authorship from it.

---



## Contents

26 sections. They are independent — read the one you need rather than reading end to end.

- [§A — Model tells](#a--model-tells)
  - [A1. Significance inflation](#a1-significance-inflation)
  - [A2. The participial tail](#a2-the-participial-tail)
  - [A3. Copula avoidance](#a3-copula-avoidance)
  - [A4. AI-vocabulary density](#a4-ai-vocabulary-density)
  - [A5. Negative parallelism](#a5-negative-parallelism)
  - [A6. Rule-of-three padding](#a6-rule-of-three-padding)
  - [A7. Elegant variation](#a7-elegant-variation)
  - [A8. Vague attribution](#a8-vague-attribution)
  - [A9. False balance](#a9-false-balance)
  - [A10. The challenges-and-prospects arc](#a10-the-challenges-and-prospects-arc)
  - [A11. Hollow openers and closers](#a11-hollow-openers-and-closers)
  - [A12. The "worth noting" family](#a12-the-worth-noting-family)
  - [A13. Promotional adjectives](#a13-promotional-adjectives)
  - [A14. Genre glitch](#a14-genre-glitch)
  - [A15. Knowledge-gap hedges](#a15-knowledge-gap-hedges)
  - [A16. Invented concept labels](#a16-invented-concept-labels)
  - [A17. False ranges](#a17-false-ranges)
  - [A18. Fractal summarizing](#a18-fractal-summarizing)
  - [A19. Em dashes — settling the folklore](#a19-em-dashes--settling-the-folklore)
  - [A20. Over-explanation](#a20-over-explanation)
  - [A21. Uniform quotation handling](#a21-uniform-quotation-handling)
  - [A22. Citations that look complete but do not hold](#a22-citations-that-look-complete-but-do-not-hold)
- [§B — Bad writing that predates AI](#b--bad-writing-that-predates-ai)
- [§C — Formatting tells](#c--formatting-tells)
- [§D — Weak signals: do not chase these](#d--weak-signals-do-not-chase-these)

**Where to start on a short draft.** Reading §A end to end is right on a long document and disproportionate on three paragraphs — but "open the ones you see" is no help before you know what they look like. So start with five, which is what turns up most often in business prose: **§A1** significance inflation, **§A2** the participial tail, **§A9** false balance, **§A11** hollow openers and closers, **§A13** promotional adjectives. Read those in full. Then run **§C**, which is nine one-line items and takes under a minute. Then open the rest of §A *by name* from the Contents above — the names are written to be recognisable from the draft without reading the entry first, and a name you cannot place is a tell that is not in your draft. **§B** is a separate pass over the same text, and it is the one that catches what the author wrote themselves.

This is a reading order, not a checklist. A clean draft still gets a short diagnosis; five headings are not five findings you owe anybody. (Which five is editorial judgement, not a measured frequency — `sources.md` §12.)

## §A — Model tells

### A1. Significance inflation

The subject's importance asserted rather than shown, usually by tying it to something broader.

**Words to watch:** *stands as · serves as a testament · marks a pivotal moment · underscores the importance of · highlights the significance of · reflects a broader shift · represents a turning point · setting the stage for · a defining moment · speaks to our commitment · reinforces our position · in an increasingly complex landscape*

**Why it happens:** two mechanisms, and both matter for the fix. Models are trained on text where important-sounding subjects get important-sounding language, so specific unusual facts get smoothed into generic praise — the portrait gets blurrier while the caption shouts louder. On top of that, the reinforcement-learning stage rewards what human raters preferred, and researchers who reproduced that stage found their raters did favour outputs containing this register. The inflation is not a bug in the text; it is what somebody, somewhere, ranked higher.

**Fix:** delete the clause. If the significance is real, it is the author's judgement to make, and it needs a reason — ask them what actually changed and put *that* in. "This release marks a pivotal moment in our product journey" is nothing; "Reports now build in under thirty seconds" is the announcement. The same move in any register: "This quarter marks a pivotal moment in the family's investment program" → "We stopped funding new managers this quarter."

**Where it shows up at work:** every reorganisation or rebalancing described as a repositioning; every hire described as strengthening the team; every release that "reflects our ongoing commitment to" something; every finding that "underscores the importance of" the field it already sits in; every quarter that "reflects the discipline that has defined our approach."

---

### A2. The participial tail

An "-ing" clause bolted onto the end of a sentence, asserting significance the sentence did not earn. This is the highest-yield single edit in the guide — cutting these alone transforms most drafts.

**Words to watch, always at a sentence end:** *…, highlighting … · …, underscoring … · …, reflecting … · …, demonstrating … · …, contributing to … · …, ensuring … · …, fostering … · …, positioning us to … · …, further strengthening …*

**Recognize it:** the sentence is grammatically complete before the comma. The tail adds no fact — it adds an opinion about the fact, and usually the most obvious opinion available.

> We moved onboarding onto a single screen, reflecting our commitment to a simpler experience.
>
> We reduced the public equity allocation by three points, reflecting our conviction in a more defensive posture.

**Fix:** cut at the comma. If the conviction matters, it is its own sentence with a reason in it. Cut the tail and check whether anything was lost; almost always nothing was.

---

### A3. Copula avoidance

*Is* and *are* replaced by something with more syllables and less meaning.

**Words to watch:** *serves as · stands as · functions as · operates as · represents · constitutes · boasts · features · offers · maintains · refers to · has emerged as · continues to be*

Listed as an indicator on Wikipedia's *Signs of AI writing*, though no corpus study has put a number on it. Worth watching in copy-edits as much as in first drafts: *serves as* is the kind of phrase a model reaches for when asked to "improve" a sentence that was already fine.

**Fix:** restore *is* or *has*. "The credit sleeve serves as a source of current income" → "The credit sleeve pays us income." Watch for the elaborated version too: *ventured into* for *joined*, *began his tenure as* for *was*.

---

### A4. AI-vocabulary density

Specific overused words. Not a stylistic register — *specific words*, and a word being overused does not make its synonyms suspect.

**There is no defensible universal word-blacklist, and treating one as authoritative is now the main way this section gets misused.** A June-2026 controlled corpus generated 384 essays from identical prompts across the major models and found separate lexical corridors, not one signature:

| Model | Its cluster |
|---|---|
| ChatGPT | *educational · lead · enhance · ensure · additionally* |
| Claude | *people · important · meaningful · genuine · understand · simply* |
| Gemini | *powerful · direct · fundamentally · prominent* |

The finding that matters: *additionally, potential, navigate, significantly, foster* and *vital* were **overused by one model and underused by another** — *additionally* most starkly, heavy in ChatGPT and systematically avoided by Gemini. A word struck from every draft on the strength of a pooled list is as likely to be a fingerprint of the model that did *not* write it.

So ask three questions instead of consulting a list:

1. **Which model produced this?** If the author will say, the corridor above narrows it usefully. If not, weight structure over vocabulary (§A2, §A9, §C2, §C3).
2. **What is this author's own baseline?** A principal who has always written *robust* is not producing a tell.
3. **Is the word doing work here?** *Leverage* meaning *use* is limp whoever wrote it. That is the editing question, and it does not depend on provenance at all.

When vocabulary is inconclusive — which is now the normal case — lean on the structural tells (§A2, §A9, §A20–§A22). They have survived the drift better than any word list.

**What survives across models is the inflationary register, not particular words** — significance verbs run hot everywhere. Journal editors comparing 2026 with 2020 articles found their top twenty AI-associated words up **207%** on average (matched NIH abstracts, 115%), the concern falling on formerly weighty verbs gone routine: *transforms, shifts, reshapes*. Four security venues show the same post-2022 rise. Both are corpus shifts, not authorship tests — and the editors call their own work "exploratory," having picked their candidate words with help from ChatGPT, which is circular enough to be worth knowing.

The historical arc, briefly, because it shows the churn rate: *delve, tapestry, meticulous, pivotal, intricate* peaked in 2023–24; *emphasizing, enhance, highlighting, showcasing* persisted into 2025. The shift was toward **style words over content words** — in 2024 biomedical abstracts, 66% verbs and 14% adjectives, almost no topical nouns. The famous words decay fastest: raters reproducing the training stage favoured buzzwords generally but avoided *delve* and *nuanced* specifically.

**The false-positive risk is measured.** In the ACL expert study, 31% of the explanations attached to experts' *wrong* calls cited vocabulary — on human articles that happened to contain *delve* and *crucial*. Isolated words convict innocent writers. Density, and only density.

**Fix:** replace with the plain word, or delete. *Robust* usually means nothing at all. **Do not run a find-and-replace pass and call the draft fixed** — vocabulary is the shallowest layer, and substituting synonyms while leaving §A1, §A2 and §A9 in place changes nothing a reader can feel.

---

### A5. Negative parallelism

Framing a point as the correction of a misconception nobody held.

**Four shapes:**
- **Not just X, but Y** — "not only a rebalancing but a repositioning"
- **Not X, it's Y** — "This isn't a market call — it's a structural view"
- **No X, no Y, just Z** — "No leverage, no lock-ups, just cash flow"
- **X rather than Y** — "prioritizing durability rather than optics"

**Fix:** state Y. Delete the negated half unless somebody actually claimed X — if a family member really did read it as a market call, then correcting that is real content and the construction is earned. Otherwise the negation is decoration, and the giveaway is that the reader was never in the position being corrected.

**It has genuinely spiked in exactly this audience's documents.** A count of large-company filings and shareholder letters found the construction in 49 documents in 2023, 100 in 2024, and 208 in 2025. Several of the named companies acknowledged AI assistance — **and Schwab said its flagged example was written entirely by a human.** Treat it as a density flag in corporate prose, never as evidence about a particular sentence. The form is an old cliché that models amplified, not one they invented.

---

### A6. Rule-of-three padding

Adjective, adjective, adjective. Clause, clause, and clause. Three parallel items where the third is the weakest and was chosen to fill the slot.

> …resilience, discipline, and long-term thinking
> …to protect capital, to compound it, and to pass it on

**Fix:** keep the items carrying information and drop the rest. Test the third item specifically: does it say something the first two did not? If it is there for cadence, it is padding, and the padding is what makes it sound machine-made.

**Do not ban triples.** Three genuinely distinct items are a list, and English has liked the shape for two thousand years. The tell is a *repeated* three-beat across a document, and a third item that is a synonym of the second.

---

### A7. Elegant variation

The same thing named four ways because the model is penalized for repeating itself. The users become *users*, then *customers*, then *our community*, then *end-users*, then *stakeholders*; the family becomes *the family*, then *the family enterprise*, then *our stakeholders*, then *the ownership group* — and the reader quietly loses track of whether these are the same people. A methods section does it to a cohort, and then the reader cannot tell whether two groups were compared or one was renamed.

**Fix:** pick one term and use it every time. Repetition of a noun is not a flaw in business writing; it is precision. This one is expensive to miss, because in a governance or investment document the varied terms may not actually be co-extensive, and the ambiguity is real.

**Caveat:** writers educated in some non-English traditions are taught to vary deliberately. If the voice sample does it too, it is theirs. Leave it.

---

### A8. Vague attribution

Opinions assigned to an unnamed authority, and the number of sources exaggerated.

**Words to watch:** *observers note · many experts argue · industry reports suggest · it is widely believed · several publications have highlighted · analysts point to · there is growing consensus*

**Fix:** name the source, or delete the claim, or make it the author's own opinion in the first person — which is usually what it was. "Many observers have noted that private credit spreads have compressed" is either something the author thinks, in which case say so, or something a named source said, in which case name them. Watch also for **exhaustive lists introduced as examples** — "such as" followed by every item there is.

---

### A9. False balance

Every point paired with a counterpoint. Every advantage matched to a challenge. Nothing at risk, nobody committed to anything.

> While challenges remain, we believe the portfolio is well positioned.

This is the most damaging tell in the set, and the least visible, because each individual sentence looks responsible. The document is doing the shape of judgement without the substance, and readers register it as evasion without being able to name it.

**Fix:** decide, and say so. What does the author actually think will happen, and what would change their mind? If they do not know, the honest sentence says that: "We don't know how this resolves, and here is what we're watching." Balance for its own sake reads as a letter with no author.

---

### A10. The challenges-and-prospects arc

A rigid closing formula: acknowledge difficulty, wave it away, end warm.

> Despite these headwinds, we remain confident that the portfolio is well positioned for the years ahead.

**Words to watch:** *despite these challenges · faces several challenges · well positioned · remains committed · looking ahead · in the years to come*

**Fix:** this is the shape of a paragraph with nothing in it. Delete it, or replace it with the two things it is standing in for — the specific risk, and what the author will do if it lands. A document that ends on a real contingency is stronger than one that ends on reassurance, and no reader is reassured by reassurance.

---

### A11. Hollow openers and closers

**Openers:** *In today's rapidly evolving landscape · As we look ahead to · In an environment characterized by · It goes without saying that · I wanted to take a moment to*

**Closers:** *In conclusion · Ultimately · At the end of the day · As always, we remain · Please don't hesitate to reach out*

**Fix:** delete. The real opening sentence is almost always the second one, and the real close is the sentence before the sign-off. Where an outreach line is genuinely wanted ("call me if you want to go through this"), keep it — the tell is the version that offers nothing and expects nothing.

---

### A12. The "worth noting" family

**Words to watch:** *It's worth noting that · It is important to note · Importantly · Notably · That said · It bears mentioning · One thing to keep in mind is · It should be emphasized that*

Frames that announce significance instead of delivering it. The older didactic form ("it's crucial to remember that…") was heavily trained out of models after 2024 and shows up mostly in older drafts, but the family survives.

**Fix:** delete the frame and keep what follows. If the following sentence cannot stand without being announced, it was not worth noting.

---

### A13. Promotional adjectives

Words that would apply to every firm in the industry, which means they describe none of them.

**Words to watch:** *robust · comprehensive · seamless · world-class · best-in-class · unparalleled · disciplined · rigorous · thoughtful · strategic · innovative · dynamic · bespoke · deeply rooted · unwavering · nestled · rich · vibrant*

**The test:** could a competitor use the identical sentence about themselves? If yes, the sentence describes nobody.

**Fix:** delete, or replace with the fact that earns it. "Our rigorous, user-centred process" → "We tested three layouts with nine people; two of them could not find the export button." "Our rigorous manager selection process" → "We met the team four times and turned down two funds this year." Newer output tends toward the *subtly* promotional rather than the superlative — less "the best," more "thoughtful" and "disciplined" — so this now reads as reasonable prose rather than obvious puffery and needs looking for. (Editing observation, not a measured finding.)

---

### A14. Genre glitch

A phrase from a different genre landing in an operational document — travel-brochure sensory language in a market note, marketing warmth in a legal memo, LinkedIn register in a condolence note.

Documented examples include an inflation story that described tomatoes as giving "tart bursts of flavor in salads and sandwiches," and a legal filing that described an Amtrak route as "famous for its scenic views." The model reaches for whatever register the topic is most associated with in training data, regardless of what the document is for.

**Fix:** delete the intrusion. Then look nearby — genre glitches cluster around whatever word triggered them.

**Workplace form:** a price rise or a capital call described as "an exciting opportunity"; an outage postmortem that thanks users for "joining us on this journey"; a layoff note written in launch-announcement register; a condolence note that praises the deceased's "impressive track record."

---

### A15. Knowledge-gap hedges

The model's uncertainty leaking into the author's voice.

**Words to watch:** *based on available information · while specific details are limited · not widely documented · from what is publicly disclosed · appears to · it is understood that*

**Fix:** these are absurd over a principal's signature — the principal is the source. Either they know (put it in) or they do not (ask). Where genuine uncertainty exists, an author states it as their own: "We haven't seen Q2 marks yet" rather than "specific figures are not widely available."

---

### A16. Invented concept labels

A compound noun that sounds analytical, is presented as established, and is never defined: *the liquidity paradox, the succession gap, the alignment premium, the governance dividend*.

**Fix:** define it in a clause, or delete it. If the author coined it deliberately and means it, keep it and make sure it is defined the first time it appears.

---

### A17. False ranges

"From X to Y" where the items are not endpoints of anything. *"From tax planning to family governance"* — these are two items on a list, not a spectrum, and the construction implies a completeness that does not exist.

**Fix:** make it a list, or name the actual endpoints.

---

### A18. Fractal summarizing

The document summarizes itself at every level: an opening that previews, sections that restate their own headings, a close that repeats the opening. A three-page letter says its four points four times.

**Fix:** keep one summary, where the reader needs it — usually first. Delete the restatements. A short document does not need a summary at all.

---

### A19. Em dashes — settling the folklore

**"Em dashes mean AI" is not supported**, and clients arrive believing it, so be ready to say why. Evidence cuts against it from two directions:

- **It is a vendor fingerprint at most.** A June-2026 paired corpus (510 passages) found the dash concentrated in Claude — roughly 5.4 per 1,000 words against 1.1 for the GPT models tested — with vendor identifiable from prose style alone at ROC-AUC 0.96. **A Claude tell, not an AI tell.** Caveats that matter: small corpus, a GPT set predating GPT-5, and an independent preprint whose author is associated with a humanizing service.
- **AI text is often punctuation-*poor*.** A cross-study survey reports AI using a *less* varied punctuation set than human writing — fewer dashes, question marks, parentheses, semicolons and colons.

So: **frequency and function against the author's own baseline, and nothing else.** A dash used as the default connector, or doing work a comma or colon wanted, is worth editing in anyone's draft. A dash count measured against folklore is worth nothing.

**Spacing is not evidence.** The claim that models favour a spaced ` — ` has no current-model measurement behind it; the comparative work counts dashes, not the spaces around them. Spacing is an author fingerprint: match the sample.

**When you have a sample and it contains no em dashes at all**, there is no spacing to match and the frequency baseline is one number: zero. Do not treat that as a mandate to strip the draft, and do not treat it as a bar on doing so either — 150 words may simply not have called for one. Judge each dash on function, as above: keep any a comma or a colon could not have done, convert the rest, and check the non-prose ones separately, because a dash in a subject line, a heading or a label is a separator rather than a stylistic choice. If that leaves none in the body, **say so in §4 as a sample-following move and not a rule** — *"your own writing uses none, so this followed your sample, not a principle"* — otherwise the author learns the folklore from you, which is the one outcome this entry exists to prevent. A sample too short to settle it is worth one question.

**Fix:** keep the ones doing real work; convert the rest to the punctuation the sentence wanted. **Never remove them all on the strength of the folklore** — "em dashes mean AI" is not a reason to touch a single one — and never remove them from an author whose sample uses them. OpenAI shipped em-dash instruction-following in GPT-5.1 (November 2025), so anyone can now simply ask ChatGPT to drop them — which means their absence proves nothing either.

---

### A20. Over-explanation

The document explains its own point rather than making it, and states the lesson the reader was about to draw.

Measured in fiction, where a corpus of 61,608 long stories found AI narratives explicitly explaining their themes 77% of the time against 52% for human ones, and turning dialogue into philosophical debate in 59% against 34%. **Fiction, so transfer it carefully.** In work writing it lands on the parts that most resemble narrative: an anecdotal opening, a founder or customer story, a reconstructed conversation, a quoted exchange — and the discussion section that restates its own result instead of interpreting it. Ordinary board prose is a weaker fit.

**Fix:** cut the sentence that explains. Trust the fact to carry its own weight — if it does not, the fact is the problem. Related: the pedagogical register generally, *let's break this down*, *think of it as*, and analogies that flatter nobody.

---

### A21. Uniform quotation handling

Every quotation arrives in the same shape, in the same position, doing the same job. Most often at the end of a paragraph, always introduced the same way, always the same length.

This is one of the strongest structural signals in the expert-detection literature: annotators flagged quotations in 33.8% of their explanations for paraphrased AI articles, and close reading found the quotes "always in the same format and style."

**Fix:** vary placement and length to match how the quotations actually function, and check the underlying material. In a memo, a case study or a research writeup the specific question is whether interview quotes, meeting notes, user-test comments and expert remarks have all been flattened into one evidence-then-summary-then-commentary template — because if they have, the differences between what those people actually said have been flattened with them.

---

### A22. Citations that look complete but do not hold

Bibliographic polish is negatively reassuring: a perfectly formatted reference is evidence about formatting, not about the source.

Two failure modes, both measured:

- **The source does not exist.** Across 17,443 model-generated citations, no model exceeded a **47.5% verified-existence rate**, and constraints like "published recently" made it worse while output stayed neatly format-compliant. This has reached the real record: an audit of 111 million references found non-existent citations rising sharply from mid-2024, and roughly **one in twenty** 2025 papers at two major venues carried at least two likely-hallucinated references *after peer review*.
- **The source exists but does not say it.** Retrieval-enabled models attach a real, named source to an analytical claim the source never made. This is the more dangerous one in a memo, because existence-checking passes.

**Fix:** this is beyond prose editing, so **flag rather than fix**. Any footnoted market statistic, sector multiple, or third-party claim goes in the Questions section for identity-level verification — does the document exist, and does it say this? Never smooth the sentence around a citation you have not checked; a well-edited sentence makes an unverified claim read better. (For a manuscript, a deal document or anything else carrying a reference list, that verification is its own job rather than an editing one — and handing back the list of references to check is often the single most valuable line in the Questions section.)

---

## §B — Bad writing that predates AI

These are craft problems, not model tells. Fix them, but **put them in their own section of the diagnosis** — an author who has been told their hedging is an "AI tell" learns the wrong lesson, and probably wrote it themselves in 1998.

**What models take out, not just what they put in.** Asked to review or improve a draft, ChatGPT and Grammarly both strip *in order to*, and both avoid slang, colloquialisms, contractions, and the passive voice. The useful consequence: **an author whose own writing has contractions has probably had them removed.** Putting them back is voice restoration, not the forced informality warned against in `over-correction.md` §2. Check the sample; if the contractions are the author's, restore them.

**But do not run this backwards.** Informality is no longer a reliable human signal. In the ACL expert study one annotator repeatedly misclassified a reasoning model's output *because* it used contractions, slang, *just* and *actually* — the paper's own verdict is that the annotator "relied too much on signs of informality." Restoring contractions is good editing; reading them as proof a human wrote something is not.

| Problem | Looks like | Fix |
|---|---|---|
| **Puffery** | "a leading provider of world-class solutions" | Delete, or replace with the fact. Predates AI by a century; AI just produces more of it. |
| **Hedge stacking** | "may potentially" · "could possibly" · "we would tend to think that it might" | One hedge, or none. Stacked hedges read as fear, not caution. |
| **Throat-clearing** | "I wanted to reach out to let you know that…" · "By way of background…" | Delete. Start at the content. |
| **Nominalization** | "made a determination" · "provided an explanation" · "conducted a review of" | Use the verb: decided, explained, reviewed. |
| **Actor-hiding passive** | "mistakes were made" · "it was decided to exit the position" | Name who. Passive is fine when the actor is genuinely unimportant; it is evasion when the actor is the author. **Note the direction: models actively avoid the passive, so heavy passive voice points toward a human writer, not away from one.** Fix it because it is evasive, and do not list it as an AI tell. |
| **House jargon** | "headwinds" · "right-sizing" · "utilize" · "optionality" · "circle back" | Plain word. Some of this is genuinely the author's register — check the sample before removing. |
| **Buried verb** | 45 words before anything happens | Move the verb forward. Split the sentence. |
| **Undefined acronym** | "the IC reviewed the GP's DPI" | Spell it out on first use, unless every reader is inside the firm. |

---

## §C — Formatting tells

The ones a reader notices before they read a word. Cheap to fix and disproportionately damaging, because they say "pasted."

- **C1. Markdown that escaped** — `**bold**`, `##`, or `- ` showing as literal characters in an email, a Word file, or a PDF. The strongest and most embarrassing tell in this section; it means nobody read the document after pasting it.
- **C2. Bold-first bullets** — `**Governance:** We reviewed…`. Standard chatbot list shape. In a letter it is a memo wearing a letter's clothes. In an actual memo it can be right — check the genre.
- **C3. Title Case Headings** — models capitalize every main word. Most house styles do not.
- **C4. Scattered boldface** for emphasis, several times a paragraph, often the same phrase every time.
- **C5. Emoji as structure** — bullets or headings decorated with emoji. Rarer now, still appears.
- **C6. Horizontal rules before every heading** — `---` above each section, a Markdown habit.
- **C7. A table for three facts** that reads better as a sentence.
- **C8. Skipped heading levels** — starting at H3 with no H2 above it.
- **C9. Mixed straight and curly quotes** in the same document. **Weak on its own** — Word and macOS both convert quotes automatically, and the Chicago style calls for curly. Only worth noting when mixed *inconsistently* alongside other §A findings.

**Deliberately not on this list:** hashtags, @-mentions, and the blank line between one-sentence paragraphs. Those are platform conventions rather than formatting tells, and stripping them is an edit to the document's format, not to its prose. They are ruled on in `genres.md`, "Social or public post".

---

## §D — Weak signals: do not chase these

Flagging these makes the rest of the diagnosis less credible, and several of them point the wrong way.

- **Perfect grammar.** Plenty of people write clean prose. This is not evidence of anything.
- **Formal or academic register.** The tell is *specific overused words*, not formality in general.
- **"Bland" or "robotic" feel.** Too subjective to act on, and model output actually skews warm and verbose rather than robotic.
- **A single transition word.** *Additionally, Furthermore, Moreover* at a sentence start is a mild older signal and an ordinary human habit. Density only.
- **Curly quotes or an em dash alone.** See §A19 and §C.
- **A detector score.** Detection tools beat chance but carry non-trivial error rates, are thrown off by paraphrasing and formatting changes, and degrade badly on models they were not trained against. A score is not a finding. See `limits.md`.
- **Length.** Long is not machine-written and short is not human.
- **The passive voice.** Points the other way; see §B.
- **Simple, plain, or unadorned language.** This one is actively dangerous. Detectors key on low text perplexity, so plain writing gets flagged *more* — in the Stanford study, simplifying native-speaker essays increased their misclassification as AI. Plain prose is a virtue that reads as a tell to a machine. Never treat it as one.

**And one that cuts both ways:** human writing is measurably absorbing LLM patterns — in academic prose, in journalism, and even in unscripted speech, where words ChatGPT overuses (*delve*, *comprehend*, *boast*, *swift*, *meticulous*) spiked in conversational podcasts and academic talks after its release. *The Economist*, running its own study in July 2026, reports that AI writing is becoming more similar to human writing with every model update, and hedges its own advice accordingly: look for bland, pretentious, Latinate prose — "at least for now." Some of §A will simply stop being tells. Judge whether a sentence is doing work, not whether it pattern-matches a list.
