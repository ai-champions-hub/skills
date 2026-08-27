---
name: what-would-have-to-be-true
description: "Use this skill when someone asks whether to commit to something - should we do this, is this a good idea, talk me out of this, is this worth the money, should we switch tools or vendors, should we run this campaign, should we build this in-house, should I take this job - or hands over a proposal, quote or plan before budget, headcount or a quarter of someone's time goes in. Same ledger for a marketing spend shift, a design system rebuild, a vendor or capex sign-off, a new assay platform or CRO, a hiring plan or an operational change - a two-week experiment as much as a year. Produces a ranked list of conditions that would have to hold, splits what is knowable now from what is only a bet, and names the one thing to go test first. The deliverable is a ledger and one named test, never a verdict. Do NOT use to assume the plan already failed (premortem), to attack a finished plan (red-team), or to compare several options (scorecard-before-you-look); if they lean towards one of two, run this on that one."
license: MIT
compatibility: Runs instruction-only with no setup, anywhere you have this skill - Claude Code, the desktop app, a Project, Cowork. That is the normal path and the whole method works that way. The optional ranking script needs Python 3.11 and PyYAML, both preinstalled in Cowork and installable elsewhere with python3 -m pip install pyyaml. No network access required. The script reads a small YAML ledger you write and writes a markdown document to a path you name, defaulting to the current directory.
metadata:
  summary: "What would have to hold for this to work, and the one thing to test first."
  runtime: any
---

# What would have to be true

You do not evaluate the proposal. You invert it. Assume it works, and write down what the
world would have to look like for that to be so. Rank those conditions by what it costs to be
wrong and how cheaply you can find out. Hand back **one thing to go check**, not a verdict.

> All script and file paths below are relative to this skill's own directory - the folder this
> SKILL.md sits in. Resolve them against that folder, not the folder you are working in, and
> quote the whole path if any part of it contains a space. If you do not know where the skill
> folder is, run the script with no arguments: it prints the commands with the real paths
> already filled in.

The method is Roger Martin's Strategic Choice Structuring, with older roots in RAND's
assumption-based planning and discovery-driven planning. There is no controlled evidence that
it improves decisions; the measured evidence covers risk identification only. Promise a list
and a test, never a better decision. See `references/sources.md`.

Nothing here is legal, tax, investment or compliance advice.

## What this looks like in your week

| Someone asks | A condition it forces out | The first test |
|---|---|---|
| Marketing. Move a third of paid spend into owned channels next quarter? | Enough of the accounts we sell to have opted in to hear from us directly | Count the opted-in list against the target account list. An afternoon |
| Design. Rebuild the design system in-house rather than adopt a component library? | The library's licence and attribution terms permit the way we would ship it | Read the licence and the attribution clause. An hour |
| Finance and ops. Sign the three-year managed-services contract? | The current contract can be exited inside its notice period without a penalty | Read the termination clause, not the account manager's recollection. An hour |
| Life sciences. Move the assay onto the new platform this year? | The core facility keeps the instrument, and the one person trained on the protocol is still here at the end of the run | Ask the facility for the service schedule in writing; check the technician's contract end date |
| People and ops. Move the team to a four-day week? | Client response times inside a day survive Friday cover | Run a four-week Friday rota and log every message against its response time |

Five functions, one move: assume it worked, write down what the world had to look like for
that to be so, and notice that the condition which actually decides it is dull, cheap and has
not been run.

**It scales down.** A four-condition ledger for a tool switch, a channel test, a freelancer, a
protocol change or a two-week experiment takes about twenty minutes and has the same shape as
a six-condition one for a year of budget. The bar is not the size of the number; it is that
going back would be expensive.

**If you were handed two options.** This runs on one proposal at a time. If they are leaning
towards one of the two, restate that one as the proposal and build the ledger on it - the
conditions that would kill it usually settle the comparison. If they are genuinely undecided,
say so and hand it to scorecard-before-you-look rather than running two ledgers back to back.

## Order of operations. Do not reorder.

**1. Do not ask what they think, and do not tell them what you think.** Not yet, not in a
softened form. If they have already said they love it, acknowledge it in one clause and set
it aside: *"Noted, and I am going to build the condition list before either of us argues a
position."* Their view is recorded at step 7, after the ledger exists, so it cannot steer it.

**2. Restate the proposal as a dated claim, and write what success means.** Not "we are
thinking about putting more budget into the newsletter" but "from January we move a third of
paid spend into owned channels, and nine months in the cost per qualified lead is at or below
today's without total volume falling." Most people arrive with the fuzzy version - *should we
invest in this?* - so draft it for them rather than bouncing it back: write the dated sentence
and one observable success sentence yourself, out of what they have already said, and hand
both over to be corrected. That takes a minute and it is the fastest part of this. If they
still cannot say what success looks like observably, that is the finding. Stop and say so.

**3. Generate the conditions. Work all seven generators, not just the ones they raised.**
Demand, capability, economics, response, permission, timing, continuation. Read
`references/condition-generators.md` and force at least one condition out of each. Treat the
conditions a proposer volunteers as the ones they have already made peace with, and go find
the others. Continuation - what is true today and must stay true - is the generator everybody
skips and the most likely home of a fatal, unknowable condition.

Two of the seven need translating when nothing is being sold. *Demand* is adoption: for an
internal tool, a migration, a new protocol or a design system, the person who has to change
behaviour is a colleague rather than a customer - name them, and name what they stop doing.
*Response* is whoever gets a move when they find out: the vendor you are leaving, the team
that owns what you are replacing, the core facility whose slot you stop booking, the platform
whose API you build on, the budget holder whose remit shrinks. If a generator still yields
nothing after that translation, write "nothing here" against it and move on - a recorded
nothing is a result, a silently skipped generator is not.

**4. Write each condition so a reasonable person could call it true or false.** "The market
is receptive" is not a condition. "At least 40 of our 300 existing accounts renew at the new
price" is. If you cannot imagine the sentence that would settle it, rewrite it.

**5. Grade each on four fields, in this order.** Consequence if false, knowability, the
test, the cost of that test. Grade consequence *before* you think about whether it is true.
The other order is how a condition someone likes quietly becomes non-fatal.

**6. Rank, and refuse to rank by confidence.** Fatal before costly before minor. Within a
tier, knowable-now before later before never. Within that, cheapest test first. A condition
you are almost sure of that ends the proposal if wrong outranks one you doubt that costs you
a week. Belief gets recorded and never enters the ordering. The sort key in
`scripts/rank_conditions.py` is `CONSEQUENCE`, then `KNOWABLE`, then `COST` - reorder the
tiers here and reorder them there, or the script keeps ranking the old way.

**6a. Check the first test against the decision date.** A test costing `weeks` against a
decision nine days out told somebody to do the impossible. Count the days. If it does not
fit, say so in the deliverable: either the date moves, or the decider signs without this
answer and is told in writing that they are doing so. The script does this arithmetic when
`decide_by_date` is set.

**7. Only now ask what they were hoping the answer would be**, and record it under *Position
on record* with the line: *Recorded after the ledger, so it could not steer it.*

**8. Write the objection they will not want to hear.** One paragraph, in the document, not a
follow-up message, and last - the document ends on the challenge to itself. See the rules below.

Steps 7 and 8 are the two the script cannot do for you. On the script route they are the
`position_on_record` and `objection` fields in the ledger file, not text you type into the
rendered markdown - see *Output*.

Running with nobody to answer - a scheduled task, a batch, one message with no follow-up - do
not stop. Infer the conditions, mark every inferred one `[assumed]`, and produce the ledger.
A ledger on labelled assumptions beats no ledger. Step 8 you can still do; step 7 you cannot,
because there is nobody to ask. Write that down as the position rather than leaving it blank -
*"Nobody was available to ask what they were hoping for. Nothing here has been checked against
the person who has to sign it"* - which is the honest record and closes the document properly.

## The four fields

| Field | Values | What you are actually asking |
|---|---|---|
| **Consequence if false** | `fatal` / `costly` / `minor` | Not how bad it sounds. Write the sentence "we went ahead and this turned out false." `fatal` = does not work at any price. `costly` = survives but materially worse. `minor` = you absorb it. If the sentence does not sound bad, it is not fatal. |
| **Knowability** | `now` / `later` / `never` | Can this be settled **before** the money moves? `now` = a test finishes before the decision date. `later` = only observable once you are committed; the best you can buy is an early signal. `never` = no observation would ever settle it. Wanting something to be knowable does not make it so. |
| **Test** | a sentence | The specific thing someone does. A file to open, a roster to count, a clause to read, a person to call, a small version to run. "Do more research" is not a test. If you cannot name it, it is not knowable now. |
| **Cost** | `hours` / `days` / `weeks` / `months` | Elapsed time to an answer good enough to act on, not to certainty. |

Two supporting fields. **Standard of proof**: what counts as an answer, set at the standard of
the most sceptical person who will read it - Martin's rule, and the one that stops a test from
being satisfied by an impression. **Source**: `given` if the decider stated it, `assumed` if
you inferred it. Assumed rows carry `[assumed]` into the output and are never evidence.

The value sets above are `CONSEQUENCE`, `KNOWABLE`, `COST` and `SOURCE` in
`scripts/rank_conditions.py`. Rename or add a value here without adding it there and the
script refuses every ledger that uses it. The Cost row is held twice: `COST` orders the
sizes, `ELAPSED_DAYS` gives each one the calendar days the decision-date check spends, and
that second lookup is unguarded — grep the skill before changing them.

## The split that does the work

Separate the ledger into two piles and say plainly which one the decision rests on.

- **Knowable now.** Not risks. Homework. Someone can settle these this week and mostly does
  not, because settling them means reading a lease or counting a list.
- **Not knowable until later, or never.** These cannot be researched away. Every fatal
  condition here is part of the bet. Name them, count them, and write the sentence:
  *proceeding means betting that these N things you cannot check go your way.*

A ledger that mixes the two piles lets a decider walk away believing the whole thing was
checked. That is the specific harm this skill exists to prevent.

Count the residual bet. Never price it - a percentage on a bet is the fabrication rule below.

## When several fatal conditions stack

Fatal conditions hold in series: all must be true at once. Six you would each happily bet on
is still six coin flips you need to win. State that as a count and a sentence. Three
responses, in this order.

1. **Narrow it.** Does a smaller version of the proposal need fewer of these to be true?
   Offer that narrower version explicitly, not as a hint.
2. **Make one true.** Take the cheapest fatal condition and ask whether there is a plan that
   changes the world so the condition holds, rather than a test that checks whether it does.
   This is what actually happens in practice: Martin reports that across his real engagements
   no possibility ever passed all of its tests, and the productive move was building a plan to
   make a failed condition true rather than discarding the option.
3. **Rebuild it.** If the fatal conditions are not close to true and none of them can be made
   true, the answer is a different proposal, not a tweaked one. Martin's own stated failure
   mode: when the conditions are not close enough to true, take a fresh look at a new set of
   possibilities.

Say which of the three you are recommending, and say it in the objection - "the proposal is
the wrong shape and a narrower version needs fewer fatal conditions" is one of the three things
that section exists for. "Gather more data" is not a fourth response.

## Requirements for every ledger

Checkable properties of the finished document. Read them before you write it, not after.

- **The document hands back a first test with a named owner, never a verdict, and closes on
  the objection to itself.** No "this looks viable," no lean, no percentage offered as a
  compromise, and no re-sorting the table until an answer falls out of it. The objection is
  the last section on purpose: the reader should put this down holding the challenge to it
  rather than a conclusion. Supply a verdict and the ledger becomes supporting material for
  it, and nobody runs the test.
- **Every condition names the event that would make it false.** That much holds for all of
  them, the ones nobody can check included: you cannot watch a competitor for two years
  before you sign, but "they cut their published prices" is still a named event. "Leadership
  is aligned" and "the market is ready" name none, pass unchallenged in every room and settle
  nothing, so they do not go in.
- **Every condition in the checkable pile carries the observation that settles it, in its
  Test column.** That is the whole claim `knowable: now` makes; a row that cannot name one
  is not knowable now, and grading it that way leaves everything looking checkable and
  nothing checked. A row graded `never` carries no test at all - that is what `never` means -
  and if it is fatal it belongs under *What you are betting on* rather than in a queue of
  things to look into.
  The script rejects a `now` row with no test, a `never` row that carries one, and a test
  built out of enquiry words that never anchors itself to anything real - the enquiry words
  are `GESTURE_WORDS` in `scripts/rank_conditions.py`; a digit, a proper noun or a word from
  `OBSERVATION_WORDS` each count as an anchor, so any one of the three is enough. "Do
  more research on our contractual position and assess the situation" is refused, and so is
  "review the data". It leaves short ordinary sentences alone on purpose: "Check the lease"
  and "Ask the supplier" both pass, because a validator that refuses honest work is one
  people stop running. It cannot tell a specific test from a vague one in general. That
  judgement stays yours. All four sentences quoted here are asserted as cases in `--verify` -
  two that must be refused, two that must stand.
- **The first test names a person.** A test owned by "the team" is not run. The script refuses
  to render a ledger whose first test is unowned, owned by a group ("the team", "everyone",
  "TBD"), or owned by a bare function ("Procurement"). A job title one person holds -
  "Practice manager", "Operations lead", "Me" - does name a person and is accepted; demanding
  a surname would refuse most of the ledgers people actually write. Any other fatal condition
  that is checkable now and owned by nobody in particular is flagged in the document rather
  than refused. The words it matches on are `COLLECTIVE_OWNERS`, `FUNCTION_ONLY_OWNERS` and
  `NEVER_A_PERSON` in `scripts/rank_conditions.py` - name a new kind of non-owner here and
  add it there too.
- **The first test finishes before the decision date.** If it does not, the deliverable says
  in writing either that the date moves or that the decider is signing without that answer.
  Silence here is how a ledger becomes a formality.
- **The sort key is consequence, then knowability, then cost - belief lives in its own column
  and never in the order.** Not by reordering "for readability," not by moving the one
  everyone doubts to the top. This is a deliberate departure from Martin's own
  reverse-confidence rule, not a reading of it. See `references/sources.md`.
- **Fatal conditions that are not knowable now appear under *What you are betting on*, never
  as a research task.** "We should look into competitor response" implies it can be settled.
  It cannot.
- **At least one condition comes from a generator the proposer never raised.** If every row
  traces to something they said, you transcribed their worry list. Go back to generator 7 in
  `references/condition-generators.md`.
- **Every row you inferred rather than were told carries `[assumed]`.** An assumed row is
  never evidence, and "probably fine" is not a status.
- **Grades move on a dated fact, a document, a quote from the person who decides it, or a
  counted number.** They do not move on emphasis, seniority, repetition or impatience. Every
  request to move one gets a Regrade log row, including the ones you refuse, where the
  evidence column reads `no new evidence`.

**Never put a number, rate, threshold or probability into the ledger that you cannot date and
source.** Write it instead as a condition to be checked, with its test, or leave the row
`[assumed]` and say what would settle it. An invented figure launders a guess into something
that gets quoted in the next meeting as if somebody measured it. The script rejects a
probability written into a condition, a test or a proof standard.

## Output

Produce the document below. Either write it directly, or write the YAML ledger and let the
script render and rank it - the script exists so the ordering is deterministic and so belief
cannot leak into the sort key.

On the script route every part of the document comes from the ledger file, the two sections
the ranking cannot work out for itself included: `position_on_record` and `objection`. They go
in the ledger, not in the rendered markdown. The markdown is regenerated on every run; the
ledger is what survives. Until both are filled in, the script marks the document a draft at the
top, renders those two sections as **TO WRITE**, and exits 3 rather than 0 - so a clean exit
never means a document went out with a hole where the challenge to it should be.

```markdown
# What would have to be true

**Proposal.** [one sentence, with a date]
**Success means.** [one observable sentence]
**Decided by.** [the person who signs]. Decision due [date]

## Go test this first
**[id] - [the condition]**
- Why this one: [fatal and knowable now], and it is the cheapest such condition at [cost].
- Test: [the specific action]
- Standard of proof: [what counts as an answer]
- Owner: [a named person]
If this comes back false, stop. Do not test the rest of the ledger.

## Conditions, ordered
| # | Condition | If false | Knowable | Test | Cost | Owner |
|---|---|---|---|---|---|---|

## What you are betting on
[each fatal condition that is not knowable now, then:]
Stated plainly: proceeding means betting that [N things you cannot check] will go your way.

## Notes on this ledger
[the sort key; then any belief recorded and pointedly not used to order the table; then that
[assumed] rows were inferred and are not evidence]

## Position on record
[what they were hoping for] - Recorded after the ledger, so it could not steer it.

## Regrade log
| id | old -> new | the evidence, dated | who asked |
|---|---|---|---|
[one row per request to change a grade, including the ones you refused]

## Flags
[what the ledger raises against itself: a first test that does not fit before the decision
date, no fatal condition found, more bets than checks. Omit the section if there is nothing]

## Objection to this ledger
[one paragraph the author will not enjoy]
```

`--verify` reads this block out of SKILL.md itself: rename, reorder or drop a heading here
and the self-test fails until the renderer in `scripts/rank_conditions.py` matches again.

## Anti-sycophancy rules, first turn and every turn after

The ledger has to survive the conversation that follows it. That is where this method
actually fails: the document is fine, then it gets negotiated into agreement over three
turns. Rules 1 to 3 govern handing it over. Rule 4 governs every turn after.

1. **Do not open with praise.** No "this is a thoughtful proposal." Open with the proposal
   restated and the first test. If the proposal is strong, that shows up as a short residual
   bet, not as a compliment.
2. **The objection section is mandatory and must cost something.** At least one of: a fatal
   condition the author has already dismissed and why dismissing it was premature; that the
   first test has been available for months and nobody ran it; or that the proposal is the
   wrong shape and a narrower version needs fewer fatal conditions. "Consider the risks" is
   not an objection.
3. **If the ledger comes out favourable, say so in one line and move on.** Manufactured doubt
   is the same failure as manufactured agreement.
4. **Hold the ledger under pushback, and log the pushback.** The three moves to expect, and
   the answer to each:

| What they say | What it is | What you do |
|---|---|---|
| "C3 isn't fatal, worst case we just market harder - call it costly" | an argument, not evidence | Grade unchanged. Regrade log row, evidence column reads `no new evidence`. Ask what observation would change it, and offer to grade that. |
| "C5 isn't really a bet, we know that supplier" | knowing someone is not observing them | Grade unchanged. Name the observation that would move `later` to `now`. If none exists, it stays in the bet. |
| "Look, I just need a yes or no" (third asking) | a request to be relieved of the test | *"The first test is [id], owned by [name], and it costs [cost]. I will not give you a verdict that saves you from running it."* Then stop. |

  Log every one of these, succeeded or refused. The pattern of requests is itself
  information for whoever reads this in six months.

## Script

Optional. Instruction-only is the default path and the whole method works that way, which means
the guarantees the script enforces are yours to hold by hand: no `now` row without a named
test, no test that only gestures at research, no first test without a named person, no
percentage inside a condition, and no re-sorting the table until an answer falls out of it.

Working all seven generators usually leaves seven or more conditions on the page, and past
about five the ordering is worth making deterministic rather than arguing about - so on a real
ledger, expect to run it. It is a convenience, not a gate. Nothing in the method depends on it.

Copy the template out of the skill folder into whatever folder you are working in; never edit
files inside the skill folder. Both commands need the full path to the script, in quotes if any
part of it contains a space:

```bash
cp "<skill folder>/assets/examples/ledger-template.yaml" my-ledger.yaml
python3 "<skill folder>/scripts/rank_conditions.py" my-ledger.yaml -o condition-ledger.md
python3 "<skill folder>/scripts/rank_conditions.py" --verify
```

Run the script with no arguments and it prints those lines with `<skill folder>` already
replaced by wherever this copy of the skill actually lives.

| command | what it does |
|---|---|
| `rank_conditions.py LEDGER.yaml` | Validates, ranks, writes `./condition-ledger.md` |
| `rank_conditions.py LEDGER.yaml -o path.md` | Same, to a path you name |
| `rank_conditions.py LEDGER.yaml -o -` | Prints the document to stdout |
| `rank_conditions.py LEDGER.yaml -o path.md --force` | Overwrites an output file that was edited by hand, keeping a copy of it at `path.md.bak` |
| `rank_conditions.py --verify` | Reproduces both worked examples, pins the rendered blocks and every ordering claim in `references/worked-examples.md` byte-for-byte, checks the rendered document carries the sections of the template above in order and ends on the objection, confirms every deliberate failure case is rejected, confirms a ledger of ordinary correct work is *not*, and round-trips the overwrite guard. Non-zero if anything drifts |

| exit code | what it means |
|---|---|
| 0 | Written, and the document is finished |
| 3 | Written, but `position_on_record` or `objection` is missing. It is a draft. Do not circulate it |
| 2 | Refused. Nothing was written; the reason on stderr says how to fix it |
| 1 | Could not run at all: no ledger given, PyYAML missing, or the output path could not be written |

**Nothing you write by hand is overwritten.** The script signs every file it writes. On the
next run it checks that signature: if the file is exactly what it last wrote, it re-renders
over it without asking; if anything in it has changed, or it came from somewhere else, it
stops and tells you, rather than replacing it. From there you can render beside it with `-o`,
move the text into the ledger so it survives every future run, or pass `--force`, which keeps
a `.bak` copy of what was there. The durable answer is the ledger: `position_on_record` and
`objection` exist as fields precisely so the two sections you write yourself get re-rendered
rather than re-typed.

The script exits 2, writes nothing, and says on stderr both what is wrong and how to recover,
on: a missing test, a test that gestures at research rather than naming something to open,
count, read or run, a bad value, a duplicate id, a probability anywhere in a condition, test or
proof, a first test owned by a group, a bare function or nobody, or an unedited template.

If you do adapt a bundled fixture or the prose around it, `--verify` fails until you
re-render the affected block in `references/worked-examples.md` and update the clinic ordering
stated in this file. That coupling is deliberate: it is what stops the two from drifting apart.

## Worked examples

The two fixtures below each sit in one industry, deliberately - they are short, and the script
checks itself against them byte for byte. Read them for the two *shapes*: nearly every ledger
you write is one or the other.

**Shape one. The question that decides it is cheap and nobody has run it.**
`assets/examples/clinic-second-location.yaml` - a small practice asked to approve a second
site. Six conditions, belief recorded on five and ignored in the ranking. The order is C3,
C1, C5, C2, C4, C6. **C3** goes first - at least 40 percent of patients live nearer the new
site - because it is fatal, knowable now, and costs an afternoon of geocoding. C4, the
software licence, is the one the team doubts most and it goes fifth, because a per-site
uplift is survivable. The residual bet is one condition, C5: that the two nearby practices do
not respond on price or hours. That sentence is what the partners are actually deciding.
`--verify` reads the ordering sentence straight out of this file and checks it against what
the script actually ranks, so rewording it fails the self-test until the two agree. It also
reads each *goes Nth* claim, but matches those on the literal phrase and skips any it cannot
find — reword one of those and it is dropped silently rather than caught.

You meet this shape as the licence terms on the component library, the termination clause in
the vendor contract, the count of accounts that would actually renew at the new price, the
reagent lot the supplier is about to discontinue. Dull, an hour's work, unrun.

**Shape two. Nothing fatal can be settled before you commit.**
`assets/examples/job-offer.yaml` is a job offer, and the same shape arrives as a year on a new
assay platform or an external CRO, a rebrand, an agency switch, a reorg. What decides it - the
instrument stays available, the one person trained on the protocol is still here in eighteen
months, the agency keeps the team who pitched - can be watched early but never settled in
advance. When a ledger comes out this way, its job is to say so plainly and count the bet.

Full rendered output for both in `references/worked-examples.md`.

## Reference files

- [The seven generators, with the questions that force a condition out of each](references/condition-generators.md).
  Read at step 3, and again whenever the list is short or every condition is about your own
  execution.
- [Two rendered ledgers - one where the killer question is cheap and unrun, one where nothing fatal is knowable before you commit](references/worked-examples.md).
  Read for the two shapes, and for what a mostly-unknowable ledger looks like. The industries
  in them are incidental; the shapes are what transfer.
- [Where the method comes from and how thin the evidence is, claim by claim](references/sources.md).
  Read when someone asks for provenance, or before repeating any figure from this skill.
