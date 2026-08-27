# Worked example

The spec in `assets/example-spec.yaml` and the workbook it produces. Figures below were produced by running the script, not written by hand.

It happens to be a new service line, but the shape is the one every model here has — a driver that compounds, a price, a margin, a cost that grows — so a campaign budget, a grant budget, a staffing plan or a studio's team plan differ only in what the rows are called.

## The interview it came from

The user wanted to know whether a new service line pays for itself in five years. The exchange that produced the spec, compressed:

- *What is the one number this model exists to produce?* Cumulative profit after five years.
- *Customers in year one?* 300. *Where from?* The pilot waitlist export, dated 30 June 2026. *Confidence?* High, it is a real list. *How often does it change?* Annually.
- *Growth per year?* "Call it 18 percent." *Where from?* Nowhere. It is a feel. *Confidence?* Low. Recorded with an empty source, which is why it comes out amber.
- *Revenue per customer?* 2,400 from the 2026 price sheet, medium confidence because pricing is under review.
- *Gross margin?* 0.62, from the 2025 unit economics review, page 4. Medium.
- *Team cost?* 480,000 in year one from the approved headcount plan, growing 4 percent a year per the merit budget. High and medium.
- *Setup?* 250,000 one-off, three vendor quotes from May 2026. Medium.
- *Who owns the decision?* The operations committee. Recorded as a text assumption so it appears on the workbook rather than only in the chat.
- *Anything here derived two ways?* Read back as a set, no. Customers, price, margin and cost each enter once and nothing else in the model implies them. `cross_checks: []` records that the question was asked. A model with a price and a yield and an income in it, or a headcount and a cost per head and a payroll total, would carry a real entry and the build would stop if the two sides disagreed.

Lowest confidence: growth (low) and, among the mediums, gross margin was the one the user said they would argue about. Those two became the sensitivity axes. The user confirmed that choice before the model was built.

## Build it

```bash
# $SKILL_DIR is the folder holding SKILL.md. Substitute its absolute path.
python3 "$SKILL_DIR/scripts/build_model.py" \
  --spec "$SKILL_DIR/assets/example-spec.yaml" --out ./new-service-line.xlsx
```

Console output:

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
  UNSOURCED (flagged amber in the workbook and listed on Notes): customer_growth
  warning: assumption 'customer_growth' has no source and is flagged in the workbook.
```

The base case is printed by reading the formulas back out of the saved file and evaluating them, so the number in the console is the number the spreadsheet will show.

## What lands in the workbook

**Assumptions.** Eight rows starting at row 7. Column B holds the values in blue on a pale blue fill; `customer_growth` is amber with the comment "UNSOURCED ASSUMPTION. No source was given for this number." Column G reads `sourced` or `UNSOURCED`. Column H shows the name to use in formulas. `customers_year1` is the Excel defined name for `Assumptions!$B$7`.

**Calculation.** Five rows across five columns. Nothing on this sheet is a number.

| Cell | Formula | Recalculates to |
|---|---|---|
| `C6` | `=customers_year1` | 300 |
| `D6` | `=C6*(1+customer_growth)` | 354 |
| `G6` | `=F6*(1+customer_growth)` | 581.63, shown as 582 (`format: integer`; the underlying value is not rounded) |
| `C7` | `=C6*revenue_per_customer` | 720,000 |
| `C8` | `=C7*gross_margin` | 446,400 |
| `C10` | `=C8-C9` | -33,600 |
| `C13` | `=SUM(C10:G10)-one_off_setup` | 343,804 |
| `C14` | `=G7` | 1,395,920 |
| `C15` | `=SUM(C8:G8)/(SUM(C9:G9)+one_off_setup)` | 1.12 |

Year one is a loss of 33,600. The model earns it back over years three to five. That is the shape of the answer, and it is visible only because the periods are laid out.

**Sensitivity.** Cumulative profit against growth (down the side, moved plus or minus 50 percent of 0.18) and gross margin (across the top, absolute values from 0.50 to 0.74).

| growth \ margin | 0.50 | 0.56 | 0.62 | 0.68 | 0.74 |
|---|---|---|---|---|---|
| **0.09** | -695,339 | -436,800 | -178,260 | 80,279 | 338,819 |
| **0.135** | -493,677 | -210,938 | 71,801 | 354,540 | 637,279 |
| **0.18** | -274,319 | 34,743 | **343,804** | 652,866 | 961,928 |
| **0.225** | -36,159 | 301,482 | 639,123 | 976,764 | 1,314,405 |
| **0.27** | 221,948 | 590,562 | 959,176 | 1,327,789 | 1,696,403 |

The base row and base column are shaded green. Where they cross, the centre cell is a darker green, bold, and boxed in a medium black border, and carries a comment saying so. It equals the base output exactly, and that is the check that the grid is computing the same model. If it does not match, stop. Every cell is a formula roughly 700 characters long: the whole five-year chain inlined, with the two axis assumptions replaced by references to the row and column headers, and every other assumption still pointing at the Assumptions sheet.

The table is the real deliverable of this exercise. It says the answer swings from minus 695,000 to plus 1.7 million across a range of two inputs, one of which came from nowhere. That is a more honest brief than "the model shows 344,000".

**Notes.** Eight assumption rows, seven sourced and one flagged UNSOURCED, the cross-check section recording that no quantity here is over-determined, the single structural literal `1` recorded as the only number permitted inside a formula, all eight formulas written out, the interview note, and the seven checks to run before relying on any of it.

## Prove it is live

Open the workbook, change `Assumptions!B9` (revenue per customer) from 2,400 to 2,600, and press Enter. The Calculation sheet, all three outputs, the base case on the Sensitivity sheet and every one of the twenty-five grid cells change: cumulative profit becomes 609,941 and the boxed centre cell follows it there. Nothing needs rebuilding. That is the difference between a model and a screenshot of one.

Edit an axis assumption instead and read what happens carefully, because the two axes are not the same kind of axis. Gross margin is the column axis, given as `values:` — a fixed list from 0.50 to 0.74. Change `Assumptions!B10` from 0.62 to 0.55 and the base case moves to -16,768 while all twenty-five grid cells stay exactly where they were: the grid is still evaluating those five margins, which is what an absolute axis is for. The boxed centre cell no longer equals the base case, and it will not again until 0.55 is one of the axis values and the model is rebuilt. Growth is the row axis, given as `pct:`, and behaves the other way: change it from 0.18 to 0.10 and the axis re-centres on the new value, so the centre cell and the base case stay equal, at -124,518.
