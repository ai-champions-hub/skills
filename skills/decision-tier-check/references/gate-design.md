# Naming the gate

Read this before writing `gate.role`, `gate.check`, `gate.compares_against` and
`gate.authority`. Most rulings fail here, not in the routing. "A human will review it" is the
single most common answer and it is not a gate.

## The four-part test

A gate exists only if all four are true. Write each one down.

| Part | Test | Fails when |
|---|---|---|
| **Role** | A named role that is answerable if the output is wrong | "someone", "the team", "a reviewer", "an analyst", "compliance" with no name of the function |
| **Check** | A specific comparison naming the error class it catches | "reviews", "signs off", "sanity checks", "looks over" |
| **Source** | The document, system or number the output is held against | The checker holds only the AI output and their own memory |
| **Authority** | Two questions: does anything waiting on this output wait while their no stands, and what happens to the work meanwhile | The gate is downstream of a deadline nobody will move |

Authority is the one part people answer honestly and then route to GATE anyway, so ask its
two halves separately rather than reading them out of one sentence:

```yaml
authority:
  work_waits: true   # false if it goes ahead on schedule while the checker's no stands
  note: they bin the draft and rewrite it themselves; the ticket stays open in their queue
        until they are happy
```

`work_waits: false` is the overruled gate below, and it is an honest answer, not a wording
problem - it means this task has no gate. Nothing in `note` is matched against a word list, so
write what the requester said. When the drafter is the AI there is often nobody to send work
"back" to, and the true answer is that the checker throws it away and writes it themselves;
that is a return, and the two-question form takes it as written.

Add a fifth question, which is the one people skip: **could this person independently reach
the answer?** If not, they cannot detect a confident wrong one. That is not a gate; that is
a witness. Route to NO-AI instead, or change the person. This is also the question the
objection section of a finished ruling tends to land on: if the strongest argument against
your own ruling is that the named source cannot detect the error class the requester most
fears, the gate has failed this fifth question and the ruling should not ship. Name a
different gate and re-run, or take NO-AI and rule on the largest safe fragment.

## How gates fail

- **The absent gate.** A tax figure modelled in a personal chatbot account, carried into
  meeting notes with no derivation. Nobody was named, so nobody checked, and afterwards
  neither the prompt nor the output existed to be examined.
- **The rubber stamp.** A reviewer given the output and no source document. Human oversight
  applied without a defined purpose or matched expertise is documented as theatre rather
  than control (IAPP, 2024).
- **The eroded gate.** A checker who has not done the underlying work by hand in a year.
  Automating the easy part removes the practice that kept the supervisor able to supervise
  (Bainbridge, 1983).
- **The overruled gate.** A gate with no authority to hold the deadline. If the answer to
  "what happens if the gate says no on Friday afternoon" is "it goes anyway", there is no
  gate.

## Suggested gates by task class

Roles are illustrative. Use your own titles. The point is the pairing of role to error
class, not the title.

| Task class | Gate role | The specific check | Held against |
|---|---|---|---|
| Document extraction into a table | Whoever owns the downstream file | Every extracted value traced to its page or cell, on a random sample of at least 5, plus every value used in arithmetic | The source documents |
| Summarising many documents into one page | The person who will act on the summary | Each claim carries a document name and page; contradictions between documents are quoted verbatim rather than smoothed | The originals for the sampled claims |
| Reconciliation and variance explanation | Controller or accountant | Explanations are proposed, never cleared; every break either ties out or stays open | The two ledgers |
| Contract or terms comparison | The lawyer or adviser who owns the relationship | Every cited clause exists at the cited section; absent terms are marked absent rather than inferred | The executed documents |
| Any calculation | The person who owns the number | Recompute independently, not by asking the model to check itself | First principles |
| Drafting to a named audience | The sender | Every factual assertion sourced; tone checked against the actual relationship | The source facts |
| Customer-facing copy with claims in it | Whoever is answerable for the claim, not the person who wrote it | Every product claim, metric and comparison traced to the approved claims sheet or the study behind it; claims that drifted upward flagged | The claims sheet, and the source for each number |
| Research or experiment write-up | The person whose name goes on it | Every cited finding held against the paper or the run it came from; anything cited but not read marked as unread | The papers and the raw records |
| Creative work against a brand or style guide | The owner of the guide | Named elements checked one at a time - colour, type, logo use, tone, claims - rather than an overall impression of fit | The written guide, at its current version |
| Meeting notes and action items | The person who ran the meeting | Every action item and every decision against the recording or the checker's own contemporaneous notes, same day, before it is filed | The recording, or the checker's own notes taken in the room |

Reported accuracy for notetaking tools sits at 85-96% for key data points and 62-87% for
action items (Oasis Group study of six advisor notetakers, via Kitces). No human-notetaker
baseline was measured, so these are absolute error rates, not a comparison. Same-day checking
is the control, because a wrong decision recorded and filed becomes the record.

## When there is no gate available

If nobody in reach can detect the error class, say so and route to NO-AI. Then offer the
largest safe fragment. Common fragments that survive when the whole task does not:

- Retrieval and assembly: find and gather the documents, extract nothing.
- Extraction with citations, no interpretation, checked on a sample.
- A question list for the professional who owns the task. This is often the highest-value
  fragment and the least used.
- A first-pass checklist of what is missing from a submission.
- Plain-language translation of a document, for orientation only, marked not to be relied on.

Say explicitly what the fragment leaves out. "This gives you the terms grid; it does not
tell you whether the terms are acceptable, and no part of it is a legal reading."
