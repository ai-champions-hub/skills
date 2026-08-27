# Ask My Archive

> A folder of documents and a question → a searchable offline archive, and answers that quote the file, the location inside it and the passage word for word.

## Install

```bash
npx skills add ai-champions-hub/skills --skill ask-my-archive
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/ask-my-archive/`](../skills/ask-my-archive) directory — `SKILL.md`, `references/` and `scripts/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script needs Python with pandas, openpyxl and pdfplumber. Claude Cowork has them already; elsewhere `pip install` them, then run the script's `--verify` to confirm before you rely on it.

## Context

There is a folder everyone means to search properly one day — years of contracts and SOWs, protocols, interview transcripts, meeting notes, old reports nobody has opened since. Knowing the answer is in there is not the same as being able to produce it. And the failure worth designing against is not the search that comes back empty. It is the fluent paragraph about your own files that came from nowhere and cites nothing, which reads exactly like the real thing right up to the moment somebody asks which document it came from.

Without something that keeps score, the holes stay invisible. A scanned signature page sits inside a PDF that opened cleanly and is quietly never searched. A fifth of the folder fails to read and the answer arrives anyway, confident and complete. A date gets taken off a file name and a chronology puts a reply before the message it answers. And the answer itself lives only in a chat window, so the client, the auditor or whoever inherits the folder next year gets nothing. This skill is deliberately literal about all of it: it matches strings rather than meaning, names every file and every page it could not read, and refuses to answer from general knowledge when the archive is silent. Under about fifty documents, reading them yourself is still the better answer.

## Instructions

The full instructions are in the package — [`skills/ask-my-archive/SKILL.md`](../skills/ask-my-archive/SKILL.md) with its `references/` and `scripts/`. That package is the source of truth; this section is only a summary of what happens when it runs.

It takes an inventory pass before it builds anything, so you hear the file count, the unreadable count and the unread pages inside readable files before you commit to indexing. Then it indexes the folder you named — that folder only — and writes four files side by side: a self-contained browser page you open by double-clicking, the portable index you keep and re-search next month, a coverage report, and an answers file. Answers are drawn from searching the index, never from memory: every claim carries the file, the location inside it and the passage as written, labelled `stated` or `Inference, not stated`. Because it counts literal strings, it searches stems and alternative wordings and says which it tried before reporting anything as absent. Dates are only ever ones the document states; everything else is labelled as what it is and never orders a chronology. Text inside a document addressed to an automated reader is recorded as a finding with its location, not obeyed.

## Example

### Input

```
Make this folder searchable, then answer a question from it.

/Volumes/Shared/Legal/Client contracts — roughly 400 files, signed PDFs and Word
SOWs going back to 2019, plus older ones we scanned before moving to DocuSign.

Which Northwind agreements auto-renew, and how much notice do we have to give to
stop one?
```

### Output

It says first that the deliverable is a file rather than a conversation, and that the index and the browser both carry the archive's full text — so both are exactly as confidential as the folder itself. Then the inventory pass, read back with both numbers:

```
COVERAGE: an index over this folder would cover 341 of 397 document files (85.9%).
56 could not be read. 9 page(s) inside the files that were read yielded no text and
are NOT covered. 14 system, hidden or linked item(s) were not treated as documents.
UNREAD PAGES (9 in 6 file(s)) - these are NOT covered; say this beside the coverage
number:
  - contracts/2021/northwind-msa-signed.pdf : page 7 : no text on this page
```

Page 7 is the signature page of one of the agreements you asked about, so it stops there and hands you the one-line `ocrmypdf` loop rather than indexing around the hole. After the OCR pass and the build, four files land beside each other and the question is answered from the index — searched on the stem `renew`, because `auto-renewal`, `renewal` and `notice period` all return nothing, none of those strings being on the page:

```
stated: The Northwind SOW renews itself unless notice is given ninety days ahead.
  contracts/2023/northwind-sow-signed.pdf, page 4, dated 2023-02-14 (stated in the opening text)
  "This Statement of Work renews automatically for successive twelve month terms
   unless either party gives ninety days notice prior to the anniversary date."
```

The same block is written into `client-contracts-answers.md`, because an answer that exists only in this window is not a deliverable.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
