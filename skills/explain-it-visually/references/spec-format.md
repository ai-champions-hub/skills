# The spec format

- [Top level](#top-level) — the only allowed keys, which are required, and what each one prints
- [Assumptions versus simplified away](#assumptions-versus-simplified-away) — the two lists, and why only one is a liability
- [Nodes](#nodes) — `label`, `note`, `inferred`, `group`, `kind`, `when`, `row`/`col`
- [Edges](#edges) — `from`, `to`, `label`, `kind`, `inferred`, `directed`
- [What the renderer refuses, and why](#what-the-renderer-refuses-and-why) — the full refusal table; find your stderr line here
- [When a refusal names a label that is too long](#when-a-refusal-names-a-label-that-is-too-long) — the three honest fixes, in order
- [A minimal timeline, complete and renderable](#a-minimal-timeline-complete-and-renderable) — copyable spec
- [Grouping](#grouping) — how groups draw on each type, and what happens when members separate
- [Editing later](#editing-later) — re-rendering from `name.spec.json`

The renderer takes one JSON file. It writes three files beside the output path
you give it: the SVG, an HTML viewer, and `name.spec.json`, which is the
editable source the user keeps.

Run `python3 scripts/render_diagram.py --example` to print a complete working
spec you can copy and change.

**Pass the `.spec.json` back in.** Once a diagram exists, the command is
`--spec ./name.spec.json --out ./name`. Input and durable source are then the
same file, so editing it and re-running the identical command changes the one
thing you edited. Rendering into a directory where a *different* `name.spec.json`
already sits is refused, because that would overwrite whatever the user changed
in it.

## Top level

Only these keys are allowed. Any other key is refused, because everything in
the spec is copied verbatim into the HTML the user is told to forward and into
the `.spec.json`, where nothing on the picture reveals it.

| Field | Required | Meaning |
|---|---|---|
| `type` | yes | `flow`, `tree`, `timeline`, `matrix` or `network` |
| `title` | yes | Appears at the top of the diagram itself |
| `why_this_type` | yes | One sentence on why this shape fits this content. Appears in the HTML viewer and is what you say to the user. A number word from two to twelve is checked **only when it is attached to a counting noun** — box, node, element, step, line, arrow, relationship, row, column, cell, item, entry, event, option, criterion, party, with at most one adjective between, so "six dated events" is checked and "the two siblings own it between them" is not. A checked number must equal the count **that noun names**, not merely some count on the page: see the table below. "One" is exempt, which is why "with one decision point" renders |
| `source` | yes | Who stated this content and when. Appears in the footer of the diagram. Where there was no dated event — a chat, an SOP, an email thread — say so instead of supplying a date nobody gave: "As described by the user in conversation, no date stated", "From the sample-handling SOP, version 3" |
| `simplified_away` | yes | List of at least one non-empty string, each naming something left out. Printed on the face of the diagram |
| `assumptions` | yes | List of strings, each naming a point where the source allowed more than one reading and you chose one. May be `[]`, but the key must be present. Printed on the face of the diagram, first, in the warning ink |
| `subtitle` | no | One line under the title |
| `direction` | no | `LR` (left to right) or `TB` (top to bottom). Read by a `flow` and a `tree` only; ignored by the other three. Default `LR` for a flow, `TB` for a tree. It decides the shape of the canvas and nothing else: the same seven-step flow is a wide strip as `LR` and a tall column as `TB`. `LR` suits a banner across a slide and a chain of four or five boxes; `TB` suits a page or a handout, and anything longer. The renderer prints the canvas size it produced and names the flip, so render once and change it if the shape is wrong for where the picture is going |
| `directed` | no | Boolean. Default `true` except for a network, where it is `false`. Sets whether arrows have heads |
| `node_width` | no | Box width in px, between 90 and 600. Raise it for long labels |
| `max_nodes` | no | Raises the node cap from 12, up to 40, so a crowded diagram renders without `--allow-crowded`. It does not suppress the unreadability warning: anything past twelve still carries it on the face of the diagram |
| `nodes` | yes | See below |
| `edges` | for flow, tree, network | Forbidden on a timeline and a matrix |
| `rows`, `cols` | matrix only | Lists of `{"id": ..., "label": ...}`, nothing else. Either axis may carry the options being compared; the other then carries the criteria |
| `options_axis` | matrix only, optional | `"rows"` or `"cols"`: which axis the options being compared run along. Given, it prints in the key so the reader knows too, and the number check below holds "options" against that axis and "criteria" against the other. Left out, nothing on the page says which axis is which, and the check holds each against the two axes as a pair |

### What each counting noun is a count of

The noun is the claim. "Eight cells" and "eight criteria" are two different
sentences about the same matrix and only one of them can be true, so a noun is
held against the count it names and no other. Two rows below name something a
matrix genuinely shows more than one way, and there any of those counts carries
the number — but never one that merely happens to agree.

| Noun in `why_this_type` | Checked against |
|---|---|
| box, cell | The boxes drawn. On a matrix that is every square of the grid, rows × columns, counting the squares that print NOT STATED — they are drawn and a reader counts them. `cell` is refused off a matrix |
| node, element, entry | The entries in `nodes`. On a matrix those are the squares the source actually filled in, which is the number the footer prints and is smaller than the grid wherever the source said nothing. These are the words the artifact uses for its own parts, so they count parts and nothing else |
| step, stage, item, event, party | The boxes drawn. On a matrix these name no role, so they read every way the grid honestly reads — a square the source filled in, a heading down the side, or a heading across the top — and any of those three counts carries the number. "Three items compared" beside three columns is true of the page, and so is "four stages" beside the four stages the options are held against. Not the cells: a square printing NOT STATED is not an item anybody stated |
| line, arrow, relationship | The edges drawn. A timeline and a matrix have none, so a number on one of these words is refused there |
| option | The options axis of a matrix: the one `options_axis` names, or either axis where the spec does not say. The boxes on every other type |
| criterion | The other axis of a matrix. Refused off a matrix, which holds nothing against anything |
| row | The `rows` list, whichever role it carries. Refused off a matrix |
| column | The `cols` list, whichever role it carries. Refused off a matrix |

The two roles are never the same axis, so a caption claiming three options and
three criteria over a grid of three by two is refused whichever way round the
grid is read, and the message says so rather than naming one number as wrong.

A number attached to any other word — "the two siblings own it between them" —
is a sentence about the world, and is left alone.

## Assumptions versus simplified away

Two lists, and they are not the same list. Only one of them is a liability.

| | What goes in it | Why it is on the diagram |
|---|---|---|
| `simplified_away` | Things you left off the picture | So a reader knows the picture is a summary and what the summary dropped |
| `assumptions` | Readings the source allowed more than one of, where you took one | So a reader knows a choice was made, because the picture cannot show it |

An omission is visible as an absence. An assumption is invisible: the diagram
draws the reading you took and nothing at all about the reading you did not, and
by the time it reaches a third party it looks like a fact. "Legal review is drawn
after brand sign-off; the walkthrough is equally consistent with the two running
side by side" is an assumption. "How long each step takes was not stated, so no
box carries a duration" is a simplification.

The renderer refuses a spec with no `assumptions` key, so that `[]` is a
sentence you typed rather than a question nobody asked. When it is `[]` the
diagram prints, in words, that no such point was recorded — which is a claim
attributable to you, and a reader can weigh it.

What the renderer will never do is check any of this. It has not seen your
source. It prints what you marked, counts stated and inferred separately, and
nowhere claims that anything on the page is true. A key that certifies its own
completeness invites the reader to stop checking, which is worse than no key at
all when the certificate is wrong.

## Nodes

Only these keys are allowed, for the same reason.

| Field | Applies to | Meaning |
|---|---|---|
| `id` | all | Unique, referenced by edges. Never shown to the reader: the HTML lists inferred lines by node `label`, because Step 5 asks you to walk that list back to the person who described the structure |
| `label` | all | The words in the box. Must be a string. Keep it to a handful of words |
| `note` | all | A smaller second line. Use for the detail that would otherwise bloat the label |
| `inferred` | all | Boolean. `true` means the source did not state this. Drawn in the long dash and tagged INFERRED |
| `group` | flow, tree, timeline, network | Members are drawn inside a labelled container, a period band, or an arc |
| `kind` | flow, tree, timeline, network | `step` (default), `decision` (cut corners), `terminal` (pill, for a start or an end). Refused on a matrix, which draws none of the three |
| `when` | timeline only, required | The date or period, exactly as the user stated it. Never parsed, never reformatted, never sorted |
| `row`, `col` | matrix only, required | Which cell this is |

## Edges

Only `from`, `to`, `label`, `kind`, `inferred`, `directed`.

| Field | Meaning |
|---|---|
| `from`, `to` | Node ids. Both must exist or the render fails |
| `label` | Words on the line. Required on every line leaving a `decision` box, whatever its kind: the renderer refuses an unlabelled one and names the decision. Write the answer that sends a case down it — "yes", "over the limit" — or "either way" for a line that runs whichever way the decision goes |
| `kind` | `direct` (default), `service` or `structural`. See below |
| `inferred` | `true` draws the line in the long dash and appends "(INFERRED)" to its label — or makes that the whole label, if the line had none |
| `directed` | Overrides the spec-level default for this one line. Refused on a `structural` edge, which never carries a head |

### The three kinds of line

Kind and confidence are separate. `kind` sets the stroke and the terminator;
`inferred` overrides the stroke to the long dash whatever the kind, because that
one pattern has to mean one thing everywhere on every diagram this skill makes.

| `kind` | Drawn | Read as |
|---|---|---|
| `direct` | Solid, filled arrowhead | The relationship this diagram is about. On a flow or a timeline the box at the tail comes before the box at the head; on a tree it sits above it; on a network it is whatever the title and the labels say, in the direction of the head. The key prints the reading that belongs to the type it is drawn on. On an org or entity chart, that reading is that the tail sits above, or holds an interest in, the head |
| `service` | Dotted, hollow chevron | A status report, a notification, a copy-in, a fee, an invoice, an obligation. Carries no authority and is not a step |
| `structural` | Solid, hollow diamond at the tail, no head | A division within one thing — a phase and its sub-steps, a team and its pods, a trust and its sub-trusts: the box at the head is part of the box at the tail, or was carved out of it |

This exists because of one failure: identical arrows out of one box that meant
different things. A weekly status report, a sub-step inside a phase and the
actual next step all drawn solid tell the reader that everything hanging off that
box follows from it, and somebody downstream acts on that. The same failure has a
sharper edge on an entity chart, where an attorney reads a solid arrow from A to B
as A holding an interest in B, and a lender's counsel reading it that way
identifies an owner nobody meant to create.

The key draws a sample of each kind that appears, beside the sentence explaining
it, rather than describing the strokes in prose. A reader matching prose to a
line on the picture gets it wrong.

On a `tree`, only `direct` lines count as hierarchy. A `service` or `structural`
line does not give a box a second parent and does not make the tree refuse - and
it does not set a box's row either. On a tree, position *is* the hierarchy: a box
drawn above another reads as sitting above it in the structure, whatever the
stroke between them says. So a box attached on the picture only by a service line
is placed level with what it reports to, not above it. Anything else would let the
layout assert the authority the stroke was carefully drawn not to assert.

`inferred` composes with `kind`; it does not replace it. An unconfirmed service
line is drawn as a long dash followed by a dot - still dotted, so it is still
legible as a service, and still long-dashed, so it is still legible as
unconfirmed. Confidence never erases kind, because a status report misread as a
step, or a fee misread as a holding, is the error the kinds exist to prevent, and
an unconfirmed one is exactly the line somebody is most likely to squint at.

## What the renderer refuses, and why

Every one of these exits non-zero with a one-line reason on stderr. None of
them is a suggestion to work around.

| Refusal | What it is protecting |
|---|---|
| A label, note, date, heading, title or edge label too long for its slot | It would be cut mid-clause and still look complete. Nothing is silently shortened |
| A key the renderer does not draw, at any level | It would travel unseen inside the file the footer tells the user to forward |
| A label, note, `when`, `group` or `simplified_away` entry that is not a string | A dict prints as `{'x': 1}` in a box on a board pack |
| A number word in `why_this_type` that does not match the count its noun names, or that names a count this type does not draw | The artifact would carry a false claim about itself, and a right number on the wrong noun reads as a checked one |
| An `options_axis` that is not `"rows"` or `"cols"` | The key prints the orientation on the face of the diagram, and it may not print one nobody stated |
| `node_width` or `max_nodes` outside its range | A negative width makes the box vanish while the script reports success; a huge one makes an SVG nothing will rasterise |
| An edge naming a node that does not exist | A line to nowhere means the structure was half-invented |
| A tree containing a loop | A hierarchy cannot loop; the type is wrong |
| A node with two parents in a tree | It is not a tree; use `flow` or `network` |
| A tree in more than one piece, with no line of any kind between them | Under one title two hierarchies read as one. A missing line looks exactly like no line, so nothing on the page tells the reader |
| A line leaving a `decision` box with no `label` | The reader cannot tell which way their own case goes, which is the only reason they are looking at it |
| More than twelve nodes | Past the point where a diagram communicates |
| More than forty nodes, `--allow-crowded` or not | Past that it is a blank strip, not a crowded diagram |
| No nodes at all | Nothing was stated |
| Missing `why_this_type` | The type was chosen without a reason |
| Missing `simplified_away` | Nobody thought about what was left out |
| Missing `assumptions` | A reading was chosen between alternatives and nothing on the artifact says so |
| An `edge.kind` the renderer does not draw | Only `direct`, `service` and `structural` have a defined meaning and a defined stroke |
| A `structural` edge asking for `directed: true` | A filled head from A to B says A leads to B, and on an org or entity chart that A sits above or holds B, which is what `structural` exists to avoid |
| A label with nowhere to sit clear of every box and every other label | It would be printed through a box, and a reader would attach it to the wrong line |
| Missing `source` | The diagram is not traceable to anything |
| Edges on a timeline or a matrix | Those forms carry structure by position, not by arrows |
| A timeline entry with no `when` | A timeline without times is a flow |
| A timeline group split across the sequence | A period cannot happen twice |
| A duplicate node id | Two things are silently the same thing |
| A `name.spec.json` that differs from the spec passed in | Re-rendering would discard the user's edit |
| A `name.spec.json` beside the output that will not parse | The same reason. A file of that name that is not readable JSON is most likely an edit of it that broke, so it is not overwritten either; point `--spec` at it to be told which character to change |
| A spec file that is not valid JSON | Nothing can be drawn from it. The message gives the line, the column and the text of that line, and where a single repair makes the file load it names that repair — a comma after the last entry in a list or an object, or a curly quote where JSON needs a straight `"`. Both come from hand-editing, which is why `--example` is the thing to start from |

### What the renderer warns about on the face of the diagram instead

One geometry problem is not a refusal. A line that has to run past a box it
does not connect is drawn, and the diagram carries a line in its key reading
READ THE ARROWS, NOT THE PATH, naming the two boxes the line joins and the box
it passes, all three by their labels. It is a warning rather than a refusal
because the commonest shape that produces it is the skip edge out of a
decision - "over the limit? no" running straight to the last step, past the box
the "yes" branch goes through - and that is the shape an approval process most
often needs. Refusing it would refuse the shape, and the usual remedy for a
crowded page, shorten the labels, does not apply to it. Read the arrowheads at
Step 4.5; if the path is genuinely hard to follow, raise `node_width` so the
line has room to bow clear of the box, or split the diagram.

## When a refusal names a label that is too long

The message says how many characters will fit. Three honest answers, in order:

1. Shorten the label. A box says the thing; the sentence goes in `note`.
2. Move the detail into `note`, which has its own three lines.
3. Raise `node_width`, up to 600.

Padding it out with `node_width: 600` to avoid rewriting a sentence produces a
diagram of paragraphs. That is a document, not a picture.

A different message — "cannot be put anywhere on this page without printing over
a box or over another label" — is not about one label being too long for a slot.
It means the page has more on it than the space allows, after the renderer has
already tried the label at seven positions along its line and at four offsets
from it. Shortening that one label is usually not the fix, and on an inferred
line it cannot be: the renderer appends the tag itself, so no user text is short
enough. Take detail out of several labels, raise `node_width` so the boxes stand
further apart, or split the diagram.

## A minimal timeline, complete and renderable

```json
{
  "type": "timeline",
  "title": "What happened when, on the pilot",
  "why_this_type": "Three events each carrying a stated date, so a timeline.",
  "source": "Project recap circulated 20 May 2026",
  "simplified_away": ["Two workstreams ran in parallel and are drawn as one row"],
  "assumptions": ["No year was given; the three dates are read as one calendar year"],
  "nodes": [
    {"id": "kick", "label": "Kick-off with the team", "when": "12 January"},
    {"id": "test", "label": "First round of testing", "when": "26 January",
     "note": "Ten users, one week"},
    {"id": "live", "label": "Pilot goes live", "when": "2 April", "kind": "terminal"}
  ]
}
```

`--verify` renders this block out of this file on every run. If it stops
rendering, the file is wrong, not the renderer.

## Grouping

Groups are drawn as containers on a flow and a tree, as period bands on a
timeline, and as arcs outside the circle on a network. Groups work when their
members end up next to each other. If the layout separates them, the renderer
does not draw a misleading container: it lists the membership in the key and
says why. That line appears on the diagram, so nobody is misled either way.

A matrix takes no groups. Its rows and its columns are the grouping.

## Editing later

The `.spec.json` file beside the diagram is the source. Change a label, add a
box, flip `inferred` to `false` once something has been confirmed, then re-run
the identical command with `--spec` pointed at that same file. The layout is
deterministic, so the same spec always produces the same picture and nothing
else moves.
