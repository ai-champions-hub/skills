# Sources

Every figure in SKILL.md traces to something below. Dates are the publication dates. Confidence
marks are mine. Re-check anything model-specific: the underlying systems change faster than the
papers about them.

## Contents

| Section | Covers | Confidence |
|---|---|---|
| The core finding: multi-turn conversations degrade | Laban et al. 2505.06120 - the 39% drop, the 16%/112% decomposition in section 6.2, the recap-vs-restart evidence | High on numbers, high on authority (ICLR 2026 Oral) |
| Recall degrades as context grows | Chroma context-rot report, 18 models, the ~300-token vs ~113k-token comparison | Medium-high |
| What compaction actually does | Anthropic's documented discard rule, and what ChatGPT, Copilot and Gemini do not publish | High for Claude, low elsewhere |
| Prior art, and where it stops | Three public handoff projects compared, the hop-marker rule they do not need, and the four additions this skill makes | High that the gaps exist |
| Contested, and used only weakly | The partial-document-read claim, why the visibility test is framed as a diagnostic | Low - do not lean on this |

## The core finding: multi-turn conversations degrade

**Laban, Hayashi, Zhou, Neville. "LLMs Get Lost In Multi-Turn Conversation."**
arXiv:2505.06120, submitted 9 May 2025. Accepted to ICLR 2026 and presented as an Oral on
23 April 2026 (https://iclr.cc/virtual/2026/oral/10009147, OpenReview VKGTGGcwl6). The arXiv
listing still shows no Comments field and no venue, so cite the venue from ICLR, not from arXiv.
https://arxiv.org/abs/2505.06120

- 200,000+ simulated conversations, six generation tasks, 15 open- and closed-weight models.
- Average **39% performance drop** when the same fully-specified task is revealed across several
  turns (SHARDED) instead of stated once (FULL). This one is in the abstract.
- Decomposed in **section 6.2, "Aptitude vs. Reliability Analysis"** (body, not the abstract):
  aptitude down ~**16%**, unreliability up ~**112%**. The models did not get worse at the task;
  they got much less consistent at it.
- Behavioural failures named in the paper: making assumptions in early turns, prematurely
  attempting a final answer, over-relying on an early wrong assumption, and **failing to
  recover** once a wrong turn is taken.
- Section 7.4, user-facing recommendation, quoted directly: *"If a conversation with an LLM did
  not lead to expected outcomes, starting a new conversation that repeats the same information
  might yield significantly better outcomes than continuing an ongoing conversation."*
- And: *"consolidating instruction requirements into a single instruction is an effective
  strategy to improve the model's aptitude and reliability."*
- Section 7.1, table 2: RECAP (one final turn restating everything) improved on SHARDED but
  stayed below the FULL and CONCAT baselines. SNOWBALL (turn-by-turn recapitulation) recovered
  roughly **15-20%** of the loss. **This is the evidence that recap-in-place is a partial fix
  and a clean restart is the stronger one.**

Confidence: high on the numbers - 200,000+ simulated conversations, 15 models across 8 families,
six tasks, and a decomposition the paper reports directly in section 6.2. High on authority: peer
reviewed, accepted to ICLR 2026 as an Oral. Checked against the ICLR 2026 programme on 8 August
2026.

## Recall degrades as context grows

**Hong, Troynikov, Huber. "Context Rot: How Increasing Input Tokens Impacts LLM Performance."**
Chroma technical report, 14 July 2025.
https://www.trychroma.com/research/context-rot (the older research.trychroma.com/context-rot
address 302-redirects here; checked 7 August 2026) · code: https://github.com/chroma-core/context-rot

- 18 models across Anthropic, OpenAI, Google and Alibaba.
- Performance degrades with input length **across all models**, including on trivial tasks.
- Degradation is faster when the question and the target passage share little vocabulary.
- Distractors compound: one distractor hurts, four hurt more, and the effect grows with length.
- Models did **better** on shuffled haystacks than on logically coherent ones, which is
  counter-intuitive and undercuts the assumption that a well-ordered long context is safe.
- On LongMemEval, a focused ~300-token prompt beat the full ~113k-token context on the same
  question, with the gap most pronounced on Claude models.

Confidence: high for the direction and the cross-model consistency. Medium for any single
number, since this is a vendor technical report rather than peer review, and the model versions
tested have since been superseded.

## What compaction actually does

**Anthropic, "Compaction," Claude platform documentation.**
https://platform.claude.com/docs/en/build-with-claude/compaction

- Compaction summarises older content into a compaction block. *"When the API receives a
  compaction block, all content blocks before it are ignored."*
- It is designed to extend a long session, not to preserve fidelity to particular instructions.
  There is no warning mechanism for information the summariser judged unimportant.

**Anthropic, "Effective context engineering for AI agents," 29 September 2025.**
https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents

- *"Good context engineering means finding the smallest possible set of high-signal tokens that
  maximize the likelihood of some desired outcome."* This is the principle the block's size
  budget implements.
- Context rot, defined: *"As the number of tokens in the context window increases, the model's
  ability to accurately recall information from that context decreases."*
- Attention budget: *"Every new token introduced depletes this budget by some amount."*
- On compaction risk: overly aggressive summarisation can eliminate subtle but critical context
  whose value only becomes apparent later. Preserve architectural decisions, unresolved
  problems and implementation details; discard redundant tool output.

Confidence: high. Primary vendor documentation for the platform in question.

## Prior art, and where it stops

Public handoff tooling is real and mostly good. It is also almost entirely written for coding
agents and for developers who have a repository to point at.

| Project | What it does well | What it does not do |
|---|---|---|
| `REMvisual/claude-handoff` | Eight sections; names "What We Tried" the most valuable section because failed approaches otherwise get rediscovered; chain-links successive handoffs; captures a snapshot before compaction fires | No verified-versus-assumed separation; no verbatim constraint rule; no visibility test; no statement of what was dropped |
| `sidorovanthon/handoff-prompt` | Hard ~300-token cap; references project context by path instead of inlining it; excludes empty sections | Coding-specific; no provenance tagging; no when-to-hand-off signals |
| `ykdojo/claude-code-tips` (skills/handoff) | Very short, writes HANDOFF.md, five clear sections including what did and did not work | No constraint capture, no corrections ledger, no provenance, no size discipline |

`REMvisual/claude-handoff` chain-links successive handoffs with a sequence number (verified on
the repository README, 7 August 2026: `HANDOFF_fix-auth_2026-03-17.md (seq 1)` through `(seq 3)`).
It has no provenance tags, so chaining costs it nothing. A skill that *does* tag has a problem
that repo does not: in conversation 2 the pasted block is a sentence the user typed, so every
ASSUMED line in it is eligible for VERIFIED on the next hop. That is why this skill carries the
tags forward unchanged and requires `(carried, hop N)`, and why the checker FAILs a VERIFIED
line whose basis points at an earlier block with no hop marker.

The four additions that are not in any of them, and that the research above argues for:

1. **Constraints carried verbatim.** RECAP restating everything still underperformed the FULL
   baseline. A paraphrase is a lossier RECAP.
2. **Verified separated from assumed.** The Laban failure mode is early assumptions hardening
   into apparent decisions. A handoff that does not mark them launders an assumption into a
   fact at the exact moment the audit trail is discarded.
3. **The corrections ledger and the deliberate-drops list.** Corrections are the first thing a
   summariser judges unimportant, and an undeclared drop is read as no drop.
4. **Open questions and contradictions carried explicitly.** A degraded thread loses unanswered
   questions first, and two incompatible instructions are a common cause of the thread going
   bad. Resolving a contradiction by recency hides the choice from the next session.

Confidence: high that these gaps exist as of August 2026. The projects are active; re-check
before claiming novelty.

## Contested, and used only weakly

The claim that uploaded documents are routinely read only in part, rather than in full,
circulates in practitioner writing and is contested by testers who find full extraction on
documents inside the prompt limit. No source good enough to cite is named here on purpose. The
mechanism varies by product: some interfaces put the whole file in context, some retrieve chunks,
and behaviour changes with file size and format.

This is why the visibility test in SKILL.md is framed as a diagnostic rather than a claim:
a failed test is strong evidence that material is not in view; a passed test is weak evidence
that it is.
