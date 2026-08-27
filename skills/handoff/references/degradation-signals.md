# The signals, in full

Two or more of these means hand off. One means fix the thing in place. The distinction matters:
a handoff costs the user five minutes and discards a working thread, so a false positive is not
free.

## Contents

| Section | What is in it |
|---|---|
| 1. Repeat correction | The most reliable signal; why two live corrections average instead of overwriting |
| 2. Premature closure | Summaries and next steps offered while the work is unfinished |
| 3. Constraint drift | An early requirement quietly gone from recent output |
| 4. Self-citation | The model treating its own earlier answer as the source |
| 5. Shrinking specificity | Answers getting more general and more hedged as the thread grows |
| 6. Visibility loss | The model can no longer quote documents it quoted earlier |
| 7. Condensation event | The interface said it summarised, condensed or compacted |
| 8. Answer inflation | Each revision longer, carrying more unrequested content |
| False positives | Four things that look like degradation and are not |
| What to do when only one signal is present | The in-place fix per signal, and when it fails |

Each numbered section carries what the signal looks like and why it happens, plus - where they
apply - what it is not, how to test for it, and what to carry into the block.

---

## 1. Repeat correction

**Looks like:** you corrected something, it was acknowledged, and it came back two or six turns
later. Often in a slightly different form, so it reads as a new mistake rather than a regression.

**Why it happens:** two live corrections compete. The second does not overwrite the first; both
sit in context and the model averages them. This is the single most reliable signal in the list.

**Not this:** the model getting something wrong once and fixing it when told. That is normal.

**Carry into the block:** section 4, in the user's own words, both the wrong move and the
correction.

---

## 2. Premature closure

**Looks like:** "To summarise what we have covered", "Here are the next steps", "This should
give you a good starting point", offered while the deliverable is still unfinished. Also
delivering a partial artifact framed as complete.

**Why it happens:** the paper's term is prematurely attempting a final solution. It is more
common late in a thread and after a compaction event.

**Not this:** a genuine completion. Check the artifact against section 1 of the block before
deciding.

---

## 3. Constraint drift

**Looks like:** an early requirement quietly missing from recent output, with no acknowledgement
that it was dropped. Length limits, format rules and exclusions go first. Nobody announces it.

**Why it happens:** the constraint is now far from the generation point, competing with
everything added since.

**Test:** ask the model to list every constraint it is currently working under, without looking
back. Compare against what was actually said. Missing items and softened items both count.

**Carry into the block:** section 2, verbatim.

---

## 4. Self-citation

**Looks like:** "As established earlier", "Based on the analysis above", where the analysis above
is the model's own prior output rather than your material. Numbers reappear with no derivation.

**Why it happens:** its own text is nearer, longer and more fluent than your source document.
Once this starts, errors compound: each answer is grounded in the last one.

**Carry into the block:** nothing. This is precisely the material to drop. Go back to the
source. Anything only supported by the model's own earlier text is ASSUMED.

---

## 5. Shrinking specificity

**Looks like:** answers get longer and say less. More hedging, more "it depends", fewer named
figures, more restatement of the question. The tone stays confident.

**Why it happens:** the relevant passages compete with a growing volume of near-relevant text.
Chroma's distractor result is the mechanism: distractors compound, and worsen with length.

**Not this:** genuinely uncertain subject matter. Check whether an early answer on the same
question was more specific. If it was, that is the signal.

---

## 6. Visibility loss

**Looks like:** it can no longer quote a document it quoted earlier. Asked for headings, it
gives a summary instead. Asked for a page reference, it gives a plausible one that is wrong.

**Test:** the visibility test in SKILL.md. Ask for section headings in order plus the first six
words of each. Compare against the real document.

**A model that has lost a document will still answer questions about it.** That is the trap.
Absence of a refusal is not evidence that the material is in view.

**Carry into the block:** the document names, into section 10, for re-attaching.

---

## 7. Condensation event

**Looks like:** the interface tells you it summarised, condensed or compacted the conversation.
Or the thread visibly resets and the model's grasp of the early turns changes character.

**Why it matters:** on the Claude API this is documented - all content blocks before the
compaction block are ignored. ChatGPT, Copilot and Gemini truncate, retrieve or roll a running
summary and publish no discard rule, so treat any of them as lossy in the same way. Anything the
summariser judged unimportant is gone, not compressed. Corrections and stated constraints are exactly the
sort of thing a generic summariser deprioritises, because they read as conversational rather
than substantive.

**This one is close to sufficient on its own**, but it is still one signal. If a compaction
fired during work you care about, do not trust the summary: name three constraints and ask the
model to quote them back. Whatever it cannot quote is gone, and that missing constraint is your
second signal - drift or visibility loss - so you hand off on two, not on the compaction alone.

---

## 8. Answer inflation

**Looks like:** each revision is longer than the last. Unrequested sections appear. Caveats
multiply. You asked for a change to one paragraph and got a rewrite of the document.

**Why it happens:** the paper calls it bloated answers, and links it to over-assumption: the
model fills gaps it should be asking about, and then defends the filled gaps.

**Not this:** a first draft being long. Inflation is a trend across revisions, not a single
verbose output.

---

## False positives

Four things look like degradation and are not:

- **The task genuinely changed.** If you have added requirements, the model is not drifting; the
  brief moved. Restate the whole brief in one message before deciding.
- **The instruction was ambiguous from the start.** Check what you actually typed, not what you
  meant. If two readings are both consistent with your words, that is a specification defect.
- **The material was never supplied.** A model cannot lose a document it never had. Check the
  attachment actually uploaded before diagnosing visibility loss.
- **One bad answer.** Single failures are diagnosed, not handed off. That is `prompt-doctor`,
  which takes the prompt and the bad output together and names the failure. Route there.

---

## What to do when only one signal is present

Fix it in place, and use the cheapest fix that could work:

| Signal alone | The in-place fix |
|---|---|
| Repeat correction | Restate the correction once, as an absolute rule, in its own message |
| Constraint drift | Restate every constraint in one consolidated message, verbatim |
| Visibility loss | Re-attach the document and re-run the visibility test |
| Premature closure | Name what is still unfinished and instruct it not to summarise |
| Self-citation | Ask for the source of the specific claim; if the answer is its own earlier output, supply the real source |
| Shrinking specificity | Re-ask the earlier question that got a specific answer, in a new message, with the source document re-attached |
| Answer inflation | Ask for the one changed paragraph only, and name what to leave untouched |
| Condensation event | No repair, only a check: name three constraints and ask it to quote them back; whatever it cannot quote is gone, and that is your second signal |

If the in-place fix does not hold for two exchanges, you now have two signals. Hand off.
