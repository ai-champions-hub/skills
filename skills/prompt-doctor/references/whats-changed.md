# What stopped being true

A prompt is often built on advice that was correct when the user learned it. Check this list
before prescribing a fix, because several standard fixes now make things worse. Every item is
sourced in `references/sources.md`. Confidence is marked where the claim is contested or
rests on a single vendor's own testing.

Time anchor: this file reflects published guidance as of **August 2026**. Model behaviour
changes on a scale of months. Re-check the vendor pages before relying on any single line.

---

## Obsolete or now harmful

| Habit | Status | What the guidance now says |
|---|---|---|
| Adding more instruction when output is wrong | **Harmful as a default** | OpenAI's GPT-5.6 guidance, July 2026: repeated style rules, detailed how-to instructions and examples that do not change behaviour are noise. Their internal testing reported lean system prompts raising evaluation scores 10-15% while cutting tokens 41-66%. *Confidence: vendor-internal, unreplicated externally. Direction is corroborated by Anthropic; the exact figures are not.* |
| `CRITICAL:` / `YOU MUST` / `ALWAYS` emphasis | **Now backfires** | Anthropic's current prompting guidance: models tuned after Claude 4.5 are more responsive to the system prompt and overtrigger on aggressive phrasing that older models needed. "Where you might have said 'CRITICAL: You MUST use this tool when...', you can use more normal prompting." |
| "Check your work" / self-verification lines | **Remove, do not rewrite** | Anthropic on Claude Opus 5: it verifies its own work without instruction, and carried-over verification instructions cause over-verification, adding tokens and latency. |
| Negative instructions ("do not use markdown") | **Weak** | Both Anthropic and OpenAI now advise stating the target behaviour instead: "your response should be composed of smoothly flowing prose paragraphs." The bundled fixture demonstrates the failure - "Do not speculate" was in the prompt and the model speculated. |
| XML tags to impose structure on ordinary prompts | **Largely unnecessary** | Anthropic, 2026: modern models understand structure without them; headings and whitespace do the same work with less overhead. **Exception, still current:** wrapping each of several supplied documents in tags with a source label remains recommended for multi-document inputs. |
| Prescribing step-by-step reasoning | **Often worse** | "Prefer general instructions over prescriptive steps. A prompt like 'think thoroughly' often produces better reasoning than a hand-written step-by-step plan." Anthropic, 2026. |
| Heavy persona prompting ("you are a McKinsey partner") | **Diminished** | Being explicit about the perspective you want beats assigning a rigid persona. Over-constraining the role costs more than it gains. |
| Carrying a prompt across a model upgrade | **Do not** | OpenAI on GPT-5.5, April 2026: treat a new model family as something to tune for, not a drop-in replacement; begin migration from a fresh baseline rather than carrying over every instruction. |
| Starting with many few-shot examples | **Start with one** | Add a second only if the output still misses. Examples that do not change behaviour are cost with no return. |

## Still true

- **Put the long material at the top and the ask at the end.** Anthropic reports queries at
  the end improving response quality by up to 30% in their tests on complex multi-document
  inputs. *Confidence: vendor-internal.*
- **Ask for quotes before analysis** on long documents. It is the most reliable single
  anti-fabrication move that costs almost nothing.
- **Name the reader and the decision.** Nothing has changed here and it remains the fastest
  cure for GENERIC.
- **Ask for the adverse case before revealing your own view.** Sycophancy has not been solved.
- **Standing context belongs outside the prompt** - project instructions, a memory file, a
  skill - not repeated in every message.

## The one structural change

The centre of gravity has moved from prompt engineering to **context engineering**: what
material the model can see, in what order, and how much of it. This is exactly why this skill
issues a PROMPT-versus-CONTEXT verdict rather than a rewritten prompt. Two findings drive it:

1. **Long context degrades measurably.** Chroma's July 2025 study across 18 frontier models
   found every model degrading with input length; accuracy fell sharply when the relevant document sat in
   the middle positions of a multi-document context, and models lost ground on length alone
   after distractors were removed. Counterintuitively, coherent distractor text hurt more
   than shuffled text.
2. **Conflicting instructions now cost more than missing ones.** Current models attempt to
   reconcile contradictory rules rather than dropping one, which burns reasoning and
   destabilises output. Deleting one side of a contradiction is a stronger fix than adding
   clarification to both.

## What this means for a fix

Rank repairs: **delete, move, replace, supply, add.** An added line is the last resort. If
the fix you are about to write makes the prompt longer, it is one of three things: a
supply-the-material fix wearing the wrong clothes, a contradiction you have not found yet,
or - the one legitimate add - a gap in the source that the ask has to acknowledge, as in
"for any item the source does not support, write NOT IN SOURCE". Nothing deleted from a
prompt reaches a fact the material never contained.
