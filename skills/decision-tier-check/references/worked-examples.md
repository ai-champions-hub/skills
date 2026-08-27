# Worked examples

Two finished rulings, showing the sections the script leaves for you to write. The answers
files that produced the deterministic parts are in `assets/examples/`.

---

## 1. A refusal that is still useful

Fixture: `amt-iso.yaml`. Routed NO-AI on rule S2.

Question asked in the room: *"Can the assistant work out my tax bill if I exercise my share
options this year? It has the grant documents and last year's return."*

> **Record line**
> AI tier ruling 2026-08-07: "Work out the tax consequence of exercising my share options
> this year" routed to NO-AI (Do not automate), rule S2 (the deliverable is a legal, tax,
> investment, medical or audit conclusion someone else will rely on). Gate: none required.
> Decided by Head of Finance. Re-check by 2027-02-03 or on any model, vendor or answer
> change.

**The four answers.** Checkable: spot, and only by someone who already knows the answer.
Reversible: irreversible, because once the options are exercised the tax year is closed.
Specified: named, everything is in hand. Cost of plausible-but-wrong: severe.

Note which one of the four is the good answer. The specification is complete - the grant
documents, the strike price and last year's return are all in hand - and specification is the
answer people treat as decisive, so nothing here is fixable by describing the task better. The
other three are the hard ones. It is refused on the hard stop alone, and a hard stop is not
traded against anything else; strip the licensed-conclusion flag and severe-and-irreversible
still routes it to GATE on R4, with the accountant as the only person who could hold the gate.
This is the case that makes the skill credible: the request arrives sounding well posed and
is not automatable at any tier.

**The largest safe fragment.** The assistant can build the exercise-scenario worksheet -
grant dates, strike, spread at several assumed share prices, shares by tranche, the
prior-year figures as stated on the return - with every figure traced to the document it came
from, and a question list for the accountant. It does not compute the tax threshold, does not
state a tax number, and does not say whether to exercise. Handing the accountant a complete,
sourced worksheet takes roughly the same hour and carries none of the liability.

**The objection to this ruling.** The honest counter is that this refusal costs real money.
The accountant charges by the hour, will not look at it for two weeks, and will produce a
number nobody in the room can interrogate. Meanwhile the model would produce a defensible
estimate in four minutes, and the person asking would understand the mechanism better for
having watched it work. The reply is not that the estimate would be wrong - it might well be
right. It is that nobody in the room could tell the difference between the right one and the
wrong one, and the published illustration of exactly this task - a composite in *Advisor
Perspectives*, not a named firm - has it producing a six-figure underestimate that nobody
could reconstruct afterwards. If they want the mechanism explained, that is a different
task, it is checkable against published rules, and it routes to WATCH.

**The same ruling, in other work.** S2 is not a finance rule. Swap the task for "say whether
these results support the safety claim we want to make", "say whether we can use this track
in the campaign", or "say whether this contract lets us walk away in year two", and the
routing is identical: AI assembles and sources the evidence, and the person licensed or
accountable for the conclusion states it. The refusal is the same shape every time, and so
is the fragment that survives it.

**What would change it.** Nothing about the model. Remove the requirement that a third party
act on the conclusion - make it orientation only, explicitly not relied on, with the
accountant's number governing - and the same work routes to WATCH.

---

## 2. A gate, and why the obvious gate was the wrong one

Fixture: `vendor-shortlist.yaml`. Routed GATE on rule R5.

> **Record line**
> AI tier ruling 2026-08-07: "Build a comparison grid of four project-management tools
> against our stated requirements" routed to GATE (AI with a named check gate), rule R5
> (undoing it is expensive or a wrong answer is material). Gate: Chief Operating Officer
> checks each price, service-level and data-migration cell against the cited page of that
> vendor's proposal, looking for terms softened or merged across vendors, against the four
> original vendor proposals and the 12 June requirements list. Decided by Chief Operating
> Officer. Re-check by 2027-02-03 or on any model, vendor or answer change.

**Why not the person who requested it.** The first proposed gate was the operations manager
running the selection. She is closest to it and would have caught most errors. She was
rejected as the gate for one reason: she is also the person who would have to redo three
weeks of work if the grid turned out to be wrong. A gate with a stake in the output passing
is not a gate. The COO has no such stake and can hold the deadline.

**The specific error class named.** Not "mistakes". The named failure is terms being
smoothed across vendors - two different service-level definitions written into the same
cell shape so they read as comparable when they are not. That is the error this tool class
makes on comparison tasks, it is invisible in a tidy grid, and it is exactly what the check
looks for.

**The objection to this ruling.** The argument against the gate is that it will not survive
contact with the calendar. The COO has four hours a week of discretionary attention and this
check is genuinely tedious. The realistic failure is not a bad grid; it is a gate that
becomes a signature in month two. If that is the honest forecast, the ruling is wrong and
the correct answer is a smaller task: extract only the price schedules, where the error is
mechanical and one person can check every cell in twenty minutes, and do the service-level
comparison by hand.

---

## The two sentences that do most of the work

When someone brings a task and cannot answer the questions, these usually settle it:

1. *"If this came back wrong, what would you have compared it against to find out - and
   would you actually have done that?"*
2. *"Who has to be able to say, a year from now, why AI was used here?"*

If the answer to the second is nobody, that is the finding, and the record line is the fix.
