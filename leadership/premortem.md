# Premortem

> A decision you have not committed to yet → the account of how it already failed, ranked by what each cause costs, with dated early warnings and owned actions.

## Install

```bash
npx skills add ai-champions-hub/skills --skill premortem
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/premortem/`](../skills/premortem) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

Ask what could go wrong and you get a short, polite list. Say it already failed and ask how, and the list gets longer and more specific: explaining something you have accepted is a different mental act from imagining a risk you are still half-arguing against. The one experiment behind this, on students, found the already-failed framing knocked about twice as much off people's stated confidence as listing cons did. The conditional version is the weaker one, so if you ask for it this skill gives you the past-tense version instead, and says so in a line rather than asking permission.

What goes wrong without it is not that risks go unlisted. It is that the list ranks on likelihood, so the cheap, plausible worry outranks the one that ends the project; that it carries percentages and heat-map positions nobody measured, which are the parts that get quoted back at you; that the signals it names only become visible after the door has shut; and that the actions are owned by a team, start with "review" or "monitor", and live nowhere but the document. Six weeks later nobody can say whether any of it happened.

## Instructions

The skill fixes four facts before writing anything — the decision, the commit date, the point of no return, and the failure date — then takes the outside view before the inside one: what happened to the last few things of this shape, or a plain statement that no comparable set exists. It writes a dated past-tense account of the failure at role level, never naming real colleagues and never inventing quotes. Causes are generated in volume before any of them is judged, then sorted into three bands — fatal, major, recoverable — by what it costs if that one turns out to be the real one. Each gets a first signal, where you would see it, and the date you would see it by; a signal arriving after the point of no return is named as no warning at all, and a fatal, irreversible cause with no warning ends in a choice you have to record: design it out, insure it, accept it in writing with a name against the acceptance, or do not proceed. A bundled script then validates the shape of the finished document and renders both files.

The full instructions are in the package: [`skills/premortem/SKILL.md`](../skills/premortem/SKILL.md), with `references/` for the evidence, the indicator tests and the sixty-minute group run sheet, `scripts/premortem_check.py` for the validator, and `assets/` for the schema filled in end to end. The package is the source of truth; this page summarises it and is not kept in step with it.

## Example

### Input

```
We sign with a new project-and-records platform on 20 November and switch the
old system off on 1 December. Every team moves onto it: client records,
campaign history, project files, lab records, reporting. Budget is approved,
the demo went well, two reference calls checked out. Three of us are on it —
Dana Whitfield (CFO), Marcus Bell (ops), Priya Raman (delivery).

What could go wrong?
```

### Output

One line converting the framing, then the four dates and the outside view before any cause is written. Two files come back, `premortem.md` and `check-calendar.md`. Trimmed:

```markdown
# Premortem: Move every team onto one new platform and switch the old system off
Written 2026-08-07 · Commit date 2026-11-20 · Point of no return 2026-12-01 · Failure dated 2028-06-01

## What happened
By March 2027 the move was eight months late and the old system was still the one
people actually worked in. The migrated history never tied out: three teams had the
same project carried at two different figures depending on which system you asked...

## Causes, ranked by cost of being wrong
| # | Cause | Band | Reversible | Consequence if this is the one |
|---|---|---|---|---|
| C4 | Two teams' work does not fit the platform at all — the large design files and the lab's instrument exports — and this is found after signature | fatal | no | Those two teams stay on the old system permanently, so nothing is consolidated |

## Early warning
| # | Signal you would see first | Where you would see it | Observable by | Lead time vs point of no return |
|---|---|---|---|---|
| C4 | The provider cannot demonstrate the two hardest file types live in a trial account using our own files, and offers a roadmap date instead | A trial account loaded with our own export, not the vendor's demo data | 2026-09-02 | 90 days before the point of no return |

## Causes with no early warning
- **C3** (recoverable): the provider is acquired mid-rollout and the named implementation
  team is reassigned — nothing precedes an acquisition announcement. **Choice recorded:
  insure against it — a clause, a reserve, or a second supplier.**

## Monday
1. Priya Raman — Load our own files into the vendor trial account and get the two
   hardest file types demonstrated live before signature — by 2026-08-12 (C4)
```

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
