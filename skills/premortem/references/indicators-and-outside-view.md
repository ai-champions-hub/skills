# Picking an early-warning indicator, and building a reference class

Two craft problems. Both are where premortems get vague.

## Contents

**Part 1. The early-warning indicator** — The four tests · The shapes that work · The shapes
that do not work · Setting the trigger before you look · When there is genuinely no early
warning

**Part 2. Building a reference class when nobody hands you one** — Four steps · Where to find a
class without a database · The honest failure of reference classes · What goes in the document

---

## Part 1. The early-warning indicator

An indicator is not a restatement of the cause. "We might be late" is not a signal that you
will be late. The signal is the first thing that becomes observable, to somebody, at a date you
can name, that is different from the world in which the plan works.

### The four tests

An indicator earns its place only if it passes all four.

1. **Observable.** Someone could look and see it. Name where: a report, a system, a person's
   answer to a specific question, a document you can request. "Team morale" fails. "Two of the
   four people we need have not confirmed a start date when asked directly" passes.
2. **Discriminating.** It looks different in the world where the plan works. If you would see
   the same thing either way, it is noise. Ask: what would I see if this were going fine?
3. **Early.** It becomes observable strictly before the point of no return, with enough margin
   to act. An indicator with three days of lead time on a decision that takes six weeks to
   unwind is decorative.
4. **Owned.** Someone is going to look. If the answer to "who checks this and when" is nobody,
   it is not an indicator, it is a hope.

### The shapes that work

| Shape | Example |
|---|---|
| **A refusal.** The counterparty declines to put something in writing that a willing counterparty would sign without thinking. | "The provider offers a roadmap date instead of a live demonstration on our own data." |
| **A silence.** A response that was routine stops arriving, or arrives late, twice. | "The second consecutive monthly report arrives more than a week late." |
| **A substitution.** You asked for the specific thing and got the general thing. | "We asked for the mapping document and received a spreadsheet with no version and no rationale column." |
| **A count crossing a line you set in advance.** | "More than three records that do not match in the first test migration." Or: "Two of the first ten samples fail QC." |
| **A person's calendar.** Who is suddenly unavailable, who stops attending. | "The named implementation lead misses two consecutive weekly calls." |
| **A price.** What someone is willing to pay, insure, or guarantee. | "The supplier will not quote a fixed price for the part they called routine, only time and materials." |

### The shapes that do not work

- Anything phrased as a feeling: momentum, confidence, buy-in, alignment, culture.
- Anything that only becomes visible in a formal report published after the decision.
- Anything whose observation requires the cooperation of the party the cause is about, where
  that party has an incentive to withhold. If the signal is "they tell us", it is not a signal.
- Lagging financials. Revenue and cost variance are outcomes, not warnings. By the time they
  move, the lead time is spent.

### Setting the trigger before you look

Write the threshold before the first observation, not after. "More than three breaks" set in
advance is a trigger. "That seems like a lot of breaks" decided on the day is a negotiation you
will lose with yourself. This is the same discipline as writing criteria before seeing the
options, and it fails the same way when skipped.

### When there is genuinely no early warning

Say so. A fatal cause with no early warning is the single most useful line a premortem can
produce, because it removes an option: you cannot manage this one in flight, so it has to be
designed out, insured against, explicitly accepted by a named person, or it stops the decision.
Inventing a weak indicator to fill the cell converts a real finding into false comfort.

---

## Part 2. Building a reference class when nobody hands you one

The outside view asks: of the attempts that looked like this one at the outset, what share
worked? Not what is special about ours. That question comes later and is usually wrong.

### Four steps

**1. Define the class by the shape of the attempt, not the subject matter.** "Whole-company
system migrations at organisations of our size" is a class. "Software projects" is a genre.
The class should be things that faced the same structural problem, even in other industries.

**2. Aim for a class you can populate with at least five real cases you can name.** Fewer than
five and you are anecdote-fitting. If you cannot name five, that is itself informative: you are
doing something with no local precedent, and the base rate you should assume is the generic one
for its category, not a better one.

**3. Get the denominator right.** The most common error is counting only the attempts you heard
about. Failed migrations, abandoned openings and quiet write-offs do not generate case studies.
If your five cases all came from vendor references, you have a class of successes.

**4. Anchor on the class, then adjust — and cap the adjustment.** Start at the base rate. Adjust
for genuine, specific, verifiable differences. Then ask what the last three people who ran this
class of project believed made *them* different. Usually the same things you just listed.

### Where to find a class without a database

- Your own past: the last five things of this shape your organisation did, including the ones
  nobody discusses. This is the highest-quality class available to most people and the least used.
- Sector published post-mortems, regulator enforcement summaries, audit findings.
- The generic project base rates in `evidence.md`, which apply when nothing more specific
  exists: 47.9% on budget, 8.5% on budget and on time, 0.5% on budget, on time and with the
  promised benefits, across more than 16,000 projects (as reported Aug 2026, re-verify).
  **If you have named a specific class and then quote these, say so in the same sentence.**
  Naming "whole-company platform migrations at organisations of our size" and printing the all-project
  megaproject rate underneath it presents a generic number as a measured class rate. Write
  instead: "No published base rate found for this class. Generic large-project rates, cited as
  a floor and not as this class's rate: ..." The bundled fixture
  `assets/example-premortem.yaml` shows the correct wording.
- Ask a supplier for a full customer list from three years ago, not a reference list. The
  difference between the two lists is the base rate.

### The honest failure of reference classes

Class selection is a judgement, and a motivated person can pick a flattering class. A 2025
review of reference-class forecasting in *Production Planning and Control* makes this the
centre of its research agenda: too broad a class will not support comparison, too narrow a
class is too small to smooth. Two partial defences: write down the class definition before you
look for cases, and have someone
who does not want the project to proceed propose a second class. If the two classes give
materially different base rates, the difference is the argument you actually need to have.

### What goes in the document

One paragraph, three parts: the class, the rate, the source with its date. If any of the three
is missing, write "no reference class found" and record that the premortem is weaker for it.
Do not manufacture a number. A stated absence is a finding; a plausible invented base rate is a
fabrication that will be quoted back at you as fact.
