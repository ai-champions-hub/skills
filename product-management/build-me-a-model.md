# Build Me a Model

> Numbers to project forward → a working Excel model where every input is a labelled cell and every calculation is a live formula.

## Install

```bash
npx skills add ai-champions-hub/skills --skill build-me-a-model
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/build-me-a-model/`](../skills/build-me-a-model) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

Arithmetic done in a chat window is dead on arrival. Change one assumption and you have to come back and ask again, and nobody else can see how the answer was reached. A model is a file that still answers correctly after the numbers move, and that only holds if no result is ever typed in: every input a labelled cell, every calculation a formula over it. The difference shows up the first time someone disagrees with you, because a table of numbers can only be defended by the person who produced it.

Two things go wrong without this. The first is the frozen answer — a plausible figure in a chat log that nobody can re-run, so the question gets asked again from scratch every month. The second is quieter and worse. A brief can hand you a budget, a cost per acquisition and a customer target that contradict each other by a third while every number in the set is sourced, confidently rated and honestly labelled: 560,000 of spend at 180 an acquisition buys 3,111 customers, not the 4,600 the plan states. Nothing that guards against invented figures catches that, so the model builds clean and goes to whoever signs it off asserting a target its own arithmetic denies.

## Instructions

It interviews you one assumption at a time — the value, where it came from, how confident you are, how often it changes — and stops at the four to eight the answer actually turns on rather than working through thirty. Confidence is not filler: the two assumptions you were least sure about become the axes of the what-if grid, and it confirms the pair with you before building.

Then it reads the whole set back and looks for quantities you have supplied twice over — a price, a yield and an income; a headcount, a cost per head and a payroll total — and makes you say which one is the input and which is the consequence. That decision is written into the spec, and the build refuses to write a file at all when a pair disagrees and no decision has been recorded. It will not invent a number to fill a gap; a figure you cannot source ships shaded amber and flagged UNSOURCED rather than quietly cited.

What lands is one `.xlsx` with four sheets: Assumptions, Calculation (no typed values on it at all), a two-way Sensitivity grid that recalculates rather than sitting there as a snapshot, and Notes carrying the sources, the cross-checks, every formula as written and seven checks to run before you rely on any of it. It runs two of the seven for you, including changing an assumption in a scratch copy and confirming the answers moved with it.

The package is the source of truth — the full instructions, the spec fields, the formula language, the copy-pasteable blocks and what each build error means are in [`skills/build-me-a-model/`](../skills/build-me-a-model/). This page only summarises them.

## Example

### Input

```
Build me a model for a new service line. I need to know whether it pays for
itself in five years.

300 customers in year one, off the pilot waitlist export dated 30 June 2026 —
that one I trust. Growth, call it 18 percent a year, but that is a feel,
nothing behind it. Revenue per customer 2,400 from the 2026 price sheet;
pricing is under review so I am only medium on that. Gross margin 0.62 from
the 2025 unit economics review, page 4 — medium too, and it is the one
finance will argue about. Team cost 480,000 in year one from the approved
headcount plan, growing 4 percent a year per the merit budget. Setup is a
250,000 one-off, three vendor quotes from May 2026.
```

### Output

It fills the gaps in the interview — source, confidence and change frequency for anything handed over without them — and confirms the two axes before building. Growth is the only low-confidence input. Gross margin comes out of the four you rated medium, because you named it as the one finance will argue about, and the handover says which three it left off the grid. Read back as a set, nothing here is derived twice, so the spec records `cross_checks: []` to show the question was asked.

Then the build:

```
Model written: /path/to/new-service-line.xlsx
  sheets       : Assumptions, Calculation, Sensitivity, Notes
  assumptions  : 8 named cells
  calculation  : 5 rows x 5 period(s), all formulas
  outputs      : 3
  base case (computed from the saved formulas):
    Cumulative profit after five years: 343,804 USD
    Revenue in the final year: 1,395,920 USD
    Gross profit as a multiple of all costs: 1.12 multiple
  sensitivity  : 5 x 5 live grid, range -695,339 to 1,696,403
                 boxed centre cell = base case (343,804), checked
                 each grid cell inlines the whole model: 696 characters of the 8,000 allowed
  live check   : Customers in year 1 changed from 300.00 to 330.00 in a scratch copy and
                 Cumulative profit after five years moved from 343,804 to 663,168, and the
                 grid moved with it
                 (Notes sheet check 2, performed on the saved file; the file handed over is unchanged)
  UNSOURCED (flagged amber in the workbook and listed on Notes): customer_growth
  warning: assumption 'customer_growth' has no source and is flagged in the workbook.
```

Year one is a loss of 33,600, earned back over years three to five — visible only because the periods are laid out. The grid is the real deliverable: the five-year answer swings from minus 695,000 to plus 1.7 million across those two inputs, one of which came from nowhere. That is a more honest brief than "the model shows 344,000". Open the file, change revenue per customer from 2,400 to 2,600, and cumulative profit becomes 609,941 with all twenty-five grid cells following it. Nothing needs rebuilding.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
