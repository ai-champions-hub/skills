# Worked example

<!-- checker: this file is commentary. The brief itself lives in assets/fixture_worked_example.md
     and is asserted clean by `python3 scripts/check_brief.py --verify`. Do not paste a copy of
     the brief back into this file: a second copy will drift from the one the checker asserts,
     and the exemplar the model imitates will stop being the exemplar the tool accepts. -->

**The brief is `assets/fixture_worked_example.md`. Read that file.** It is the artifact to
pattern-match against, and it is the file `--verify` audits, so it is guaranteed to pass the
checker the skill tells you to run. This file explains where it came from and what to notice.

Fictional. Names, figures and dates are invented for illustration and must not be reused as
facts. The point is the shape, the marking discipline, and the way the two cruxes come apart.

## What was supplied

The support lead pasted: a two-paragraph description of the argument in his own words, the
release plan naming 30 September, and one message thread of nine messages between him and the
project lead. Nobody from the other side of the argument was interviewed by the person
requesting the brief.

That produces `UNSOURCED` (the support lead's framing is a summary, not a document) and
`ONE-SIDED` (both positions described by one participant, though the thread does contain the
other party's own words on two points).

The requester is the support lead. So the support lead is **Side B** throughout and the
project lead, who is absent, is **Side A** and is written first in every table. That ordering
is not cosmetic: whichever side is written first anchors every row after it.

## What to notice about this brief

- **Every quotation carries a locator.** `Msg 6:`, `msg 7`, `[user summary]`. A quotation with no
  locator is a fabricated quote in either source mode, and the checker fails it. Where no
  record exists the cell reads `NO RECORD SUPPLIED` — not a plausible reconstruction in quotes.
  The two "said to believe" cells are marked `[user summary]` because they are the requester's
  characterisation of two people, one of whom he is arguing with.
- **Section 2 found the most useful thing in it** and it is not a crux. The two people are
  closer than the room believes. Naming a crux without that check would have produced a very
  precise brief about an argument that is smaller than reported.
- **The factual crux is real and is being avoided by both sides.** Section 5 does not say
  they are entrenched. It says the observation that would constrain them has not been
  requested in eleven weeks, which is an observation, and it marks the motive reading as
  inferred.
- **Every inferred interest became a question.** None of them is presented as a finding.
- **The brief does not say which option is better.** Section 7 says who absorbs the loss in
  each. That is what the decision owner actually needs, and it is not a lean.
- **The values crux is not a tie-break.** It is named, and then the brief stops. There is no
  hedged summary sentence, no "both perspectives are valid," and no closing paragraph
  reassuring anyone.

## The same argument, in other work

The nouns are a customer-onboarding release because the brief needed nouns. The shape is the
one every function runs, and the factual box always holds a question somebody could go and
answer this month:

- **Marketing.** Launch on the committed date, or hold for another round of testing. Factual:
  did the variant lift conversion, or did seasonal traffic?
- **Design.** Ship the new navigation, or run one more usability round. Factual: does it raise
  task-completion rates, and for which users?
- **Life sciences.** Advance to the in-vivo study, or run more replicates. Factual: is the
  effect real at this n, and what would n have to be?
- **Finance.** Close the forecast on the current assumptions, or wait for the quarter's
  actuals. Factual: what was the actual churn in the last four quarters?
- **Operations.** Roll the policy out everywhere, or pilot it at two sites. Factual: did
  handling time fall at the pilot sites, or did volume fall?

In every one of them the values crux is the same and no observation settles it: how much
certainty do we buy, with how much time, and whose commitment absorbs the cost.
