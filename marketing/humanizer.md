# Humanizer

> An AI-assisted draft that does not sound like you → a revision in your voice, with every AI tell named and quoted.

## Install

```bash
npx skills add ai-champions-hub/skills --skill humanizer
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/humanizer/`](../skills/humanizer) directory — `SKILL.md`, `references/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

A model writes "this quarter marks a pivotal moment" precisely because nobody told it what happened. The prose inflates exactly where a fact is missing. So the sentences you cannot put your finger on are usually not a style problem — they are holes, and rewording them produces a less detectable version of the same emptiness, which is worse than leaving it alone. Ask for a smoother draft and that is what you get back: the padding survives in better clothes, and it goes out under your signature.

There is a second failure underneath the first. Strip the tells and install generic good writing in their place, and readers no longer think it sounds like a machine — they think it does not sound like you, and they cannot say why. That is why the diagnosis matters as much as the draft. The revised email is used once; knowing that the participial tail is what made your last three updates read as machine-written changes every one after it.

## Instructions

The full instructions live in the package: [`skills/humanizer/SKILL.md`](../skills/humanizer/SKILL.md), plus its `references/` and the worked example in `assets/`. **That package is the source of truth** — the lines below say what the skill does when it runs, not how it does it.

- It asks for about 150 words you wrote yourself to the same audience and builds a short voice card from them: sentence length, contractions, punctuation habits, how you open, what you never do. With no sample it removes the tells, changes nothing else, and says so.
- It works through the draft naming each pattern and quoting where it appears, keeping model tells separate from ordinary bad writing that predates AI and that you probably wrote yourself.
- It cuts before it rewrites, because most of these phrases hold nothing up. Where a sentence is vague because the fact behind it is missing, it leaves the sentence close to your original and asks you for the fact rather than inventing a crisper version.
- It returns four sections in a fixed order: the revised draft first, then what changed, then the questions, then what it deliberately left alone.

Every figure, name and date survives verbatim — and none of them is verified. It cannot make writing undetectable, and where disclosure of AI use is required it will edit the draft and help you write the disclosure, but not help you hide the AI use.

## Example

### Input

```
Can you make this sound like me? It goes to the onboarding steering group
tomorrow and something is off about it that I can't name.

For voice, here's a note I sent the same group last December:

Dear all,

We finished the year at 71% onboarding completion, up six points. Most of that
came from the two self-serve markets; enterprise was flat.

We have cut the Meridian integration from the roadmap. The vendor missed two
delivery dates. I'll take questions at Thursday's review.

Regards,
R.

The draft:

Dear Members of the Onboarding Steering Group,

As we look ahead to the second half of the year, this quarter marks a pivotal
moment in the evolution of the onboarding program. Onboarding completion reached
74% in the second quarter. Our guided setup flow served as the primary
contributor, completing at 81%, underscoring the value of a differentiated
experience. Based on the information currently available, we have made a
determination to discontinue the relationship with one of our long-standing
vendors. Despite these headwinds, the program remains well positioned for the
quarters ahead.
```

### Output

**1. Revised draft**

Dear all,

Onboarding completion reached 74% in the second quarter. The guided setup flow was the primary contributor, completing at 81%.

We have ended our relationship with one of our long-standing vendors.

Regards,
R.

**2. What changed**

| Tell | Where | What I did |
|---|---|---|
| Significance inflation (§A1) | "this quarter marks a pivotal moment in the evolution of the onboarding program" | Cut. Nothing in the update says what was pivotal. The completion number was the first real sentence. |
| Participial tail (§A2) | "completing at 81%, underscoring the value of a differentiated experience" | Cut at the comma. The tail added no fact. |
| Hollow opener (§A11) | "As we look ahead to the second half of the year" | Cut. It is a run-up to the sentence that follows it. |
| Challenges-and-prospects arc (§A10) | "Despite these headwinds, the program remains well positioned for the quarters ahead" | Cut. No headwinds are named anywhere in the update. |
| Knowledge-gap hedge (§A15) | "Based on the information currently available" | Deleted. You made the decision; you are not reporting a limitation. |
| Copula avoidance (§A3) | "served as the primary contributor" | "was the primary contributor". |

**Not AI tells, just worth fixing**

| Problem | Where | What I did |
|---|---|---|
| Nominalization | "have made a determination to discontinue the relationship" | "have ended our relationship". |

**3. Questions for you**

`Not changed — the update gives no reason for ending the vendor relationship. Your December note states the decision, gives one sentence of why, and defers the detail to a named meeting. This one has the decision alone, and the group will read the silence. What happened? · the vendor sentence`

**4. What I left alone**

74% and 81%, verbatim. "Dear all" and "Regards" follow your December sample rather than a rule, and the vendor line keeps its own paragraph the way that note put its flag in one. **Nothing here was fact-checked** — those figures were preserved, not verified, and the tighter prose around them now reads more credibly than the original did.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.

Source-available, not MIT: free to use and share with attribution, no resale. Its LICENSE.txt travels inside the package.
