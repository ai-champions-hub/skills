---
name: explain-it-visually
description: "Use this skill when a structure has to be explained as a picture: a process or workflow, a flowchart, an org chart, a user flow, a decision tree, an approval or escalation path, a project or study timeline, a swimlane-style handoff, or a map of who gets consulted on what, for people who were not in the room. Triggers on draw this, map this, diagram this, chart this out, visualize this, flowchart, process map, mind map or make a picture of this, even when no diagram type is named. Works from a walkthrough, a transcript, an SOP or a brief. The deliverable is a rendered SVG for a slide, a self-contained HTML viewer and an editable spec, with every box traced to something the user said, anything inferred marked INFERRED, and every point where the source allowed two readings recorded on the face of the diagram. Do NOT use for numbers rather than structure: dashboard-this owns data charts and dashboards, make-me-a-tool owns calculators, build-me-a-model owns spreadsheets."
license: MIT
compatibility: "Python 3.11+ with the standard library. The SVG, the HTML, the editable spec and the refusals need nothing else. `--png` needs cairosvg, which is often not installed; if it is missing the command writes nothing, so render without `--png` first and add it after. `--verify` uses lxml and Pillow where present and reads the system fonts; it passes without cairosvg, skipping only the raster pass. No network at build or view time. Writes only to the output path it is given."
metadata:
  summary: "A process, org chart or decision tree as a diagram you can edit."
  runtime: code
---

# Explain It Visually

A diagram is believed instantly and questioned rarely. That is what makes it
useful and what makes a wrong one expensive. Two things go wrong: the shape is
wrong, so the picture asserts something nobody said, or a box gets added because
it made the layout tidier. The steps below exist in this order to prevent both —
the type is chosen from the structure before a single box is written.

## What this skill cannot do, before you start

- **It cannot check the diagram against the source.** The renderer has never
  seen the transcript, the memo or the conversation. It knows only what you
  marked in the spec. So nothing it prints says anything was *true* — the key
  says what was *marked*, and the footer counts stated and inferred separately.
  The only check on whether the picture matches what the person said is Step 5,
  reading it back to them.
- **It cannot tell you the arrow is drawn the right way round.** Where a brief
  admits two readings — legal reviews the draft before brand sign-off, or
  alongside it — the renderer will draw whichever you give it and will not know
  a choice was made. That is what the required `assumptions` list is for: naming
  the choice so it prints on the face of the diagram instead of disappearing
  into it.
- **It cannot draw numbers.** Percentages, amounts and dates are labels, not
  values; nothing is computed, summed or checked. A diagram is not the place to
  introduce a figure; a chart or a table is.
- **It refuses more than it bends.** A label that does not fit, a box with two
  parents in a tree, a line label with nowhere clear to sit — each of these
  stops the render rather than producing a slightly worse picture. Every
  refusal names the thing to change.

> All script and file paths below are relative to this skill's own directory.
> Resolve them against the skill directory: work out its absolute path once and
> use absolute paths for the script and for `--out`, so the output files land
> where the user expects rather than inside the skill folder. Code execution and
> file creation must be switched on (Settings, then Capabilities). If they are
> off, say so in one line and then do the same work in the chat: pick the type
> and say why, write the inventory out with every inferred element tagged
> INFERRED in words, state `assumptions` and `simplified_away` in full, and draw
> it as a mermaid block the user can paste elsewhere. Every rule below still
> applies; what the user loses is the rendered SVG, the drawn key and the source
> footer, and they should be told that plainly. Nothing here is professional
> advice of any kind.

## What you produce

Three files from one command, and a fourth if you ask to see the picture.

| File | What it is |
|---|---|
| `name.svg` | The diagram. Drops into a slide or a document with no loss of quality, and travels as an email attachment. Renders in light and in dark, and prints light on white. Carries its own title, key, assumption line, simplification note and source line, so it is defensible on its own |
| `name.html` | One self-contained page that displays the diagram at its authored size, states why this type was chosen, lists what was assumed, what was simplified away and what is inferred, has a light and dark switch, prints cleanly from either theme, and carries the editable source inside it |
| `name.spec.json` | The editable source, and the file you pass back in with `--spec`. Edit it and re-run the identical command |
| `name.png` | Only with `--png`. The picture as an image, so you can open it and look at it in a session with no browser. Step 4.5 |

The SVG and the HTML work offline, hold no data beyond what is in the spec, use
no browser storage, and can be forwarded as attachments.

## Requirements for every diagram

**Never draw a relationship the user did not state as though they stated it** —
mark it `"inferred": true`, which draws it in the long dash and puts the literal
tag INFERRED on the line, or leave it out and put a line in `simplified_away`
saying so. Not because the structure implies it, not because the picture looks
incomplete without it. If the structure will not hold together without a
relationship you cannot source, that is the question to put to the user before
drawing anything.

**`assumptions` names every point where the source allowed two readings and you
picked one.** It is required and it is not the same list as `simplified_away`:

| List | What goes in it |
|---|---|
| `simplified_away` | Things you left off the picture. Turnaround times nobody stated, the sub-steps inside a box nobody walked through |
| `assumptions` | Readings you chose between and could have chosen differently. "Legal review is drawn after brand sign-off; the walkthrough equally supports it running alongside" |

Only one of those is a liability. An assumption is invisible in the drawing —
the picture shows the reading you took and nothing about the one you did not —
so it prints on the face of the diagram, in the key, before anything else. The
commonest ones are the direction of an arrow, whether two steps run in sequence
or in parallel, and who decides versus who is only consulted — and they are the
first things a reader will query. If there genuinely was no such point, write
`"assumptions": []` and mean it; the diagram then says in words that none was
recorded.

- **Every box, line and figure traces to a sentence someone said.** `source`
  records who said it and when, and prints in the footer, so a reader six months
  later can tell what the picture was built from. Where there was no dated
  event — the content came out of a chat, an SOP, an email thread — write that
  rather than inventing one: "As described by the user in conversation, no date
  stated", or "From the sample-handling SOP, version 3". Supplying a date nobody
  gave is the fabrication the rest of this skill exists to stop, and the footer
  is where it looks most official. A diagram is not a place to introduce a
  number.
- **A line that is not the relationship the diagram is about is not drawn like
  one.** Most diagrams need only the default: `direct` (solid, filled head — and
  then, reports to, feeds into; whatever this diagram is about). Reach for
  `service` (dotted, hollow head — a status report, a notification, an invoice,
  a copy-in: carries no authority and is not a step) when a line would otherwise
  read as sequence or authority nobody claimed, and for `structural` (hollow
  diamond at the tail, never a head) when one thing is divided into its parts —
  a phase and its sub-steps, a team and its pods, a trust and its sub-trusts.
  Those three names are the whole set (`VALID_EDGE_KINDS` in
  `scripts/render_diagram.py`); the renderer refuses any other. A solid head
  from A to B says A leads to B, and on an org or entity chart that A sits above
  or holds B, so a status email or a sub-part drawn that way says something
  nobody meant. The key draws a sample of each kind used, next to what
  it means. Marking a line `inferred` adds the long dash to its kind rather than
  overwriting it — an unconfirmed report line is dash-then-dot, and is still a
  report line. On a `tree`, a box attached only by a `service` line is drawn
  level with what it reports to, never above it, because on a tree the row is
  the claim.
- **`simplified_away` names what came out.** At least one line. Anything dropped
  to keep the diagram readable goes here and prints on the face of the diagram.
  If nothing was genuinely left out, write that in those words.
- **The spec holds only what the diagram draws.** The whole spec is copied into
  the HTML the footer tells the user to forward, so draft labels, working notes
  and account numbers travel there unseen. The renderer refuses unknown fields
  for this reason.
- **The meaning survives in grey.** Inferred content is long-dashed and tagged
  INFERRED in words, a decision is a cut-corner box, a start or an end is a
  pill, each kind of line has its own stroke and its own terminator. A reader
  printing in greyscale or reading colour-blind loses nothing.
- **Every arrow leaving a decision box carries its answer.** Which way the
  reader's own case goes is the only reason they are looking at it, so the
  renderer refuses an unlabelled one and names the decision it leaves.
- **A timeline entry carries the date the user stated, in their words.** Content
  with no stated dates is a `flow`, not a timeline with dates supplied for it.
- **A tree has one top the user can name, and nothing on the page stands clear
  of it.** Two parents on one box is not a tree; the renderer refuses and names
  the box, and the shape is a `flow` or a `network`. Two hierarchies with no line
  of any kind between them are not one tree either: the renderer refuses that too
  and names the box heading each extra piece, because on the page a missing line
  looks exactly like no line. A box joined only by a service line is not standing
  clear and is not refused — it reports in, and the layout draws it level with
  what it reports to. Tidiness is not evidence of hierarchy.
- **The number words in `why_this_type` equal what was drawn.** A number word
  attached to a counting noun — "three options", "six dated events" — is checked
  against the count that noun names, not against whatever else on the page
  happens to agree: "eight criteria" is held against an axis of the matrix, so
  eight cells will not carry it. A matrix drawn either way round renders. Which
  of its two axes carries the options is the one thing it does not tell the
  renderer, so `"options_axis"` says it and each number is then held against the
  axis its noun names; leave the field out and each is held against the two axes
  as a pair, where the options and the criteria still cannot be the same axis.
  That sentence prints in the HTML header beside the picture and a reader counts
  them. A number attached to anything else, "the two siblings own it between
  them", is left alone.
- **`name.spec.json` is the input to every re-render.** Rendering from a stale
  copy elsewhere throws away the user's edit, and the renderer refuses rather
  than overwrite it.
- **A diagram past the readable cap is called unreadable in plain words.**
  `--allow-crowded` is for the one case where the user has been told and still
  wants it, and it stops at forty because past that the file is a blank strip.

## Step 1. Pick the type from the structure, and say why

This is the decision that matters. The table below settles most content in a few
seconds; take it in order and stop at the first row that fits. Open
`references/choosing-the-type.md` when two types both look right, when the
content is relationships between people or teams, or when the renderer refuses
the shape you picked:

| The content is | Type |
|---|---|
| Steps in an order, ordered by what has to finish first | `flow` |
| One thing at the top, everything under exactly one parent | `tree` |
| Items each carrying a date or a stated period | `timeline` |
| Options held against the same criteria | `matrix` |
| Things connected to each other with no top | `network` |

Those five names are `VALID_TYPES` in `scripts/render_diagram.py`; the renderer
refuses any other.

A decision tree is a `flow` with `"kind": "decision"` boxes and an answer on every
arrow leaving them. A step that is also the fork — "triage the sample", where
triaging *is* deciding urgent or routine — is one `decision` box, labelled with
the question it answers. Split it into a step box and a decision box only where
the source describes work happening before the question is put. Where the source
does not settle it, take one reading and put the other in `assumptions`.

Then write one sentence saying why that type fits, and put it in the spec as
`why_this_type`. The renderer refuses to draw anything without it, and refuses a
sentence whose number words disagree with what it drew, because that sentence
prints in the HTML header beside the picture. If you cannot write that sentence
you do not understand the content well enough to draw it, and the next move is a
question to the user, not a diagram.

**The most damaging failure is drawing relationships as a hierarchy.** A tree
says one thing is above another. If the user cannot tell you what is at the top,
there is no top, and it is a network.

## Step 2. Take an inventory before drawing anything

List every box and every line, and beside each one the words the user used. Three
outcomes and no fourth:

- **Stated.** It goes in solid.
- **Not stated but needed to make the picture make sense.** It goes in with
  `"inferred": true`, which draws it long-dashed and puts the tag INFERRED on
  it, and lists it in the HTML for confirmation.
- **Not stated and not needed.** It stays out, and a line goes in
  `simplified_away` saying so.

Then go back over the inventory once more with a different question: **where did
the source allow more than one reading, and which one did I take?** Every one of
those is a line in `assumptions`. This is the pass people skip, because a choice
made quickly does not feel like a choice by the time the spec is written. Look
hardest at what has to finish before what, at who decides versus who is only
consulted, at whether two things run in sequence or side by side, and at the
direction of every arrow.

If the inventory has more than twelve boxes (`DEFAULT_MAX_NODES` in
`scripts/render_diagram.py` — grep the skill before changing it), stop. Past that a
diagram stops communicating. Raise the level of abstraction, or split it in
two, and say which you did. The renderer enforces this and will not draw a
hairball quietly.

## Step 3. Write the spec

Full field list and every refusal is in `references/spec-format.md`. Print a
complete working example with `--example` and edit that, rather than typing a
spec from nothing: the commonest failure at this step is not a wrong field but a
comma after the last entry in a list, or a curly quote carried in from a
document. Both stop the render, and the message names the character to change.
Only the fields listed there are allowed; an unknown key is refused rather than
carried into the file the user forwards. Keep box labels to a handful of words
and put the sentence in `note`: a label that will not fit is a refusal, not a
trim.

```json
{
  "type": "flow",
  "direction": "LR",
  "title": "How a new request gets picked up",
  "why_this_type": "A fixed sequence with one decision point, so a flow.",
  "source": "Walkthrough with the team lead, 6 August 2026",
  "simplified_away": ["How long each step usually takes is not shown"],
  "assumptions": [
    "The threshold was described as 'anything big'; it is drawn as a single standing limit"
  ],
  "nodes": [
    {"id": "notice", "label": "Request comes in", "kind": "terminal",
     "note": "Through the intake form", "group": "Intake"},
    {"id": "size", "label": "Is it over the standing limit?", "kind": "decision"},
    {"id": "pay", "label": "Work is scheduled", "kind": "terminal"},
    {"id": "admin", "label": "Requester"}
  ],
  "edges": [
    {"from": "notice", "to": "size"},
    {"from": "size", "to": "pay", "label": "no"},
    {"from": "pay", "to": "admin", "label": "confirmation sent", "kind": "service"}
  ]
}
```

`simplified_away` and `assumptions` are both required. `simplified_away` needs
at least one line; if nothing was genuinely left out, write that in those words.
`assumptions` may be `[]`, but write it deliberately, because the diagram then
states on its face that no choice was recorded.

`direction` is `"LR"` or `"TB"`, and only a `flow` and a `tree` read it. It is
optional, and it is the one field whose effect you cannot picture from the spec:
the same seven-step flow comes out a wide strip as `"LR"` and a tall column as
`"TB"`. `"LR"` suits a banner across a slide and a chain of four or five boxes;
`"TB"` suits a page, a handout, or anything longer than that. A `tree` defaults
to `"TB"` and everything else to `"LR"`. Step 4 prints the canvas size it
produced and names the flip, so choose one, read that line, and change it if the
shape is wrong for where the picture is going.

## Step 4. Render it

Work out the absolute path of this skill's directory once, and use absolute
paths for both the script and `--out` — `--out` decides where the user's three
files land, and a relative one drops them wherever the shell happens to be.
Write the spec to the output name you want, then render it in place, so the file
you pass in and the file the user edits are the same file:

```bash
python3 /abs/path/to/skill/scripts/render_diagram.py \
  --spec /abs/path/to/output/approval-flow.spec.json \
  --out  /abs/path/to/output/approval-flow
```

That command needs nothing but the standard library, and it is the one to run
first. `--png` is a second run of the identical command with the flag added: it
needs cairosvg, and if cairosvg is missing it stops before writing anything at
all, which is why it is not in the line above.

| command | what it does |
|---|---|
| `render_diagram.py --example` | prints a complete worked spec to copy from |
| `render_diagram.py --spec NAME.spec.json --out NAME` | writes `NAME.svg`, `NAME.html` and `NAME.spec.json` |
| `... --png` | also writes `NAME.png`, so you can open the picture and look at it. Needs cairosvg, installed into the same interpreter you run the script with — `python3 -m pip install cairosvg`, using that `python3`, not a bare `pip`. If it is missing the command writes nothing at all, so run the plain command first. Step 4.5 |
| `... --allow-crowded` | draws past the readable limit and stamps a visible unreadability warning on the diagram. Still refuses past forty elements |
| `render_diagram.py --verify` | self-test, below |

`--verify` renders a fixture of every diagram type, parses the SVG back, and
asserts: every node, line, label, note and date is present in full; no text
overflows its box **when re-measured against the DejaVu and CJK font files
installed on this machine**, not against the script's own estimate; nothing is
cropped at the canvas edge; no two boxes collide; any line crossing a box it
does not connect carries the READ THE ARROWS warning on the face of the
diagram; no label prints over a box or over another label; inferred content is
long-dashed and carries the literal tag INFERRED; each kind of line is
painted in its own stroke and has a sample drawn in the key; every colour pair
clears WCAG AA; the printed tally counts stated and inferred apart and is
arithmetically true; no wording claims anything the renderer cannot check; the
print stylesheet outranks the dark-mode rules; and nothing references anything
external or touches browser storage. It then exercises the geometry audit
directly on three collisions built to break it, refuses forty-eight bad specs,
draws nine correct ones it must not refuse, re-renders the worked spec in
SKILL.md and in each of the three files under `references/`, and fails if any of
those four blocks has gone missing or if a file gains a second — the count per
file is pinned inside `--verify`. It also checks those two counts against this
paragraph, so the numbers here cannot drift away from the run.

Every failure exits non-zero with one line on stderr. **Read that line and act on
it.** If it says a box has two parents, the type is wrong, not the spec. If it
says the spec draws two separate structures, they are two diagrams, or a line
between them is missing from the inventory. If it says an arrow leaving a
decision has nothing written on it, go back to the source for the answer that
sends a case down that branch; do not invent one, and do not demote the box out
of `decision` to silence the message unless it never was one. If it
says a label will not fit, shorten the label; do not pad `node_width`. If it says
a label has nowhere clear to sit, there is more on the page than the space
allows — shorten the labels or split the diagram; do not widen boxes until the
message goes away. If it says the diagram is past the readable limit, the
answer is two diagrams. Do not reach for `--allow-crowded` to make a message go
away.

## Step 4.5. Look at it

Once the three files exist, re-run the identical command with `--png` added and
open the PNG. The renderer now refuses a page where anything is printed over
anything else, but it checks geometry, not sense: it cannot see that an arrow
points the wrong way, that a box is stranded with nothing attached to it, or that
the picture is simply hard to follow. Those are
visible in a second and invisible in a log. Do not skip this because the command
exited zero.

Three things to check, in this order:

1. **Every arrowhead.** Does each one point the way the relationship runs? The
   request goes one way and the sign-off comes back the other, and the two are
   easy to swap.
2. **Every box with no line on it, or only lines in.** A box that nothing leads
   to and that leads nowhere is usually a sign that something was misunderstood.
3. **The key against the picture.** Each sample line in the key should be
   findable on the diagram.

If cairosvg is not installed, `--png` says so and stops without writing
anything. Install it with the interpreter that runs the script — if you invoke
the script as `python3 …/render_diagram.py`, then `python3 -m pip install
cairosvg`. A bare `pip install cairosvg` frequently belongs to a different
Python, reports success, and leaves the next `--png` run printing the same
message; the refusal names the exact command for the interpreter it is running
in, so copy that line. If it still cannot be installed — no compiler, no
libcairo, a locked-down machine — the three files from the plain run are still
there: open the HTML in a browser, or send it to the user and ask them what they
see, naming the three things above so they know what to look for. Do not skip
the check because the picture is harder to get at.

## Step 5. Hand it over

Read the diagram back to the person who described the content, box by box and
line by line. Every element that produces a hesitation is either something they
did not say or something in the wrong shape. Then tell them, in this order: where
the files are, why this diagram type and not another, **every line in
`assumptions` and what the alternative reading was**, what is tagged INFERRED and
needs confirming, what was left out, that the SVG can be dropped straight into a
slide or a document, and that pasting the `.spec.json` back to you with what they
want changed rebuilds the diagram.

The assumptions come before the inferred elements on purpose. An inferred line
is marked on the picture and a reader can see it; an assumption is a reading that
looks exactly like a fact once it has been drawn.

## Files

- [Choosing the type (the test, the flow-versus-timeline and tree-versus-network
  distinctions, decision trees and how coarse a decision box should be, what to
  do when one diagram will not hold it)](references/choosing-the-type.md).
  Read when the Step 1 table does not settle it, when a step is also the fork,
  or when a refusal says the shape is wrong. The type is the decision the whole
  diagram rests on.
- [The spec format (every field, every refusal, the two kinds of list, the three
  kinds of line)](references/spec-format.md). `--example` prints a complete spec
  to copy, which is enough for a simple flow; read this for the refusal table
  when a message names a field you did not expect, and for what each optional
  field — `direction`, `directed`, `node_width`, `max_nodes` — actually changes.
- [Worked example (five people drawn right as a network, then drawn four ways
  wrong, including the report line that reads as
  authority)](references/worked-example.md). Read when the content is
  relationships between people or teams and a tree looks tempting.
- `scripts/render_diagram.py` — run it. Do not read it, and do not hand-write SVG
  instead.
