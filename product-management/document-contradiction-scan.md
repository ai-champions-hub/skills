# Document Contradiction Scan

> Two documents that should agree → a findings table quoting both sides, located, with a named decider on every row.

## Install

```bash
npx skills add ai-champions-hub/skills --skill document-contradiction-scan
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/document-contradiction-scan/`](../skills/document-contradiction-scan) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script runs on Python 3.11 with the standard library. Nothing to install.

## Context

A changed number announces itself. A deleted clause does not. A term that exists in version one and is absent from version two produces no changed figure, no flagged line, no difference of any kind — it appears only if you map both documents into sections first and read the present-in-A-only list before anything else. A qualifier that disappears is the same problem in prose: "may be incubated" becoming "is incubated" reads as a style edit, and is not one.

Read side by side without that discipline, you compare what both documents happen to mention, in the order the first file put them, and the sections one document dropped never come up. Two other things go wrong reliably. You resolve — "the amendment controls", "the later date governs", "that will be a typo" — which looks more helpful than reporting and takes a decision that belongs to a named person. And a short findings list gets read as a clean bill of health, when on a long document it usually means most of the figures were never compared to anything at all.

## Instructions

Before either file is opened, it asks one question and waits: whether anything in these documents should be going into an AI tool at all — lawyer-drafted material, an unannounced deal or result, personal or patient data, payment details. Then it runs the alignment script over both files, which prints every heading it found in each document, the section map, what exists in one and not the other, renumbered sections, the figures and dates that moved, where the hedging thinned, and the percentage of figures it actually compared. You check that heading list against what you can see, and say so at the top of the deliverable if you were sent less than the whole document.

The rest is judgement the script does not make. Every difference is typed as one of seven kinds, both sides are quoted word for word with a location, percentage moves carry percentage points as well as relative percent, and £12.40 against $12.40 is a currency mismatch rather than an agreement. Version numbers, page numbers and "last updated" dates are filtered out before the table and the count is disclosed, so you can disagree with the filtering. No row says which document controls; every row names the person who decides.

[`skills/document-contradiction-scan/SKILL.md`](../skills/document-contradiction-scan/SKILL.md) and the files beside it hold the full instructions, the seven finding types with their edge cases, recipes per document pairing, and two complete worked deliverables. That package is the source of truth — this page is a summary of it.

## Example

### Input

```
Compare wb_sop_v1.txt and wb_sop_v2.txt, both in this folder — the western blot
SOP, v1 against the version now at the bench. Nothing confidential in either.

I wrote v2. As far as I know the only real change is the antibody dilution and
the rest was tidying, so I mainly want a second pair of eyes. I'd have expected
the centrifuge speed to have moved as well. The lab manager signs it off Friday
and she's the one who acts on this.
```

### Output

**Contradiction scan: wb_sop_v1.txt against wb_sop_v2.txt**

Coverage: 8 of 8 sections visible in A, 7 of 7 in B. The script compared 12 of 15 figures in A (80.0%); the three it did not pair were read by hand and are listed under Could not assess. Scan run 25 August 2026. Valid only for these exact files.

B is the later version of the same document, so absence from B is a candidate deletion, not "unchanged". The A-only list is therefore read first.

**Present in A only (candidate deletions — read first)**

- `6. Safety Note` (L41, 18 words) — fume-hood handling of methanol transfer buffer. Written up as row 1.

| # | Type | A: verbatim quote and location | B: verbatim quote and location | What changed | Why it matters | Who decides |
|---|---|---|---|---|---|---|
| 1 | OMISSION | "6. Safety Note. Methanol transfer buffer must be prepared and handled in a fume hood." (L41-42) | No safety section anywhere in B | The whole safety section is absent from v2 | v2 is the version at the bench, and nothing in it tells the operator to use a fume hood. **No number changed, so nothing automated surfaces this** | Lab manager, with whoever owns safety |
| 2 | NUMBER-DIFFERENCE | "dilute primary antibody 1:1000 in blocking buffer" (4. Immunoblotting, L26) | "dilute primary antibody 1:500 in blocking buffer" (4. Immunoblotting, L25) | 1:1000 to 1:500, twice the antibody | Images taken under v1 were exposed at the other dilution, and no revision note in v2 records the change | Protocol owner |
| 3 | TONE-SHIFT | "Membranes may be incubated overnight at 4C; results are approximately reproducible and could vary with antibody lot" (5. Incubation, L33) | "Membranes are incubated overnight at 4C; results are fully reproducible and will not vary with antibody lot" (5. Incubation, L32) | "may" to "are"; "approximately" to "fully"; "could vary" to "will not vary" | v2 states as fact what v1 held open, and the lot-to-lot caveat is gone. **The section is 24 words, so the script skipped it and reported 0 hedge shifts; this came from reading** | Protocol owner |

**Differences you predicted that I did not find** — the centrifuge speed. Both versions read `12,000 x g for 10 minutes` (3. Lysis, L19 in A, L18 in B).

**Filtered out before the table: 1** — `Version 1.0` against `Version 2.0`, which the script reported as `1 -> 2 (+100.0 percent relative)`. A version number is not a fact the document asserts.

Row 4 and the closing sections follow the same shape: what could not be assessed, the cosmetic count, and one UNRESOLVED row for an approval date that reads `03/04/2026` in both files — day/month ambiguous, and not guessed at.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
