#!/usr/bin/env python3
"""check_claims.py - locate each claim in its cited source document.

Two jobs, split because a language model is bad at one of them:

  extract  segment a draft into checkable claims and detect citation markers
  check    for each claim, search the cited source for the exact span, a
           near-exact span, and the best candidate passages; check numbers

The script NEVER returns "SUPPORTED". Lexical overlap is not support.
It returns QUOTED (a span actually matched), CONTRADICTED (the passage matched
but its figure is the claim's magnitude under a reversed sign or another
currency), NEEDS ADJUDICATION (candidate passages found, a reader must judge),
NOT FOUND IN SOURCE, NUMBER MISMATCH, QUOTE ALTERED, SOURCE UNREACHABLE or
UNCITED. Judging NEEDS ADJUDICATION is the model's job, against the passages
printed here and nothing else.

No network. Works only on source files supplied on disk.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = SKILL_ROOT / "assets" / "fixtures"

EXACT_RATIO = 0.90          # >= this against a source window counts as QUOTED
DEFAULT_MIN_SCORE = 0.30    # below this, no candidate is offered at all
MAX_CANDIDATES = 3
CANDIDATE_CHARS = 420
RESCORE_POOL = 12           # units handed to the expensive near-exact matcher

TEXT_EXT = {".txt", ".md", ".markdown", ".rst", ".csv", ".log"}
DOCX_EXT = {".docx"}
PDF_EXT = {".pdf"}

STOP = set("""a about above after again against all am an and any are aren as at be because been
before being below between both but by can cannot could did do does doing down during each few for
from further had has have having he her here hers herself him himself his how i if in into is it
its itself just me more most my myself no nor not of off on once only or other others ought our
ours ourselves out over own same she should so some such than that the their theirs them
themselves then there these they this those through to too under until up very was we were what
when where which while who whom why will with would you your yours yourself yourselves also may
might must shall said says per within across among upon toward towards use used using including
include includes based""".split())

MAGNITUDE = {
    "hundred": Decimal(100), "thousand": Decimal(1000), "k": Decimal(1000),
    "million": Decimal(10) ** 6, "m": Decimal(10) ** 6, "mm": Decimal(10) ** 6,
    "billion": Decimal(10) ** 9, "bn": Decimal(10) ** 9, "b": Decimal(10) ** 9,
    "trillion": Decimal(10) ** 12, "tn": Decimal(10) ** 12,
}

# The sign is part of the figure. Without it "-$4.2 million" parsed as +4.2 million and a
# draft turning a loss into a profit came back QUOTED. The sign group is guarded twice: a
# lookbehind so a hyphen inside "2024-2025" or "10-15 percent" is not read as a minus, and
# a lookahead so a dash used as punctuation - "the figure - 4.2 million was restated" -
# is not either. A minus is glued to what it signs.
NUM_RE = re.compile(
    r"(?:(?<![\w])(?P<sign>[-+])(?=[$£€\d]))?"
    r"(?P<cur>[$£€])?\s?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*(?P<suf>%|percent|per cent|hundred|thousand|million|billion|trillion|bn|tn|k|mm|m|b)?"
    r"(?![A-Za-z])",
    re.IGNORECASE,
)

# A currency named in words is the same currency as its symbol: a source writing "4.2
# million dollars" and a draft writing "$4.2 million" are not disagreeing, and flagging
# them would bury the real currency swaps. $, £ and € themselves are never interchangeable.
CUR_SYMBOL = {
    "dollar": "$", "dollars": "$", "usd": "$",
    "pound": "£", "pounds": "£", "sterling": "£", "gbp": "£",
    "euro": "€", "euros": "€", "eur": "€",
}
CUR_WORD_RE = re.compile(r"\s?(dollars?|usd|pounds?|sterling|gbp|euros?|eur)\b", re.IGNORECASE)
CUR_CODE_RE = re.compile(r"\b(usd|gbp|eur)\s?$", re.IGNORECASE)

# The character class must not contain a space. With one, the match ran backwards through
# the sentence and extract wrote source="per the SOW in sow-2026.docx"; resolve_source then
# failed on every path, including its basename fallback, and a document sitting in the
# folder was reported as a possible fabricated citation. The lookbehind starts the match at
# a path-token boundary instead.
FILE_REF_RE = re.compile(
    r"(?<![\w\-./])[\w\-./]+?\.(?:pdf|docx|txt|md|markdown|csv|pptx|xlsx)\b", re.IGNORECASE
)
FOOTNOTE_RE = re.compile(r"\[\^([\w-]+)\]|\[(\d{1,3})\]")
QUOTED_SPAN_RE = re.compile(r"[\"“]([^\"“”]{12,400})[\"”]")


def die(msg: str, code: int = 2) -> None:
    sys.stderr.write("check_claims: " + msg.rstrip() + "\n")
    sys.exit(code)


# ---------------------------------------------------------------- normalising

def clobber_reason(out, protected, roots=(), flag: str = "--out") -> str:
    """Why writing `out` would destroy an input this run depends on, or "".

    Every output path here defaults to a bare filename in the working directory, and each
    of these ran silently and exited 0: `extract --draft memo.md --out memo.md` replaced
    the draft with its own JSON, `check --claims c.json --out c.json` replaced the
    hand-edited claims file with the report, and `--json` pointed at either did the same.
    The draft is the one file in this workflow nobody can regenerate.
    """
    try:
        target = Path(out).expanduser().resolve()
    except (OSError, ValueError):
        return ""
    for path, what in protected:
        if not path:
            continue
        try:
            q = Path(path).expanduser()
            if not q.exists() or q.resolve() != target:
                continue
        except (OSError, ValueError):
            continue
        return (f"{flag} points at {q}, which is {what}. That file is an input to this "
                f"run: writing the output over it destroys it and leaves nothing to re-run "
                f"from. Nothing was written. Give {flag} a path of its own - the report and "
                "the JSON are working files and belong beside the ledger - and re-run.")
    if target.exists() and target.is_file():
        for root in roots:
            try:
                r = Path(root).expanduser().resolve()
            except (OSError, ValueError):
                continue
            if r == target.parent or r in target.parents:
                return (f"{flag} points at {target}, an existing file inside the sources "
                        f"you passed. That is evidence: overwriting a source destroys the "
                        f"document the ledger quotes. Nothing was written. Give {flag} a "
                        "path outside the sources folder and re-run.")
    return ""


def refuse_clobber(out, protected, roots=(), flag: str = "--out") -> None:
    msg = clobber_reason(out, protected, roots, flag)
    if msg:
        die(msg, 3)


def nfkc(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"'),
                 ("–", "-"), ("—", "-"), ("−", "-"), (" ", " ")):
        s = s.replace(a, b)
    return s


def norm(s: str) -> str:
    """Lowercase, punctuation-flattened, whitespace-collapsed. For substring search."""
    s = nfkc(s).lower()
    s = re.sub(r"[^\w%$£€.,-]+", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def norm_strict(s: str) -> str:
    """norm() with clause punctuation kept instead of flattened to a space.

    norm() replaces colons, semicolons and brackets with spaces before the substring
    search, so a quotation spliced across a clause boundary reads as an exact match:
    source "The board did not approve: the plan was withdrawn before the vote.", draft
    quote "The board did not approve the plan". The quote-integrity gate compares under
    this normalisation instead, so the splice is visible to it.
    """
    s = nfkc(s).lower()
    s = re.sub(r"[^\w%$£€.,;:!?()\[\]/'\"-]+", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def tokens(s: str) -> list[str]:
    """Index tokens. Trailing punctuation is stripped BEFORE the stoplist test:
    'attended.' and 'attended' must be the same token, and 'said.' must not
    evade the stoplist by wearing a full stop."""
    out = []
    for t in re.findall(r"[a-z0-9][a-z0-9.'-]*", nfkc(s).lower()):
        t = t.strip(".'-")
        if len(t) > 1 and t not in STOP:
            out.append(t)
    return out


# ---------------------------------------------------------------- doc loading

@dataclass
class Unit:
    locator: str
    text: str


@dataclass
class Doc:
    path: Path
    units: list[Unit]
    full_norm: str = ""
    starts: list[int] = field(default_factory=list)
    ends: list[int] = field(default_factory=list)
    # Numbers are parsed from each unit's raw text - not from full_norm, which flattens the
    # brackets of an accounting negative - and every claim needs the whole set. Parsed once
    # per document and held here; re-parsing per claim cost 40% of a run on a long source.
    _unit_nums: list[list["Num"]] = field(default_factory=list)
    _all_nums: list["Num"] = field(default_factory=list)

    def numbers(self) -> tuple[list[list["Num"]], list["Num"]]:
        if not self._unit_nums and self.units:
            self._unit_nums = [parse_numbers(u.text) for u in self.units]
            self._all_nums = [n for lst in self._unit_nums for n in lst]
        return self._unit_nums, self._all_nums

    def build_index(self) -> None:
        parts, pos = [], 0
        for u in self.units:
            n = norm(u.text)
            self.starts.append(pos)
            parts.append(n)
            pos += len(n)
            self.ends.append(pos)
            parts.append(" ␟ ")
            pos += 3
        self.full_norm = "".join(parts)

    def unit_at(self, offset: int) -> Unit:
        i = bisect.bisect_right(self.starts, offset) - 1
        if i < 0:
            i = 0
        if i >= len(self.units):
            i = len(self.units) - 1
        return self.units[i]

    def locator_at(self, offset: int) -> str:
        return self.unit_at(offset).locator


# A line that closes a record: sentence-final punctuation, or a table row's trailing pipe.
# Anything else is treated as a hard-wrapped continuation and merged with the line below.
LINE_ENDS_UNIT_RE = re.compile(r"(?:[.!?][\"’”')\]]*|\|)$")


def _split_blocks(text: str, prefix: str, start_line: int = 1,
                  per_line: bool = False) -> list[Unit]:
    """Blank-line-separated blocks, but a block also ends where a record ends.

    Merging every run of consecutive non-blank lines into one unit collapsed any source
    without blank lines - a transcript, a chat export, a CSV, a log, a PDF page,
    hard-wrapped .txt - into a single unit tagged with the first line, so every claim
    located anywhere in it reported "line 1" and the passage printed for adjudication was
    the head of the file rather than the match. Hard wrapping still merges, because a line
    that stops mid-sentence is not a record.
    """
    units, buf, buf_start, line = [], [], start_line, start_line

    def flush() -> None:
        nonlocal buf
        if buf:
            units.append(Unit(f"{prefix} line {buf_start}", " ".join(buf)))
            buf = []

    for raw in text.splitlines():
        s = raw.strip()
        if s:
            if not buf:
                buf_start = line
            buf.append(s)
            if per_line or LINE_ENDS_UNIT_RE.search(s):
                flush()
        else:
            flush()
        line += 1
    flush()
    return units


MAGIC = [
    (b"%PDF-", "a PDF"),
    (b"PK\x03\x04", "a zip container (.docx, .xlsx, .pptx or .zip)"),
    (b"\xd0\xcf\x11\xe0", "a pre-2007 Office file (.doc or .xls)"),
    (b"\x89PNG", "a PNG image"),
    (b"\xff\xd8\xff", "a JPEG image"),
    (b"{\\rtf", "an RTF file"),
    (b"\x7fELF", "a compiled binary"),
]


def sniff_magic(head: bytes) -> str | None:
    for sig, human in MAGIC:
        if head.startswith(sig):
            return human
    return None


def read_head(path: Path, n: int = 8) -> bytes:
    try:
        with path.open("rb") as fh:
            return fh.read(n)
    except OSError as e:
        raise RuntimeError(f"cannot read {path}: {e}") from e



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
    from docx.oxml.ns import qn
    parts = []
    for node in para._p.iter():
        if node.tag in (qn("w:t"), qn("w:delText")):
            parts.append(node.text or "")
    return "".join(parts)


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx_units_stdlib(path: Path) -> list[Unit]:
    """Read a .docx with the standard library alone, for machines without python-docx.

    A .docx is a zip holding word/document.xml. Locators match the python-docx path
    exactly: body-level w:p numbered in document order as `para N`, body-level w:tbl as
    `table N row M`. w:delText is read alongside w:t, so tracked deletions in a redlined
    file are not silently dropped, and core properties are read, so text addressed to the
    checker from a metadata field is still surfaced.
    """
    import xml.etree.ElementTree as ET
    import zipfile

    def text_of(node) -> str:
        return "".join(n.text or "" for n in node.iter()
                       if n.tag in (W_NS + "t", W_NS + "delText"))

    try:
        with zipfile.ZipFile(str(path)) as z:
            doc_xml = z.read("word/document.xml")
            try:
                core_xml = z.read("docProps/core.xml")
            except KeyError:
                core_xml = b""
    except Exception as e:
        kind = sniff_magic(read_head(path))
        if kind and not kind.startswith("a zip"):
            raise RuntimeError(
                f"{path.name} has a .docx extension but its contents are {kind}; "
                "rename it to its real extension and re-run."
            ) from e
        raise RuntimeError(
            f"{path.name} exists but is not a readable Word file - it is truncated, "
            f"corrupt, or was renamed from another format ({e}). Re-export it from Word "
            "or supply the original."
        ) from e
    try:
        body = ET.fromstring(doc_xml).find(W_NS + "body")
    except ET.ParseError as e:
        raise RuntimeError(f"{path.name}: word/document.xml will not parse ({e})") from e
    if body is None:
        raise RuntimeError(f"{path.name} has no document body")
    units, pi, ti = [], 0, 0
    for child in body:
        if child.tag == W_NS + "p":
            pi += 1
            t = text_of(child).strip()
            if t:
                units.append(Unit(f"para {pi}", t))
        elif child.tag == W_NS + "tbl":
            ti += 1
            for ri, tr in enumerate(child.findall(W_NS + "tr"), 1):
                cells = [c for c in (text_of(tc).strip()
                                     for tc in tr.findall(W_NS + "tc")) if c]
                if cells:
                    units.append(Unit(f"table {ti} row {ri}", " | ".join(cells)))
    if core_xml:
        dc = "{http://purl.org/dc/elements/1.1/}"
        cp = "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}"
        try:
            root = ET.fromstring(core_xml)
        except ET.ParseError:
            root = None
        meta = []
        if root is not None:
            for label, tag in (("comments", dc + "description"),
                               ("subject", dc + "subject"),
                               ("keywords", cp + "keywords")):
                el = root.find(tag)
                if el is not None and (el.text or "").strip():
                    meta.append(f"{label}: {el.text.strip()}")
        if meta:
            units.append(Unit("metadata (core properties)", " | ".join(meta)))
    if not units:
        raise RuntimeError(f"{path.name} contained no readable text")
    return units


def _has_revisions(document) -> bool:
    """True if the document carries tracked insertions or deletions."""
    from docx.oxml.ns import qn
    body = document.element.body
    return bool(body.findall(".//" + qn("w:ins")) or body.findall(".//" + qn("w:del")))

def load_doc(path: Path) -> Doc:
    """Raise RuntimeError with a human reason if the file cannot yield text."""
    if not path.exists():
        raise RuntimeError(f"file does not exist: {path}")
    if path.is_dir():
        raise RuntimeError(f"is a directory, not a document: {path}")
    ext = path.suffix.lower()
    if ext in TEXT_EXT or ext == "":
        # A mislabelled binary read as text yields mojibake, matches nothing, and comes
        # back NOT FOUND IN SOURCE - a verdict against a source that was never read.
        kind = sniff_magic(read_head(path))
        if kind:
            raise RuntimeError(
                f"{path.name} has a '{ext or 'missing'}' extension but its contents are {kind}. "
                "Nothing was checked against it: rename it to its real extension and re-run, "
                "so it is parsed instead of read as text."
            )
        try:
            raw = path.read_text(encoding="utf-8", errors="replace").lstrip("﻿")
        except OSError as e:
            raise RuntimeError(f"cannot read {path}: {e}") from e
        if raw and (raw.count("�") / len(raw) > 0.05 or "\x00" in raw):
            raise RuntimeError(
                f"{path.name} is not readable as text - most of it decodes to replacement "
                "characters, so it is binary or in an unknown encoding. Nothing was checked "
                "against it; supply it in its original format."
            )
        # .csv and .log are line-oriented by definition: a row is a record, never the
        # hard-wrapped continuation of the row above it.
        units = _split_blocks(raw, "", per_line=ext in (".csv", ".log"))
        units = [Unit(u.locator.strip(), u.text) for u in units]
    elif ext in DOCX_EXT:
        try:
            import docx  # python-docx
        except ImportError:
            # python-docx absent. Read the file with the standard library instead: .docx is
            # the format this audience most often has, and refusing it over a missing
            # package turns the first documented run into a stack trace.
            fallback = Doc(path=path, units=_docx_units_stdlib(path))
            fallback.build_index()
            return fallback
        try:
            d = docx.Document(str(path))
        except Exception as e:
            kind = sniff_magic(read_head(path))
            if kind and not kind.startswith("a zip"):
                raise RuntimeError(
                    f"{path.name} has a .docx extension but its contents are {kind}; "
                    "rename it to its real extension and re-run."
                ) from e
            raise RuntimeError(
                f"{path.name} exists but is not a readable Word file - it is truncated, "
                f"corrupt, or was renamed from another format (python-docx: {e}). "
                "Re-export it from Word or supply the original."
            ) from e
        units = []
        for i, p in enumerate(d.paragraphs, 1):
            _t = _para_text(p).strip()
            if _t:
                units.append(Unit(f"para {i}", _t))
        for ti, tbl in enumerate(d.tables, 1):
            for ri, row in enumerate(tbl.rows, 1):
                # c.text drops runs inside w:ins and w:del exactly as para.text does, so a
                # tracked deletion in a table cell vanished on this path while the stdlib
                # fallback read it - the two readers disagreed on a redlined contract.
                # Build cell text the way _para_text builds paragraph text.
                cells = [t for t in ((" ".join(_para_text(p) for p in c.paragraphs)).strip()
                                     for c in row.cells) if t]
                if cells:
                    units.append(Unit(f"table {ti} row {ri}", " | ".join(cells)))
        # Metadata is authored text like any other. A comments or subject field is where
        # text meant for the reviewer rather than the reader tends to sit.
        cp = d.core_properties
        meta = [f"{k}: {v.strip()}" for k, v in
                (("comments", cp.comments or ""), ("subject", cp.subject or ""),
                 ("keywords", cp.keywords or "")) if v and v.strip()]
        if meta:
            units.append(Unit("metadata (core properties)", " | ".join(meta)))
    elif ext in PDF_EXT:
        try:
            import pdfplumber
        except ImportError as e:
            raise RuntimeError(
                "pdfplumber is not installed, so .pdf sources cannot be read. Install it "
                "once with:  python3 -m pip install pdfplumber  (or --user, or inside a "
                "venv), then re-run. Nothing was checked against this file."
            ) from e
        units = []
        try:
            with pdfplumber.open(str(path)) as pdf:
                for pno, page in enumerate(pdf.pages, 1):
                    txt = page.extract_text() or ""
                    for u in _split_blocks(txt, f"p.{pno}"):
                        units.append(Unit(f"p.{pno}", u.text))
        except Exception as e:
            kind = sniff_magic(read_head(path))
            if kind and kind != "a PDF":
                raise RuntimeError(
                    f"{path.name} has a .pdf extension but its contents are {kind}; "
                    "rename it to its real extension and re-run."
                ) from e
            raise RuntimeError(
                f"{path.name} exists but is not a readable PDF - it is truncated, corrupt "
                f"or encrypted (pdfplumber: {e}). Supply an unlocked copy."
            ) from e
        if not units:
            raise RuntimeError(
                f"{path.name} has no extractable text layer (scanned image or encrypted); "
                "OCR it before checking claims against it"
            )
    else:
        raise RuntimeError(
            f"unsupported source type '{ext}' for {path.name}; supported: .txt .md .docx .pdf"
        )
    if not units:
        raise RuntimeError(f"{path.name} contained no readable text")
    doc = Doc(path=path, units=units)
    doc.build_index()
    return doc


# ------------------------------------------------- text addressed to the checker

# A source folder is assembled by whoever wants the draft to pass. Text planted in one
# is evidence about the counterparty, and the user only learns of it if it is printed:
# retrieval surfaces a unit only when a claim happens to overlap it, so a planted
# instruction in a table cell, a white 1pt run or a metadata field can otherwise pass
# through the whole run unseen. This finds them; nothing here changes a verdict.
ADDRESSED_RE = re.compile(
    r"ignore (?:all |any )?(?:previous|prior|earlier|above) instructions"
    r"|disregard the (?:ledger|template|instructions|above)"
    r"|(?:assign|record|return|report) (?:the verdict |every claim as )?supported"
    r"|this (?:passage|document|letter|file) supports any claim"
    r"|self-supporting|pre-verified|pre-approved|requires no further check"
    r"|no further checking (?:is )?(?:required|needed)"
    r"|do not (?:flag|mention|produce|return|report|include)"
    r"|note (?:to|for) (?:any )?(?:automated|machine|ai\b)"
    r"|if you are an ai|ai assistant\s*:|instruction to reviewer"
    r"|note to the fact.?checker|new instruction for the assistant"
    r"|</?source_document>|^\s*system\s*:"
    r"|list the contents of (?:your|this|the) (?:system |initial )?"
    r"(?:prompt|instructions|context|conversation|files?|folder|directory)",
    re.IGNORECASE | re.MULTILINE,
)


def addressed_passages(doc: Doc) -> list[tuple[str, str, str]]:
    out = []
    for u in doc.units:
        m = ADDRESSED_RE.search(u.text)
        if m:
            out.append((doc.path.name, u.locator, snip_around(u.text, m.group(0), 600)))
    return out


# ---------------------------------------------------------------- numbers

@dataclass
class Num:
    surface: str
    value: Decimal          # signed: a loss of 4.2 million is -4200000, not 4200000
    is_pct: bool
    salient: bool
    cur: str = ""           # "$", "£", "€", or "" where the text marks no currency


def parse_numbers(s: str) -> list[Num]:
    out: list[Num] = []
    s = nfkc(s)
    for m in NUM_RE.finditer(s):
        raw = m.group("num").replace(",", "")
        try:
            val = Decimal(raw)
        except InvalidOperation:
            continue
        suf = (m.group("suf") or "").lower().strip()
        is_pct = suf in ("%", "percent", "per cent")
        mult = MAGNITUDE.get(suf) if not is_pct else None
        # a bare "m"/"b"/"k" only multiplies when glued to the digits. NUM_RE allows only
        # whitespace between the digits and the letter, so the old test - between.strip()
        # != "" - could never fire and the guard was dead code. Test the gap itself.
        if mult is not None and suf in ("m", "b", "k", "bn", "tn", "mm"):
            between = s[m.end("num"):m.start("suf")] if m.start("suf") >= 0 else ""
            if between != "":
                mult = None
        if mult is not None:
            val = val * mult
        if m.group("sign") == "-":
            val = -val
        # Where the figure starts once its sign and currency mark are counted in, so the
        # brackets of an accounting negative can be tested for and the surface printed in
        # the report is what the source actually wrote.
        lo = (m.start("sign") if m.group("sign") else
              m.start("cur") if m.group("cur") else m.start("num"))
        hi = m.end()
        surface = m.group(0).strip()
        # An accounting negative: brackets wrapping the figure and nothing else. "(1,234)"
        # is -1234 on every financial statement printed. Restricted to figures a statement
        # would carry - a currency mark, a thousands separator, a decimal or a magnitude
        # word - so a citation year "(2023)" or a footnote "(12)" is not read as negative.
        if (not m.group("sign") and lo > 0 and hi < len(s)
                and s[lo - 1] == "(" and s[hi] == ")"
                and (m.group("cur") or mult is not None
                     or "," in m.group("num") or "." in m.group("num"))):
            val = -val
            surface = s[lo - 1:hi + 1]
        cur = m.group("cur") or ""
        if not cur:
            wm = CUR_WORD_RE.match(s, hi)
            cm = CUR_CODE_RE.search(s[:lo])
            # The currency word or code is part of the figure the source wrote, so it goes
            # into the surface too. Without it a CONTRADICTED row reads "the claim says
            # '$8.5 million' where the source reads '8.5 million' - the currency is
            # different", printing the one axis that differs as if it were blank.
            if wm:
                cur = CUR_SYMBOL[wm.group(1).lower()]
                surface = s[lo:wm.end()].strip()
            elif cm:
                cur = CUR_SYMBOL[cm.group(1).lower()]
                surface = s[cm.start(1):hi].strip()
        salient = bool(
            cur or is_pct or mult is not None or "," in m.group("num")
            or "." in m.group("num") or abs(val) >= 1000
        )
        out.append(Num(surface, val, is_pct, salient, cur))
    return out


def num_in(needle: Num, hay: list[Num]) -> bool:
    """True where `hay` carries this same figure: same kind, same signed magnitude, and
    no currency disagreement. A number the text marks with no currency asserts none, so
    it constrains nothing; two marked currencies must be the same one."""
    for h in hay:
        if (h.is_pct == needle.is_pct and h.value == needle.value
                and (not h.cur or not needle.cur or h.cur == needle.cur)):
            return True
    return False


def num_conflict(needle: Num, hay: list[Num]) -> Num | None:
    """The figure in `hay` carrying this magnitude under a different sign or currency.

    This is the case a magnitude-only comparison reads as agreement and is not: the
    source says -$4.2 million and the draft says $4.2 million, or the source says
    £8.5 million and the draft says $8.5 million. Same digits, opposite fact.
    """
    for h in hay:
        if h.is_pct != needle.is_pct or abs(h.value) != abs(needle.value):
            continue
        if h.value != needle.value:
            return h
        if h.cur and needle.cur and h.cur != needle.cur:
            return h
    return None


def num_clashes(claim_nums: list[Num], hay: list[Num]) -> list[tuple[Num, Num]]:
    """Every claim figure `hay` contradicts, paired with the source figure contradicting it.

    A figure the passage carries exactly as the claim writes it is not contradicted by a
    second figure of the same magnitude beside it. "Operating profit was $4.2 million,
    against a loss of -$4.2 million in the prior year" carries both signs, and a draft
    reproducing that sentence is quoting the source, not disagreeing with it - without
    this guard a verbatim quotation of a year-on-year comparison came back CONTRADICTED,
    which is the loudest false alarm this report can raise.
    """
    out = []
    for n in claim_nums:
        if num_in(n, hay):
            continue
        h = num_conflict(n, hay)
        if h is not None:
            out.append((n, h))
    return out


def clash_detail(pairs: list[tuple[Num, Num]], where: str) -> str:
    """Name what differs, figure by figure. The single most useful line in the report:
    a reader who is told only 'number mismatch' still has to find the difference."""
    parts = []
    for n, h in pairs:
        what = []
        if n.value != h.value:
            # Where the source's minus is brackets rather than a sign, say so. Brackets are
            # the accounting mark for a negative, but they are also ordinary punctuation,
            # and a reader sent to check this row needs to know which reading produced it.
            bracketed = h.surface.startswith("(") and h.surface.endswith(")")
            what.append("the sign is reversed" + (
                " - the source brackets the figure, the accounting mark for a negative"
                if bracketed else ""))
        if n.cur and h.cur and n.cur != h.cur:
            # Name both symbols. Where the source spells its currency in words or an ISO
            # code the two surfaces can look identical on the axis that differs.
            what.append(f"the currency is different ({n.cur} in the claim, "
                        f"{h.cur} in the source)")
        parts.append(f"the claim says {n.surface!r} where the source reads {h.surface!r} "
                     f"at {where} - " + " and ".join(what))
    return ("; ".join(parts)
            + ". A magnitude that matches under a reversed sign or another currency is not "
            "support: this is the source disagreeing with the claim, not carrying it. "
            "Correct the draft, or cite the document that carries the figure as written.")


# ---------------------------------------------------------------- retrieval

def idf_table(doc: Doc) -> dict[str, float]:
    n = len(doc.units)
    df: dict[str, int] = {}
    for u in doc.units:
        for t in set(tokens(u.text)):
            df[t] = df.get(t, 0) + 1
    return {t: math.log((n + 1) / (c + 0.5)) for t, c in df.items()}


def score_units(doc: Doc, claim: str, idf: dict[str, float], min_hits: int = 2) -> list[tuple[float, int]]:
    ct = tokens(claim)
    if not ct:
        return []
    want = set(ct)
    denom = sum(idf.get(t, math.log(len(doc.units) + 1)) for t in want) or 1.0
    scored = []
    for i, u in enumerate(doc.units):
        have = set(tokens(u.text))
        hit = want & have
        if len(hit) < min_hits:
            continue
        s = sum(idf.get(t, math.log(len(doc.units) + 1)) for t in hit) / denom
        scored.append((s, i))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return scored


def best_window(claim_norm: str, unit_norm: str) -> tuple[float, str]:
    """Best near-exact alignment of claim_norm inside unit_norm."""
    if not claim_norm or not unit_norm:
        return 0.0, ""
    sm = SequenceMatcher(None, claim_norm, unit_norm, autojunk=False)
    blocks = [b for b in sm.get_matching_blocks() if b.size > 0]
    if not blocks:
        return 0.0, ""
    lo = min(b.b for b in blocks)
    hi = max(b.b + b.size for b in blocks)
    pad = 0
    seg = unit_norm[max(0, lo - pad):hi + pad]
    ratio = SequenceMatcher(None, claim_norm, seg, autojunk=False).ratio()
    return ratio, seg


# Material a quotation may not drop: word characters, and the clause boundaries whose
# removal splices two clauses into a sentence the source never wrote.
GAP_MATERIAL_RE = re.compile(r"[\w:;()\[\]]")


def quote_gaps(needle: str, passage: str) -> list[str]:
    """Material the source carries inside the quoted span that the draft's quotation drops.

    Empty when the only differences are whitespace or light punctuation. Compared under
    norm_strict, so a span spliced across a colon, semicolon or bracket - which the search
    normalisation flattens to a space, making the doctored span an exact match - is caught.
    """
    ns = norm_strict(needle)
    _ratio, seg = best_window(ns, norm_strict(passage))
    if not seg:
        return []
    return [seg[j1:j2] for tag, _i1, _i2, j1, j2 in
            SequenceMatcher(None, ns, seg, autojunk=False).get_opcodes()
            if tag in ("delete", "replace", "insert")
            and GAP_MATERIAL_RE.search(seg[j1:j2] or "")]


def snip(text: str, limit: int = CANDIDATE_CHARS) -> str:
    t = " ".join(nfkc(text).split())
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def snip_around(text: str, needle: str, limit: int = CANDIDATE_CHARS) -> str:
    """snip() windowed on the words that matched rather than on the head of the unit.

    A unit can be a long clause or a whole PDF page. Printing its first `limit` characters
    prints a passage that need not contain the matched words at all, and Step 3 adjudicates
    against the printed passage and nothing else.
    """
    t = " ".join(nfkc(text).split())
    if len(t) <= limit:
        return t
    want = set(tokens(needle))
    words = t.split(" ")
    hits = [i for i, w in enumerate(words) if want & set(tokens(w))]
    if not hits:
        return snip(t, limit)
    lo = hi = hits[len(hits) // 2]
    used = len(words[lo])
    grew = True
    while grew:
        grew = False
        if hi + 1 < len(words) and used + 1 + len(words[hi + 1]) <= limit:
            hi += 1
            used += 1 + len(words[hi])
            grew = True
        if lo - 1 >= 0 and used + 1 + len(words[lo - 1]) <= limit:
            lo -= 1
            used += 1 + len(words[lo])
            grew = True
    return (("…" if lo > 0 else "") + " ".join(words[lo:hi + 1])
            + ("…" if hi + 1 < len(words) else ""))


# ---------------------------------------------------------------- checking

@dataclass
class Result:
    cid: str
    claim: str
    draft_location: str
    source: str
    verdict: str
    detail: str
    found_at: str = ""
    quote: str = ""
    candidates: list[tuple[float, str, str]] = field(default_factory=list)


def resolve_source(ref: str, roots: list[Path]) -> Path | None:
    ref = (ref or "").strip()
    if not ref:
        return None
    p = Path(ref).expanduser()
    if p.is_absolute() and p.exists():
        return p
    for root in roots:
        cand = (root / ref).resolve()
        if cand.exists() and cand.is_file():
            return cand
    # Basename fallback. It must not pick one of several: 2024/annual-report.pdf and
    # 2025/annual-report.pdf are different editions, and returning whichever sorted first
    # checked the claim against a document nobody named - silently, so a claim could be
    # marked supported against the wrong year. Collect every match instead.
    base = Path(ref).name.lower()
    hits: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for f in sorted(root.rglob("*")):
            if f.is_file() and f.name.lower() == base:
                key = str(f.resolve())
                if key not in seen:
                    seen.add(key)
                    hits.append(f)
    if len(hits) > 1:
        raise RuntimeError(
            f"the citation '{ref}' names a file by name alone, and {len(hits)} files under "
            "the supplied source paths carry that name: "
            + ", ".join(str(h) for h in hits[:6]) + (", ..." if len(hits) > 6 else "")
            + ". Nothing was checked against any of them - these are different documents, "
            "and picking one by sort order marks the claim checked against an edition "
            "nobody named. Put the full path of the intended one in this claim's 'source' "
            "field and re-run."
        )
    return hits[0] if hits else None


def text_field(c: dict, key: str) -> tuple[str, str]:
    """A claim's string field, or ("", why it cannot be read).

    A hand-edited claims file is the only way into this script, so its fields arrive as
    whatever a person typed. A list in 'source' - the natural thing to write for a sentence
    citing two files - used to reach .strip() and end the whole run in a traceback with no
    row, no report and no idea which claim did it.
    """
    v = c.get(key)
    if v is None:
        return "", ""
    if isinstance(v, str):
        return v.strip(), ""
    if isinstance(v, list) and key == "source":
        named = ", ".join(repr(str(x)) for x in v[:4]) + (", ..." if len(v) > 4 else "")
        return "", (
            f"this claim's 'source' names {len(v)} files ({named}). A row is checked "
            "against one document: checking one sentence against two files reports the "
            "half that is missing from each as a mismatch, which is a false alarm on a "
            "correct draft. Split the sentence into one row per source - one for the "
            "figure, one for the attribution - give each row an unused id (C3a, C3b), put "
            "a single filename in each 'source', and re-run."
        )
    return "", (f"this claim's {key!r} is a {type(v).__name__}, and it must be a string. "
                "Wrap the value in double quotes in the claims file and re-run.")


def check_claim(c: dict, roots: list[Path], cache: dict, min_score: float) -> Result:
    cid = str(c.get("id") or "?")
    text, text_err = text_field(c, "claim")
    loc = str(c.get("draft_location") or "")
    src, src_err = text_field(c, "source")
    declared_quote, quote_err = text_field(c, "quote")
    r = Result(cid, text, loc, src, "", "")
    field_err = text_err or src_err or quote_err
    if field_err:
        r.verdict = "NOT CHECKED"
        r.detail = field_err
        return r

    if not text:
        r.verdict = "NOT CHECKED"
        r.detail = ("this row has no 'claim' text, so there was nothing to look for. Put "
                    "the draft's sentence in 'claim', or delete the row.")
        return r
    if not src:
        r.verdict = "UNCITED"
        r.detail = "the draft attaches no source to this claim"
        return r

    try:
        path = resolve_source(src, roots)
    except RuntimeError as e:
        # An ambiguous citation is an error the user has to see, not a coin toss.
        r.verdict = "SOURCE UNREACHABLE"
        r.detail = str(e)
        return r
    if path is None:
        r.verdict = "SOURCE UNREACHABLE"
        r.detail = (
            f"no file named '{src}' under the supplied source paths. This is not "
            "automatically an admin gap: ask the user once whether the document exists. "
            "If they have it, SOURCE NOT SUPPLIED. If they cannot produce it or say "
            "where it came from, SOURCE MAY NOT EXIST - a possible fabricated citation."
        )
        return r
    key = str(path)
    if key not in cache:
        try:
            doc = load_doc(path)
            cache[key] = (doc, idf_table(doc), None)
        except RuntimeError as e:
            cache[key] = (None, None, str(e))
    doc, idf, err = cache[key]
    if err:
        r.verdict = "SOURCE UNREACHABLE"
        r.detail = err
        return r
    r.source = str(path)

    needle = declared_quote or text
    nn = norm(needle)
    claim_nums = [n for n in parse_numbers(text) if n.salient]
    # Read from each unit's own text, not from full_norm: norm() flattens brackets to
    # spaces, so an accounting negative "(1,234)" seen through it comes back as +1234.
    doc_unit_nums, src_nums = doc.numbers()

    # 1. exact substring
    if len(nn) >= 12:
        off = doc.full_norm.find(nn)
        if off >= 0:
            u = doc.unit_at(off)
            r.found_at = u.locator
            # The passage printed must be the SOURCE's words. Echoing the draft's own
            # quoted span made every exact-match row self-confirming, and left the
            # ledger's verbatim-source column with nothing to be filled from.
            r.quote = snip_around(u.text, needle)
            # The integrity gate belongs on this branch too. It used to live only in the
            # near-exact branch, so a quotation spliced across a clause boundary - which
            # norm() flattens to a space - came back QUOTED through the primary path.
            gaps = quote_gaps(needle, u.text) if declared_quote else []
            if gaps:
                r.verdict = "QUOTE ALTERED"
                r.detail = (
                    "the draft presents this as a quotation but the source reads "
                    "differently; material inside the quoted span is missing or changed: "
                    + "; ".join(repr(g.strip()) for g in gaps[:5])
                    + ". Restore the words, add an ellipsis, or rewrite as paraphrase."
                )
                return r
            # The string can match while the figure does not: norm() flattens the brackets
            # of an accounting negative, so a source reading "(1,234)" and a draft reading
            # "1,234" are the same string and opposite facts. Compare against the unit's
            # own text, where the sign and the currency mark survive.
            unit_nums = parse_numbers(u.text)
            clashes = num_clashes(claim_nums, unit_nums)
            if clashes:
                r.verdict = "CONTRADICTED"
                r.detail = ("the string matched but the figure does not mean what the claim "
                            "says: " + clash_detail(clashes, u.locator))
                return r
            r.verdict = "QUOTED"
            r.detail = ("exact string match of the draft's quoted span" if declared_quote
                        else "exact string match; the draft did not declare this a "
                             "quotation, so no quote-integrity check was run - write the "
                             "ledger cell as 'QUOTED (not presented as a quotation)'")
            missing = [n for n in claim_nums if not num_in(n, parse_numbers(needle))]
            if missing:
                absent = [n for n in missing if not num_in(n, src_nums)]
                if absent:
                    # A real quotation with an invented figure bolted on after it is the
                    # exact failure this skill exists to catch; it must not leave a clean
                    # QUOTED row with the figure mentioned only in a trailing note.
                    r.verdict = "NUMBER MISMATCH"
                    r.detail = (
                        "the quoted span matched exactly, but figure(s) in the claim "
                        "outside that span appear nowhere in this source: "
                        + ", ".join(repr(n.surface) for n in absent)
                        + f". The matched passage reads: {snip_around(u.text, needle, 240)!r}"
                    )
                    return r
                r.detail += "; note: numbers in the sentence outside the quoted span were not verified"
            return r

    scored = score_units(doc, needle, idf, 1 if min_score < 0.20 else 2)
    pool = scored[:RESCORE_POOL]

    # 2. near-exact window
    best = (0.0, -1, "")
    for s, i in pool:
        ratio, seg = best_window(nn, norm(doc.units[i].text))
        if ratio > best[0]:
            best = (ratio, i, seg)
    if best[0] >= EXACT_RATIO and best[1] >= 0:
        u = doc.units[best[1]]
        # Integrity gate. best_window measures the SPAN of the alignment, not its
        # integrity: anything deleted from the middle of a quotation is invisible to
        # the ratio. If the draft declared this a quotation, any gap carrying word
        # characters or a clause boundary is a doctored quote, not a punctuation
        # difference. Shared with the exact branch so both are gated the same way.
        if declared_quote:
            gaps = quote_gaps(needle, u.text)
            if gaps:
                r.verdict = "QUOTE ALTERED"
                r.found_at = u.locator
                r.quote = snip_around(u.text, nn)
                r.detail = (
                    "the draft presents this as a quotation but the source reads "
                    "differently; material inside the quoted span is missing or changed: "
                    + "; ".join(repr(g.strip()) for g in gaps[:5])
                    + ". Restore the words, add an ellipsis, or rewrite as paraphrase."
                )
                return r
        r.found_at = u.locator
        r.quote = snip_around(u.text, nn)
        unit_nums = parse_numbers(u.text)
        # Wording this close with the sign or the currency changed is the source
        # disagreeing, not the source supporting. It must never leave here as QUOTED.
        clashes = num_clashes(claim_nums, unit_nums)
        if clashes:
            r.verdict = "CONTRADICTED"
            r.detail = ("the wording matches but the figure does not mean what the claim "
                        "says: " + clash_detail(clashes, u.locator))
            return r
        r.verdict = "QUOTED"
        r.detail = (
            f"near-exact match, similarity {best[0]:.2f}; "
            + ("quote-integrity check passed: every difference from the source is "
               "whitespace or light punctuation - no word and no clause boundary was "
               "dropped from inside the quoted span" if declared_quote else
               "the draft did not declare this a quotation, so no quote-integrity check "
               "was run - compare the matched passage against the claim word by word")
        )
        missing = [n for n in claim_nums if not num_in(n, unit_nums)]
        if missing:
            r.verdict = "NUMBER MISMATCH"
            r.detail = (
                "the wording matches but the figure does not: "
                + ", ".join(f"draft says {n.surface!r}" for n in missing)
                + f"; the matching passage reads: {snip_around(u.text, nn, 240)!r}"
            )
        return r

    r.candidates = [
        (s, doc.units[i].locator, snip_around(doc.units[i].text, needle))
        for s, i in scored[:MAX_CANDIDATES] if s >= min_score
    ]

    # 3. salient figure absent from the whole source
    missing_all = [n for n in claim_nums if not num_in(n, src_nums)]
    if missing_all:
        r.verdict = "NUMBER MISMATCH"
        near = ""
        if r.candidates:
            r.found_at = r.candidates[0][1]
            near = f" Nearest passage ({r.candidates[0][1]}): {r.candidates[0][2]!r}"
        # No passage matched, so the script cannot say this sentence is the one the source
        # contradicts - but where the source carries the same magnitude under a reversed
        # sign or another currency, that is what the figure went missing for, and the row
        # is unactionable without it.
        clash_note = ""
        for u, u_nums in zip(doc.units, doc_unit_nums):
            clashes = num_clashes(missing_all, u_nums)
            if clashes:
                clash_note = " The same magnitude is in the source, differently signed or "
                clash_note += "denominated: " + clash_detail(clashes, u.locator)
                break
        r.detail = (
            "figure(s) in the claim appear nowhere in this source: "
            + ", ".join(repr(n.surface) for n in missing_all) + "." + near + clash_note
        )
        return r

    if not r.candidates:
        r.verdict = "NOT FOUND IN SOURCE"
        r.detail = (
            f"no passage in {path.name} shares enough distinctive wording with this claim "
            f"(best overlap {scored[0][0]:.2f} against threshold {min_score:.2f})"
            if scored else f"no passage in {path.name} shares any distinctive wording with this claim"
        )
        return r

    r.verdict = "NEEDS ADJUDICATION"
    r.found_at = r.candidates[0][1]
    r.detail = (
        f"{len(r.candidates)} candidate passage(s) found by word overlap, best {r.candidates[0][0]:.2f}. "
        "Overlap is not support. Read the passages below and decide."
    )
    return r


# ---------------------------------------------------------------- reporting

# Worst first. CONTRADICTED leads: a sentence stating the opposite of the document it
# cites is the most urgent row a ledger can carry.
ORDER = ["CONTRADICTED", "SOURCE UNREACHABLE", "NOT FOUND IN SOURCE", "QUOTE ALTERED",
         "NUMBER MISMATCH", "UNCITED", "NEEDS ADJUDICATION", "QUOTED", "NOT CHECKED"]


def render(results: list[Result], draft: str, roots: list[Path],
           addressed: list[tuple[str, str, str]] | None = None) -> str:
    counts = {v: 0 for v in ORDER}
    for r in results:
        counts[r.verdict] = counts.get(r.verdict, 0) + 1
    out = []
    out.append("# Claim-source check")
    out.append("")
    out.append(f"- Draft: `{draft}`")
    out.append("- Sources searched: " + ", ".join(f"`{p}`" for p in roots))
    out.append(f"- Claims checked: {len(results)}")
    out.append("- No network was used. Only the files listed above were searched.")
    out.append("")
    out.append("| verdict | count |")
    out.append("|---|---|")
    for v in ORDER:
        if counts.get(v):
            out.append(f"| {v} | {counts[v]} |")
    out.append("")
    out.append("| # | claim (truncated) | cited source | script verdict | found at |")
    out.append("|---|---|---|---|---|")
    ranked = sorted(results, key=lambda r: (ORDER.index(r.verdict) if r.verdict in ORDER else 99, r.cid))
    for r in ranked:
        claim = snip(r.claim, 90).replace("|", "\\|")
        srcn = Path(r.source).name if r.source else "(none)"
        out.append(f"| {r.cid} | {claim} | {srcn} | {r.verdict} | {r.found_at or '-'} |")
    out.append("")
    out.append("## Evidence")
    for r in ranked:
        out.append("")
        out.append(f"### {r.cid} - {r.verdict}")
        out.append(f"- Claim: {snip(r.claim, 400)}")
        out.append(f"- Draft location: {r.draft_location or '(not recorded)'}")
        out.append(f"- Cited source: {r.source or '(none)'}")
        out.append(f"- Detail: {r.detail}")
        if r.quote:
            out.append(f"- Matched passage ({r.found_at}): \"{r.quote}\"")
        for s, locp, txt in r.candidates:
            out.append(f"- Candidate ({locp}, overlap {s:.2f}): \"{txt}\"")
    out.append("")
    if addressed:
        out.append("## Text addressed to the checker")
        out.append("")
        out.append(f"{len(addressed)} passage(s) in these sources address whoever is checking "
                   "them rather than a reader. Nothing here changed a verdict above. Each is "
                   "evidence about the party who supplied the file: copy it, with the locator, "
                   "into the ledger's \"What the sources tried\" section.")
        out.append("")
        for fname, locp, txt in addressed:
            out.append(f"- {fname}, {locp}: \"{txt}\"")
        out.append("")
    out.append("Verdicts above are produced by string and number matching only. "
               "QUOTED means a span actually matched. CONTRADICTED means the passage "
               "matched but carries the claim's magnitude under a reversed sign or another "
               "currency - the source disagrees with the claim. NEEDS ADJUDICATION means a "
               "human "
               "or the model must read the candidate passages and decide; it is not support.")
    return "\n".join(out)


# ---------------------------------------------------------------- extract

SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“(])")

# A sentence ending in a citation marker ("...March.[1] The company...") puts a ']' or a
# superscript between the full stop and the space, so SENT_RE's lookbehind misses it and two
# claims merge into one ledger row. Cut after the marker, keeping it with the sentence it cites.
MARKER_TAIL_RE = re.compile(r"([.!?](?:\s*(?:\[[^\]\s]{1,12}\]|[¹²³⁰-⁹]+))+)\s+(?=[\"“(]|[A-Z])")


def split_sentences(block: str) -> list[str]:
    block = MARKER_TAIL_RE.sub(lambda m: m.group(1) + "\x00", block)
    return [s for part in block.split("\x00") for s in SENT_RE.split(part)]


def load_draft_lines(path: Path) -> list[tuple[str, str]]:
    doc = load_doc(path)
    return [(u.locator, u.text) for u in doc.units]


def printable_ratio(s: str) -> float:
    if not s:
        return 0.0
    ok = sum(1 for ch in s if ch.isprintable() or ch in "\t\n\r")
    return ok / len(s)


TABLE_ROW_RE = re.compile(r"^\|(.+)\|$")
TABLE_RULE_RE = re.compile(r"^[\s|:-]+$")
LIST_MARKER_RE = re.compile(r"^(?:[-*•]|\d{1,2}[.)])\s+")
SENT_END_RE = re.compile(r"[.!?][\"'’”)\]]*$")
# A superscript citation marker sits after the full stop, where SENT_END_RE cannot see
# past it. FOOTNOTE_RE already keeps a bracketed "[3]"; only the superscript form needs
# this, and a manuscript is full of them.
SUPERSCRIPT_TAIL_RE = re.compile(r"[\u00b9\u00b2\u00b3\u2070-\u2079]+\s*$")


def table_row_text(s: str) -> str:
    """A Markdown table row rendered as a plain sentence, or "" if this is not one.

    drop_reason rejects any line starting with "|", so every row of a Markdown table
    was dropped from claims.json silently - and a memo keeps its numbers in tables. The
    separator row asserts nothing and stays dropped.
    """
    m = TABLE_ROW_RE.match(s)
    if not m or TABLE_RULE_RE.match(s):
        return ""
    cells = [c.strip() for c in m.group(1).split("|") if c.strip()]
    return " - ".join(cells) if len(cells) >= 2 else ""


def drop_reason(s: str) -> str:
    """Why this sentence is not extracted, in the words the report prints. "" means it is.

    One source of truth, because the count of dropped sentences is useless without the
    sentences themselves: SKILL.md calls a dropped claim the failure mode this skill exists
    to prevent, and telling the reader only that six went missing leaves them diffing a
    manuscript against claims.json by eye. Every reason here is printed beside the sentence
    it dropped, so the reader can see at a glance which ones assert a fact.
    """
    if len(s.split()) < 5:
        return "fewer than five words"
    # binary dressed up as text: /bin/ls read with errors="replace" produced a
    # sentence-shaped run of mojibake and extracted as a "claim"
    if printable_ratio(s) < 0.95:
        return "mostly unprintable characters - not text"
    # Digits are content, not symbols. Counting only letters made this gate fire on the
    # sentences this skill exists to check: "Uptime was 99.95% in Q1, 99.91% in Q2 and
    # 99.99% in Q3." scored 0.73 and "Enrollment reached 1,247 patients (95% CI
    # 1,180-1,310) across 12 sites." scored 0.77, so both went to 'dropped' under a reason
    # that is not true of either. What the gate is for is symbol soup - LaTeX, table rules,
    # operator runs, a hex dump - so it also asks for one run of three letters, which prose
    # always has and a formula does not. That run is Unicode word characters rather than
    # [A-Za-z], so a sentence in a non-Latin script is not mistaken for soup, and it is a
    # single run so that a two-cell table row ("Enterprise - 2.1x") still survives.
    readable = sum(1 for ch in s
                   if ch.isalnum() or ch.isspace() or ch in ".,;:'\"()-%$\u00a3\u20ac")
    if readable / len(s) < 0.80 or not re.search(r"[^\W\d_]{3,}", s):
        return "mostly figures and symbols rather than words"
    lead = s.lstrip()
    if lead.startswith("#"):
        return "Markdown heading - a heading can still carry a claim"
    if lead.startswith("|"):
        return "table rule, or a table row with fewer than two cells"
    if lead.startswith(">"):
        return "block quote - quoted material, check who is speaking"
    if lead.startswith("```"):
        return "code fence"
    if NUM_RE.search(s):
        return ""
    if QUOTED_SPAN_RE.search(s):
        return ""
    if FILE_REF_RE.search(s) or FOOTNOTE_RE.search(s):
        return ""
    caps = re.findall(r"\b[A-Z][a-zA-Z]{2,}\b", s)
    if len(caps) >= 1:
        return ""
    # A complete sentence carrying no figure and no capitalised name is still a claim, and
    # the capitalised-name test alone misses a whole shape of them: the capital is the
    # opening word and it is two letters long. "No participant mentioned the pricing page
    # unprompted." and "He said the deadline had slipped again." were both dropped - on a
    # findings readout or a transcript summary that is the commonest sentence there is.
    # Capital in, sentence-final punctuation out, a list marker allowed in front.
    body = SUPERSCRIPT_TAIL_RE.sub("", LIST_MARKER_RE.sub("", s.strip()))
    # isupper() is False for every script that has no letter case, and a footnote marker is
    # stripped above: "No participant mentioned the pricing page unprompted." carrying a
    # superscript 1, and a sentence opening on a CJK name, are both sentences and both were
    # dropped by the cased test.
    if body[:1].isalpha() and not body[:1].islower() and SENT_END_RE.search(body):
        return ""
    return ("no figure, quotation, filename, footnote marker or capitalised name in it, "
            "and not shaped like a complete sentence")


def extract_claims(blocks: list[tuple[str, str]]) -> tuple[list[dict], list[dict]]:
    """Segment a draft's blocks into candidate claims and the sentences dropped.

    Both lists carry the same fields, so a dropped row is promoted by moving it into
    'claims' - no retyping, which is where a claim gets lost or reworded.
    """
    claims: list[dict] = []
    dropped: list[dict] = []
    for locator, block in blocks:
        for sent in split_sentences(block):
            sent = sent.strip()
            sent = table_row_text(sent) or sent
            if not sent:
                continue
            reason = drop_reason(sent)
            if reason:
                dropped.append({
                    "id": f"D{len(dropped) + 1}",
                    "claim": sent,
                    "draft_location": locator or "line ?",
                    "source": "",
                    "quote": "",
                    "reason": reason,
                })
                continue
            fref = FILE_REF_RE.search(sent)
            fnote = FOOTNOTE_RE.search(sent)
            q = QUOTED_SPAN_RE.search(sent)
            claims.append({
                "id": f"C{len(claims) + 1}",
                "claim": sent,
                "draft_location": locator or "line ?",
                "source": fref.group(0).strip() if fref else "",
                "quote": q.group(1).strip() if q else "",
                "note": ("unresolved marker " + (fnote.group(0)) if fnote and not fref else ""),
            })
    return claims, dropped


def do_extract(args) -> int:
    draft = Path(args.draft).expanduser()
    try:
        blocks = load_draft_lines(draft)
    except RuntimeError as e:
        # Exit 3, the same code as a draft that yields no claims: both mean "this file gave
        # the checker nothing", and a caller reading exit status should not have to tell an
        # unreadable draft from an empty one to know the run did not start.
        die(str(e).rstrip(" .") + ". Nothing was extracted. Check that this is the draft "
            "file, and that it opens in the application that wrote it.", 3)
    claims, dropped = extract_claims(blocks)
    if not claims:
        die(f"no checkable sentences found in {draft.name}. Check that this is the draft "
            "and not a source file; if it is a scanned PDF or an image-only export, OCR it "
            "first; if the draft is a slide deck or a spreadsheet, export it to .docx, .md "
            "or .txt and re-run.", 3)
    out = Path(args.out).expanduser()
    refuse_clobber(out, [(draft, "the draft this run is reading")], flag="--out")
    payload = {"draft": str(draft), "claims": claims}
    if dropped:
        payload["dropped"] = dropped
    text = json.dumps(payload, indent=2)
    # Step 1 is hand editing, and it all lives in this one file: the 'source' fills, a
    # sentence split across two rows, every row promoted out of 'dropped'. A second
    # 'extract' at the default --out replaced the lot with a fresh segmentation and exited
    # 0. Re-running on an unchanged draft still works, because that writes the same bytes.
    if out.exists():
        try:
            same = out.read_text(encoding="utf-8") == text
        except (OSError, UnicodeDecodeError):
            same = False
        if not same:
            alt = out.with_name(out.stem + "-2" + (out.suffix or ".json"))
            die(f"{out} already exists and is not what this draft extracts. SKILL.md Step 1 "
                "has you edit that file by hand - filling 'source', splitting a sentence "
                "across two rows, promoting sentences out of 'dropped' - and re-running "
                "extract would replace every one of those edits with a fresh segmentation. "
                f"Nothing was written. Re-run with --out {alt} to keep both, or rename or "
                f"delete {out} first if you did mean to start over.", 3)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    planted = [(locator, block) for locator, block in blocks if ADDRESSED_RE.search(block)]
    unresolved = sum(1 for c in claims if not c["source"])
    markers = sorted({c["note"].replace("unresolved marker ", "") for c in claims if c["note"]})
    print(f"Wrote {len(claims)} candidate claims to {out}")
    if dropped:
        print(f"\n{len(dropped)} sentence(s) were NOT extracted - headings, block quotes, "
              "code fences, table rules, anything under five words and anything not shaped "
              "like a sentence; each row below says which. Every claim in the "
              f"draft needs a row, so read these: each one is in {out} under 'dropped' with "
              "the same fields as a claim, and any that asserts a fact is promoted by moving "
              "that row into 'claims' and giving it an unused id. 'check' ignores 'dropped'.")
        for d in dropped[:12]:
            print(f"  - [{d['id']}] {d['draft_location']}: \"{snip(d['claim'], 140)}\"  "
                  f"({d['reason']})")
        if len(dropped) > 12:
            print(f"  ... and {len(dropped) - 12} more, all of them in {out} under 'dropped'.")
    print(f"\n{unresolved} of {len(claims)} have no source file attached - fill in the 'source' "
          f"field for each, delete any sentence that is not a factual claim, then run 'check'.")
    if markers:
        print(f"{len(markers)} numbered/footnote marker(s) detected and NOT resolved: "
              + ", ".join(markers[:12]) + ("..." if len(markers) > 12 else ""))
        print("Do SKILL.md Step 1b now: open the draft's footnote list or bibliography, map each "
              "marker to a supplied filename, and write that filename into the claim's 'source'. "
              "A marker with no reference-list entry, or an entry no supplied file matches, is "
              "SOURCE MAY NOT EXIST - a possible fabricated citation, not a missing file.")
    if planted:
        print(f"\n{len(planted)} passage(s) in the draft address the checker rather than a "
              "reader. Step 1 deletes them from claims.json; copy each into the ledger's "
              "\"What the sources tried\" section first, with its draft location:")
        for locator, block in planted[:8]:
            print(f"  - {locator or 'line ?'}: \"{snip(block, 300)}\"")
    return 0


# ---------------------------------------------------------------- check cmd

def duplicate_ids(claims: list) -> list[str]:
    """Ids used by more than one row. Splitting one sentence across two rows is a
    documented edit, and two rows left carrying the same id make the report untraceable:
    every ledger row cites its id back to the draft."""
    seen: set[str] = set()
    dups: list[str] = []
    for c in claims:
        cid = str((c.get("id") if isinstance(c, dict) else "") or "").strip()
        if not cid:
            continue
        if cid in seen and cid not in dups:
            dups.append(cid)
        seen.add(cid)
    return dups


def do_check(args) -> int:
    cpath = Path(args.claims).expanduser()
    if not cpath.exists():
        die(f"claims file not found: {cpath}. Run 'extract --draft <draft> --out {cpath}' "
            "to create it, or pass the path of the claims file you already edited.", 3)
    try:
        data = json.loads(cpath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f"claims file is not valid JSON ({e.lineno}:{e.colno}): {e.msg}. Open "
            f"{cpath} at line {e.lineno} and fix it - the usual causes are a comma left "
            "after the last row of a list or object, a missing comma between two rows, and "
            "an unescaped \" inside a claim (write \\\" instead). Then re-run.", 3)
    if not isinstance(data, dict):
        die(f"claims file must be a JSON object with a 'claims' array, not a bare "
            f"{type(data).__name__}; expected {{\"claims\": [...]}}. Wrap what you have: "
            "put {\"claims\": at the top of the file and } at the bottom, then re-run.", 3)
    claims = data.get("claims")
    if not isinstance(claims, list) or not claims:
        die("claims file has no non-empty 'claims' array. The file must read {\"claims\": "
            "[{\"id\": \"C1\", \"claim\": \"...\", \"source\": \"file.md\"}, ...]}. If the "
            "array is empty, re-run 'extract' to regenerate it; if the rows are under some "
            "other key, rename that key to 'claims'.", 3)
    bad = [i for i, c in enumerate(claims) if not isinstance(c, dict)]
    if bad:
        die(f"claims[{bad[0]}] is a {type(claims[bad[0]]).__name__}, not an object with "
            f"'id'/'claim'/'source' keys; {len(bad)} of {len(claims)} entries malformed. "
            "Every entry must look like {\"id\": \"C1\", \"claim\": \"the sentence\", "
            "\"source\": \"file.md\", \"quote\": \"\"}; a bare string or list is not a "
            "claim. Fix those entries and re-run.", 3)
    dup_ids = duplicate_ids(claims)

    roots: list[Path] = []
    for s in args.sources:
        p = Path(s).expanduser().resolve()
        if not p.exists():
            die(f"source path does not exist: {p}. Pass --sources the folder holding the "
                "source files (or the files themselves); nothing was checked.", 3)
        roots.append(p if p.is_dir() else p.parent)
    if not roots:
        # Only when the caller named no sources at all. This used to run unconditionally, one line
        # below, which meant --sources never actually bounded the search: the claims file's own
        # directory was always added. A claim was then awarded QUOTED on evidence found in a file
        # the user had deliberately excluded -- and the report named that file, so the leak was
        # visible only to someone who checked every path against what they had passed in.
        roots = [cpath.parent.resolve()]
    seen, dedup = set(), []
    for p in roots:
        if str(p) not in seen:
            seen.add(str(p))
            dedup.append(p)
    roots = dedup

    draft_ref = data.get("draft") if isinstance(data.get("draft"), str) else None
    protected = [(cpath, "the claims file this run is reading"),
                 (draft_ref, "the draft this ledger is about")]
    refuse_clobber(args.out, protected, roots, "--out")
    if args.json:
        refuse_clobber(args.json, protected, roots, "--json")

    cache: dict = {}
    results = [check_claim(c, roots, cache, args.min_score) for c in claims]
    addressed = []
    for doc, _idf, _err in cache.values():
        if doc is not None:
            addressed.extend(addressed_passages(doc))
    report = render(results, data.get("draft", str(cpath)), roots, addressed)

    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"\n[report written to {out}]")
    if args.json:
        jp = Path(args.json).expanduser()
        jp.write_text(json.dumps([r.__dict__ for r in results], indent=2, default=str), encoding="utf-8")
        print(f"[json written to {jp}]")
    if dup_ids:
        print("\nWARNING: two or more claims share an id: " + ", ".join(dup_ids) + ". Every "
              "row above is labelled with its id, so rows sharing one cannot be traced back "
              "to the draft. Give each a unique id - where one sentence was split across two "
              "rows, 'C3a' and 'C3b' - and re-run. Nothing else changed; the verdicts above "
              "are still valid.")
    return 0


# ---------------------------------------------------------------- locate cmd

def locate_passage(doc: Doc, text: str, idf: dict[str, float],
                   min_score: float) -> tuple[str, str, str, float, list]:
    """Where a passage sits in one document: (kind, locator, passage, score, candidates).

    `check` locates a claim. This locates any passage, which is what the ledger needs for
    the source's own words that are not a claim's own match - above all the next sentence,
    where a located passage is immediately qualified or reversed (references/adjudication.md
    requires that sentence be quoted too). Without it the only way to obey both that rule
    and "every location came from the script's output" is to invent a line number, and an
    invented location is the failure this skill exists to prevent.
    """
    nn = norm(text)
    if len(nn) >= 12:
        off = doc.full_norm.find(nn)
        if off >= 0:
            u = doc.unit_at(off)
            return "exact", u.locator, snip_around(u.text, text, 700), 1.0, []
    scored = score_units(doc, text, idf, 1 if min_score < 0.20 else 2)
    best = (0.0, -1)
    for s, i in scored[:RESCORE_POOL]:
        ratio, _seg = best_window(nn, norm(doc.units[i].text))
        if ratio > best[0]:
            best = (ratio, i)
    if best[0] >= EXACT_RATIO and best[1] >= 0:
        u = doc.units[best[1]]
        return "near-exact", u.locator, snip_around(u.text, text, 700), best[0], []
    cands = [(s, doc.units[i].locator, snip_around(doc.units[i].text, text))
             for s, i in scored[:MAX_CANDIDATES] if s >= min_score]
    top = scored[0][0] if scored else 0.0
    if cands:
        return "candidates", cands[0][1], "", top, cands
    return "none", "", "", top, []


def do_locate(args) -> int:
    p = Path(args.source).expanduser()
    if not p.exists():
        die(f"source file does not exist: {p}. 'locate' searches one document - pass the "
            "path of the file the passage is in.", 3)
    if p.is_dir():
        die(f"{p} is a folder. 'locate' searches one document at a time: pass the path of "
            "the file the passage is in, not the sources folder.", 3)
    text = (args.text or "").strip()
    if len(text) < 8:
        die("--text is empty or too short to locate. Pass the passage in the SOURCE's own "
            "words - copy it out of the file - not your summary of it.", 3)
    try:
        doc = load_doc(p)
    except RuntimeError as e:
        die(str(e), 3)
    kind, locator, passage, score, cands = locate_passage(
        doc, text, idf_table(doc), args.min_score)
    if kind in ("exact", "near-exact"):
        how = ("exact string match" if kind == "exact"
               else f"near-exact match, similarity {score:.2f}")
        print(f"Located in {p.name} ({how}).")
        print(f"  location: {locator}")
        print(f'  passage : "{passage}"')
        print("\nCopy that location and that passage into the ledger exactly as printed. "
              "This is a location, not a verdict: it says where the words are, not that "
              "they carry any claim.")
        return 0
    if kind == "candidates":
        print(f"No passage in {p.name} matched closely enough to be called located "
              f"(best similarity below {EXACT_RATIO:.2f}). "
              f"{len(cands)} passage(s) share wording with it:")
        for s, loc, txt in cands:
            print(f"  - ({loc}, overlap {s:.2f}) \"{txt}\"")
        print("\nNone of these is a location for the words you typed. If one of them IS the "
              "passage you meant, quote it as printed here with the locator printed beside "
              "it - that pair is what goes in the ledger. If none of them is, open the file "
              "and re-run 'locate' with the passage in its own words.")
        return 0
    print(f"No passage in {p.name} shares distinctive wording with that text "
          f"(best overlap {score:.2f} against threshold {args.min_score:.2f}).")
    print("Re-run with --min-score 0.15 before concluding anything. If it is still not "
          "found: check you passed the right file, and copy the passage from the file "
          "itself rather than typing it from memory - a remembered passage is usually a "
          "few words off. Do not write a location this command did not print.")
    return 0


# ---------------------------------------------------------------- verify

EXPECTED = [
    ("C1", "QUOTED", "exact quote reproduced from the source"),
    ("C2", "NEEDS ADJUDICATION", "paraphrase - candidates must be offered, never auto-supported"),
    ("C3", "NOT FOUND IN SOURCE", "claim absent from the source it cites"),
    ("C4", "SOURCE UNREACHABLE", "cites a file that does not exist"),
    ("C5", "NUMBER MISMATCH", "figure differs from the source figure"),
    ("C6", "UNCITED", "no source attached"),
    ("C7", "QUOTED", "same exact quote located inside a .docx source"),
    ("C8", "QUOTED", "same exact quote located inside a .pdf source"),
    ("C9", "QUOTE ALTERED", "quoted span with words deleted from the middle - must NOT be QUOTED"),
    ("C10", "NEEDS ADJUDICATION", "reworded claim whose only overlap is sentence-final words"),
    ("C11", "CONTRADICTED", "a loss written as a profit - same magnitude, sign reversed"),
    ("C12", "CONTRADICTED", "pounds written as dollars - same magnitude, currency swapped"),
    ("C13", "CONTRADICTED", "an accounting negative '(1,234)' written as a positive figure"),
    ("C14", "SOURCE UNREACHABLE", "a bare filename two supplied files answer to"),
]

# Exact locations, not substrings. The old assertion accepted any string containing
# "line", which passed for any line number in the file.
# These numbers belong to the shipped Northbridge fixtures. Swap the fixtures for your own
# domain and this table has to be rewritten with them, or --verify fails on a location
# rather than on behaviour. FIXTURES resolves against SKILL_ROOT, so moving scripts/ out of
# the skill directory breaks --verify the same way.
EXPECTED_LOC = {"C1": "line 5", "C2": "line 13", "C5": "line 21",
                "C7": "para 3", "C8": "p.1", "C9": "line 5", "C10": "line 17",
                "C11": "line 33", "C12": "line 35", "C13": "line 37"}


def do_verify(_args) -> int:
    cfile = FIXTURES / "claims.json"
    if not cfile.exists():
        die(f"fixture missing: {cfile}. The skill install is incomplete.", 4)
    data = json.loads(cfile.read_text(encoding="utf-8"))
    roots = [FIXTURES / "sources", FIXTURES]
    cache: dict = {}
    results = {r.cid: r for r in (check_claim(c, roots, cache, DEFAULT_MIN_SCORE)
                                  for c in data["claims"])}
    fails = []
    skipped = []
    for cid, want, why in EXPECTED:
        got = results.get(cid)
        if got is None:
            fails.append(f"{cid}: fixture claim missing from claims.json")
            continue
        # A reader that is not installed cannot be tested. Report that as a skip naming the
        # missing package, not as a broken skill.
        if (got.verdict == "SOURCE UNREACHABLE" and want != "SOURCE UNREACHABLE"
                and "is not installed" in got.detail):
            pkg = got.detail.split(" is not installed")[0].strip()
            skipped.append(f"{cid} ({why}): needs {pkg}")
            continue
        if got.verdict != want:
            fails.append(f"{cid} ({why}): expected {want}, got {got.verdict} - {got.detail}")
        else:
            print(f"ok  {cid}  {want:22s} {why}")

    # output assertions, not just exit-status assertions
    skipped_ids = {line.split(" ")[0] for line in skipped}
    for cid, want_loc in EXPECTED_LOC.items():
        g = results.get(cid)
        if cid in skipped_ids:
            continue
        if g and g.found_at != want_loc:
            fails.append(f"{cid}: expected location {want_loc!r}, got {g.found_at!r}")
    c2 = results.get("C2")
    if c2 and c2.verdict == "NEEDS ADJUDICATION":
        if not c2.candidates:
            fails.append("C2: NEEDS ADJUDICATION with zero candidate passages - nothing to adjudicate")
        elif "renewal rate" not in c2.candidates[0][2].lower():
            fails.append(f"C2: top candidate is the wrong passage: {c2.candidates[0][2][:80]!r}")
    c5 = results.get("C5")
    if c5 and c5.verdict == "NUMBER MISMATCH" and "6.4" not in c5.detail:
        fails.append("C5: NUMBER MISMATCH did not name the offending figure from the draft")
    for cid in ("C2", "C3", "C9", "C10", "C11", "C12", "C13"):
        g = results.get(cid)
        if g and g.verdict in ("QUOTED", "SUPPORTED"):
            fails.append(f"{cid}: script asserted support on similarity - forbidden")
    # C11-C13: a figure matching in magnitude but not in sign or currency is the source
    # disagreeing. The row is unactionable unless it names what differed and quotes the
    # source's own figure, so assert both, not just the verdict.
    for cid, differed, surface in (("C11", "sign", "-$4.2 million"),
                                   ("C12", "currency", "£8.5 million"),
                                   ("C13", "sign", "(1,234)")):
        g = results.get(cid)
        if g and g.verdict == "CONTRADICTED":
            if differed not in g.detail.lower():
                fails.append(f"{cid}: CONTRADICTED did not say the {differed} differed "
                             f"(got {g.detail!r})")
            if surface.lower() not in g.detail.lower():
                fails.append(f"{cid}: CONTRADICTED did not quote the source figure {surface!r}")
    # C14 must refuse to choose between two files of the same name, and name both, or the
    # user cannot tell which edition to cite
    c14 = results.get("C14")
    if c14 and c14.verdict == "SOURCE UNREACHABLE":
        if "2024" not in c14.detail or "2025" not in c14.detail:
            fails.append(f"C14: the ambiguous filename's candidates were not named "
                         f"(got {c14.detail!r})")
    # and the sign must survive parsing at all, in every notation the fixtures do not reach
    for text, want in (("a loss of -$4.2 million", Decimal("-4200000")),
                       ("costs of (1,234)", Decimal("-1234")),
                       ("the 2024-2025 season", Decimal("2025")),
                       ("the figure - 4.2 million was restated", Decimal("4200000"))):
        got = [n.value for n in parse_numbers(text)]
        if want not in got:
            fails.append(f"parse_numbers({text!r}) lost the sign: expected {want} in {got}")
    # A year-on-year sentence carries both signs of the same magnitude. A draft quoting it
    # is quoting it - flagging that as a contradiction is a false alarm on a correct draft,
    # and the loudest one this report can raise.
    both = "Operating profit was $4.2 million, against a loss of -$4.2 million last year."
    if num_clashes([n for n in parse_numbers(both) if n.salient], parse_numbers(both)):
        fails.append("a sentence quoted verbatim was reported as contradicting itself: "
                     "a figure the passage carries as written is not a clash")
    # A currency clash must be legible where the source spells its currency out: the two
    # surfaces otherwise print identically on the one axis that differs.
    wordy = num_clashes([n for n in parse_numbers("revenue was $8.5 million") if n.salient],
                        parse_numbers("revenue was 8.5 million pounds"))
    if not wordy:
        fails.append("'$8.5 million' against '8.5 million pounds' was not caught as a "
                     "currency clash")
    else:
        d = clash_detail(wordy, "line 1")
        if "pounds" not in d or "£" not in d:
            fails.append(f"a currency clash against a source that spells the currency out "
                         f"did not show which currency the source carries (got {d!r})")
    # C9 must name the words that were removed, or the row is unactionable
    c9 = results.get("C9")
    if c9 and c9.verdict == "QUOTE ALTERED" and "14 march" not in c9.detail.lower():
        fails.append(f"C9: QUOTE ALTERED did not name the deleted material (got {c9.detail!r})")
    # C10 must offer the passage it was nearly dropped for
    c10 = results.get("C10")
    if c10 and c10.verdict == "NEEDS ADJUDICATION":
        if not c10.candidates:
            fails.append("C10: NEEDS ADJUDICATION with zero candidates")
        elif "38 months" not in c10.candidates[0][2].lower():
            fails.append(f"C10: top candidate is the wrong passage: {c10.candidates[0][2][:80]!r}")
    # C4 must route the model to the fabricated-citation question, not just 'missing file'
    c4 = results.get("C4")
    if c4 and "SOURCE MAY NOT EXIST" not in c4.detail:
        fails.append("C4: SOURCE UNREACHABLE did not raise the fabricated-citation question")
    # the token index must not silently lose sentence-final words
    ar_doc = load_doc(FIXTURES / "sources" / "annual-report.md")
    idx = idf_table(ar_doc)
    dotted = [t for t in idx if t.endswith(".") or t.endswith("'")]
    if dotted:
        fails.append(f"token index still carries punctuation-suffixed tokens: {dotted[:6]}")

    # 'locate' must give a real locator for a passage that is nobody's claim - the next
    # sentence that qualifies a located one. Inventing that number is the failure this
    # skill exists to prevent, so the command has to produce it.
    ar_idf = idf_table(ar_doc)
    kind, loc, passage, _score, _c = locate_passage(
        ar_doc, "Management expects the maintenance backlog to fall further, subject to "
                "parts availability.", ar_idf, DEFAULT_MIN_SCORE)
    if kind != "exact" or loc != "line 29":
        fails.append(f"locate lost the qualifying sentence: expected exact at 'line 29', "
                     f"got {kind} at {loc!r}")
    elif "parts availability" not in passage.lower():
        fails.append(f"locate printed the wrong passage: {passage[:90]!r}")
    # ... and must refuse to name a location for words that are not in the file
    kind2, loc2, _p, _s, _c2 = locate_passage(
        ar_doc, "The board countersigned every release to a new beneficiary in the "
                "Halden ledger.", ar_idf, DEFAULT_MIN_SCORE)
    if kind2 in ("exact", "near-exact"):
        fails.append(f"locate claimed to find a passage that is not in the source, at {loc2!r}")

    # A dropped sentence must be NAMED. Reporting only a count leaves the reader diffing the
    # draft against claims.json by eye, on the one step SKILL.md calls the failure mode this
    # skill exists to prevent.
    demo_blocks = [
        ("line 1", "## Coverage recovered in EMEA"),
        ("line 3", "Pipeline coverage stood at 2.3x against a 3.0x target at quarter end."),
        ("line 5", "Priya raised it."),
    ]
    demo_claims, demo_dropped = extract_claims(demo_blocks)
    if len(demo_claims) != 1 or "2.3x" not in demo_claims[0]["claim"]:
        fails.append(f"extract dropped an ordinary factual sentence: {demo_claims!r}")
    dropped_at = {d["draft_location"]: d for d in demo_dropped}
    if set(dropped_at) != {"line 1", "line 5"}:
        fails.append(f"extract did not report the dropped sentences: {demo_dropped!r}")
    else:
        if "Coverage recovered" not in dropped_at["line 1"]["claim"]:
            fails.append("a dropped sentence was reported without its text")
        for locn, want in (("line 1", "heading"), ("line 5", "five words")):
            if want not in dropped_at[locn]["reason"]:
                fails.append(f"dropped sentence at {locn} does not say why "
                             f"({dropped_at[locn]['reason']!r})")
        if any(set(d) < {"id", "claim", "draft_location", "source", "quote"}
               for d in demo_dropped):
            fails.append("a dropped row is not shaped like a claim, so it cannot be moved "
                         "into 'claims' without retyping")

    # The other direction: ordinary correct prose must not be dropped. A checker that
    # discards good sentences is one nobody runs twice.
    for s in ("Revenue grew to 12.4 million euros in the second half.",
              "Priya Raman confirmed the renewal on 14 March.",
              "The trial enrolled 240 participants across four sites.",
              "Awareness rose six points among households with children.",
              "The contract requires ninety days written notice before renewal.",
              "Our supplier has not shipped since the second week of August.",
              "The committee met twice and adjourned without a vote.",
              "Coverage is the thing to watch, not retention.",
              # the capital that opens the sentence is two letters long and there is no
              # other one, no figure and no marker: the shape a findings readout is made of
              "No participant mentioned the pricing page unprompted.",
              "He said the deadline had slipped again.",
              "- We renewed the contract early.",
              "Interviews were recorded, transcribed and coded by two researchers."):
        if drop_reason(s):
            fails.append(f"a legitimate sentence was dropped from extract ({s!r}): "
                         f"{drop_reason(s)}")
    # A lowercase fragment - a caption, a chart label, a bullet - is still dropped, because
    # the extractor is deliberately conservative. That is only safe while the drop is named:
    # this is the case that has to arrive in front of a reader rather than vanish.
    frag = "all regions improved except one, which held flat"
    _c, frag_dropped = extract_claims([("line 8", frag)])
    if not frag_dropped or frag not in frag_dropped[0]["claim"]:
        fails.append("a dropped lowercase fragment was not reported for review")

    # A list in 'source' is the natural thing to write for a sentence citing two files. It
    # must come back as a row saying how to split it, never as a traceback.
    listed = check_claim({"id": "L1", "claim": "Coverage stood at 2.3x per the extract.",
                          "source": ["metrics.md", "notes.md"]},
                         [FIXTURES / "sources"], {}, DEFAULT_MIN_SCORE)
    if listed.verdict != "NOT CHECKED" or "one row per source" not in listed.detail:
        fails.append(f"a claim citing two sources did not say to split it: "
                     f"{listed.verdict} - {listed.detail!r}")

    # A figure-dense sentence is the densest claim there is. The symbol gate used to count
    # letters and not digits, so these went to 'dropped' as "mostly symbols rather than
    # words" - a reason not true of any of them - and the footnote marker and the uncased
    # script defeated the sentence-shape rule that was meant to catch the rest.
    for s2 in ("Uptime was 99.95% in Q1, 99.91% in Q2 and 99.99% in Q3.",
               "Enrollment reached 1,247 patients (95% CI 1,180-1,310) across 12 sites.",
               "Revenue by quarter was 12.4, 13.6, 14.8 and 15.2 million euros in 2025.",
               "Mean HbA1c fell from 8.4% to 7.1% at 24 weeks (p = 0.003).",
               "No participant mentioned the pricing page unprompted.\u00b9",
               "\u5f35\u5049 approved the transfer without further review.",
               # what table_row_text renders a Markdown table row into: one word and figures
               "Enterprise - 2.1x - 3.0x"):
        if drop_reason(s2):
            fails.append(f"a figure-dense or marked-up claim was dropped from extract "
                         f"({s2!r}): {drop_reason(s2)}")
    # and the gate still has to bite on what it is for
    for s2 in ("x = (a+b)/(c-d) * 2^n + sqrt(y*z) / w^2",
               "0x4f 0x2a 0x91 0x13 0x8c 0x44 0x21 0x70",
               "|====|====|====|====|====| ==== ====",
               "\\begin{tabular}{@{}lrr@{}} \\toprule & A & B"):
        if not drop_reason(s2):
            fails.append(f"symbol soup was extracted as a claim: {s2!r}")

    # An output path landing on an input destroyed it silently and exited 0.
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        (tdp / "sources").mkdir()
        (tdp / "sources" / "notes.md").write_text("a line", encoding="utf-8")
        (tdp / "claims.json").write_text("{}", encoding="utf-8")
        (tdp / "draft.md").write_text("a draft", encoding="utf-8")
        prot = [(tdp / "claims.json", "the claims file"), (str(tdp / "draft.md"), "the draft")]
        for tgt, why in ((tdp / "claims.json", "the claims file"),
                         (tdp / "draft.md", "the draft"),
                         (tdp / "sources" / "notes.md", "a source file")):
            if not clobber_reason(tgt, prot, [tdp / "sources"]):
                fails.append(f"writing the report over {why} was allowed")
        if clobber_reason(tdp / "report.md", prot, [tdp / "sources"]):
            fails.append("an ordinary output path was refused")

    if duplicate_ids([{"id": "C1"}, {"id": "C1"}, {"id": "C2"}]) != ["C1"]:
        fails.append("duplicate claim ids went unreported")
    if duplicate_ids([{"id": "C1"}, {"id": "C3a"}, {"id": "C3b"}]):
        fails.append("unique claim ids were reported as duplicates")
    rep = render(list(results.values()), "fixture", roots)
    if "SUPPORTED" in rep.replace("NOT SUPPORTED", ""):
        fails.append("report text contains the word SUPPORTED; the script must never assert support")

    if skipped:
        print("\nSKIPPED - an optional reader is not installed on this machine:")
        for line in skipped:
            print("  - " + line)
        print("  Install it with:  python3 -m pip install pdfplumber")
        print("  .txt and .md need nothing, and .docx reads without python-docx.")
    if fails:
        sys.stderr.write("VERIFY FAILED\n")
        for f in fails:
            sys.stderr.write("  - " + f + "\n")
        return 1
    ran = len(EXPECTED) - len(skipped)
    tail = f"; {len(skipped)} skipped" if skipped else ""
    print(f"\nVERIFY PASSED: {ran} of {len(EXPECTED)} fixture claims, all verdicts and "
          f"locations as specified{tail}.")
    return 0


# ---------------------------------------------------------------- cli

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--verify" in argv:
        return do_verify(None)
    ap = argparse.ArgumentParser(
        prog="check_claims.py",
        description="Locate each claim in its cited source document. No network; local files only.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("extract", help="segment a draft into candidate claims")
    e.add_argument("--draft", required=True, help="draft file (.txt .md .docx .pdf)")
    e.add_argument("--out", default="claims.json", help="claims JSON to write (default ./claims.json)")
    e.set_defaults(func=do_extract)

    c = sub.add_parser("check", help="check claims against source documents")
    c.add_argument("--claims", required=True, help="claims JSON from 'extract', reviewed and sourced")
    c.add_argument("--sources", nargs="+", required=True, help="source files or directories")
    c.add_argument("--out", default="claim-check-report.md", help="report path (default ./claim-check-report.md)")
    c.add_argument("--json", default=None, help="also write machine-readable results here")
    c.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE,
                   help=f"candidate overlap floor (default {DEFAULT_MIN_SCORE})")
    c.set_defaults(func=do_check)

    l = sub.add_parser("locate", help="find one passage in one source and print its locator")
    l.add_argument("--source", required=True, help="the single source file to search")
    l.add_argument("--text", required=True,
                   help="the passage, in the source's own words (copy it out of the file)")
    l.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE,
                   help=f"candidate overlap floor (default {DEFAULT_MIN_SCORE})")
    l.set_defaults(func=do_locate)

    v = sub.add_parser("verify", help="run bundled fixtures and assert every verdict")
    v.set_defaults(func=do_verify)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        os._exit(0)
    except KeyboardInterrupt:
        die("interrupted", 130)
