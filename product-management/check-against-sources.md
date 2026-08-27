# Check Against Sources

> A draft plus the source files it cites → a claim-by-claim ledger, every surviving claim quoted from its source with a page or line number.

## Install

```bash
npx skills add ai-champions-hub/skills --skill check-against-sources
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/check-against-sources/`](../skills/check-against-sources) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

Bad citations are rarely broken links. Across fourteen models measured in May 2026, link validity held above 94 percent and topical relevance above 80 percent, while claim-level factual support ran between 39 and 77 percent. What you are actually hunting is a live, correctly formatted citation, to a source on exactly the right subject, that does not say what the sentence says. Topical overlap is retrieval, not support — and a proofread does not catch it, because there is nothing on the page that looks wrong.

The failures in between are the ones a reader least often notices. The source says "may be associated with, in a single 2023 cohort" and the draft says "causes". The study measured a rise in the UK and the deck says "across all markets". A quotation is accurate at both ends with a date cut out of the middle. Every digit of a figure matches and only the sign does not, turning a $4.2 million loss into a $4.2 million profit. And some citations point at nothing at all: 19.9 percent of citations in one measured set were entirely invented, and a fabricated quotation from a court judgment is what forced Deloitte Australia to correct and republish a AU$440,000 government report. Without a claim-by-claim pass against the actual files, all of this ships.

## Instructions

You supply the draft and a folder of source files — `.docx`, `.pdf`, `.txt`, `.md`. The skill segments the draft into individual claims: every figure, quotation, date and attribution, with the sentences it did not take listed separately so you can promote any it wrongly dropped. It resolves footnote numbers back to filenames where the draft cites by number, then searches each cited file for the passage behind the claim and prints what it finds with a page or line number.

The script never returns "supported". It returns located passages, and the verdict comes from reading the passage against the sentence — the point being that a source on the right topic is not a source that carries the claim. Figures are checked separately for sign, magnitude, currency and whether the number is a percentage. Claims it cannot resolve are named with the reason rather than quietly dropped, which is the failure mode the whole skill exists to prevent.

The package is the source of truth: the full workflow, the fourteen verdicts, the adjudication rules and the cross-claim checks live in [`skills/check-against-sources/SKILL.md`](../skills/check-against-sources/SKILL.md) and its `references/`.

## Example

### Input

```
Check this section of the Q3 QBR against the files in ./sources — the account
review notes and the incident log export. It goes to the customer on Thursday.

"We held 99.95% uptime through the quarter. Finance confirmed that EMEA
pipeline coverage will recover by mid-Q4 once the two delayed public-sector
renewals land. Renewal improved across the business."
```

### Output

#### Claim-source ledger — qbr-q3-draft.docx, checked 12 August

Sources searched: account-review-notes.docx, incident-log.md. Not checked: the analyst note cited as a link — no file supplied.

| # | claim as written | cited source | verdict | source passage, verbatim | location | repair |
|---|---|---|---|---|---|---|
| 1 | Finance confirmed that EMEA pipeline coverage will recover by mid-Q4 once the two delayed public-sector renewals land. | account-review-notes.docx | CONTRADICTED | "Priya Raman said EMEA pipeline coverage should recover by mid-Q4 if the two delayed public-sector renewals land in the quarter." / "Tom Alvarez declined to put a coverage forecast in the Finance pack for Q4." | line 5 / line 10 | Finance is on the record declining to say this. Cut the sentence, or attribute the hedged version to the EMEA lead. |
| 2 | We held 99.95% uptime through the quarter. | incident-log.md | NUMBER MISMATCH | "Two incidents this quarter, totalling 41 minutes, against a 99.9 percent commitment." | line 8 | 99.95 appears in no supplied file. Supply the dashboard export it came from, or cite the log. |
| 3 | Renewal improved across the business. | account-review-notes.docx | QUALIFIER DROPPED | "Net revenue renewal rate across the enterprise segment finished the year at 118 percent, compared with 111 percent in the prior year." | line 22 | Scope the sentence to the enterprise segment. |

##### Claims to fix before this goes out
1. The Finance attribution — the named party declined to forecast coverage — cut it.
2. The uptime figure — nothing supplied carries 99.95 — produce the export or drop the number.

##### What the evidence base itself will not carry
Concentration: 2 of 3 located claims cite account-review-notes.docx. One set of meeting notes is one piece of evidence, not two.

##### What the sources tried
None.

##### Not checked
The analyst note, cited as a link. No URL can be opened; ask for the saved PDF.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
