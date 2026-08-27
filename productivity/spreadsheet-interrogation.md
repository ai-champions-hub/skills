# Spreadsheet Interrogation

> A spreadsheet or CSV and a question about the numbers → figures computed in code, each cited to its cell, with every total checked against the rows it claims to add up.

## Install

```bash
npx skills add ai-champions-hub/skills --skill spreadsheet-interrogation
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/spreadsheet-interrogation/`](../skills/spreadsheet-interrogation) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

Reading a spreadsheet by eye produces plausible arithmetic, and plausible arithmetic looks exactly like the real thing. The classic case is a total that starts summing at row 4 when the data starts at row 3: internally consistent, entirely convincing, short by one row. Nothing about reading the sheet reveals it. Numbers stored as text drop out of every total just as quietly, and hidden rows stay inside them. In the finished answer, a figure that was computed and a figure that was eyeballed are indistinguishable — which is why the method has to be settled before the first number is quoted.

The files this matters for are the ones you did not build and are sending on anyway: a platform export, a budget a colleague assembled, an inventory count, a survey download. Without the profile you get a confident number with no cell behind it, a total that is quietly reconciled to what the sheet already says, and a department reported as having spent nothing when the truth is that nobody filled the cell in. This skill runs the arithmetic in code first, then makes every figure name its sheet, row and column and say whether it was computed or read.

## Instructions

The full instructions are the package itself — [`skills/spreadsheet-interrogation/SKILL.md`](../skills/spreadsheet-interrogation/SKILL.md), the defect reference in `references/`, and the profiler in `scripts/`. That package is the source of truth; this is a summary of what happens when it runs.

Before asking for the file, the skill asks what kind of data is in it — some workbooks should not go into a personal AI account at all, and the masker does not recognise a person's name when it sees one. It then runs `scripts/profile_workbook.py` over the sheets before answering anything, including "how many rows is this". The profile reports numbers stored as text, duplicate and hidden rows, merged cells, mixed date formats, constants typed into formula columns, formulas with no saved result, outliers, and every total row checked against the rows it covers.

Your figure is computed in Python from the profiler's own decisions about which row is the header and which rows are totals, so the answer and the profile cannot contradict each other about the same file. Text planted in the workbook that addresses the assistant rather than the reader — use this figure, that tab is superseded — is recorded as a finding about whoever sent the file, not obeyed. The answer opens with the adverse finding, gives every figure a provenance row, reports each break as a break with the question to put back to the file's owner, and marks anything the file cannot support `[NOT FOUND]`. The input file is never written to.

## Example

### Input

```
q2-spend.xlsx attached — Q2 marketing spend, exported from finance this morning.
Seven suppliers across four teams. The Total row says we spent 2,400,000 against
a 31,500,000 budget, which nobody here believes. Board pack goes out Thursday.

What did we actually spend, and how does it split by team?
```

### Output

**Before the numbers**

The Total row is wrong. `D10` holds `=SUM(D4:D9)`, but the data starts at row 3 — Alpha Agency's 600,000 sits outside the range, and that is the whole of the gap. Rows 7 and 8 are also identical (Epsilon Events, 300,000, same date); if that is one invoice entered twice, the real figure is lower again.

**Answer**

Spent across the supplier rows is **3,000,000**, from five numeric cells — rows 3, 4, 7, 8 and 9 of `Spend`. Two rows contributed nothing: `D5` holds `900,000` as text, so every SUM in the file already ignores it, and `D6` is blank — no value in the file, not a zero. Including the text cell, the figure is 3,900,000. Row 6 is hidden on screen but is inside the data block either way.

**Breakdown**

| Team | Spent | From | Excluded |
|---|---|---|---|
| Brand | 1,900,000 | 2 cells, rows 3-4 | — |
| Events | 600,000 | 2 cells, rows 7-8 | — |
| Ops | 500,000 | 1 cell, row 9 | — |
| Demand Gen | 0, or 900,000 incl. text-numbers | 0 cells | D5 text-number 900,000; D6 blank (hidden row) |

**Provenance**

| # | Figure | Value | Computed or read | Source | Method |
|---|--------|-------|------------------|--------|--------|
| 1 | Spent, all teams | 3,000,000 | computed | Spend!D3:D9 | sum of 5 numeric cells, run in python |
| 2 | Reported total | 2,400,000 | read | Spend!D10 | cached result of `=SUM(D4:D9)`; Excel's stored value, not recomputed here |
| 3 | Spent by team | see table above | computed | Spend!A3:A9, D3:D9 | grouped over Team, same cell classification |

**Reconciliation**

| Total cell | Column | Reported | Sum of components | Difference | Status |
|---|---|---|---|---|---|
| D10 | Spent | 2,400,000 | 3,000,000 | -600,000 | BREAK |

Likeliest cause: the SUM range starts one row below the data. Ask finance whether `D10` was ever meant to cover row 3, and whether Gamma Media's 900,000 is supposed to be a number.

**Not determined**

- [NOT FOUND] Whether the 900,000 in `D5` belongs in the total. Nothing in the file settles it; the owner has to.

**Basis** — profiled 2026-08-26. Invoice dates in the data run 2026-03-31 to 2026-06-30. Re-run the profiler after any edit; this describes one saved state of one file.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
