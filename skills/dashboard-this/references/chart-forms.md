# Chart forms and the full config

This is the reference for whoever is writing the config. Nobody has to read it to get a
dashboard.

## Contents

- [Choosing the form](#choosing-the-form) — which of the four shapes the reader's job calls for
  - [A number, not a chart](#a-number-not-a-chart)
  - [`line` — trend over time](#line--trend-over-time)
  - [`bar` — magnitude across categories](#bar--magnitude-across-categories)
  - [`share` — one total split into parts](#share--one-total-split-into-parts)
  - [Forms this builder deliberately does not have](#forms-this-builder-deliberately-does-not-have) — pie, dual axis, area, scatter, and why
- [Full config field list](#full-config-field-list) — every key, its type, its allowed values and its default
- [Reading the profile output](#reading-the-profile-output) — what each PROBLEMS FOUND line means and what to do about it
- [Aggregation traps](#aggregation-traps) — means of means, count versus count_distinct, zero versus missing
- [What the build refuses, and why](#what-the-build-refuses-and-why) — the error messages you will hit, in one place
- [Colour, contrast and the relief rule](#colour-contrast-and-the-relief-rule) — palette, contrast floors, dark mode

## Choosing the form

The data's job picks the form. Ask what the reader has to *do*, not what looks
impressive. In order of how often the right answer is each one:

### A number, not a chart

One current value is a headline tile. A one-bar bar chart and a two-slice pie are
both worse ways of showing a single number. If the whole story is "we closed 25,800
requests", that is a tile and the charts are there to say what moved.

Up to four tiles. The first is rendered as the hero at 48px. Past four they stop
being headlines and become a table.

### `line` — trend over time

Use when the reader has to see direction and level over a sequence of periods.

- `period` picks the bucket: `M` monthly is the default, `Q` for quarterly reviews,
  `W` and `D` for weekly standups and operational views, `Y` for long histories.
- Zero-based by default. A line whose axis starts at 90 makes a 2% wobble look like
  a collapse. Set `y_from_zero: false` only when the user asks for it and the
  reader is expected to read small movements; the page then prints "Axis is
  truncated" on the face of the chart.
- Periods with no rows are drawn as a break, not as zero, and the gap is listed in
  the data-quality banner. This matters: a line drawn straight across a missing
  month asserts a level that was never measured. One polyline is emitted per
  contiguous run of periods; an isolated period between two gaps is drawn as a dot.
- No more than 60 points. A daily series over four years is 1,460 points on 668
  pixels: the hover targets stack and the tooltip reports whichever was drawn last.
  The build refuses and tells you to use W, M, Q or Y, or to narrow the window.
- The final period is almost always partial. Say so in the `caveat`. This is the
  single most common way a monthly dashboard misleads.

**`series_by`** splits the line by a category. The three series drawn are the three
largest by their own aggregated size - row count under `count`, distinct values under
`count_distinct`, absolute aggregate otherwise - and everything else folds into a grey
"Other (n more)" line whose values are recomputed from the pooled rows, not summed
from the three that were dropped. That cap is deliberate:
past three lines a reader cannot follow them, and past three colours the palette
stops being reliably distinguishable for colour-blind readers. If the fourth series
is the point, filter to it instead, or build a second chart.

### `bar` — magnitude across categories

Horizontal, sorted largest first, one colour, always from zero. Up to nine
categories then "Other (n more)"; `max_categories` raises that to 20.

- One colour for every bar, not a light-to-dark ramp. The bar length already encodes
  the size; colouring by size as well spends the only free channel on information
  the chart already shows.
- Long category names are truncated to 27 half-em units of rendered width with an
  ellipsis, so a CJK label cannot overflow the card. The full name is in the tooltip
  and in the table view.
- Negative values are supported and the zero line moves; bars run left of it.
- **A large "Other" bar is this chart's display cap before it is anything else.**
  Nine is a rendering limit, not a finding about the file: a well-maintained column
  with twenty categories folds eleven of them into Other and the bucket can come out
  larger than anything real. Check the category count in the subtitle and in
  `--profile` before you write a word about coding gaps - writing "a large Other means
  the column is not maintained" over a clean column puts a false statement on a page
  someone is about to act on. An unmaintained column looks different: it shows up as a
  literal `(blank)`,
  `Unknown` or `Other` category among the named ones, or as labels that differ only by
  case, which the banner reports separately. If Other would be the **longest** bar the
  build refuses outright, because the reader takes the geometry and not the sentence
  under it. Raise `max_categories`, or filter to the categories that matter.
- **"Other" only exists for additive aggregations.** With `agg` of `mean`, `median`,
  `min`, `max` or `count_distinct` over more categories than the chart shows, the
  build refuses rather than drawing a bar that is the sum of a set of averages.
  Filter to the categories that matter, or use `sum`.
- A bar too small to see is drawn as a 1.5-unit hairline, never omitted. A value
  worth nothing is still a value, and a missing mark reads as missing data.
- The plot ends where the longest value label starts, so a label never lands on top
  of a category name and never runs off the card. Category names are truncated by
  rendered width, counting CJK and other full-width glyphs as two.

### `share` — one total split into parts

A single horizontal stacked bar, up to five segments plus Other, with the share and
the row count printed under every segment. No labels inside the segments: an
interior segment has no free end, and a label that does not fit gets clipped.

- Refuses negative values. A part-to-whole bar cannot honestly show a negative part;
  use `bar`.
- **`agg` must be `sum` or `count`.** A share is a part of a total, and a total of means,
  medians, minimums, maximums or distinct counts is not a total of anything. "Share of
  average order value by region" is the shape to watch for: with three teams at 10, 20 and
  70 hours the segments read 70% / 20% / 10% when the real share of hours is 36.8%. Same
  rule, and same reason, as the folded "Other" bucket on a bar chart - this case only
  escaped it by having few enough categories not to fold.
- Shares move when the total moves. A segment can grow in absolute terms while its
  share falls. Put that in the `caveat` every time.
- **Every** segment resting on fewer than 30 rows is named in the subtitle with its
  count, and every segment prints its row count. Not the first three: truncating the
  list in chart order drops the smallest base, which is the only one the rule exists
  for. A percentage without its base is the oldest trick in the deck.

### Forms this builder deliberately does not have

- **Dual axis.** Two y-scales on one plot invent a correlation by choosing where to
  align the scales. Use two charts.
- **Pie and donut.** Angle is hard to compare. `share` does the same job legibly.
- **Stacked columns over time.** Only the bottom band sits on a flat baseline, so
  every other band is read wrong. Use `line` with `series_by`.
- **Scatter, bubble, gauge, sparkline grid.** Out of scope. If the question needs
  one, the answer is an analysis, not a dashboard.

## Full config field list

Top level:

| Field | Required | Meaning |
|---|---|---|
| `title` | yes | Appears as the page title and heading |
| `decision` | yes | One sentence, at least 15 characters, in the user's words. The build refuses without it |
| `date_column` | for `line` | Column holding the date. Parsed leniently. With a line chart in the config, rows whose date will not parse cannot be placed on the axis and are excluded from the whole page, counted and priced in the banner. With no line chart they stay in every figure and only their unknown date is reported. Keep it either way: it is what the staleness banner is measured from |
| `dayfirst` | no | `true` for a dd/mm/yyyy export (UK, EU, Australia, India), `false` for mm/dd/yyyy. Left out, the day order is read from the column itself: one value with a day past 12 settles it. A column where every value is 12 or under either way round is read month-first and the banner says it could not be told |
| `period` | no | D, W, M, Q, Y. Default M |
| `as_of` | no | ISO date string, `YYYY-MM-DD`. Ask the user what the export is current to rather than deriving it - a Monday pull of last week's orders is current to the Friday, not to the Monday. Defaults to the latest date in `date_column` that is not in the future; rows dated after today are named in the banner rather than stamped on the header. Must not be earlier than the newest row in the file, and must not be in the future. A number, a list or a loose format is refused. On a snapshot file, where more than 10% of the value is not marked on this date, the stamp, the banner and the tile all say how much. On an event log - dates spread across the days of a month, dates on month ends that do not pile up on the newest one, or any chart plotting time - no staleness is reported, because there each row's own date is the point |
| `currency_symbol` | no | String, default `$`. Negative currency prints as `-$1,234`, sign outside the symbol |
| `headline` | yes | 1 to 4 figures. The first sum over a numeric column is also what staleness is weighted by |
| `charts` | yes | 1 to 4 charts |
| `filter` | no | `{"column": "...", "equals": ["...", "..."]}`. Case and whitespace insensitive. Reported in the footer, in the banner and on every tile, with what the removed rows were worth |
| `row_notes` | no | One column name. Its distinct values print in the "Show the numbers" table for each bar or segment, so a per-row qualifier sits beside the figure it qualifies |
| `blank_means` | no | `{"column": "why a blank there is expected"}`. Turns a missing-value finding into an explained one, with the sentence beside the count. Only for blanks that genuinely carry meaning |
| `notes` | no | LIST of sentences printed in the footer under "Notes from the person who built this". A bare string is refused; it would render as one bullet per letter |

Headline figure:

| Field | Required | Meaning |
|---|---|---|
| `label` | yes | Shown above the number in small caps |
| `agg` | no | sum, mean, median, count, count_distinct, min, max. Default sum |
| `column` | unless `agg` is count | The column to aggregate |
| `format` | no | currency, number, integer or percent. Any other value is refused, not silently ignored. `percent` prints the number as it stands and adds a `%`, so the column must already be in percentage points: 42 renders as `42.0%`, and 0.42 renders as `0.4%`. A rate computed in a spreadsheet as `=b2/a2` arrives as 0.42, so multiply it by 100 in the export. Where every value in a percent column sits between 0 and 1, the banner says so |
| `decimals` | no | Whole number 0 to 6. A string or an out-of-range value is refused |

Chart:

| Field | Required | Meaning |
|---|---|---|
| `type` | yes | line, bar, share |
| `label` | yes | Card heading |
| `caveat` | yes | At least 15 characters. What a reasonable reader could wrongly conclude |
| `agg` | no | As above. Default sum. On a `share` chart, sum or count only |
| `value` | unless `agg` is count | The column to aggregate |
| `group_by` | for bar and share | The category column |
| `series_by` | line only | Splits into up to three series plus Other |
| `series_label` | line only | Name for the single unsplit series. Default "All rows" |
| `format`, `decimals` | no | As above |
| `max_categories` | bar only | 3 to 20, default 9. The number of bars drawn before the rest fold into Other |
| `y_from_zero` | line only | Default true. False prints a truncation label |

The two tables above differ on one key and it is the one people get wrong: a headline tile
names its column `column`, a chart names its column `value`. Neither is needed under
`agg: "count"`, which counts rows. The build refuses the swap and names the key to write
instead, so it is one round trip rather than a silent wrong number.

There is no derived field, no second value column and no per-chart filter. Every figure
is one aggregation of one column, so a difference between two columns, a ratio or a
per-unit figure cannot be put on the page: conversion rate, cost per lead, on-time
percentage, percent viability, margin, variance to budget and month-on-month change all
have to arrive as a column that is already computed. Add that column to the export, or
build the arithmetic in a spreadsheet with `build-me-a-model`.

## Reading the profile output

`--profile` prints three blocks.

**Columns.** Type, missing rate, unique count and the first few values. Use the
unique count to decide what can be a `group_by`: two to nine distinct values is a
good category, several hundred is not.

**Problems found.** Each line becomes a banner entry if the column is used. A
problem in a column you do not use is not shown on the dashboard, so if it matters,
mention it to the user or put it in `notes`. Repeated column headers appear here:
pandas renames the second `Amount` to `Amount.1`, and a config naming `Amount` gets
only the first of the two, so a total can silently be half.

Three of these lines are about cells that are filled rather than blank: values in a numeric
column that are not numbers (`pending`, `TBC`, `see note`), which are dropped from every
sum, mean and median and counted nowhere else; a date column whose day/month order the
file cannot settle from its own values; and a number column whose `.` or `,` could be a
thousands separator or a decimal mark, where every value is of the form `1.375` and nothing
else in the column is decisive. That last one is read the point-decimal way - `.` is the
decimal mark, `,` groups - so a US or UK column comes out right and a European column of
whole thousands comes out a thousand times too small. The line names both readings, says
which was used, says which way the error runs and says what to ask the sender for. Only the
sender can settle it. Missing values are listed at any rate above zero, which is the same
floor the build banner uses: none.

That check reads the file as it was written, not as pandas typed it, which is the only way
it can run at all: a CSV column of `1.375` values is a float by the time anything else here
sees it, and `25.000` has become `25.0` with the three digits that made it ambiguous gone.
A workbook is exempt on purpose - an `.xlsx` cell holds a real number and there is no text
in it to misread. Expect the line on a three-decimal price, rate or per-unit column whose
values all sit between 1 and 999, and on nothing else: one value under one (`0.125`), or
one written to two or four decimals, settles the column and the line does not appear.

Blank comment fields are deliberately not in this block. They appear under **free-text
columns**, because a blank comment is not a defect and putting it beside a blank amount
dilutes the one finding that mattered. Read those columns anyway: they hold the
row-level qualifiers ("sample thawed twice", "duplicate ticket", "carried over from last
month") that change what a total means, and `row_notes` is what gets them onto the page.

**About the date column** appears when the values sit on month and quarter ends *and the
newest date carries the bulk of the file*. That is an as-of snapshot, not an event log:
gaps between months are not reported for it, no line chart over those dates would mean
anything, and what matters instead is how old each mark is, which the builder reports by
value.

Both halves are required, and the second is the one that does the work. A month-end
activity log sits on month ends too - records are stamped on the last day of the period -
but it spreads evenly rather than piling up. Treating that as a snapshot suppresses its
real
finding (a month with no rows at all) and puts a banner on it saying most of the money is
marked before the as-of date, on a file where every row is dated correctly. A snapshot
concentrates on its as-of date; a cadence does not.

**Usable columns.** The numeric and date candidates. A file with no numeric column can
still be headlined and charted with `agg: "count"` - a survey export, a ticket list or a
headcount file is often exactly that, and the worked example in SKILL.md leads with one.
What the build refuses is `sum`, `mean`, `median`, `min` or `max` over a column that is
not numeric. Date candidates have to land between 1990 and 2100 to be listed: without that
floor an identifier column of `T00001` values parses as the year 1 and takes the gap
analysis away from the real date column beside it.

## Aggregation traps

- **`mean` on a skewed column.** Revenue, order size, time to close, time to resolve,
  session length and most assay readouts are right-skewed. The mean sits above most of
  the rows. Prefer `median` and say which you used; the subtitle prints it.
- **`count` counts rows, not things.** If the export has one row per line item,
  `count` is line items, not orders. Use `count_distinct` on the order column.
- **`sum` silently skips blanks.** The banner reports the missing rate and every
  tile prints the rows behind it, so the gap between "650 rows" and "619 rows behind
  it" is visible. Point at it when you hand the file over.
- **Duplicated rows are counted once each, not de-duplicated.** The builder does not
  guess which duplicate is real. It reports the count and leaves the rows in, so the
  total matches what the source system says.

## What the build refuses, and why

Every one of these exits non-zero with a single line on stderr naming the column,
the count and the fix. None of them is a warning you can build through.

| Refusal | Because |
|---|---|
| A multi-sheet workbook with no `--sheet` | Sheet one is as often a draft as the real export. The sheet used is printed on the artifact |
| More than 60 points on a line | The marks and their hover targets overlap and the chart stops being readable |
| `mean`, `median`, `min`, `max` or `count_distinct` folded into "Other" | The Other bar would be a sum of averages: a number nothing in the business has |
| A share chart with a negative segment | A part-to-whole bar cannot honestly show a negative part |
| A share chart with `agg` other than `sum` or `count` | The segments would be percentages of a sum of averages: a total of nothing |
| `as_of` that is not an ISO string, is before the newest row, or is in the future | The as-of line is the one thing a forwarded file is read against |
| A `format` outside the four, or `decimals` that is not 0-6 | Silently dropping a currency symbol changes what the number means |
| `notes` as a bare string | It renders as one bullet per letter |
| A chart with `column` instead of `value`, or a tile with `value` instead of `column` | The two are not interchangeable. The message names the rename to make |
| A bar chart whose folded "Other" would be the longest bar | The reader takes the geometry, not the caveat. Raise `max_categories` or filter |
| `max_categories` outside 3 to 20, or on a share chart | Past twenty bars the form is a table, and a stacked bar past six segments is unreadable |
| `blank_means` or `row_notes` naming a column that is not in the file | Both print on the page; a typo would silently do nothing |
| A column of emails or telephone numbers, or a column named like an identifier | The file is built to be forwarded, and it will be. Note that personal names are only caught at 20+ distinct name-shaped values, so short name lists are your job, not the guard's |
| A filter that removes every row, a date column that does not parse, a column that is not numeric under `sum` | There is nothing honest to draw |
| `--out` pointing at the export itself, or at an existing file that is not `.html` | The page is written wherever it is pointed and the export is already in memory, so it would replace the file every figure came from with no copy to go back to. The message names a `.html` path to use instead |
| Two headers that are the same once the spaces around them are trimmed | `amount` beside ` amount ` cannot be told apart by a config, and picking one silently is a guess about where the figures came from |

## Colour, contrast and the relief rule

The palette is the `dataviz` reference instance, light and dark both selected sets.
Three of the light-mode slots (aqua, yellow, magenta) sit below 3:1 against the light
surface. The method's **relief rule** covers this: ship visible direct labels or the
table view. Every chart here ships the table view under "Show the numbers", every
share segment prints its value and base in the legend, and every mark carries a
tooltip on hover and on keyboard focus. Do not read a chart's colours as the only
channel; the numbers are always one click away and always in the print output.

Light-mode `--ink-muted` is `#6b6a65`, 5.28:1 on the card surface. It carries the
stamp line, the row count under each tile, every axis tick, the per-chart provenance
line and the small-base callout - the four things a reader who cannot ask you
anything has to be able to read. `--verify` asserts the exact value, so a palette
edit cannot lighten it back into failure.
