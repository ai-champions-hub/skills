# Dashboard This

> A CSV or spreadsheet export → one self-contained HTML page you can email, with the file's data-quality problems named on it.

## Install

```bash
npx skills add ai-champions-hub/skills --skill dashboard-this
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/dashboard-this/`](../skills/dashboard-this) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

The same export arrives every month — spend, tickets, orders, samples, headcount, invoices — and gets forwarded, skimmed and forgotten. Charting it is the obvious fix, and it is also where the damage starts. A designed page confers authority. Once the figures are laid out well, the missing month, the rows with no date and the duplicated rows stop being visible, and an argument that should have continued quietly ends. A clean-looking dashboard over dirty data is worse than the raw export it replaced.

So nothing here gets designed until the file has been profiled and you have been told what is wrong with it, and nothing gets built until you have said what you will decide when you next open the page. Charts come last: two or three of them, four at the most. Without that order you get the thing you already have — a dozen charts nobody reads, a hero number that turns out to be a subtotal of the rows whose dates happened to parse, and no way for the reader to tell.

## Instructions

The package is the source of truth. This is what it does when it runs.

It profiles the file first and reads the problems back to you: duplicated rows, missing values, labels that differ only by case or spacing, dates that will not parse, months inside the range with no rows at all, a number column whose marks could be thousands or decimals. Then it asks what you will decide with the page, and will not accept "review performance" as the answer. It checks that sentence against what it can actually compute — every figure is one aggregation of one column, so a rate, a cost per unit or a change since last month has to exist as a column in the export before it can reach the page — and it tells you that at the start rather than at the end. Charts are then picked from the shape of the data, each carrying one sentence on what a reasonable reader could wrongly conclude from it.

A Python script does the build, which is what keeps a hostile label in the source file from reaching the page as markup. No total ever goes up quietly short: every excluded row is counted in the banner, and a headline figure that covers only part of the export prints "Not the whole file" on its own face. The build exits non-zero — naming the column, the count and the fix — on a chart with no caveat, on a folded "Other" bucket that would be the longest bar, and on a column of email addresses or telephone numbers before writing a page that is meant to be forwarded.

Full instructions, the config field list and every build refusal with its cause are in [`skills/dashboard-this/`](../skills/dashboard-this). Read the package, not this page, when you want the detail.

## Example

### Input

```
Attached: marketing-spend-2026.csv. Same export lands in my inbox on the first of
every month — 640 rows, columns are spend_date, vendor, office, team, status,
amount. I need a one-pager for Thursday's budget meeting.
```

### Output

Nothing is charted yet. The profile runs first and comes back with what is wrong with the file:

```
PROBLEMS FOUND
  - team: labels that differ only by case or spacing: 'Marketing', 'marketing '
  - amount: 38 missing values (5.9% of rows)
  - spend_date: 4 values do not parse as dates
  - spend_date: 1 month(s) inside the range with no rows at all: 2026-04
```

Then the gate — "when you open this next month, what will you decide with it?" — and a check of your answer against what the skill can compute. Cost per lead is one column divided by another, so it cannot go on the page; you hear that now, not on Thursday.

With your sentence in, you get one HTML file of about 30 KB that opens offline with no assets beside it. Three headline figures, each printing the rows behind it. Two charts, each with a "Show the numbers" table and its caveat. A banner carrying those four findings as plain sentences with counts. The as-of date, the rows read, the rows used and the source of every figure printed on the page. The build prints the same figures to your terminal, so you can recompute them against the raw file before the page goes anywhere.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
