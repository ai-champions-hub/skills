# Choosing the diagram type

- [The test that picks the type](#the-test-that-picks-the-type) — five questions, stop at the first yes
- [The distinctions that get confused](#the-distinctions-that-get-confused) — flow vs timeline, flow vs tree, tree vs network, decision trees, approval and escalation maps, org charts and entity structures
- [The same content, in the shape that fits it](#the-same-content-in-the-shape-that-fits-it) — a renderable matrix spec, and why an empty cell prints NOT STATED
- [When the honest answer is more than one diagram](#when-the-honest-answer-is-more-than-one-diagram)
- [The complexity cap](#the-complexity-cap) — why twelve, what to do instead of overriding it, and the hard ceiling at forty

Choosing wrong is the most common failure and the most damaging one, because a
diagram in the wrong shape does not merely fail to help. It asserts something
untrue about the content. A process drawn as a hierarchy claims that the second
step reports to the first. A set of relationships drawn as a tree claims that one
of them is on top. Readers absorb that claim without noticing they have done it.

## The test that picks the type

Work down the list and stop at the first yes.

| Ask | If yes | Type |
|---|---|---|
| Does one thing happen, then the next, and could a person do them in order? | It is a process | `flow` |
| Is there exactly one thing at the top, and does everything else hang beneath exactly one parent? | It is a hierarchy | `tree` |
| Does every item carry a date, a period, or a stated position in time? | It is a chronology | `timeline` |
| Are several options being held against the same set of criteria? | It is a comparison | `matrix` |
| Do things connect to each other with no top and no order? | It is a set of relationships | `network` |

## The distinctions that get confused

**Flow versus timeline.** A flow is ordered by dependency: this cannot start until
that has finished. A timeline is ordered by the calendar. If the user can tell you
when each item happens, it is a timeline. If they can only tell you what has to
come first, it is a flow. Drawing a flow as a timeline invents dates. Drawing a
timeline as a flow invents dependencies. Both are fabrication.

**Flow versus tree.** In a flow the arrows mean "and then". In a tree the lines
mean "reports to", "is owned by", "is part of". A tree in which any box has two
parents is not a tree, and the renderer refuses it and tells you so. That refusal
is usually correct: what you have is a flow, or a network.

**Tree versus network.** A tree needs a top — one top. If the user cannot say what
is at the top, or if the answer is "it depends who you ask", it is a network.
Forcing a network into a tree picks a winner the user never picked. If the content
is two hierarchies with nothing running between them, that is two diagrams: the
renderer refuses to draw them as one tree, because under a single title a reader
takes them for one structure and the absence of a joining line tells them nothing.

**Decision tree.** A decision tree is a `flow` whose branch points are nodes with
`"kind": "decision"` and whose branch arrows carry the answers as edge labels.
Every arrow out of a decision must have a label, and the renderer refuses one
that does not, naming the decision it leaves. An unlabelled fork is unreadable:
the reader cannot tell which way their case goes. That holds for every line off
the box, not only the branches — a dotted notification hanging off a decision
raises the same question, and "either way" answers it.

**One box or two, where a named step is also the fork.** "Triage the sample",
where triaging *is* deciding urgent or routine, is one `decision` box, and its
label is the question the fork answers — "Is it urgent?" — not the name of the
step. Two boxes, a step then a decision, only where the source describes work
happening before the question is put: samples are booked in, and *then* someone
decides. Drawing two where the source describes one invents a handover; drawing
one where the source describes two hides the work. Where the words do not settle
it, take one reading and put the other in `assumptions` — "triage is drawn as a
single decision; the walkthrough equally supports a booking-in step before it".

**Who decides, who approves, who gets consulted.** If it is about approval
thresholds — anything over this amount, or this risk level, goes to that person —
it is a `flow` with decision points. If it is about standing authority, who
reports to whom, it is a `tree`. If it is about who has to be consulted and
nobody outranks anybody, it is a `network` or a `matrix`. Ask which question the
reader will arrive with.

**Org charts and entity structures.** A `tree` if the line runs one way and
everything hangs under a single parent — one manager, one owner. A `network` the
moment somebody has two bosses, a team is shared between two functions, a role is
matrixed across a dotted line, or two entities each hold a piece of the other. Do
not flatten a shared reporting line or a cross-holding to make a tree work. That
is the single most misleading thing this skill can produce.

Once the type is right, the lines still have to be. A solid arrow from A to B is
read as the relationship the diagram is about — and then, reports to, holds — and
only that relationship may be drawn that way. A status report, a notification, an
invoice or a dotted-line report is `"kind": "service"`; a phase and its sub-steps,
a team and its pods, a sub-trust or a series is `"kind": "structural"`. See [the
three kinds of line](spec-format.md#the-three-kinds-of-line).

And write down every place the words left you a choice. "Sign-off sits with the
brand team and the studio lead" does not say whether both must sign or either can.
"The assay is repeated if the control fails" does not say who decides it failed.
Whichever reading you draw goes in `assumptions` with the one you did not take
beside it. On an entity chart the same trap is which entity holds which, and there
it is the most consequential line on the page.

## The same content, in the shape that fits it

Three options held against two criteria is a comparison, so it is a matrix,
not a flow with arrows between the options. This block is rendered by
`--verify` on every run, so it is known to work:

```json
{
  "type": "matrix",
  "title": "Three ways to run it, against what the board asked about",
  "why_this_type": "Three options held against the same two criteria, so a matrix. There is no order between the options and nothing flows from one to the next.",
  "source": "Options paper circulated 14 June 2026",
  "simplified_away": ["Cost is stated as a band, because no figure was given"],
  "assumptions": [],
  "options_axis": "cols",
  "rows": [
    {"id": "cost", "label": "Cost to run"},
    {"id": "speed", "label": "Time to first output"}
  ],
  "cols": [
    {"id": "in", "label": "Keep in house"},
    {"id": "out", "label": "Outsource"},
    {"id": "mix", "label": "Hybrid"}
  ],
  "nodes": [
    {"id": "c1", "row": "cost", "col": "in", "label": "Highest"},
    {"id": "c2", "row": "cost", "col": "out", "label": "Lowest"},
    {"id": "c3", "row": "speed", "col": "in", "label": "Nine months"},
    {"id": "c4", "row": "speed", "col": "out", "label": "Six weeks"},
    {"id": "c5", "row": "speed", "col": "mix", "label": "Three months"}
  ]
}
```

The empty cell is the point. Nothing was said about the cost of the hybrid, so
that cell prints NOT STATED rather than a guess, and the key says in words that
NOT STATED does not mean no. It is still a cell, and it is still drawn: this grid
has six cells and five of them are filled, so "six cells" is right here and "five
cells" is refused.

Note the count in `why_this_type`. A number word attached to a counting noun —
"three options", "two criteria" — is checked against what the spec actually
draws, because that sentence prints in the HTML header where a reader will
compare it with the picture. A number attached to anything else is left alone.

The number is held against the count that its own noun names, not against every
count on the page. Writing "three criteria" here is refused, even though the
page does have three of something: three columns are not three criteria. Off a
matrix there are no rows, no columns and no cells at all, and a number attached
to one of those words is refused rather than matched against the boxes.

Which axis carries the options is the one thing about a matrix the renderer
cannot see: both axes are lists of headings, and only the words in them say
which is which. `"options_axis": "cols"` above says it, so "three options" is
held against the three columns and "two criteria" against the two rows, and the
key prints the orientation for the reader as well. Turn the grid the other way
round — criteria across the top, options down the side — write
`"options_axis": "rows"`, and the same sentence is checked the same way against
the other axis. Leave the field out, as a spec may, and the renderer checks what
it still knows: each number must be the length of one axis or the other, and the
options and the criteria cannot be the same axis. What it never does either way
is hold "options" or "criteria" against the cells or against the filled entries,
which is how "eight criteria" once came to be printed beside a grid with three.

Note also `"assumptions": []`. It is required, and here it is empty on purpose:
the options paper set out three options and two criteria and left nothing
ambiguous about which was which.

## When the honest answer is more than one diagram

A structure that will not fit one shape is usually two diagrams: the legal
structure and the decision structure, or the process and the calendar. Two clear
diagrams beat one that tries to be both. Say so, draw both, and give them titles
that show they are a pair.

## The complexity cap

The renderer refuses more than twelve elements. `--allow-crowded` on the command
line and `max_nodes` in the spec each get past that, and a diagram drawn past
twelve by either route carries a visible unreadability warning on its face.

A real SOP, an onboarding process or a study protocol routinely has more than
twelve steps, and hitting the cap on one of those is not a sign you did anything
wrong. It does mean the answer is a pair of diagrams rather than a smaller font:
the warning prints on the face of the picture, and the picture is the thing the
user is about to put in front of other people.

Twelve is not arbitrary. Past roughly that count a reader stops holding the whole
picture and starts reading the diagram as a list, at which point a list would have
been better. The right responses, in order of preference:

1. **Raise the level of abstraction.** Three steps that always happen together
   become one box, and what it contains goes in the note or in a second diagram.
2. **Split it.** One diagram of the whole shape at a coarse level, then one
   diagram of the part the reader cares about.
3. **Change the form.** Twenty items with no relationships between them is a
   table, not a diagram.

Only then consider `--allow-crowded`, and tell the user in plain words that the
result is past the point of being readable.

`--allow-crowded` itself stops at forty. Forty steps in a line is already an SVG
about twelve thousand pixels wide, which the HTML viewer shrinks far enough that
the unreadability warning is itself about a pixel high. That is a blank strip,
not an ugly diagram, so it is refused whatever flag is passed.
