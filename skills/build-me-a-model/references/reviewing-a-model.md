# Reviewing a model someone else built

Nine checks, in order. The first four take two minutes and catch most of what is wrong with most models. Do not start at the assumptions; start at whether the thing is alive.

## 1. Is it a model at all?

Click through ten cells in the middle of the calculation, spread across rows and columns, and read the formula bar. If a cell shows a number rather than a formula, the model is dead there. One dead cell is a typo. Three is a pattern, and everything downstream of them is decoration.

This is the single most common defect, and it is invisible in a printout, a PDF, an image, or a chat summary. Ask for the file.

Faster version: in Excel, Ctrl+` toggles the whole sheet to show formulas.

## 2. Does it move?

Change one important input and watch. If the headline number does not change, the calculation is not connected to that input. If everything changes but a total stays identical, something downstream is hardcoded to the old total.

Undo afterwards. Better, work on a copy.

## 3. Where do the numbers live?

Inputs and calculations should be separable. If a growth rate is typed inside a formula in three different places, the model has three growth rates and will one day disagree with itself. Look for numeric literals inside formulas: `*1.03`, `*0.7`, `+50000`. Each one is an assumption nobody wrote down.

Exceptions that are fine: a 1 in a growth factor, 12 for months, 365 for days, 100 for a percentage conversion.

## 4. Check the first period and the last

Off-by-one errors live at the edges and are almost impossible to see in the middle. Two specific checks:

- The first period of any compounding row. Does it apply growth to a year that has not happened yet? A model that compounds one period too many overstates every figure by the growth rate itself: at 18 percent growth the answer is 18 percent too high, and it looks entirely plausible.
- The range of every total. A `SUM` that spans one column too few or one too many still returns a clean number. Click the total and look at the highlighted range, not the formula text.

Coincidentally correct totals are the reason this check exists. A wrong range often produces a number close enough that nothing looks odd.

## 5. Read the assumptions as a list, out loud

Ignore the arithmetic for a moment. Read the inputs as sentences: "300 customers, growing 18 percent a year, each paying 2,400, at a 62 percent margin." If any of those would make a knowledgeable person raise an eyebrow, the model's precision is decorative.

Then read them as a set and ask which of them determine each other. A price, a yield and an income are three facts where any two fix the third; so are a headcount, a cost per head and a payroll total, and a volume, a price and a revenue. Compute the third from the other two and see whether it matches what is on the sheet. A model can have a source and a date against every input, a confidence rating against every input, and still assert a set of things that cannot all be true at once — and that model passes every other check on this page. It is worth doing this arithmetic on the back of an envelope before anything else in the review, because when it fails, nothing downstream is worth reading.

## 6. Ask where each number came from

For every assumption: source, and date. A model that cannot answer this for its three biggest drivers is a set of opinions in a grid. Note that the biggest drivers are usually not the biggest numbers; see check 7.

Time-anchor everything. A price sheet, a quote, a rate, a fee: all of them go stale, and a two-year-old input inside a current-looking model is the failure that survives review most often.

## 7. Find out which inputs actually matter

Move each input by 10 percent and watch the headline number. Two or three inputs will dominate; the rest will barely register. Those two or three are the model. Everything else is furniture, and precision spent on furniture is wasted.

If the model has a sensitivity table, check that it varies the inputs that dominate. A sensitivity table over inputs that do not move the answer is reassurance theatre.

Two specific fakes to look for. A grid whose rows are all identical: that happens when an axis moves an input by a percentage and the input is 0, so every point on the axis is also 0. And a grid whose centre does not equal the base case: that grid is computing a different model from the one on the calculation sheet, and neither number can be trusted.

## 8. Check the shape, not just the total

Plot or eyeball the headline row across periods. Real things do not grow in perfectly smooth curves. A line that compounds identically for ten years is asserting that nothing happens: no capacity limit, no competitive response, no bad year. That may be acceptable as a base case, but it should be stated, not implied.

Look for the point where the model becomes absurd. Every compounding model has one. Knowing which period it arrives in tells you how far out the model is worth anything.

## 9. Ask what would have to be true

Take the answer and invert it. If the model says the venture returns 3 times, what does that require? A market share, a headcount, a number of customers per salesperson. Compute that implied quantity and say it aloud. Implied operating numbers are where over-optimistic models break, because a 4 percent growth assumption sounds modest and the headcount it implies does not.

---

## What none of this checks

- **Whether the structure is right.** A perfectly live model of the wrong thing is still wrong. Ask what decision the model is for before reviewing how it computes.
- **Whether the answer is achievable.** Models compute, they do not commit.
- **Whether anything was left out.** The most expensive errors are omissions: a cost line nobody thought of, a tax, a working-capital swing. Look for what is absent, which no formula check will surface.

## Reporting a review

State, in this order: whether the model is live; the defects found with cell references; the two or three inputs that drive the answer; which of those are unsourced or stale; and what the answer becomes at a reasonable downside. Do not rewrite someone's model inside the review. Fix it, or report it, not both at once.
