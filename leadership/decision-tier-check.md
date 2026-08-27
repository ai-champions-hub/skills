# Decision Tier Check

> A task you are thinking of handing to AI → a dated ruling on which stages it may enter and who checks the output.

## Install

```bash
npx skills add ai-champions-hub/skills --skill decision-tier-check
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/decision-tier-check/`](../skills/decision-tier-check) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

"Should we use AI for this?" has no answer, because automation applies to stages rather than to whole tasks. A model can gather, analyse and draft work whose final selection still has to be a person's. "At which stage, and who catches the error?" does have an answer, and that is the ruling this skill issues — one task at a time, on four questions asked before anyone says what they are hoping for.

Left unasked, the question gets settled by enthusiasm, or by whoever in the room is most senior. The cost of a fluent wrong answer lands on the recipient rather than the sender, so the sender rarely finds out the routing was wrong. And a year later, when someone asks why AI was used on that piece of work and who checked it before it went out, there is nothing to point at. A ruling that names the stage, the checker and the source is the thing you point at.

## Instructions

The package is the source of truth: [`skills/decision-tier-check/SKILL.md`](../skills/decision-tier-check/SKILL.md) and the `references/` files beside it carry the full instructions, and this page is a description of them rather than a copy.

When it runs, the skill restates the task in one sentence and names the deliverable, saying first if the task is impossible as stated. It then asks four questions: is the output checkable against something that is not the model and not your own impression, what does undoing it cost once it has left your hands, are the targets named or only described, and who pays if it comes back fluent and wrong. What you were hoping for is asked afterwards and recorded, so it cannot steer the routing.

The four answers go into a small YAML file, and `scripts/tier_check.py` routes them on fixed, ordered rules — asked in prose, a model drifts towards yes. Out comes one mode and one rule id, no score: do it yourself, AI while you watch, AI behind a named check gate, or do not automate. Six hard stops override the four answers, among them payments and identity checks, licensed conclusions, and client data in a tool with no enterprise agreement. The script refuses an answers file with an unexplained answer, a gate whose source is "memory" or "the output itself", or `decide` in the list of stages. Where the mode is a refusal, the ruling names the largest safe fragment and what that leaves out.

## Example

### Input

```
We're replacing our project-management tool. I want to give the assistant the four
vendor proposals and our requirements list and have it build a comparison grid —
price, service levels, data migration — so we can cut it to two finalists. Our ops
manager is running the selection and the COO signs off the shortlist. Is that a
reasonable thing to let AI do, and does someone need to check it?
```

### Output

The four questions are asked first, then the router runs. Condensed:

```
# AI tier ruling - Build a comparison grid of four project-management tools against our stated requirements

Issued 2026-08-07. Decided by Chief Operating Officer. Requested by Operations Manager.

**Record line**

> AI tier ruling 2026-08-07: "Build a comparison grid of four project-management
> tools against our stated requirements" routed to GATE (AI with a named check
> gate), rule R5 (undoing it is expensive or a wrong answer is material). AI may
> enter gather, analyse, draft; no other stage is authorised, including any the
> task line implies. Gate: Chief Operating Officer checks each price,
> service-level and data-migration cell against the cited page of that vendor's
> proposal, looking for terms softened or merged across vendors, against the four
> original proposals and the 12 June requirements list. Decided by Chief Operating
> Officer. Re-check by 2027-02-03 or on any model, vendor or answer change.

## The four answers

| Question | Verdict | What was stated |
|---|---|---|
| Checkable - does a test exist that is not the model itself | mechanical | every cell cites the proposal page it came from |
| Reversible - what it costs to undo once it has left your hands | costly | a migration and a quarter of retraining to undo |
| Specified - are the actual targets named or only described | named | four vendor proposals, requirements list of 12 June |
| Cost of a plausible-but-wrong answer nobody catches | material | a misread service level sends the wrong vendor through |
```

A gate is four things, and the script rejects anything short of them: a role, a specific check naming the error class it catches, a named source, and authority. The fifth test is the one people skip: whether this person could independently reach the answer. Someone who cannot detect the error class is a witness, not a gate, and the ruling is NO-AI rather than GATE. The authority row prints what the requester actually said about whether the work waits while the checker's no stands; it asserts nothing about authority it was not told. Three sections are left for you to write before anyone sees the ruling: the position on record, the strongest objection to it, and where the record lives.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
