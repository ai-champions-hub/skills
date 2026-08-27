---
name: dashboard-this
description: "Turn a CSV, Excel or spreadsheet export into a dashboard - one self-contained HTML page with headline numbers, two to four charts, a plain-English data-quality banner and a 'data as of' date, that opens offline and can be emailed on. Use for 'make me a dashboard from this spreadsheet', 'build a report from this CSV', 'chart this export', 'a one-pager for the monthly meeting', 'I get this file every month and nobody reads it'. Works on any recurring export - campaigns and spend, tickets and incidents, orders and shipments, samples and readouts, survey responses, headcount, inventory, invoices. Do NOT use for a live-formula spreadsheet (build-me-a-model), a calculator with live inputs (make-me-a-tool), querying a spreadsheet (spreadsheet-interrogation), or a concept diagram (explain-it-visually)."
license: MIT
compatibility: Python 3.11 with pandas, numpy and openpyxl. Preinstalled in Claude's code-execution sandbox. NOT preinstalled on a laptop - if the first command fails with ModuleNotFoundError, run `python3 -m pip install --user pandas numpy openpyxl` once. No network access at build time or at view time. The script writes only to the output path it is given.
metadata:
  summary: "A spreadsheet export becomes one self-contained page you can email."
  runtime: code+packages
---

# Dashboard This

A clean-looking dashboard over dirty data is worse than the raw export, because it ends
an argument that should have continued. That is the failure this skill exists to prevent,
and it sets the order of work: profile the file, get the decision, then design. Never the
other way round.

> All script and file paths below are relative to this skill's own directory.
> Resolve them against the skill directory, not the current working directory.
> If a copy-pasted command fails with "can't open file", prefix the script path with
> the skill directory you found this file in, and put quotes round the whole path -
> these directory names contain spaces, and an unquoted path silently becomes two
> arguments.
> `~/Downloads/export.csv` stands for the user's file. Substitute wherever it actually
> is, which for an uploaded file is not a Downloads folder.

**Capability this uses:** code execution and file creation. Without it switched on
(Settings, then Capabilities) no file can be produced and this skill cannot run.
In Claude's sandbox pandas, numpy and openpyxl are already there; on your own machine
they usually are not. If the first command below fails with `ModuleNotFoundError`, run
`python3 -m pip install --user pandas numpy openpyxl` once and run it again.
Nothing here is legal, tax, medical, investment or compliance advice.

**Fastest path.** Three commands and one question. Profile the file, ask the Step 2
question, then start from `--example snapshot` and edit it rather than writing a config
from scratch. The two files in `references/` are lookups, not prerequisites: open
`chart-forms.md` at the one section you need, and `honest-dashboards.md` before the file
leaves your hands.

## What you produce

One HTML file, typically 12 to 40 KB (`--verify` asserts that range against a built
artifact in `scripts/build_dashboard.py` - grep the skill before changing it) and up to about
70 KB at the four-chart cap, no folder of assets. It contains:

| Band | Contents |
|---|---|
| Header | Title, the decision this informs in the user's own sentence, and one stamp line: data as of, rows read and rows used, source file and sheet, build date |
| Data quality | A banner listing every problem found in the file, in plain sentences, with counts. Rows missing from the figures come first, then marks older than the as-of date, weighted by the value they carry rather than counted in rows. Absent only when nothing fired |
| Headline | Up to four figures. The first is the hero. Each shows the number of rows behind it, and prints "Not the whole file" on its own face when it covers only part of the export |
| Charts | Up to four. Each has a subtitle saying what it is, a note saying what it could mislead about, a source line, and a "Show the numbers" table of the same values |
| Footer | Where every figure came from, line by line, plus what the file is and is not |

Light and dark both, a theme button, tooltips on hover and keyboard focus, no
internet, no storage, no tracking. It prints with the tables expanded.

## What this skill cannot do

Read this before Step 2, because two of these decide whether the decision the user
states can be put on the page at all. None of them has a workaround inside this skill.

- **No arithmetic between columns.** Every figure is one aggregation of one column:
  sum, mean, median, count, count_distinct, min or max. There is no derived field, no
  subtraction, no ratio, no per-unit. Anything that is one column divided by or taken
  away from another **cannot be computed here**: conversion rate, cost per lead, click
  rate, on-time percentage, first-time-right rate, percent viability, fold change,
  utilisation, gross margin, variance to budget and change since last month are all
  ruled out. One of those is usually the headline number, so check it first. If the
  decision needs a difference or a ratio, say so at Step 2 and pick one: add the column
  to the export first - most reporting tools will export a computed field, and one
  spreadsheet formula dragged down a column does it in a minute - then point this skill
  at it; or build the whole thing with `build-me-a-model` instead. Do not put the two
  ingredients on the page and leave the reader to subtract them; a reader takes two
  figures as two facts, not as an instruction.
- **One filter, and it applies to the whole page.** You cannot show a chart of one
  region beside a total for all of them. That is two dashboards and two configs.
- **A bar chart is nine categories by default**, up to 20 with `max_categories`
  (`MAX_BARS` and `MAX_BARS_HARD` in `scripts/build_dashboard.py` - grep the skill
  before changing them). If the folded "Other" would be the longest
  bar, the build refuses rather than printing a bucket as the biggest thing the reader
  sees. Raise the cap or filter.
- **The identifier guard catches column names, email addresses and telephone numbers.
  It does not reliably catch personal names.** A column of three or four surnames
  passes it, because a two-word capitalised value is the same shape as "Customer
  Success" and refusing that shape would refuse half the category columns in the world.
  The guard only fires on a column that is mostly name-shaped **and** has 20 or more
  distinct values. Open the grouping columns and look at them yourself before you
  build; `--profile` prints the first values of every column for exactly this.
- **It reads one file.** No joins, no second sheet alongside the first, no prior
  period unless it is a row in the same export.

## Requirements for every output

The builder enforces most of these and exits non-zero when one fails. They are here so
you design to them rather than discover them.

- **Every label from the file reaches the page as text, not as markup.** The script
  builds tooltips with `createTextNode`; a label reading `img src=... onerror=...` once
  round-tripped through `getAttribute` and fired. Hand-written HTML reintroduces it, so
  run the script.
- **A line breaks at any period with no rows.** A single polyline through a missing
  month asserts a level nobody measured, on the same page as a banner saying it does not.
- **An "Other" bucket appears only on a sum or a count.** Folding a mean, median, min,
  max or distinct count produces a bar nothing in the business has. Filter to the
  categories that matter, or switch the chart to `sum`.
- **Series rank by their own size**, by row count or by aggregated value, never by
  position in the file.
- **Every percentage over a base under 30 carries that base beside it** (`SMALL_BASE`
  in `scripts/build_dashboard.py` - grep the skill before changing it), named in the subtitle with
  its count. Naming only the first few drops the smallest base, which is the one that
  matters.
- **A truncated axis prints "Axis is truncated" above the caveat.** `y_from_zero`
  defaults to true; the user asks for a truncated axis, you do not choose it for them,
  and the label stays on the page once it is there.
- **The header and the footer both carry the as-of date and the row count.** An `as_of`
  that is a number, a list, a date before the newest row, or a date in the future is
  refused outright. A row dated in the future cannot supply one either: the date the
  builder derives is taken from the newest row that has actually happened, and the rows
  dated later are counted in the banner rather than stamped on the header.
- **An as-of date is a claim about the numbers, not about the export.** On a snapshot -
  a `date_column` is set, no chart plots time, and the dates sit on period ends or repeat
  across rows - the builder measures how much of the *value* carries the as-of date,
  weighted by the first figure on the page rather than counted in rows. Where more than a
  tenth of it does not (`STALE_TRIGGER` in `scripts/build_dashboard.py` - grep the skill before
  changing it), the banner leads with it ("3 of 10 rows, $33,000,000 of
  $40,000,000, 82%, do not carry the as-of date"), the stamp says what share does, and
  the figure itself carries the same sentence. A stock count where two pallets were last
  counted in December, a project list where the biggest budget was last reviewed in 2023,
  a sample inventory where the oldest boxes were never re-weighed: in each of those the
  age of the rows is the data-quality story, and a blank field count is not.
- **A figure over part of the file says so where the figure is.** If any row is
  excluded, by the filter or by an unusable date under a time chart, the banner opens
  with the count and the value that is missing from the total, and every headline tile
  prints "Not the whole file". A total that is a subtotal is never presented as the
  whole.
- **The user picks the sheet in a multi-sheet workbook.** The build stops and lists
  them; sheet one is as often "Draft, do not use" as it is the real export.
- **The export itself is never written over.** `--out` takes a `.html` path; pointing it
  at the input file, or at an existing file that is not an HTML page, is refused before
  any work, because the export is in memory by then and there would be no copy to go back
  to. An existing `.html` at that path is replaced without asking.
- **Excluded rows are counted in the banner and in the footer.** Rows dropped by an
  unparseable date or by the filter, and missing values at any rate above zero,
  including nine rows in a thousand.
- **A number is read with the convention its own column uses.** US `1,234.56`, European
  `1.234,56` and Swiss `1'234.56` all come out right, and so does an ordinary three-decimal
  column of unit prices, FX rates, lab readings or per-unit costs. A grouping mark always
  has exactly three digits after it and never stands last in a number that has decimals,
  which is what separates `0.125` the price from `1.234` the thousand. Where a column's own
  marks genuinely cannot settle it - every value of the form `1.375`, with nothing else in
  the column decisive - the point is read as a decimal point and the comma as a thousands
  separator, and the banner names the reading that was **not** taken and which way the error
  would run: a European file whose thousands are written `1.375` comes out a thousand times
  too small here, and only the sender can settle it. Expect that banner line on a three-decimal
  price, rate or per-unit column whose values all sit between 1 and 999. One value under one
  (`0.125`), or one written to two or four decimals, settles the column and the line does not
  appear - which is why most exports never see it.
- **Four charts is the cap and three is usually right.** Each chart earns its place
  against the stated decision. A chart added because the space looked empty is how the
  file nobody reads got made in the first place.

**Never put personal identifiers into a file meant to be shared.** The builder stops on
a column whose name contains an identifier word, on a column holding three or more distinct
email addresses anywhere in it, and on a column whose values are mostly telephone numbers,
sampled across the whole column rather than the first few hundred rows. Personal names are
the case it does **not** cover reliably: it only fires at 20 or more distinct name-shaped
values, so a column holding four customer or patient surnames builds clean and prints them
on the face of the dashboard. That check is a backstop, not a control. You are the control:
read the values of every column you group by, and of anything you pass to `row_notes`.
When the guard does fire, take it back to the user and ask whether the column can
be dropped or the export re-pulled without it; `--allow-identifiers` is for the case they
have confirmed in writing, not for making an error go away.

## Step 1. Profile the file, before anything else

```bash
python3 scripts/build_dashboard.py --input ~/Downloads/export.csv --profile
```

This prints every column with its type, missing rate and unique count, then a
PROBLEMS FOUND block: duplicated rows, repeated column headers, missing values,
labels that differ only by case or spacing, values in a numeric column that are not
numbers, a number column whose marks could be thousands or decimals, a date column whose
day/month order the file cannot settle, dates that do not parse, and months inside the
range with no rows.

Two blocks under it matter as much as the problems. FREE-TEXT COLUMNS names the comment
fields, whose blanks are not defects and are kept out of the problem list; read their
values, because "sample thawed twice", "duplicate ticket, see #4471" and "carried over
from last month" live there and nothing puts them on the page unless you set
`row_notes`. ABOUT THE DATE COLUMN appears
when the dates sit on month and quarter ends **and pile up on the newest one**: that is a
snapshot - a stock count, a headcount list, an open-project list - rather than an event
log, month gaps in it mean nothing, and a line chart over those dates would be nonsense.
A month-end activity log sits on month ends too, so the pile-up is what separates them -
six records in January and six in June is a cadence, and there the empty April is the
finding.

**Read that block out to the user before you propose a single chart.** If the file
has a hole in it, they need to know now, not after they have forwarded the file to
a board. Add `--date-column NAME` to check gaps against a specific column.

A multi-sheet workbook stops here and names its sheets. Ask which one is the real
export and pass `--sheet "NAME"`. The chosen sheet is printed on the dashboard.

## Step 2. Get the decision. This is a gate

Ask, and wait for an answer:

> "When you open this next month, what will you decide with it?"

Then ask what they would do differently if the number were much worse, and who
sees it. A dashboard with no decision behind it becomes twelve charts nobody reads,
which is exactly the thing they already have.

The builder refuses a config whose `decision` is shorter than fifteen characters.
Do not satisfy it with "review performance". Put their sentence in, verbatim.

Then check their sentence against what this skill can compute, before you design
anything. Most real decisions are stated as a difference or a ratio - conversion rate,
cost per unit, on-time percentage, percent viability, margin, variance to budget, change
since last month. This builder aggregates one column at a time and cannot compute any of
those (see "What this skill cannot do" above). If theirs is one of them, say so now, in
one sentence, and offer the two honest routes: add the derived column to the export and
chart it here, or build it in a spreadsheet with `build-me-a-model`. Finding this out at
Step 5 wastes their afternoon; finding it out after the file has been forwarded to forty
people is worse.

Last, ask **what date the export is current to**, because nothing in this skill can find
that out and the file itself cannot say it. That answer is `as_of`, and it is not always
the newest row: a Monday pull of last week's orders is current to the Friday, and a stock
count keyed in over three days is current to the day the counting finished. If they do not
know, leave `as_of` out - the builder then stamps the newest date in the file that has
already happened - and tell them at Step 6 which date it used.

## Step 3. Pick the charts from the shape of the data

Two or three charts. Four is the hard cap. The table below is usually enough; when it
is not, jump to [Choosing the form](references/chart-forms.md#choosing-the-form) rather
than reading that file end to end.

| The reader has to | Form | `type` |
|---|---|---|
| See one current number | headline tile, not a chart | (headline) |
| See a trend over time | line, zero-based | `line` |
| Tell a few series apart over time | line with `series_by`, three series then Other (`MAX_LINE_SERIES`) | `line` |
| Compare magnitude across categories | horizontal bar, one colour, sorted | `bar` |
| See a split of one total | single stacked bar with shares and bases | `share` |

Every chart needs a `caveat`: one sentence on what a reasonable reader could
wrongly conclude from it. Partial final period, small base, folded tail, a label
that is not maintained. The builder refuses a chart without one.

## Step 4. Write the config

```bash
python3 scripts/build_dashboard.py --example > /tmp/dash-config.json            # has a line chart
python3 scripts/build_dashboard.py --example snapshot > /tmp/dash-config.json   # no time axis
```

Two worked configs, and the second is the more common shape: a file with one as-of mark
per row - a stock count, a headcount list, an open-project list, an inventory - where
nothing is plotted over time. Take `snapshot` unless the reader has to see a trend across
periods. This is the shape of the first (`--example` prints a spend export; the same
fields work on any dated log):

```json
{
  "title": "Support requests, July 2025 to June 2026",
  "decision": "Whether to put next year's headcount into the self-serve help centre or keep it on the front line.",
  "date_column": "opened_date",
  "period": "M",
  "as_of": "2026-06-30",
  "headline": [
    {"label": "Requests opened", "agg": "count", "format": "integer"},
    {"label": "Median hours to close", "column": "hours_to_close", "agg": "median", "format": "number", "decimals": 1}
  ],
  "charts": [
    {"type": "line", "label": "Requests by month", "agg": "count",
     "format": "integer",
     "caveat": "June is a partial month in this export, so the last point is not like-for-like."},
    {"type": "bar", "label": "Requests by team", "agg": "count",
     "format": "integer", "group_by": "team",
     "caveat": "Team is stamped when the request is first routed and is never restated, so a request that changed hands sits under the team that opened it."}
  ],
  "filter": {"column": "status", "equals": ["Closed"]},
  "notes": ["Requests with no close time are counted but are not in the median."]
}
```

**Which key names the column is the one thing this config does not make obvious, and both
charts above dodge it by counting rows.** A headline tile names its column `column`. A chart
names the same thing `value`. They are not interchangeable, and only `agg: "count"` works
without either, because it counts rows rather than a column:

```json
{"type": "line", "label": "Median hours to close by month", "agg": "median",
 "value": "hours_to_close", "format": "number", "decimals": 1,
 "caveat": "A median hides the long tail, so a month whose worst cases got much worse can look flat here."}
```

The build refuses the swap and names the key to write instead, so it costs a round trip
rather than an afternoon - but it is a round trip you do not need to spend.

`agg` is one of sum, mean, median, count, count_distinct, min, max, and a `share` chart
takes only sum or count (`ADDITIVE_AGGS` in `scripts/build_dashboard.py` - grep the skill before
changing it). `format` is currency, number, integer or percent, and nothing else
(`FORMATS`, same file, same rule); `percent` prints the column as it stands, so 0.42
renders as 0.4%, not 42%.
`decimals` is a whole number 0 to 6. `format` and `decimals` mean the same thing and are
set the same way on a headline tile and on a chart. `currency_symbol` is one string for the
whole page, `$` unless you set it - `£`, `€`, `CHF ` - and it is used by every figure whose
`format` is currency. `notes` is a list of sentences, never a bare string.
`period` is D, W, M, Q or Y, and a chart may not exceed 60 points (`MAX_PERIODS` in
`scripts/build_dashboard.py` - grep the skill before changing it). `as_of` defaults to the
latest date in the file that is not in the future; it must be an ISO date, no earlier than
the newest row and not in the future. `dayfirst` is true or false and settles a dd/mm/yyyy
export; leave it out and the day order is read from the column. Full field list in
`references/chart-forms.md`.

`date_column` is required only for a line chart. It is safe to keep on a file with no
time chart and usually right to: it is what the staleness banner is computed from, and
a date no chart plots never removes a row from a total - the rows whose date is
unreadable stay in every figure and the banner says their date is unknown. Under a line
chart those rows cannot be placed on the axis, so they are excluded from the whole page;
the banner opens with what that costs and every tile says it is not the whole file. Set
`as_of` yourself either way, from the answer Step 2 asked for; leave it out only where the
user did not know, and say so when you hand the file over.

Three fields worth setting on any file whose rows carry qualifiers:

| Field | What it does |
|---|---|
| `row_notes` | Names a comment column. Its distinct values print in the "Show the numbers" table beside the figures they qualify, instead of ending up as prose under the footer |
| `blank_means` | `{"close_date": "requests still open have no close date"}`. A blank that means something is reported as expected rather than as a defect, with the explanation beside the count. Use it only where the blank genuinely is expected; it is not a way to quiet a real gap |
| `max_categories` | Bar charts only, 3 to 20. Raise it when a well-coded column has more categories than the default nine and the folded Other would dominate the chart |

## Step 5. Build it

```bash
python3 scripts/build_dashboard.py --input ~/Downloads/export.csv --config /tmp/dash-config.json --out ./support-requests.html
```

| command | what it does |
|---|---|
| `python3 scripts/build_dashboard.py --input FILE --profile` | reports what is wrong with the file and stops |
| `python3 scripts/build_dashboard.py --input FILE --profile --json` | the same profile as JSON |
| `python3 scripts/build_dashboard.py --example` | prints a worked config for a file with a time axis |
| `python3 scripts/build_dashboard.py --example snapshot` | prints a worked config for an as-of file with no time axis |
| `python3 scripts/build_dashboard.py --input FILE --config CFG.json --out ./name.html` | builds the dashboard and prints every headline figure with its row count |
| `python3 scripts/build_dashboard.py --input FILE --sheet "Q2" --config CFG.json --out ./name.html` | picks a sheet in a multi-sheet workbook |
| `python3 scripts/build_dashboard.py --verify` | self-test over two fixtures with deliberate defects: a hostile value, a missing month, a small base, a snapshot whose stale marks are few in rows and most of the value, a three-decimal column that must not be read as thousands, and the refusal paths for identifiers, dates, formats, folds, category caps and sheets |

Every failure exits non-zero with one line on stderr. **Read that line and act on it.**
It will name the column, the count and the fix. Do not work around it by dropping the
chart; take it back to the user.

A green `--verify` proves the builder still behaves, not that your config is right. It
runs on its own fixture and never touches the user's file.

The build prints the headline figures with the rows behind each one, and prints a
`ROWS EXCLUDED` line above them whenever any row is missing from the totals, with what
those rows are worth. Read all of it back to the user before you send the file.

Do not rely on the user having an expectation to check the hero figure against. Someone
opening a quarterly export for the first time has none. Recompute the figures yourself,
from the raw file, and compare them to the list the build just printed - **every headline
tile, not only the hero**, because one tie-out on the first number says nothing about the
other three:

```bash
python3 -c "
import pandas as pd
d = pd.read_csv('~/Downloads/export.csv')                 # add sep=';' for a European export
print('rows', len(d))
print('sum   amount', d['amount'].sum())                  # one line per headline tile:
print('count rows  ', len(d))                             # the same column and the same agg
print('median hours', d['hours_to_close'].median())       # as the config asks for
"
```

Then spot-check one chart. Open "Show the numbers" under it, take one period or one
category, and recompute that single cell with a `groupby`. A chart is drawn from the same
aggregation as the tiles, so one cell agreeing is enough to place the whole chart; one
cell disagreeing is a finding, not a rounding difference.

Where a figure and your own total differ, the difference is the filter, an excluded row or
a column whose decimal mark the banner has flagged - and the page has to say which before
it goes anywhere.

## Step 6. Hand it over

Say, in this order: where the file is, the one thing the dashboard says, what the
data-quality banner is telling them, the as-of date and where it came from - their
answer, or the newest row in the file because they did not have one - and that it works
offline and can be forwarded. Then ask them to check one figure against something they already
know. First real use should be a comparison, not a decision.

## Traceability

Every number on the page is computed from the source file by the script. Nothing is
estimated, forecast, benchmarked, annualised, extrapolated or filled in. No prior year
that is not in the export, no industry benchmark, and no target line the user did not
hand you as a number. If a figure cannot be computed, the page says "not available"
rather than showing a zero.

Only two things on the page are not from the file: the decision line and the caveat
under each chart. Both are commentary, both are labelled as commentary in the footer,
and both must be the user's own words or a statement they have confirmed. If you find
yourself wanting to write "the drop was caused by the new intake process", stop: that is
a claim the file does not contain. Put the chart up and let them say it.

## Files

- [Chart forms, the full config field list, and every build refusal with its cause](references/chart-forms.md).
  Read at Step 3 and Step 4, to pick a form and get the config right first time. It is
  long; open the table of contents at the top and jump to the section you need rather
  than reading it end to end.
- [What separates a dashboard from a persuasion device](references/honest-dashboards.md).
  Read before the file goes to anyone who cannot ask you a question - a client, a
  leadership team, a regulator, the whole company - to understand what a well-built
  dashboard can still get a reader to believe.
- `scripts/build_dashboard.py` — run it. Do not read it to work out what a field is called
  or why a build was refused: every field, every default and every refusal is in
  `references/chart-forms.md`, and reading 3,000 lines of Python to find one key name is the
  slow way to the same answer. The one case that earns opening it is a disagreement between
  what these documents say and what the script actually does. Read it then, and say plainly
  which one was wrong - the documents are the thing that gets fixed. Do not write the HTML
  by hand in any case; the escaping in this script is what keeps a hostile label in the file
  from becoming markup on the page.
