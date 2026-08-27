# Supported formats, location labels, and why files fail


## Contents

4 sections over 103 lines. Independent — read the one you need.

- [What the indexer reads](#what-the-indexer-reads)
- [Why a file is reported unreadable](#why-a-file-is-reported-unreadable)
- [Files that are not treated as documents at all](#files-that-are-not-treated-as-documents-at-all)
- [Quirks worth knowing](#quirks-worth-knowing)

## What the indexer reads

| Extension | How the text comes out | Location label you will see |
|---|---|---|
| `.txt` `.text` `.md` `.markdown` `.log` | Read directly. A UTF-16 or UTF-32 byte order mark is honoured first, then UTF-8, then Windows-1252, then detected, then Latin-1 | `lines 12-40` |
| `.docx` | Body paragraphs in order, then every table, row by row, cells joined with ` \| ` and prefixed `[table 2, row 3]`. A cell holding several paragraphs keeps them on separate lines, and a table nested inside a cell is read in the row that holds it | `paragraphs 6-9` |
| `.pdf` | pdfplumber page by page. If pdfplumber cannot open the file, pypdf is tried | `page 4`, `pages 4-5` |
| `.csv` `.tsv` | Row by row, cells joined with ` \| `. The delimiter is sniffed for `.csv`. Locations count physical lines, so a record spanning an unterminated quote is labelled with the lines it really occupies | `rows 10-25` |
| `.html` `.htm` `.xhtml` | Visible text only. Script, style and noscript are removed first | `text blocks 5-9` |

Anything else is reported as `unsupported file type` and named in the coverage report.
It is never silently ignored. Common ones in old archives: `.doc` (the pre-2007 Word
format), `.xls`, `.pages`, `.wpd`, `.rtf`, `.msg`, `.eml`, `.tif`, `.jpg`, `.zip`.
Converting them before indexing is covered in `preparing-an-archive.md`.

## Why a file is reported unreadable

Each reason is distinct so the fix is obvious.

| Reason | What it means | What to do |
|---|---|---|
| `empty file` | Zero bytes on disk | Usually a truncated copy. Find the original |
| `unsupported file type` | The extension is not in the table above | Convert it, or accept the gap knowingly |
| `not a valid PDF` | The file is named `.pdf` but does not start with a PDF header | It is something else renamed. Open it and see |
| `no text layer` | A real PDF whose pages contain no extractable text, read by pdfplumber | Scanned images. OCR it, then re-index |
| `PDF reader incomplete` | The same thin result, but pdfplumber is not installed, so only the weaker fallback ran. It may be a scan, or a born-digital PDF the fallback cannot read | Install the readers (the preflight in `SKILL.md`) and re-index before telling anyone the file needs OCR |
| `password-protected` | The PDF is encrypted | Supply an unlocked copy. The indexer never guesses passwords |
| `damaged PDF` | A PDF header but neither reader could parse the body | The file is corrupt. Look for another copy |
| `damaged Word file` | A `.docx` whose zip container will not open | Same |
| `no readable text` | The file opened but every passage was blank | An empty document, or a Word file that is images only |
| `unreadable text encoding` | Fewer than 85% of the sampled characters are text, on **every** decode path, or a byte order mark that will not decode | A binary file with a text extension (a JPEG or a database renamed `.txt` is the usual case), or an unusual legacy encoding. Windows-1252 maps 251 of 256 byte values, so this test, not the decode itself, is what keeps binary out of the index |
| `file larger than the size limit` | Above `--max-file-mb`, default 20 MB | Raise the limit deliberately, or split the file |
| `cannot open file` | The operating system refused | A permissions problem or a broken link |
| `not a valid Word file` | Named `.docx` but does not start with a zip header | It is something else renamed. Open it and see |
| `damaged delimited file` | A `.csv` or `.tsv` the CSV reader could not parse | Usually a stray quotation mark. Open it in a spreadsheet and re-save |
| `damaged HTML file` | The page could not be parsed at all | Look for another copy, or save it as PDF or text |
| `too large to process in memory` | Under the size limit but still exhausted memory | Split the file |
| `Word support unavailable` | python-docx is missing from this environment | Install it, then re-index |
| `HTML support unavailable` | beautifulsoup4 is missing from this environment | Install it, then re-index |
| `unexpected extraction error` | A failure none of the above describes; the detail column names it | Report the detail line as written. Do not guess at the cause |

## Files that are not treated as documents at all

`.DS_Store`, `Thumbs.db`, `desktop.ini`, files beginning with `.` or `._` or `~$`, and
anything inside `.git`, `__MACOSX`, `__pycache__`, `.svn`, `node_modules`, `.idea` or
`.Trash`. These are counted and reported separately so the arithmetic still closes:
files found = documents considered + items set aside, and documents considered = read +
unreadable.

**Symbolic links to folders are not followed**, because following them can loop and can
walk out of the folder the user named. A linked folder is not silently dropped: it is
listed by name, with its target, under *Linked folders that were not followed* in the
coverage report and in the browser's coverage table, and it is counted in `meta.links`.
Its contents are not in the coverage denominator and are not searchable. If the user
wants that material, index the real folder as a second archive.

## Quirks worth knowing

**A PDF that is half scanned.** If a PDF has one typed page and forty scanned ones, the
typed page indexes and the forty are not searchable. Every one of those pages is reported
by file and page number under *Pages that could not be read* in the coverage report, in
the browser's coverage table, and on the `UNREAD PAGES` line of the build output, and is
counted in `meta.pages_unreadable`. The file still counts as read, because it was; the
pages do not. Never quote the file percentage without the page count beside it. The fix is
OCR and a rebuild — nothing here recovers the text.

Passages are never merged across such a gap either: two short pages either side of an
unread one stay two passages, `page 1` and `page 3`, rather than becoming one labelled
`pages 1-3`, which would claim a reader can find that text on a page nothing was read
from.

**Word tracked changes are indexed on both sides, run together.** The indexer reads the
runs nested inside tracked insertions and deletions as well as the ones sitting directly in
the paragraph, so a document with changes still live keeps the deleted text *and* its
replacement — in the same passage, with nothing between them. A fee clause redlined from
0.85% to 1.35% indexes as "The annual fee shall be 0.85%1.35%", and that figure quoted word
for word is two figures, not one. Watch for a merged number, not for missing text. This
holds inside tables as well as in body paragraphs, which is where it matters most: a rate,
a price or a date is usually in a table, and a cell is read on exactly the same terms as a
paragraph, so a redlined figure in one comes out merged rather than missing. Every
such file is named under *Documents with live tracked changes* in the coverage report, and
the warning is repeated on every search hit from it. Accept or reject all changes in Word
and save a clean copy into the folder before quoting anything from a redlined document.
Comments are not indexed either.

**PDF columns and tables.** pdfplumber reads a two-column page in the order the text was
laid down, which is often left column then right column, and sometimes interleaved. A
passage from a columned PDF can read strangely. The location is still correct.

**Headers and footers repeated on every page.** These are indexed on every page and can
crowd search results. Searching for a phrase from the body rather than the letterhead
avoids it.

**Encoding.** Documents typed in the 1990s are often Windows-1252. The indexer handles
that. UTF-16 — what Notepad calls "Unicode", and what many SQL Server and 1990s Windows
exports produce — is detected from its byte order mark, or from a run of NUL bytes when
the mark is missing. Without that check a UTF-16 file decodes as Windows-1252, every
em dash and curly apostrophe becomes a space, and the mangled text is then presented as
verbatim, which is worse than refusing the file.

**Numbers that look like dates.** A date is read only from `2019-03-04`, from
`03/05/1998` with slashes and a four-digit year, or from a written month such as
`4 June 2003`. A dotted number is never a date: `Clause 3.4.19 of the head lease` and
`Invoice reference 12.4.97` are clause and reference numbers, and reading them as dates
produced confident, entirely invented document dates. A slash-separated numeric date
whose first two components are both 1-12 and differ is marked `ambiguous`, with both
readings kept, because nothing in the text says which convention the writer used.

**A date more than a year ahead is not read as a document date.** A document is not dated
by the year its lease expires or its policy takes effect, so anything beyond next year is
discarded and nothing is recorded in its place. A file whose opening text reads *Policy
effective 1 January 2030* therefore carries no date at all and is listed by `--dates` under
NO DATE READ FROM THE OPENING TEXT, and counted in the coverage report as a document with no
date read from its opening text. That is a statement about what was read, not a statement
that the document names no date. Open a document before telling anyone it is undated.

**Dates need python-dateutil.** Without it no date is read from any document, every file
falls back to `file timestamp only`, and the build prints a WARNING line saying so. If that
line appears, install the readers and rebuild before anyone filters or sorts by date.

**Dates.** Only the first 900 characters of a document are scanned for a date, because
that is where letters, memos and minutes state theirs. A date deeper in the body is not
read at all, which prevents a 1998 letter that mentions 1961 from being filed as a 1961
document. The trade is that in a very short document the opening 900 characters can be
the whole thing, so a date mentioned in passing may be picked up. That is why the label
reads `stated in opening text` rather than "the date of this document", and why a
document containing two dates near the top is marked `conflicting` with both kept rather
than being silently resolved. Check the dates on short documents before building any
chronology from them.
