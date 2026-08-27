# Spec format

The builder reads one JSON object and writes one HTML file. Everything the tool
shows comes from this file, so anything missing here is missing from the tool.

Run `python3 "$SKILL_DIR/scripts/build_tool.py" --example` to print a complete, valid
spec you can edit rather than starting from a blank file.

**Field names are a closed list.** Every table below is exhaustive. An unrecognised
key is a hard build failure with a spelling suggestion, never a silently dropped
field. `"limitation"`, `"fromat"`, `"decimlas"`, `"unti"` and `"tolerence"` are all
plausible typos, and each one used to produce a tool with the user's limitations
missing or a dollar figure rendered as a bare number.

**Labels are a closed list too.** No two inputs, intermediates or outputs may share a
label, because every label is printed inside the formula the reader audits. Two things
called "Rate" render as "Rate - Rate", which is the opposite of an auditable tool.

## What is in this file

- [Top level - title, subtitle, formula_source, currency symbol, accent colour, and which sections are required](#top-level)
- [Sentences that quote a number - {placeholders}, and the two figures the builder refuses](#sentences-that-quote-a-number)
- [Compounding a part period - what a fractional exponent actually does, and how to say so or stop doing it](#compounding-a-part-period)
- [Inputs - number, slider, select and toggle: which control to use and the fields each one needs](#inputs)
- [Intermediates - named steps that keep the calculation panel readable](#intermediates)
- [Outputs - the eight formats and how each renders, including negatives and the two percent formats](#outputs)
- [Formulas - the arithmetic and functions allowed, and what is rejected before a file is written](#formulas)
- [Tests - what a good hand-worked case looks like, the invariant the builder insists on, and the tolerance cap](#tests)
- [When the build fails - each error message and what it means](#when-the-build-fails)

Three complete specs live in a separate file, [worked-specs.md](worked-specs.md): a
freelance rate (number and slider inputs only), an event budget (every input type,
printed in full) and a dilution for a run (a physical-quantity tool with two
invariants). Open that one when you want a finished spec to copy the shape of, this
one when you need to know what a field means or why a build was refused.

## Top level

| Field | Required | Notes |
|---|---|---|
| `title` | yes | Names the answer, not the subject. "Rate you need to charge" beats "Rate calculator" |
| `subtitle` | no | One sentence on what the tool decides. **No figures in it.** A number here is a claim about a calculation the reader can change underneath it, and the print button carries the contradiction into a PDF. Write `{input_id}` to substitute the live value |
| `eyebrow` | no | Small label above the title. Defaults to "Interactive tool" |
| `formula_source` | yes | Who stated the calculation and when, and that it was confirmed. This is printed in the footer and is the tool's provenance. Both halves are enforced: a date in any form people write one ("2026-08-14", "14 Aug 2026", "8/14/26", or a bare year) and a who, which may be a role. "Stated by the account director on 2026-08-14 and confirmed line by line" builds; "the account director" and "2026-08-14" are each refused. Where you proposed the arithmetic rather than the user, the line has to say so and name who confirmed it |
| `currency_symbol` | no | Defaults to `$`. Use `£`, `€`, `CHF ` and so on |
| `accent` | no | One hex colour, for example `#8a4b2a`. It is re-lit automatically so it reads on both a light and a dark background. Do not pass two colours |
| `built_on` | no | ISO date. Defaults to today |
| `inputs` | yes | At least one |
| `intermediates` | no | Named steps, in order. Use them; they make the calculation panel readable |
| `outputs` | yes | At least one |
| `limitations` | yes | At least one line, in the user's words |
| `tests` | yes | At least one worked case, and at least one of them declared an `invariant` |

## Sentences that quote a number

Every sentence the page prints - `subtitle`, `limitations`, an input's `help`, an
output's `note`, a step's `plain` - may contain `{some_id}`, naming any input,
intermediate or output. The builder writes the value at the defaults into the file
and the page rewrites it on every keystroke, so the words and the arithmetic cannot
drift apart. `{pref_rate}` in the subtitle of a tool whose pref slider runs 0-12% is
the difference between a document that states its own terms and one that misstates
them.

Two refusals go with it:

- Any figure in `subtitle` or `eyebrow` other than a date or a year. These print
  above the result and go into the PDF.
- A figure anywhere else in the prose that equals what a slider, number box or
  dropdown currently holds. `"It assumes the 46 weeks you work now"` over a slider
  set to 46 is refused; `{weeks_worked}` is not.

Numbers that are part of the arithmetic are fine wherever they appear - "divided by
12", "rounded up to a whole person", "the 18 percent service charge" on a toggle
whose value is fixed at 18. The builder allows a figure that appears as a literal in
one of the formulas, or that belongs to a control with only one possible value.

## Compounding a part period

`(1 + rate) ** years` where `years` can be 5.25 is not annual compounding. It
compounds smoothly at the annual rate, and on a large balance over a long period the
difference is real - the sort whoever signs off the number finds. The builder cannot
know which convention the contract, protocol or policy specifies, so it refuses to
guess: any power whose exponent can be a fraction needs `part_period` on that
intermediate or output.

| `part_period` | What the arithmetic has to be | What the page then says |
|---|---|---|
| `"fractional"` | The exponent as written, unrounded | That a part period earns the same rate per unit of time as a whole one and the figure grows smoothly, and that this is not annual compounding with a simple stub |
| `"whole"` | The exponent wrapped in `floor()`, `ceil()` or `round()` | That the period is rounded before it compounds, so a part period does not compound |

Declaring one and writing the other is a build failure, in both directions. The
sentence is written by the builder from the formula, printed beside it in the
calculation panel and added to the limitations, so it cannot drift.

To do what many agreements actually say - compound whole periods, accrue simple
interest across the stub - write it out and declare `"whole"`:

```json
{"id": "grown", "label": "Commitment grown at the preferred return",
 "formula": "principal * (1 + rate / 100) ** floor(years) * (1 + rate / 100 * (years - floor(years)))",
 "plain": "Compounded for each whole year, then simple interest for the part year.",
 "part_period": "whole"}
```

The other honest option is to take the fractions away: set the slider's `step` to 1
with `decimals` 0. Then no declaration is needed, because there is nothing to
declare. An input declared that way is treated as a whole quantity everywhere, not
only on the slider track: type 5.5 into the number box beside it and the page snaps
to 6 and says so under the control - "This tool counts in whole units, so 5.5 was
read as 6." That snap is to a whole number, not to the slider's own step, so a
step-5 slider still takes 103 as 103. Without it, the typed box was a way round the
declaration, and a fractional exponent reached the formula with no convention
printed anywhere.

Dividing a whole quantity back down puts the fraction straight back: `months / 12`
in an exponent is a part period again, whether the division sits in the exponent or
in an intermediate above it, and the builder asks for the declaration. Any derived
step counts as fractional unless it is wrapped in `floor()`, `ceil()` or `round()`.

## Inputs

Common fields: `id` (lowercase letters, digits and underscores, used in formulas),
`label` (what the user calls it, shown on screen and inside every formula),
`unit` (free text, or the word `currency` to use the currency symbol), `help`
(one line under the control).

| `type` | Extra fields | Use it for |
|---|---|---|
| `number` | `default` required, `min`, `max`, `step`, `decimals` | Amounts that vary widely. `min` and `max` are not enforced, they raise a visible warning when the typed value falls outside |
| `slider` | `min` and `max` both required, plus `default`, `step`, `decimals` | Anything the user wants to push around: rates, shares, counts. The slider is what makes the tool worth opening |
| `select` | `options` list of `{label, value}`, `default` matches one value | A choice that maps to a number: a tier, a ratio, a term. Values must be numbers because the formula does arithmetic on them |
| `toggle` | `default` is `true` or `false`, `true_value`, `false_value` | On or off. The two values default to 1 and 0, but set them to the real numbers when that reads better, for example 18 and 0 for a service charge percentage |

A `default` must sit inside `min` and `max`. Ask the user for the default rather than
choosing a round number yourself.

Every number you write here reaches the page exactly as you wrote it: `0.0000025`
arrives as `value="2.5e-06"`, not as `0`. The one limit is magnitude. Anything below
1e-12 is refused, because a number that small does not survive being typed into a
browser field; rescale the input (basis points rather than a fraction) and adjust the
formula to match.

## Intermediates

`{"id": ..., "label": ..., "formula": ..., "plain": ..., "part_period": ...}`

A named step. It can use inputs and earlier intermediates. It appears in the
calculation panel marked as a step. Break any formula longer than about one line into
intermediates: a reader who cannot follow the calculation will not trust the answer.

## Outputs

| Field | Required | Notes |
|---|---|---|
| `id`, `label`, `formula` | yes | The formula can use inputs, intermediates and earlier outputs |
| `plain` | yes | One sentence saying what this is, in words. The builder refuses without it |
| `format` | no | See the table below. Defaults to `number` |
| `decimals` | no | 0 to 8. Overrides the format's default |
| `primary` | no | Exactly one output is shown large. Defaults to the first |
| `note` | no | A short caveat printed under the value. Good place for "before tax". May quote a live value with `{id}` |
| `part_period` | only when a power's exponent can be a fraction | `"fractional"` or `"whole"`. See [Compounding a part period](#compounding-a-part-period) |
| `prefix`, `suffix` | no | Override the format's symbols |

| `format` | Shows 1234.5 as |
|---|---|
| `currency` | `$1,234.50` |
| `number` | `1,234.50` |
| `integer` | `1,235` |
| `percent` | `1,234.50%` (the value is already in percent units) |
| `percent_of_1` | `123450.0%` (the value is a fraction and is multiplied by 100) |
| `multiple` | `1,234.50×` |
| `months` | `1,235 months` |
| `years` | `1,234.5 years` |

`percent` and `percent_of_1` are the most common way to get a tool wrong by a factor
of one hundred. Decide which one the formula produces and check it against a test case.
Where a format rescales the value, the calculation panel says both: `= (800,000 -
740,000) / 800,000  =  0.075, shown above as 7.5%`. A reader who follows the
arithmetic has to land on the number printed in large type, so the two panels never
disagree.

Negative values print as `-$300,000.00`, with the sign outside the currency symbol.
Any profit-and-loss, variance or savings tool hits this on its first negative.

## Formulas

**One line each.** A formula wrapped across two lines is refused at build time. If a
formula needs wrapping to be readable, it needs to be two `intermediates`, which is
also what makes the calculation panel readable to the recipient.

Arithmetic over declared ids only. Available: `+ - * / // % **`, comparisons,
`and`, `or`, `not`, `x if condition else y`, and the functions `min max abs round
sqrt floor ceil log log10 exp pow`. `round(x, 2)` rounds half away from zero.

Rejected before anything is written: attribute access, subscripting, any function not
in that list, strings, imports, assignment, and anything containing a double
underscore. Division by zero returns "check inputs" on screen rather than a wrong
number, and a spec whose defaults divide by zero is rejected at build time.

## Tests

```json
{"name": "Hand-worked base case", "tolerance": 0.005,
 "inputs": {"guests": 100, "venue_fee": 10000},
 "expect": {"per_head": 215, "servers": 5}}
```

Inputs not listed use their defaults. Every expected value is recomputed in Python at
build time and again in the browser when the file opens. A mismatch is a hard build
failure with both numbers printed.

`tolerance` defaults to the tightest slack the checked outputs allow and never to
more than 0.01. It is capped at half of the smallest digit that output displays, as
displayed: 0.5 on a figure shown to the dollar, 0.005 on one shown to the cent,
0.0005 on a figure shown to three places, 0.0005 on a `percent_of_1` shown to one
decimal, whose digit is a tenth of a percentage point rather than a tenth of the raw
fraction. Half the last digit on screen is the most a rounded answer can be out by,
so nothing lifts the cap above it: a check that passes can never hide two numbers
this page prints differently. On a figure smaller than the digits it is shown to,
half a digit would be the answer, so the cap shrinks with the figure and an answer of
0.002 mL cannot certify an expectation of 0.01. Tolerance exists to absorb rounding,
not disagreement, and the cap has to hold at every scale - a percentage of the
expected value does not. 0.5% of a $2,000,000 budget is $10,000, and $10,000 on a
quote, a purchase order or a grant line is not rounding slack to anyone who receives
it. Widening tolerance was the one available
way to make a wrong
formula certify itself, and the shipped file would then tell its recipient
"Self-check: all checks pass".

Good tests: a case the user has already done by hand; a case with round numbers you
can check mentally; a case where one input is at its extreme, which catches sign and
division errors. Three is a reasonable number. One is the minimum, and that one has to
be the invariant below, so a tool with a single test has no hand-worked case at all and
should be described to the user as lightly checked.

Do not write tests by running the formula and copying its answer. That proves the tool
agrees with itself.

**One of them must be an invariant, and the builder refuses the spec without one.**
A hand-worked example is written by whoever stated the formula, so a misunderstanding
they hold is baked into the formula and into the number meant to catch it, and the
file ships saying "all checks pass". An invariant is a value you know from the shape
of the calculation without computing it. Declare it with `invariant`, a sentence
saying what the property is, which the page then prints beside that row of the
self-check table:

```json
{"name": "Stock already at working strength, so no buffer is added", "tolerance": 0.0005,
 "invariant": "If the stock is already at the working concentration there is nothing to let it down with, whatever the volumes.",
 "inputs": {"stock_conc": 10, "working_conc": 10},
 "expect": {"diluent_volume": 0, "dilution_factor": 1}}
```

**List only the inputs the property fixes.** Everything you leave out, the builder
moves - to each end of its stated range, three places across it, every option of a
dropdown, both sides of a toggle, and all of them together - and the expected values
have to survive every one. That sweep is what separates the two kinds of check: a
worked example stops holding the moment anything moves, and is refused with the input
and the value that broke it. A check that pins every input the tool has is refused
too, because a property that holds at exactly one set of numbers is a worked example
with a label on it.

**Leave free at least one input the asserted output actually reads.** Freeing inputs
is not the same as exercising the answer with them. Pin everything an output really
depends on and the sweep can only move controls that output never looks at: the value
cannot move, so the check cannot fail, whatever the formula says. That is a worked
example with an extra step, and it is exactly how a tool whose "margin" is really
markup ships marked verified - pin the cost and the price, leave a jobs-per-month
control free, and the sweep proves nothing. So the builder distinguishes two kinds.
An **independence claim** - "servers are set by the head count and the service level,
so no price on this page moves them" - is allowed and printed, but it is true by
construction and cannot catch a misunderstanding the formula already contains, so it
does not satisfy the requirement. A spec whose every invariant is of that kind is
refused. At least one has to be a **binding** invariant, whose asserted output really
does depend on something left free.

The same shape works anywhere: zero the rate and the fee is zero, drop below the
threshold and the answer stops moving, switch every add-on off and the total collapses
to the plain sum. Where the property is a relationship rather than a fixed number -
"with no service charge the cost per head is exactly the total over the guests" -
expose the gap as an output so it is on screen, and assert that it is zero. Note what
does not work: "the parts add back to the total" is satisfied by a wrong split as
easily as a right one, which is why the dilution example in
[worked-specs.md](worked-specs.md) checks that sum as an ordinary worked case and not
as one of its invariants.

## When the build fails

| Message contains | What it means |
|---|---|
| `not a declared input` | A formula uses a name that does not exist. Usually a typo in an id |
| `does not produce the expected answer` | The formula and the test disagree. Take it back to the user. Do not edit the expectation |
| `computes as a step but never displays` | A test expects an intermediate. A check can only assert a number the page prints: move that step into `outputs` |
| `is an input rather than something the tool works out` | A test expects an input. Set it under the test's `inputs` and assert the output it moves |
| `does not compute at its own default inputs` | Division by zero, or a root or logarithm of a negative number, at the defaults |
| `outside the stated range` | A default sits outside its own min and max |
| `unknown format` | Check the format table above |
| `disallowed text` or `is not allowed` | The formula contains something that is not arithmetic |
| `must list at least one thing this tool does not account for` | Ask the user what it ignores. Do not invent limitations |
| `says nothing about when` | `formula_source` names a person or a role but gives no date. Add the date the calculation was stated |
| `has to name who stated the calculation` | `formula_source` is a date and nothing else. Name the person or the role it came from |
| `--out points at the spec file` or `--out ends in .json` | The output path names a spec rather than the page. The builder refuses instead of writing HTML over it, and prints the `.html` path to use |
| `unknown field(s)` | A misspelled key. The message names the field it thinks you meant |
| `already used by` | Two inputs, steps or outputs share a label. Ask the user what they call each one |
| `a formula must be a single line` | A wrapped formula. Split it into intermediates |
| `wider than rounding slack` | The tolerance is looser than half the last digit the output shows, so it would absorb a real disagreement. Tighten it or fix the formula. Never widen it further |
| `is an invariant` | No check declares `invariant`. Every one of them re-runs the arithmetic the tool implements. Ask the user question 7 of the interview and add one |
| `does not hold as one` | A check declares `invariant` but stops holding when an input it left free is moved. It is a worked example. Either pin the input the property needs, or assert the quantity that really is fixed |
| `fixes every input` | An `invariant` that names every input the tool has. Leave out the ones the property does not fix |
| `none of them can fail` | Every `invariant` in the spec pins all the inputs its asserted output actually reads, so the sweep can only move controls that output never looks at and no check can fail. Add one whose answer really depends on something left free |
| `smaller than 1e-12` | A units mistake. Rescale the input and the formula together |
| `is not UTF-8 text` | The spec file was saved as UTF-16. Re-save it as UTF-8 |
| `goes into the PDF` | A figure in the subtitle or eyebrow. Use `{id}`, or leave the number out |
| `happens to hold right now` | A sentence quotes a value the reader can change. Use `{id}` |
| `is no input, step or output` | A `{placeholder}` naming something the tool does not compute |
| `not annual compounding` | A power over a period that can be a fraction. Declare `part_period` |
| `is not rounded` / `earns nothing` | `part_period` and the arithmetic disagree. Fix whichever is wrong |
| `no convention for it to describe` | `part_period` on a step with no fractional power. Remove it |
| `node is not on PATH` | `--verify` cannot certify a page it could not execute. Install Node, or run `--verify` once on a machine that has it, before you trust a build |
