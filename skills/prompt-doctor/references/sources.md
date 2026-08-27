# Sources

Retrieved August 2026. Vendor guidance pages change without notice; re-check before citing a
specific sentence. Where a claim rests on a vendor's own unpublished testing it is marked.

## Vendor prompting guidance

| Source | Date | Used for |
|---|---|---|
| Anthropic, *Prompting best practices*, platform docs. https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices | current as of Aug 2026 | Dial back CRITICAL/YOU MUST emphasis; remove self-verification instructions on Opus 5; prefer general instructions over prescriptive steps; long data at the top, query at the end (up to 30% quality gain, vendor-internal); ground responses in quotes; positive instead of negative instruction |
| Anthropic, *Best practices for prompt engineering for 2026*, blog. https://claude.com/blog/best-practices-for-prompt-engineering | published 10 Nov 2025 | XML tags largely unnecessary for structure; do not over-constrain a role; start one-shot; "longer, more complex prompts are NOT always better"; prompting converging with context engineering |
| Anthropic, *Claude 4 best practices*. https://docs.claude.com/en/docs/build-with-claude/prompt-engineering/claude-4-best-practices | 2025-2026 | Explicit-instruction guidance for the 4.x generation, useful when a user's prompt was written against it |
| OpenAI, *GPT-5.6 prompting guidance*, reported by Decrypt. https://decrypt.co/373439/openai-new-gpt-5-6-prompt-guide-chatgpt | 13 Jul 2026 | Lean prompts: 10-15% evaluation gain, 41-66% token reduction, 33-67% cost reduction (**OpenAI internal testing, unreplicated**); "conflicting rules can create more instability than missing detail"; absolute steering language now discouraged |
| OpenAI, *GPT-5.5 prompting guide*, summarised by Simon Willison. https://simonwillison.net/2026/apr/25/gpt-5-5-prompting-guide/ | 25 Apr 2026 | Treat a new model family as something to tune for, not a drop-in replacement; start from the smallest prompt that preserves the contract |
| OpenAI, *GPT-5 prompting guide*, cookbook. https://developers.openai.com/cookbook/examples/gpt-5/gpt-5_prompting_guide | 7 Aug 2025 | The earlier baseline a lot of circulating advice was written against |

## Long context and retrieval

| Source | Date | Used for |
|---|---|---|
| Chroma, *Context Rot: How Increasing Input Tokens Impacts LLM Performance*. https://www.trychroma.com/research/context-rot | published 14 Jul 2025; popularised by a secondary write-up at particula.tech, 23 Apr 2026 | 18 frontier models across their advertised context windows; every model degraded with input length; retrieval was best when the needed passage sat near the start of the sequence and worst in the middle; coherent distractor text hurt more than shuffled. *Single vendor study, and the models tested (GPT-4.1, Claude 4, Gemini 2.5, Qwen3) are a generation old - cite the direction, not a figure. The widely repeated "30+ percentage points at positions 5-15 of 20" and "7.9% from length alone" come from the secondary write-up, not from Chroma's report; do not attribute them to Chroma.* |

## Sycophancy

| Source | Date | Used for |
|---|---|---|
| *ELEPHANT: Measuring and understanding social sycophancy in LLMs*, arXiv 2505.13995. https://arxiv.org/abs/2505.13995 | May 2025 | Models affirm user framing at rates above human comparators. **Exact percentages contested across benchmark versions - cite the direction, not a figure.** |
| *"Check My Work?"*, arXiv 2506.10297. https://arxiv.org/html/2506.10297v1 | Jun 2025 | Answer reversal under user pushback |
| Greg Kammerer, CFO, 61 Holdings, Family Wealth Report Fintech Forum, NYC | 13 Apr 2026 | *"AI just wants to be like a Golden Retriever and bring you back what will make you happy."* |

## Consequences in professional work - what is documented, and what is illustrative

| Source | Date | Used for |
|---|---|---|
| *3 AI governance failures in financial advisory*, Advisor Perspectives. https://www.advisorperspectives.com/articles/2026/06/24/3-ai-governance-failures-financial-advisory-what-file-needs-show | 24 Jun 2026 | The AMT crossover illustration - **the author states all three scenarios are hypothetical, not descriptions of actual firms or proceedings**; cite as an illustration of the exposure, never as a case; *"the meeting notes contain a number with no derivation"*; the unreproducible record |
| Deloitte Australia, report for the Department of Employment and Workplace Relations - withdrawn, reissued and partially refunded in Oct 2025 after AI-fabricated content was found | Oct 2025 | Fabricated academic citations, invented quotes attributed to real named scholars, a non-existent court judgment reference |
| VibeQuant, *I tested the 12 prompts that replace analysts*. https://vibequant.substack.com/p/i-tested-the-12-prompts-that-replace | 2026 | 12 viral prompts run against a real company: no A grades, one F. The F recommended IPO pricing strategy for a company public since 1999 and never rejected the premise. *"Looking like analyst work is not the same as being analyst-grade under scrutiny."* Supports the TASK FIT verdict |

## Existing tools in this space, and what they do not do

| Tool | What it is | Gap this skill fills |
|---|---|---|
| Anthropic Console prompt improver. https://www.anthropic.com/news/prompt-improver | Rewrites a prompt in the Console, adding chain-of-thought scaffolding, examples and XML structure | Takes the prompt only. With no failing output to attribute, it applies every technique at once and returns a longer prompt - the habit current guidance says to break |
| `severity1/claude-code-prompt-improver`. https://github.com/severity1/claude-code-prompt-improver | Hook that injects clarifying questions when a Claude Code prompt is vague | Operates before the failure, inside one IDE, on prompts only. Explicitly does not diagnose output failures |
| `HowieHwong/ProbeLLM`. https://github.com/HowieHwong/ProbeLLM | Research toolkit for principled diagnosis of model failures | Researcher-facing, requires running experiments, not a workflow a non-technical user can execute on one bad answer |
| `AgentDebugX`, arXiv 2607.18754. https://arxiv.org/html/2607.18754v1 | Failure observability and attribution for agent traces | Agent trajectories, engineering audience, not single-turn prompt-and-answer |

**The gap, stated plainly:** every public tool found either rewrites a prompt without seeing
what it produced, or analyses model failures for engineers with logs. Nothing found takes the
prompt and the failing answer together, attributes the failure to a named span, and issues a
prompt-versus-context verdict. That verdict is the load-bearing part, because the two fixes
are opposites and the common assumption - bad output means bad prompt - is wrong often enough
to matter.

## What is not sourced

The eight-class taxonomy is this skill's own construction, assembled from the failure
patterns above. It is not a published framework and should not be cited as one. Its claim is
usefulness in triage, not completeness: a failure that fits none of the eight should be
reported as unclassified rather than forced into the nearest box.
