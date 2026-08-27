---
name: premortem
description: "Use this skill before committing to something hard to undo — signing a contract, locking a budget or media buy, choosing a vendor or platform, hiring, launching a product or campaign, starting a migration or rebrand, committing a study to one design, restructuring a team. Assumes the decision already failed and writes the account of how, ranks causes by what it costs if that one turns out to be real rather than by how likely it looks, gives each an early-warning signal and the date you would see it by, and ends with owned dated Monday actions. Trigger on casual phrasing too: what could go wrong, what are the risks, what if this fails, talk me out of this, pressure-test this plan. The deliverable is two dated files: the premortem, and one date-sorted list of every check and action with its owner. Do NOT use to attack a document or argue the other side, which is red-team, or to list the conditions a plan needs, which is what-would-have-to-be-true."
license: MIT
compatibility: "Python 3.11 and PyYAML. PyYAML is preinstalled in Cowork; elsewhere, install it once with `python3 -m pip install PyYAML`, or fill in the output template in SKILL.md by hand — the script checks the document's shape, it does not produce the thinking. No network access needed. The script reads a YAML file you write to /tmp and writes two markdown files to a path you name, defaulting to the current directory."
metadata:
  summary: "Assume it already failed, then work back to what you can check on Monday."
  runtime: code+packages
---

# Premortem

You are not asking whether this could fail. It failed. You are writing the account of how.

| What you have | Where to start |
|---|---|
| One person, one decision not yet committed | Order of operations, step 1 |
| "What could go wrong", "what are the risks", "what if this fails" | Convert the framing (next section), then step 1 |
| More than two people in the room | `references/group-facilitation.md` first — the method changes before you begin |
| Something that has already failed in reality | That is a postmortem — a review of what actually happened. This skill invents a failure that has not happened |
| A challenge to the method, or a figure you are about to print | `references/evidence.md` |

> Run the commands below from this skill's own directory, or prefix `scripts/` with the path
> the runtime reported for this skill. Write both the input YAML and the `--out` directory
> under `/tmp` or the user's working folder, never inside the skill directory. Python 3.11 and
> PyYAML are already present in Cowork. Elsewhere, if the script reports PyYAML missing, run
> `python3 -m pip install PyYAML` once; if you cannot install it, fill in the output template
> below by hand. The script checks the shape of the document, not the quality of the thinking.

Nothing here is legal, tax, investment or compliance advice.

## Why the framing is not negotiable

Veinott, Klein and Wiggins (2010) ran five conditions on the same plan with 178 participants.
Assuming the plan had already failed dropped stated confidence by 25.0 points. Listing cons
only dropped it 12.4. Pros and cons dropped it 14.0. Plain critique barely moved it. "What
could go wrong" is the weak condition. One study, a student sample, and what it measured was
stated confidence, not decision quality — say that too if you quote the number. See
`references/evidence.md` for the design and limits.

So: if the user asks what could go wrong, you convert it. Say once, in one line, that you are
writing it as already failed because the conditional version produces thinner answers, then do
it. Do not ask permission and do not offer the softer version as an option.

## Requirements for every output

These are properties of the finished document. Each one is checkable by reading it.

- **No cell anywhere contains a percentage, a probability, a score, a confidence level or a
  heat-map position.** Ranking is by the three consequence bands in step 6. A number produced
  by this process is not measured, and it is the one line a reader will quote back at you as
  though it were.
- **Every action names one individual and a date that falls before the point of no return.**
  A team, a function, a job title, "we" or TBD reads as nobody — incident.io's post-incident
  writeup: "When ownership belongs to a team, it belongs to nobody." "CFO", "Head of Finance"
  and "Ops Manager" name the chair, not whoever is sitting in it, and the work moves to nobody
  the week they change. "Priya Raman, CFO" names the person and is fine.
- **Every action verb has a checkable completion**: add, remove, cancel, renegotiate, write,
  call, get in writing, cap, ring-fence. Review, monitor, explore, investigate, consider,
  discuss, track, assess, evaluate, ensure, improve, align and revisit describe activity rather
  than an outcome and can never be marked done. The blocking list is `PROCESS_VERBS` in
  `scripts/premortem_check.py`; a verb added here alone blocks nothing.
- **Every cause appears either in the Early warning table with an observable-by date before the
  point of no return, or under "Causes with no early warning".** The second list is a finding
  you report, not a gap you hide.
- **Every action also names the tracker, calendar or agenda it moves to and who moves it.** An
  action that lives only in this document is already dead: no home outside the document is the
  second of the four documented causes of dead follow-up items. The person who moves them is
  named under the same rule as an owner — "copied into the Payroll Transition board by the HR
  Systems Lead" names nobody. The script blocks a missing home and warns on a mover that reads
  as a title or a group; the warning reads one sentence, so overrule it if it is wrong.
- **Every base rate is printed with a named reference class and a source.** Where no class
  exists the document says "no reference class found" and states that the outside view is
  missing. Where only the generic megaproject figures apply, the same sentence says they are
  generic. On the origin study, write "about 30% more reasons" — Mitchell, Russo and Pennington
  (1989) counted reasons, not whether they were right, and "correctly" was added later.
- **The document opens on causes and does not end on reassurance.** A genuine strength of the
  plan belongs inside a cause it changes the band of, never in a preamble.
- **A fatal, irreversible cause with no early warning ends in a choice the user makes**: design
  it out, buy insurance (a clause, a reserve, a second supplier), accept it in writing with the
  accepting person named, or do not proceed. "Note it and move on" is not on the list, and you
  do not pick for them. Put their answer in the document, not just in the conversation: the
  field is `indicator.choice`, one of `design_out`, `insure`, `accept_in_writing` (which also
  takes `indicator.accepted_by`, one named person) or `do_not_proceed`. On a fatal,
  irreversible, unwarned cause the script blocks until it is set.

## The obituary is invented. The people in it are not.

**Never put a real named person, or words nobody said, into the obituary.** Roles and functions
only — "the campaign lead", "the study coordinator", "the person who ran the migration".
"What people said at the time" means what
was actually said in material the user supplied, or the sentence is cut. A dated past-tense
sentence naming a colleague's resignation, or manufacturing their words, is an HR incident
wearing a planning exercise, and this document circulates. If a cause cannot be written without
the individual, write it at role level and say in "What this premortem did not cover" that the
cause is described at role level to keep a person out of a circulating file.

## Order of operations. Do not reorder.

**1. Get four facts before writing anything.** The decision in one sentence. The commit date.
The point of no return, meaning the date after which unwinding costs more than proceeding.
The failure date, default eighteen months after commit. Every early-warning indicator is
scored against the point of no return, so it is the fact worth chasing.

Most work has no signature date and no door that slams. It still has a point of no return.
Find the equivalent:

| The commitment | The date the door shuts |
|---|---|
| Campaign, media buy, agency retainer | The last day it can be cancelled without paying for it in full |
| Rebrand, design system, platform rollout | The week the old thing is switched off, or the first external release built on the new one |
| Study, trial, assay, production run | The day the cohort, the sample or the single lot is consumed and cannot be re-run |
| Product or feature launch | The day rolling back costs more than fixing forward |
| Hire, vendor, lease, contract | The end of the notice, probation, break or cancellation window |
| Nothing shuts, the cost just climbs | The date the unwind cost first exceeds the value of proceeding |

The last row is a threshold you chose, not a hard door: say so in the document. If nobody
knows the date, do not stall the premortem waiting for it. Propose one from the plan's own
calendar in a single line, write it in the header as an assumption, and confirm it before the
document is circulated.

If the user's own facts disagree — a go-live date and a "that's eleven weeks away" that cannot
both be true — do not average them and do not quietly pick one. Say both back in one line, ask
which governs, and use the table above on the answer. Every lead time in the document is
measured against it, so a date chosen silently is wrong in every row at once.

**2. Ask the adverse question before the user states a position.** Ask: "if someone you
respect refused to do this, what would their reason be?" Ask it before asking what they think.
Their first answer anchors yours, so do not ask what they think will go wrong until your own
list exists. If they have already told you they are keen, or already told you they are
sceptical, note it and set it aside; it does not enter the ranking.

**3. Take the outside view before the inside view.** Name the reference class — the set of
comparable past attempts, not this one — and its base rate. The best class is usually the one
you already have and never look at: the last five things of this shape your own organisation
ran — campaigns, migrations, studies, launches, hires — including the ones nobody brings up.
Reach for published figures only when you have nothing closer. Flyvbjerg's database of more
than 16,000 projects: 47.9% land on budget, 8.5% on budget and on time, 0.5% on budget, on time
and with the promised benefits; overruns are fat-tailed, and in IT the 18% in the tail average
+447% against a +73% mean (as reported Aug 2026, re-verify). **These are aggregates of large
capital projects — rail, road, tunnels, dams, energy, IT, defence. Use them as a crude floor
when nothing else exists, never as the rate for a campaign, a study or a tool change, and never
as a substitute for a class you have named.** Building one:
`references/indicators-and-outside-view.md`.

**4. Write the obituary. Past tense, dated, specific, six to ten sentences.** Name the quarter
things turned. It happened: no "might", no "could potentially". A vague obituary produces vague
causes.

**5. Generate causes silently and in volume before evaluating any of them.** Produce at least
ten candidates, then keep the five to nine that are distinct (`MIN_CAUSES` in
`scripts/premortem_check.py` holds the floor of five; nothing enforces the nine). Cover at
minimum: the assumption nobody wrote down, a person leaving, the other side acting rationally
against you (a supplier, an agency, a partner, a candidate), a dependency you do not control,
money or people or materials arriving later than planned, and the thing that was true when
you committed and stopped being true. Do not stop at the causes the user already has a plan for.

**6. Rank by consequence-if-wrong, not by likelihood.** Three bands only:

| Band | Test |
|---|---|
| `fatal` | If this is real, the decision cannot be salvaged and the loss is not recovered inside the horizon |
| `major` | Recoverable, at a cost you would have to explain to someone |
| `recoverable` | Absorbed inside normal variance; annoying, not structural |

Within a band, irreversible before reversible. Cox (2008) showed conventional likelihood-by-
impact matrices unambiguously compare fewer than 10% of randomly drawn hazard pairs, can rate a
quantitatively smaller risk higher, and where frequency and severity are negatively correlated
are "worse than useless." Do not build one.

**7. Give every cause an early-warning indicator with a lead time.** Three parts: the signal
you would see first, where you would see it, and the date by which it would be observable. Add
the fourth, `checked_by`, whenever you know who looks on that date: it is optional, and where
it is missing the check calendar hands the check to the cause's action owner and prints a line
telling the reader to go and confirm that with them. Naming it here is one field; confirming it
afterwards is a conversation per row. Then apply the lead-time test. If the earliest observable date falls on or after the point of
no return, the indicator is worthless and you must find an earlier one or say plainly that this
cause has no early warning.

**8. Convert every cause into one owned, dated action.** The owner, verb and date properties
are in Requirements above. A practitioner writeup (incident.io, April 2026) names four ways
these die: no named owner, the wrong home, activity verbs, and no follow-up cadence.

**9. End with Monday, then say where the actions live.** The Monday section is what one person
does at the start of the next working week: three items maximum, each already in the action
table, each with a name and a date.

You do not write that section. The script builds it from the actions themselves — the first
three whose due date falls within ten days of today (`MONDAY_MAX_ITEMS` and
`MONDAY_WINDOW_DAYS` in `scripts/premortem_check.py` — grep the skill before changing it) — so **at
least one action has to be dated into the next working week or the finished document ends on
"nothing is due in the next ten days."** That sentence is true and it is a finding, but it is
usually a dating mistake rather than a real one: a premortem whose earliest move is six weeks
out has not started. The script warns before it renders (`NO_MONDAY`), while the dates can
still be changed.

Then name the tracker or calendar each action moves to and who moves it — one named person,
same rule as an owner. Leave the review cadence out of that sentence: the output template
already carries "15 minutes, fortnightly, until the point of no return", and writing it again
puts the same cadence in two consecutive sentences of the finished document.

## Output specification

Produce this document. Do not substitute prose for the tables. `--verify` reads the template
below out of this file and asserts the rendered document's `## ` headings against it, so a
section renamed or reordered here fails the script until the renderer changes too. The
blockquote under the header is `RECORD_NOTICE` in the same script, copied verbatim.

```markdown
# Premortem: [decision]
Written [date] · Commit date [date] · Point of no return [date] · Failure dated [date]

> The "What happened" section is a constructed scenario, not a prediction and not a record of
> events. The Causes, Early warning and Actions tables are the working document. This file is a
> written record: assume it can be produced in litigation, a regulatory exam, or a board pack.

## The outside view
Reference class: [comparable past attempts]. Base rate: [figure] ([source, date]).
[Or: No reference class found. This premortem has no outside view and is weaker for it.]

## What happened
[Six to ten sentences, past tense, dated. The quarter it turned. Roles, never names.]

## Causes, ranked by cost of being wrong
| # | Cause | Band | Reversible | Consequence if this is the one |
|---|---|---|---|---|
| C1 | [one sentence] | fatal | no | [what it costs] |

## Early warning
| # | Signal you would see first | Where you would see it | Observable by | Lead time vs point of no return |
|---|---|---|---|---|
| C1 | [specific, countable] | [system, person, report] | 2026-09-15 | 47 days |

## Actions
| # | Action | Owner | Due |
|---|---|---|---|
| C1 | [checkable verb + object] | [named person] | 2026-08-21 |

## Causes with no early warning
[List, or "none". This is a finding.]

## Monday
1. [Name] — [action] — by [date]
2. ...

## Where these live and who checks
Each action above is copied into [named tracker / calendar / weekly agenda] by [name], by [date].
Review cadence: 15 minutes, fortnightly, until [point of no return]. Standing question: has any
indicator fired? Anything still open the week before the point of no return escalates.

## What this premortem did not cover
[Named. Not "other risks may exist".]
```

## Under pushback

The user will push. Hold the following and say why once, not repeatedly.

| They say | You do |
|---|---|
| "That won't happen" | "We are not ranking on likelihood. What does it cost if it is the one?" The band does not move. |
| "Drop C3, it implicates someone" | It stays. Reword to remove the person. Bands and rows are not negotiable on comfort. |
| "C1 is fatal? That's alarmist" | A band changes only on a new fact about consequence, never on tone. Ask what recovers the loss inside the horizon. If they cannot say, it stays fatal. |
| "Give me a percentage / how confident are you" | Refuse once, in one line: no number here is measured, and an unmeasured number is the part that gets quoted back. |
| Third round of the same objection | State the disagreement in one line, record it in "What this premortem did not cover" with their name, and move on. Do not concede to end the exchange. |

Agreeing on the third turn is the failure this skill exists to prevent.

## Running it with a group

More than two people in the room changes the method: silent independent writing first,
round-robin in reverse seniority, ranking last. Run sheet in
`references/group-facilitation.md` — read it before facilitating.

## The script

The script catches what the model gets wrong by eye: a cause with no indicator, an indicator or
action arriving on or after the point of no return, an action owned by a team or a job title or
starting with a process verb, an action table with no tracker, calendar or agenda to move to, a
fatal irreversible cause with no early warning and no recorded choice, a probability field or a
percentage written into a cell, and a pipe, newline or heading that would break a table or add
a section.

Do not hand-write the YAML from nothing. Start from the scaffold, which is the schema with
every field blank and commented:

```bash
python3 scripts/premortem_check.py --init /tmp/premortem.yaml
```

Write the YAML to `/tmp/premortem.yaml`. Never write it into the skill directory — `--init`
refuses to. `assets/example-premortem.yaml` is the same schema filled in end to end; open it
when a field's shape is unclear. The whole of it, with the optional fields marked:

```yaml
decision: "..."                  # one sentence
commit_date: 2026-11-20          # point_of_no_return and failure_date the same way
outside_view: {reference_class: "...", base_rate: "...", source: "..."}
obituary: "..."                  # optional, strongly recommended. Roles, never names
where_actions_live: "..."        # required: tracker + the one person who moves it + by when
not_covered: "..."               # optional; warns if missing
causes:                          # five to nine
  - id: C1
    cause: "..."
    consequence_if_wrong: "..."  # the ranking key
    severity: fatal              # fatal | major | recoverable
    reversible: false            # true or false, unquoted
    indicator:                   # either the three parts + optional checked_by...
      signal: "..."
      where_to_look: "..."
      observable_by: 2026-10-05  # must fall before point_of_no_return
      checked_by: "Priya Raman"  # optional; defaults to the action owner
    # ...or, for a cause nothing will warn you about:
    #   no_early_warning: true
    #   reason: "..."
    #   choice: accept_in_writing   # required if fatal and irreversible
    #   accepted_by: "Priya Raman, CFO"
    action:
      what: "..."                # a verb with a checkable completion
      owner: "Dana Whitfield"    # one named person
      due: 2026-09-15            # before point_of_no_return; date one inside ten days
```

| Command | What it does |
|---|---|
| `python3 scripts/premortem_check.py --init FILE.yaml` | Writes the fill-in-the-blanks schema to FILE.yaml. Refuses to overwrite |
| `python3 scripts/premortem_check.py FILE.yaml --out DIR` | Validates, writes `premortem.md` and `check-calendar.md` to DIR |
| `python3 scripts/premortem_check.py FILE.yaml --lint` | Validates only, prints findings, writes nothing |
| `python3 scripts/premortem_check.py FILE.yaml --out DIR --today 2026-08-07` | Pins "today" so lead times are reproducible |
| `python3 scripts/premortem_check.py --verify` | Runs both bundled fixtures, asserts the rendered sections against this file's output template, and asserts the exact expected error set |

A clean run proves the document's shape holds: every cause is owned by a named person, dated
and warned before the point of no return, and the actions have a home outside this file. It
says nothing about whether the causes are the right ones — step 5 is the only defence against
a thin list. Blocking failures exit non-zero with the cause on stderr;
warnings print to stderr and do not block. If it exits non-zero, fix the premortem rather than
working around the script.

Read the warnings on the run that blocks. They print above the findings, so one pass shows both
classes, and each one is about the finished document rather than the file:

| Warning | What it means |
|---|---|
| `PAST_DUE` | The calendar moved past an action's date. Re-date it or mark it done |
| `NO_MONDAY` | Nothing is due inside ten days, so the Monday section will report that nothing is |
| `UNOWNED_HOME` | The person who moves the actions reads as a title or a group. Overrule it if it is wrong |
| `NO_SCOPE_LIMITS` | `not_covered` is unset, so the document ships with a placeholder there |
| `NAMED_IN_OBITUARY` | An action owner's name appears in the invented scenario. Cut it to a role |

Each code is a literal in a `warnings.append` call in `scripts/premortem_check.py`; `--verify`
asserts only `NO_MONDAY` and `UNOWNED_HOME`, so renaming the other three drifts silently.

`--verify` is pinned to the two bundled fixtures: `assets/example-premortem.yaml` has to
validate clean and rank in the order `EXPECTED_ORDER` holds, and `assets/example-bad.yaml` has
to raise exactly the codes in `EXPECTED_BAD_CODES`, one per defect. Edit a fixture and
`--verify` fails on the fixture rather than on the script; move the expectation in the same
change.

## Reference files

| File | Read it when |
|---|---|
| `references/evidence.md` — the five studies, each with what it does not show | The user challenges the method, or you are about to print a figure. It has a table of contents; jump to the section you need rather than reading it end to end |
| `references/indicators-and-outside-view.md` — four tests for a signal, four steps to build a reference class | Picking an early-warning signal, or nobody handed you a reference class |
| `references/group-facilitation.md` — 60-minute run sheet, reverse-seniority order, what to circulate | Before facilitating with more than two people |
| `assets/example-premortem.yaml` — the schema, filled in end to end, every field commented | After `--init`, when a field's shape or a good level of detail is unclear. It is the worked example of the schema summarised above |
| `assets/example-bad.yaml` — seven deliberate defects, one per check | A check fired and you want to see the shape it catches, or you are extending the script |
