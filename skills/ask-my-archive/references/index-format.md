# The index file

`NAME-index.json` is plain JSON, UTF-8, no compression and no proprietary format. It is
the artifact that persists. It can be read by anything, and it can be re-searched years
from now without this skill.

**It contains the full text of every document indexed.** Treat it as the archive itself.

## Contents

| Section | What it answers |
|---|---|
| [Shape](#shape) | The whole JSON structure, annotated, in one example |
| [Field meanings](#field-meanings) | What each abbreviated key holds, and which date fields are inferred versus stated |
| [How passages are cut](#how-passages-are-cut) | Chunk sizes, split rules, and why a long phrase search can miss a sentence |
| [The copy inside the browser](#the-copy-inside-the-browser) | The one deliberate difference between the index and the embedded copy: `meta.root` is stripped |
| [Rebuilding](#rebuilding) | Determinism, and adding documents rather than keeping two indexes |
| [Large archives](#large-archives) | The 20 MB threshold, the file-picker browser, and `--inline-limit-mb` |

## Shape

```json
{
  "schema": "ask-my-archive/1",
  "meta": {
    "name": "Project archive",
    "root": "/Users/x/Archive",
    "root_display": "Archive",
    "built": "2026-08-06",
    "discovered": 23,
    "skipped": 2,
    "links": 1,
    "considered": 21,
    "readable": 13,
    "unreadable": 8,
    "chunks": 20,
    "dated": 11,
    "conflicting": 0,
    "ambiguous": 0,
    "undated": 2,
    "pages_unreadable": 1,
    "files_with_unread_pages": 1,
    "redlined": 1
  },
  "docs": [
    {
      "id": "d0004",
      "p": "contracts/2023/northwind-sow-signed.txt",
      "n": "northwind-sow-signed.txt",
      "e": ".txt",
      "b": 612,
      "c": 1,
      "fm": "2019-04-02",
      "cd": "2023-02-14",
      "ds": "stated",
      "dl": ["2023-02-14"]
    }
  ],
  "chunks": [
    {"i": 7, "d": "d0004", "l": "lines 1-10", "t": "14 February 2023 ..."}
  ],
  "unreadable": [
    {"p": "scans/2019-signed-msa.pdf", "r": "no text layer",
     "d": "1 page(s), 0 characters of text; this looks like scanned images and needs OCR"}
  ],
  "unread_pages": [
    {"p": "annual-reports/2024-annual-report.pdf", "loc": "page 3",
     "r": "no text on this page",
     "d": "this page yielded no characters. It is blank, or it is an image or a scan ..."}
  ],
  "redlined": [
    {"p": "leases/lease-redline.docx", "r": "tracked changes are live in this file",
     "d": "this .docx still carries tracked insertions and deletions. Both the old and the ..."}
  ],
  "skipped": [{"p": ".DS_Store", "r": "system file"},
              {"p": "old-papers", "r": "symbolic link to a folder, not followed",
               "d": "points at /Volumes/Backup/old-papers; index that folder directly if you want it"}]
}
```

## Field meanings

| Field | Meaning |
|---|---|
| `docs[].p` | Path relative to the indexed folder. Join it to `meta.root` to open the file |
| `docs[].c` | How many passages this document produced |
| `docs[].fm` | File modified date. **When the file was last written, not when the document was written** |
| `docs[].cd` | A date literally written in the document's opening 900 characters. `null` otherwise. Never inferred, never taken from the file name or the folder |
| `docs[].ds` | `stated`, `conflicting`, `ambiguous`, or `file timestamp only`. Only `stated` is certain enough to order by |
| `docs[].rl` | Present, and `true`, only on a `.docx` whose tracked changes are still live. The document is fully indexed; the deleted wording and its replacement are both in the same passage, run together, so a figure quoted from it may be two figures |
| `docs[].sb` | A date a person read off the page and recorded with `--set-date`. Present only where someone did that. It overrides `cd` for display, for ordering and for the date filter, and it never removes anything from `dl` |
| `docs[].dl` | Every date found in the opening text, and for an ambiguous numeric date both of its readings. Empty when none. **This is what the date filter matches on: a document is inside a range if any date in `dl` is.** When there is more than one date, `ds` is `conflicting`, `cd` holds the earliest as an anchor only, and the document has no date certain enough to order by. When one slash-separated numeric date could be read two ways, `ds` is `ambiguous` and `dl` holds both readings — treat neither as settled, and neither is used as a sort key |
| `meta.root` | The full folder path. **Present in this file only.** It is deliberately absent from the copy embedded in the browser, which carries `meta.root_display`, the folder's name alone |
| `meta.links` | Symlinked folders found and not followed. Their contents are outside `considered` |
| `chunks[].l` | The location label. Always resolvable by a human opening the file |
| `chunks[].t` | The passage, verbatim. Nothing is normalised beyond removing control characters. Angle brackets, ampersands and markup inside a document survive intact; the browser escapes them as `\u003c`, `\u003e` and `\u0026` when embedding, which is valid JSON and decodes back to the original characters |
| `unreadable[].r` | The short reason, one of the fixed set in `formats-and-quirks.md` |
| `unread_pages[]` | Pages inside files that WERE read and indexed but that yielded no characters — a scan inside a typed report. The file counts as read; the page does not. `meta.readable` says nothing about these, so never quote a coverage percentage without `meta.pages_unreadable` beside it |
| `redlined[]` | Files read in FULL whose Word tracked changes are still live. The reverse of `unread_pages`: nothing is missing, and that is the problem — both the old and the new wording are indexed, run together. Counted in `meta.redlined` and never in `meta.pages_unreadable`, which would make the coverage numbers say a fully indexed file could not be searched |

## How passages are cut

Text comes out as blocks: a paragraph in a text file, a paragraph in Word, a page in a
PDF, a row in a CSV. Blocks are joined in order until a passage reaches roughly 1,100
characters, and a passage never spans two documents. A single block longer than about
1,700 characters is split at sentence boundaries, and each piece keeps the block's own
location. Passages do not overlap, so a sentence that straddles a boundary can be missed
by a long phrase search. If a phrase search comes back empty, try the distinctive half
of it.

## The copy inside the browser

`NAME-browser.html` embeds the same `meta`, `docs`, `chunks`, `unreadable`,
`unread_pages`, `redlined` and `skipped` with one deliberate difference: `meta.root` is
removed and `meta.root_display` (the folder's name, not its path) is put in its place. The browser is the file that gets
emailed to a relative or an archivist. A path such as
`/Users/e.hallam/Documents/Family/Legal - do not share/` carries the owner's name and
their folder taxonomy to every recipient, so it stays in the index file the owner keeps.

## Rebuilding

Re-run the same command. The build is deterministic given the same folder: same paths,
same passages, same locations. Add new documents to the folder and rebuild rather than
maintaining two indexes. The old index and browser can be deleted, or kept and dated if
someone needs to show what the archive looked like at a point in time.

## Large archives

Below 20 MB of index the browser embeds it and is a single file. Above that, the browser
is written with a file picker instead: the two files must travel together, and the reader
selects the index file when the page opens. Nothing is uploaded; the file is read locally
by the page. Change the threshold with `--inline-limit-mb` if a single file matters more
than page weight.

**On this path the path is not private.** Stripping `meta.root` protects the browser
because the browser is the file that travels; here there is no embedded copy, and the file
that travels beside it is `NAME-index.json` itself, `meta.root` and all. Whoever receives
the pair receives the full folder path. Say so before the pair is sent, or raise
`--inline-limit-mb` so the index is embedded and the browser travels alone. The build
prints this warning too, on the NOTE line under OUTPUT.
