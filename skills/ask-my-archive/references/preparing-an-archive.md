# Preparing an old archive before indexing it

Half an hour spent here is worth more than any amount of clever searching afterwards.
The goal is not tidiness. It is to raise the share of the material a search can actually
reach, and to know honestly what is still out of reach.

## Run the inventory first, then decide

```bash
"$PY" "$SKILL/scripts/build_index.py" --folder "/path/to/archive" --out . --inventory-only
```

(`$SKILL` and `$PY` are both set by the preflight at the top of `SKILL.md`. It writes
`NAME-inventory.md` and never touches an existing coverage report, index or browser.)

Read both coverage numbers before doing anything else: the files that can be read, and the
pages inside readable files that yielded no text. A born-digital archive at 100% of files
can still have its audited balance sheet sitting in the second column, as a scan inside an
otherwise typed report.

| Coverage | What it usually means | What to do |
|---|---|---|
| Above 90% | A born-digital archive | Index it and move on — after checking the unread-page list, which is where the signed and audited pages hide |
| 60% to 90% | A mixed archive with some scans and some legacy formats | Index it, then work through the unreadable list once |
| Below 60% | Mostly scans, or mostly legacy formats | Fix the biggest category first. Indexing now gives a searchable tool that misses most of the archive, which is worse than knowing it |
| Any figure, with unread pages listed | A typed archive with scanned pages bound into it | OCR those files specifically and rebuild. One page is enough to matter when it is the one somebody asks about |

## The five fixes, in the order they pay

**1. OCR the scans.** Usually the largest single category in any folder with a few years
on it: scanned invoices, signed SOWs, legacy lab reports, anything that arrived as a
photograph of paper. A scanned PDF is a picture of a page; there is no text in it to find.
OCR adds a text layer, leaving the image looking identical. Almost any modern PDF tool does
this, and so does the `pdf` skill if it is installed. On a Mac or a Linux box `ocrmypdf`
does a whole folder unattended, which is the shortest path from a drawer of scans to a
folder this skill can read:

```bash
brew install ocrmypdf            # or: sudo apt install ocrmypdf
mkdir -p ocr-copy
for f in scans/*.pdf; do ocrmypdf --skip-text "$f" "ocr-copy/$(basename "$f")"; done
```

`--skip-text` leaves pages that already carry text alone, so the loop is safe over a mixed
folder. Work on a copy, keep the originals, then re-index and compare the two inventory
numbers. That comparison is your coverage gain — do not quote a figure you have not
measured on this archive.

**2. Convert legacy formats.** `.doc`, `.rtf`, `.wpd`, `.xls`, `.pages` and similar are
reported as unsupported. Open them and save as `.docx`, `.pdf` or `.txt`, keeping the
original alongside. If there are hundreds, convert the ones that matter and accept the
rest as a stated gap rather than a silent one.

**3. Deal with password-protected files.** Save an unlocked copy into the folder. The
indexer never guesses passwords and never will.

**4. Find replacements for damaged files.** A damaged file is usually a bad copy of
something that exists elsewhere, often on an older backup.

**5. Decide about linked folders.** A shortcut or symlink to a folder elsewhere is
reported by name and not followed, so its contents are outside the coverage number. Either
copy the material in, or index that folder as a second archive, or accept it as a stated
gap. Do not leave it unmentioned.

## Emails and messages

Mail exports are their own problem. `.msg` and `.eml` are unsupported. Export a mailbox
or a thread to PDF, one file per thread with the thread subject as the file name, and put
those in the folder. Threads exported as one PDF per thread index far better than one
enormous PDF of everything, because the location shown in a result is then useful.

## Photographs and objects

Photographs, plans and objects with no text will never be searchable by their content.
The move that works is a plain text file beside them, `photographs-box-11.txt`, listing
what each item is and who identified it and when. That file indexes, and it turns
"somewhere in box 11" into a search result. Mark clearly which identifications are
certain and which are somebody's recollection.

## Naming, only where it helps

The indexer does not need any particular naming, but two habits pay off because the file
name is what a reader sees first in a result:

- Put a stated date at the front when the document states one: `2024-03-11-northwind-sow.pdf`.
- Never invent a date to fill the pattern. `undated-note-on-pricing.txt` is honest and
  is exactly how it should be filed. A guessed date in a file name becomes a fact in
  someone's mind within a year.

Folders can be anything. The path is shown with every result, so a folder structure that
means something to the team is worth keeping.

## Before you index someone else's archive

Ask who is allowed to read it. An index and a browser make everything in the folder
findable in one second, including the grievance file, the medical note, the salary sheet
and the unredacted client list nobody was supposed to see. That is the point of the tool
and it is also its main risk. If some material should not be in the searchable set,
move those files out of the folder before indexing rather than relying on nobody
searching for them.

## A reasonable first session

1. Copy the archive. Work on the copy. Never index the only original.
2. Run the inventory. Write both numbers down: files read, and pages that yielded no text.
3. OCR the scans, including the files that read but carry a scanned page. Convert the top
   legacy formats.
4. Run the inventory again and compare both numbers.
5. Build the index and the browser, then run `--dates` and fix what it flags before anyone
   filters or orders by date.
6. Test with three questions the user already knows the answer to. If any of the three
   comes back wrong or empty, find out why before anyone else is shown the tool.
