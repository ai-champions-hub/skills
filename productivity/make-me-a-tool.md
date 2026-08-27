# Make Me a Tool

> A calculation you rebuild every month → a self-contained HTML calculator, with the formula on screen and checks that run on load.

## Install

```bash
npx skills add ai-champions-hub/skills --skill make-me-a-tool
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/make-me-a-tool/`](../skills/make-me-a-tool) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

The calculation lives in your head and in a spreadsheet only you can read, so it stays your job. Colleagues email you for a re-run rather than trying their own numbers, and every few months you rebuild the same sum from scratch because last year's version is gone.

Handing it over is the risky part. A tool that computes the wrong thing convincingly is worse than no tool, because people stop checking it. The usual safeguard does not help: a worked example is written by the same person who stated the formula, so a misunderstanding they hold goes into the formula and into the number meant to catch it, and the file ships saying all checks pass. This skill is built around that failure — the arithmetic is yours, said back to you before any code exists, and the finished page shows every step so a recipient can audit it without trusting you.

## Instructions

The skill package is the source of truth; this is a summary of what it does when it runs.

It interviews you for every input — its unit, its starting value, and the smallest and largest figure you would ever put through the tool — then for the calculation as a sentence in your own words, a worked example you already trust, and the conventions hiding in the wording: whether a part year compounds, whether a part person rounds up. It will not supply a formula you have not stated, and where it proposes one it says so in the file's provenance line. It reads the whole thing back and waits for a yes before writing anything.

Then it writes a JSON spec and runs the package's builder. The builder refuses a spec without an invariant — something that must be true whatever the inputs are — and tests it by moving every other input across its whole range, so a worked example wearing the label does not pass. It caps each check's tolerance at half the smallest digit that output displays, so no check can pass over two numbers the page prints differently. The HTML is generated from the spec, so a change next quarter is an edit and a rebuild, never a hand edit to the page.

Full procedure in [`skills/make-me-a-tool/SKILL.md`](../skills/make-me-a-tool/SKILL.md); every spec field and error message in its `references/spec-format.md`.

## Example

### Input

```
Every time I reset my rate I rebuild the same sum in a spreadsheet, and I can never
find last year's version. I need to charge enough to take home 240k after business
costs of about 60k. I work maybe 46 weeks, 40 hours a week, but only around 60% of
those hours are billable - the rest is admin and pitching. And roughly 3% of what I
invoice never gets collected. I want the two contractors I subcontract to to be able
to put their own numbers in without asking me, and to see the arithmetic while they
do it. Last time I sent a spreadsheet, someone changed a cell and quoted off it.
```

### Output

It asks for what you did not give — chiefly one thing that must hold whatever the inputs are, offered as a question you confirm rather than invent — then reads the calculation back before writing a file:

```
Inputs:      Take-home wanted for the year, dollars (usually 240,000)
             Business costs for the year, dollars (usually 60,000)
             Weeks worked (30 to 52, usually 46)
             Hours available each week (10 to 70, usually 40)
             Billable share of those hours (10 to 100%, usually 60)
             Share of invoiced work collected (50 to 100%, usually 97)
Calculation: Billable hours = weeks x hours a week x the billable share
             Rate needed = (take-home + costs) / (billable hours x collected share)
Output:      One dollar figure per billable hour, used to set the rate card
Checks:      1,000 billable hours against 300,000 of need gives 300 an hour
Invariant:   at 100% collection nothing is written off, whatever else moves
Conventions: take-home is before personal income tax; admin and pitching are
             unbillable hours, not a business cost
Ignores:     personal income tax, cash flow timing, whether the market pays it
```

You say yes. It writes the spec, builds, and prints:

```
Wrote /Users/dani/hourly-rate.html
  6 inputs, 4 outputs, 8 built-in checks across 4 test cases, all passing
  Self-contained: no network, no storage, opens by double-clicking
  Result at the default inputs:
    Rate you need to charge: $280
    Billable hours you can invoice: 1,104
    Revenue you have to invoice: $309,278
    Revenue you invoice but never collect: $9,278
```

The page opens by double-clicking, works offline, and can be forwarded. Under the answer sits every step three ways — in plain words, as a formula in your own labels, and again with the current numbers filled in — then what the tool does not account for, and the self-check reporting pass or fail. The `.spec.json` sits beside it as the editable source.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
