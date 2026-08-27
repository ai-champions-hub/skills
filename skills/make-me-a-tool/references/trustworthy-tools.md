# What makes a tool trustworthy to someone who did not build it

Read this before the file goes to anyone other than the person who commissioned it.

A calculator is a claim about how something works, wearing the costume of a fact.
The person who receives it did not watch the interview, did not see the formula
confirmed, and has no way to tell a careful tool from a confident one. Everything
below exists to close that gap without asking them to take anything on faith.

## The four questions a recipient asks in the first thirty seconds

1. **Where did this formula come from?** Answered by the footer: who stated it, when,
   and that it was read back and confirmed. A tool with no named source is anonymous
   arithmetic. Nobody signs off on anonymous arithmetic.
2. **What is it actually doing?** Answered by the calculation panel: the formula in
   their own labels, then the same line with the current numbers substituted. This is
   why the calculation is never hidden in the script. A reader who can follow one
   line of arithmetic can audit the whole tool.
3. **Does it still work?** Answered by the self-check: inputs whose answer was known
   before the tool existed. It runs when the file opens, so a corrupted or edited copy
   announces itself. This is also what makes the file safe to forward: the recipient
   does not have to trust that the version they received is the version that was built.
4. **What is it not telling me?** Answered by the limits panel. A tool that lists
   nothing it ignores is either trivial or dishonest, and readers know it. If the
   tool answers a smaller question than the one that was asked - a single-flow
   illustration where a dated schedule was wanted - that belongs in the covering
   message, not only in a panel underneath the answer. By the time anyone reads the
   panel they already have a number in front of them.

## What destroys trust fastest

- **A number that changes when it should not.** Fix the calculation, do not adjust
  the display.
- **A default that looks specific.** 4.7 percent reads as researched. If nobody
  supplied it, use a round number and say in the help text that it is a placeholder.
- **A range that flatters.** A slider running to 40 percent implies 40 percent is on
  the table. Ranges are the user's statement of what is realistic, not a demonstration
  of the tool's power.
- **A wrong unit.** Percent entered as 0.08 where the formula wanted 8 is a common way
  these tools give an answer that is off by a hundred and still looks reasonable. The
  unit label and one test case at a round number catch it.
- **Precision that is not there.** Six decimal places on an estimate is a lie about
  the input quality. Match decimals to how well the inputs are actually known.
- **Precision that has been thrown away.** The opposite failure, and the worse one. A
  dose of 0.25 micrograms per mL displayed as `0` produces a dilution tool that adds
  nothing and never says why. Check the substituted calculation line, not just the
  headline: every number in it must be the number that was used.
- **Silence when the input is nonsense.** Out-of-range values get a visible note, not
  a silent clamp.
- **A sentence on the page that the page has stopped honouring.** "At the 2 percent
  conversion rate and the 18 percent service charge" printed above sliders set to 4%
  and 25% is a document that misstates its own terms, and the person who forwarded it
  cannot explain why. The builder refuses figures in the subtitle for this reason;
  every quoted figure elsewhere is a `{placeholder}` that moves with its control.
  Before sending, move two controls and re-read every sentence on the page.
- **A word for the arithmetic that is not the arithmetic.** "Compounded annually"
  over `(1 + r) ** t` with a `t` that steps in quarters is not annual compounding:
  it is fractional-period compounding, which spreads the annual rate smoothly across
  the part period. Naming that convention wrongly moves real money. On 1,000,000 at
  8% over 5.25 years, `(1 + r) ** t` gives 1,497,872.05; compounding whole years and
  accruing simple interest across the stub gives 1,498,714.64; and true continuous
  compounding, which is `P * exp(r * t)` and not this formula at all, gives
  1,521,961.56 - 24,089.51 above the line the tool actually computes. The three are
  three different conventions, and the gap lands entirely on one party, whether that
  is a supplier, a client or a budget line. If someone says "continuously
  compounded", `(1 + r) ** t` is the wrong formula: its force of interest is
  `log(1 + r)`, not `r`.
  The builder makes any fractional exponent declare `part_period` and then writes the
  true sentence beside the formula. Read that sentence against the agreement, not
  against what the tool is called.

## Before sending

- Open the file with the network switched off. It should behave identically.
- Open it once in the viewer the recipient will actually use. Some viewers will not run
  the page at all: an email client may offer no preview for an HTML attachment, and
  preview panes and document-scanning sandboxes commonly render it with scripting
  switched off. The file says so in a banner at the top and tells them
  to save it and double-click it, but read that banner yourself once so you can say it
  in the email first.
- If anyone will print it, print it. The stylesheet forces paper colours and unfolds
  the self-check evidence, so a dark-mode machine still produces a readable PDF with
  the checks visible on the page rather than a claim that they passed.
- Check that the self-check line says all checks pass, and open the table to read the
  row that says "Holds whatever the inputs are". That is the invariant, and the
  builder will not build a spec without one. All checks passing means the tool agrees
  with whoever wrote the tests; only an invariant - a share that has to land on a
  stated rate, a figure that has to be zero at a zero rate - says anything about
  whether the formula itself is right. Read the sentence on that row and satisfy
  yourself it is a property and not a worked example with a label on it.
- Re-run one period the recipient has already done another way and compare. First use
  should be a comparison, not a decision.
- Read the limits panel aloud. If a limitation would change someone's decision, it
  belongs at the top of the email as well as in the file.
- Check the defaults for anything real. Account balances, client, patient or study
  names, salaries, supplier prices and negotiated rates travel with the file to
  everyone it is forwarded to. If the recipient
  should see them, say so on purpose. If not, replace them with round numbers.

## What to say when you hand it over

The order is in step 5 of the skill. What step 5 does not say, and what matters
most here: **tell them what to do if it disagrees with their own working.** The
answer is to send it back, not to override the tool or abandon it. A disagreement
is information about the formula, and the formula is the point.

## When the calculation changes

It will. A rate moves, a fee is renegotiated, a step is added. The tool is rebuilt from
its spec, not edited in a text editor. Keep the spec file next to the tool, and change
the `formula_source` line to say who approved the change and when. A tool whose
provenance line is older than its arithmetic is worse than no tool.
