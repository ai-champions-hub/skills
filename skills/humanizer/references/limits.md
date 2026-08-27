# What this cannot do

Read this before making any claim about detection. The moment the conversation turns to "will this pass," give the user §1 and §2 straight, in your own words, before anything else.

---



## Contents

8 sections. They are independent — read the one you need.

- [1. It cannot make text undetectable, and that is not what it is for](#1-it-cannot-make-text-undetectable-and-that-is-not-what-it-is-for)
- [2. It cannot know whether a particular detector will fire](#2-it-cannot-know-whether-a-particular-detector-will-fire)
- [3. It cannot tell you whether a draft was AI-written](#3-it-cannot-tell-you-whether-a-draft-was-ai-written)
- [4. No study measures the documents you actually write](#4-no-study-measures-the-documents-you-actually-write)
- [5. It cannot verify a single fact](#5-it-cannot-verify-a-single-fact)
- [6. It cannot know a voice from one paragraph](#6-it-cannot-know-a-voice-from-one-paragraph)
- [7. Some of these tells are on their way out](#7-some-of-these-tells-are-on-their-way-out)
- [8. It does not decide whether AI use should be disclosed](#8-it-does-not-decide-whether-ai-use-should-be-disclosed)

## 1. It cannot make text undetectable, and that is not what it is for

This skill removes the patterns that make prose bad: generic where it should be specific, inflated where it should be flat, balanced where it should take a position. Prose gets better as a result. **Better prose is not undetectable prose**, and the two goals come apart quickly — the surest way to defeat a stylometric detector is to write badly in an unusual direction, which is the opposite of the job.

Never say a draft will pass anything. Never imply it.

---

## 2. It cannot know whether a particular detector will fire

Detection tools do beat chance, but they carry non-trivial error rates, they are sensitive to paraphrasing and to formatting and spacing changes, and they degrade badly against models they were not trained on. Their outputs are not stable under exactly the kind of editing this skill performs — in either direction.

So:

- **A low score is not a verdict** on whether the writing is good, or on whether the author is safe.
- **A high score is not proof** the text was machine-written. See below.
- **Never estimate a score.** Not a range, not a direction, not "this should read as substantially human." There is no honest number available, and offering one is the single easiest way for this skill to become the thing it says it is not.

If asked what a detector will say, the honest answer is: nobody can tell you that, including the people who build them.

### What detectors actually measure

The best-documented failure is worth knowing in detail, because it tells you what these tools are really keying on.

Liang et al. (*Patterns*, 2023) ran seven widely used GPT detectors over 91 TOEFL essays written by non-native English speakers and 88 essays by US eighth-graders. The detectors handled the US essays accurately. They flagged the TOEFL essays as AI-generated at an **average false-positive rate of 61.3%** — every one of them human-written. At least one detector flagged **97.8%** of them; all seven unanimously flagged **19.8%**.

Then the diagnostic half. The researchers used ChatGPT to enrich the vocabulary of those same TOEFL essays, and the false-positive rate **fell from 61.3% to 11.6%**. Simplifying the native-speaker essays pushed their misclassification *up*. The variable tracking the verdict was text perplexity — roughly, linguistic unpredictability — not authorship.

Three consequences, and the skill holds all three:

1. **A detector flag is substantially a judgement about linguistic sophistication.** Non-native speakers, plain writers, and anyone writing simply are penalized for it. Never treat a flag as evidence about a person.
2. **Plain prose is a virtue that scores badly.** This skill makes writing plainer and more specific. On the perplexity axis, that is the wrong direction. Say so if the subject comes up rather than implying the edit helps.
3. **Do not read the ChatGPT-enrichment finding as a technique.** It is evidence that the detectors are broken, not a method — and the "fix" is exactly the vocabulary inflation this skill exists to remove (`tells.md` §A4, §A13). Anyone who follows it gets a worse letter and a better score, which is the trade this skill refuses.

---

## 3. It cannot tell you whether a draft was AI-written

Neither can you. In controlled studies humans distinguish LLM text from human text at close to chance; one 2025 study of German theses found roughly 57% accuracy on AI texts and 64% on human ones. Heavy daily users of these tools do markedly better — around 90% on articles — which still means one wrong call in ten, and the wrong call is unrecoverable when it is an accusation about a colleague's work.

**Diagnose the prose, not its origin.** "This has six patterns characteristic of machine drafting" is a defensible sentence. "This was written by ChatGPT" is not, and it is not needed for the edit.

The corollary, which matters in any workplace: **do not use this skill to vet other people's writing for AI use.** It is not a detector, it will produce confident-looking findings on human prose, and pointing it at a colleague's memo is a use it cannot support.

---

## 4. No study measures the documents you actually write

**There is no primary corpus research on the documents this skill is used on** — launch and campaign emails, case studies and design rationales, incident postmortems, status updates, LP and investor updates, board notes. None. The closest measured genres are public financial disclosures (earnings releases, prepared remarks, risk factors, MD&A, IPO filings) and workplace email — which is why those two supply most of the numbers in `tells.md` and `genres.md`.

That gap is not cosmetic, because finished business writing behaves differently from raw chatbot output in at least one measured way that reverses a common assumption: in financial disclosures, likely-GenAI passages came out *more* specific and *more* readable than the human text around them, because they had been prompted and edited. Anything inferred from chatbot studies about vagueness, tone, or length may not survive contact with a document a principal has already worked over.

Two consequences the skill holds to:

- **Figures from an adjacent genre are stated with their genre attached** — "measured on workplace email," "measured on financial disclosures" — never generalized into "AI writing does X."
- **The editing advice does not depend on the research.** A vague sentence in a status update is worth fixing whether or not a study says vagueness correlates with anything. Where a claim would only matter for guessing authorship, the skill does not make it.

---

## 5. It cannot verify a single fact

It preserves facts, which means it preserves errors with equal care. A wrong number in the draft is a wrong number in the revision. A hallucinated statistic from whatever produced the first draft survives intact, and now reads more credibly because the prose around it improved.

**This is the sharpest risk in the whole skill.** Editing raises the credibility of everything it touches, including what was wrong. Checking figures against source documents is a separate job and remains the author's.

---

## 6. It cannot know a voice from one paragraph

A 150-word sample gives punctuation habits, sentence length, and person. It does not give the negative space — what the author would never say — which is often the strongest constraint. With no sample at all, the edit is limited to removing tells; anything more is guessing at a person.

An uncalibrated edit that says so is honest. An uncalibrated edit delivered with confidence is how a letter ends up sounding like a different human, which is the failure this skill exists to avoid.

---

## 7. Some of these tells are on their way out

Human writing is measurably absorbing LLM patterns, and the most famous words are fading fastest. `tells.md` §A4 and §D carry the evidence and the word lists.

The catalogue in `tells.md` is dated, and the era lists inside it exist because the vocabulary has already turned over twice since 2023.

Consequence: **judge whether a sentence is doing work, not whether it matches a list.** A checklist applied literally will flag good writing in 2027 and miss whatever the models are doing by then.

---

## 8. It does not decide whether AI use should be disclosed

That is a question about the reader's expectations, the institution's rules, and sometimes the law — a professional or legal judgement, not an editorial one. Where disclosure is required or expected, this skill declines the concealment, not the editing: it says so plainly in a sentence, then offers to help write a clean disclosure and to edit a draft the author is entitled to sign (`SKILL.md`, "What this is not"). The refusal fires when the author wants the AI use hidden from someone entitled to know it, not when a disclosure exists and they intend to file it. Where it is unclear, the answer is to ask the recipient or the compliance function, not to ask an editing tool.
