# One piece of content, drawn right and drawn wrong

- [What the user said](#what-the-user-said) — six sentences, five people, no top
- [Drawn right: a network](#drawn-right-a-network) — the complete renderable spec
- [Wrong, version one: drawn as a tree](#wrong-version-one-drawn-as-a-tree) — the tidier shape that asserts a hierarchy nobody stated
- [Wrong, version two: filling in the gaps](#wrong-version-two-filling-in-the-gaps) — the two honest responses to an unstated relationship
- [Wrong, version two and a half: the report line that reads as authority](#wrong-version-two-and-a-half-the-report-line-that-reads-as-authority) — the line kinds, and why a solid head is a claim
- [Wrong, version three: everything on one page](#wrong-version-three-everything-on-one-page) — fifteen boxes, and the split that fixes it

## What the user said

> "There are four of us who get pulled in on anything big. I talk to our designer
> and our data analyst. My co-lead talks to the analyst too, and she is the one
> who deals with the outside agency. The designer and the analyst talk to each
> other constantly. Nobody is in charge of the others. My co-lead and I decide
> together."

Six sentences. Five parties. No top, no order, no dates.

## Drawn right: a network

Save this as `/tmp/consult.json` and run
`python3 scripts/render_diagram.py --spec /tmp/consult.json --out ./who-consults-whom`.

```json
{
  "type": "network",
  "title": "Who gets pulled in on anything big",
  "why_this_type": "Five parties who talk to each other with no top and no fixed order, so a network. It is not a tree: the user said in terms that nobody is in charge of the others.",
  "source": "Stated by the team lead in conversation, 6 August 2026",
  "simplified_away": [
    "How often each pair speaks, which was not stated",
    "Anything about what they are consulted on"
  ],
  "assumptions": [
    "The agency is drawn as one party; the team lead said 'the outside agency' and it is read as a single relationship rather than several people there"
  ],
  "nodes": [
    {"id": "me", "label": "Team lead", "group": "Us"},
    {"id": "co", "label": "Co-lead", "group": "Us"},
    {"id": "des", "label": "Designer", "group": "Specialists"},
    {"id": "data", "label": "Data analyst", "group": "Specialists"},
    {"id": "agency", "label": "Outside agency", "group": "Outside"}
  ],
  "edges": [
    {"from": "me", "to": "co", "label": "decide together"},
    {"from": "me", "to": "des"},
    {"from": "me", "to": "data"},
    {"from": "co", "to": "data"},
    {"from": "co", "to": "agency", "label": "sole contact"},
    {"from": "des", "to": "data", "label": "constantly"}
  ]
}
```

Five boxes, six lines, one line per relationship the user stated. Nothing is
drawn that was not said; the two things that were not said are printed on the
face of the diagram; and the one place the wording admitted a second reading is
printed above them, in `assumptions`, where nobody can mistake it for something
the source settled.

The count in `why_this_type` is not decoration. The renderer refuses a spec
whose `why_this_type` says "six" over five boxes, because that sentence prints
in the HTML header and a reader counts the boxes.

## Wrong, version one: drawn as a tree

Change `"type"` to `"tree"` and add edges from `me` down to everyone else, and it
renders. It looks tidier than the network. It is also a lie: it says the team lead
sits above the designer, the analyst and the co-lead, and that the agency reports
through the co-lead. The user said the opposite of the first part and never
addressed the second.

This is the most common failure this skill exists to prevent, because the wrong
version looks better. A tree is the neatest shape available and there is a
standing temptation to force content into it. **If the user cannot tell you what
is at the top, there is no top.**

The renderer catches one form of this automatically: give any box two parents and
it refuses, and says the structure is a flow or a network. It cannot catch the
version where you invent a single clean parent for everything. Only you can.

## Wrong, version two: filling in the gaps

The user never said whether the designer talks to the agency. Adding
`{"from": "des", "to": "agency"}` because it seems likely produces a diagram that
asserts something nobody said, in exactly the same weight of line as the five
things they did say. A reader has no way to tell the two apart.

The two legitimate responses:

```json
{"from": "des", "to": "agency", "inferred": true, "label": "assumed"}
```

which draws it in the long dash, appends the tag INFERRED to the label, and
lists it in the HTML under "What is not stated" so it can be confirmed. Or leave
it out and add a line to `simplified_away`: `"Whether the designer deals with the
agency was not stated"`.

Both are honest. Drawing it solid is not.

There is a third case that neither of those covers, and it is the one that gets
missed. Suppose the team lead had said "the designer and the analyst handle the
agency between them" — that is a statement, but it does not say whether they both
deal with the agency or whether one does and reports to the other. Whichever you
draw, you have chosen. That belongs in `assumptions`, not in `simplified_away`
and not marked `inferred`, because the line itself was stated; only its shape
was not.

## Wrong, version two and a half: the report line that reads as authority

The agency also sends the team a weekly status note. Drawn as
`{"from": "agency", "to": "me"}` it is a plain solid line, and on this diagram a
solid line means one thing: is pulled in on anything big. So the picture now says
the agency is one of the parties in that circle. It is not; it sends an update.
Two changes fix it:

```json
{"from": "agency", "to": "me", "label": "weekly status note", "kind": "service", "directed": true}
```

`"kind": "service"` draws it dotted with a hollow head, with a line in the key
saying that such a line carries no authority and is not a step, and `directed`
overrides the network default so the head shows which way the note travels — from
whoever sends it, not back along the way the work was asked for. The same applies
to a division inside one thing: a workstream is not consulted by its own
sub-teams, and a dynasty trust does not own its branch sub-trusts, so those lines
are `"kind": "structural"`, drawn with a hollow diamond at the whole and no
arrowhead at all.

## Wrong, version three: everything on one page

The same user then adds the two engineers, the account manager at the agency, the
legal reviewer, the ops lead, the two client-side stakeholders, the recruiter, the
procurement contact and the finance partner. Fifteen boxes. The renderer refuses,
because past twelve a reader stops seeing the shape.

The wrong response is `--allow-crowded`. The right one is two diagrams: the five
people who decide, and separately the people each of them deals with. The reader
was going to ask "who do I call" anyway, and neither of those diagrams answers it
worse for having been split.
