# Research Brief

> A research job worth half an hour of a deep research mode → the brief you paste in, plus separate criteria for judging what comes back.

## Install

```bash
npx skills add ai-champions-hub/skills --skill research-brief
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/research-brief/`](../skills/research-brief) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

A topic buys you a summary; a decision buys you findings. Hand a research mode "the competitor landscape" and it returns the consensus, which is the one thing you could have guessed for free. Words like overview, key trends and best practices are instructions to do exactly that. The work that decides what comes back happens in the half hour before the run, not in the reading afterwards — and most of that half hour goes on things nobody thinks to write down: what would change your mind, what you already know and do not want sold back to you, which sources you distrust and why.

The other failure is quieter. Criteria written after the report lands are not criteria — you read it, then decide what mattered, which is how forty citations and fluent prose pass as thoroughness. And almost no brief tests whether its question can come back negative at all. "What benefits does the challenger provide?" and "What ROI can we expect from switching?" share no vocabulary and both buy the same hour of advocacy, so no word list catches them. Until you have written down what a truthful answer you did not want would say, nobody has checked that the question can disappoint you.

## Instructions

When it runs, the skill interviews you in a fixed order: the decision, the decider and the date first; then what would change your mind, asked before your current lean, so the brief is not shaped around a position it has already heard; then one sentence saying what a truthful answer you did not want would say; then what you already know and which sources you trust or distrust, with reasons. It picks one of four brief shapes — market, entity, technical, options — and asks that shape's extra questions.

Before it shows you anything it states one objection to your question, in one line. Then a gate refuses to write a brief for a topic wearing decision words, or for a question nobody has tested for a negative answer, and each refusal code is an interview question that has not been answered rather than something to edit past. Where there genuinely is no decision yet, the brief prints an EXPLORATORY banner saying the run returns a survey and is not diligence.

The package is the source of truth. Read [`skills/research-brief/SKILL.md`](../skills/research-brief/SKILL.md) for the full instructions, the gate codes and the output template.

## Example

### Input

```
Set up a deep research run for me. Our customer-survey platform contract rolls
on 13 November and we have to decide whether to renew with the incumbent or move
to the challenger. Head of insights signs it off with the ops lead, and I want
the report back by 30 October. I think the challenger is better and the
migration is what will kill us. We already know both vendors' list pricing, our
seat count, and which integrations each one advertises, so don't spend the run
on that. I'll be pasting the brief into Claude.
```

### Output

It asks for the missing answers — what would change your mind, what a truthful answer you did not want would say, trusted and distrusted sources with reasons, length, audience, the sentence you need to be able to say afterwards — then states one objection before showing the documents. Two files come back.

The brief, eleven sections, ready to paste:

```
## QUESTION
What evidence exists that teams of our size lose response rates or historical
data when they switch survey platforms, and which of those failure modes applies
to the challenger?

A negative answer - the truthful one the requester does not want - would say: No
comparable team has published what actually broke on migration, so the switching
risk cannot be sized from evidence and we would be deciding blind.
```

It closes with an output contract you copy into the run verbatim: locators on every claim, the date each figure's data was collected, disagreements left standing, [NOT FOUND] rather than a guess, and two mandatory closing sections — what could not be found, and a source-quality note.

The criteria are a separate document you keep back, seventeen rows here: twelve standing criteria, one per mind-changer, one for the options comparison, one for the answer you said you did not want, each with how you check it, plus kill criteria that fail the run on their own.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
