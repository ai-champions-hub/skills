---
name: make-me-a-tool
description: 'Use this skill when someone redoes the same calculation by hand every week or month and wants to stop, or wants colleagues to try their own numbers instead of emailing for a re-run - how much stock or concentrate to pipette, cost per sample, per unit, per attendee or per hire, how many people or how much capacity a given load needs, what to quote or charge per hour, how much has to sell to cover a cost, a sizing, scaling or unit conversion. Trigger on casual phrasing too, like "can you make me a calculator for this", "I keep rebuilding the same math", or "I want the team to run this themselves". Fits one calculation with a handful of typed-in numbers, not rows of data. The deliverable is one self-contained HTML file with live inputs, the formula on screen, built-in checks and a stated list of what it ignores. Do NOT use when the deliverable is a spreadsheet model (build-me-a-model), a dashboard of data that already exists (dashboard-this), or a diagram (explain-it-visually).'
license: MIT
compatibility: Python 3.11 with lxml, plus Node for the builder's --verify self-test; both are preinstalled. No network access at build time or run time. The script writes only to the output path it is given.
metadata:
  summary: "A calculator colleagues can run themselves, with the formula on screen."
  runtime: code+packages
---

# Make Me a Tool

A tool that computes the wrong thing beautifully is worse than no tool, because people
stop checking it. Everything here follows from that: the formula is the user's, said
back to them in words and confirmed before a line of code exists, and the finished page
shows its own arithmetic so a recipient can audit it without trusting you.

| Where the user is | What to do |
|---|---|
| They can say the calculation as a sentence | Step 1 interview, step 2 restatement, then build |
| They say "the usual formula" or name a calculation without stating it | Stay in step 1 and ask. Do not supply the missing arithmetic |
| The calculation is a schedule rather than a formula | Read the next section aloud to them **before** the interview, then agree the smaller question the tool will answer |
| They hand you a finished JSON spec | Skip to step 4: run `--verify`, then build |
| They have no worked example to check against | Build only after saying plainly that the tool will ship unverified |
| The numbers already exist and they want to see them | Wrong skill - that is `dashboard-this` or `spreadsheet-interrogation` |

## What this cannot build. Say so before the interview, not after

The builder's whole language is: named numbers in, one line of arithmetic each, one
number out. It has no lists, no loops, no dates and no memory of a previous period.
So it cannot do any of these, and no amount of spec-writing will make it:

- **A row per date or a row per item.** A month-by-month channel report, a dosing or
  payment schedule, a plate-by-plate log, a cohort table. Every row is its own set of
  numbers, and the tool has one box per number.
- **Anything that rolls forward.** A loan amortising month by month, a culture
  growing overnight from yesterday's count, a rolling headcount, stock carried
  between periods. Each period depends on the last, and there is no last.
- **Reading a file.** No CSV, no spreadsheet, no pasted table. Every number is typed
  into a box by the person using it.

If the request is one of these, say so in your first reply, in one sentence, before
you ask a single interview question: *"The tool I can build takes one figure per box
and does one pass of arithmetic. What you have described has a row per date or per
item - a schedule - and I cannot build it. What I can build is X - is that worth
having?"* Then agree what X is and interview against X. A user who finds this out at
step 4, after answering eight questions and signing off a restatement, has been
wasted.

X is almost always one row of the thing they described: one month rather than the
twelve, one plate rather than the run, one deal rather than the pipeline, one hire
rather than the headcount plan. That single row is usually the part they re-derive by
hand anyway, so say what X would be in the same breath as the refusal rather than
asking them to invent it.

Two other skills may fit better: a period-by-period model belongs in
`build-me-a-model`, which has a spreadsheet's rows and columns; numbers that already
exist belong in `dashboard-this`.

> Paths written as `$SKILL_DIR/...` below belong to this skill and resolve against
> the skill's own directory. Paths you choose for the finished HTML file and for the
> spec it is built from are yours and resolve wherever you say - step 4 says how to
> keep track of which is which, and where to leave the spec.
> The builder and the page it writes need no network at any point; do not add one.

**Capability this uses:** code execution and file creation. Without it switched on
(Settings, then Capabilities) no file can be produced and this skill cannot run.
Nothing here is legal, tax, investment or compliance advice.

## What you produce

One HTML file. Not a page of prose about the calculation. The file contains:

| Section | Contents |
|---|---|
| Inputs | One control per input: number box, slider with a stated range, dropdown or toggle. Each carries its unit, plus a one-line note when the label alone leaves the number ambiguous |
| Result | The main answer in large type, secondary answers below it, and a plain-text summary block to paste into an email |
| How this is calculated | Every step: a plain-language sentence, the formula written with the user's own labels, and the same line again with the current numbers substituted |
| What this does not account for | The limits, in the user's language, at least one line |
| Self-check | Known inputs with answers worked out before the tool existed, at least one of them an invariant, named on the page as one. Runs on load, reports pass or fail |
| Footer | Who stated the formula and when, the build date, and the statement that the file is offline and stores nothing |

## Requirements for every file you hand over

- **The calculation panel carries every step in the user's own labels, with the current
  numbers substituted.** A colleague who did not build the file has to be able to check
  it on screen, without opening it in a text editor.
- **Every number the page displays comes from an input or from arithmetic on inputs.**
  A default is a number the user gave you. If they will not give one, ask for it rather
  than picking a plausible round number.
- **Rates, fees, thresholds and tax percentages appear as labelled inputs.** Baked into
  a formula as a constant, they go stale silently and the tool keeps looking right. If a
  figure was true on a particular date, put the date in that input's help text.
- **No number in the page's own sentences that the reader can move.** A subtitle
  reading "at the 2 percent conversion rate and the 18 percent service charge" over
  sliders running 0-10% and 0-25% is a page that describes a calculation it is no
  longer doing the moment anyone drags one, and the print button turns that into a
  document misstating its own terms. Write `{input_id}` and the builder substitutes
  the live value, updated on every keystroke, in the subtitle, the limitations, the
  help lines and the output notes. The builder refuses any figure in the subtitle
  bar a date, and refuses one anywhere else that matches a control's current value.
  **A dated sentence is exempt**, because it is a statement about a document rather
  than about the calculation: "10 mg/mL is the stock concentration on the lot
  certificate dated 2026-08-09" stays true when someone drags the slider, and
  `{stock_conc}` there would be actively wrong - it would restate a signed record
  every time the reader ran a what-if. Date the sentence or say the figure in words;
  do not substitute a live value into a claim about a contract, a lot certificate, a
  protocol or a published price list.
- **A period that can be a fraction is a compounding convention, and the page has to
  say which one.** `(1 + r) ** t` where `t` steps in quarters is not annual
  compounding: it compounds smoothly at an annual rate. Over 5.25 years at 8% the
  two answers separate, and on anything large - a multi-year contract value, a
  population count, a compounding growth target - they separate by enough that
  whoever has to sign the number will find it. Ask the user which their contract,
  protocol or policy says, then either declare
  `"part_period": "fractional"` (the arithmetic as written) or write the convention
  they actually have - whole periods with simple interest across the stub is
  `(1 + r) ** floor(t) * (1 + r * (t - floor(t)))`, which this grammar can express.
  The builder then prints the true sentence beside the formula itself.
- **The self-check panel holds at least one case the user worked out before the tool
  existed, and it passes.** With no such case the tool is unverified, and the handover
  message says that in those words.
- **At least one check is an invariant, not a re-run of the user's own arithmetic,
  and the builder refuses the spec without one.** A hand-worked example is written by
  the same person who stated the formula, so a misunderstanding they hold goes into
  the formula AND into the number meant to catch it, and the file ships saying "all
  checks pass". An invariant is a value known from the shape of the calculation
  without computing it: a result that must be zero when a rate is set to zero, a
  figure that must double when one input doubles, an answer that must stop moving
  below a threshold, a total that must collapse to the plain sum when every add-on is
  switched off, a quantity that must not move when the inputs it does not depend on
  do. Say what it is in the check's `invariant` field, and list in that check's
  `inputs` only what the property fixes: the builder moves everything else across its
  whole range and refuses the check if the expected value stops holding, naming the
  input and the value that broke it. That sweep is the difference between a property
  and a worked example, and a check that pins every input is refused as the latter.
  Where the property is a relationship rather than a fixed number, expose the gap as
  an output and assert that it is zero. "The parts add back to the total" is not
  enough - a wrong split still sums correctly.
- **`tolerance` stays rounding slack.** The builder caps it at half of the smallest
  digit that output actually displays - the digit as shown, so a percentage rescaled
  by 100 is capped on the percentage point and not on the raw fraction - and nothing
  lifts that cap, so a check that passes can never hide two numbers the page prints
  differently. Half the last digit on screen is the most a rounded answer can be out
  by, and the cap holds at any scale: on a figure shown to the dollar the most a check
  may absorb is 50 cents, whether the figure is $215 or $20,000,000; on one shown to
  eight places it is five billionths. On a figure smaller than the digits it
  is shown to, the cap shrinks with the figure, because slack wide enough to swallow
  the answer certifies anything. A tolerance wide enough to trip the cap
  is how a shipped file says "all checks pass" over an answer that is badly out. When
  the formula and the hand-worked answer genuinely disagree, take it back to the user
  and let them decide which is wrong.
- **Each slider range is the range the user stated as realistic.** A slider running to
  40% tells the recipient that 40% is on the table. Widening it to make the tool feel
  capable puts a number in the user's mouth that they never said.
- **The file loads nothing over the network.** No fonts, no CDN, no analytics, no remote
  images, no account. It has to work on a plane and it has to work in five years.
- **Defaults are illustrative round numbers, not real client, personal or account
  figures.** If the user wants their own numbers preloaded, say plainly that the file
  then carries those figures wherever it is forwarded.
- **No file is written before the user has said yes to the step 2 restatement**, and no
  file is handed over before the builder has printed a number for it.

## Step 1. Interview. Do not skip and do not compress

Ask for all eight. If the user answers vaguely, ask again with a concrete example
rather than filling the gap yourself.

1. **The inputs.** Every number that changes. For each: what it is called in their
   words, its unit, the value they would start from, and the lowest and highest
   values that are realistic. The range matters more than it looks: it is what
   turns a text box into a slider and what lets the tool flag a typo. Two figures
   said in passing - "2 days for a workshop, or 90 for a big build" - are examples,
   not the range. Ask for the smallest and the largest job they would ever put
   through the tool, then check that everything they have mentioned selling fits
   inside what you wrote down, half-days and outliers included. A slider with a
   floor of 2 days cannot quote the half day they told you about, and nothing in
   the build will catch it: the builder checks that the default sits inside the
   range, never that the range covers the work.
2. **The calculation, in their words.** Have them say it as a sentence. "Take the
   total, take off the discount, divide by the number of people who show up."
3. **What the output means and what it decides.** A number nobody acts on does not
   need a tool.
4. **Which numbers change often and which rarely.** Often means an input at the top.
   Rarely still means an input, never a constant buried in the formula.
5. **What a wrong answer would cost.** This sets how many self-checks to build and
   how loudly to state the limits.
6. **One worked example they already trust.** Inputs and the answer, computed some
   other way. Two or three are better. Without at least one, the self-check is
   circular and the tool proves nothing.
7. **One thing that must be true whatever the inputs are.** Not another worked
   example - a property. Most people cannot produce one cold, so do not wait for it:
   ask one of four questions and offer them the answer to confirm. Set a rate to
   zero - what has to be zero, or unchanged? Double one input - what has to double?
   Go below a threshold - what has to stop moving? Switch every add-on off - what
   does the answer have to collapse to? "With no service charge the cost per head is
   exactly the total divided by the guests." "When the stock is already at working
   strength, no buffer is added." "At a zero commission rate the payout is zero."
   This is the only check that survives you and the user sharing one
   misunderstanding, and the builder will not build a spec without one, so do not
   leave the interview until you have it. If the four questions produce nothing, the
   zero case almost always does: set the input that drives the answer to zero and ask
   what the answer has to be. If even that produces nothing, the calculation is not
   understood well enough to build yet - say so rather than shipping a file whose
   checks only prove it agrees with itself.
8. **Every convention hiding inside the words.** Anywhere a rate meets a period or a
   count meets a part: does a part year compound, accrue simple interest, or count
   for nothing? Is a part person rounded up? Is the rate on the opening balance or
   the average? These are the questions where the calculation sounds agreed and is
   not, and where the tool ends up saying one thing and doing another. Ask them
   explicitly and write the answer into the step's `plain` sentence.

**Never supply a formula the user has not stated** - not from the industry, not from the
name of the calculation, not from a similar tool you have seen. "Something like a return
calculation" or "the usual formula" is not a specification: name the piece that is
missing and ask for it, and if the user cannot state it, stop there and tell them the
tool cannot be built until someone does. A guessed formula will be used for years.

Where the user names a *structure* rather than arithmetic - a 100% catch-up to a 20%
carry, straight-line depreciation, a day-count convention - they have not given you a
formula, and you are not entitled to fill it in silently. Write the one line you
believe it means, next to a number it produces on a case they can check, and ask them
to confirm that line specifically. Then say so in `formula_source`: "proposed by the
assistant on <date>, confirmed by <name>". A tool whose provenance says the user
stated a formula they never saw is the same lie as a wrong number.

A role is enough for the who, and is often better than a name in a file that will be
forwarded around: "the events lead" is provenance, "someone at the client" is not.
Where you proposed the arithmetic, the line has to carry both halves - who proposed
it and who confirmed it. What is never enough is silence about who, or about when:
the builder refuses a `formula_source` with no date in it.

## Step 2. Restate and get confirmation. This is the gate

Before any code, write back:

```
Inputs:      Guests expected (20 to 500, usually 120)
             Venue fee, dollars (usually 9,000)
             ...
Calculation: Servers needed = guests divided by the service ratio, rounded up
             Cost per guest = (venue + food + staff) with service charge added,
             divided by the guests who actually turn up
Output:      One dollar figure per attending guest, used to set the ticket price
Checks:      100 guests, 10,000 venue, 100 food, no service charge gives 215
Invariant:   with no service charge, cost per head is exactly the raw total / guests
Conventions: part servers round up; the no-show rate applies to catered guests, not
             to invited guests
Ignores:     tax, audio visual, deposits
```

Then ask: "Is this the calculation, in the right order, with nothing missing?"

Wait for a yes. If the user corrects one line, restate the whole thing again. Do not
build against a half-corrected description.

Say the ranges out loud as part of it, as the template does. They are the half of the
spec a user will not think to check unless you read it back, and a range that leaves
out work they actually sell is the thing you want to find here rather than at step 5,
when they open the file and cannot quote the job in front of them.

## Step 3. Write the spec

The builder takes a JSON spec. Read `references/spec-format.md` for the full field
list, and `references/worked-specs.md` for three complete specs to copy the shape of.
The shape:

```json
{
  "title": "Event budget per head",
  "formula_source": "Stated by the events lead on 2026-08-06 and confirmed line by line",
  "inputs": [
    {"id": "guests", "label": "Guests expected", "type": "slider",
     "default": 120, "min": 20, "max": 500, "step": 5, "decimals": 0},
    {"id": "venue_fee", "label": "Venue fee", "type": "number", "unit": "currency",
     "default": 9000, "min": 0, "max": 200000, "decimals": 0},
    {"id": "food_per_head", "label": "Food and drink per head", "type": "number",
     "unit": "currency", "default": 85, "min": 10, "max": 600, "decimals": 0}
  ],
  "intermediates": [
    {"id": "total", "label": "Total cost",
     "formula": "venue_fee + guests * food_per_head",
     "plain": "The venue, plus food for every guest catered for"}
  ],
  "outputs": [
    {"id": "per_head", "label": "Cost per guest", "primary": true,
     "format": "currency", "formula": "total / guests",
     "plain": "Total cost divided by the number of guests"}
  ],
  "limitations": ["Tax. Every figure here is before sales tax."],
  "tests": [
    {"name": "Hand-worked base case", "tolerance": 0.005,
     "inputs": {"guests": 100, "venue_fee": 10000, "food_per_head": 100},
     "expect": {"per_head": 200}},
    {"name": "A free venue costs exactly the food", "tolerance": 0.005,
     "invariant": "With no venue fee the cost per guest is the food cost per guest, however many come.",
     "inputs": {"venue_fee": 0, "food_per_head": 85},
     "expect": {"per_head": 85}}
  ]
}
```

`--verify` builds every complete spec printed in this file and in
`references/worked-specs.md`, so an example that stops working is a build failure,
not a surprise later.

Rules the builder enforces and refuses without: at least one input, one output, one
limitation, one test, one of those tests declaring an `invariant`, a `plain` sentence
on every output, and a `formula_source` recording who stated the calculation and when.
Seven more refusals to know before you write the spec, because each one used to ship
a wrong file quietly:

- **`formula_source` has to carry a date as well as a who.** A role is enough for
  the who - "the account director" - but the date is not optional, and a source with
  no date in it is refused. The footer is the only record the finished file keeps of
  where its arithmetic came from, and it will be read by someone who was not in the
  room, on a file that outlives the conversation that made it.
- **Field names are checked against a closed list.** `limitation`, `fromat`,
  `decimlas` are rejected with a suggestion, not silently ignored.
- **Labels must be unique** across inputs, steps and outputs. Labels are printed
  inside the on-screen formula, so two things called "Rate" render as "Rate - Rate".
- **A formula is one line.** Wrapping one is refused; split it into `intermediates`.
- **A figure in the subtitle is refused, and a figure anywhere else in the page's
  prose that matches a control's current value is refused.** Write `{input_id}` and
  the page keeps the sentence in step with the control. Numbers that are genuinely
  part of the arithmetic - "divided by 12", "rounded up to a whole person" - are fine
  as long as they appear in a formula too.
- **A power whose exponent can be a fraction must declare `"part_period"`,**
  `"fractional"` or `"whole"`, and the declaration must match the arithmetic. The
  builder writes the matching sentence onto the page and into the limitations, so the
  page states the compounding it is actually doing.
- **A check declared `"invariant"` is tested as one.** The builder moves every input
  that check leaves out of its own `inputs` - both ends of each range, three places
  across it, every dropdown option, both sides of a toggle - and refuses the check if
  the expected value stops holding. A worked example with the word on it does not
  survive the first move, which is the point. And the spec's invariant has to be one
  the sweep could actually break: if a check pins every input its expected output
  really reads, the builder can only move controls that output never looks at, so it
  cannot fail whatever the formula says. Such a check is allowed - "no price on this
  page moves the staffing" is worth printing - but it does not satisfy the
  requirement, and a spec whose only invariant is of that kind is refused.

Formulas are arithmetic only, over the ids you declared: `+ - * / // % **`,
comparisons, `and`, `or`, `x if c else y`, and `min max abs round sqrt floor ceil
log log10 exp pow` (the same eleven names key `ALLOWED_FUNCS`, `_PY_FUNCS` and
`_JS_FUNCS` in `scripts/expr.py` - a twelfth has to land in all three). Anything
else, including attribute access, any other function call and any import, is
rejected before a file is written. There is no `eval` in the generated page.

## Step 4. Build it

`$SKILL_DIR` is the folder this SKILL.md sits in. It is not the working directory,
and nothing below works until it is set. Set it once, from the path you loaded this
file from, or find it:

```bash
SKILL_DIR=/the/path/you/read/SKILL.md/from     # if you know it, use it
# if you do not:
SKILL_DIR=$(dirname "$(find ~/.claude/skills ~/skills ./skills . /mnt/skills \
  /opt/skills -maxdepth 4 -path '*make-me-a-tool/SKILL.md' 2>/dev/null | head -1)")
ls "$SKILL_DIR/scripts/build_tool.py"
```

That `ls` has to print a path. If it prints an error, `SKILL_DIR` is wrong - do not
carry on and do not guess a different folder; ask the user where the skill is
installed. Nothing below this line works without it.

Then these two lines, in this order. Both paths are yours, not the skill's: give
them in full, and read back the absolute path the builder prints.

```bash
python3 "$SKILL_DIR/scripts/build_tool.py" --verify
python3 "$SKILL_DIR/scripts/build_tool.py" --spec "$HOME/event-budget.spec.json" \
  --out "$HOME/event-budget.html"
```

**Write the spec beside the finished HTML and leave it there** - same folder, same
name, `.spec.json`. It is the only editable form of the tool: every later change goes
into the spec and rebuilds, and a spec left in a temp folder is gone by the next
session, leaving whoever picks it up to write it again from the transcript. Tell the
user in step 5 that both files exist and which one gets edited. The two paths now
differ by one word, so the builder refuses an `--out` that lands on a `.json` file
rather than writing the page over the spec.

| command | what it does |
|---|---|
| `build_tool.py --verify` | **run this first.** Builds four fixtures, executes the built page's own JavaScript, reads back what it displays and what it says about itself, and rejects 36 malformed specs. Catches a broken install before it costs you the session. Needs Node on PATH; the page it builds never does |
| `build_tool.py --example` | prints a complete worked spec to copy from |
| `build_tool.py --spec SPEC.json --out /full/path/name.html` | builds the tool, prints where it wrote and the result at the default inputs |

Every failure exits non-zero with one line on stderr naming the field or formula at
fault; `references/spec-format.md` ends with a table of those messages. A test
expectation that does not match its formula means one of the two is wrong: take it back
to the user rather than editing the expectation.

**A clean build proves the page computes what the spec says, not that the spec is the
user's calculation.** Only the hand-worked test cases and the printed result at the
default inputs test that. Read the printed number: if it is not close to what the user
expects, the formula is wrong, not the tool.

The HTML the builder writes is yours to open and read - open it in a browser, drag a
slider, look at the calculation panel. What you must never do is edit it by hand. The
sentences, the substituted numbers, the calculation panel and the self-check are all
generated from the spec; a hand edit is covered by no check and is gone the next time
anyone rebuilds. Change the spec and build again - it takes a second.

The builder counts one check per expected value, not one per entry in `tests`: three
cases asserting two outputs each print as "6 built-in checks", and the page says
"6 checks" too. Use the number the builder printed when you tell the user in step 5,
or you will contradict the file they are looking at.

## Step 5. Hand it over

If you narrowed the request to fit the builder - and if the calculation was a
schedule, you did - the first two sentences say so: this tool answers a smaller
question than the one you asked, here is the question it answers, here is what you
still have to do by hand. The limitations panel sits under the result, and by the
time anyone reads it they already have a number in front of them.

Then, in this order: where the file is, in full, and where its spec sits beside it
for the next change; what the main number means; which
conventions it picked where the calculation had a choice; that the self-check at the
bottom passes and what the invariant proves; what the tool ignores; and that it works
offline and can be forwarded. Then ask them to check one month they have already done
by hand. First real use should be a comparison, not a decision.

## Files

| Path | Read it when |
|---|---|
| [Spec format - every field, the four input types, the eight output formats, the formula grammar, the tests and the tolerance cap](references/spec-format.md) | Writing the spec in step 3, and whenever a build is refused - it ends with a table of every error message. It opens with a table of contents; jump to the section you need rather than reading it end to end |
| [Worked specs - three complete specs, two printed in full and one printed by `--example`](references/worked-specs.md) | You want a finished spec to copy the shape of: a freelance rate (numbers and sliders only), an event budget (every input type, both kinds of invariant) or a dilution for a run (physical quantities, no money) |
| [What makes a tool trustworthy to someone who did not build it](references/trustworthy-tools.md) | Read before handing the file to anyone who did not commission it, to know what a recipient checks in the first thirty seconds |
| `scripts/build_tool.py` | Run it. Do not read it, and do not rewrite the generated HTML by hand |
| `scripts/expr.py` | The restricted expression engine. Imported by the builder |
