# Run The Research

> A question with something riding on it → a sourced dossier where every claim carries the words it came from.

## Install

```bash
npx skills add ai-champions-hub/skills --skill run-the-research
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/run-the-research/`](../skills/run-the-research) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

Needs live web access — the one skill here that will not run offline. Claude Cowork fans out across parallel agents on its own judgement, which is what this skill wants; everywhere else it runs the same five sweeps one after another.

## Context

A deep research run fails in a way that looks exactly like success: forty citations, fluent prose, and a third of the claims not actually present in the sources hanging off them. The model searched, skimmed the result snippets, and wrote the essay it already expected to write. Nothing in the output tells you that happened — the table looks the same either way, which is why you find out three weeks later, in front of someone who checked one of the links.

So the discipline here is not *search harder*. Every claim in the dossier traces to a passage someone actually opened and quoted word for word, with the URL, the period the claim covers and the date it was read. Anything that cannot do that is `[NOT FOUND]`, or it goes in *What we could not establish*, which is a real section of the deliverable rather than an apology. Reach for this when something is riding on the answer and you need a write-up a colleague can check, argue with or act on: a supplier before you sign, a market before you commit budget, a number someone quoted at you that nobody has traced.

## Instructions

The skill runs a fixed order and does not reorder it. It fixes the question and the stakes in one message — what decision this feeds, what would change your mind, when you need it — answering all three itself, marked `[assumed]`, so "go" is a complete reply. It writes the sweep plan before it searches, and shows it to you: five modalities and the queries each will run. It sweeps what the field asserts in its own vocabulary, the same question in the words of the people who disagree, primary documents such as registries and filings and court records, what has changed over time, and what practitioners say in forums and incident write-ups — each pass blind to the others' findings, fanned out across parallel agents where the host provides them and run sequentially, on the record, where it does not.

It opens the pages rather than trusting the snippets, puts conflicting sources side by side without resolving them, runs a completeness critic, and keeps going until two consecutive rounds add nothing new. The dossier is written to a file and linted with `scripts/check_dossier.py`, which fails the run on an uncited sentence in the short answer, a finding with no quote or no date, a row citing a search results page, or a coverage block that does not add up.

The package is the source of truth: `SKILL.md` for the evidence rules, `references/sweep-modalities.md` for the query patterns, `references/contamination.md` for a question that arrives with a view already in it, `references/worked-example.md` for four sweep plans from four different jobs. Read those, not this summary.

## Example

### Input

```
Our CTO wants to buy AI coding seats for all 60 engineers next quarter, on the
basis that they make people 30-50% faster. Before I sign that off, find out
what is actually known about whether AI coding assistants speed up experienced
developers working in codebases they already know. It goes to the board on the
12th, and I need something they can argue with — not a summary I have to vouch
for personally.
```

### Output

First a sweep plan, put in front of you before anything is searched, naming the five passes and the queries each will run. Then a file — `research-dossier-ai-coding-speed.md` — that lints clean:

```
# Research Dossier — Do AI coding assistants make experienced developers faster?
As of 19 August 2026 · 14 sources read · 5 modalities run

## The short answer
The evidence splits by who is measuring what (findings 1, 3, 4). Controlled trials on
experienced developers working in codebases they already know found no speed-up and in
one case a slow-down (findings 1, 2), while self-reported and vendor-measured studies
find large gains (findings 3, 4). No source in this sweep measured maintenance burden
beyond three months, which rests on the absence of evidence rather than on a finding
(see What we could not establish).

## Findings
| # | Finding | Source | Type | As of | Read | Quote |
|---|---|---|---|---|---|---|
| 1 | A randomised trial of experienced maintainers on their own repositories measured a slow-down, while the same developers believed they had sped up | https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/ | primary | July 2025 | 19 August 2026 | "developers took longer when using AI tooling, while self-reporting a speed-up" |
| 4 | Vendor productivity figures are measured on scoped benchmark tasks rather than maintenance work in existing codebases | https://github.com/resources/insights/activating-internal-ai-champions | promotional | 2025 | 19 August 2026 | "measured against a defined set of benchmark implementation tasks" |

## Coverage
Modalities run: Claim, Opponent, Record, Time, Practitioner. Rounds: 3.
Sources opened: 14 of 31 found.
Single-sourced findings: 1, 2, 3, 4, 5. Derived figures: none.
```

Between those sit a *Disagreements* table with both sides quoted and left standing, three entries under *What we could not establish*, and an *Integrity notes* line recording the two publisher pages that refused access and the vendor page carrying text addressed to automated readers. The full version of this dossier ships in the package as `assets/example-dossier.md`. Its source URLs are real, but its quoted passages — including the two above — are shortened and paraphrased for the fixture and must not be cited as verbatim. A real dossier quotes word for word.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
