# Spec format

The spec is a YAML file (or JSON, same keys). It has five required top-level sections: `model`, `assumptions`, `calculations`, `outputs`, `sensitivity`. Three more are optional to the parser: `structural_literals`, `cross_checks` and `notes`. Write `cross_checks` anyway, even as an empty list, because the builder warns when it is absent and because a contradiction between two sourced assumptions is the one defect nothing else here catches.

Everything the workbook contains comes from this file. If a number is not in the spec, it is not in the model.

## Contents

| Section | What it covers |
|---|---|
| [model](#model) | Title, currency, and the period column labels. |
| [structural_literals](#structural_literals) | The only numbers allowed inside a formula, and why the rest are assumptions. |
| [assumptions](#assumptions) | Every input field: `name`, `value`, `unit`, `format`, `source`, `confidence`, `changes`, `type`. |
| [calculations](#calculations) | Per-period rows, `formula` and `first_formula`. |
| [outputs](#outputs) | The headline figures aggregated across periods, including the worst period. |
| [cross_checks](#cross_checks) | Quantities the model derives two ways, written into the workbook as live formulas. |
| [sensitivity](#sensitivity) | The two-way grid: `output`, and `rows`/`cols` as `pct:` or `values:`. |
| [notes](#notes) | Free text carried onto the Notes sheet. |
| [Formula language](#formula-language) | Operators, the permitted functions, where each is legal, and what is not there. |
| [A term that switches on or off partway through](#a-term-that-switches-on-or-off-partway-through) | The two rows that stand in for `if()`: a hire starting in month 7, a campaign that runs two quarters. |
| [Counting the periods until something turns](#counting-the-periods-until-something-turns) | "When does this pay for itself" as a number the workbook holds, not one you read off a row. |
| [A debt block, copy-pasteable](#a-debt-block-copy-pasteable) | Only if the model has borrowing in it — an equipment loan, a purchase funded by a bank, a working-capital facility. Interest-only then amortising, the balance rollforward, the cover ratio a lender tests (DSCR), and what the borrowing does to the return. |
| [What the errors mean](#what-the-errors-mean) | The refusals you are most likely to hit, and the fix for each. |

---

## model

| Key | Required | Meaning |
|---|---|---|
| `title` | recommended | Appears at the top of every sheet. |
| `currency` | optional | `USD`, `EUR`, `GBP`, `CHF`, `JPY`, `AUD`, `CAD`, `SGD`. Adds the symbol to money formats. Anything else is used as a prefix. |
| `periods` | optional | A list of column labels: `[Year 1, Year 2, Year 3]`, `[Jan, Feb, Mar]`, `[Base case, Downside]`. Omit or leave empty for a single-column model such as a break-even. |

Periods are columns on the Calculation sheet. Five to ten is readable; more is not.

How many periods the sensitivity grid can carry depends on the model, not on the layout. Every grid cell re-derives the whole model inline, so a long dependency chain runs into Excel's 8,192-character formula limit (this builder stops at 8,000, to leave room). What decides it is the depth of the chain under the gridded output, not the number of periods: a row that compounds adds its whole formula again for every period, while a row built straight off assumptions costs the same at twelve periods as at three. A twelve-month model with one compounding row stays in the hundreds of characters a cell; the deepest output of a five-year loan block runs to thousands.

What the output does with the row matters as much as the row: `last(cash_balance)` inlines one period, while `min(cash_balance)`, `max(cash_balance)` and `sum(cash_balance)` inline all of them and cost roughly the periods times as much. That is the trap on a monthly model, because the binding-period headline this skill asks for elsewhere — `min(cash_balance)`, `min(dscr)` — is exactly the expensive shape. On a twelve-month plan whose cash balance rolls forward over a compounding revenue row, `last(cash_balance)` measured 2,459 characters a cell and `min(cash_balance)` 11,473, which is refused. Report the binding period as the headline and grid the shallower figure; the refusal names which of your outputs fit and what each costs.

You do not have to guess which one you have. **Every build and every `--check` prints the size of a grid cell** — `each grid cell inlines the whole model: 5,478 characters of the 8,000 allowed` — so run `--check` once the calculations are written and read the number before committing to a hold length. It grows roughly in step with the periods, so divide what it prints by the periods you built and multiply by the term you are considering: a cell at 4,000 characters over five periods will not survive ten.

For calibration, on the [debt block below](#a-debt-block-copy-pasteable): gridding `equity_multiple` — the deepest output it has — costs 5,478 characters a cell at five periods and 6,754 at six, and is **refused at seven** (8,102, with the count printed). Six is the longest term that block can sensitise on that output.

The fix is not a shorter term: put a shallower output on the grid. On the same block at ten periods, `exit_net_proceeds` costs 3,600 a cell and `min_dscr` 4,105, and both build. Swapping the output is not free, though: **the axes have to be assumptions the new output still reads**, or the build refuses it. `min_dscr` is the covenant test and never touches the exit cap rate, so gridding it on the block's own axes would be a column of identical cells; vary something the coverage actually turns on, such as `interest_rate`. These figures are re-measured by `--verify`, so if the block changes they fail here rather than going quietly stale.

## structural_literals

A list of numbers that may appear inside a formula. Nothing else may.

```yaml
structural_literals: [1]      # allows (1 + growth)
structural_literals: [1, 12]  # allows (1 + growth) and monthly_cost*12
```

The rule exists because a number typed into a formula is invisible. `revenue*0.93` looks like arithmetic and is actually an assumption nobody agreed to. Structural numbers are the exceptions that are genuinely part of the shape of the calculation: the 1 in a growth factor, 12 months in a year, 365 days, 100 for a percentage conversion (10,000 for basis points). They are listed on the Notes sheet so a reviewer can see exactly which literals were permitted.

Anything that could be argued about is not structural. A tax rate, a margin, a discount, a haircut, an uplift, a utilisation rate: those are assumptions.

The test, when you are unsure: could a reasonable person propose a different value for this number without changing what the formula means? A 0.93 in `revenue*0.93` — yes, obviously, and that is why it is banned. The `0` in `max(0, cash_flow)`, which stops a switch going negative or a distribution going below nothing — no. There is no other value it could take; it is part of the shape of the expression, like the 1 in `(1+growth)`. Declare `0` when you need a clamp floor and leave it out otherwise.

## assumptions

A list. Each entry:

| Key | Required | Meaning |
|---|---|---|
| `name` | yes | Used in formulas and written as an Excel defined name. Letters, digits, underscores; must start with a letter. Cannot look like a cell reference (`A1`), cannot be a function name, must be unique across the whole spec. |
| `value` | yes | A number. Percentages as decimals: `0.06`, not `6`. |
| `label` | recommended | What a human sees in column A. |
| `unit` | recommended | `USD`, `people`, `percent per year`, `hours`. Written next to the value. |
| `format` | recommended | `money`, `money2`, `percent`, `percent2`, `number`, `integer`, `multiple`. Default `number`. |
| `source` | yes, may be empty | Where the number came from, specifically. An empty string flags the assumption amber in the workbook, with a cell comment and a line on the Notes sheet. |
| `confidence` | recommended | `low`, `medium`, `high`. Drives which assumptions belong on the sensitivity axes. |
| `changes` | recommended | `monthly`, `quarterly`, `annually`, `one-off`. Tells the reader what to refresh and when. |
| `type` | optional | `text` for a non-numeric fact you want recorded (an owner, a scenario name, a review date). Text assumptions get a named cell but cannot appear in any formula. |

### Which `format` to use

`format` changes what the cell **displays**. It never changes the value underneath, and nothing downstream is computed from the display, so a format choice is a readability decision and never a modelling one.

| `format` | Shows 6.5 as | Use it for |
|---|---|---|
| `money` | `$7` | Currency where the pennies are noise: revenue, payroll, a loan balance. |
| `money2` | `$6.50` | Currency where they are not: a unit price, a cost per lead. |
| `percent` | `650.0%` | Rates entered as decimals. `0.065` shows as `6.5%`. |
| `percent2` | `650.00%` | Rates where a basis point matters: an interest rate, a cap rate. |
| `number` | `6.50` | The default. A quantity that can land between whole numbers. |
| `integer` | `7` | A count that is only ever whole, or one you want read as whole. |
| `multiple` | `6.50x` | Cover ratios, equity multiples, anything a reader says "times" about. |

The one that needs a decision is a **count that the arithmetic makes fractional**: 300 customers growing 18 percent a year, or six wholesale accounts winning half an account a month. `integer` shows 354 customers and 7 accounts, which is how people talk, at the cost of a column whose displayed figures need not add to the displayed total. `number` shows 353.99 and 6.50, which is honest about the arithmetic and looks like a rounding error to a reader who counts in whole customers.

Pick `integer` when the fraction is an artefact of smooth growth and nobody will act on the decimal — the shipped starter formats its customers row that way. Pick `number` when the fraction is the finding, as it is for "you win half an account a month, so you are at 8.5 by August". Say which you chose in the handover if the row is the one the answer turns on.

Every text field (`label`, `unit`, `source`, `changes`, `model.title`, `notes`) is written into the workbook as inert text: a value starting `=`, `+`, `@`, `-` or a tab can never become a live formula. That closes the path where a source string pasted out of another document carries `=WEBSERVICE(...)` or the DDE payload `=cmd|'/c calc.exe'!A1` into a file the user emails onward. Strip such prefixes anyway rather than relying on the guard.

Write a source that a stranger could follow: `2025 audited accounts, note 14` beats `the accounts`. A date matters when the figure moves: `Caterer quote, May 2026`.

## calculations

A list, in the order the rows should appear. Each entry:

| Key | Required | Meaning |
|---|---|---|
| `name` | yes | Referencable from later rows and from outputs. |
| `formula` | yes | Written over names. See the formula language below. |
| `first_formula` | only if the row uses `prev()` | The formula for the first period, which has no previous period. |
| `helper` | optional | `true` marks a working row: a period counter, a switch, a figure held constant so a formula can reference it. Helper rows are set in grey italic on the Calculation sheet, under a line saying what they are, so nobody reads one as a result. |
| `label`, `unit`, `format` | recommended | As for assumptions. |

Each calculation row is written across every period. A row that does not vary by period, such as a flat annual cost, is simply the same formula in every column, which is correct: change the assumption and every period moves. Mark those `helper: true` when they exist only to be referenced.

**A formula may be a single name.** `formula: second_baker_cost` is a valid row: the salary as a live reference in every period, so the row moves when the Assumptions sheet does. That is the right way to put a flat cost on the sheet — it is not a typed number, and it is not a special case. The same holds for a bare row name (`formula: gross_profit`) when a second label on the same figure helps the reader.

```yaml
  - name: baker_cost
    label: Second baker, fully loaded
    unit: GBP per month
    format: money
    formula: second_baker_cost      # one assumption, repeated across every period
```

### first_formula has to obey the same terms as the formula

`first_formula` is not "the opening number". It is period 1 of the same row, and period 1 is subject to everything the other periods are subject to.

A loan balance that amortises from year one is the standard way this goes wrong:

```yaml
# wrong: period 1 ignores the flags the other periods obey
first_formula: loan_amount
formula: prev(loan_balance)*(io_flag+amort_flag*(1+interest_rate/12)^12)-...
```

That is correct only while the first period happens to be interest-only. Change `io_years` to 0 in the finished workbook and the balance is overstated for the rest of the term, every row still looks smooth, and every total is plausible. Write period 1 as the recurring formula with `prev(row)` replaced by the opening value instead:

```yaml
first_formula: loan_amount*(io_flag+amort_flag*(1+interest_rate/12)^12)-...
formula: prev(loan_balance)*(io_flag+amort_flag*(1+interest_rate/12)^12)-...
```

The builder refuses to write a workbook where a recurring formula depends on a row that changes by period and the `first_formula` does not mention any of them. If the first period genuinely should ignore those terms, that is a second row: give the opening balance its own row, written with `first_formula:` the opening value and `formula: prev(opening_balance)`, then point this row's `first_formula` at that row. A flat opening row will not do — it does not vary by period, so the refusal stands.

## outputs

Single-value headline numbers. Same keys as calculations, except they cannot have `first_formula` and cannot use `prev()`. They sit in a shaded block at the bottom of the Calculation sheet.

Outputs may aggregate across periods with `sum()`, `average()`, `first()`, `last()`, and with `min(row)` / `max(row)` given a single row name. Calculation rows may not; those functions belong in outputs.

On a model with periods an output has to say which period it means, so a bare calculation-row name is refused: `formula: cash_balance` would render as period 1 under a heading the reader takes for the whole series. Wrap it — `last(cash_balance)`, `min(cash_balance)`, `sum(cash_balance)`. On a single-column model there is only one period and a bare name is fine.

The period that decides the answer is usually neither the first nor the last. `min(cash_balance)` is the month the account runs thinnest, and it is what says whether the plan is fundable; `max(headcount)` is the peak the office has to seat; `min(capacity_headroom)` is the week the line cannot take another order; `max(cost_per_sample)` is the run that blows the grant line. Name the binding period rather than an end of the series. On a loan the same function is the covenant test: DSCR, the cover ratio a lender tests, is operating profit divided by the loan payments due, and on a five-year loan that runs interest-only for three years the worst cover falls in year 4, the first year principal is repaid — `first(dscr)` reports 1.04, `last(dscr)` reports 1.00, and the number the loan is sized against is 0.97.

An output may reference another output, so a multiple can be built out of a numerator and a denominator that are each named and readable.

At least one output is required. It is the number the model exists to produce.

## cross_checks

A list of quantities this model can arrive at two ways. Each one is written onto the Calculation sheet as two live formulas and their difference, under the heading "Cross-checks: quantities this model derives two ways".

```yaml
cross_checks:
  - label: "Payroll: headcount times cost per head, against the budgeted total"
    derived: first(headcount)*cost_per_head   # what this model computes
    stated: budgeted_payroll                  # what the source says
    unit: USD
    format: money
    tolerance: 0.02                           # fraction; 0.02 means they may differ by 2 percent
    resolution: >-
      The headcount build-up is the input. The budget line is carried as a
      comparison only and is not used anywhere in the model.
```

| Key | Required | Meaning |
|---|---|---|
| `label` | yes | The quantity, named as a human would say it. |
| `derived` | yes | An expression in the formula language, same rules as an output: aggregators allowed, `prev()` not. |
| `stated` | yes | Usually a bare assumption name: the figure the source handed you. |
| `tolerance` | optional | Fraction, default `0.02`. The two sides may differ by this much relative to the larger of them. |
| `resolution` | required once they disagree | Which of the two the model is driven by, and who decided. Written onto the workbook next to the gap. |
| `unit`, `format` | recommended | As for outputs. |

**If the two sides disagree by more than the tolerance and there is no `resolution`, the build stops and no file is written.** That refusal is the point of the section. Every other guard here points at fabrication: never invent, flag anything unsourced. None of them point at contradiction, and a set of assumptions that are each sourced, each confidently rated and each honestly labelled can still be a set that cannot all be true at once. A headcount, a cost per head and a payroll total are three facts where any two determine the third, and so are a budget, a cost per acquisition and a customer target, and a sample count, a cost per sample and a grant line; a brief that supplies all three and is a third out will otherwise build cleanly, pass every check on the Notes sheet, and assert a total its own arithmetic contradicts.

`resolution` is not a caveat and does not make a wrong number acceptable. It records a decision the user made: which figure is the input and which is the consequence. Write the losing figure out of the model, or keep it only as the `stated` side of the check where a reader can see both.

Where to look for these: any price with a yield and an income; a headcount with a cost per head and a total; a volume with a price and a revenue; a total addressable market with a share and a customer count; a headline growth rate next to a build-up that implies a different one.

Write `cross_checks: []` when you have been through the assumptions and nothing is over-determined. An absent section produces a warning, because "I did not check" and "there was nothing to check" are different statements.

## sensitivity

Required. A model without one hides its own fragility.

```yaml
sensitivity:
  output: cumulative_profit          # must be one of the outputs
  rows:
    assumption: customer_growth      # must be a numeric assumption
    pct: [-50, -25, 0, 25, 50]       # percentage moves away from the entered value
  cols:
    assumption: gross_margin
    values: [0.50, 0.56, 0.62, 0.68, 0.74]   # absolute values instead
```

Each axis takes exactly one of `pct` or `values`, between 2 and 11 points. Use `pct` when the assumption has no natural scale (a growth rate, a cost per unit). Use `values` when the round numbers are meaningful (margins at 50, 56, 62 percent).

The two behave differently once the workbook is open, and the difference is worth saying out loud when handing one over. A `pct:` axis header is itself a formula off the assumption, so it follows the Assumptions sheet: move that assumption and the axis re-centres on it, and the boxed centre cell still equals the base case. A `values:` axis is a fixed list of numbers and follows nothing: move that assumption and the base case moves while every grid cell stays exactly where it was built, so the centre cell stops matching until the new value is on the axis and the model is rebuilt. Neither is a fault; a grid of absolute values is meant to hold still.

Include the value the assumption was entered at as a point on a `values:` axis, and `0` on a `pct:` axis, which is the same thing. Without it the grid never evaluates the base case: no base row, no base column, no boxed centre cell, and check 5 on the Notes sheet cannot be performed at all. The builder warns when an axis misses it.

**Each axis has to be an assumption the gridded output actually reads, and the build refuses the pairing when it is not.** Every grid cell recomputes `output` with the two axis values substituted in; if the output's formula chain never reaches that assumption, substituting it changes nothing and the whole axis prints the same number. The refusal names the outputs that do depend on the assumption, and the assumptions that output does depend on, so either way out is one edit.

This is the pairing that goes wrong most often, and not through carelessness: the interview asks what single number the model exists to produce, and separately which two assumptions the user is least sure of, and those two answers need not meet. A static ratio — how many accounts cover a hire, how many units cover the fixed cost — is a division that ignores the ramp entirely, so it does not move when the ramp does. When that happens, grid an output that both axes move (a period figure, a cumulative total) and report the static headline on its own. Two numbers in the handover is the honest shape of that answer; a grid of five identical rows is not.

The candidates for an axis are therefore the assumptions **behind the gridded output**, and among those, the two the user was least confident about. An assumption that exists only as the `stated:` side of a cross-check is never a candidate — the model is deliberately not driven by it — and the builder leaves it out of this test rather than sending you after a pair that cannot be built.

The script warns whenever the pair you picked is not as weak as the two weakest available, naming the axes and the pair it expected: one weak axis alongside a confident one is caught, so are two confident ones, and so is a pair that steps over a uniquely weak assumption in favour of two tied above it. Where several assumptions share the lowest confidence it accepts any pair of them, because none of them is weaker than another. Any warning it prints is meant to be taken back to the user, not suppressed.

A grid can still come out flat with both axes wired in — a `max()` floor that binds across the whole range will do it — and the build warns when every cell evaluates to the same number. That is a warning and not a refusal: a model with a floor in it is a real model. It does mean the table shows the reader nothing, so either widen the axis points, grid something upstream of the floor, or say out loud that the answer does not move here.

Every grid cell is a live formula that recomputes the entire model with those two inputs replaced by the row and column headers. Editing any other assumption moves the whole grid.

## notes

Free text. Written to the Notes sheet under "Notes from the interview". Use it for anything about the conversation the numbers do not capture: what was disputed, what was estimated, what needs revisiting.

---

## Formula language

Formulas are written over names, never over cell references. The script converts them to real Excel formulas.

Operators: `+ - * / ^` and parentheses. Standard precedence.

Quote any formula containing a comma, or write it in block style. In YAML flow style, `{formula: max(a, b)}` splits at the comma and the spec silently loses half the formula.

| Function | Where | Meaning |
|---|---|---|
| `prev(row)` | calculation rows only | The same row in the previous period. Requires `first_formula` on that row. |
| `sum(row)` | outputs only | Total across all periods. |
| `average(row)` | outputs only | Mean across all periods. |
| `first(row)` / `last(row)` | outputs only | The first or final period of that row. |
| `min(a, b, ...)`, `max(a, b, ...)` | anywhere | Two or more values compared within one period. |
| `min(row)`, `max(row)` | outputs only | One row name: the worst or best period of that row. `min(dscr)` is the covenant test. |
| `abs(x)` | anywhere | Absolute value. |
| `round(x)`, `round(x, n)` | anywhere | Rounds, halves away from zero, exactly as Excel's `ROUND` does. `n` must be listed under `structural_literals:`, since every number in a formula is checked. Use sparingly: rounding inside a model hides drift. |

Examples:

```
price-variable_cost
prev(headcount)*(1+hiring_rate)
revenue*gross_margin-fixed_cost
sum(operating_profit)-one_off_setup
max(minimum_fee, assets*fee_rate)
min(dscr)
```

### What is not in the language

**No `if()`.** One formula per row applies to every period. Where a branch is a scenario the user chooses ("do we take the second site or not"), the branch is an assumption and belongs on the Assumptions sheet as one. Where the branch is a date — a hire who starts in month 7, a campaign that runs Q2 and Q3, a grant that ends mid-year, a lease that expires in year 4, interest-only for three years then amortising — use a flag row: a period counter, then a 1/0 switch built with `max()` and `min()`, then multiply. [The section below](#a-term-that-switches-on-or-off-partway-through) is those two rows, copy-pasteable, and the [debt block](#a-debt-block-copy-pasteable) after it is the same pattern carrying a whole loan schedule.

**No `irr()`, `xirr()` or `npv()`, and no way to build them.** They need iteration, and this language has arithmetic and nothing else. Most models never want one: totals, cost per unit, margin, break-even, coverage, multiples, and payback stated as a cumulative row you read across are all expressible. Where it bites is a file going to an investment committee or a fund board that opens with levered IRR. Say so before the interview rather than after the spec is half written.

**No lookup, no text functions, no dates.** A period is a column label, not a date; period lengths are whatever the labels say they are.

---

## A term that switches on or off partway through

The most common thing anyone needs and the one `if()` would have been for. Two rows do it instead, and they are the same two rows whatever the model is about: a hire who starts in month 7, a campaign that runs Q2 and Q3, a grant that ends mid-year, an instrument commissioned in year 2, a loan that stops being interest-only.

**Row one, the period counter.** The only way a row can know where it is in the model. Copy it exactly:

```yaml
  - name: period_index
    label: Period number
    format: integer
    helper: true
    first_formula: 1
    formula: prev(period_index)+1
```

**Row two, the switch.** 1 while the term applies and 0 when it does not, keyed off an assumption rather than a number typed into a formula, so moving the start date on the Assumptions sheet moves the whole model:

```yaml
  - name: active_flag                 # on from start_period onwards
    label: Running this period
    format: integer
    helper: true
    formula: "max(0, min(1, period_index-start_period+1))"

  - name: window_flag                 # on between start_period and end_period
    label: Running this period
    format: integer
    helper: true
    formula: "max(0, min(1, period_index-start_period+1))*max(0, min(1, end_period-period_index+1))"
```

Then multiply: `hire_cost = active_flag*salary/12`, `campaign_spend = window_flag*spend_per_period`, `reagent_cost = window_flag*samples_per_month*cost_per_sample`. `1-active_flag` is the complement, for a line that applies only while the switch is off. Two treatments that both exist — one rate before the change and a different one after — are blended rather than branched: `flag*treatment_a+(1-flag)*treatment_b`, where one of the two terms is always zero.

Three things to get right. `start_period` and `end_period` are ordinary assumptions with a value, a source and a confidence, like any other. `structural_literals: [0, 1]` is required, because `0` and `1` appear in the switch. And every formula with a comma in it must be quoted, or YAML splits it at the comma and half of it disappears without an error.

Worked, on a four-quarter model with `start_period: 2`, `end_period: 3` and `spend_per_period: 10000`: the flag reads 0, 1, 1, 0 and `sum(campaign_spend)` comes out at 20,000. Change `end_period` to 4 on the Assumptions sheet and it is 30,000, with nothing rebuilt.

Mark both rows `helper: true`. They are structure, not results, and the workbook sets them in grey italic so nobody reads a flag as an answer.

---

## Counting the periods until something turns

"When can I afford it", "when does this pay for itself", "how long before we are covered". It is the commonest question a small plan asks, and the naive answer — read across the row until the sign changes and tell the user "month six" — is a number the workbook does not hold. It does not survive the user changing an assumption, which is the whole point of shipping a file rather than a sentence.

The same two rows do it. A flag that is 1 in every period the thing is true, counted across the periods:

```yaml
  - name: covered_flag
    label: Covering the cost this month
    format: integer
    helper: true
    formula: "max(0, min(1, monthly_surplus))"
```

`monthly_surplus` is money, so it is either comfortably above 1 or at or below 0, and the flag reads 0 while the plan is short and 1 once it is not. Then count the periods it was short:

```yaml
outputs:
  - name: months_of_top_up
    label: Months of top-up before the line covers itself
    format: integer
    formula: last(period_index)-sum(covered_flag)
```

Four means four months in deficit and the fifth is the first one that covers, live off the Assumptions sheet: change the price, the win rate or the cost, and the number moves.

Three conditions, and they are worth stating in the handover:

- **The row has to cross once and stay.** This counts periods, not crossings. A row that dips back under later is undercounted, and the honest presentation is the row itself.
- **The row has to be in whole units** — currency, headcount, orders. On a fraction such as a margin, `min(1, x)` returns the fraction rather than 1 and the count is meaningless. Multiply the row up by something already in the model first, or flag a money row that moves with it.
- **A count equal to the number of periods means it never turned inside the horizon.** Say that, rather than reporting the last month as the answer. Lengthening `periods:` is how you find out when it does.

The block below is the whole thing, and `--verify` builds it from this page: six wholesale accounts, half an account won a month, a baker at 4,200 a month. It answers four months of top-up, so the wholesale line covers the baker from month five.

<!-- verified-block: breakeven -->
```yaml
model:
  title: Second baker, paid for by the wholesale line
  currency: GBP
  periods: [M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12]

structural_literals: [0, 1]

assumptions:
  - name: accounts_today
    label: Wholesale accounts today
    value: 6
    unit: accounts
    format: integer
    source: Invoice ledger, July 2026
    confidence: high
    changes: monthly
  - name: accounts_won_per_month
    label: New accounts won per month
    value: 0.5
    unit: accounts per month
    format: number
    source: ""
    confidence: low
    changes: monthly
  - name: revenue_per_account
    label: Revenue per account per month
    value: 850
    unit: GBP per account per month
    format: money
    source: ""
    confidence: low
    changes: monthly
  - name: ingredient_pct
    label: Ingredients as a share of wholesale revenue
    value: 0.35
    unit: percent
    format: percent
    source: 2025 accounts, cost of sales
    confidence: medium
    changes: monthly
  - name: baker_cost
    label: Second baker, fully loaded
    value: 4200
    unit: GBP per month
    format: money
    source: Payroll quote, August 2026
    confidence: high
    changes: monthly

calculations:
  - name: period_index
    label: Month number
    unit: month
    format: integer
    helper: true
    first_formula: 1
    formula: prev(period_index)+1
  - name: accounts
    label: Wholesale accounts
    unit: accounts
    format: number
    first_formula: accounts_today
    formula: prev(accounts)+accounts_won_per_month
  - name: monthly_surplus
    label: Wholesale profit after the second baker
    unit: GBP
    format: money
    formula: accounts*revenue_per_account*(1-ingredient_pct)-baker_cost
  - name: covered_flag
    label: Covering the baker this month
    unit: 1 or 0
    format: integer
    helper: true
    formula: "max(0, min(1, monthly_surplus))"

outputs:
  - name: months_of_top_up
    label: Months of top-up before the wholesale line covers the baker
    unit: months
    format: integer
    formula: last(period_index)-sum(covered_flag)
  - name: surplus_month_12
    label: Wholesale profit in month 12
    unit: GBP
    format: money
    formula: last(monthly_surplus)

cross_checks: []

sensitivity:
  output: surplus_month_12
  rows:
    assumption: accounts_won_per_month
    pct: [-50, -25, 0, 25, 50]
  cols:
    assumption: revenue_per_account
    values: [650, 750, 850, 950, 1050]
```

Note which output is on the grid. `months_of_top_up` is a count of whole months, so a grid of it steps 4, 4, 5 and hides most of the movement; `surplus_month_12` is money and moves continuously with both axes. The count is the headline, reported on its own, and the grid carries the figure that varies — the split described under [sensitivity](#sensitivity).

---

## A debt block, copy-pasteable

Skip this section outright unless the model has borrowing in it; nothing else in the skill depends on it. Loans are supported — an equipment loan, a facility to buy a business, a working-capital line — including the structure most asset finance has: interest-only for the first few years, then amortising, meaning the payments start repaying principal as well as interest. The block below is written around a fleet of machines bought on hire contracts, because that gives every row something concrete to be; change the labels and the same schedule carries a van fleet, a lab instrument, an office fit-out, or a facility drawn against unpaid invoices. Nothing below is a trick to get around the language; it is the language used the way it is meant to be used, and it is verified — `build_model.py --verify` builds this exact block out of this page and checks every figure against a loan schedule written independently of the builder. If you edit the block and it stops agreeing, `--verify` goes red.

Three parts do the work.

**A period counter.** `period_index` starts at 1 and adds 1 each period. It is the only way a row can know where it is in the model.

**A switch.** `io_flag = max(0, min(1, io_years-period_index+1))` is 1 while the loan is interest-only and 0 afterwards, and it keys off the `io_years` assumption rather than a number typed into a formula. Change `io_years` on the Assumptions sheet and the whole schedule moves. `amort_flag` is `1-io_flag`. Both are `helper: true`: they are structure, not results.

**A blend instead of a branch.** `debt_service = io_flag*io_payment+amort_flag*amort_payment`. One of the two terms is always zero, so the row is the payment actually due. The two payment rows are held constant across the sheet and marked `helper: true`, and they are labelled "Payment if interest-only" and "Payment if amortising" rather than "Debt service". A credit officer scanning a column should not have to work out which of three payment-shaped rows is the money; two of them describe a loan nobody has.

The balance rollforward is the line to read twice. Interest-only years repay no principal, so the balance is carried across unchanged; amortising years compound the balance for twelve months and deduct twelve monthly payments. `first_formula` is the same expression with `prev(loan_balance)` replaced by `loan_amount` — not a bare `loan_amount`, which would be correct only for as long as the first year happens to be interest-only.

Two readings of "amortising over 30 years" exist and they are not the same loan. This block takes the market-standard one: a fresh 30-year schedule beginning the first amortising year. The alternative, a 30-year schedule from close with 27 years left at year 4, raises the payment and drops the year-4 coverage; if the term sheet does not say which, that is a question for the lender before this model goes anywhere.

What a lender-facing block should carry, all of it in the block below: the year-one debt yield, which is operating profit as a share of the loan; the lowest DSCR across the whole term rather than the first year's or the last's; the largest loan that cover test allows; the balloon balance still owed at the end, deducted from whatever the asset sells for; and an equity multiple — cash back for every dollar put in — measured over the cash actually contributed rather than netted against the years that needed topping up. Missing from this list and not buildable here: IRR. See [What is not in the language](#what-is-not-in-the-language).

Formulas containing commas must be quoted in YAML, or written in block style. `formula: max(0, min(1, x))` unquoted splits at the first comma, YAML keeps a mapping you did not write, and half the formula is gone without a word. The three quoted formulas in the block below are quoted for that reason.

<!-- verified-block: debt -->
```yaml
model:
  title: Rental fleet of 41 machines, bought on a five-year equipment loan
  currency: USD
  periods: [Year 1, Year 2, Year 3, Year 4, Year 5]

structural_literals: [0, 1, 12]

assumptions:
  - name: purchase_price
    label: Cost of the fleet, delivered and commissioned
    value: 8400000
    unit: USD
    format: money
    source: Vendor quotation, 12 May 2026
    confidence: high
    changes: one-off
  - name: units
    label: Units in the fleet
    value: 41
    unit: units
    format: integer
    source: Vendor quotation, 12 May 2026
    confidence: high
    changes: one-off
  - name: rent_per_unit_month
    label: Hire income per unit per month
    value: 1240
    unit: USD per unit per month
    format: money
    source: Signed customer contracts, schedule of 30 April 2026
    confidence: high
    changes: monthly
  - name: vacancy
    label: Units idle, plus invoices never paid
    value: 0.04
    unit: percent of hire income
    format: percent
    source: Utilisation log and aged debtors, 30 April 2026
    confidence: medium
    changes: monthly
  - name: opex_ratio
    label: Servicing, insurance and logistics as a share of income collected
    value: 0.38
    unit: percent
    format: percent
    source: 2025 management accounts, service cost lines
    confidence: medium
    changes: annually
  - name: quoted_cap_rate
    label: Return on cost quoted in the vendor's business case
    value: 0.059
    unit: percent
    format: percent2
    source: Vendor business case, 12 May 2026
    confidence: high
    changes: one-off
  - name: rent_growth
    label: Annual increase in the hire rate
    value: 0.03
    unit: percent per year
    format: percent
    source: ""
    confidence: low
    changes: annually
  - name: ltv
    label: Loan as a share of the fleet cost
    value: 0.65
    unit: percent
    format: percent
    source: Lender term sheet, 2 June 2026
    confidence: medium
    changes: one-off
  - name: interest_rate
    label: Interest rate
    value: 0.064
    unit: percent per year
    format: percent2
    source: Lender term sheet, 2 June 2026
    confidence: medium
    changes: one-off
  - name: io_years
    label: Interest-only period
    value: 3
    unit: years
    format: integer
    source: Lender term sheet, 2 June 2026
    confidence: high
    changes: one-off
  - name: amort_years
    label: Amortisation period once principal starts
    value: 30
    unit: years
    format: integer
    source: Lender term sheet, 2 June 2026
    confidence: high
    changes: one-off
  - name: target_dscr
    label: Minimum cover ratio (DSCR) the lender requires
    value: 1.25
    unit: multiple
    format: multiple
    source: Lender term sheet, 2 June 2026
    confidence: high
    changes: one-off
  - name: exit_cap
    label: Return a buyer will price the operation at in year 5
    value: 0.0625
    unit: percent
    format: percent2
    source: ""
    confidence: low
    changes: annually
  - name: disposition_cost
    label: Cost of selling the fleet
    value: 0.02
    unit: percent of sale price
    format: percent
    source: ""
    confidence: low
    changes: one-off

calculations:
  - name: period_index
    label: Year number
    unit: year
    format: integer
    helper: true
    first_formula: 1
    formula: prev(period_index)+1
  - name: io_flag
    label: Interest-only this year
    unit: 1 or 0
    format: integer
    helper: true
    formula: "max(0, min(1, io_years-period_index+1))"
  - name: amort_flag
    label: Repaying principal this year
    unit: 1 or 0
    format: integer
    helper: true
    formula: 1-io_flag
  - name: gross_rent
    label: Hire income at full utilisation
    unit: USD
    format: money
    first_formula: units*rent_per_unit_month*12
    formula: prev(gross_rent)*(1+rent_growth)
  - name: effective_income
    label: Hire income actually collected
    unit: USD
    format: money
    formula: gross_rent*(1-vacancy)
  - name: operating_expenses
    label: Running costs
    unit: USD
    format: money
    formula: effective_income*opex_ratio
  - name: noi
    label: Operating profit
    unit: USD
    format: money
    formula: effective_income-operating_expenses
  - name: loan_amount
    label: Loan drawn at the start
    unit: USD
    format: money
    helper: true
    formula: purchase_price*ltv
  - name: io_payment
    label: Payment if interest-only
    unit: USD
    format: money
    helper: true
    formula: loan_amount*interest_rate
  - name: amort_payment
    label: Payment if amortising
    unit: USD
    format: money
    helper: true
    formula: loan_amount*(interest_rate/12)/(1-(1+interest_rate/12)^-(amort_years*12))*12
  - name: debt_service
    label: Debt service payable
    unit: USD
    format: money
    formula: io_flag*io_payment+amort_flag*amort_payment
  - name: loan_balance
    label: Loan balance at year end
    unit: USD
    format: money
    first_formula: loan_amount*(io_flag+amort_flag*(1+interest_rate/12)^12)-amort_flag*(amort_payment/12)*((1+interest_rate/12)^12-1)/(interest_rate/12)
    formula: prev(loan_balance)*(io_flag+amort_flag*(1+interest_rate/12)^12)-amort_flag*(amort_payment/12)*((1+interest_rate/12)^12-1)/(interest_rate/12)
  - name: cash_flow_after_debt
    label: Cash flow after debt service
    unit: USD
    format: money
    formula: noi-debt_service
  - name: dscr
    label: Cover ratio (DSCR), operating profit over debt service
    unit: multiple
    format: multiple
    formula: noi/debt_service
  - name: distribution
    label: Cash taken out by the owners
    unit: USD
    format: money
    formula: "max(0, cash_flow_after_debt)"
  - name: capital_call
    label: Cash the owners have to put back in
    unit: USD
    format: money
    formula: "max(0, -cash_flow_after_debt)"
  - name: equity_at_close
    label: Cash the owners put in at the start
    unit: USD
    format: money
    helper: true
    formula: purchase_price-loan_amount

outputs:
  - name: max_loan_at_target_dscr
    label: Largest loan that clears the lender's minimum cover ratio
    unit: USD
    format: money
    formula: first(noi)/target_dscr/(first(amort_payment)/first(loan_amount))
  - name: min_dscr
    label: Lowest cover ratio over the five years
    unit: multiple
    format: multiple
    formula: min(dscr)
  - name: debt_yield_year1
    label: Debt yield in year 1, operating profit over the loan
    unit: percent
    format: percent2
    formula: first(noi)/first(loan_amount)
  - name: exit_net_proceeds
    label: Net sale proceeds after costs and loan repayment
    unit: USD
    format: money
    formula: last(noi)/exit_cap*(1-disposition_cost)-last(loan_balance)
  - name: total_contributions
    label: Total cash the owners put in
    unit: USD
    format: money
    formula: first(equity_at_close)+sum(capital_call)
  - name: total_distributions
    label: Total cash the owners took out
    unit: USD
    format: money
    formula: sum(distribution)+exit_net_proceeds
  - name: equity_multiple
    label: Cash back for every dollar the owners put in
    unit: multiple
    format: multiple
    formula: total_distributions/total_contributions

cross_checks:
  - label: "Return on cost: the signed contracts against the vendor's business case"
    derived: first(noi)/purchase_price
    stated: quoted_cap_rate
    unit: percent
    format: percent2
    tolerance: 0.02
    resolution: >-
      The signed contracts are the input. The 5.9 percent in the vendor's business case
      is carried here as a comparison only and is not used anywhere in the model.
  - label: "Fleet cost the vendor's own return figure implies against the price quoted"
    derived: first(noi)/quoted_cap_rate
    stated: purchase_price
    unit: USD
    format: money
    tolerance: 0.02
    resolution: >-
      Same gap seen in dollars. Agreed with the user on 6 August 2026 that the model
      runs off the signed contracts and the quoted price stands.

  - label: "Borrowing: what the cover test allows against what the term sheet assumes"
    derived: max_loan_at_target_dscr/purchase_price
    stated: ltv
    unit: percent
    format: percent2
    tolerance: 0.02
    resolution: >-
      The cover test is binding. At a 1.25x minimum cover ratio on the payment once
      principal starts, this borrows to 46 percent of the fleet cost, not the 65 percent
      in the term sheet; the model still runs at 65 percent because that is what was
      asked for, and the gap is the first thing to put to the lender.

sensitivity:
  output: equity_multiple
  rows:
    assumption: exit_cap
    values: [0.0525, 0.0575, 0.0625, 0.0675, 0.0725]
  cols:
    assumption: rent_growth
    pct: [-50, -25, 0, 25, 50]

notes: |
  Interview held 6 August 2026. The annual increase in the hire rate, the return a
  buyer would price the operation at in year 5, and the cost of selling the fleet were
  not in the brief and are the user's own estimates, recorded with no source.
```

Running it prints the base case, the three cross-checks and their gaps, and the unsourced assumptions:

```
Model written: ./rental-fleet.xlsx
  base case (computed from the saved formulas):
    Largest loan that clears the lender's minimum cover ratio: 3,870,143 USD
    Lowest cover ratio over the five years: 0.9682 multiple
    Debt yield in year 1, operating profit over the loan: 0.0665 percent
    Net sale proceeds after costs and loan repayment: 1,076,816 USD
    Total cash the owners put in: 2,954,178 USD
    Total cash the owners took out: 1,150,862 USD
    Cash back for every dollar the owners put in: 0.3896 multiple
  sensitivity  : 5 x 5 live grid, range -0.0215 to 0.9763
                 boxed centre cell = base case (0.3896), checked
                 each grid cell inlines the whole model: 5,478 characters of the 8,000 allowed
  live check   : Cost of the fleet, delivered and commissioned changed from 8,400,000 to
                 9,240,000 in a scratch copy and Cash back for every dollar the owners put in
                 moved from 0.3896 to 0.1620, and the grid moved with it
                 (Notes sheet check 2, performed on the saved file; the file handed over is unchanged)
  cross-check  : Return on cost: the signed contracts against the vendor's business case
                 derived 0.0432, stated 0.0590, 26.7 percent apart (against the larger of the
                 two), tolerance 2 percent
                 wider than that tolerance, and carried on the workbook with the decision
                 recorded: The signed contracts are the input...
```

The purchase does not work, and the model is right that it does not: every cell of the sensitivity grid returns less than the cash the owners put in. That is the answer, not a bug in the block.

---

## What the errors mean

Every one of these exits non-zero without writing a file.

| Message | What to do |
|---|---|
| `'x' is not defined` | The formula names something that is not an assumption, calculation or output. Usually a typo or a row you meant to add. |
| `the formula contains the literal number 0.93` | Turn it into an assumption with a source, or declare it under `structural_literals` if it is genuinely structural. Do not invent a name for a number you made up. |
| `circular reference: a -> b -> a` | Two rows depend on each other in the same period. Break the loop, or express the dependency on the previous period with `prev()`. |
| `uses prev() but there is no first_formula` | The first period has no previous period. Give the opening value explicitly. This is the off-by-one guard. |
| `first_formula ... does not mention any of them` | The recurring formula obeys something that changes by period and the first period does not. Rewrite `first_formula` as the recurring formula with `prev(row)` replaced by the opening value. See [first_formula has to obey the same terms](#first_formula-has-to-obey-the-same-terms-as-the-formula). |
| `cross-check 'x' does not reconcile` | Two derivations of the same quantity disagree by more than the tolerance. Do not widen the tolerance. Put the gap to the user, agree which figure is the input, correct or drop the other, and record the decision in `resolution:`. |
| `min(row) takes the min across all periods and belongs in outputs` | Inside a calculation row, `min()` and `max()` compare values within one period and need two or more arguments. One row name means "the worst period", which is an output. |
| `sensitivity.rows.assumption is 'x', which is not an assumption` | Axes vary assumptions, not calculated rows. To sense-check a calculated row, vary the assumptions that drive it. |
| `has value 'about forty', which is not a number` | Get the number. If it is genuinely a label, mark it `type: text`. |
| `{fn}() aggregates across all periods and belongs in outputs` | `sum`, `average`, `first`, `last` cannot appear in a per-period row. |
| `refers to the per-period row 'x' without saying which period` | An output (or a cross-check side) names a calculation row on a model with periods, which would render as period 1. Say which: `first(x)`, `last(x)`, `sum(x)`, `average(x)`, `min(x)`, `max(x)`. |
| `calculation rows cannot reference the output 'x'` | Outputs are computed from rows, not the other way round. |
| `expands to N characters. Excel accepts 8192` | The sensitivity output's dependency chain is too long to inline. The message measures the model's other outputs on the same two axes and names the ones that fit, with what each costs; put one of those on the grid and report the output you were asked for as the headline on its own. |
| `already exists, and the starter spec would overwrite it` | `--example-spec` will not write over a file that is there. It is a template, and the path it is usually aimed at (`./model-spec.yaml`) is the spec the interview was written into. Give it a different name, or move the existing file yourself if you really are starting again. |
| `is formatted as a percentage but its value is 18` | Percentages are decimals. This is a warning, not a failure, and it is almost always a real mistake. |
| `this model divides by zero` | An assumption is 0 and something divides by it. Excel would show `#DIV/0!` there and everywhere downstream. Change the assumption, or guard the divisor with `max(divisor, floor)`. No file is written. |
| `varies 'x' by percentage, but its value is 0` | A `pct:` axis over a zero is a grid of identical rows. Use `values:` with absolute numbers. |
| `but the gridded output 'y' does not depend on it` | The axis assumption never reaches the output, so that whole axis would print one number. Grid an output both axes move and report the headline separately, or vary an assumption the output does read. The message names both lists. |
| `defines 'formula' twice in the same block` | YAML keeps only the last duplicate key, so the first one vanished silently. Delete one. |
| `has 200 entries. A model wider than 60 columns` | Aggregate to years or quarters. |
| `is not UTF-8 text` | The spec must be a plain UTF-8 YAML or JSON file, not UTF-16 and not a binary. |
| `is a directory` | Pass the spec file itself, not the folder holding it. |

### Warnings, which do not stop the build

| Message | What to do |
|---|---|
| `has the key 'x', which this builder does not use` | A key outside the documented set was ignored. Usually a typo: the message names the closest key it does read. `tolerence:` leaves a cross-check on the 2 percent default, and nothing else would have said so. |
| `every cell of the sensitivity grid evaluates to the same number` | Both axes feed the output and the answer still does not move, so something between them absorbs it — usually a `max()` or `min()` floor that binds across the range. Widen the points, grid something upstream of the floor, or say the answer does not move here. |
| `changing 'x' by 10 percent does not move 'y' at all` | Check 2 from the Notes sheet, run on the saved file. Either a clamp is binding or the row that should connect the two is missing. Confirm the model reacts before handing it over. |
| `never evaluates 'x' at the value entered` | The axis has no base point, so the grid has no boxed centre cell and check 5 cannot be performed. Add `0` to a `pct:` axis or the entered value to a `values:` axis. |
| `sensitivity axes are ... not the two least confident` | Take it back to the user rather than suppressing it. Ties are allowed; this fires when a weaker candidate was stepped over. |
| `no cross_checks: block` | Say whether you checked. `cross_checks: []` means "nothing here is over-determined"; an absent section means "I did not look". |
