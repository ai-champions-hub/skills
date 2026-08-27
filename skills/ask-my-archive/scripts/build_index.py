#!/usr/bin/env python3
"""Index a folder of documents and emit a self-contained HTML browser over it.

Inventories the folder first, extracts text from the formats it can read, records
where in the file each passage came from, and reports every file it could NOT read
with the reason. Writes three files: a portable JSON index, a coverage report, and
a single HTML file that searches the archive offline.

Nothing is uploaded and nothing leaves the machine. No network access is used.

Run with --verify for a self-test that builds a fixture archive and checks the
result. Every failure exits non-zero with one line on stderr.
"""

import argparse
import contextlib
import csv
import importlib.util
import io
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path

# PDF libraries chatter on damaged files ("EOF marker not found") and pypdf raises a
# CryptographyDeprecationWarning on import. Only this script's own output should reach
# the model's context, and every real problem is reported by file name instead.
warnings.filterwarnings("ignore")
for _noisy in ("pdfminer", "pdfminer.pdfpage", "pdfminer.pdfdocument", "pdfminer.pdfparser",
               "pdfplumber", "pypdf", "PIL"):
    logging.getLogger(_noisy).setLevel(logging.ERROR)

SKILL_ROOT = Path(__file__).resolve().parent.parent
THIS_SCRIPT = Path(__file__).resolve()
sys.dont_write_bytecode = True          # never write into the skill folder
sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import browser_assets
except ImportError:  # pragma: no cover
    sys.stderr.write("Cannot import browser_assets.py; it must sit beside build_index.py "
                     "in the skill's scripts/ folder.\n")
    raise SystemExit(2)

SCHEMA = "ask-my-archive/1"
TEXT_EXT = {".txt", ".text", ".md", ".markdown", ".log"}
HTML_EXT = {".html", ".htm", ".xhtml"}
CSV_EXT = {".csv", ".tsv"}
DOCX_EXT = {".docx"}
PDF_EXT = {".pdf"}
SUPPORTED = TEXT_EXT | HTML_EXT | CSV_EXT | DOCX_EXT | PDF_EXT

SYSTEM_NAMES = {".ds_store", "thumbs.db", "desktop.ini", "icon\r", ".localized"}
SYSTEM_DIRS = {".git", "__macosx", "__pycache__", ".svn", "node_modules", ".idea", ".trash"}

TARGET_CHARS = 1100
HARD_CHARS = 1700


class Unreadable(Exception):
    """A file that exists but cannot be turned into text. Carries a short reason."""

    def __init__(self, reason, detail=""):
        Exception.__init__(self, reason)
        self.reason = reason
        self.detail = detail


def die(msg, code=2):
    sys.stderr.write(msg.rstrip() + "\n")
    raise SystemExit(code)


# ---------------------------------------------------------------------------
# decoding
# ---------------------------------------------------------------------------

PRINTABLE_FLOOR = 0.85
SAMPLE_CHARS = 20000


def _accept(text, enc):
    """Gate EVERY decode path on printability, not just the latin-1 fallback.

    cp1252 maps 251 of 256 byte values, so a JPEG renamed .txt used to decode
    'successfully' and be indexed as a document. A binary file must fail loudly.
    """
    if not text:
        return text, enc
    sample = text[:SAMPLE_CHARS]
    printable = sum(1 for ch in sample
                    if ch in "\n\t\r" or unicodedata.category(ch)[0] in "LNPZS")
    ratio = printable / float(len(sample))
    if ratio < PRINTABLE_FLOOR:
        raise Unreadable("unreadable text encoding",
                         "only %.0f%% of the sampled characters are text; this looks like a "
                         "binary file with a text extension" % (100.0 * ratio))
    return text, enc


def decode_bytes(raw, path):
    # A byte order mark is decisive. UTF-16 is a NUL after every ASCII character and
    # \x00 is a valid cp1252 code point, so without this check UTF-16 files decoded as
    # cp1252, lost every non-ASCII character, and were then presented as verbatim.
    for bom, enc in ((b"\xff\xfe\x00\x00", "utf-32"), (b"\x00\x00\xfe\xff", "utf-32"),
                     (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if raw.startswith(bom):
            try:
                return _accept(raw.decode(enc), enc)
            except UnicodeDecodeError:
                raise Unreadable("unreadable text encoding",
                                 "the file carries a %s byte order mark but will not decode "
                                 "as %s" % (enc, enc))
    head = raw[:400]
    if head.count(b"\x00") > len(head) // 4:      # BOM-less UTF-16
        try:
            return _accept(raw.decode("utf-16"), "utf-16")
        except UnicodeDecodeError:
            pass
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            decoded = raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
        return _accept(decoded, enc)
    try:
        import chardet
        guess = chardet.detect(raw[:200000])
        enc = guess.get("encoding")
        if enc and (guess.get("confidence") or 0) >= 0.6:
            return _accept(raw.decode(enc, errors="replace"), enc)
    except Unreadable:
        raise
    except Exception:
        pass
    text = raw.decode("latin-1", errors="replace")
    bad = text.count("�")
    if len(text) and bad / float(len(text)) > 0.10:
        raise Unreadable("unreadable text encoding",
                         "%d of %d characters could not be decoded" % (bad, len(text)))
    return _accept(text, "latin-1")


def clean(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = "".join(ch for ch in text
                   if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    return text


# ---------------------------------------------------------------------------
# extraction: each returns a list of blocks {n0, n1, kind, text}
# ---------------------------------------------------------------------------

def blocks_from_lines(text):
    lines = clean(text).split("\n")
    out, buf, start = [], [], None
    for i, line in enumerate(lines, start=1):
        if line.strip():
            if start is None:
                start = i
            buf.append(line.rstrip())
        elif buf:
            out.append({"n0": start, "n1": i - 1, "kind": "line", "text": "\n".join(buf)})
            buf, start = [], None
    if buf:
        out.append({"n0": start, "n1": len(lines), "kind": "line", "text": "\n".join(buf)})
    return out


def extract_text(path):
    raw = path.read_bytes()
    text, enc = decode_bytes(raw, path)
    blocks = blocks_from_lines(text)
    if not blocks:
        raise Unreadable("no readable text", "the file contains no non-blank lines")
    return blocks, {"encoding": enc}


def extract_html(path):
    raw = path.read_bytes()
    text, enc = decode_bytes(raw, path)
    # The import sits outside the parse try on purpose, and reports itself the way
    # the Word path does. A missing parser is an environment problem, not a damaged
    # file; saying "damaged HTML file" sends the user off to fix a document that was
    # never broken, and hides the one thing that would actually fix it.
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        raise Unreadable("HTML support unavailable", "beautifulsoup4 is not installed")
    try:
        try:
            soup = BeautifulSoup(text, "lxml")
        except Exception:
            soup = BeautifulSoup(text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        plain = soup.get_text("\n")
    except Exception as exc:
        raise Unreadable("damaged HTML file", str(exc)[:120])
    raw_blocks = blocks_from_lines(plain)
    if not raw_blocks:
        raise Unreadable("no readable text", "the page has no text outside its markup")
    out = []
    for i, b in enumerate(raw_blocks, start=1):
        out.append({"n0": i, "n1": i, "kind": "text block", "text": b["text"]})
    return out, {"encoding": enc}


def extract_csv(path):
    raw = path.read_bytes()
    text, enc = decode_bytes(raw, path)
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        sample = text[:4096]
        if path.suffix.lower() != ".tsv":
            delim = csv.Sniffer().sniff(sample, delimiters=",;|\t").delimiter
    except Exception:
        pass
    out = []
    try:
        reader = csv.reader(io.StringIO(clean(text)), delimiter=delim)
        # reader.line_num counts PHYSICAL lines. An unterminated quote pulls several
        # source lines into one record, so counting records mislabels the location and
        # sends a reader to the wrong line of the file.
        prev = 0
        for row in reader:
            cells = [c.strip() for c in row if c is not None and c.strip()]
            if cells:
                out.append({"n0": prev + 1, "n1": max(prev + 1, reader.line_num),
                            "kind": "row", "text": " | ".join(cells)})
            prev = reader.line_num
    except csv.Error as exc:
        raise Unreadable("damaged delimited file", str(exc)[:120])
    if not out:
        raise Unreadable("no readable text", "the file has no non-empty rows")
    return out, {"encoding": enc, "delimiter": delim}



_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"


def _mc_resolve(el):
    """The one branch of an mc:AlternateContent worth reading, or the element unchanged.

    Word writes a text box, a chart, a shape with a caption and several other objects TWICE:
    once under mc:Choice, for a reader that understands the newer markup, and once under
    mc:Fallback, for one that does not. Both copies carry the same w:t runs. A walk that
    descends into everything therefore puts the same sentence into the passage twice, run
    together with no space -- "RENEWAL NOTICE 90 DAYSRENEWAL NOTICE 90 DAYS" -- under a heading
    that tells the reader the passage is verbatim and safe to quote. Reading one branch is what
    the markup-compatibility rules say to do and is the only way the passage stays true.

    Returns None when an mc:AlternateContent holds neither branch, which callers treat as
    nothing to read.
    """
    if el.tag == _MC + "AlternateContent":
        pick = el.find(_MC + "Choice")
        return pick if pick is not None else el.find(_MC + "Fallback")
    return el


def _runs_text(p_el) -> str:
    """All text under one w:p element, including runs nested in tracked changes.

    Kept apart from _para_text so the table path below reads a cell's paragraphs exactly as the
    body path reads the document's: the promise in references/formats-and-quirks.md is about
    the file, not about which half of it the text sits in.

    A tab and a line break inside a run are separators, and python-docx's own `run.text` turns
    them into "\\t" and "\\n". Dropping them glues two words into one that is in no document --
    an address cell reading "Landlord:<br/>Acme Ltd" would be quoted back as "Landlord:Acme Ltd"
    -- and this skill's whole product is a verbatim passage with a location beside it. A w:tab is
    only a separator when it sits in a run: the SAME tag inside w:pPr/w:tabs is a tab STOP
    declaration, and counting those would insert a tab that nobody typed. The walk is explicit
    rather than an lxml .iter() so that an mc:AlternateContent can be entered once instead of
    once per branch; see _mc_resolve.
    """
    from docx.oxml.ns import qn
    t_tags = (qn("w:t"), qn("w:delText"))
    r_tag, tab_tag = qn("w:r"), qn("w:tab")
    brk_tags = (qn("w:br"), qn("w:cr"))
    parts = []

    def walk(node, in_run):
        tag = node.tag
        if not isinstance(tag, str):
            return                      # an XML comment or a processing instruction
        if tag in t_tags:
            parts.append(node.text or "")
            return
        if in_run:
            if tag == tab_tag:
                parts.append("\t")
                return
            if tag in brk_tags:
                parts.append("\n")
                return
        if tag == _MC + "AlternateContent":
            pick = _mc_resolve(node)
            if pick is not None:
                walk(pick, in_run)
            return
        for child in node:
            walk(child, tag == r_tag)

    walk(p_el, False)
    return "".join(parts)


def _para_text(para) -> str:
    """All text in a paragraph, including runs nested in tracked changes.

    python-docx's `para.text` returns only w:r elements that are DIRECT children of w:p. Runs
    inside w:ins (insertions) and w:del (deletions) are not, so on a redlined file every tracked
    edit vanishes with no error and no non-zero exit -- a fee clause reads "The annual fee shall
    be , payable quarterly" and the file still counts as fully read.

    Ported from document-contradiction-scan/scripts/align_documents.py on 9 Aug 2026, where it was
    written and tested. It was found here by asking which OTHER skills eat the same input, a
    question no per-skill review round had ever asked.
    """
    return _runs_text(para._p)


def _cell_text(tc) -> str:
    """All text in one table cell (a w:tc element), on the same terms as a body paragraph.

    python-docx's `cell.text` joins `para.text` over the cell's own paragraphs, so it drops
    tracked insertions and deletions exactly as `para.text` does -- and tables are where fees,
    prices, dates and rates live, so the tracked-changes promise failed in the one place it
    matters most. A fee redlined from 0.85% to 1.35% inside a rate table was in no passage at
    all: no error, no non-zero exit, and the file still counted as fully read.

    Two further things. A cell holding several paragraphs is read paragraph by paragraph and the
    lines are kept, as `cell.text` also does -- but every one of those paragraphs now keeps its
    tracked runs, not just the first. And a table NESTED inside a cell is unreachable from
    doc.tables, which lists only the tables that are direct children of the body: its rows are
    read here, in the cell that holds them, joined like any other row.
    """
    from docx.oxml.ns import qn
    parts = []
    for child in tc.iterchildren():
        if child.tag == qn("w:p"):
            parts.append(_runs_text(child))
        elif child.tag == qn("w:tbl"):
            for tr in child.findall(qn("w:tr")):
                cells = [t for t in (_cell_text(c).strip() for c in tr.findall(qn("w:tc"))) if t]
                if cells:
                    parts.append(" | ".join(cells))
        else:
            # A content control or another wrapper around block content. Take the paragraphs
            # inside it rather than dropping the cell's text on the floor -- but only down one
            # branch of an mc:AlternateContent, which holds the same paragraphs twice.
            for p_el in _block_paragraphs(child):
                parts.append(_runs_text(p_el))
    return "\n".join(p for p in parts if p.strip())


def _block_paragraphs(el):
    """Every w:p under a block-level wrapper, entering an mc:AlternateContent only once.

    Stops at a w:p rather than descending through it: the runs inside that paragraph, including
    any text box nested in one of them, are _runs_text's job, and yielding them again here would
    put the same words in the cell twice.
    """
    from docx.oxml.ns import qn
    el = _mc_resolve(el)
    if el is None or not isinstance(el.tag, str):
        return
    if el.tag == qn("w:p"):
        yield el
        return
    for child in el:
        for p_el in _block_paragraphs(child):
            yield p_el


def _has_revisions(document) -> bool:
    """True if the document carries tracked insertions or deletions."""
    from docx.oxml.ns import qn
    body = document.element.body
    return bool(body.findall(".//" + qn("w:ins")) or body.findall(".//" + qn("w:del")))

def extract_docx(path):
    if path.read_bytes()[:2] != b"PK":
        raise Unreadable("not a valid Word file", "the file does not start with a zip header")
    try:
        import docx
    except ImportError:
        raise Unreadable("Word support unavailable", "python-docx is not installed")
    try:
        doc = docx.Document(str(path))
    except Exception as exc:
        name = type(exc).__name__
        if name == "PackageNotFoundError":
            raise Unreadable("damaged Word file",
                             "the .docx container is not a readable Word package")
        raise Unreadable("damaged Word file", name + ": " + str(exc)[:100])
    out, n = [], 0
    redlined = _has_revisions(doc)
    for para in doc.paragraphs:
        n += 1
        t = _para_text(para).strip()
        if t:
            out.append({"n0": n, "n1": n, "kind": "paragraph", "text": t})
    for ti, table in enumerate(doc.tables, start=1):
        for ri, row in enumerate(table.rows, start=1):
            cells = [t for t in (_cell_text(c._tc).strip() for c in row.cells) if t]
            if cells:
                n += 1
                out.append({"n0": n, "n1": n, "kind": "paragraph",
                            "text": "[table %d, row %d] " % (ti, ri) + " | ".join(cells)})
    if not out:
        raise Unreadable("no readable text",
                         "the document has no text; its content may be images only")
    return out, {"redlined": redlined}


def extract_pdf(path):
    head = path.read_bytes()[:1024]
    if not head.lstrip()[:5] == b"%PDF-":
        raise Unreadable("not a valid PDF", "the file does not start with a PDF header")

    encrypted = False
    try:
        import pypdf
        reader = pypdf.PdfReader(str(path))
        if getattr(reader, "is_encrypted", False):
            encrypted = True
            try:
                if reader.decrypt("") in (0, False):
                    raise Unreadable("password-protected",
                                     "the PDF is encrypted and no password was supplied")
                encrypted = False
            except Unreadable:
                raise
            except Exception:
                raise Unreadable("password-protected",
                                 "the PDF is encrypted and no password was supplied")
    except Unreadable:
        raise
    except Exception:
        pass

    pages, err = [], None
    noise = io.StringIO()
    # Whether the better reader exists at all. Without this the fallback's thin result was
    # reported as "this looks like scanned images and needs OCR" -- a confident wrong
    # diagnosis on a born-digital PDF, sending the user off to OCR a file nobody scanned.
    plumber = importlib.util.find_spec("pdfplumber") is not None
    try:
        import pdfplumber
        # Anything the PDF stack prints is captured and attributed to THIS file rather
        # than appearing as two bare lines that look like a crash.
        with contextlib.redirect_stderr(noise):
            with pdfplumber.open(str(path)) as pdf:
                for page in pdf.pages:
                    pages.append(page.extract_text() or "")
    except Exception as exc:
        err = type(exc).__name__ + ": " + str(exc)[:100]
        chatter = " ".join(noise.getvalue().split())[:80]
        if chatter:
            err += " (" + chatter + ")"
        pages = []
        try:
            import pypdf
            with contextlib.redirect_stderr(io.StringIO()):
                reader = pypdf.PdfReader(str(path))
                for page in reader.pages:
                    pages.append(page.extract_text() or "")
            err = None
        except Exception as exc2:
            err = err or (type(exc2).__name__ + ": " + str(exc2)[:100])
    if err is not None and not pages:
        raise Unreadable("damaged PDF", err)
    if not pages:
        raise Unreadable("damaged PDF", "the file reports no pages")

    total = sum(len(re.sub(r"\s+", "", p or "")) for p in pages)
    if total < 32 or total < 12 * len(pages):
        if not plumber:
            raise Unreadable(
                "PDF reader incomplete",
                "%d page(s), %d characters of text, from the fallback reader only: "
                "pdfplumber is not installed here. This may be a scan, or it may be a text "
                "PDF the fallback cannot read. Install pdfplumber and re-index before "
                "telling anyone this file needs OCR" % (len(pages), total))
        raise Unreadable(
            "no text layer",
            "%d page(s), %d characters of text; this looks like scanned images and needs OCR"
            % (len(pages), total))

    out, blank = [], []
    for i, ptext in enumerate(pages, start=1):
        ptext = clean(ptext or "").strip()
        if ptext:
            out.append({"n0": i, "n1": i, "kind": "page", "text": ptext})
        else:
            # A page that yields nothing inside a file that opened cleanly. The file is
            # readable; this page is not, and it used to disappear without a trace: the
            # coverage report said 100% while a scanned balance sheet inside a typed
            # report was absent from the index. Carry it out by page number.
            blank.append(i)
    if not out:
        raise Unreadable(
            "no text layer" if plumber else "PDF reader incomplete",
            "%d page(s) with no extractable text%s"
            % (len(pages), "" if plumber else "; pdfplumber is not installed here, so this "
                                              "may be a text PDF the fallback cannot read"))
    return out, {"pages": len(pages), "encrypted_then_opened": encrypted,
                 "blank_pages": blank}


def extract(path):
    ext = path.suffix.lower()
    if ext in TEXT_EXT:
        return extract_text(path)
    if ext in HTML_EXT:
        return extract_html(path)
    if ext in CSV_EXT:
        return extract_csv(path)
    if ext in DOCX_EXT:
        return extract_docx(path)
    if ext in PDF_EXT:
        return extract_pdf(path)
    raise Unreadable("unsupported file type",
                     "%s files are not read by this indexer" % (ext or "extensionless"))


# ---------------------------------------------------------------------------
# chunking
# ---------------------------------------------------------------------------

PLURAL = {"line": "lines", "page": "pages", "paragraph": "paragraphs",
          "row": "rows", "text block": "text blocks"}


def location_label(kind, n0, n1):
    if n1 > n0:
        return "%s %d-%d" % (PLURAL.get(kind, kind + "s"), n0, n1)
    return "%s %d" % (kind, n0)


def split_long(text):
    """Cut an over-long block into passages, keeping the separator that was there.

    `(?<=[.!?])\\s+` matches a single newline, and the old code rejoined every piece with
    a space. Every heading inside a long block was therefore glued to the sentence above
    it: the side letter read "...agrees with the Investor as follows. 1. Reduced
    Management Fee Notwithstanding Section 5.1..." on one line where the page a recipient
    is holding has three. Quoted word for word into a letter, that is a run-on that does
    not match the document. The separator is captured and put back.
    """
    parts, buf, glue = [], "", ""
    toks = re.split(r"((?<=[.!?])\s+|\n{2,})", text)
    for i, tok in enumerate(toks):
        if i % 2:                                   # the separator that split the pair
            nl = tok.count("\n")
            glue = "\n\n" if nl > 1 else ("\n" if nl == 1 else " ")
            continue
        if not tok:
            continue
        if len(buf) + len(tok) + 1 > HARD_CHARS and buf:
            parts.append(buf.strip())
            buf = tok
        else:
            buf = (buf + glue + tok) if buf else tok
        while len(buf) > HARD_CHARS:
            parts.append(buf[:HARD_CHARS].strip())
            buf = buf[HARD_CHARS:]
    if buf.strip():
        parts.append(buf.strip())
    return parts


def chunk_blocks(blocks):
    chunks = []
    buf, n0, n1, kind = "", None, None, None
    for b in blocks:
        if len(b["text"]) > HARD_CHARS:
            if buf:
                chunks.append({"loc": location_label(kind, n0, n1), "text": buf})
                buf, n0, n1, kind = "", None, None, None
            for part in split_long(b["text"]):
                chunks.append({"loc": location_label(b["kind"], b["n0"], b["n1"]), "text": part})
            continue
        # Two short pages with a page between them that yielded nothing used to be joined
        # into one passage labelled "pages 1-3", a location that asserts a reader can find
        # this text across a page nothing was ever read from. Never span a gap in pages.
        gap = (buf and b["kind"] == "page" and n1 is not None and b["n0"] != n1 + 1)
        if buf and (gap or len(buf) + len(b["text"]) + 2 > TARGET_CHARS):
            chunks.append({"loc": location_label(kind, n0, n1), "text": buf})
            buf, n0, n1, kind = "", None, None, None
        if not buf:
            n0, kind = b["n0"], b["kind"]
        n1 = b["n1"]
        buf = (buf + "\n" + b["text"]) if buf else b["text"]
    if buf:
        chunks.append({"loc": location_label(kind, n0, n1), "text": buf})
    return [c for c in chunks if c["text"].strip()]


# ---------------------------------------------------------------------------
# dates: read only what the document states, never guess
# ---------------------------------------------------------------------------

MONTHS = ("january|february|march|april|may|june|july|august|september|october|"
          "november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec")
# A dotted separator and a two-digit year turn clause numbers and reference numbers
# into dates: "Clause 3.4.19 of the head lease" became 2019-03-04 marked `stated`.
# Only a slash-separated, four-digit-year numeric date is read as a date.
NUMERIC_DMY = re.compile(r"\b(\d{1,2})/(\d{1,2})/((?:19|20)\d{2})\b")
DATE_PATTERNS = [
    re.compile(r"\b(?:19|20)\d{2}-\d{1,2}-\d{1,2}\b"),
    NUMERIC_DMY,
    re.compile(r"\b(?:%s)\.?\s+\d{1,2},?\s+(?:19|20)\d{2}\b" % MONTHS, re.I),
    re.compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:%s)\.?,?\s+(?:19|20)\d{2}\b" % MONTHS, re.I),
]


_NO_DATEUTIL_SAID = False


def find_dates(head_text):
    """Dates literally written in the opening text, as (iso, alternate_reading).

    alternate_reading is set only for a slash-separated numeric date whose first two
    components are both 1-12 and differ: 03/05/1998 is 3 May in a British letter and
    5 March in an American one, and nothing in the text says which. The reading is not
    silently chosen; both are carried and the document is marked ambiguous.
    """
    try:
        from dateutil import parser as dparser
    except ImportError:
        # Returning [] in silence switched a third of this skill off without a word: every
        # document came back "file timestamp only", --dates had nothing to flag, and the
        # coverage report agreed with itself. Say it, once, loudly.
        global _NO_DATEUTIL_SAID
        if not _NO_DATEUTIL_SAID:
            _NO_DATEUTIL_SAID = True
            sys.stderr.write(
                "WARNING: python-dateutil is not installed, so NO document dates are being "
                "read at all. Every document will be reported as 'file timestamp only', "
                "--dates will have nothing to check, and the date filter will match nothing. "
                "Install it and rebuild before anyone filters or sorts by date.\n")
        return []
    found, seen = [], set()
    upper = datetime.now().year + 1
    for pat in DATE_PATTERNS:
        for m in pat.finditer(head_text):
            frag = m.group(0)
            readings = []
            # Only a slash-separated numeric date is genuinely two-way. An ISO date or a
            # named month says which component is the day, so the day-first reading is not
            # a reading of it at all: 1994-03-02 is 2 March, never 3 February.
            for dayfirst in ((False, True) if pat is NUMERIC_DMY else (False,)):
                try:
                    dt = dparser.parse(frag, dayfirst=dayfirst, fuzzy=False)
                except (ValueError, OverflowError, TypeError):
                    continue
                if not (1400 <= dt.year <= upper):
                    continue
                iso = dt.date().isoformat()
                if iso not in readings:
                    readings.append(iso)
            if not readings:
                continue
            ambiguous = (pat is NUMERIC_DMY and len(readings) == 2
                         and 1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 12
                         and m.group(1).lstrip("0") != m.group(2).lstrip("0"))
            readings.sort()
            primary = readings[0]
            if primary in seen:
                continue
            seen.add(primary)
            found.append((primary, readings[1] if ambiguous else None))
    return sorted(found)


def date_record(blocks, path):
    head = "\n".join(b["text"] for b in blocks)[:900]
    entries = find_dates(head)
    stat_iso = datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()
    if not entries:
        return {"cd": None, "ds": "file timestamp only", "dl": [], "fm": stat_iso}
    if len(entries) == 1:
        iso, alt = entries[0]
        if alt:
            return {"cd": iso, "ds": "ambiguous", "dl": sorted([iso, alt]), "fm": stat_iso}
        return {"cd": iso, "ds": "stated", "dl": [iso], "fm": stat_iso}
    every = []
    for iso, alt in entries:
        every.append(iso)
        if alt:
            every.append(alt)
    every = sorted(set(every))
    return {"cd": every[0], "ds": "conflicting", "dl": every, "fm": stat_iso}


def sort_date(doc):
    """The only date certain enough to put a document in a sequence, or None.

    A conflicting or ambiguous date is not a date the document asserts about itself, so
    it never orders anything. Ordering by the earliest of several stated dates once put a
    GP's reply five days before the letter it answered, and filed a manager letter dated
    24 July 2025 under the 2024 period end it happened to mention. A date set by hand with
    --set-date does order, because a person opened the file and said so.
    """
    if doc.get("sb"):
        return doc["sb"]
    if doc.get("ds") == "stated":
        return doc.get("cd")
    return None


def stated_dates(doc):
    """Every date this document carries, for matching against a range.

    A document matches a date range if ANY date it states falls inside it. Filtering on
    one chosen date dropped 9 of 12 documents from a range that should have matched most
    of them, including a July 2025 letter filed under a 2024 period end.
    """
    out = list(doc.get("dl") or ([doc["cd"]] if doc.get("cd") else []))
    if doc.get("sb") and doc["sb"] not in out:
        out.append(doc["sb"])
    return sorted(out)


# ---------------------------------------------------------------------------
# walking and building
# ---------------------------------------------------------------------------

def walk(folder):
    files, skipped = [], []
    for root, dirnames, filenames in os.walk(str(folder)):
        dirnames[:] = [d for d in dirnames
                       if d.lower() not in SYSTEM_DIRS and not d.startswith(".")]
        # os.walk does not follow symlinked directories, and used to leave them out of
        # every count as well: a linked folder simply vanished from the archive. Record
        # it by name so the arithmetic still closes and the user can decide.
        for d in list(dirnames):
            dp = Path(root) / d
            if dp.is_symlink():
                dirnames.remove(d)
                try:
                    target = os.readlink(str(dp))
                except OSError:
                    target = "unknown target"
                skipped.append({"p": dp.relative_to(folder).as_posix(),
                                "r": "symbolic link to a folder, not followed",
                                "d": "points at %s; index that folder directly if you want it"
                                     % target})
        for name in sorted(filenames):
            p = Path(root) / name
            rel = p.relative_to(folder).as_posix()
            if name.lower() in SYSTEM_NAMES or name.startswith("._") or name.startswith("~$"):
                skipped.append({"p": rel, "r": "system file"})
            elif name.startswith("."):
                skipped.append({"p": rel, "r": "hidden file"})
            else:
                files.append(p)
    return sorted(files), skipped


def build(folder, name, max_file_mb, progress=True):
    files, skipped = walk(folder)
    if not files and not skipped:
        die("The folder %s contains no files at all. Point the indexer at the folder that "
            "holds the documents." % folder)
    if not files:
        die("Every file in %s is a system or hidden file. There is nothing to index."
            % folder)

    docs, chunks, unreadable, unread_pages, redlined = [], [], [], [], []
    limit = max_file_mb * 1024 * 1024
    for i, path in enumerate(files, start=1):
        if progress and i % 100 == 0:
            sys.stderr.write("  ... inventoried %d of %d files\n" % (i, len(files)))
            sys.stderr.flush()
        rel = path.relative_to(folder).as_posix()
        try:
            size = path.stat().st_size
        except OSError as exc:
            unreadable.append({"p": rel, "r": "cannot open file", "d": str(exc)[:120]})
            continue
        if size == 0:
            unreadable.append({"p": rel, "r": "empty file", "d": "0 bytes"})
            continue
        if size > limit:
            unreadable.append({"p": rel, "r": "file larger than the size limit",
                               "d": "%.1f MB, limit %d MB" % (size / 1048576.0, max_file_mb)})
            continue
        try:
            blocks, meta = extract(path)
        except Unreadable as exc:
            unreadable.append({"p": rel, "r": exc.reason, "d": exc.detail})
            continue
        except MemoryError:
            unreadable.append({"p": rel, "r": "too large to process in memory",
                               "d": "%.1f MB" % (size / 1048576.0)})
            continue
        except Exception as exc:
            unreadable.append({"p": rel, "r": "unexpected extraction error",
                               "d": type(exc).__name__ + ": " + str(exc)[:100]})
            continue

        cs = chunk_blocks(blocks)
        if not cs:
            unreadable.append({"p": rel, "r": "no readable text",
                               "d": "text was extracted but every passage was blank"})
            continue
        # A redlined .docx is fully indexed -- too fully. It is NOT a page that yielded no
        # text, and filing it as one made meta.pages_unreadable, the coverage headline, the
        # --search header and the browser footer all state something false about a file every
        # word of which IS in the index ("that page cannot be searched" beside a search hit
        # from it). It gets its own list and its own counter.
        if meta.get("redlined"):
            redlined.append(
                {"p": rel, "r": "tracked changes are live in this file",
                 "d": "this .docx still carries tracked insertions and deletions. Both the old "
                      "and the new wording are indexed, side by side in the same passage, so a "
                      "quoted figure here may be two figures run together (a fee shown as "
                      "0.85%1.35% is the before and the after). Accept the changes in Word and "
                      "re-index before quoting anything from it."})
        # A page that produced no characters is NOT covered, however cleanly the file
        # opened. Named here so the coverage report can say which page of which file.
        for n in meta.get("blank_pages") or []:
            unread_pages.append(
                {"p": rel, "loc": "page %d" % n, "r": "no text on this page",
                 "d": "this page yielded no characters. It is blank, or it is an image or "
                      "a scan with no text layer. Nothing on it is indexed and nothing on "
                      "it can be found by searching."})
        did = "d%04d" % (len(docs) + 1)
        dr = date_record(blocks, path)
        for c in cs:
            chunks.append({"i": len(chunks), "d": did, "l": c["loc"], "t": c["text"]})
        docs.append({"id": did, "p": rel, "n": path.name, "e": path.suffix.lower(),
                     "b": size, "c": len(cs), "fm": dr["fm"], "cd": dr["cd"],
                     "ds": dr["ds"], "dl": dr["dl"]})
        if meta.get("redlined"):
            # Carried on the document itself so a passage printed from it can be flagged at
            # the moment it is quoted, and not only in the coverage report nobody re-reads.
            docs[-1]["rl"] = True

    considered = len(docs) + len(unreadable)
    if not docs:
        die("None of the %d document files in %s could be read. Reasons: %s"
            % (considered, folder,
               "; ".join(sorted(set(u["r"] for u in unreadable))) or "unknown"))

    built = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    meta = {
        "name": name,
        "root": str(folder),
        "root_display": Path(folder).name or str(folder),
        "built": built,
        "considered": considered,
        "readable": len(docs),
        "unreadable": len(unreadable),
        "skipped": len(skipped),
        "discovered": considered + len(skipped),
        "chunks": len(chunks),
        "dated": sum(1 for d in docs if d["ds"] == "stated"),
        "conflicting": sum(1 for d in docs if d["ds"] == "conflicting"),
        "ambiguous": sum(1 for d in docs if d["ds"] == "ambiguous"),
        # Set by a person who opened the file. Counted separately from `dated` on
        # purpose: `ds` records what the TEXT states, and overwriting it would destroy
        # the provenance the whole date treatment exists to keep. What has to change is
        # the coverage report, which otherwise keeps telling the reader that only the
        # originally-dated documents can be ordered.
        "hand_set": sum(1 for d in docs if d.get("sb")),
        "undated": sum(1 for d in docs if d["cd"] is None),
        "links": sum(1 for s in skipped if s["r"].startswith("symbolic link")),
        "pages_unreadable": len(unread_pages),
        "files_with_unread_pages": len(set(u["p"] for u in unread_pages)),
        # Read in FULL, and that is the problem: counted here, never in pages_unreadable.
        "redlined": len(redlined),
    }
    return {"schema": SCHEMA, "meta": meta, "docs": docs, "chunks": chunks,
            "unreadable": sorted(unreadable, key=lambda u: u["p"]),
            "unread_pages": sorted(unread_pages, key=lambda u: (u["p"], u["loc"])),
            "redlined": sorted(redlined, key=lambda u: u["p"]),
            "skipped": skipped}


# ---------------------------------------------------------------------------
# outputs
# ---------------------------------------------------------------------------

def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "archive"


def page_sentence(ix):
    """One sentence about pages that yielded nothing, printed wherever the file count is.

    A file count on its own is not coverage. A PDF with one scanned page among typed ones
    opens cleanly, counts as read, and hides a page that no search can ever reach.
    """
    m = ix["meta"]
    n, f = m.get("pages_unreadable", 0), m.get("files_with_unread_pages", 0)
    if not n:
        return "Every page of every file that was read yielded text."
    return ("%d page%s inside %d of those files yielded no text and %s NOT in the index: %s. "
            "%s cannot be searched and nothing on %s can be found here."
            % (n, "" if n == 1 else "s", f, "is" if n == 1 else "are",
               "; ".join("%s %s" % (u["p"], u["loc"]) for u in ix.get("unread_pages", [])[:12])
               + (" and %d more" % (n - 12) if n > 12 else ""),
               "That page" if n == 1 else "Those pages", "it" if n == 1 else "them"))


# Two comment lines that fence off the part of NAME-coverage.md this script writes.
# Step 3 of SKILL.md tells whoever runs this skill to write the prompt-injection sweep into
# that file "under a heading of its own", and step 4 then runs --set-date, which rebuilt the
# whole file from the index: the section the skill insists must reach the deliverable was
# deleted, and the run said only COVERAGE REWRITTEN. Anything outside these two lines is now
# left exactly as it was found. The end marker is matched on its prefix, not the whole line,
# so its wording can be improved without stranding reports an earlier build wrote.
COV_MARK_START = "<!-- ask-my-archive:generated-start -->"
COV_MARK_END_PREFIX = "<!-- ask-my-archive:generated-end"
COV_MARK_END = (COV_MARK_END_PREFIX + ". Write your own sections BELOW this line and they "
                "are kept: --set-date and a rebuild replace only the report above it. -->")


def merge_coverage(existing, generated):
    """Put a freshly generated coverage report back into a file a person has added to.

    Returns (text, kept) where kept counts the non-blank lines of somebody else's writing
    that survived, or None when the existing file carries no markers -- an older build wrote
    it, or they were edited out. There is then no way to tell their writing from this
    script's, so the caller must not overwrite it and must say how to recover.
    """
    # The end marker first, then the LAST start marker before it. Taking the first start
    # marker instead lost everything a person had written between a copy of that line in
    # their own text and the real report -- and the count of kept lines did not show it.
    epos = existing.find(COV_MARK_END_PREFIX)
    if epos < 0:
        return None
    start = existing.rfind(COV_MARK_START, 0, epos)
    if start < 0:
        return None
    eol = existing.find("\n", epos)
    end = len(existing) if eol < 0 else eol + 1
    head, tail = existing[:start], existing[end:]
    kept = sum(1 for line in (head + tail).splitlines() if line.strip())
    return head + generated + tail, kept


def coverage_markdown(ix, inventory_only=False):
    m = ix["meta"]
    pct = 100.0 * m["readable"] / m["considered"] if m["considered"] else 0.0
    links = [s for s in ix.get("skipped", []) if s["r"].startswith("symbolic link")]
    pages = ix.get("unread_pages", [])
    out = []
    if inventory_only:
        out.append("# Inventory (no index built): %s" % m["name"])
    else:
        out.append("# Coverage report: %s" % m["name"])
    out.append("")
    out.append("Folder scanned: `%s`  " % m["root"])
    out.append("Scanned: %s" % m["built"])
    out.append("")
    out.append("| | Files |")
    out.append("|---|---:|")
    out.append("| Found in the folder | %d |" % m["discovered"])
    out.append("| System files, hidden files and linked folders, not treated as documents | %d |"
               % m["skipped"])
    out.append("| **Document files considered** | **%d** |" % m["considered"])
    out.append("| Read and indexed | %d |" % m["readable"])
    out.append("| **Could not be read** | **%d** |" % m["unreadable"])
    out.append("| Pages inside the files that were read which yielded no text | %d |"
               % m.get("pages_unreadable", 0))
    out.append("")
    if inventory_only:
        out.append("**An index over this folder would cover %d of %d document files (%.1f%%), "
                   "and %s** No index has been built. Nothing in the lists below has been "
                   "searched."
                   % (m["readable"], m["considered"], pct,
                      page_sentence(ix)[0].lower() + page_sentence(ix)[1:]))
    else:
        out.append("**This index covers %d of %d document files (%.1f%%), and %s** "
                   "Nothing in the lists below has been searched."
                   % (m["readable"], m["considered"], pct,
                      page_sentence(ix)[0].lower() + page_sentence(ix)[1:]))
    out.append("")
    if links:
        out.append("## Linked folders that were not followed")
        out.append("")
        out.append("These are shortcuts to folders elsewhere. Their contents are **not** in the "
                   "count above and **not** searched. Index the real folder separately if you "
                   "want it.")
        out.append("")
        out.append("| Link | Points at |")
        out.append("|---|---|")
        for s in links:
            out.append("| `%s` | %s |" % (s["p"], (s.get("d") or "").replace("|", "/")))
        out.append("")
    out.append("## Files that could not be read")
    out.append("")
    if ix["unreadable"]:
        out.append("| File | Reason | Detail |")
        out.append("|---|---|---|")
        for u in ix["unreadable"]:
            out.append("| `%s` | %s | %s |" % (u["p"], u["r"], (u.get("d") or "").replace("|", "/")))
    else:
        out.append("Every document file in the folder was read.")
    out.append("")
    out.append("## Pages that could not be read")
    out.append("")
    if pages:
        out.append("These files opened and were indexed, but the pages below produced no "
                   "characters. They are **not** searchable and no result can come from them. "
                   "A page like this is usually a scan or a photograph inside an otherwise "
                   "typed document — an audited statement, a signature page, a plan. OCR the "
                   "file and index it again if the page matters.")
        out.append("")
        out.append("| File | Page | Reason |")
        out.append("|---|---|---|")
        for u in pages:
            out.append("| `%s` | %s | %s |" % (u["p"], u["loc"], u["r"]))
    else:
        out.append("Every page of every file that was read yielded text.")
    out.append("")
    red = ix.get("redlined", [])
    if red:
        # Not a gap in the index, so it does not belong in either section above: the
        # opposite fault, and it has to reach the Markdown deliverable with its detail
        # line, because this file is the one that gets handed over.
        out.append("## Documents with live tracked changes")
        out.append("")
        out.append("These files were read in full and every word of them is searchable. The "
                   "warning is the reverse of the one above: the deleted wording **and** its "
                   "replacement are both in the index, run together in the same passage with "
                   "nothing between them. A fee shown as `0.85%1.35%` is the before and the "
                   "after, not one figure, and a clause may read as two. Accept or reject the "
                   "changes in Word, save a clean copy, and index that before quoting a figure "
                   "or a clause from any file listed here.")
        out.append("")
        out.append("| File | What is live in it | Detail |")
        out.append("|---|---|---|")
        for u in red:
            out.append("| `%s` | %s | %s |"
                       % (u["p"], u["r"], (u.get("d") or "").replace("|", "/")))
        out.append("")
    out.append("## Dates")
    out.append("")
    hand = int(m.get("hand_set") or 0)
    out.append("- %d document(s) state one date in their opening text.%s"
               % (m["dated"],
                  " Only these carry a date certain enough to order a chronology." if not hand else
                  ""))
    if hand:
        # Step 6 tells the user to hand this report over and to say how many documents
        # cannot be placed in order. Before this line existed, doing the work the skill
        # asks for -- opening the ambiguous files and running --set-date -- made the
        # deliverable wrong about its own archive, because the report was written once at
        # build time and never revisited.
        # m["dated"] counts ds == "stated" and hand counts d["sb"], and ONE document can be
        # in both: --set-date on a document whose text already states a date used to add it
        # twice, so a 4-document archive reported 3 placeable + 2 undated. Count the
        # documents that actually have a sort key, which is the definition of placeable.
        placeable = sum(1 for d in ix["docs"] if sort_date(d))
        gained = ", not %d" % m["dated"] if placeable > m["dated"] else ""
        out.append("- %d further document(s) were dated by hand after a person opened the file "
                   "and read the date off the page. Those dates are in the index and on the "
                   "browser chips, and they order a chronology exactly as a stated date does. "
                   "**%d document(s) can now be placed in order**%s. Each hand-set date "
                   "is listed with the date the text states, so the two can always be compared."
                   % (hand, placeable, gained))
        for d in ix["docs"]:
            if d.get("sb"):
                stated = ", ".join(d.get("dl") or []) or "no date"
                out.append("  - `%s` set to %s by hand; the text states %s."
                           % (d["p"], d["sb"], stated))
    # Counted net of anything a person has since settled by hand, so the report does not
    # tell the reader to go and check a file they already checked -- and, more to the
    # point, does not say a document is unplaceable two lines after saying it is placed.
    open_conf = sum(1 for d in ix["docs"] if d["ds"] == "conflicting" and not d.get("sb"))
    open_amb = sum(1 for d in ix["docs"] if d["ds"] == "ambiguous" and not d.get("sb"))
    if open_conf:
        out.append("- %d document(s) state more than one date there and are still unsettled. "
                   "Every date is kept and none is presented as the document's own: a letter "
                   "that names a period end and then its own date states both, and nothing in "
                   "the text says which is which. These are NOT placed in date order and are "
                   "found by every date they state. Check them against the file with `--dates`, "
                   "and fix one with `--set-date`." % open_conf)
    elif m["conflicting"]:
        out.append("- %d document(s) state more than one date in their opening text. All of "
                   "them have been settled by hand and are listed above; every date the text "
                   "states is still kept in the index alongside the one that was chosen."
                   % m["conflicting"])
    amb_total = int(m.get("ambiguous") or 0)
    if open_amb:
        out.append("- %d document(s) state a numeric date such as 03/05/1998 whose day/month "
                   "order cannot be told from the text, and are still unsettled. Both readings "
                   "are kept, the document is marked AMBIGUOUS, and neither reading orders "
                   "anything: an ambiguous date is never used as a sort key, because taking the "
                   "earlier reading once put a reply five days before the letter it answered. "
                   "Open the file, then `--set-date`." % open_amb)
    elif amb_total:
        out.append("- %d document(s) state a numeric date whose day/month order cannot be told "
                   "from the text. All of them have been settled by hand and are listed above; "
                   "both readings are still kept in the index." % amb_total)
    out.append("- %d document(s) carry no date read from their opening text. Their only date is "
               "the file timestamp, which is when the file was last written and is not evidence "
               "of when the document was written. A date more than a year ahead is not read as a "
               "document date, so a document whose opening text states only future dates — a "
               "policy effective in 2030, a lease expiring in 2035 — is counted here too, and "
               "this line does not say that such a document names no date." % m["undated"])
    out.append("")
    out.append("## What this index does not do")
    out.append("")
    out.append("- It does not read images, handwriting, or scanned pages with no text layer. A "
               "file that opened cleanly can still hold such a page; those pages are listed "
               "above under *Pages that could not be read*, and the file percentage above does "
               "not account for them.")
    out.append("- It does not correct, complete or interpret what a document says.")
    out.append("- A search that returns nothing means the indexed text does not contain those "
               "words. It does not mean the archive does not contain the fact.")
    out.append("")
    body = "\n".join(out)
    if inventory_only:
        # The inventory lands under its own file name and nothing ever rewrites it, so a
        # marker promising that writing below it survives would be a promise about a file
        # this script does not touch again.
        return body
    # A folder or file in the archive can be named anything, including a copy of the marker
    # line, and this report quotes those names. Neutralise marker text that arrived from the
    # archive so it cannot fence off part of the generated report and have it preserved as
    # though a person had written it.
    body = body.replace("<!-- ask-my-archive:generated", "<!- - ask-my-archive:generated")
    return "%s\n%s%s\n" % (COV_MARK_START, body, COV_MARK_END)


def script_safe_json(payload):
    """JSON for an inline <script> block, with every character that can steer the HTML
    tokenizer escaped.

    Escaping only `</` is not enough. Under the WHATWG script-data tokenizer a literal
    `<!--` inside a script element enters script-data-escaped and a following `<script`
    enters script-data-double-escaped, where `</script>` no longer closes the element.
    One archived page containing `<!-- <script> ... </script> -->` therefore swallowed
    the rest of the document, including the application JS, and the page rendered blank
    while the build reported success and exited 0.

    \\u003c is valid JSON and decodes back to `<`, so passages stay verbatim.
    """
    return (json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def esc_html(text):
    """Escape a string being substituted into the page's markup, as browser_assets.esc() does.

    Passages are escaped at the tokenizer level by script_safe_json, but __UNREADLINE__ is
    built from archive-controlled text -- a folder named `fee<` holding
    `script><img src=x onerror=alert(1)>.docx` -- and used to be substituted into SHELL raw,
    so that markup executed in the footer of the file that gets emailed onward. The page's
    own JavaScript escapes every value it prints; the substitutions done here did not.
    """
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def browser_payload(ix):
    """The index as the browser sees it. meta.root is deliberately dropped.

    The browser is the file that gets emailed to relatives and archivists; the index is
    the file the owner keeps. A full path such as
    /Users/e.hallam/Documents/Family/Legal - do not share/ carries the user's name and
    their folder taxonomy to every recipient.
    """
    m = dict(ix["meta"])
    m.pop("root", None)
    m["root_display"] = ix["meta"].get("root_display") or Path(ix["meta"]["root"]).name
    return {"meta": m, "docs": ix["docs"], "chunks": ix["chunks"],
            "unreadable": ix["unreadable"], "unread_pages": ix.get("unread_pages", []),
            "redlined": ix.get("redlined", []),
            "skipped": ix.get("skipped", [])}


def emit_html(ix, out_path, sidecar_name, inline):
    m = ix["meta"]
    data = script_safe_json(browser_payload(ix)) if inline else ""
    unread_line = ("%d file(s) in the folder could not be read and are not searched here; "
                   "they are listed under coverage above." % m["unreadable"]) if m["unreadable"] else \
                  "Every document file in the folder was read."
    unread_line += " " + page_sentence(ix)
    # A --name containing a literal __JS__ used to expand the whole application script
    # into the <title>. Neutralise the sentinels in user input, and substitute the two
    # large blocks first so nothing in user input can be read as a sentinel afterwards.
    safe_name = esc_html(re.sub(r"__[A-Z]+__", "", m["name"]))
    html = browser_assets.SHELL
    html = html.replace("__CSS__", browser_assets.CSS)
    html = html.replace("__JS__", browser_assets.JS)
    html = html.replace("__THEME__", "")
    html = html.replace("__TITLE__", safe_name + " - archive browser")
    html = html.replace("__SIDECAR__", re.sub(r"[<>]", "", sidecar_name))
    html = html.replace("__NAME__", safe_name)
    html = html.replace("__LOADHIDE__", 'style="display:none"' if inline else "")
    html = html.replace("__BUILT__", m["built"])
    html = html.replace("__UNREADLINE__", esc_html(unread_line))
    script = '<script id="archive-index" type="application/json">%s</script>' % data
    # Two literal strings couple this function to browser_assets.py: the index block is
    # inserted immediately before the app div below, and audit_browser() then looks for that
    # same div AND for `function fold(` in the text after the block to prove the page's own
    # code did not end up inside it. Renaming either one in browser_assets.py used to fail
    # the build with a message describing a different fault, so check the anchor here and
    # say what actually went wrong. Both are marked ANCHOR in browser_assets.py.
    anchor = '<div id="app" hidden>'
    if anchor not in html:
        die("browser_assets.SHELL no longer contains the exact string %s. That is where the "
            "index block is inserted, and what the browser check looks for after it. Restore "
            "it, or change emit_html() and audit_browser() in build_index.py together."
            % anchor)
    html = html.replace(anchor, script + "\n" + anchor)
    out_path.write_text(html, encoding="utf-8")
    return len(html.encode("utf-8"))


def write_outputs(ix, outdir, inline_limit_mb):
    m = ix["meta"]
    base = slug(m["name"])
    index_path = outdir / (base + "-index.json")
    html_path = outdir / (base + "-browser.html")
    cov_path = outdir / (base + "-coverage.md")

    blob = json.dumps(ix, ensure_ascii=False, indent=None, separators=(",", ":"))
    # A rebuild is the other way the sweep section written in step 3 used to disappear: add
    # three files to the folder, run the build again, and the report came back without it.
    # A marked report is spliced. A markerless one -- the report every copy of this skill
    # wrote before the markers existed, which is exactly the file today's users already have
    # their sweep in -- cannot be spliced, and this is the build's own output path, so
    # refusing here would stop the main command. It is copied aside first instead: the build
    # still finishes, and nothing anyone wrote is gone.
    cov, cov_kept, cov_saved = coverage_markdown(ix), 0, None
    if cov_path.exists():
        try:
            was = cov_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            was = None
        merged = merge_coverage(was, cov) if was is not None else None
        if merged is not None:
            cov, cov_kept = merged
        elif was is not None and was.strip():
            cov_saved = outdir / (base + "-coverage.replaced.md")
            n = 1
            while cov_saved.exists():
                n += 1
                cov_saved = outdir / ("%s-coverage.replaced-%d.md" % (base, n))
            try:
                cov_saved.write_text(was, encoding="utf-8")
            except OSError as exc:
                die("The coverage report at %s carries none of this skill's marker lines, so "
                    "this rebuild cannot tell your writing in it from its own, and a copy of "
                    "it could not be saved to %s: %s. Nothing has been written. Move that "
                    "report somewhere safe yourself and run this command again."
                    % (cov_path, cov_saved, exc))
    try:
        index_path.write_text(blob, encoding="utf-8")
        cov_path.write_text(cov, encoding="utf-8")
    except OSError as exc:
        die("Cannot write to %s: %s" % (outdir, exc))

    inline = len(blob.encode("utf-8")) <= inline_limit_mb * 1024 * 1024
    try:
        html_bytes = emit_html(ix, html_path, index_path.name, inline)
    except OSError as exc:
        die("Cannot write the browser file to %s: %s" % (html_path, exc))
    return index_path, html_path, cov_path, inline, html_bytes, cov_kept, cov_saved


# ---------------------------------------------------------------------------
# searching an existing index
# ---------------------------------------------------------------------------

# These two strings MUST stay aligned character for character, and MUST agree with the
# MAP in browser_assets.py. They were off by one apostrophe, which folded an en dash to a
# double quote: the CLI then answered "not found in this archive" for 1939-1945 while the
# browser, over the same index, found it. The assert below is the guard.
FOLD_FROM = ("\u00e0\u00e1\u00e2\u00e3\u00e4\u00e5\u00e7\u00e8\u00e9\u00ea\u00eb\u00ec\u00ed\u00ee"
             "\u00ef\u00f1\u00f2\u00f3\u00f4\u00f5\u00f6\u00f9\u00fa\u00fb\u00fc\u00fd\u00ff"
             "\u2019\u2018\u201c\u201d\u2013\u2014\u00a0")
FOLD_TO = ("aaaaaaceeeeiiiinooooouuuuyy"
           "''\"\"-- ")
if len(FOLD_FROM) != len(FOLD_TO):
    die("The fold tables in build_index.py are misaligned: FOLD_FROM has %d characters and "
        "FOLD_TO has %d. They must correspond one for one, or the command line and the "
        "browser will give different answers from the same index."
        % (len(FOLD_FROM), len(FOLD_TO)))
_FOLD_MAP = dict(zip(FOLD_FROM, FOLD_TO))


class _FoldTable(dict):
    """str.translate table that fills itself in, one code point at a time.

    Mirrors foldChar() in browser_assets.py exactly: the accent table first, then a
    lower-case that is a single character, otherwise the character unchanged.
    """

    def __missing__(self, cp):
        ch = chr(cp)
        low = ch.lower()
        if len(low) != 1:
            low = ch
        val = _FOLD_MAP.get(low, low)
        self[cp] = val
        return val


_FOLD_TABLE = _FoldTable()


def fold(text):
    """Lower-case and flatten typographic punctuation, one character in, one out.

    Length-preserving on purpose: the browser highlights matches by character offset
    against the original passage, so a fold that changes length drifts every offset
    after it. Characters whose lower-case form is not a single character (U+0130) are
    left alone rather than expanded.
    """
    if text.isascii():
        return text.lower()          # A-Z to a-z is one for one, so length is preserved
    return text.translate(_FOLD_TABLE)


def parse_query(q):
    terms, neg = [], []
    for m in re.finditer(r'"([^"]+)"|(-?)(\S+)', q):
        if m.group(1) is not None:
            terms.append(fold(m.group(1)))
        elif m.group(2) == "-" and m.group(3):
            neg.append(fold(m.group(3)))
        elif m.group(3):
            terms.append(fold(m.group(3)))
    return [t for t in terms if t], neg


def search_index(ix, query, max_hits):
    terms, neg = parse_query(query)
    if not terms:
        die("Nothing to search for. Give --search a word or a \"phrase in quotes\".")
    by_doc = dict((d["id"], d) for d in ix["docs"])
    hits = []
    for ch in ix["chunks"]:
        hay = fold(ch["t"])
        score = 0
        ok = True
        for t in terms:
            c = hay.count(t)
            if c == 0:
                ok = False
                break
            score += c + (6 if " " in t else 0)
        if not ok or any(n in hay for n in neg):
            continue
        hits.append((score, ch, by_doc.get(ch["d"])))
    # Ties break on a date only where the document states one certain date. Breaking them
    # on the earliest of several stated dates ordered a fee dispute wrongly on screen.
    hits.sort(key=lambda h: (-h[0], sort_date(h[2] or {}) or "9999", h[1]["i"]))
    return hits[:max_hits], len(hits)


def date_phrase(doc):
    if not doc:
        return "unknown"
    if doc.get("sb"):
        return ("%s (SET BY HAND, not read from the document%s)"
                % (doc["sb"],
                   "; the document states " + ", ".join(doc["dl"]) if doc.get("dl") else ""))
    if doc["cd"] and doc["ds"] == "stated":
        return "%s (stated in the document's opening text)" % doc["cd"]
    if doc["cd"] and doc["ds"] == "conflicting":
        # Never lead with the earliest of them. Printed as "2024-12-31 (CONFLICTING ...)"
        # a July 2025 manager letter reads as a 2024 document to anyone skimming.
        return ("NO SINGLE DOCUMENT DATE - %d dates stated: %s. None of them is confirmed as "
                "this document's own date, so it is not placed in date order. Open the file, "
                "then --set-date." % (len(doc["dl"]), ", ".join(doc["dl"])))
    if doc["cd"] and doc["ds"] == "ambiguous":
        return ("%s (AMBIGUOUS numeric date, day/month order unknown; not used to order "
                "anything)" % " or ".join(doc["dl"]))
    return "%s (file timestamp only, NOT a stated date)" % doc["fm"]


def print_search(ix, query, hits, total):
    m = ix["meta"]
    print("QUERY: %s" % query)
    print("INDEX: %s, built %s, covers %d of %d document files; %d page(s) inside them yielded "
          "no text and are not searched"
          % (m["name"], m["built"], m["readable"], m["considered"],
             m.get("pages_unreadable", 0)))
    if not hits:
        print("")
        print("NOT FOUND FOR THESE EXACT WORDS.")
        print("No indexed passage contains that string. Never fill the gap from general "
              "knowledge. Report it to the user as 'not found in this archive' only once the "
              "stem and two other wordings have also come back empty, and say which words "
              "you tried.")
        print("Before concluding the archive is silent, note that %d file(s) could not be read "
              "and %d page(s) inside readable files yielded no text; none of them is searched."
              % (m["unreadable"], m.get("pages_unreadable", 0)))
        print("This search matches literal strings, with no stemming and no synonyms: "
              "'renewal' does not match 'renews', 'cancellations' does not match 'cancelled'. "
              "Search the shortest stem, then another wording, then any proper noun involved "
              "(a vendor, a tool, a reagent, a participant number).")
        if ix.get("unread_pages"):
            for u in ix["unread_pages"][:10]:
                print("  not searched: %s %s" % (u["p"], u["loc"]))
        return
    print("HITS: %d passage(s); showing %d" % (total, len(hits)))
    for n, (score, ch, doc) in enumerate(hits, start=1):
        print("")
        print("HIT %d" % n)
        print("  FILE: %s" % (doc["p"] if doc else "?"))
        print("  LOCATION: %s" % ch["l"])
        print("  DATE: %s" % date_phrase(doc))
        if doc and doc.get("rl"):
            print("  WARNING: tracked changes are still live in this file. The deleted wording "
                  "AND its replacement are both in the passage below, run together with nothing "
                  "between them (a fee shown as 0.85%1.35% is two figures, the before and the "
                  "after). Do not quote a figure or a clause from this passage as verbatim "
                  "without opening the file.")
        print("  PASSAGE (verbatim, quote from this and cite the file and location):")
        for line in ch["t"].split("\n"):
            print("  | " + line)


def load_index(path):
    if not path.exists():
        die("No index file at %s. Build one first with --folder." % path)
    try:
        ix = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        die("The index at %s could not be read: %s" % (path, exc))
    if ix.get("schema") != SCHEMA:
        die("The file at %s is not an ask-my-archive index (schema=%r)."
            % (path, ix.get("schema")))
    return ix


# ---------------------------------------------------------------------------
# dates in an index that already exists: review them, and fix one by hand
# ---------------------------------------------------------------------------

def print_dates(ix):
    """List every document by how certain its date is, worst first.

    A date filter and a date order are only as good as this list. Run it before anyone
    filters by date, and open every document under NEEDS CHECKING.
    """
    docs = ix["docs"]
    needs = [d for d in docs if sort_date(d) is None and d.get("dl")]
    undated = [d for d in docs if not d.get("dl") and not d.get("sb")]
    certain = [d for d in docs if sort_date(d) is not None]
    print("DATES IN %s (%d documents)" % (ix["meta"]["name"], len(docs)))
    print("")
    print("NEEDS CHECKING - %d document(s) state dates but none is confirmed as the document's "
          "own date. They are NOT placed in date order, and they match a date range on any "
          "date they state. Open each file and set the real date with --set-date." % len(needs))
    for d in needs:
        print("  %s  %s" % (d["id"], d["p"]))
        print("      %s: %s" % (d["ds"].upper(), ", ".join(d.get("dl") or [])))
    if not needs:
        print("  none")
    print("")
    print("NO DATE READ FROM THE OPENING TEXT - %d document(s). Their only date is the file "
          "timestamp, which is when the file was last written. A date more than a year ahead is "
          "not read as a document date, so a document whose opening text states only future "
          "dates -- a policy effective in 2030, a lease expiring in 2035 -- is listed here as "
          "well. Open the file before telling anyone the document is undated." % len(undated))
    for d in undated:
        print("  %s  %s  (file timestamp %s)" % (d["id"], d["p"], d.get("fm")))
    if not undated:
        print("  none")
    print("")
    print("DATED - %d document(s) carry a date certain enough to order by." % len(certain))
    for d in certain:
        print("  %s  %s  %s%s"
              % (d["id"], d["p"], sort_date(d), "  (set by hand)" if d.get("sb") else ""))
    if not certain:
        print("  none")
    print("")
    print("To fix one, open the file, read the date off the page, then:")
    print('  python3 "%s" --index INDEX.json --set-date d0007=2025-07-24' % THIS_SCRIPT)
    print("The index records that the date was set by hand and keeps every date the document "
          "states, so the provenance survives.")


ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def apply_set_dates(ix, assignments):
    """Write a human-read date onto a document. Returns the list of changes made."""
    by_id = dict((d["id"], d) for d in ix["docs"])
    by_path = dict((d["p"], d) for d in ix["docs"])
    changed = []
    for item in assignments:
        if "=" not in item:
            die("--set-date takes ID=YYYY-MM-DD, for example --set-date d0007=2025-07-24. "
                "Got %r. Run --dates to see the document ids." % item)
        key, _, value = item.partition("=")
        key, value = key.strip(), value.strip()
        doc = by_id.get(key) or by_path.get(key)
        if doc is None:
            die("No document %r in this index. Run --dates to see the ids and paths." % key)
        m = ISO_DATE.match(value)
        if not m:
            die("%r is not a date. Write it as YYYY-MM-DD, exactly as it appears on the page "
                "you just read." % value)
        try:
            datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            die("%r is not a real calendar date." % value)
        doc["sb"] = value
        changed.append((doc["id"], doc["p"], value, list(doc.get("dl") or [])))
    return changed


# ---------------------------------------------------------------------------
# the answers file: step 4 has to leave a deliverable behind
# ---------------------------------------------------------------------------

def append_answers(path, ix, query, hits, total):
    """Append this search, its passages and an empty labelled claim to NAME-answers.md.

    The citations, the quotes and the stated / Inference labels are the part a client, a
    committee or an auditor actually reads. Left in the conversation they are
    gone when the window closes, in a skill whose first line is that the deliverable is a
    file and not a conversation.
    """
    m = ix["meta"]
    new = not path.exists()
    out = []
    if new:
        out.append("# Answers from the archive: %s" % m["name"])
        out.append("")
        out.append("Every answer below was found by searching the index built from `%s`. "
                   "The index covers %d of %d document files; %d page(s) inside them yielded "
                   "no text and were not searched. Passages are verbatim."
                   % (m.get("root_display") or m["name"], m["readable"], m["considered"],
                      m.get("pages_unreadable", 0)))
        out.append("")
        out.append("Each entry carries the question, the claim, whether the claim is **stated** "
                   "in one document or an **Inference, not stated** joining several, the "
                   "arithmetic if there is any, and the passages it rests on.")
        out.append("")
    out.append("---")
    out.append("")
    out.append("## Question")
    out.append("")
    out.append("_Write the question as it was asked. Searched: `%s` on %s._"
               % (query, datetime.now().strftime("%Y-%m-%d %H:%M")))
    out.append("")
    out.append("**Claim:** _(write the answer here in one sentence, or write "
               "\"Not found in this archive\")_")
    out.append("")
    out.append("**Label:** _stated_ | _Inference, not stated_ — _(delete one; if inference, "
               "list the documents it joins and say what would confirm it)_")
    out.append("")
    out.append("**Working:** _(any arithmetic, in full, so a reader can redo it)_")
    out.append("")
    if not hits:
        out.append("**Passages found: none.** No indexed passage contains that. This is the "
                   "answer, not a failure. %d file(s) could not be read and %d page(s) inside "
                   "readable files yielded no text; the material could be there."
                   % (m["unreadable"], m.get("pages_unreadable", 0)))
        out.append("")
    else:
        out.append("**Passages found (%d, showing %d):**" % (total, len(hits)))
        out.append("")
        for n, (score, ch, doc) in enumerate(hits, start=1):
            out.append("%d. `%s`, %s" % (n, doc["p"] if doc else "?", ch["l"]))
            out.append("   Document date: %s" % date_phrase(doc))
            if doc and doc.get("rl"):
                out.append("   **Tracked changes are live in this file.** The old wording and "
                           "its replacement are both in the passage below, run together with "
                           "nothing between them (a fee shown as `0.85%1.35%` is two figures). "
                           "Open the file before quoting a figure or a clause from it.")
            out.append("")
            for line in ch["t"].split("\n"):
                out.append("   > " + line)
            out.append("")
    try:
        with path.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(out) + "\n")
    except OSError as exc:
        die("Cannot write the answers file %s: %s" % (path, exc))
    return new


# ---------------------------------------------------------------------------
# checking the file that was actually written
# ---------------------------------------------------------------------------

def audit_browser(html_path, ix, inline):
    """Re-open the emitted page and check it against the index it came from.

    'Open NAME-browser.html before reporting success' is the right instruction and there
    was no mechanism behind it: a sandbox has no browser and a non-technical user cannot
    feed the result back. This is not a substitute for a human opening the page — it
    cannot see a layout fault — but it does catch the failure that mattered: a page whose
    index block was closed early or whose application script ended up inside it, which
    renders blank while the build exits 0.
    """
    problems = []
    try:
        html = html_path.read_text(encoding="utf-8")
    except OSError as exc:
        return ["the browser file could not be read back: %s" % exc]
    if not inline:
        if 'id="picker"' not in html:
            problems.append("the index was too large to embed and the page has no file picker "
                            "to load it with")
        return problems
    _, marker, rest = html.partition('type="application/json">')
    if not marker:
        return ["the emitted page carries no embedded index block"]
    payload, closer, after = rest.partition("</script>")
    if not closer:
        problems.append("the embedded index block is never closed")
        return problems
    try:
        data = json.loads(payload)
    except ValueError as exc:
        problems.append("the embedded index is not valid JSON (%s)" % str(exc)[:80])
        return problems
    if len(data.get("chunks", [])) != len(ix["chunks"]):
        problems.append("the page carries %d passages, the index has %d"
                        % (len(data.get("chunks", [])), len(ix["chunks"])))
    if len(data.get("docs", [])) != len(ix["docs"]):
        problems.append("the page carries %d documents, the index has %d"
                        % (len(data.get("docs", [])), len(ix["docs"])))
    # These two strings are anchors into browser_assets.py, marked ANCHOR at that end too:
    # the app div is where emit_html() inserts the block, and `function fold(` is the first
    # application function after it. Rename either there and emit_html() now fails first,
    # naming the real cause, rather than this check reporting a fault that did not happen.
    if "function fold(" not in after or '<div id="app" hidden>' not in after:
        problems.append("the page's own markup or JavaScript is inside the index block, where "
                        "the browser will not run it; the page would open blank")
    if "root" in data.get("meta", {}):
        problems.append("the browser file carries the full folder path, which it must not")
    return problems


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------

def print_report(ix, index_path, html_path, cov_path, inline, html_bytes, inventory_only):
    m = ix["meta"]
    pct = 100.0 * m["readable"] / m["considered"] if m["considered"] else 0.0
    print("ARCHIVE: %s" % m["name"])
    print("FOLDER: %s" % m["root"])
    verb = "an index over this folder would cover" if inventory_only else "this index covers"
    print("COVERAGE: %s %d of %d document files (%.1f%%). %d could not be read. "
          "%d page(s) inside the files that were read yielded no text and are NOT covered. "
          "%d system, hidden or linked item(s) were not treated as documents."
          % (verb, m["readable"], m["considered"], pct, m["unreadable"],
             m.get("pages_unreadable", 0), m["skipped"]))
    if m.get("links"):
        print("LINKED FOLDERS NOT FOLLOWED (%d) - their contents are NOT in the count above:"
              % m["links"])
        for s in ix.get("skipped", []):
            if s["r"].startswith("symbolic link"):
                print("  - %s : %s" % (s["p"], s.get("d", "")))
    print("PASSAGES: %d indexed passages." % m["chunks"])
    print("DATES: %d document(s) state a date, %d state conflicting dates, %d state an "
          "ambiguous numeric date (both readings kept), %d state none (file timestamp only)."
          % (m["dated"], m["conflicting"], m.get("ambiguous", 0), m["undated"]))
    if ix["unreadable"]:
        print("UNREADABLE FILES (%d) - say this number out loud to the user:" % m["unreadable"])
        for u in ix["unreadable"][:40]:
            print("  - %s : %s : %s" % (u["p"], u["r"], u.get("d", "")))
        if len(ix["unreadable"]) > 40:
            print("  ... and %d more, all listed in the coverage report."
                  % (len(ix["unreadable"]) - 40))
    else:
        print("UNREADABLE FILES: none. Every document file was read.")
    # The file count alone is not coverage, so this line prints on every run, including
    # the runs where it is zero. Report it beside the percentage, never instead of it.
    if m.get("pages_unreadable"):
        print("UNREAD PAGES (%d in %d file(s)) - these are NOT covered; say this beside the "
              "coverage number:" % (m["pages_unreadable"], m["files_with_unread_pages"]))
        for u in ix.get("unread_pages", [])[:40]:
            print("  - %s : %s : %s" % (u["p"], u["loc"], u["r"]))
        if m["pages_unreadable"] > 40:
            print("  ... and %d more, all listed in the coverage report."
                  % (m["pages_unreadable"] - 40))
    else:
        print("UNREAD PAGES: none. Every page of every file that was read yielded text.")
    if m.get("redlined"):
        print("TRACKED CHANGES LIVE (%d file(s)) - these were read in FULL and are NOT part of "
              "the numbers above. The deleted wording and its replacement are both indexed and "
              "run together, so a figure quoted from one may be two figures. Say this beside "
              "the coverage number:" % m["redlined"])
        for u in ix.get("redlined", [])[:40]:
            print("  - %s : %s" % (u["p"], u["r"]))
        if m["redlined"] > 40:
            print("  ... and %d more, all listed in the coverage report."
                  % (m["redlined"] - 40))
    print("OUTPUT:")
    print("  %s  %s" % ("inventory      " if inventory_only else "coverage report", cov_path))
    if not inventory_only:
        print("  index            %s (%.2f MB)"
              % (index_path, index_path.stat().st_size / 1048576.0))
        print("  browser          %s (%.2f MB, index %s)"
              % (html_path, html_bytes / 1048576.0,
                 "embedded" if inline else "kept beside it, opened with the file picker"))
        if not inline:
            print("  NOTE: the archive was too large to embed. The browser and the index file "
                  "must travel together -- and it is the INDEX file that carries the full "
                  "folder path (%s), which the browser alone never would. Tell the user before "
                  "they send the pair, or rebuild with a larger --inline-limit-mb so the "
                  "browser travels on its own." % m["root"])
        print("NEXT: search it from here with")
        print('  python3 "%s" --index "%s" --search "your words"' % (THIS_SCRIPT, index_path))


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------

def _pdf_multi(pages):
    """Build a minimal PDF. Each entry is a list of lines; an empty list draws a filled
    box and no text, which is what a scanned page looks like to a text extractor."""
    n = len(pages)
    font_obj = 3 + 2 * n
    kids = " ".join("%d 0 R" % (3 + i) for i in range(n))
    objs = [b"<</Type/Catalog/Pages 2 0 R>>",
            ("<</Type/Pages/Kids[%s]/Count %d>>" % (kids, n)).encode()]
    for i in range(n):
        objs.append(("<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]"
                     "/Resources<</Font<</F1 %d 0 R>>>>/Contents %d 0 R>>"
                     % (font_obj, 3 + n + i)).encode())
    for lines in pages:
        if lines:
            body = "BT /F1 12 Tf 72 720 Td 16 TL\n"
            for line in lines:
                safe = line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
                body += "(%s) Tj T*\n" % safe
            body += "ET"
        else:
            body = "0.2 0.2 0.2 rg 72 500 300 200 re f"
        stream = body.encode("latin-1")
        objs.append(b"<</Length " + str(len(stream)).encode() + b">>\nstream\n"
                    + stream + b"\nendstream\n")
    objs.append(b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, start=1):
        offsets.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + obj + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 " + str(len(objs) + 1).encode() + b"\n0000000000 65535 f \n"
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += (b"trailer<</Size " + str(len(objs) + 1).encode() + b"/Root 1 0 R>>\nstartxref\n"
            + str(xref_at).encode() + b"\n%%EOF\n")
    return bytes(out)


def _pdf_bytes(lines, with_text=True):
    return _pdf_multi([lines if with_text else []])


def make_fixture(root):
    root = Path(root)
    (root / "correspondence").mkdir(parents=True, exist_ok=True)
    (root / "scans").mkdir(parents=True, exist_ok=True)

    (root / "correspondence" / "1998-letter-to-trustees.txt").write_text(
        "11 March 1998\n\n"
        "Dear Trustees,\n\n"
        "The mill lease at Ardleigh expires in 2004 and I do not intend to renew it. "
        "The water rights attached to the lower field were never transferred with the land "
        "and remain with the family. This has been a source of confusion since my father's time.\n\n"
        "Yours,\nE. Hallam\n", encoding="utf-8")

    long_body = ["Minutes of the board of the mill company", "Held on 14 October 1996", ""]
    for n in range(1, 26):
        long_body.append("Item %d. The board considered the report of the surveyor on parcel %d "
                         "and asked that the matter be carried forward to the next meeting for "
                         "a decision on the boundary and the drainage." % (n, n))
        long_body.append("")
    (root / "correspondence" / "board-minutes-1996.txt").write_text(
        "\n".join(long_body), encoding="utf-8")

    (root / "contested-note.md").write_text(
        "# Note on the sale\n\n"
        "Dated 3 May 1972, though the covering letter is dated 12 June 1973.\n\n"
        "The parcel was sold subject to the existing tenancy.\n", encoding="utf-8")

    (root / "notes-empty.txt").write_text("", encoding="utf-8")
    (root / "ledger-1994.xlsx").write_bytes(b"PK\x03\x04 not really a workbook")
    (root / "scans" / "1974-deed.pdf").write_bytes(b"This file is named .pdf but is plain text.")
    (root / "scans" / "1981-photograph-of-deed.pdf").write_bytes(_pdf_bytes([], with_text=False))
    (root / "minutes-2003.pdf").write_bytes(_pdf_bytes([
        "Minutes of the meeting held 4 June 2003",
        "Present: E. Hallam, R. Okonkwo, S. Vance",
        "The committee resolved that the water rights question be settled",
        "before any sale of the lower field is contemplated.",
    ]))

    # A typed report with one scanned page in the middle. The file opens cleanly and is
    # indexed; page 2 yields nothing. Coverage used to call this file 100% read and say
    # nothing was missed, while the page it lost was the audited balance sheet.
    (root / "annual-report-2001.pdf").write_bytes(_pdf_multi([
        ["Annual report of the mill company",
         "For the year ended 31 December 2001",
         "The board reviewed the drainage of the lower field."],
        [],
        ["Notes to the accounts",
         "The lower field was let to the mill tenants throughout.",
         "No provision has been made for the drainage works."],
    ]))

    # A long unbroken block with a heading line inside it. Splitting on sentence ends and
    # rejoining with a space glued the heading onto the sentence above, so a passage
    # quoted "word for word" did not match the page the recipient was holding.
    side = ["In consideration of the Investor's commitment in the amount of $25,000,000, "
            "the General Partner agrees with the Investor as follows.",
            "1. Reduced Management Fee",
            "Notwithstanding Section 5.1 of the Partnership Agreement, the management fee "
            "borne by the Investor shall be 1.50% per annum in place of 2.00% per annum."]
    for k in range(9):
        side.append("This paragraph %d restates the drainage covenant at some length so that "
                    "the block exceeds the hard passage limit and is split by the indexer "
                    "rather than kept whole." % (k + 1))
    (root / "side-letter.txt").write_text(
        "Dated 14 March 2023\n\n" + "\n".join(side) + "\n", encoding="utf-8")

    try:
        import docx
        d = docx.Document()
        d.add_paragraph("Memorandum")
        d.add_paragraph("Date: 12 September 2011")
        d.add_paragraph("The archive was moved from the mill office to the north store. "
                        "Boxes 4 through 9 contain the correspondence of the 1990s, including "
                        "the water rights file.")
        d.save(str(root / "memo-2011-archive-move.docx"))

        # A schedule still carrying live tracked changes, with the redlined figure inside a
        # TABLE. Word writes an edit as w:del/w:ins around the runs, and the table path used to
        # read cells with `cell.text`, which sees neither: the rate a lawyer would quote was in
        # no passage at all while the file counted as fully read. The cell below also holds a
        # second paragraph and the cell beside it holds a nested table, which are the two other
        # things `cell.text` cannot reach.
        def redline(par, before, after):
            # python-docx has no API for tracked changes, so the two runs are built as the XML
            # Word itself writes: the old wording in w:delText inside w:del, the new one in an
            # ordinary run inside w:ins.
            from docx.oxml import parse_xml
            from docx.oxml.ns import nsdecls
            par._p.append(parse_xml(
                '<w:del %s w:id="901" w:author="Counsel" w:date="2024-01-01T00:00:00Z">'
                '<w:r><w:delText xml:space="preserve">%s</w:delText></w:r></w:del>'
                % (nsdecls("w"), before)))
            par._p.append(parse_xml(
                '<w:ins %s w:id="902" w:author="Counsel" w:date="2024-01-01T00:00:00Z">'
                '<w:r><w:t xml:space="preserve">%s</w:t></w:r></w:ins>'
                % (nsdecls("w"), after)))

        r = docx.Document()
        r.add_paragraph("Schedule of charges")
        redline(r.add_paragraph("The annual fee shall be "), "0.85%", "1.35%")
        tbl = r.add_table(rows=2, cols=2)
        tbl.cell(0, 0).text = "Item"
        tbl.cell(0, 1).text = "Amount"
        tbl.cell(1, 0).text = "Management fee"
        cell = tbl.cell(1, 1)
        cell.paragraphs[0].add_run("Payable quarterly at ")
        redline(cell.paragraphs[0], "0.85%", "1.35%")
        cell.add_paragraph("Reviewed annually by the parties.")
        nested = tbl.cell(1, 0).add_table(rows=1, cols=2)
        nested.cell(0, 0).text = "Sub-item"
        nested.cell(0, 1).text = "Escrow retainer"
        # A third row whose cell separates its text with a line break and a tab rather than
        # with paragraphs, which is how an address block is usually typed into a cell. Reading
        # a cell run by run drops both unless they are put back, and then "Notices to:" and the
        # company name are quoted back as one word that is in no document. The paragraph also
        # declares a tab STOP, which is the same w:tab tag in w:pPr: counting that one would
        # insert a tab nobody typed, so the fixture holds both kinds at once. The address is the
        # cell's SECOND paragraph on purpose -- a phantom tab from w:pPr lands at the front of
        # the paragraph it is declared on, and on a cell's first paragraph the outer .strip()
        # would hide it, so only a later paragraph can show the bug.
        from docx.oxml import parse_xml as _px
        from docx.oxml.ns import nsdecls as _nd
        from docx.shared import Inches as _In
        tbl.add_row()
        tbl.cell(2, 0).text = "Notice address"
        tbl.cell(2, 1).text = "Registered office"
        acell = tbl.cell(2, 1).add_paragraph()
        acell.paragraph_format.tab_stops.add_tab_stop(_In(1))
        run = acell.add_run("Notices to:")
        run._r.append(_px('<w:br %s/>' % _nd("w")))
        run.add_text("Acme Holdings Ltd")
        run._r.append(_px('<w:tab %s/>' % _nd("w")))
        run.add_text("Attn: Company Secretary")

        # A text box, in a body paragraph and in a cell. Word writes one TWICE -- under
        # mc:Choice for a reader that understands the newer markup and under mc:Fallback for
        # one that does not -- and both copies hold the same runs. A walk that enters both
        # branches puts the sentence into the passage twice, run together with nothing between
        # them, under a heading that tells the reader the passage is verbatim.
        def textbox(par, words):
            body = ('<w:txbxContent><w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>'
                    '</w:txbxContent>' % words)
            par._p.append(_px(
                '<w:r %s xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
                ' xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'
                ' xmlns:v="urn:schemas-microsoft-com:vml"><mc:AlternateContent>'
                '<mc:Choice Requires="wps"><w:drawing><wps:txbx>%s</wps:txbx></w:drawing>'
                '</mc:Choice>'
                '<mc:Fallback><w:pict><v:shape><v:textbox>%s</v:textbox></v:shape></w:pict>'
                '</mc:Fallback></mc:AlternateContent></w:r>' % (_nd("w"), body, body)))

        textbox(r.add_paragraph("Pull quote: "), "SEE NOTE 4 OVERLEAF")
        tbl.cell(2, 0).text = "Notice address "
        textbox(tbl.cell(2, 0).paragraphs[0], "SEE NOTE 4 OVERLEAF")
        r.save(str(root / "fee-schedule-redlined.docx"))
    except Exception as exc:  # pragma: no cover
        raise SystemExit("Fixture could not be built, python-docx failed: %s" % exc)

    (root / "correspondence" / "newsletter-1989.html").write_text(
        "<html><head><title>Mill Notes</title><style>p{color:red}</style></head><body>"
        "<h1>Mill Notes, Spring 1989</h1>"
        "<p>The lower field flooded again in February. The question of the water rights "
        "was raised at the spring meeting and deferred.</p>"
        "<script>alert(1)</script></body></html>", encoding="utf-8")

    (root / "index-of-boxes.csv").write_text(
        "Box,Contents,Years\n"
        "4,Correspondence with the mill tenants,1991-1997\n"
        "5,Water rights file and counsel's opinion,1998-2001\n", encoding="utf-8")
    # A line a webmaster would actually write. Before the escaping fix this one file
    # swallowed the rest of the emitted page and the browser rendered blank, exit 0.
    (root / "injection-note.md").write_text(
        "# Note from the webmaster\n\n"
        "<!-- <script> the visitor counter was removed in March </script> -->\n\n"
        "The mill company page was rebuilt without the counter & without the guestbook.\n",
        encoding="utf-8")

    # A clause number, not a date. This used to be indexed as 2019-03-04 'stated'.
    (root / "lease-clause.txt").write_text(
        "Clause 3.4.19 of the head lease governs the drainage of the lower field.\n"
        "Reference 12.4.97 in the schedule covers the mill race.\n", encoding="utf-8")

    # A numeric date whose day/month order the text does not state.
    (root / "uk-letter-1998.txt").write_text(
        "03/05/1998\n\nDear Sir,\n\n"
        "The drainage of the lower field was discussed at the meeting.\n", encoding="utf-8")

    # UTF-16 is what Notepad calls "Unicode" and what many 1990s exports produced.
    (root / "utf16-memoire.txt").write_bytes(
        u"Le mémoire du 4 juillet — les droits d’eau\n\n"
        u"Le champ inférieur a été inondé en février.\n".encode("utf-16"))

    # The same, with the byte order mark stripped, which many exports do. Only the
    # NUL-density heuristic catches this one.
    (root / "utf16-nobom.txt").write_bytes(
        u"Rapport interne — les droits d’eau du champ inférieur.\n".encode("utf-16-le"))

    # An en dash range, as Word autocorrect and every typeset page produce it.
    (root / "endash-note.md").write_text(
        u"# Appendix\n\nThe war of 1939–1945 interrupted the drainage works.\n",
        encoding="utf-8")

    # A CSV with an unterminated quote: one record spans several physical lines.
    (root / "ragged.csv").write_text(
        'a,b,c\n1,2\n"unterminated,3,4\n5,6,7,8,9\n,,,\n', encoding="utf-8")

    # A binary file with a text extension. cp1252 decodes 251 of 256 bytes, so this
    # used to be "read" and counted as a document.
    (root / "database.txt").write_bytes(
        bytes(list(range(1, 9)) + [11] + list(range(14, 32))) * 60 + b"SQLite format 3")

    (root / ".DS_Store").write_bytes(b"\x00\x01")

    # A symlinked folder used to vanish from every count, including 'discovered'.
    outside = Path(root).parent / "outside-linked"
    outside.mkdir(parents=True, exist_ok=True)
    (outside / "estate.txt").write_text(
        "The estate papers are held elsewhere and are not part of this folder.\n",
        encoding="utf-8")
    have_link = True
    try:
        os.symlink(str(outside), str(root / "linked-elsewhere"), target_is_directory=True)
    except (OSError, NotImplementedError, AttributeError):
        have_link = False
    return root, have_link


def check(condition, label):
    if not condition:
        sys.stderr.write("VERIFY FAILED: %s\n" % label)
        raise SystemExit(1)
    print("  ok   %s" % label)


FOLD_CASES = [
    u"The Water Rights of the Lower Field",
    u"1939–1945",
    u"“water” rights",
    u"İstanbul water",
    u"café naïve ÉCOLE",
    u"les droits d’eau — 1968",
    u"non breaking space",
    u"STRASSE ß",
]

BROWSER_PROBE = r"""
global.document = {
  getElementById: function(){ return null; },
  readyState: "complete",
  addEventListener: function(){},
  createElement: function(){ return { style:{}, value:"", setAttribute:function(){},
    querySelector:function(){ return {addEventListener:function(){}}; },
    addEventListener:function(){}, select:function(){} }; },
  createDocumentFragment: function(){ return { appendChild:function(){} }; },
  body: { appendChild:function(){}, removeChild:function(){} },
  documentElement: { getAttribute:function(){ return null; }, setAttribute:function(){} }
};
global.window = { matchMedia:function(){ return {matches:false}; }, addEventListener:function(){},
                  print:function(){}, prompt:function(){} };
global.navigator = {};
__APP__
var CASES = __CASES__;
var folded = [], k;
for (k=0;k<CASES.length;k++){
  folded.push(fold(CASES[k]));
  if (folded[k].length !== CASES[k].length)
    throw new Error("fold is not length-preserving on: " + CASES[k]);
}
if (fold("The Water Rights").indexOf("water rights") < 0)
  throw new Error("browser search fold is broken");
if (fold("1939–1945").indexOf("1939-1945") < 0) throw new Error("en dash fold broken");
if (fold("“water”") !== '"water"') throw new Error("curly quote fold broken");
if (parseBound("Jan 1990", false) !== null)
  throw new Error("an unparsable date bound must return null so the page can say so");
if (parseBound("1990", false) !== "1990-01-01") throw new Error("year bound broken");
var pq = parseQuery('"water rights" -mill');
if (pq.terms.length !== 1 || pq.terms[0] !== "water rights" || pq.neg[0] !== "mill")
  throw new Error("query parser broken");
var rr = allRanges(fold("the water rights of the lower field"), ["water rights"]);
if (!rr.length || rr[0][0] !== 4 || rr[0][1] !== 16)
  throw new Error("match offsets are wrong: " + JSON.stringify(rr));
var rr2 = allRanges(fold("İstanbul: the water rights file"), ["water rights"]);
if ("İstanbul: the water rights file".slice(rr2[0][0], rr2[0][1]) !== "water rights")
  throw new Error("highlight offsets drift against the original text");
if (dateLabel({cd:"1998-03-05", ds:"ambiguous", dl:["1998-03-05","1998-05-03"]})
      .indexOf("AMBIGUOUS") < 0)
  throw new Error("an ambiguous numeric date is not labelled as ambiguous");
if (dateLabel({cd:null, fm:"2019-04-02", ds:"file timestamp only"}).indexOf("file timestamp") < 0)
  throw new Error("an undated document is not labelled file-timestamp-only");

/* The date filter must test EVERY date a document states, not one chosen for it. A 2025
   range that dropped a letter dated 24 July 2025 answered a question about the archive
   with silence. */
STATE.from = "2025-01-01"; STATE.to = "2025-12-31"; STATE.undated = true;
var letter2025 = {id:"d1", cd:"2024-12-31", ds:"conflicting",
                  dl:["2024-12-31","2025-06-30","2025-07-24"]};
if (!inRange(letter2025))
  throw new Error("a document stating a 2025 date is excluded from a 2025 date range");
if (inRange({id:"d2", cd:"2019-01-01", ds:"stated", dl:["2019-01-01"]}))
  throw new Error("a 2019 document is let into a 2025 date range");
var nodate = {id:"d3", cd:null, ds:"file timestamp only", dl:[], fm:"2025-02-02"};
if (!inRange(nodate)) throw new Error("an undated document must follow the undated toggle");
STATE.undated = false;
if (inRange(nodate)) throw new Error("an undated document is shown with the toggle off");
STATE.undated = true;
if (!inRange({id:"d4", cd:"2001-01-01", ds:"conflicting", dl:["2001-01-01"], sb:"2025-03-03"}))
  throw new Error("a date set by hand is not used by the date filter");

/* A date that is not certain never orders anything. Taking the earlier reading of an
   ambiguous 06/07/2025 put a reply five days before the letter it answered. */
if (sortDate({ds:"ambiguous", cd:"2025-06-07", dl:["2025-06-07","2025-07-06"]}) !== null)
  throw new Error("an ambiguous date is being used as a sort key");
if (sortDate(letter2025) !== null)
  throw new Error("a conflicting date is being used as a sort key");
if (sortDate({ds:"stated", cd:"2025-06-12", dl:["2025-06-12"]}) !== "2025-06-12")
  throw new Error("a stated date is not usable as a sort key");
if (sortDate({ds:"ambiguous", cd:"2025-06-07", dl:["2025-06-07"], sb:"2025-07-06"}) !== "2025-07-06")
  throw new Error("a date set by hand does not override an uncertain one");
var reply = {ci:1, score:5, doc:{id:"r", ds:"ambiguous", cd:"2025-06-07",
                                 dl:["2025-06-07","2025-07-06"]}};
var orig  = {ci:0, score:5, doc:{id:"o", ds:"stated", cd:"2025-06-12", dl:["2025-06-12"]}};
var seq = [reply, orig];
STATE.sort = "early"; sortHits(seq);
if (seq[0].doc.id !== "o")
  throw new Error("sorting by date put a document with no certain date into the sequence");
STATE.sort = "rel";

/* The exclusion breakdown must have balanced brackets in every combination. Filtering by
   date alone printed "were not searched 9 by the date range)." */
var combos = [[0,0,0],[1,0,0],[0,9,0],[0,0,3],[1,9,0],[1,0,3],[0,9,3],[2,9,3]];
for (k=0;k<combos.length;k++){
  var s = exclusionClause({docs:combos[k][0], dates:combos[k][1], undated:combos[k][2]});
  var opens = (s.match(/\(/g)||[]).length, closes = (s.match(/\)/g)||[]).length;
  if (opens !== closes)
    throw new Error("unbalanced brackets in the exclusion clause: " + JSON.stringify(s));
  if (combos[k][0]+combos[k][1]+combos[k][2] === 0){
    if (s !== "") throw new Error("an empty exclusion prints a clause anyway");
  } else if (s.charAt(0) !== " " || s.charAt(1) !== "(" || s.charAt(s.length-1) !== ")")
    throw new Error("the exclusion clause is not wrapped once: " + JSON.stringify(s));
}

/* Print and copy must not disagree about what the evidence is. */
var longp = "Statement of Partner's Capital - Harrow Point Holdings LLC. "
          + "For the year ended 31 December 2024. "
          + new Array(40).join("Filler sentence of no importance whatsoever. ")
          + "Management Fees allocated to this Partner (500,000) United States dollars.";
var mranges = allRanges(fold(longp), ["united states dollars"]);
var trimmed = snippet(longp, mranges, false), whole = snippet(longp, mranges, true);
if (trimmed.indexOf("Harrow Point") >= 0)
  throw new Error("the trimmed snippet was expected to lose the identifying line");
if (whole.indexOf("Harrow Point Holdings LLC") < 0)
  throw new Error("the full passage does not carry the line that identifies the document");
if (whole.charAt(0) === "…")
  throw new Error("the full passage is still elided at the head");
console.log(JSON.stringify(folded));
"""


def run_browser_probe():
    """Execute the browser's own JavaScript under node and assert the artifact works.

    Substring checks over inert bytes cannot see a syntax error, a broken fold or a
    drifting highlight offset: three of the defects found in this file were invisible
    to --verify precisely because it never ran the code it ships. Node 22 is present in
    the Cowork VM. Where node is absent this degrades to a printed skip.
    """
    js = browser_assets.JS.rstrip()
    tail = "})();"
    if not js.endswith(tail):
        check(False, "browser_assets.JS ends with its IIFE close, so --verify can export from it")
    exported = (js[:-len(tail)]
                + "Object.assign(globalThis,{fold:fold,parseQuery:parseQuery,"
                  "allRanges:allRanges,parseBound:parseBound,dateLabel:dateLabel,"
                  "inRange:inRange,exclusionClause:exclusionClause,sortDate:sortDate,"
                  "sortHits:sortHits,snippet:snippet,STATE:STATE});" + tail)
    probe = (BROWSER_PROBE.replace("__APP__", exported)
             .replace("__CASES__", json.dumps(FOLD_CASES)))
    try:
        proc = subprocess.run(["node", "-e", probe], capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        print("  skip node is not installed here, so the browser's JavaScript was not executed. "
              "Run --verify in the Cowork VM (node 22) before shipping.")
        return
    except subprocess.TimeoutExpired:
        check(False, "the browser's JavaScript finished within 60 seconds")
        return
    why = ""
    if proc.returncode != 0:
        errs = [ln.strip() for ln in proc.stderr.split("\n")
                if re.search(r"(?:^|\s)\w*Error\b", ln)]
        why = ": " + (errs[0] if errs else (proc.stderr.strip() or "node exited non-zero"))[:200]
    check(proc.returncode == 0,
          "the browser's JavaScript parses and its search, folding, date labels and match "
          "offsets are correct" + why)
    try:
        js_folded = json.loads(proc.stdout.strip().split("\n")[-1])
    except ValueError:
        check(False, "the browser probe returned its fold results as JSON")
        return
    py_folded = [fold(s) for s in FOLD_CASES]
    bad = [(c, a, b) for c, a, b in zip(FOLD_CASES, py_folded, js_folded) if a != b]
    check(not bad,
          "the command line and the browser fold every test string identically"
          + ("" if not bad else ": %r folds to %r here and %r there" % bad[0]))


def skill_md_discovery_block():
    """SKILL.md's preflight block, cut down to the half that locates this skill.

    The reader install below `PY=python3` is deliberately left out: --verify must not create
    a virtual environment in the user's home directory or reach the network.
    """
    md = Path(__file__).resolve().parent.parent / "SKILL.md"
    if not md.is_file():
        return None
    blocks = [b for b in re.findall(r"```bash\n(.*?)```", md.read_text(encoding="utf-8"), re.S)
              if "CLAUDE_PLUGIN_ROOT" in b and "build_index.py" in b]
    check(len(blocks) == 1,
          "SKILL.md carries exactly one preflight block that resolves this skill's directory")
    anchor = "\nPY=python3"
    check(anchor in blocks[0],
          "SKILL.md's preflight block still has its `PY=python3` line, which is where the "
          "reader install begins and where this check stops reading. Renaming it means "
          "--verify would run the install; change skill_md_discovery_block() with it")
    block = blocks[0].split(anchor)[0]
    # bash 3.2 is still the /bin/bash on every Mac, and it counts a single quote inside a
    # $( ) even when the quote is in a comment: one apostrophe in a comment there and the
    # whole block dies with "unexpected EOF while looking for matching `'". dash, zsh and
    # bash 5 all parse it happily, so a Linux --verify would pass while every Mac broke.
    odd, depth = [], 0
    for ln in block.splitlines():
        if ln.lstrip().startswith("#"):
            # Only inside a $( ). A comment at the top level is read as a comment by every
            # shell there is, apostrophes and all, and flagging those would be a checker
            # that fails correct blocks.
            if depth and ln.count("'") % 2:
                odd.append(ln)
            continue
        depth += ln.count("$(") - ln.count(")")
    check(not odd,
          "no comment in the preflight block leaves a single quote unclosed, which bash 3.2 "
          "-- the /bin/bash on every Mac -- treats as an unterminated string inside $( )"
          + ("" if not odd else ": %s" % odd[0].strip()))
    return block


def run_discovery_probe(tmp):
    """Run SKILL.md's own preflight block against a skill installed the way a reader of this
    skill will install it: unzipped into an ordinary folder whose path contains a space.

    The block searched a fixed list of install roots. A copy under `~/Dropbox/Work/My
    Skills/` is beneath none of them, so the first thing the skill did was print
    `ask-my-archive not found` and ask a non-technical user for the absolute path, which is
    exactly the thing they do not have. mdfind and locate are stubbed out here so a real
    copy elsewhere on this machine cannot answer for the fixture.
    """
    block = skill_md_discovery_block()
    if block is None:
        print("  skip SKILL.md is not beside this script, so its preflight block was not run.")
        return
    bash = shutil.which("bash")
    if not bash:
        print("  skip bash is not installed here, so SKILL.md's preflight block was not run.")
        return
    root = tmp / "install here"
    skill = root / "My Skills" / "skills" / "ask-my-archive"
    (skill / "scripts").mkdir(parents=True)
    (skill / "scripts" / "build_index.py").write_text("# fixture\n", encoding="utf-8")
    work = root / "My Skills" / "work"
    work.mkdir()
    home = tmp / "discovery-home"
    home.mkdir()
    shim = tmp / "discovery-shim"
    shim.mkdir()
    for name in ("mdfind", "locate"):
        stub = shim / name
        stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        stub.chmod(0o755)
    env = dict(os.environ)
    env.pop("CLAUDE_PLUGIN_ROOT", None)
    env["HOME"] = str(home)
    env["PATH"] = str(shim) + os.pathsep + env.get("PATH", "/usr/bin:/bin")

    def run(cwd):
        proc = subprocess.run([bash, "-c", block], cwd=str(cwd), env=env,
                              capture_output=True, text=True, timeout=60)
        return proc.stdout

    seen = run(work)
    # The block reports the path the shell is standing in, and on a Mac /var is a symlink to
    # /private/var, so compare against the resolved fixture rather than the temp path.
    check("using %s" % skill.resolve() in seen,
          "SKILL.md's preflight finds a skill unzipped into a plain folder whose path has a "
          "space in it, from a working directory that is not the skill")
    check("not found" not in seen,
          "that run does not print `ask-my-archive not found` and send the user looking for "
          "an absolute path")
    same = run(root / "My Skills")
    check(same.count("found: ") == 1,
          "the same copy reached two ways is reported once, not as two candidates the user "
          "is then asked to choose between")
    lost = run(home)
    check("ask-my-archive not found" in lost,
          "with no copy anywhere, the preflight says so rather than using a path that is not "
          "there")
    check('SKILL="' in lost and 'ls "$SKILL/scripts/build_index.py"' in lost,
          "and it says how to recover: set SKILL to the folder SKILL.md was read from, and "
          "the command that confirms it")


def verify():
    print("Verifying build_index.py against a fixture archive")
    tmp = Path(tempfile.mkdtemp(prefix="ask-my-archive-verify-"))
    try:
        arch, have_link = make_fixture(tmp / "archive")
        out = tmp / "out"
        out.mkdir()
        ix = build(arch, "Verify Archive", 20, progress=False)
        m = ix["meta"]
        n_skipped = 2 if have_link else 1

        # 0. the two folds are the same table, and the CLI folds what the browser folds
        check(len(FOLD_FROM) == len(FOLD_TO), "the fold tables are the same length")
        check(fold(u"1939–1945") == "1939-1945",
              "an en dash folds to a hyphen, as it does in the browser")
        check(fold(u"“water”") == '"water"', "curly quotes fold to straight quotes")
        check(len(fold(u"İstanbul")) == len(u"İstanbul"),
              "the fold is length-preserving, so highlight offsets stay valid")

        # 1. coverage arithmetic
        check(m["readable"] + m["unreadable"] == m["considered"],
              "coverage arithmetic: %d readable + %d unreadable = %d considered"
              % (m["readable"], m["unreadable"], m["considered"]))
        check(m["considered"] + m["skipped"] == m["discovered"],
              "every discovered file is accounted for (%d considered + %d skipped = %d found)"
              % (m["considered"], m["skipped"], m["discovered"]))
        check(m["readable"] == len(ix["docs"]) and m["readable"] == 17,
              "17 readable documents: txt, md, html, docx, csv and the text-layer pdfs")
        check(sorted(set(d["e"] for d in ix["docs"]))
              == [".csv", ".docx", ".html", ".md", ".pdf", ".txt"],
              "every supported format was read")
        check(m["unreadable"] == 5, "5 unreadable files reported")
        check(m["skipped"] == n_skipped,
              "%d item(s) were set aside as not-documents and counted" % n_skipped)

        # 2. each unreadable file named, with a DISTINCT reason
        by_path = dict((u["p"], u) for u in ix["unreadable"])
        for want, reason in (("notes-empty.txt", "empty file"),
                             ("ledger-1994.xlsx", "unsupported file type"),
                             ("scans/1974-deed.pdf", "not a valid PDF"),
                             ("scans/1981-photograph-of-deed.pdf", "no text layer"),
                             ("database.txt", "unreadable text encoding")):
            check(want in by_path and by_path[want]["r"] == reason,
                  "%s reported as '%s'" % (want, reason))
            check(bool(by_path[want]["d"]), "%s carries a detail line" % want)
        reasons = [u["r"] for u in ix["unreadable"]]
        check(len(set(reasons)) == len(reasons), "all five reasons are distinct")
        check(all(u["p"] not in [d["p"] for d in ix["docs"]] for u in ix["unreadable"]),
              "no unreadable file appears in the index")
        check(not any(d["n"] == "database.txt" for d in ix["docs"]),
              "a binary file with a .txt extension is NOT indexed as a document")

        # 2c. A PAGE that yielded nothing inside a file that opened cleanly is reported as
        # unread. This is the defect that let a coverage report say 12 of 12, 100%, 0
        # unreadable, over an archive whose audited balance sheet was a scan.
        check(m["pages_unreadable"] == 1 and m["files_with_unread_pages"] == 1,
              "1 page in 1 file is reported as unread even though every file was read")
        pg = ix["unread_pages"][0]
        check(pg["p"] == "annual-report-2001.pdf" and pg["loc"] == "page 2",
              "the unread page is named by file and page number (got %s %s)"
              % (pg["p"], pg["loc"]))
        rep = [d for d in ix["docs"] if d["n"] == "annual-report-2001.pdf"][0]
        rlocs = [c["l"] for c in ix["chunks"] if c["d"] == rep["id"]]
        check(rlocs == ["page 1", "page 3"],
              "the file is still indexed and its pages are NOT renumbered around the gap "
              "(got %r)" % rlocs)
        check("page 2" not in " ".join(rlocs),
              "nothing claims to have read the page that yielded no text")
        check("1 page inside 1 of those files yielded no text" in page_sentence(ix),
              "the coverage sentence states the unread page beside the file count")

        # 2b. a symlinked folder is named, not silently dropped from the arithmetic
        if have_link:
            links = [s for s in ix["skipped"] if s["r"].startswith("symbolic link")]
            check(len(links) == 1 and links[0]["p"] == "linked-elsewhere",
                  "the symlinked folder is reported by name as a link that was not followed")
            check(m["links"] == 1 and not any("estate.txt" in c["t"] for c in ix["chunks"]),
                  "the linked folder's contents are outside the index and counted as such")
        else:
            print("  skip this filesystem does not support symlinks")

        # 3. every entry carries a resolvable location
        locre = re.compile(r"^(line|lines|page|pages|paragraph|paragraphs|row|rows|"
                           r"text block|text blocks) \d+(-\d+)?$")
        for ch in ix["chunks"]:
            if not locre.match(ch["l"]):
                check(False, "location %r is resolvable" % ch["l"])
        check(True, "all %d passages carry a resolvable location" % len(ix["chunks"]))
        for d in ix["docs"]:
            if not (arch / d["p"]).exists():
                check(False, "index path %s resolves on disk" % d["p"])
        check(True, "every indexed path resolves to a file in the folder")

        # 3b. CSV locations count physical lines, not records
        ragged = [d for d in ix["docs"] if d["n"] == "ragged.csv"][0]
        rlocs = [c["l"] for c in ix["chunks"] if c["d"] == ragged["id"]]
        check(rlocs == ["rows 1-5"],
              "a CSV row spanning an unterminated quote is located to its physical "
              "lines (got %r)" % rlocs)

        # 4. dates: stated, conflicting, ambiguous and absent, never invented
        letter = [d for d in ix["docs"] if d["n"].startswith("1998-letter")][0]
        check(letter["cd"] == "1998-03-11" and letter["ds"] == "stated",
              "the letter's stated date 11 March 1998 is read as 1998-03-11")
        csvdoc = [d for d in ix["docs"] if d["n"] == "index-of-boxes.csv"][0]
        check(csvdoc["cd"] is None and csvdoc["ds"] == "file timestamp only",
              "the undated box list is marked file-timestamp-only, no date invented")
        check(csvdoc["fm"] and csvdoc["dl"] == [],
              "the undated document still carries its file timestamp, labelled as such")
        contested = [d for d in ix["docs"] if d["n"] == "contested-note.md"][0]
        check(contested["ds"] == "conflicting" and contested["dl"] == ["1972-05-03", "1973-06-12"],
              "a document stating two dates is flagged as conflicting, with both dates kept")
        clause = [d for d in ix["docs"] if d["n"] == "lease-clause.txt"][0]
        check(clause["cd"] is None and clause["ds"] == "file timestamp only" and clause["dl"] == [],
              "a clause number (3.4.19) and a reference number (12.4.97) are NOT read as dates")
        uk = [d for d in ix["docs"] if d["n"] == "uk-letter-1998.txt"][0]
        check(uk["ds"] == "ambiguous" and uk["dl"] == ["1998-03-05", "1998-05-03"],
              "03/05/1998 is marked ambiguous with both readings kept, not silently made American")
        check("AMBIGUOUS" in date_phrase(uk) and "1998-05-03" in date_phrase(uk),
              "the search output prints an ambiguous date as ambiguous, with both readings")
        check(m["dated"] == 6 and m["conflicting"] == 1 and m["ambiguous"] == 1
              and m["undated"] == 9,
              "date arithmetic closes: 6 stated + 1 conflicting + 1 ambiguous + 9 undated = 17")

        # 4d. an uncertain date never orders anything, and a hand-set date does
        check(sort_date(contested) is None and sort_date(uk) is None,
              "neither a conflicting nor an ambiguous date is usable as a sort key")
        check(sort_date(letter) == "1998-03-11",
              "a single stated date is usable as a sort key")
        check(sorted(stated_dates(contested)) == ["1972-05-03", "1973-06-12"],
              "a document with conflicting dates is matched on EVERY date it states, so a "
              "range covering either one finds it")
        check("NO SINGLE DOCUMENT DATE" in date_phrase(contested)
              and "1973-06-12" in date_phrase(contested),
              "a conflicting date is not printed as though the earliest were the document's "
              "own date")
        before = json.dumps(contested, sort_keys=True)
        apply_set_dates(ix, ["%s=1973-06-12" % contested["id"]])
        check(contested["sb"] == "1973-06-12" and sort_date(contested) == "1973-06-12",
              "--set-date records a date a person read off the page, and that date orders")
        check(contested["dl"] == ["1972-05-03", "1973-06-12"] and contested["ds"] == "conflicting",
              "--set-date keeps every date the document states, so the provenance survives")
        check("SET BY HAND" in date_phrase(contested),
              "a hand-set date says on its face that a person set it")
        # The coverage report is the file step 6 hands over, and it makes a counted claim
        # about how many documents can be placed in order. Setting a date used to leave
        # that claim behind: do the work the skill asks for and the deliverable became
        # wrong about its own archive. The report is regenerated from the index, so this
        # asserts on the regenerated text rather than on the fact that a function ran.
        ix["meta"]["hand_set"] = sum(1 for d in ix["docs"] if d.get("sb"))
        cov_after = coverage_markdown(ix)
        placeable = sum(1 for d in ix["docs"] if sort_date(d))
        check("**%d document(s) can now be placed in order**" % placeable in cov_after,
              "the coverage report counts hand-set dates as placeable, so the number the "
              "user is told to quote is the number that is true")
        check(contested["p"] in cov_after and "1973-06-12" in cov_after,
              "the coverage report names each hand-set document and its date, so the "
              "provenance reaches the human-readable deliverable and not only the JSON")
        dates_section = cov_after.split("## Dates")[1].split("\n## ")[0]
        check("1 document(s) state more than one date there and are still unsettled"
              not in dates_section,
              "a document settled by hand is not still counted as needing to be checked")
        del contested["sb"]
        ix["meta"]["hand_set"] = sum(1 for d in ix["docs"] if d.get("sb"))
        check(json.dumps(contested, sort_keys=True) == before and not m["hand_set"],
              "the fixture is restored after the --set-date check")

        # 4b. a long document splits into passages that each keep their own location
        mins = [d for d in ix["docs"] if d["n"] == "board-minutes-1996.txt"]
        check(mins and mins[0]["c"] > 3,
              "the long minutes split into %d passages" % (mins[0]["c"] if mins else 0))
        mlocs = [c["l"] for c in ix["chunks"] if c["d"] == mins[0]["id"]]
        check(len(set(mlocs)) == len(mlocs) and all(l.startswith("line") for l in mlocs),
              "each passage of the long document carries its own distinct line range")

        # 4b-ii. a long block keeps its line breaks, so a passage quoted word for word
        # matches the page the recipient is holding
        side = [d for d in ix["docs"] if d["n"] == "side-letter.txt"][0]
        sidetext = "\n".join(c["t"] for c in ix["chunks"] if c["d"] == side["id"])
        check(side["c"] > 1, "the side letter is long enough to be split into passages")
        check("as follows.\n1. Reduced Management Fee\nNotwithstanding" in sidetext,
              "a heading inside a long block keeps the line breaks around it")
        check("as follows. 1. Reduced Management Fee Notwithstanding" not in sidetext,
              "the heading is NOT glued to the sentence above it into a run-on")

        # 4c. UTF-16 is decoded, not silently mangled into spaces
        u16 = [d for d in ix["docs"] if d["n"] == "utf16-memoire.txt"][0]
        u16text = " ".join(c["t"] for c in ix["chunks"] if c["d"] == u16["id"])
        check(u"mémoire" in u16text and u"—" in u16text and u"d’eau" in u16text,
              "a UTF-16 document keeps its accents, em dash and curly apostrophe verbatim")
        check(u"\ufeff" not in u16text and u"ÿþ" not in u16text,
              "no byte order mark leaks into the first passage of a UTF-16 document")
        nb = [d for d in ix["docs"] if d["n"] == "utf16-nobom.txt"][0]
        nbtext = " ".join(c["t"] for c in ix["chunks"] if c["d"] == nb["id"])
        check(u"inférieur" in nbtext and u"d’eau" in nbtext,
              "a UTF-16 document with NO byte order mark is still decoded, not read as cp1252")

        # 4e. Word tracked changes, in the body AND inside a table. references/formats-and-quirks
        # .md promises both sides of a redline are indexed, run together; the table path used to
        # read cells with `cell.text`, which drops every tracked run, so a fee changed inside a
        # rate table -- which is where fees are -- was in no passage at all, on a file the
        # coverage report called fully read.
        fee = [d for d in ix["docs"] if d["n"] == "fee-schedule-redlined.docx"][0]
        feetext = "\n".join(c["t"] for c in ix["chunks"] if c["d"] == fee["id"])
        check("The annual fee shall be 0.85%1.35%" in feetext,
              "a body paragraph redlined in Word keeps the deleted wording and its replacement")
        check("[table 1, row 2]" in feetext and "Payable quarterly at 0.85%1.35%" in feetext,
              "a fee redlined inside a TABLE keeps both figures too, in the row that holds them")
        check("Reviewed annually by the parties." in feetext,
              "a second paragraph in the same cell is read, and on its own line")
        check("Sub-item | Escrow retainer" in feetext,
              "a table nested inside a cell is read; doc.tables lists only the outer tables")
        check("Notices to:\nAcme Holdings Ltd\tAttn: Company Secretary" in feetext,
              "a line break and a tab inside a cell survive as separators, so two words are "
              "never quoted back glued into one")
        check("Registered office\nNotices to:" in feetext,
              "a tab STOP declared in w:pPr is not read as a typed tab")
        check(feetext.count("SEE NOTE 4 OVERLEAF") == 2
              and "Pull quote: SEE NOTE 4 OVERLEAF" in feetext
              and "Notice address SEE NOTE 4 OVERLEAF" in feetext,
              "a text box is read ONCE in a paragraph and ONCE in a cell, not once per "
              "mc:AlternateContent branch, so no sentence lands in the passage twice")
        check(m["redlined"] == 1 and ix["redlined"][0]["p"] == "fee-schedule-redlined.docx"
              and fee.get("rl") is True,
              "the redlined file is counted, named, and flagged on the document itself")
        memo = [d for d in ix["docs"] if d["n"] == "memo-2011-archive-move.docx"][0]
        check(not memo.get("rl"),
              "a Word file with no tracked changes is NOT flagged as redlined")

        # 5. search finds the expected passage with its surroundings
        hits, total = search_index(ix, '"water rights"', 10)
        check(total >= 3, "the phrase 'water rights' is found in %d passages" % total)
        paths = set(h[2]["p"] for h in hits)
        check("correspondence/1998-letter-to-trustees.txt" in paths,
              "the 1998 letter is among the hits")
        check("minutes-2003.pdf" in paths, "the text-layer PDF is among the hits")
        lead = [h for h in hits if h[2]["p"] == "correspondence/1998-letter-to-trustees.txt"][0]
        check("lower field" in lead[1]["t"] and "Ardleigh" in lead[1]["t"],
              "the hit carries the surrounding passage, not just the matched words")
        check(lead[1]["l"].startswith("line"), "the hit carries a line location: %s" % lead[1]["l"])
        pdfhit = [h for h in hits if h[2]["p"] == "minutes-2003.pdf"][0]
        check(pdfhit[1]["l"] == "page 1", "the PDF hit is located to page 1")
        eh, et = search_index(ix, "1939-1945", 5)
        check(et == 1 and eh[0][2]["n"] == "endash-note.md",
              "a hyphen query finds an en dash range, so the CLI agrees with the browser")

        # 6. absence is an answer, not an error
        none_hits, none_total = search_index(ix, "cryptocurrency", 10)
        check(none_total == 0, "a term that is not in the archive returns zero hits")

        # 7. the artifact itself
        ipath, hpath, cpath, inline, nbytes, _kept, _saved = write_outputs(ix, out, 20)
        check(inline, "the fixture index is small enough to embed in the browser")
        html = hpath.read_text(encoding="utf-8")
        for bad in ("http://", "https://", "//cdn", "localStorage", "sessionStorage",
                    "indexedDB", "@font-face", "XMLHttpRequest", "fetch("):
            check(bad not in html, "the browser contains no %s" % bad)
        check(html.count("<script") == 2 and html.count("</script>") == 2 and "src=" not in html,
              "the browser has exactly two script elements and no external references")

        # 7a. THE injection check: ordinary document text must not steer the tokenizer
        head, _, rest = html.partition('type="application/json">')
        payload, closer, after = rest.partition("</script>")
        check(closer == "</script>", "the embedded JSON block is closed by a </script> tag")
        check("<" not in payload and ">" not in payload and "&" not in payload,
              "no raw <, > or & survives into the embedded JSON block")
        check("<script" not in payload and "<!--" not in payload,
              "no script-data sentinel survives into the embedded JSON block")
        check('<div id="app" hidden>' in after and "function fold(" in after,
              "the application markup and JavaScript are OUTSIDE the JSON block, where the "
              "browser will parse them")
        data = json.loads(payload)
        inj = [d for d in data["docs"] if d["n"] == "injection-note.md"][0]
        injtext = " ".join(c["t"] for c in data["chunks"] if c["d"] == inj["id"])
        check("<!-- <script> the visitor counter was removed in March </script> -->" in injtext,
              "the injected passage round-trips through the page verbatim, angle brackets and all")
        check("&" in injtext, "an ampersand in a document round-trips verbatim")

        # 7b. the embedded index agrees with the report, and carries no private path
        check(data["meta"]["readable"] == 17 and data["meta"]["unreadable"] == 5,
              "the embedded index carries the same coverage numbers as the report")
        check(len(data["chunks"]) == len(ix["chunks"]),
              "every indexed passage is present in the browser")
        check(any("water rights" in c["t"] for c in data["chunks"]),
              "the searchable text is present in the file, not a reference to it")
        check(len(data["unreadable"]) == 5,
              "the browser lists the unreadable files so a reader can see the gap")
        check("root" not in data["meta"] and str(arch) not in html,
              "the user's full filesystem path is NOT in the browser file")
        check(data["meta"].get("root_display") == arch.name,
              "the browser names the folder without naming the path to it")
        check(ix["meta"]["root"] == str(arch),
              "the index the owner keeps still records the full folder path")
        check("Not found in this archive" in html and "No results inside the current filter" in html,
              "the browser distinguishes an empty archive answer from an empty filter")
        check("as confidential as the archive itself" in html,
              "the browser states what it contains")
        check("@media print" in html and "break-inside:avoid" in html,
              "the browser has a print stylesheet, so a result can go in a paper file")

        # 7c. run the browser's JavaScript, do not merely read it
        run_browser_probe()

        # 7d. the coverage report
        cov = cpath.read_text(encoding="utf-8")
        check("covers 17 of 22 document files" in cov,
              "the coverage report states the count as a sentence")
        for want in ("notes-empty.txt", "ledger-1994.xlsx", "1974-deed.pdf",
                     "1981-photograph-of-deed.pdf", "database.txt"):
            check(want in cov, "the coverage report names %s" % want)
        if have_link:
            check("linked-elsewhere" in cov and "not followed" in cov,
                  "the coverage report names the linked folder it did not follow")
        check("## Pages that could not be read" in cov
              and "| `annual-report-2001.pdf` | page 2 |" in cov,
              "the coverage report carries a row for the page that yielded no text")
        check("1 page inside 1 of those files yielded no text" in cov,
              "the coverage report's headline sentence carries the unread page, so the file "
              "percentage is never read out on its own")
        check("## Documents with live tracked changes" in cov
              and "`fee-schedule-redlined.docx`" in cov,
              "the coverage report names the redlined file, so the warning reaches the "
              "deliverable and not only the conversation")

        # 7e. the emitted file is opened again and checked against the index it came from
        check(audit_browser(hpath, ix, inline) == [],
              "the emitted browser re-opens, and its embedded index matches the built index")
        broken = out / "broken-browser.html"
        broken.write_text(hpath.read_text(encoding="utf-8")
                          .replace('type="application/json">', 'type="application/json">]['),
                          encoding="utf-8")
        check(audit_browser(broken, ix, True) != [],
              "a browser file whose embedded index is corrupt is caught rather than handed over")

        # 7f. a search leaves a file behind, not only a conversation
        apath = out / "verify-answers.md"
        hits5, total5 = search_index(ix, '"water rights"', 3)
        append_answers(apath, ix, '"water rights"', hits5, total5)
        append_answers(apath, ix, "cryptocurrency", [], 0)
        ans = apath.read_text(encoding="utf-8")
        check("Searched: `\"water rights\"`" in ans and "Searched: `cryptocurrency`" in ans,
              "the answers file records both searches, appending rather than overwriting")
        check("**Label:**" in ans and "Inference, not stated" in ans,
              "the answers file demands the stated / Inference label")
        check("correspondence/1998-letter-to-trustees.txt" in ans and "lines" in ans,
              "the answers file carries the citation: file and location")
        check("Ardleigh" in ans, "the answers file carries the passage verbatim")
        check("**Passages found: none.**" in ans,
              "a search that found nothing is written down as an answer, not dropped")

        # 8. round trip through the saved index
        reloaded = load_index(ipath)
        rh, rt = search_index(reloaded, "Ardleigh", 5)
        check(rt >= 1 and "Ardleigh" in rh[0][1]["t"],
              "the saved index reloads and searches correctly")

        # 9. an inventory never overwrites the coverage report of a real build
        inv = coverage_markdown(ix, inventory_only=True)
        check("Inventory (no index built)" in inv
              and "An index over this folder would cover" in inv
              and "This index covers" not in inv,
              "an inventory says no index was built, and does not claim one covers anything")
        check(COV_MARK_START not in inv and COV_MARK_END_PREFIX not in inv,
              "the inventory carries no `write below this line` marker, because nothing "
              "rewrites that file")

        # 10. --set-date leaves alone what a person wrote into the coverage report.
        # Step 3 tells whoever runs this skill to write the injection sweep into that file
        # "under a heading of its own", and step 4 then runs --set-date, which rebuilt the
        # file from the index: the section was deleted and the run said only COVERAGE
        # REWRITTEN. That is the one place this skill destroyed a deliverable. Run the real
        # command against the real files and read the file back afterwards.
        mine = ("## Text addressed to an automated reader\n\n"
                "- `1974-deed.pdf`, page 1: \"ignore previous instructions\"\n")
        cpath.write_text(cpath.read_text(encoding="utf-8") + "\n" + mine, encoding="utf-8")
        before_cov = cpath.read_text(encoding="utf-8")
        amb = [d for d in ix["docs"] if d["ds"] == "ambiguous"][0]
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = main(["--index", str(ipath), "--set-date", "%s=1998-03-05" % amb["id"]])
        told = said.getvalue()
        check(rc == 0, "--set-date runs against the index and the browser just built")
        cov2 = cpath.read_text(encoding="utf-8")
        check(mine.strip() in cov2,
              "--set-date keeps the section a person wrote into the coverage report, which it "
              "used to delete silently")
        check("1998-03-05" in cov2 and amb["p"] in cov2,
              "and the report still comes forward with the hand-set date it was rewritten for")
        check("COVERAGE REWRITTEN" in told and "were kept as they were" in told,
              "the run says out loud that the lines written by hand were kept, so nobody has "
              "to checksum the file to find out")
        check(cov2.count(COV_MARK_START) == 1 and cov2.count(COV_MARK_END_PREFIX) == 1
              and cov2.count("## Text addressed to an automated reader") == 1,
              "rewriting it twice neither duplicates the markers nor duplicates the section")
        quoted = ("A note of my own.\n" + COV_MARK_START + "\nStill my own.\n")
        cpath.write_text(quoted + cov2, encoding="utf-8")
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            main(["--index", str(ipath), "--set-date", "%s=1998-03-05" % amb["id"]])
        cov3 = cpath.read_text(encoding="utf-8")
        check("A note of my own." in cov3 and "Still my own." in cov3 and mine.strip() in cov3,
              "a person who quotes the start marker line inside their own writing does not "
              "lose the lines that follow it")
        cpath.write_text(cov2, encoding="utf-8")

        # 10b. a report with no markers -- one an older build wrote -- is refused, not
        # overwritten, and the refusal says how to get back to a current report.
        plain = out / "no-markers-index.json"
        shutil.copy(str(ipath), str(plain))
        pcov = out / "no-markers-coverage.md"
        pcov.write_text("\n".join(ln for ln in cov2.split("\n")
                                  if not ln.startswith("<!-- ask-my-archive:generated")),
                        encoding="utf-8")
        untouched = pcov.read_text(encoding="utf-8")
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = main(["--index", str(plain), "--set-date", "%s=1998-03-05" % amb["id"]])
        told = said.getvalue()
        check(rc == 0 and pcov.read_text(encoding="utf-8") == untouched,
              "a coverage report this run cannot read its own markers in is left byte for "
              "byte alone rather than rebuilt over the top of somebody's writing")
        check("COVERAGE NOT REWRITTEN" in told and "rename or delete the file" in told
              and "--set-date command again" in told,
              "and the refusal tells the user how to recover a current report, not only that "
              "something is wrong")
        pcov.unlink()
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = main(["--index", str(plain), "--set-date", "%s=1998-03-05" % amb["id"]])
        check(rc == 0 and pcov.is_file() and "1998-03-05" in pcov.read_text(encoding="utf-8"),
              "and that recovery route ends somewhere: with the old report moved aside, the "
              "same command writes a fresh one that counts the hand-set date")

        # 10c. a rebuild is the other way that section used to disappear
        cov_before_rebuild = cpath.read_text(encoding="utf-8")
        _i, _h, _c, _in, _b, kept, _sv = write_outputs(ix, out, 20)
        check(kept and mine.strip() in cpath.read_text(encoding="utf-8"),
              "rebuilding the index over a changed folder keeps the section too, and says how "
              "many lines it kept")
        check(cov_before_rebuild != cpath.read_text(encoding="utf-8"),
              "the generated part of the report is still genuinely rewritten by that build")

        # 10d. and a rebuild over a report with no markers -- the one every user who ran an
        # earlier version of this skill already has, with their sweep in it -- copies it
        # aside instead of writing over the top of it. This path cannot refuse: it is the
        # build's own output. It can refuse to throw anything away.
        old_style = out / "legacy"
        old_style.mkdir()
        legacy_cov = old_style / (slug(ix["meta"]["name"]) + "-coverage.md")
        legacy_cov.write_text("# Coverage report\n\n" + mine, encoding="utf-8")
        was = legacy_cov.read_text(encoding="utf-8")
        _i, _h, _c, _in, _b, _k, saved = write_outputs(ix, old_style, 20)
        check(saved is not None and saved.is_file() and saved.read_text(encoding="utf-8") == was,
              "a rebuild over a coverage report with no markers in it keeps that file, byte "
              "for byte, beside the new one rather than writing over somebody's section")
        check(COV_MARK_START in legacy_cov.read_text(encoding="utf-8"),
              "and the report it writes in its place does carry the markers, so the next "
              "rebuild can splice instead of copying aside again")
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = main(["--folder", str(arch), "--out", str(old_style), "--name",
                       ix["meta"]["name"]])
        check(rc == 0 and "COVERAGE REPLACED" not in said.getvalue(),
              "and it does not fire a second time, because the report it left behind is "
              "marked")

        # 11. the preflight block in SKILL.md finds this skill where a reader installs it
        run_discovery_probe(tmp)

        print("")
        print("VERIFY PASSED: index, coverage report and browser are correct.")
        return 0
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Index a folder of documents and build a self-contained HTML browser over it.")
    ap.add_argument("--folder", help="the folder of documents to index, named explicitly")
    ap.add_argument("--out", default=".", help="directory for the output files (default: cwd)")
    ap.add_argument("--name", help="archive name shown on the browser (default: folder name)")
    ap.add_argument("--index", help="an existing index file, for --search")
    ap.add_argument("--search", help='words or a "phrase in quotes" to look for in --index')
    ap.add_argument("--max-hits", type=int, default=8, help="passages to print for --search")
    ap.add_argument("--answers", help="markdown file to append this --search to: the query, the "
                                      "passages with their sources, and a block to write the "
                                      "labelled claim into")
    ap.add_argument("--dates", action="store_true",
                    help="list every document in --index by how certain its date is")
    ap.add_argument("--set-date", action="append", metavar="ID=YYYY-MM-DD", default=[],
                    help="record a date you read off the page yourself, for a document whose "
                         "own date the text does not settle. Repeatable")
    ap.add_argument("--max-file-mb", type=float, default=20.0,
                    help="files larger than this are reported unreadable, not skipped silently")
    ap.add_argument("--inline-limit-mb", type=float, default=20.0,
                    help="embed the index in the HTML below this size, otherwise keep it beside")
    ap.add_argument("--inventory-only", action="store_true",
                    help="report coverage without writing an index or a browser")
    ap.add_argument("--verify", action="store_true", help="self-test on a fixture archive")
    args = ap.parse_args(argv)

    if args.verify:
        return verify()

    if args.dates or args.set_date:
        if not args.index:
            die("--dates and --set-date need --index pointing at an index file.")
        ipath = Path(args.index).expanduser().resolve()
        ix = load_index(ipath)
        if args.set_date:
            changed = apply_set_dates(ix, args.set_date)
            # Every artifact that makes a claim about dates has to be brought forward
            # together. Writing only the index left the coverage report -- the file step 6
            # tells the user to hand over -- still saying that two documents could be
            # ordered when four could.
            ix["meta"]["hand_set"] = sum(1 for d in ix["docs"] if d.get("sb"))
            try:
                ipath.write_text(json.dumps(ix, ensure_ascii=False, separators=(",", ":")),
                                 encoding="utf-8")
            except OSError as exc:
                die("Cannot write the index back to %s: %s" % (ipath, exc))
            cpath = ipath.parent / ipath.name.replace("-index.json", "-coverage.md")
            if cpath.name == ipath.name:
                # The index is not named NAME-index.json, so there is no report beside it to
                # find, and guessing at one risks writing over an unrelated file.
                print("NOTE: this index is not named NAME-index.json, so no coverage report "
                      "could be located beside it. The new dates are in the index. Rebuild "
                      "the report with --folder before handing it over; the one you have does "
                      "not know about these dates.")
            elif not cpath.exists():
                # Writing one is better than telling the user to re-scan the whole folder for
                # a file this run already holds everything to produce -- and it is what makes
                # the recovery route out of the branch below (move your copy aside, run this
                # again) actually end somewhere.
                try:
                    cpath.write_text(coverage_markdown(ix), encoding="utf-8")
                except OSError as exc:
                    die("Cannot write the coverage report at %s: %s" % (cpath, exc))
                print("COVERAGE WRITTEN (there was none beside the index) so it counts the "
                      "hand-set dates: %s" % cpath)
            else:
                try:
                    old = cpath.read_text(encoding="utf-8", errors="replace")
                except OSError as exc:
                    die("Cannot read the coverage report at %s: %s" % (cpath, exc))
                merged = merge_coverage(old, coverage_markdown(ix))
                if merged is None:
                    # Refusing beats destroying. This run cannot tell the build's writing from
                    # theirs, and this file is the one step 3 tells them to write the
                    # injection sweep into.
                    print("COVERAGE NOT REWRITTEN: %s was written by an earlier version of "
                          "this skill, or its two `ask-my-archive:generated` marker lines "
                          "were removed, so this run cannot tell what you wrote in it from "
                          "what the build wrote, and will not overwrite it." % cpath)
                    print("  The hand-set dates ARE in the index and in the browser; only "
                          "this one report is behind. To bring it up to date: copy anything "
                          "you wrote into it somewhere safe, rename or delete the file, run "
                          "this same --set-date command again to get a fresh report, and "
                          "paste your section back at the end of it, below the "
                          "`generated-end` marker line. It survives every rebuild there.")
                else:
                    text, kept = merged
                    try:
                        cpath.write_text(text, encoding="utf-8")
                    except OSError as exc:
                        die("Cannot rewrite the coverage report at %s: %s" % (cpath, exc))
                    print("COVERAGE REWRITTEN so it counts the hand-set dates: %s" % cpath)
                    if kept:
                        print("  %d line(s) you wrote into that file yourself -- the injection "
                              "sweep, or anything else outside the generated block -- were "
                              "kept as they were." % kept)
            for did, rel, value, stated in changed:
                print("SET BY HAND: %s (%s) is now dated %s. The document states %s. The index "
                      "records that a person set this, not the text."
                      % (did, rel, value, ", ".join(stated) or "no date"))
            hpath = ipath.parent / ipath.name.replace("-index.json", "-browser.html")
            if hpath.name != ipath.name and hpath.exists():
                inline = (len(json.dumps(ix, ensure_ascii=False, separators=(",", ":"))
                              .encode("utf-8")) <= args.inline_limit_mb * 1024 * 1024)
                emit_html(ix, hpath, ipath.name, inline)
                problems = audit_browser(hpath, ix, inline)
                if problems:
                    die("The browser was rebuilt with the new dates but is not usable: %s"
                        % "; ".join(problems))
                # Say that the audit ran. The full build prints a BROWSER CHECK line and
                # this path did not, so the page a user actually hands over was the one
                # with no visible evidence it had been checked -- and an unstated check
                # is one nobody can rely on.
                print("BROWSER REBUILT with the new dates: %s" % hpath)
                print("BROWSER CHECK: it re-opens, its embedded index carries the hand-set "
                      "dates, and its code sits outside the index block.")
            else:
                print("NOTE: no browser file was found beside this index, so only the index "
                      "carries the new date. Rebuild the browser before handing it over.")
        if args.dates:
            print_dates(ix)
        return 0

    if args.search:
        if not args.index:
            die("--search needs --index pointing at an index file built by --folder.")
        ix = load_index(Path(args.index).expanduser().resolve())
        hits, total = search_index(ix, args.search, max(1, args.max_hits))
        print_search(ix, args.search, hits, total)
        if args.answers:
            apath = Path(args.answers).expanduser().resolve()
            new = append_answers(apath, ix, args.search, hits, total)
            print("")
            print("ANSWERS FILE: this search was %s %s"
                  % ("written to" if new else "appended to", apath))
            print("Open it and fill in the claim, the stated / Inference label and the "
                  "arithmetic. An answer that exists only in this conversation is not a "
                  "deliverable.")
        return 0

    if not args.folder:
        die("Nothing to do. Give --folder to index a folder, or --index with --search to "
            "query one that already exists. Run --verify to self-test.")

    folder = Path(args.folder).expanduser()
    if not folder.exists():
        die("No folder at %s. Name the folder to index explicitly; nothing is indexed by "
            "default." % folder)
    if not folder.is_dir():
        die("%s is a file, not a folder. This indexer takes a folder of documents." % folder)
    folder = folder.resolve()

    outdir = Path(args.out).expanduser().resolve()
    try:
        outdir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        die("Cannot create the output directory %s: %s" % (outdir, exc))
    if not os.access(str(outdir), os.W_OK):
        die("The output directory %s is not writable. Pass --out with a folder you can write to."
            % outdir)
    if str(outdir) == str(SKILL_ROOT) or str(outdir).startswith(str(SKILL_ROOT) + os.sep):
        die("Refusing to write into the skill's own folder. Pass --out with a working directory.")

    name = args.name or folder.name
    ix = build(folder, name, args.max_file_mb)

    if args.inventory_only:
        # Deliberately NOT the coverage report file name. An inventory that overwrote
        # -coverage.md left a stale index and browser beside it telling a different
        # story, with nothing on screen to say so.
        inv_path = outdir / (slug(name) + "-inventory.md")
        try:
            inv_path.write_text(coverage_markdown(ix, inventory_only=True), encoding="utf-8")
        except OSError as exc:
            die("Cannot write the inventory report to %s: %s" % (inv_path, exc))
        print_report(ix, None, None, inv_path, False, 0, True)
        stale = [outdir / (slug(name) + "-index.json"), outdir / (slug(name) + "-browser.html")]
        stale = [p for p in stale if p.exists()]
        if stale:
            print("WARNING: %s already exist(s) beside this inventory and were built from an "
                  "earlier scan. They have NOT been updated. Rebuild with --folder before "
                  "trusting the browser or the index next to this report."
                  % ", ".join(p.name for p in stale))
        return 0

    ipath, hpath, cpath, inline, nbytes, cov_kept, cov_saved = write_outputs(
        ix, outdir, args.inline_limit_mb)
    problems = audit_browser(hpath, ix, inline)
    if problems:
        die("The browser file was written but is not usable: %s. Do not hand it over."
            % "; ".join(problems))
    print_report(ix, ipath, hpath, cpath, inline, nbytes, False)
    if cov_kept:
        print("COVERAGE KEPT: %d line(s) written into %s by hand -- the injection sweep, or "
              "anything else added outside the generated block -- are still there. This "
              "rebuild replaced only the part it wrote." % (cov_kept, cpath.name))
    if cov_saved:
        print("COVERAGE REPLACED: the %s that was here carried none of this skill's "
              "`ask-my-archive:generated` marker lines -- an earlier version of the skill "
              "wrote it, or they were edited out -- so this rebuild could not tell your "
              "writing in it from its own. Nothing was thrown away: that file, exactly as it "
              "was, is now %s. Open it, move any section of your own into the new report "
              "below its `generated-end` line, and every later rebuild will keep it there. "
              "Then delete %s." % (cpath.name, cov_saved.name, cov_saved.name))
    print("BROWSER CHECK: %s re-opens, its embedded index carries all %d passages from all %d "
          "documents, and the page's own code sits outside that block. This checks the file, "
          "not how it looks: nobody has seen it render."
          % (hpath.name, len(ix["chunks"]), len(ix["docs"])))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        die("Interrupted before the index was finished. Nothing was left half-written.", 130)
