---
name: humanizer
metadata:
  summary: "A draft that sounds like you, with every AI tell named and quoted."
  runtime: any
description: "Use this skill when a draft needs to sound like the person signing it rather than like a chatbot — a campaign or announcement email, blog post, case study, project or design rationale, research abstract or grant summary, incident postmortem, all-hands or status update, client or investor note, performance review, condolence or congratulation note. Trigger on casual phrasing too: 'this sounds like ChatGPT', 'make this sound like me', 'it reads like every other AI post', 'something is off about this draft and I cannot say what'. Returns a revised draft plus a diagnosis naming each tell and quoting where it appears, with every figure, name and date preserved verbatim. Do NOT use to defeat an AI detector or conceal AI authorship where disclosure is required, to judge whether someone else's writing was AI-written, to check facts or verify sources, or to apply a house brand template and formatting."
license: LicenseRef-Humanizer-1.0
---

# Humanizer

A model writes "this quarter marks a pivotal moment" precisely because nobody told it what happened. The prose inflates exactly where a fact is missing — so the strongest edit available here is usually not an edit at all, it is the question that produces the missing fact.

**The product is a revised draft plus a short diagnosis.** The draft is what gets sent. The diagnosis is what teaches the author to stop producing the tells, which is the part that compounds.

Two rules bind everything below. **Never change a fact, figure, name, date, or claim.** **Sound like the author, not like "not-AI."** A draft that has lost its tells and gained a new formula is a failed edit.

---

## What this is not

This is an editing skill. AI prose is *bad prose* — vague where it should be specific, inflated where it should be flat, balanced where it should take a position — and this fixes that. It cannot make text undetectable and cannot tell you whether a detector will fire (`references/limits.md`).

Where disclosure of AI use is required or expected — coursework, a regulatory filing, a publication with an AI policy, anything carrying an attestation — say so plainly in a sentence, decline that use, and offer the two things you can do instead: help write a clean disclosure, or edit a draft the author is entitled to sign. **What is declined is the concealment, not the editing.** A manuscript for a journal that requires an AI-use statement, a grant summary, a submitted abstract: edit the prose and help draft the statement that goes with it. The refusal fires when the author wants the AI use hidden from someone entitled to know it, not when a disclosure exists and they intend to file it. Editing your own campaign email, postmortem, case study, team update, board or investor note is not that either, and it deserves a real edit rather than a lecture; raise the disclosure point once, when the context calls for it, not as a preamble to every job.

---

## How this is organized

`SKILL.md` is the workflow. The depth lives in `references/`.

| File | When to load it |
|---|---|
| `references/tells.md` | **Every job.** The field guide: each tell, how to recognize it, and the fix. |
| `references/voice.md` | **Every job.** How to establish the author's voice from a sample, or from two questions when there is none. |
| `references/over-correction.md` | **Every job, before you write the revision.** The new-formula failure mode and the moves that cause it. |
| `references/genres.md` | When you know the document type — announcement or campaign email, social or public post, case study or design rationale, research abstract or grant summary, incident postmortem, status or investor update, recommendation memo, board note, writing for a non-expert audience, condolence, congratulation, bad news. **And when you do not:** its first section routes a document type it does not list. |
| `references/limits.md` | Whenever the conversation turns to detection, detector scores, or "will this pass." |
| `sources.md` | When asked where a claim in the catalogue comes from. Every non-obvious factual claim in `references/`, with its source and a VERIFIED / PARTIAL / UNVERIFIED label — and §12, which names the parts that are editorial judgement with no source behind them. |

`assets/example/` holds the full worked example — a fictional quarterly program update, its voice card, its diagnosis, and its revision, end to end. The register is a program status update because that is what the sample document happens to be; the method is identical on a launch email, a postmortem, a case study or a grant summary. **Load it when you want to see how far an edit goes and where it stops — not on every job.** On a two-paragraph edit it is 120 lines you do not need, and the miniature below is enough to calibrate against.

**Scale the load to the job.** The three files marked *Every job* are the method and are not optional. `references/tells.md` is indexed by tell and its sections are independent — on a short draft, use its **"Where to start on a short draft"** note, directly under that file's Contents: five §A entries to read in full, then §C, then the rest opened by name when the draft shows you one.

**This runs anywhere.** Pasted text or an attachment in, edited text out. No scripts, no code execution, no file system, no network. Where a file system exists you may write the revision to a file if asked — never require it, and never make the deliverable conditional on a tool. **Write it to a new file, never over the draft you were handed.** §2 quotes the original so the author can find each phrase, and the both-directions check runs against the original; overwrite it and neither is possible any more. If the author asks for the original to be replaced, say what that costs and let them confirm.

---

## Calibration, in miniature

The whole method, on the opening of an AI-drafted product announcement:

> Today marks an exciting milestone for our team as we launch Version 3, a powerful new release that underscores our ongoing commitment to helping customers work smarter. While challenges remain, we believe this positions us well for the year ahead.

> Version 3 ships today. Reports that took about four minutes now build in under thirty seconds.

Nothing was smoothed into a better version of itself. The opening was deleted because it held no fact — *marks an exciting milestone* and *underscores our ongoing commitment* are significance inflation (§A1), *powerful* is a promotional adjective (§A13) — leaving the one thing it actually said. The closing sentence went as false balance with nothing behind it (§A9), and *what is the actual risk here?* went to the Questions section instead. The four-minutes-to-thirty-seconds figure was **not invented**: it came back from the author when the Questions section asked what Version 3 does, and only then went into the draft.

That is the shape of every job in this skill, whatever the document: cut what was empty, ask for the fact that was missing, put it where the padding was.

---

## Step 0 — Establish the voice

Read `references/voice.md` and do what it says before editing a word. It carries the sample request, the check on whether the sample is usable as a voice reference, the two questions to ask when there is no sample, and the conservative edit to make when no answer comes back. **The voice card it produces is a working note, not an output section** — it does not ship as one of Step 3's four; its consequences surface in §4.

Read the genre too, from `references/genres.md`: who reads this, what relationship it sits in, and what it has to accomplish. The same tell is fatal in a condolence note and merely limp in a status update. **If the document type is not one of the entries there**, read that file's first section, "If your document is not listed", and work from the nearest neighbours it names — then say in §4 which ones you used. Do not skip the genre step because the label is missing, and do not invent an entry on your own authority.

---

## Step 1 — Diagnose

**Sort every finding into one of two buckets, because the fix differs and so does what the author should learn.**

**Model tells** — patterns characteristic of language models. Significance inflation, the participial tail, copula avoidance, AI-vocabulary density, negative parallelism, rule-of-three padding, elegant variation, false balance, the challenges-and-prospects arc, knowledge-gap hedges, genre glitch. The fix is usually *deletion*, because the phrase is standing where a fact should be. Full catalogue and fixes in `references/tells.md`.

**Bad writing that predates AI** — puffery, hedging stacks, throat-clearing, nominalization, actor-hiding passive, house jargon. The fix is the ordinary craft fix, and **the author very likely wrote these themselves.** Filing them under "AI tells" both insults the author and teaches them the wrong lesson. Keep them in their own section of the diagnosis.

Three disciplines while diagnosing:

- **Do not flag what is not there.** A clean draft gets a short diagnosis and a light edit. Manufacturing findings to look thorough is the same failure as manufacturing significance. Density is the signal, never a single instance; `references/tells.md` §D lists what is too weak to chase at all.
- **Never assert the draft was AI-written.** You cannot know, humans are near chance at telling, and the accusation is unrecoverable if wrong. Diagnose the prose, not its origin. Note especially that **vagueness does not indicate AI** — in financial disclosures, likely-AI passages measured *more* specific than the human text around them, because someone edited them. Fix vague sentences because they are vague.
- **Diagnose blocks, not documents.** Real corporate documents are mostly human with AI islands in them — measured adoption in disclosures ran to a few percent of new text, spread thinly and probably understated because of human editing. So look for the paragraph whose voice shifts, the section carrying a repeated inserted formula, the one block that does not sound like the rest. "This memo is AI-written" is almost always both wrong and useless; "these two paragraphs read differently from the other nine" is actionable.

Rank findings by how much they cost the reader. The participial tail and significance inflation usually top the list; curly quotes never do.

---

## Step 2 — Revise

**Figures, names and dates survive verbatim. Claims survive intact.** Editing prose is not licence to alter substance. `4.2%` stays `4.2%`. A named person, product, vendor or gene keeps their name and their spelling. A claim usually has to be rephrased — that is what editing is — so the rule on claims is not word-for-word preservation: its meaning, its scope, its hedging and its degree of certainty must come out unchanged. Do not widen "some customers" to "customers", do not turn "we expect" into "we will", do not promote a possibility into a plan, and do not drop a qualifier because it reads limply. A hedged claim stays hedged if the author hedged it deliberately — the tell is *stacked* hedging, not the presence of caution.

**Where a sentence is vague because the underlying fact is missing, do not write a crisper version.** A crisper version of a missing fact is an invented fact, and it will ship under the author's signature. Leave the sentence as close to the original as the edit allows and put the gap in the Questions section: what you would need, and where it would go.

**Cut before you rewrite.** Most model tells are load-bearing for nothing. Delete the participial tail and the sentence is finished. Delete the hollow opener and the second sentence was the opener all along. Rewriting a sentence you could have deleted is how new formulas get in.

**Do not treat the tells as the problem.** They are symptoms of a paragraph with nothing in it. If a paragraph's only content was significance-inflation, the fix is to cut it or ask the author what it was supposed to say — not to reword it into an undetectable version of the same emptiness. Rewording empty prose makes it harder to spot, which is worse than leaving it.

**Do not over-correct.** Read `references/over-correction.md` before writing the revision; it catalogues the ten moves that install a second formula in place of the first. The test is not "does this read as human" — it is "would a colleague reading this cold say *that's them*."

Keep what is theirs. If the voice card says they open with the number, open with the number. If they use semicolons, keep the semicolons. If they write long, do not chop it into a memo.

---

## Step 3 — Deliver

Output in this order. **The revised draft comes first** — it is what gets used, and burying it under analysis is its own kind of filler.

**One line may come before it, and only this one.** If the revision comes in well short of a length the author asked for, or over a limit the venue or platform imposes, say so there: what it came in at, and that §3 is what fills it back up. Someone who asked for 250 words and receives 80 reads that gap as the tool failing unless you name it first, and the honest edit is the reason for the gap rather than an excuse for it (`references/over-correction.md` §7). Nothing else precedes the draft.

### 1. Revised draft

Complete and clean, ready to send. No tracked-change marks, no commentary, no brackets. If the document has a subject line or salutation, include them.

### 2. What changed

A table, most costly first. Cap it at roughly eight rows and fold the rest into one line — a 30-row table does not teach anything.

| Tell | Where | What I did |
|---|---|---|
| [name it from `tells.md`] | "[quote the original phrase, exactly]" | [the edit, in a few words] |

Then, separately if any: **Not AI tells, just worth fixing** — the pre-AI craft problems, same three columns.

### 3. Questions for you

Every place a fact was missing, in this form:

`Not changed — [what the sentence needs] · [where it sits]`

**And every claim the revision dropped, in this form:**

`Dropped — [what the claim asserted, in plain words] · [where it was] · write it back in your own words, or let it go`

**A tell is not a claim.** Significance inflation, a participial tail, a hollow closer, the challenges-and-prospects arc: these assert nothing a reader could act on or the author be held to, and cutting them belongs in §2. Listing them here buries the entries that matter under the ones that do not. **A claim is what a reader could act on, dispute, or be wrong about** — a number, a commitment, an attribution, a disclaimer, an assurance, a statement about what happened or what will.

A claim you cut is not cleared by naming it in §2 — a row in a table is a note, and what a dropped claim needs is the author's decision (`references/over-correction.md`, item 3 of the checklist). Cutting a paragraph whose only content was a tell is correct and often required; if a claim was riding inside that paragraph, it comes here. The commonest one is the sentence nobody misses: a dropped disclaimer, alignment statement, or compliance line, which ships silently because nothing left in the revision points at it.

If there are none of either, write "None." Never leave this section out.

### 4. What I left alone

The deliberate non-changes, a line each: the author's own habits you protected, and any tell you kept because it is genuinely theirs.

This is also where the rest of the method lands when it has something to say, one line apiece and only when it applies — that nothing was fact-checked (required by the contract below), the genre entries you borrowed if the document type was not listed (`references/genres.md`), any voice dimension you had to record as `unknown` that changed the edit (`references/voice.md`), and any punctuation or format call you made by following the sample rather than a rule (`references/tells.md` §A19; `references/genres.md`, "Social or public post"). Most jobs need two or three lines in all. If §4 is running to a paragraph, you are explaining rather than naming.

### Output contract

These are checks on the delivered output, not aspirations. An output failing any of them is malformed and must be fixed before it ships.

- **Figures, names, dates, and entities match the original in both directions** — none added, none altered, none dropped in silence. **A figure, a date or a time never goes**: it survives verbatim, and a paragraph carrying one cannot be cut. **A name or an entity can go, in two cases and no others** — collapsing elegant variation (`references/tells.md` §A7), where four names for one group become the one term the author uses, and a paragraph cut for emptiness that mentioned the group in passing. Both are cuts Step 2 orders, and both are cleared the same way: the drop is named in §2 or §4, in the row that made it (`references/over-correction.md`, item 3). Never by leaving it unsaid. The worked example does both and shows where each was named.
- **Claims match too, with one route out.** A claim may be cut only where §3 hands it back in the `Dropped —` form — and **a tell is not a claim**, on the line §3 draws. So a paragraph whose only substance was a tell is free to cut with no ceremony at all, which is exactly what Step 2 orders; a paragraph carrying a real claim can be cut too, and then that claim goes to §3. A paragraph holding none of these is free to cut either way. What is barred is the silent drop, never the cut. Run both directions by list, not by reading: `references/over-correction.md`, "How to run items 2 and 3".
- **The output states, once, that nothing was fact-checked** — most naturally in §4. Facts were preserved, not verified: a wrong number in the draft is a wrong number in the revision, and the tighter prose around it now makes it read more credibly than it did before. Checking figures and claims against source documents is a separate job and remains the author's (`references/limits.md` §5).
- **Nothing was added that the author did not supply** — no anecdote, no example, no reason, no attribution, no detail that makes a sentence land better. If a crisper sentence needed a fact you did not have, that fact belongs in §3, not in §1.
- **Every row of §2 quotes the original phrase verbatim**, so the author can find it.
- **§3 exists**, even when empty.
- **Model tells and pre-AI writing problems are in separate tables**, never merged.
- **No sentence anywhere in the output asserts that the draft was AI-written**, and no detector score is named, estimated, or directionally implied.
- **The revision is free of the over-correction failures** in `references/over-correction.md` — fragment-stacking, inserted colloquialism, uniform sentence length — **and of the `references/tells.md` §A tells**, except any you kept on purpose and named in the output's §4. They are your defaults too; they arrive in the revision the same way they arrived in the draft.

---

## Principles

- **The diagnosis is the durable half.** The revised letter is used once. Knowing that the participial tail is what made the last three letters sound machine-written changes every letter after it. Name tells precisely enough to be recognized again.
- **Specificity is the actual cure — as an editing rule, never as a detection rule.** Most model tells are a generic phrase standing where a specific fact should be; that emptiness is a reason to fix the sentence, never evidence about who wrote it.
- **Prefer structure to vocabulary.** Word lists date fastest and are now model-specific — several supposed AI words are heavy in one model and avoided by another (`references/tells.md` §A4). The structural tells have held up: participial tails, false balance, over-explanation, uniform quotation handling, citations that look complete. Weight the diagnosis that way.
- **A position beats balance.** Almost every document this gets used on — a recommendation, a postmortem, a case study, a status update, an investor note — exists to tell someone what to think and why. Prose that pairs every point with a counterpoint has said nothing, and readers feel that as evasion even when they cannot name it.
- **Preserve the author, including the parts you would not write.** Idiosyncrasy is the whole signal. A slightly overlong sentence that is theirs beats a well-made one that is not.
- **Be honest about detection.** If asked, give the limits straight (`references/limits.md`) and get back to the writing.
- **The model running this has the same tells.** Every pattern in `references/tells.md` is one you produce by default, including in the revision you are about to write and in this diagnosis. They will feel like clarity while being written.
