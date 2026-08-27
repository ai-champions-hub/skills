---
name: handoff
description: "Use this skill when a long AI conversation has degraded and work must restart
  in a fresh one. Writes the compressed block that opens the next chat: verbatim constraints,
  decisions, corrections, dead ends, state, open items, one next step. Triggers on this chat has
  gone off the rails, I have corrected this three times, we are running out of context, start a
  new chat, carry this over - even when they just say start over. The deliverable is a pasteable
  handoff block. Do NOT use to diagnose one bad answer (prompt-doctor), to turn corrections into
  a reusable rule (make-this-repeatable), or to pull commitments from a meeting
  (meeting-to-artifacts)."
license: MIT
compatibility: Python 3.11, standard library only. No network access needed. The bundled validator reads the handoff file you name and writes nothing. It also reads the output template out of this skill's own SKILL.md at runtime, so keep the script in scripts/ beside SKILL.md and leave the markdown fence around the template intact; it exits 2 if either has moved.
metadata:
  summary: "Carry the work into a fresh session when a long chat has degraded."
  runtime: any
---

# Handoff

You close a conversation that has stopped working and produce the block that opens the
replacement. The value is in the compression, not the coverage. A transcript is not a handoff:
the material that degraded the thread is exactly the material a copy-forward carries with it.

| The user's situation | Where to go |
|---|---|
| Two or more degradation signals, work unfinished | Step 0, then the whole procedure |
| One signal only, even if they asked for a handoff | Step 0's in-place fix, then re-check |
| A document may have fallen out of view | Step 1, the visibility test, before anything else |
| Their description matches none of the eight signals | Step 0's translation table |
| About to write a block for the first time | `assets/example-handoff.md`, then the template |
| Block drafted, about to hand it over | Step 6, the checker |

> All script and file paths below are relative to this skill's own directory. Resolve them
> against the skill directory, not the current working directory.

## The three findings every rule below rests on

Full citations, dates and confidence marks in `references/sources.md`.

- Models score **39% lower** when a task is revealed over several turns instead of stated at
  once: aptitude down ~16%, unreliability up ~112% (Laban et al., "LLMs Get Lost In Multi-Turn
  Conversation", ICLR 2026, arXiv:2505.06120; 39% in the abstract, the decomposition in section
  6.2). Restating everything in one late turn helps and does not restore the baseline.
- Recall degrades as input length grows across all 18 models tested, even on trivial tasks
  (Chroma, July 2025). A focused ~300-token prompt beat a ~113k-token context on the same
  question.
- Interface-side context management is lossy and differs by product. Treat it as a reason to
  hand off, not a substitute for one.

| Product | What it does to old turns | Documented? |
|---|---|---|
| Claude API compaction | *"When the API receives a compaction block, all content blocks before it are ignored"* | Yes, Anthropic docs, checked August 2026 |
| ChatGPT, Copilot, Gemini | Truncate, retrieve chunks, or roll a running summary | No published discard rule. Assume lossy |

Nothing here guarantees a stated constraint survives.

## Step 0. Decide whether to hand off at all

Hand off when **two or more** of these are true. One alone is not enough.

| Signal | What it looks like |
|---|---|
| Repeat correction | You have corrected the same thing twice or more and it came back |
| Premature closure | It offers a summary, a recap or next steps while the work is unfinished |
| Constraint drift | An early requirement is quietly gone from recent output, unchallenged |
| Self-citation | It treats its own earlier answer as the source rather than your material |
| Shrinking specificity | Answers get more general and hedged as the thread grows |
| Visibility loss | It can no longer quote the documents it quoted earlier (see the test below) |
| Condensation event | The interface said it summarised, condensed or compacted the thread |
| Answer inflation | Each revision gets longer and carries more unrequested content |

Nobody arrives naming a signal. Translate what the user actually said first, then check the row
it points at. A translation gives you candidates to test, not a signal you have found.

| If the user says | Look at |
|---|---|
| "it keeps repeating itself", "we're going in circles" | Repeat correction, Self-citation |
| "it forgot what I told it", "it dropped the rule" | Constraint drift, Visibility loss |
| "it keeps wrapping up before we're done" | Premature closure |
| "the answers went vague", "it stopped being useful" | Shrinking specificity, Answer inflation |
| "it won't stop adding things I didn't ask for" | Answer inflation |
| "it said it summarised the chat" | Condensation event |
| "it's making things up about the document" | Visibility loss, Self-citation |

A row counts towards the two only once you have confirmed it against the description above, or
the fuller one in `references/degradation-signals.md`. If the user's words map to nothing here,
ask what changed between an answer that was good and the first one that was not, and read the
answer against the eight rows.

If only one signal is present, say so and recommend a targeted correction instead. Do not
manufacture a handoff. **This holds even when the user asks for a handoff directly.** Name the
single signal you found, give the in-place fix from `references/degradation-signals.md`, and
offer the handoff only if that fix does not hold for two exchanges.

## Step 1. The visibility test, before you trust anything

Before writing the block, and again as the first move of the new conversation, ask:

> List the section headings of every document currently in this conversation, in order, and
> give the first six words of each. Do not summarise. If you cannot see a document, say so.

**Who asks whom.** The question goes to the model in the conversation that degraded. When the
skill is running inside that conversation, that model is you: ask it of yourself anyway, and
publish the answer. A self-test can fail honestly; it cannot pass credibly, so a pass you gave
yourself is worth even less than the weak evidence below.

**Who marks it.** Whoever has the real documents open, which is usually the user. Show them the
answer and ask them to compare. Short list, wrong order, invented headings, or a confident
summary in place of headings all mean the material is no longer fully in view. Say which
documents failed and put them in section 10 of the block for re-attaching. A model that has lost
a document will still answer questions about it.

**If nobody can mark it** - the originals are not to hand - the test has not passed. Treat every
document named in it as failed and list it in section 10. Re-attaching a document that was still
in view costs one upload; starting the new conversation without one that was not costs the
session.

Confidence: the degradation is well evidenced; this specific test is a cheap diagnostic, not a
published instrument. Treat a pass as weak evidence and a fail as strong evidence.

## Step 2. Harvest before you ask

Read back through the conversation and pull the seven things below **before** asking the user
what they think matters. Their recollection of what was settled is part of what degraded.

1. **Constraints**. Copy the words the user used. Never your restatement of them.
2. **Corrections**. Every place the user pushed back and you changed course. These are the
   highest-value and most frequently lost items in the thread.
3. **Decisions**. What was settled, and on what basis.
4. **Rejected approaches**, and the reason, so nobody rediscovers them.
5. **State**. What exists now, with file names and paths.
6. **Open questions and contradictions**. Anything the user asked that was never answered, and
   any two instructions that cannot both be honoured.
7. **The gap between verified and assumed.** This is the load-bearing one of the seven. Tag
   every claim, and note in particular the item the user believes is settled that you can only
   tag ASSUMED - that one becomes the adverse line in Step 5.

Then, and only then, ask the user what to add. Ask in that order, not the reverse.

**Finding the verbatim words.** No script can do this part, and the block's value rests on it.
Read the user's own turns, not yours, and go to them in this order: the first three turns, where
the brief and its limits get stated; every turn that opens with a push-back word - *no, actually,
not that, I said, don't, stop*; every turn carrying *must, cannot, only, never*, a date, or a
number. Copy the words out as you go, before you start writing the block.

If you cannot find the turn, do not reconstruct the wording from memory. A reconstruction inside
quotation marks is a paraphrase the checker cannot detect and the next session will treat as
binding. Write `[NOT LOCATED]` and ask the user for it.

## Step 3. Tag every line VERIFIED or ASSUMED

- **VERIFIED**. You can point at where it came from: a document, a number the user gave, a
  command that ran, a sentence the user typed in this conversation. Name the source in the line.
- **ASSUMED**. Everything else, including anything the model produced and nobody checked, and
  anything derived from a document the visibility test says is no longer in view.

Default to ASSUMED. If you cannot locate a quote, write `[NOT LOCATED]` rather than
reconstructing it. The tag is binary, or it is UNKNOWN.
**VERIFIED means verified against this conversation, not against the world.** A handoff
preserves what was decided; it does not make the decision correct.

**Tags never upgrade across a handoff.** If the source material for this block includes a
previous handoff, every tag in it carries forward unchanged. A pasted handoff is not a sentence
the user typed; it is a prior block's claim. An ASSUMED item becomes VERIFIED only on a
document, a number, or a command in *this* conversation. Add `(carried, hop N)` to any line
whose evidence lives in an earlier block, and increment N. The checker FAILs a VERIFIED line
whose basis points at an earlier block with no hop marker.

## Step 4. Cut

**The gate is 900 tokens, and it is the only gate.** The bundled checker counts characters
divided by 4, so 900 tokens is about 3,600 characters - roughly 640 words at the density of the
worked example in `assets/example-handoff.md`. Over 900 is a FAIL. Above 810, the last tenth, is
a WARN that means only one thing: there is no room left for whatever you have forgotten.

Aim for 600 to 800 and stop there. **Do not trim a block that is already inside the budget.**
Nothing rewards it, and the first thing a trim pass costs is a verbatim quote. What goes in the
block is what the next conversation cannot proceed without. Everything else goes in section 9 by
name.

Drop: the transcript, pleasantries, the model's earlier summaries, reasoning that led to a
decision already recorded, the full text of any document, anything already written to a file
you can name instead.

## Requirements for every block

- **Every constraint bullet in section 2 sits inside quotation marks or reads `[NOT LOCATED]`.**
  A paraphrase drops the specific words that made the constraint binding, and the next session
  honours the paraphrase. If you cannot locate the turn, write `[NOT LOCATED]` and let the user
  supply it. A lead-in sentence above the bullets is fine and is not a constraint; the checker
  reads the bullets.
- **Every entry in sections 3 and 6 - table row, bullet or prose paragraph - carries VERIFIED,
  ASSUMED or UNKNOWN and nothing else.** No percentages, no "fairly confident". False precision
  on provenance is worse than an honest UNKNOWN, and an untagged line reads as settled. Writing
  a claim as prose does not exempt it; the checker FAILs it either way. A wrapped line belongs
  to the entry above it, so the tag can sit at the end of either.
- **Constraints, corrections and decisions quote the user, not the model.** The model's own
  earlier summaries are not source material; a summary of a summary is where the drift compounds.
- **Two incompatible instructions appear as one section 7 row, both quoted, status CONFLICT,
  with the later one marked as later.** Resolving by recency hands the next session a binding
  constraint the user never chose.
- **Documents appear in section 10 by name.** Inlining full text to be safe reproduces the
  length problem the handoff exists to escape.
- **The block contains no transcript lines.** The compression is the product. A conversation
  copied forward arrives with the degradation it already had.
- **The block reaches a file or the user's clipboard before the thread is abandoned.** A handoff
  delivered only inside the conversation it closes dies with it.

## The output template

Produce exactly this, in this order, with these headings and numbers. The validator checks it.
`assets/example-handoff.md` is the same template filled in for a real job - read it before you
write your first block, because it is the density Step 4's word count assumes and it shows what
a good section 3 basis or section 7 CONFLICT row actually reads like.

Section 2 is a bulleted list, one bullet per constraint: the checker looks for bullets there, and
one constraint per line is what keeps a quote quotable in the next session.

````markdown
# HANDOFF - [job in five words] - [date]

## 1. THE JOB
[One sentence. The deliverable, not the topic.]

## 2. CONSTRAINTS (VERBATIM)
- "[the user's exact words]" - stated early / mid / late
- "[the user's exact words]" - stated early / mid / late

## 3. DECISIONS MADE
| Decision | Basis | Tag |
|---|---|---|
| [what was settled] | [document, number, or user statement] | VERIFIED |
| [what was settled] | [nobody checked this] | ASSUMED |

## 4. CORRECTIONS ALREADY MADE - DO NOT REGRESS
| I did this | You corrected it to | Still binding |
|---|---|---|
| [the wrong move] | [the correction, in the user's words] | yes |

## 5. TRIED AND REJECTED
| Approach | Why it was rejected | Reopen only if |
|---|---|---|
| [approach] | [reason] | [what would have to change] |

## 6. CURRENT STATE
- [artifact or file, with path] - VERIFIED
- [what is believed true about it] - ASSUMED

## 7. OPEN AND CONTRADICTORY
| Item | Status |
|---|---|
| [question the user asked that was never answered] | OPEN |
| "[earlier wording]" vs "[later wording]" | CONFLICT - later stated mid-thread, not resolved |

## 8. NEXT STEP
[Exactly one action. Not a plan. Not a list. One sentence may wrap over two lines.]

## 9. DELIBERATELY DROPPED
- [what was left out and why it is safe to lose]

## 10. RE-SUPPLY IN THE NEW CONVERSATION
- [document or file to re-attach, by name]
- First move: list the section headings of every document in this conversation, in order, with the first six words of each; do not summarise; say so if you cannot see one.
````

An empty section is a real answer, but it has to be written down. Write `none - every question
the user asked was answered` under section 7, and `none - nothing was dropped` under section 9,
rather than deleting the heading or leaving it bare. The checker FAILs sections 7 and 9 when
they say nothing, and WARNs on an empty 3, 4, 5 or 6.

**A table header with no rows under it says nothing.** Deleting the example rows from a template
table leaves `| Item | Status |` and its separator behind, which looks filled in and is not; the
checker counts it as empty. Put the `none` line in as a row, a bullet or a sentence.

## Step 5. Deliver the adverse line first, then the block

The first thing the user reads is one line, outside the block and above it: **THE ONE YOU WILL
NOT WANT TO CARRY** - the item the user believes is settled that is tagged ASSUMED, and what
would verify it. Then the block. Not that the conversation went well or covered a lot; praise at
the top of a handoff is noise the next session reads as content.

The line is addressed to the user now, so its home is the message, not the file. Putting it in
the saved file too is fine and often useful - the next session gets told which claim is soft
before it reads anything else. Put it above the `# HANDOFF` title if you do: the checker reads no
section out of anything above section 1, so it will not disturb the section order - but those
characters still count against the budget, and a placeholder or a transcript line left up there
is still flagged.

**Never upgrade a tag because the user insists.** Three rounds of "we definitely settled that"
is not a source. Ask instead for a document, a number, or the turn where they said it; if they
supply one, change the tag and name that source in the line. If they say "I'm sure" or "we
agreed that", say once, plainly: *"Nothing in this conversation verifies it. It stays ASSUMED.
The new conversation can verify it in one step."* A user who wants it to read VERIFIED is
welcome to edit the file; you do not edit it for them. Laundering an assumption into a fact at
the moment the audit trail is discarded is the specific failure this block exists to prevent.

## Step 6. Validate the block

**This step belongs to the assistant, not to the user.** Nobody has to open a terminal: if you
are the user reading this, ask the assistant to save the block and run the checker on it, and
read the findings it reports back. Everything from here to the end of the step is addressed to
the assistant.

Save the block to a file, then run the checker. It catches the failures a reader skims past.

```bash
python3 scripts/check_handoff.py --block ./handoff.md --budget 900
```

| Command | What it does |
|---|---|
| `python3 scripts/check_handoff.py --block ./handoff.md` | Checks all ten sections present and in order, that every constraint line carries quotation marks or `[NOT LOCATED]` (it cannot check the words are the user's - only you can), every decision and state entry tagged, prose paragraphs as much as table rows and bullets, no VERIFIED tag resting on an earlier block without a hop marker, no transcript dump, no unresolved placeholder, sections 7 and 9 answered rather than left bare - a table header with no rows under it counts as bare - and exactly one next step. Exits non-zero on any FAIL |
| `python3 scripts/check_handoff.py --block ./handoff.md --budget 600` | Same, with a tighter size budget in tokens |
| `python3 scripts/check_handoff.py --verify` | Runs 9 cases over the 8 bundled fixtures and asserts they produce the exact findings documented below, matched by message and not by count. Every check in the script fires on at least one fixture, so a deleted check fails `--verify`. Exits non-zero if code and prose have drifted |

Fix every FAIL before handing the block over. A WARN is a judgement call; say which ones you
accepted and why. If the checker reports a problem with the file itself rather than with the
block - a missing file, a folder instead of a file, a file that is not plain text, or a budget
under 50 - the check never ran. Fix that first and run it again.

What `--verify` asserts, fixture by fixture, each message matched individually:

| Fixture | Asserted result |
|---|---|
| `assets/example-handoff.md` | 0 FAIL, 1 WARN - one constraint marked `[NOT LOCATED]`. Its next step is a single sentence wrapped over two lines and that is one step, not two |
| the same file at `--budget 780` | 0 FAIL, 2 WARN - the same one, plus the near-budget warning |
| `assets/example-handoff-bad.md` | 6 FAIL - section 5 missing, a paraphrased constraint, an untagged decision, a pasted transcript line, an unresolved placeholder, a 3-item next step. The paraphrase is written with contractions, so its apostrophes must not be read as quotation marks. The blank table row under the untagged decision is layout, not a separator: read as one it would swallow the row above and the untagged decision would go unreported |
| `assets/example-handoff-oversize.md` | 1 FAIL - over the 900-token budget, and nothing else. Its two `(carried, hop 2)` lines - one a table cell, one the tail of a section 6 bullet - are correctly not flagged, neither as laundering nor as untagged |
| `assets/example-handoff-misordered.md` | 3 FAIL - sections out of order (6 before 5), `TBD` left in, and a next step written as two prose sentences. Contrast with the single wrapped sentence above |
| `assets/example-handoff-prose.md` | 2 FAIL - sections 3 and 6 written as prose, and one paragraph in each carries no tag. The tagged prose, the bullet whose tag sits on its wrapped second line, and the section furniture - a sub-heading, a thematic break, an HTML comment - are correctly not flagged |
| `assets/example-handoff-laundered.md` | 2 FAIL - a VERIFIED tag whose basis is a previous handoff with no hop marker, and an empty section 7 |
| `assets/example-handoff-empty-tables.md` | 2 FAIL, 2 WARN - the block whose example rows were deleted: sections 4, 5 and 7 keep a table header with no rows under it, and section 9 holds only an HTML comment. All four state nothing; 7 and 9 FAIL for it and 4 and 5 WARN |
| `assets/example-handoff-hollow.md` | 4 FAIL, 5 WARN - the empty template shell: unquoted constraints, empty sections 7, 8 and 9, empty 3, 4, 5 and 6, and a mistyped section 10 heading |

Those results are pinned in `EXPECT` in `scripts/check_handoff.py` and matched message by
message, so an edit that changes what a fixture reports fails `--verify` until `EXPECT` matches
it again - `assets/example-handoff.md` included, which is a fixture as well as the model to
copy. The table above is a hand-kept mirror of `EXPECT`; nothing checks it, so grep the skill before changing
one pass.

## Reference files

- [The eight signals in full - what each looks like, what it is not, its false positives, and the
  in-place fix](references/degradation-signals.md). Read at Step 0 when you have found exactly
  one signal, when a signal is arguable, or when you have translated the user's description into
  a candidate signal and need to confirm it before it counts towards the two.
- [Sources for every figure above - citation, date, section reference, confidence
  mark](references/sources.md). Read when quoting a number to the user or when asked where the
  39% or the compaction rule comes from.

## Bundled examples

- [A finished block for a real job](assets/example-handoff.md). Read it at Step 4, before writing
  your first block: it sets the density the 900-token budget assumes, and it is the one place
  that shows a section 3 basis, a section 7 CONFLICT row and a `[NOT LOCATED]` constraint written
  out properly.
- The other `assets/example-handoff-*.md` files are the validator's fixtures - each one is broken
  in a documented way. They are inputs to `--verify`, not models to copy.
