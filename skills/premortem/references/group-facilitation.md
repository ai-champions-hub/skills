# Running the premortem with a group

Use this when more than two people are in the room. The whole design exists to stop the first
speaker setting the frame. If you take one thing from this file: **nobody speaks until everybody
has written.**

## Before the room

- Send the plan in advance. Send nothing else. Do not send a list of risks, do not send an
  agenda that hints at what you are worried about, and do not send this document.
- Fix the four dates yourself first: commit date, point of no return, failure date, and the
  date of this session. If you cannot state the point of no return, find it before the session.
  Without it there is no lead-time test and the output degrades into a worry list.
- Decide who is *not* in the room. The premortem needs at least one person who is not on the
  project and one person who will have to operate the result. It does not need an audience.
- Six to ten people. Below six you lose the range of viewpoints and below four you lose
  independence; above ten the round-robin runs long and people stop writing while they wait.

## The session: 60 minutes

| Minutes | Step | Rule |
|---|---|---|
| 0-5 | **State the failure as fact.** "It is [failure date]. We did this. It failed, and it was bad enough that we would not do it again." Past tense. No hedging, no "imagine if". | The facilitator does not offer a reason. Not one. |
| 5-8 | **Outside view.** Read out the reference class and its base rate. If there is no reference class, say so out loud. | Do this before generation, not after. It licenses pessimism that people otherwise suppress. |
| 8-14 | **Silent independent writing. Six minutes. No talking, no screens shared, no shouting things out.** Everyone writes every reason for the failure they can think of, including the ones they would not normally raise. | The facilitator writes too, and does not circulate. |
| 14-16 | **Each person privately marks their own top three.** | Still silent. |
| 16-34 | **Round-robin, one cause each, in reverse seniority.** Most junior first. The most senior person in the room speaks last in every round. Continue until every list is exhausted. Duplicates are said out loud and merged, not skipped. | No discussion, no evaluation, no "yes but" during collection. Record verbatim. |
| 34-44 | **Band each cause: fatal, major, recoverable.** Consequence only. If someone says "that's unlikely", the facilitator's line is: we are not ranking on likelihood today. | The person who raised the cause states the consequence first. |
| 44-56 | **For every cause: the signal, where you would see it, and the date it becomes observable.** Take fatal and major first so the clock does not run out on them, but recoverable causes need the line too: every cause has to appear in the Early warning table or under "Causes with no early warning", and the script blocks on any cause with no indicator. Then the lead-time test against the point of no return. | A cause with no signal before the point of no return is recorded as such. Do not invent one to fill the cell. |
| 56-60 | **Assign.** One named person and one date per cause. Assigned in the room, out loud, with the person present agreeing. | No item leaves the room owned by a team or by a job title — "the CFO" is whoever holds it next, not the person in the room. |

## The facilitator's four lines

Have these ready. They are the four moments the session reliably goes wrong.

1. When someone starts with "well, it probably won't but —": **"It did. You are explaining why."**
2. When someone offers a solution during collection: **"Hold that. We are still collecting."**
3. When someone says a cause is unlikely: **"We are not ranking on likelihood. What does it cost
   if it is the one?"**
4. When the most senior person speaks first: **"I'll come to you last."** Agree this with them
   before the session so it is not a surprise.

## Remote and asynchronous

The silent phase works better remotely, not worse: everyone writes into a private document and
submits before any list is visible. Do not use a shared board during generation — visible
sticky notes reintroduce the anchoring you are paying six minutes to avoid. Reveal all
submissions at once, then run the round-robin on camera in reverse seniority.

Asynchronous variant: collect written causes over 48 hours with no visibility of others'
submissions, then hold a 30-minute session for banding, indicators and assignment only. Banding
and assignment must be live. They are the parts that fail when done by email.

## What you circulate is a written record

Before you send anything: this document can be produced in litigation, in a regulatory
examination, and in a board pack. Two consequences, both binding.

- **Roles, never names, in the failure narrative.** "The campaign lead", "the study
  coordinator", "the person who ran the migration". A dated past-tense sentence saying a named
  colleague resigned or missed something is
  an invented event about a real identifiable person, circulated in writing. Never quote
  anyone who did not say the words.
- **The accepted-fatal line is deliberate and it is discoverable.** "We identified this as
  fatal, it has no early warning, and [name] accepted it" is exactly the sentence that changes
  behaviour, and exactly the sentence a plaintiff or an examiner will read back. Write it
  anyway - a premortem that hides its own findings is worth nothing - but write it knowing
  that, get the named person's agreement in the room, and if your firm has counsel or a CCO,
  tell them the document exists. Do not soften the finding to make the record look better.

## After the room, within 48 hours

- Circulate the ranked table, the early-warning table and the actions table. Not the raw notes.
- **Put each action where its owner actually works** — the task tracker, the calendar, the
  weekly agenda. An action that only exists inside the premortem document is already dead.
- Set one recurring review. Fifteen minutes, fortnightly, until the point of no return. The
  standing question is not "how are we doing" but "has any indicator fired?"
- Anything still open in the week before the point of no return is escalated, not chased.

## What to do when the premortem finds something fatal

Do not let the session end by absorbing it. There are exactly four honest responses and the
group should name which one it is choosing:

1. **Design it out.** Change the plan so the cause cannot occur.
2. **Buy insurance.** Contract terms, a clause, a reserve, a second supplier.
3. **Accept it explicitly**, in writing, with the person accepting it named.
4. **Do not proceed.**

"Note it and move on" is not on the list. If a fatal cause with no early warning is accepted,
the name of the person accepting it goes in the document. That single line changes behaviour
more than the rest of the exercise combined. Naming the four responses is not the same as
choosing one: the facilitator makes the group pick, and does not pick for them.
