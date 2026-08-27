# What Am I Not Seeing

> A question you are about to look into → a pack of searches built so the evidence against comes back too.

## Install

```bash
npx skills add ai-champions-hub/skills --skill what-am-i-not-seeing
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/what-am-i-not-seeing/`](../skills/what-am-i-not-seeing) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.
- **ChatGPT, Gemini or claude.ai in the browser** — paste `SKILL.md` into the conversation. This one is instructions-only, so it needs nothing else.

Instructions only — no Python, no packages, no network. It works in any assistant.

## Context

The searches you run to look into a question are written by the part of you that already has a view, and bringing a model in makes that worse rather than better: one study measured the share of attitude-aligned queries rising from 1.46% to 15.00% once an AI was helping (Sharma, Liao & Xiao, CHI 2024). The model inherits your framing at least as reliably as you do, so the correction has to sit in the query set itself, before either of you starts searching.

The second problem is vocabulary. Whoever found the flaw in this filed it under their words, not yours — a marketer's *brand refresh* is a write-off in the filings, a lab's *validated* is lot-to-lot variability on the complaint forums, a buyer's *implementation* is a change order in the dispute. Search your own terms and you get a corpus that agrees with you, in the venues you already read, and a run that returns nothing feels like confirmation rather than a search that was pointed the wrong way. Use it before you start reading up on a supplier, a rebrand, a design change, a new method or a large purchase. It still runs once you are leaning one way — it marks the pack contaminated on its first line rather than pretending the balance survived.

## Instructions

When it runs, the skill:

- Gates first. A position on screen — yours, or one you are reporting from a board or an agency — is quarantined, and the pack carries `CONTAMINATED` as line 1. One request is refused outright: queries pointed at a named conclusion.
- Restates the decision as *whether to A, or to B*, with both directions put as a competent advocate of each would put them, then builds every query from that sentence rather than from your argument.
- Writes eight blocks. After the question itself: mirrored query pairs asking the same measure both ways, a term map of what critics and payers call it, the outlets and public filings where the other side publishes, the adjacent field that studied the same mechanism under another name, base rates, who would be embarrassed if this were true, and stop conditions written before any searching.
- Runs its own checker over the finished pack — declared pairs, leading queries, spelled-out variants, venue reality — and clears the findings before handing it over.

The package is the source of truth. [`skills/what-am-i-not-seeing/SKILL.md`](../skills/what-am-i-not-seeing/SKILL.md) carries the full instructions, with the venue catalogue, the mirror-pair rules and two worked packs in `references/` and `assets/`.

## Example

### Input

```
We're a 40-person professional services firm. Leadership has asked me to look at
moving to a four-day week at full pay — same salaries, Fridays off — against
keeping five days and putting the same money into two extra hires and more
flexible hours. Everything I've found so far comes from the campaign that
promotes it. Decision horizon is 12 months, staff split UK and US. If we do it
and then reverse it, the retention damage is worse than never having tried.
What am I not seeing?
```

### Output

A file saved as `disconfirming-search-pack-four-day-week.md` — 22 rows across eight blocks, checked before handover. The question, and one mirrored pair from the symmetry block:

> **B0** — Whether to move a 40-person professional services firm to a four-day week at full pay, or to keep a five-day week and spend the same money on headcount and flexible hours. Scope: 12 months; UK and US professional services, 20–200 staff; if wrong, a reversal damages retention more than the status quo would.

| # | Pair | Dir | Query (paste as-is) | Where to run it | What a hit would mean |
|---|------|-----|---------------------|-----------------|-----------------------|
| 5 | P3 | B | `"four-day week" pilot "returned to five days" -site:4dayweek.co.uk` | Google | A pilot that went back, with the campaign's own corpus removed |
| 6 | P3 | A | `"32-hour week" OR "four-day week" pilot "made permanent" -site:4dayweek.co.uk` | Google | A pilot that stayed, searched the same corpus the same way |

B2 maps your words to theirs — *productivity gain* is *work intensification* in occupational health, *trial* is *unblinded self-selected pilot* to a methodologist — and spells out every variant, because truncation does not expand in web search. B3 sends you to employment tribunal decisions and Glassdoor. B5 asks for the reversal rate rather than the case studies. B7 records, before you search, what you would have to find to drop the option.

Said in the chat and not in the file, which ends with rows and no recommendation: start with rows 17, 20 and 5.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
