# Explain It Visually

> A walkthrough, transcript, SOP or brief → a diagram where every box traces back to something someone said.

## Install

```bash
npx skills add ai-champions-hub/skills --skill explain-it-visually
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/explain-it-visually/`](../skills/explain-it-visually) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script runs on Python 3.11 with the standard library. Nothing to install.

## Context

A diagram is believed instantly and questioned rarely. That is what makes it useful and what makes a wrong one expensive. Two things go wrong quietly. The shape is wrong — a process drawn as a hierarchy now claims that step two reports to step one. Or a box gets added because the layout looked incomplete without it. Neither is visible in the finished picture: the line you were told about and the line you filled in are drawn in the same weight, and the reader absorbs both as fact.

You reach for this when a colleague has walked you through how something works — an approval path, a handover between teams, who gets consulted on what — and now you have to show it to people who were not in the room. Without it you get a tidy picture with no record of what was stated, what was guessed, and where the description allowed two readings and one was picked. The picture then ships and the ambiguity disappears into it. Six months later nobody can tell which boxes came out of the walkthrough and which came out of the layout.

## Instructions

When it runs, it picks the diagram type from the structure before drawing anything — sequence, hierarchy, chronology, comparison, or a web with no top — and writes one sentence saying why that type fits. Then it inventories every box and every line against the words you actually used. Stated goes in solid. Guessed goes in long-dashed and tagged INFERRED. Unsourced comes out and is listed as left off. A second pass over the same inventory asks where your description allowed two readings, and records which one it took.

It refuses rather than fudges. A label that will not fit, a box with two parents in a hierarchy, an arrow out of a decision with no answer written on it, more than twelve boxes on one page, any finished picture where a label prints over a box — each stops the render and names the thing to change.

You get three files: a vector SVG that drops into a slide, a self-contained HTML page with a light and dark switch, and an editable spec you change and re-render. The diagram and the page both carry the key, the assumptions, what was simplified away and where the content came from.

The package is the source of truth. The full instructions, the test for choosing the type, the spec format with its refusal table, and a worked example of the same content drawn right and drawn four ways wrong all live in [`skills/explain-it-visually/`](../skills/explain-it-visually). This page describes the skill; it does not reproduce it.

## Example

### Input

```
Draw this for the onboarding deck.

"There are four of us who get pulled in on anything big. I talk to our
designer and our data analyst. My co-lead talks to the analyst too, and
she is the one who deals with the outside agency. The designer and the
analyst talk to each other constantly. Nobody is in charge of the others.
My co-lead and I decide together."
```

### Output

Three files in the folder you named: `who-consults-whom.svg`, `.html` and `.spec.json`.

**Network, not a tree.** Five parties who talk to each other with no top and no fixed order. A tree would look tidier and would claim you sit above the designer, the analyst and your co-lead — you said the opposite in terms.

Five boxes, six lines, one line per relationship you stated. Nothing is inferred; nothing is drawn that you did not say.

**Assumed — one reading of two.** The agency is drawn as one party. You said "the outside agency", and that is read as a single relationship rather than several people over there. Read the other way it is three or four boxes.

**Left off.** How often each pair speaks, which you did not state. Anything about what they are consulted on.

Both lists print on the face of the diagram, the assumption first, so a reader meeting the picture cold sees the choice that was made. The footer reads "As described by the user in conversation, no date stated", because you did not give one and the footer is where an invented date would look most official.

The SVG drops straight into the deck. If the agency should be split out, or the designer does deal with them directly, paste the `.spec.json` back with what you want changed and it re-renders.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
