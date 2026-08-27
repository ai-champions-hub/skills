# Worked example — a quarterly program update

**Everything here is fictional.** R. Osei-Lowe, the Onboarding Redesign program, the vendor, and every figure are invented for teaching. Do not treat any number as real.

This is the calibration for the whole skill: what Step 0 produces, what a diagnosis looks like, how far the revision goes, and — at the end — the checks that were run on the revision before it shipped.

**The register is a program status update because that is what the sample document happens to be. Nothing about the method is.** Read the voice card, the diagnosis table and the Questions section as the template — the same three artefacts come out of a launch email, an incident postmortem, a design case study or a grant summary, with different genre advice from `references/genres.md`. `SKILL.md` carries a short cross-register version under "Calibration, in miniature".

The "before" draft lives on its own in [`before.md`](before.md).

---

## Step 0 — the voice

The author supplied a sample: an email to the same audience, sent December 2023, typed straight into Outlook.

> Dear all,
>
> We finished the year at 71% onboarding completion, up six points. Most of that came from the two self-serve markets; enterprise was flat. I want to flag one thing before you read the dashboard: we have cut the Meridian integration from the roadmap. The vendor missed two delivery dates and we no longer believe the 2025 schedule. We are not replacing them yet. I will explain why at the March review.
>
> On cost, we renegotiated two of the tooling contracts this year and took about 40,000 dollars a year off the run rate. That is worth more over five years than most of what we do with headcount. Nothing else changed in the plan.
>
> Regards,
> R.

**Sample checked against `tells.md` first** — clean. No significance inflation, no participial tails, no promotional adjectives, no hedge stacking. Safe to calibrate against. (It was also typed straight into an email client rather than drafted anywhere else, which is the next best provenance signal after a pre-2023 date.)

**Voice card.** Short declarative sentences, mostly 6–20 words, with the occasional longer one carrying a judgement. "We" for the team and "I" for a personal commitment, used deliberately. No contractions, no exclamation marks, no adjectives of praise. Leads with the number and explains after. Uses semicolons; uses no em dashes. Continuous prose — no headings, no bullets. **Signature move: flags the uncomfortable item early and explicitly** ("I want to flag one thing before you read the dashboard"), states the decision, and defers the reasoning to a named meeting. Opens "Dear all", signs "Regards, R." Never says *committed*, *well positioned*, or *excited*.

---

## The deliverable

### 1. Revised draft

**Subject: Q2 2027 Update — Onboarding Redesign**

Dear all,

Onboarding completion reached 74% in the second quarter. The guided setup flow was the primary contributor, completing at 81%; the imported-data path was a modest drag.

I want to flag one thing before you read the dashboard: we have ended our relationship with one of our long-standing vendors.

We also moved three engineers onto reliability work, and rolled the new flow out to 42% of new accounts during the quarter. First-week support tickets have risen.

Call me if you have questions.

Regards,

R. Osei-Lowe
Program Lead, Onboarding Redesign

---

### 2. What changed

| Tell | Where | What I did |
|---|---|---|
| Significance inflation (§A1) | "this quarter marks a pivotal moment in the evolution of the steering group's onboarding program" | Cut. Nothing in the update says what was pivotal. The first real sentence was the completion number. |
| Challenges-and-prospects arc (§A10) + false balance (§A9) | "Despite these headwinds, the program remains well positioned for the quarters ahead. While challenges remain, we believe…" | Cut the whole closing section. **No headwinds are named anywhere in the update** — the paragraph refers back to something that was never said. Its only remaining content was reassurance. |
| Participial tails (§A2) | "completing at 81%, underscoring the value of a differentiated experience" · "it is a reset, reflecting our conviction that the current environment rewards…" | Cut at the comma in both. Neither tail added a fact. |
| Negative parallelism (§A5) | "This is not merely a delay — it is a reset" | Cut. Nobody had called it a delay, so there was nothing to correct. |
| Vague attribution (§A8) | "many observers have highlighted the rise in first-week support tickets" | Made it your own statement: "First-week support tickets have risen." **See question 3 — confirm you want to own this.** |
| Promotional adjectives (§A13) | "unwavering" · "disciplined" · "differentiated" · "thoughtful" · "robust" · "high-quality" · "comprehensive" · "best-in-class" · "rigorous" | Deleted. Every one would fit any program update at any company, which means none of them described yours. "a robust pipeline of high-quality customers" went with them: strip the adjectives and the phrase says only that the flow reaches customers, which "rolled the new flow out to 42% of new accounts" already says. |
| Genre glitch (§A14) | "an exciting opportunity to reach" — describing a staged rollout | Cut. A rollout is a step in a plan, not an opportunity, and your own writing never uses that register. |
| Elegant variation (§A7) | "the steering group" → "The Onboarding Council" → "our stakeholders" → "the sponsor group" | Four names for the same people in one update left it genuinely unclear whether "our stakeholders" included the readers. None of the four is in the revision: the salutation follows your sample to "Dear all", and the sentence carrying the other three — "The Onboarding Council remains well served by a comprehensive roster of best-in-class partners, and our stakeholders should take comfort that the sponsor group's interests remain firmly aligned" — was cut whole. **That cut removed a claim, not only names:** strip the adjectives and what is left asserts that the sponsor group's interests are aligned, with nothing behind it. That claim is handed back as a decision in §3, because naming it here does not clear it. |
| Nine more of the same kind | throughout | Copula avoidance (§A3): "served as the primary contributor" → "was the primary contributor", "represented a modest drag" → "was a modest drag". Rule-of-three padding (§A6): "patience, discipline, and optionality". Hollow opener and closer (§A11): "As we look ahead to the second half of the year", "please don't hesitate to reach out". The "worth noting" frame (§A12). Knowledge-gap hedge (§A15): "Based on the information currently available". AI vocabulary (§A4): "navigating this dynamic landscape". Formatting (§C3): four bold Title Case headings, one of which capitalises the conjunction — "Positioning And Outlook". All removed; ask if you want any of them itemised. |

**Not AI tells, just worth fixing**

| Problem | Where | What I did |
|---|---|---|
| Nominalization (§B) | "have made a determination to discontinue the relationship" | "have ended our relationship". |
| Hedge stacking + wordy construction (§B) | "in light of the fact that we felt it may potentially be prudent to reduce risk" | Cut. The phrase "in light of the fact that" is six words doing the work of *because*, and the clause it introduces restates the decision instead of explaining it — reducing risk *is* what moving engineers onto reliability work means. See question 2. |

### 3. Questions for you

`Not changed — the update gives no reason for ending the vendor relationship. Your December 2023 note handled exactly this shape: the decision, one sentence of why, and the detail deferred to a named meeting. This update has the decision alone, and the group will read the silence. What happened, and is there a review to point them at? · Paragraph 3`

`Not changed — the update's reason for the reliability shift is "we felt it may potentially be prudent to reduce risk", which restates the decision, and "conviction that the current environment rewards patience, discipline, and optionality", which adds nothing. What actually made you move the three engineers? One sentence would carry that whole paragraph. · Paragraph 4`

`Not changed — "many observers have highlighted the rise in first-week support tickets" had no source. I rewrote it as your own statement. If it came from a specific support report or a named team, name that instead; if you are not comfortable asserting it, cut the sentence. · Paragraph 4`

`Not changed — the original says "The imported-data path represented a modest drag on results" with no figure, while every other line in the update carries one. I kept it as "a modest drag" rather than inventing a number. The group will notice the one line without one. · Paragraph 2`

`Dropped — the update asserted that the sponsor group's interests remain firmly aligned. Nothing anywhere in it supports that, and the sentence carrying the claim was cut whole for elegant variation (§A7). · Vendor section, second sentence · write it back in your own words, picking one term for the group when you do, or let it go`

### 4. What I left alone

Every figure, verbatim: 74%, 81%, three engineers, 42%, and "modest" as your qualifier on the imported-data path. The subject line, unchanged. The semicolon in the completion line, because your sample uses semicolons.

**Nothing here was fact-checked.** Those figures were preserved, not verified — if 74%, 81% or 42% is wrong in the original it is wrong in the revision, and the tighter prose around it now makes it read more credibly than it did before. Check them against the dashboard before this goes out.

**Two things worth confirming:**

- **The flag sentence is yours, verbatim.** "I want to flag one thing before you read the dashboard" is lifted from your December 2023 note, because it is your standing move for bad news and it belongs at the top of this update rather than in the fourth section. If it reads as repetitive to anyone who remembers the original, change the wording — the placement is the part that matters.
- **The four bold Title Case headings are gone**, because your sample is continuous prose and this update is now four short paragraphs, below the length where headings help. If the group expects the standing sections from previous quarters, say so and I will put them back.

Also removed, and worth naming so it does not look like a rule: **the four em dashes in the body.** Your own writing uses none, so this followed the sample, not a principle. The subject line keeps its dash — that is a label separator, not prose.

---

## Why the revision is better, specifically

Not "it flows better." Four things a reader can point at:

1. **The update now says what happened.** The "before" buries a vendor termination in the fourth section, behind a knowledge-gap hedge and a nominalization, then reassures the reader about it in the same paragraph. The revision puts it second, in a sentence with a subject and a verb, using the author's own established move for delivering bad news.
2. **Nothing is asserted that nobody claimed.** "Not merely a delay — it is a reset" corrects a reading no stakeholder had. Removing it costs no information.
3. **The empty closing section is gone rather than reworded.** "Despite these headwinds" pointed at headwinds appearing nowhere in the update. Rewording that paragraph would have made a hollow paragraph less conspicuous; deleting it is the honest edit (`over-correction.md`, "The deeper point").
4. **The four things the update could not say are now questions instead of inventions.** Every one is a fact the author has and the draft did not. Filling them in would have produced a better-sounding update containing invented reasons — the exact failure this skill exists to prevent.

**On length.** The revision is roughly a quarter of the original. That is not a target and not an achievement — it is what was left after cutting paragraphs whose only content was a tell. Answer questions 1 and 2 and the update gets longer *and* worth reading, which is the actual goal. Cutting to a word count is its own failure mode (`over-correction.md` §7).

---

## The check on the revision, before it shipped

Run against `over-correction.md`, "What the delivered revision must be true of". The deletions row below is also `SKILL.md`'s output-contract clause that figures, names and claims match in both directions; the rest of that contract is visible in the deliverable above — every §2 row quotes the original phrase verbatim, §3 exists, the model tells sit in a table separate from the pre-AI problems, §4 carries the not-fact-checked line, and no line anywhere asserts the draft was AI-written.

| Check | Result |
|---|---|
| **Rhythm** — varied, or a metronome? | Sentence lengths, in order: 8 / 18 / 22 / 22 / 5 / 6 words. Paragraphs of 2, 1, 2, 1 sentences. Lumpy, matching the sample's own 6-to-22-word range. Pass. |
| **Insertions** — any fact not in the original? | None. Checked one by one: 74%, 81%, three engineers, reliability work, 42% of new accounts, "modest", "long-standing", second quarter. No review was invented, no reason supplied, no vendor named, no figure added for the imported-data path. Pass. |
| **Deletions** — anything in the original absent from the revision? | The same list, run backwards against the "before". Every figure and date survives, and the vendor keeps its description ("one of our long-standing vendors"). Two things do not survive: the four names for the reader group — three of them in the vendor section's second sentence, one in the salutation — and the claim inside that sentence that "the sponsor group's interests remain firmly aligned". §2's elegant-variation row names the sentence, the three names inside it and the salutation change, and §3 carries the claim as a `Dropped —` decision — which is the two-case route `SKILL.md`'s output contract allows for a name or an entity, a collapsed elegant variation and a paragraph cut for emptiness, each cleared by being named rather than restored. Pass, and on the claim it is that handback that earns it: naming a dropped claim in a table is not enough on its own, and an unnamed cut of any kind fails this row however well the revision reads. |
| **Habits** — voice card preserved? | Semicolon kept, no contractions, no exclamation marks, "we" for the team and "I" for the flag, leads with the number, continuous prose, signs "Regards". Salutation moved from "Dear Members of the Onboarding Steering Group" to the sample's "Dear all", and the sign-off from "Warm regards" to "Regards" — both sourced from the sample, both flagged above. Pass. |
| **New formula** — fragments, colloquialisms, performed hesitation? | No fragments; the shortest sentence, "First-week support tickets have risen," is a complete clause. "Call me if you have questions" is a plain rendering of the draft's "please don't hesitate to reach out," not an inserted colloquialism. No staged candor, no "Look," no "Here's the thing." Pass. |
| **Emptiness** — any paragraph surviving on a tell alone? | The two that qualified — the opening and the closing section — were deleted, not smoothed. Pass. |

**The one to argue with:** rewriting "many observers have highlighted the rise in first-week support tickets" as the author's own assertion converts an attributed claim into an unattributed one. That is a substantive move, not a stylistic one, which is why it appears in *both* the change table and the questions. The alternative — deleting the sentence outright — is defensible and arguably safer. It stayed because the underlying observation is almost certainly the author's and the "observers" were doing no work. A reviewer should second-guess it, and the author gets the final call.
