---
name: build-me-a-model
description: "Use this skill when someone wants numbers projected forward and a spreadsheet they can keep using: build me a model, forecast next year, project this out, run the numbers, what happens if we raise the price or lose two people, budget for next year, cost out the grant, how long does the money last, when does this pay for itself. Interviews for every assumption, reconciles the ones that determine each other, then produces one Excel file where every input is a labelled cell you can change, every calculation is a live formula, a what-if grid shows how the answer moves across the two numbers nobody was sure about, and a Notes sheet flags anything unsourced. Handles months, quarters or years and loan schedules; it cannot compute IRR or NPV. Prefer it over arithmetic in chat, which hardcodes the answer. Do NOT use when the spreadsheet already exists and needs reading or auditing (spreadsheet-interrogation), or when the deliverable is a clickable HTML calculator (make-me-a-tool) or dashboard (dashboard-this)."
license: MIT
compatibility: "Needs code execution and file creation. Python 3 with openpyxl and PyYAML, both preinstalled. No network access required."
metadata:
  summary: "A working spreadsheet with live formulas and a what-if grid, not a number in chat."
  runtime: code+packages
---

# Build me a model

A model is not a table of numbers, it is a file that still answers correctly after the numbers change. So no cell on the Calculation sheet holds a typed value: every input is a named cell on the Assumptions sheet, and every calculation is an Excel formula over those names. Change one assumption and the whole workbook, sensitivity grid included, moves.

What people bring to it: next year's channel budget, with cost per acquisition and win rate as the two numbers the CMO will argue about; a studio's team plan of headcount, day rates, tooling seats and utilisation; a three-year grant budget of consumables per sample, sequencing runs and salaries; a staffing model of monthly volume, units per person per shift and attrition; a five-year plan for a new service line. Different words, identical machinery: the drivers someone gave you, one per row, one column per month or quarter or year, and a file that still answers when one of them changes.

> This needs code execution and file creation. Without it there is no .xlsx; say so and stop rather than substituting a markdown table of numbers, which is the exact failure this skill exists to prevent.
> All script and file paths below are relative to this skill's own directory. Resolve them against the skill directory, not the current working directory.

## What it produces

One `.xlsx` file with four sheets, in this order.

| Sheet | Contents |
|---|---|
| Assumptions | One row per input: label, value, unit, where it came from, confidence, how often it changes, sourced or UNSOURCED, and the name used in formulas. Every value cell gets an Excel defined name. Unsourced values are shaded amber and carry a cell comment. |
| Calculation | One row per line item, one column per period. Every cell is a formula referencing assumption names or other rows. Outputs sit in a block at the bottom. No number is typed on this sheet. |
| Sensitivity | A two-way grid of the headline output across two assumptions. Every cell is a live formula, not a snapshot. The base row and column are shaded green; the cell where they cross is boxed, bold and darker, and must equal the base case exactly. |
| Notes | Source, confidence and change frequency for every assumption; a list of unsourced ones; the cross-checks; the structural numbers allowed inside formulas; every formula as written; and seven checks to run before relying on the model. |

### What it can and cannot compute

Read this out to the user before the interview, not after. Half of it is the answer to "why is the number I actually need not in here".

**It does compute.** Any per-period arithmetic: a driver that grows, a price times a volume, a margin, headcount and what it costs, a cost per sample or per unit or per lead, utilisation, attrition, cash that rolls forward from one period into the next, a balance that pays down. Headline figures aggregate across periods with `sum`, `average`, `first`, `last`, and `min`/`max` of a whole row, which is how you name the period that binds rather than an end of the series: `min(cash_balance)` is the month the account runs thinnest, `max(headcount)` the peak the office has to seat, `min(capacity_headroom)` the week the line cannot take another order. Loans are supported too, including interest-only for the first years and then amortising — the copy-pasteable block for that is in [spec-format.md](references/spec-format.md#a-debt-block-copy-pasteable), and it is the one section to skip outright when nothing in the model is borrowed.

**It does not compute IRR, XIRR, NPV or anything else that needs iteration**, and it cannot be made to. Most planning questions never ask for one: totals, cost per unit, margin, break-even, coverage, multiples and a payback you read across a cumulative row are all expressible. But if this file is going somewhere that opens with IRR — an investment committee, a lender, a fund board pack — say so now, because someone will have to compute it elsewhere. That is a scope decision, not a detail to discover halfway through writing the spec.

**One formula per row, applied to every period. There is no `if()`.** Anything that starts, stops or switches partway through — a hire who starts in month 7, a campaign that runs only Q2 and Q3, a grant that ends mid-year, an instrument that comes online in year 2, a loan that stops being interest-only — is two extra rows: a period counter and a 1/0 flag keyed off an assumption, then multiply. Both are copy-pasteable from [a term that switches on or off partway through](references/spec-format.md#a-term-that-switches-on-or-off-partway-through), which is four lines of YAML and the most common thing people need. A branch that is a choice the user makes rather than a date is an assumption, and belongs on the Assumptions sheet.

**A break-even *date* is not directly expressible, and it is the most common thing people ask for.** "When can I afford it", "when does this pay for itself", "how long before we are covered". Without `if()` there is no formula for "the first month profit turns positive", so the naive answer is a month you read off a row and say out loud — which is exactly the number that does not survive the user changing an assumption. Do not leave it there: a flag row counted across the periods puts the answer in the file, live. That is [counting the periods until something turns](references/spec-format.md#counting-the-periods-until-something-turns), four lines of YAML, with the three conditions it holds under. Read it whenever the question has "when" in it.

**The sensitivity grid inlines the entire model into each of its cells**, so the deepest output on a long model can exceed Excel's 8,192-character formula limit and the build stops with the count. Depth of the formula chain decides this, not the number of periods, so there is no period count that is safe in the abstract: **run `--check` and read the size it prints** — every build and check reports `each grid cell inlines the whole model: N characters of the 8,000 allowed`. On the debt block, the deepest output (`equity_multiple`) sensitises to six periods and is refused at seven, while shallower outputs still grid at ten. An output that spans the periods — `min(cash_balance)`, `sum(profit)` — costs roughly the periods times what a single-period one does, so the binding-period headline this page asks for below is also the expensive shape. If the build does refuse, it measures the model's other outputs on the same two axes and names the ones that fit: put one of those on the grid and report the binding period as the headline. Do that before choosing a hold length, not after: choosing the grid output is a real choice on a long model, not a formality.

## How to build one

### 1. Interview first. Do not start writing the spec until this is done.

Ask what single number the model exists to produce. Then, for **every** assumption, get four things. Ask them together, one assumption at a time. Most useful models rest on four to eight assumptions rather than thirty — the ones the answer actually turns on — so ask for those and stop. A model is easy to add a row to later and hard to sit through.

1. **The value.** The number and its unit.
2. **Where it came from.** A document, a statement, a quote, a person, or nothing. "Nothing" is an acceptable answer and must be recorded as such.
3. **How confident they are.** low, medium or high.
4. **How often it changes.** Monthly, quarterly, annually, one-off.

Question 3 is not conversational filler. **The two lowest-confidence assumptions become the axes of the sensitivity table.** Say so while asking, and confirm the two before building.

If the user hands you a number you did not ask for, still ask questions 2 to 4. If they cannot source it, leave `source: ""` in the spec so the workbook flags it.

**When the headline and the axes do not meet.** The number the user asks for is often a static ratio — how many accounts cover a hire, how many units cover the fixed cost — and a ratio ignores the ramp entirely, so it does not move when the assumption the whole plan turns on moves. Gridding it anyway prints five identical rows and calls them an analysis; the build refuses that pairing and says which outputs the axis does reach. The way out is to **split them**: put an output both axes move on the grid — a period figure, a cumulative total, the month-12 result — and report the static headline on its own. Two numbers in the handover is the honest shape of that answer. Say which is which, and say that the grid varies the second one.

Three things settle the axes, in this order. Only assumptions the **gridded output actually depends on** are candidates, which is why a figure carried purely as the `stated:` side of a cross-check is never an axis — the model is deliberately not driven by it. Among those, the two the user was least confident about. Where three or more tie at the same confidence, any two of them are defensible: pick the two the user would most want to see moved, and say in the handover which you picked and what you left out.

### 1b. Reconcile the assumptions against each other before you build

The interview above takes one assumption at a time and never asks whether the set holds together. Do that now, once, before any of it goes into a spec.

Read the collected assumptions back and find every quantity that can be derived two ways. Compute both. Then put the pair to the user and **make them say which one is the input and which one is the consequence.**

Where they hide:

- a price, a yield and an income — any two determine the third
- a headcount, a cost per head and a total payroll
- a volume, a price and a revenue target
- a market size, a share and a customer count
- a headline growth rate sitting next to a build-up that implies a different one

This is not a rounding exercise. A brief that hands over a budget, a cost per acquisition and a customer target can contradict itself by a third: 560,000 of spend at 180 an acquisition buys 3,111 customers, not the 4,600 the plan states. Every number in that set is sourced, confidently rated and honestly labelled. Every guard rail elsewhere in this skill points at fabrication. None of them point at contradiction, so that model builds clean, passes every check on the Notes sheet, and goes to whoever has to sign it off asserting a target its own arithmetic denies.

Write the outcome into the spec as `cross_checks:`, one entry per pair, each with the losing figure recorded as `stated:` and the decision recorded in `resolution:`. The builder writes both derivations onto the workbook as live formulas and their difference, so the comparison survives every later edit, and **it refuses to write the file at all when a pair disagrees by more than its tolerance and no decision has been recorded.** If nothing in the model is over-determined, write `cross_checks: []` and say so; leaving the section out produces a warning, because "I checked and there was nothing" and "I did not check" are different answers.

### 2. Write the spec

Copy the starter and edit it. Every field, the formula language and each error message are in [spec-format.md](references/spec-format.md); a filled-in spec with the interview behind it is in [worked-example.md](references/worked-example.md).

```yaml
model:
  title: New service line, five-year plan
  currency: USD
  periods: [Year 1, Year 2, Year 3, Year 4, Year 5]
structural_literals: [1]          # the 1 in (1 + growth). Nothing else may be typed in a formula.
assumptions:
  - name: customers_year1         # becomes the Excel defined name
    label: Customers in year 1
    value: 300
    unit: customers
    format: integer               # integer, money, percent, number, multiple
    source: Pilot waitlist export, 30 June 2026
    confidence: high              # low, medium, high
    changes: annually
calculations:
  - name: customers
    label: Customers
    first_formula: customers_year1                # first period has no previous period
    formula: prev(customers)*(1+customer_growth)  # written over names, never cell refs
outputs:
  - name: cumulative_profit
    label: Cumulative profit after five years
    format: money
    formula: sum(operating_profit)-one_off_setup
cross_checks:                     # from step 1b. [] if nothing is over-determined
  - label: Year 1 revenue, built up against the budget line
    derived: first(revenue)
    stated: budgeted_revenue_year1  # an assumption, entered above like any other
    tolerance: 0.02
    resolution: The build-up is the input; the budget line agrees with it.
sensitivity:
  output: cumulative_profit
  rows: {assumption: customer_growth, pct: [-50, -25, 0, 25, 50]}
  cols: {assumption: gross_margin, values: [0.50, 0.56, 0.62, 0.68, 0.74]}
```

Formulas use `+ - * / ^ ( )`, the names you defined, and `prev() sum() average() first() last() min() max() abs() round()` (the same nine are `PERIOD_FUNCS` and `SCALAR_FUNCS` in `scripts/build_model.py` — grep the skill before changing them). In an output, `min(row)` and `max(row)` take one row name and return its worst or best period: `min(dscr)` is the covenant test, `min(cash_flow)` the deepest deficit year. Any formula containing a comma must be quoted in the YAML, or it splits at the comma and half of it disappears without an error.

### 3. Build it

The working directory is the project directory, not this skill's, so `python3 scripts/build_model.py` will not resolve. **Substitute the absolute path of this SKILL.md's own directory for `SKILL_DIR` before running.** If you do not know it, find it first and read what comes back before running anything else.

```bash
# Try the usual locations first. This returns instantly, and prints absolute paths
# even for the candidates written relative to the working directory.
for d in ~/.claude/skills/build-me-a-model .claude/skills/build-me-a-model \
         ./skills/build-me-a-model ~/.config/claude/skills/build-me-a-model; do
  if [ -d "$d" ]; then (cd "$d" && pwd); fi
done
```

One line back is `SKILL_DIR` and you are done — go straight to the build below. Use the line as printed: it is absolute, which matters because the working directory can change between commands. Nothing back, then search:

```bash
# This prints nothing while it runs. Twenty seconds on a plain home directory, and
# minutes if yours holds a cloud-synced folder (Dropbox, iCloud, OneDrive), because
# the search pulls placeholder files down as it goes. It is not stuck. If that is
# your machine, narrow it to the folder you keep skills in rather than waiting.
find ~ /home /mnt /root /opt -name build_model.py -path '*build-me-a-model*' 2>/dev/null
```

Strip `/scripts/build_model.py` off that line and it is `SKILL_DIR`. More than one line back from either command means there are two copies of the skill on this machine, and which one to use is a question for the user, not a coin toss. No lines back, same question.

```bash
SKILL_DIR=/absolute/path/from/the/line/above
python3 "$SKILL_DIR/scripts/build_model.py" --spec ./model-spec.yaml --check
python3 "$SKILL_DIR/scripts/build_model.py" --spec ./model-spec.yaml --out ./new-service-line.xlsx
```

| command | what it does |
|---|---|
| `build_model.py --example-spec ./model-spec.yaml` | Writes a commented starter spec you edit. It refuses a path that already holds a file, so a second run cannot replace the spec the interview went into. |
| `build_model.py --spec ./model-spec.yaml --check` | Dry run: builds and evaluates in a scratch directory, prints everything the real build prints, writes no file. Use it as the loop while writing the spec. |
| `build_model.py --spec ./model-spec.yaml --out ./model.xlsx` | Builds the workbook. Prints the base-case outputs and the sensitivity range, read back out of the saved file, and names every unsourced assumption. |
| `build_model.py --verify` | Builds a fixture, the shipped example and the copy-pasteable blocks from spec-format.md, reopens them all, and asserts the formulas evaluate to the documented answers. Run this if anything looks wrong. |

The answers it checks against live in the script, not in the pages that print them:
`DOCUMENTED` holds the [worked-example.md](references/worked-example.md) figures,
`BREAKEVEN_ANSWER` the 4.0 periods of top-up one of spec-format.md's two
`<!-- verified-block: -->` blocks must still count, and `DOC_CEILING` and `DOC_REFUSED_AT`
the sensitivity-ceiling period counts quoted above. `--verify` never reads this file, so
an edit to those numbers here goes uncaught.

**Run `--check` before you run the build.** A spec is written blind against an unfamiliar formula language, and the first run of a long one rarely lands. `--check` gives you every refusal, every warning, the base case, the grid range and the size of a grid cell without producing a file anyone might mistake for the deliverable. Iterate there, then build once with `--out`.

The workbook is written to a staging file, reopened and evaluated first. It only appears at `--out` once it evaluates cleanly, so **a failed run never leaves a broken .xlsx on disk.**

It refuses to build, with a stated reason and a non-zero exit, when a formula names something undefined, when references form a circle, when a sensitivity axis is not an assumption, when an assumption is not a number, when `prev()` is used in the first period without a `first_formula`, when an output names a per-period row without saying which period, when any undeclared literal appears in a formula, when the model divides by zero, when a `pct:` axis varies an assumption whose value is 0, when a sensitivity axis varies an assumption the gridded output does not depend on, when the spec repeats a key, when a `first_formula` ignores period-varying terms its own recurring formula obeys, when a declared cross-check does not reconcile and no decision has been recorded, and when the spec file is not UTF-8 text. **Fix the spec. Do not work around the error by pasting a value.**

**A clean build proves the formulas evaluate, not that they are right.** An off-by-one range or a row wired to the wrong assumption produces a workbook that opens perfectly and is wrong. The seven checks on the Notes sheet are what validate it, starting with the boxed centre cell of the sensitivity grid: if it does not equal the base case, the grid is computing a different model. The build performs two of the seven for you and prints what it found — the centre cell against the base case, and check 2, which changes an assumption in a scratch copy and confirms the outputs and the grid move with it. The rest need the file open in Excel or Sheets, and the Notes sheet says which of those belong to you and which belong to the person you hand it to.

### 4. Hand it over

Report, in this order: the file path; the base-case answer; the range the sensitivity grid spans and which two assumptions it varies; the headline output if it is a different number from the one on the grid, with one sentence on why they differ; every cross-check, with both derivations and which one the model is driven by; every unsourced assumption by name; and every warning the build printed, quoted in the words it printed them. A warning nobody reads did nothing, and the percentage warning in particular sits below a confident base case that is a hundred times too big.

Quote the warnings, not the section headings around them: a cross-check the user has already settled prints as a gap carried with the decision recorded, and it is that line the user needs, in those words. Add the live check the build ran — which assumption it changed and what moved — because it is the evidence that this is a model rather than a table, in a form the user can repeat.

Then tell the user the one thing that makes this different from a table: change any blue cell on the Assumptions sheet and the whole workbook, sensitivity grid included, recalculates. Name the exception where the model has one: an axis given as absolute `values:` holds the values it was built with, so changing that assumption moves the base case and leaves the grid where it is until the model is rebuilt.

Last, tell them which of the seven Notes checks are theirs. The build did the centre cell and check 2; you can do 1, 3 and 5 with the file open; 4 and 6 are judgement about the numbers and belong to the person the model is for. Saying so is the difference between a checklist that gets run and one that gets skimmed.

## Requirements for every output

- **Every number in the workbook traces to an assumption the user supplied.** The Calculation and Sensitivity sheets carry formulas over named inputs and no free numbers at all. If you catch yourself doing arithmetic and typing the answer into a cell or into chat as "the model shows", the answer belongs in a formula instead.
- **Every `source` field is either a pointer you can name or the empty string.** An empty string ships amber on the Assumptions sheet, UNSOURCED on the Notes sheet, and a cell comment saying it came from memory. That flag stays even when the number looks reasonable; a fictional citation is the failure it prevents.
- **The two sensitivity axes are the two lowest-confidence assumptions the gridded output depends on.** If the script warns that the axes are not the least confident ones, take the warning back to the user rather than overriding it. If it refuses because an axis never reaches the output, put a different output on the grid rather than a different axis on a headline the user did not ask about, and report the two numbers separately.
- **Percentages are decimals in the spec.** `0.18`, never `18`. The script warns rather than refusing, so the file builds and its headline is a hundred times too big while looking entirely finished. Never report a base case from a run that printed that warning: fix the spec and rebuild first.
- **Every row using `prev()` carries a `first_formula`, and that `first_formula` obeys the same terms as the recurring one.** An off-by-one in a compounding row is invisible: the total still looks plausible and is wrong by one period of growth. A first period written as a flat opening value, while the other periods answer to a flag or a counter, is the same defect wearing a different hat.
- **Every quantity that can be derived two ways is a `cross_check`, and the user has said which derivation is the input.** Sourced, confident, honestly-labelled assumptions can still contradict each other, and nothing else in this skill looks for that.
- **A headline that a covenant or a limit is sized to is reported as the binding period, not the first or the last.** `min(dscr)`, `max(loan_balance)`, `min(cash_flow)`. Reporting year 1 coverage when year 4 is the one that breaches is a true number in the wrong place.
- **No divisor is a zero-valued assumption.** Excel shows `#DIV/0!` in that cell and everywhere downstream while the file still opens and looks finished. Change the assumption or guard the divisor with `max(divisor, floor)`.
- **A `pct:` axis varies an assumption whose value is not 0.** Every point on a zero axis is also 0, so the grid varies nothing and presents identical rows as an analysis. Use `values:` with absolute numbers.
- **The file you hand over still contains its formulas.** No paste-values pass, no "values only" copy. That converts a model back into a screenshot.
- **The sensitivity grid is described as what-if, not as probability.** It shows what the answer becomes at each pair of inputs and says nothing about how likely any of them are.

## The one rule with no exception

**Never invent an assumption.** Not a plausible industry figure, not a typical margin, not a standard growth rate, and not an `adjustment_factor: 0.93` added to get a formula past the literal check, which is the same fabrication with extra steps. A model with one invented input is worse than no model, because it looks finished.

When a number is missing: ask the user for it. If they do not have one, ask for their best guess and record it with `source: ""` so it ships amber and UNSOURCED. If they cannot even guess, stop and tell them which assumption is blocking the build and what would settle it.

## Reference files

- [Spec fields, the formula language, the copy-pasteable blocks, and what each build error means](references/spec-format.md). Read while writing or debugging a spec. It opens with a table of contents; jump to the section you need. Go straight to the switch-row pattern for anything that starts or stops partway through, to the period-counting pattern for any question with "when" in it, to the debt block only if there is borrowing in the model, and to "What is not in the language" before promising an output. `format:` and the sensitivity axis rules each have their own section there; read them before guessing.
- [A complete five-year spec, the interview that produced it, and the workbook cell by cell](references/worked-example.md). Read when the starter spec leaves you unsure what a real one looks like.
- [Nine checks for a model someone else built, in order](references/reviewing-a-model.md). Read when you are handed an existing workbook and asked whether it is any good, rather than asked to build one.
- [assets/example-spec.yaml](assets/example-spec.yaml) is the starter file `--example-spec` copies into the user's working directory. No need to open it directly.
