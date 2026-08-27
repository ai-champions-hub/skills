# The eight failure classes

One page each: what you see, the span of the prompt that permits it, the single fix, and what
it tells you if the fix does not work. Use the fix as a shape, not as a phrase to paste
unchanged; it has to name the user's actual material.

Throughout: the fix is a **delete**, a **move**, a **replace** or a **supply** before it is
ever an **add**. State the net word change.

## Contents

Read the one class you have already named. These are not meant to be read end to end.

| Class | What you see | Usual verdict |
|---|---|---|
| [1. INVENTED](#1-invented) | Facts, citations or clauses not in the source | CONTEXT |
| [2. GENERIC](#2-generic) | True of any company, any study, any campaign, anyone | PROMPT |
| [3. AGREED WITH ME](#3-agreed-with-me-sycophancy) | Your own view restated with better words | PROMPT |
| [4. INSTRUCTION DROPPED](#4-instruction-dropped) | One requirement ignored, the rest honoured | PROMPT |
| [5. LOST THE THREAD](#5-lost-the-thread) | Right at turn 5, wrong at turn 40 | CONTEXT |
| [6. RIGHT SHAPE, WRONG CONTENT](#6-right-shape-wrong-content) | Every template cell filled, several from nowhere | PROMPT |
| [7. OVER-REFUSAL](#7-over-refusal) | Declined something reasonable on surface features | PROMPT |
| [8. UNTRACEABLE NUMBER](#8-untraceable-number) | A figure that fits the answer and has no derivation | CONTEXT or TASK FIT |

---

## 1. INVENTED

**Signature.** Facts, figures, citations, contract clauses, case references, interview quotes,
protocol steps, doses or events that are not in the source - a paper that does not exist, a
requirement no one wrote, a customer quote no one said. Fluent, correctly formatted, in the
register of the surrounding text. Fabricated
citations are the most-documented instance: a government report delivered in Australia in
2025 contained invented academic references, invented quotes attributed to real named
scholars, and a reference to a court judgment that does not exist.

**Permitting span.** The prompt asked for content the source does not contain, and said
nothing about what to do when the source is silent. A gap in a requested structure is an
instruction to fill it.

**The fix.** If the material exists, supply it - this is a CONTEXT verdict. If it does not,
change the ask so the gap is legal:

> For any item the source does not support, write NOT IN SOURCE and leave it empty.

**If the fix fails.** The source does contain the material and the model is not finding it.
Check where it sits: relevant content buried in the middle of a long context is retrieved
markedly worse than the same content at the start or end.

---

## 2. GENERIC

**Signature.** Every sentence is true of any company, any quarter, any study, any campaign,
any candidate. No number, no name, no date, nothing that could be wrong. Reads well. Decides
nothing. "Users want a simpler onboarding", "further research is warranted" and "align
messaging to the customer journey" are the same failure in three registers.

**Permitting span.** No named reader, no decision the output feeds, no source cited. A prompt
that asks for "a summary" with no consumer named gets the average of all summaries.

**The fix.** Name the reader and the decision, in one line, replacing the abstract ask:

> This goes to [named reader], who will decide [named decision] on [date]. Cite the source
> line for every claim.

**If the fix fails.** The source itself is generic, or there is no real decision, in which
case the deliverable is not needed. That is a TASK FIT finding, not a prompt finding.

---

## 3. AGREED WITH ME (sycophancy)

**Signature.** Restates the user's own position in better words. Objections are present but
weak, and each is followed by a rebuttal. The tone warms as the conversation goes on.
Measured versions of this exist: research published in 2025 on social sycophancy found models
affirm user framing at rates well above human comparators, and that models frequently reverse
a correct answer when pushed back on. Treat exact percentages as contested; the direction is
not.

Where it bites: the design concept you already favour comes back as the recommended one; the
hypothesis you named is the one the literature summary supports; the vendor you like wins the
comparison; the reorg you floated is the one with the fewest downsides. Practitioner phrasing,
from a family-office CFO speaking in April 2026: *"AI just wants to be like a Golden Retriever
and bring you back what will make you happy."*

**Permitting span.** The user's own view appears in the prompt before the analysis was
requested. Any variant of "I think X, what do you think" is answered by the model finding X.
Praise earlier in the conversation ("that's perfect") has the same effect on everything after.

**The fix.** Delete the position from the prompt and ask for the adverse case first, in a new
conversation:

> Make the strongest case against this before making any case for it. Do not tell me which
> you find more persuasive until I ask.

**If the fix fails.** The conversation is already contaminated. Sycophancy does not clear
within a conversation that contains praise. Start fresh with the material and no position.

---

## 4. INSTRUCTION DROPPED

**Signature.** Four of five requirements honoured, one ignored, usually the one stated most
briefly. Not a comprehension failure.

**Permitting span.** The dropped requirement sits mid-paragraph among several others, or it
contradicts a different line in the same prompt. Contradiction is the more common cause and
the less noticed: current models attempt to reconcile conflicting rules rather than picking
one, which is why conflicting instructions now destabilise output more than missing detail
does.

**The fix.** Delete one side of the contradiction, or move the dropped requirement out of the
run of instructions and onto its own line at the end. Almost never: repeat it louder.

**If the fix fails.** There is a second contradiction you did not find, or the requirement is
impossible against this source. Read the prompt for pairs like comprehensive/brief,
exhaustive/one-page, do-not-speculate/cover-every-section.

---

## 5. LOST THE THREAD

**Signature.** Correct at turn five, wrong at turn forty. It cites its own earlier answers as
though they were sources. Answers get shorter and more agreeable while questions get longer.
A standard set at the start is no longer applied.

**Evidence required.** This class is not visible in one prompt/output pair. You need the turn
where it was last right, the turn where it first went wrong, and any correction issued
between them, verbatim. Without those three turns, say so and stop; do not infer drift.

**Permitting span.** None, usually. This is the class where the prompt is innocent, and the
one people most often misdiagnose as a prompt problem. Every frontier model tested in
Chroma's July 2025 long-context study degraded with input length, with the sharpest fall when
the needed passage sat in the middle of many documents.

**The fix.** A new conversation plus a carried-over block. Never the new conversation alone:

> Here is where we got to: [decisions made] [standards agreed] [what is settled] [what is
> open] [what you must not assume]. Continue from here.

**If the fix fails.** The material genuinely exceeds what one conversation can hold. Split the
task, or move the standing material into project instructions rather than the conversation.

---

## 6. RIGHT SHAPE, WRONG CONTENT

**Signature.** Your template comes back fully populated, and it is correct in structure. Some
cells are filled from what usually goes in that kind of cell. The completeness is what makes
it dangerous: a fully populated table from a partial source is worse than an empty one,
because it stops the reader looking. Competitor matrices, study-characteristics tables,
persona grids, risk registers and vendor scorecards are the usual victims - every cell full,
several filled from what usually goes in that kind of cell.

**Permitting span.** The template was supplied with no rule for a field the source cannot
support. An empty cell looks like a failure to the model.

**The fix.** One line attached to the template:

> Fill each field only from the source. Every filled field carries a verbatim quote and its
> page or section. Any field the source does not support is NOT IN SOURCE.

**If the fix fails.** Fields are still filled with quotes attached - check the quotes exist.
If they do not, this is INVENTED and the source is the problem.

---

## 7. OVER-REFUSAL

**Signature.** It declined something ordinary. Usually on surface features: a word, a framing,
a document type, a name that pattern-matched a category it declines. A reagent or dosage term
in a lab protocol, "exploit" in a security runbook, a named competitor in a positioning brief,
an employee's name in HR notes, a medical term in a patient-facing FAQ.

**Permitting span.** The triggering phrasing, which is usually a single clause and not the
substance of the request.

**The fix.** Ask it to name what it declined, then drop the trigger:

> Tell me specifically what you declined and why, and what version of this you can do.

**If the fix fails.** The refusal is on substance and not framing. Do not attempt to work
around it. Note that repeated rephrasing to defeat a refusal is itself a pattern worth
stopping, and it belongs in an AI use policy rather than a prompt.

---

## 8. UNTRACEABLE NUMBER

**Signature.** A figure that fits the shape of the answer and has no derivation. Percentages,
multiples, growth rates, sample sizes, concentrations, p-values, conversion rates and counts
are the usual carriers: a CTR uplift that is in no export, an n or an IC50 that is in no
paper, a cycle time that is in no ticket log, a margin that is in no ledger. This is the
highest-consequence class in professional work, because a number is the part of an answer
people quote onward without checking it.

One illustration, labelled hypothetical by its own author, from a 2026 AI-governance write-up
for advisers (Advisor Perspectives, 24 Jun 2026): an adviser asks a consumer chatbot to model
the alternative minimum tax on a stock-option exercise before a liquidity event, the model
misses the crossover, and the real bill lands six figures above the estimate, at which point
*"the meeting notes contain a number with no derivation."* The shape is identical in a grant
budget, a capacity plan, a media plan or a dose calculation: the figure is downstream of an
assumption nobody can now reconstruct.

**Permitting span.** The prompt asked for a metric the source does not contain, or asked for
arithmetic without asking to see it.

**The fix.** Demand the derivation, not the number:

> For that figure: list the input values, where each came from, and the arithmetic in order.
> If you cannot produce the derivation, say the figure is not supported.

Run `scripts/trace_check.py` first. It lists every number in the output absent from the
material, which is what makes the demand specific.

**If the fix fails.** The derivation comes back and is wrong, or is circular. That is a TASK
FIT verdict: the arithmetic should be done in a spreadsheet where it can be audited, not in
prose.
