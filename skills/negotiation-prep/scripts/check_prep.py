#!/usr/bin/env python3
"""Audit a negotiation prep sheet for the structural failures the skill exists to prevent.

Standard library only.

Exit codes:
  0  every check passed (or --verify matched its expectations)
  1  at least one check failed
  2  the file could not be read, or --verify found a mismatch
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = SKILL_ROOT / "assets" / "fixtures"

REQUIRED_BLOCKS = {
    1: "the deal in one line",
    2: "interests behind positions",
    3: "your alternative",
    4: "their alternative",
    5: "what we believe about them",
    6: "concessions to trade",
    7: "two things not to say",
    8: "the question you most fear",
    9: "the zone, and your opening",
}

GRADES = ("Observed", "Reported", "Inferred", "Assumed")
BANDS = ("Signed", "Likely", "Even", "Unlikely", "Phantom")

# An honestly filled block 4 exceeds this on its six sub-fields alone. Below it, the block
# has not been built, and a relative comparison against block 3 certifies nothing.
MIN_BLOCK4_WORDS = 120

# Required labels in block 3. Block 3 was the unchecked hole between block 4's fields and
# block 9's: "your alternative" could be one sentence and the sheet still certified, while
# block 9's zone is arithmetic on the reservation value block 3 never stated.
BLOCK3_LABELS = (
    ("the alternative", r"the\s+alternative"),
    ("value of it", r"value\s+of\s+it"),
    ("time to stand it up", r"time\s+to\s+stand\s+it\s+up"),
    ("what would kill it", r"what\s+would\s+kill\s+it"),
    ("reservation value", r"reservation\s+value"),
    # SKILL.md requires block 3 to close with "What is weak about this" and nothing read
    # it, so the sheet could carry a reservation value priced off an alternative nobody
    # has confirmed exists and still certify. The audit cannot grade the user's own
    # situation - they are the authority on it - but it can insist the sheet says where
    # the soft spot is, which is the disclosure block 9's zone is spent against.
    ("what is weak about this", r"what\s+is\s+weak\s+about\s+(?:this|it)"),
)

# Required labels in block 4. Patterns, not literals, because the model varies spelling
# (organisation/organization, materialises/materializes) and punctuation.
BLOCK4_LABELS = (
    ("their best alternative", r"their\s+best\s+alternative"),
    ("value to them", r"value\s+to\s+them"),
    ("time to stand it up", r"time\s+to\s+stand\s+it\s+up"),
    ("likelihood it materialises", r"likelihood\s+it\s+materiali[sz]e?s?"),
    ("who inside their organisation", r"who\s+inside\s+their\s+organi[sz]ation"),
    ("what would have to be true", r"what\s+would\s+have\s+to\s+be\s+true"),
    ("the strongest sentence they could say to us",
     r"the\s+strongest\s+sentence\s+they\s+could\s+say"),
)

# Required labels in block 9.
BLOCK9_LABELS = (
    ("our reservation value", r"our\s+reservation\s+value"),
    ("their reservation value", r"their\s+reservation\s+value"),
    ("ZOPA", r"\bzopa\b"),
    ("opening number or package", r"opening\s+(?:number|package|number\s+or\s+package)"),
    ("why this opening", r"why\s+this\s+opening"),
    ("walk-away", r"walk[\s\-–—]?away"),
)

# Literal wishful-thinking phrases. Their presence in block 4 is the failure itself.
NO_ALTERNATIVE_PHRASES = (
    "no alternative",
    "no other alternative",
    "no choice",
    "no other choice",
    "nowhere else to go",
    "nowhere else",
    "no one else to turn to",
    "over a barrel",
    "they are desperate",
    "they're desperate",
    "no leverage at all",
    "no options",
)

LIKELIHOOD_WORDS = (
    "chance", "likely", "likelihood", "probability", "probable", "odds",
    "confidence", "confident", "certain", "sure",
)

# Matched on word boundaries. As bare substrings, "sure" sat inside "pressure", "measured"
# and "ensure", and "certain" inside "uncertain", so an ordinary percentage within 45
# characters of one of them - a discount, a margin, a utilisation figure - was reported as a
# likelihood, and the only way to clear the FAIL was to delete a true number.
LIKELIHOOD_RE = re.compile(r"\b(?:" + "|".join(LIKELIHOOD_WORDS) + r")\w*\b", re.I)

# Bases that are not bases. An Observed row resting on one of these is the ledger failing
# open: the grade is doing the work of evidence that was never gathered.
JUNK_BASIS_RE = re.compile(
    r"^(gut|vibes?|obvious|feel|feels|feeling|instinct|everyone|common\s+sense|"
    r"none|n/?a|-+|tbd|unknown)\b", re.I)
# Low enough that a real but terse citation - '"Two more weeks", 22 July' is 25 characters -
# is not rejected as "not a source", which under "fix every FAIL" pushed toward padding a
# true one.
MIN_BASIS_CHARS = 12

# What `Observed` claims, and therefore what its basis has to carry: the words themselves,
# and when they were said or written. A length floor plus a junk-word prefix was the whole
# test, so "This is completely invented by us" - 33 characters, no junk word - was certified
# as evidence the user had gathered.
MONTH_RE = (r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
            r"aug(?:ust)?|sep(?:t)?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?")
# A month and a year is a date. "Recently", "last week" and "on the call" are not, and that
# is the distinction this pattern exists to hold. A bare four-digit year is deliberately not
# accepted: in this skill's own subject matter it collides with prices and volumes. The
# forms are matched loosely - abbreviated months are often written with a stop, and renewal
# and board documents date themselves by quarter, half and fiscal year - because rejecting
# a true citation is the expensive error here, not accepting an unusually written one.
DATE_RE = re.compile(
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:" + MONTH_RE + r")\b"      # 22 July
    r"|\b(?:" + MONTH_RE + r")\.?\s+\d{1,2}(?:st|nd|rd|th)?\b"            # July 22, Jan. 5
    r"|\b(?:" + MONTH_RE + r")\.?\s*,?\s*'?\d{2,4}\b"                     # March 2026, Sep. 26
    r"|\b\d{4}-(?:0[1-9]|1[0-2])(?:-\d{1,2})?\b"                          # 2026-07-22
    r"|\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b"                                 # 22/07/2026
    r"|\b(?:Q[1-4]|H[12])\s*'?(?:19|20)?\d{2}\b"                          # Q3 2026, H1 2026
    r"|\bFY\s*'?(?:19|20)?\d{2}\b",                                       # FY26
    re.I)
# The quotation forms people actually write: straight and curly doubles, guillemets,
# backticks, and singles. A single quote only opens a quotation when it is not sitting
# between letters, because "the manager's number" and "can't" are apostrophes, not quotes.
QUOTE_RE = re.compile(
    r"[\"“„«]([^\"“”„«»]{3,})[\"”»]"
    r"|`([^`]{3,})`"
    r"|(?<![A-Za-z0-9])['‘]([^'‘’]{3,})['’](?![A-Za-z0-9])")
# The third form direct evidence takes, and the one the four grades had no home for: the
# user saw it themselves. "Unit 5 next door has been empty since February - I walk past it
# every day" is neither a document, nor words said to us, nor a third party, nor
# no-evidence, and forcing it down to `Inferred` understates the best thing on the sheet -
# which block 9 then carries across into the zone. Two conditions hold it to Observed and
# keep it out of Reported's territory: the observer is first-person, and the verb is one of
# perception or presence. The run of text between the two may not contain a third-person
# pronoun, so "we were told that they saw the yard empty" is hearsay and does not match.
# The date is still required separately, so an undated "we saw it" does not certify.
#
# The verb list is long on purpose. A narrow one rejects true citations - people write
# "we heard only one press running", "I toured the plant", "I noticed the queue", "we were
# at their AGM" - and under "fix every FAIL" the cheapest way out of a wrongly rejected
# Observed row is to downgrade it to Inferred, which is exactly the understatement this
# widening exists to prevent. Verbs that can carry a report rather than a perception are
# gated on their object ("read the notice", not "read that they are closing; "checked the
# yard", not "checked with their agent"), and bare "been"/"went" are gated the same way so
# that "we have been told" is not read as having been somewhere.
_FIRSTPERSON = r"\b(?:we|i|our|us|my|myself|ourselves)\b"
_NOT_FIRSTPERSON = r"\b(?:they|he|she|it|their|his|her|its|theirs|hers)\b"
_PERCEIVE = (
    r"saw|see|seen|seeing|watch(?:ed|ing)?|"
    r"heard|hear(?:ing)?|listen(?:ed|ing)?|"
    r"notic(?:e|ed|ing)|observ(?:e|ed|ing)|witness(?:ed|ing)?|"
    r"walk(?:ed|ing)?|drove|driv(?:e|en|ing)|cycl(?:ed|ing)?|"
    r"tour(?:ed|ing)?|visit(?:ed|ing)?|inspect(?:ed|ing)?|attend(?:ed|ing)?|"
    r"count(?:ed|ing)?|photograph(?:ed|ing)?|film(?:ed|ing)?|"
    r"measur(?:e|ed|ing)|tim(?:ed|ing)|weigh(?:ed)?|sampl(?:ed)?|test(?:ed)?|"
    r"sat|stood|queu(?:ed|ing)|collect(?:ed|ing)?|"
    r"read\s+(?:the|a|an|its|their|his|her)\b|"
    r"check(?:ed|ing)?\s+(?:the|a|an|its|their|his|her|on)\b|"
    r"call(?:ed|ing)?\s+(?:in|at|round)\b|"
    r"(?:been|went|go|gone)\s+(?:past|by|to|there|in|inside|round|over|on\s+site)\b|"
    r"(?:was|were|am|are)\s+(?:there|present|on\s+site|inside|at\s+|"
    r"in\s+the\s+(?:room|meeting|building|yard|shop|unit))"
)
FIRSTHAND_RE = re.compile(
    _FIRSTPERSON
    + r"(?:(?!" + _NOT_FIRSTPERSON + r")[^.;\n]){0,70}?"
      r"\b(?:" + _PERCEIVE + r")\b"
    # The same clause with the marker trailing - "Photographed the forecourt myself, 14
    # July". Only the reflexive counts here: a bare pronoun would read "their agent saw
    # us at the open day" as our own sighting.
    r"|\b(?:" + _PERCEIVE + r")\b(?:(?!" + _NOT_FIRSTPERSON + r")[^.;\n]){0,40}?"
    r"\b(?:myself|ourselves)\b"
    + r"|\bfirst[\s-]?hand\b|\bin\s+person\b"
      r"|\bwith\s+(?:our|my)\s+own\s+eyes\b|\b(?:our|my)\s+own\s+\w+\s+(?:count|survey|visit)\b",
    re.I)
# What first-hand does not licence: not having seen something. "We have seen no sign of a
# competing bid since March 2026" is the absence the skill's own pushback section rules out
# as evidence ("Silence, absence of a competing bid, and their tone are not evidence"), and
# without this it reads as a dated first-person sighting and certifies Observed. The row is
# not deleted; it grades Inferred or Assumed like any other unciteable claim.
ABSENCE_RE = re.compile(
    r"\bno\s+(?:sign|signs|evidence|indication|trace|mention|word|suggestion)\b"
    r"|\bnothing\s+(?:to\s+(?:suggest|indicate|show)|at\s+all)\b"
    r"|\b(?:have|has|had)\s+(?:not|never)\s+(?:seen|heard|observed|witnessed)\b"
    r"|\b(?:haven|hasn|hadn|didn|don|doesn)['’]?t\s+(?:seen|heard|see|hear)\b"
    r"|\b(?:did|do|does)\s+not\s+(?:see|hear|observe)\b"
    r"|\bnever\s+(?:saw|seen|heard|observed)\b", re.I)


def firsthand_in(basis: str) -> bool:
    """True when the basis states the user's own sighting, not the absence of one.

    Clause by clause, because a true citation often carries both: "we drove up on 3 June
    and again on 11 August; both times there were vans in the compound, which we had not
    seen in three years" is a sighting whose second clause happens to contain a negation.
    Vetoing the whole cell on that reading rejects the evidence for mentioning what was
    not there, which is the over-rejection this check cannot afford.
    """
    for clause in re.split(r"[.;\n]", basis):
        if FIRSTHAND_RE.search(clause) and not ABSENCE_RE.search(clause):
            return True
    return False

# How block 9 is allowed to name the grade it carries. The four words are the canonical
# form, but a sheet written by a person says "which we infer from the pipeline row" or
# "this is an inference, not a quoted figure", and failing those pushed the model to
# reword a line that already said the thing the check is asking for.
GRADE_MENTION = {
    "Observed": r"\bobserv(?:e|ed|es|ing|ation|ations)\b",
    "Reported": r"\breport(?:s|ed|ing)?\b",
    "Inferred": r"\binfer(?:s|red|ring|ence|ences)?\b",
    "Assumed": r"\bassum(?:e|ed|es|ing|ption|ptions)\b",
}
_NEGATOR_RE = re.compile(r"\b(?:no|not|never|nothing|none|neither)\b|n['\u2019]t", re.I)


def grade_negated(field: str, pattern: str) -> bool:
    """True when every mention of this grade in the field is a denial of it.

    "90k a year, Inferred. We have assumed nothing about their cost base" names Assumed
    only to disclaim it, and warning there tells the user to hedge a number that is not a
    guess. Used only to suppress the warning, never to withhold a grade, so the worst this
    can do is stay quiet - it can never fail a sheet.
    """
    hits = list(re.finditer(pattern, field, re.I))
    if not hits:
        return False
    negs = [m.span() for m in _NEGATOR_RE.finditer(field)]
    for h in hits:
        # Before the grade word, a negator may sit an auxiliary or two away ("we have
        # not assumed"). After it, only as its direct object ("assumed nothing") - a
        # negator further along belongs to the next clause, and "grade `Assumed`, and
        # nothing in block 5 prices their cost base" is an honest guess that must warn.
        near = any(0 <= h.start() - e <= 18 or 0 <= b - h.end() <= 2 for b, e in negs)
        if not near:
            return False
    return True


# A labelled field whose whole content is one of these is unfilled. Block 9 certified on
# the presence of its six labels alone, so six bullets reading "TBD" passed while the audit
# asserted the sheet stated both reservation values, the zone, the opening and the walk-away.
EMPTY_FIELD_RE = re.compile(
    r"^(?:tbd|to\s+be\s+(?:decided|confirmed|determined)|n/?a|none|nil|null|unknown|"
    r"todo|not\s+(?:yet\s+)?(?:known|decided|established)|\?+|x+|[-–—.…]+)[\s.:;,!]*$",
    re.I)

# The closing paragraph every sheet is required to carry. Nothing checked for it, and it is
# the requirement whose absence the user cannot detect.
OBJECTION_RE = re.compile(r"one\s+objection\s+you\s+will\s+not\s+want\s+to\s+hear", re.I)

# Accepts "## 4. Their...", "#### 4) Their...", "## Block 4 - Their...", "### 4: Their..."
HEADING_RE = re.compile(r"^#{1,6}\s*(?:block\s*)?(\d)\s*[.):\-–—]\s*(.+?)\s*$", re.I)
PERCENT_RE = re.compile(r"\d{1,3}\s*(?:%|percent\b)")


class Finding:
    def __init__(self, check: str, ok: bool, message: str, severity: str = "fail"):
        self.check = check
        self.ok = ok
        self.message = message
        self.severity = severity if not ok else "pass"

    def as_dict(self) -> dict:
        return {
            "check": self.check,
            "ok": self.ok,
            "severity": self.severity,
            "message": self.message,
        }


def read_sheet(path: Path) -> str:
    if not path.exists():
        sys.stderr.write(f"check_prep: no such file: {path}\n")
        raise SystemExit(2)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        sys.stderr.write(f"check_prep: cannot read {path}: {exc}\n")
        raise SystemExit(2)
    if not text.strip():
        sys.stderr.write(f"check_prep: {path} is empty\n")
        raise SystemExit(2)
    return text


def split_blocks(text: str) -> dict[int, str]:
    """Return {block_number: body_text}. Later duplicates overwrite earlier ones."""
    blocks: dict[int, str] = {}
    current: int | None = None
    buf: list[str] = []
    for line in text.splitlines():
        m = HEADING_RE.match(line)
        if m:
            num = int(m.group(1))
            if current is not None:
                blocks[current] = "\n".join(buf)
            if 1 <= num <= 9:
                current, buf = num, []
            else:
                current, buf = None, []
            continue
        if current is not None:
            buf.append(line)
    if current is not None:
        blocks[current] = "\n".join(buf)
    return blocks


def strip_markup(text: str) -> str:
    out = re.sub(r"[`*_>#|\-]+", " ", text)
    return re.sub(r"\s+", " ", out).strip()


def word_count(text: str) -> int:
    return len([w for w in strip_markup(text).split(" ") if w])


def missing_labels(block: str, labels: tuple[tuple[str, str], ...]) -> list[str]:
    return [name for name, pat in labels if not re.search(pat, block, re.I)]


def table_rows(block: str) -> list[list[str]]:
    """Data rows of the first markdown table in a block, as trimmed cell lists."""
    rows: list[list[str]] = []
    seen_header = False
    for line in block.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not seen_header:
            seen_header = True
            rows.append(cells)
            continue
        if all(re.fullmatch(r":?-{2,}:?", c or "") for c in cells if c != ""):
            continue
        if not any(cells):
            continue
        rows.append(cells)
    return rows


def find_grade(row: list[str]) -> tuple[str | None, int | None]:
    """Locate the grade by matching any cell against GRADES, not by column index.

    The model sometimes adds a leading index column, as it does in block 6; hardcoding
    column 2 made every row read as ungraded. The cell is normalised before comparison
    because the skill's own prose writes the grades as `Observed` and **Assumed**: a
    backticked or bolded cell used to report a fully graded ledger as ungraded, which also
    silently suppressed B5b, since that check only runs once every row is graded.
    """
    for i, cell in enumerate(row):
        norm = re.sub(r"[`*_ ]", "", cell).strip().lower()
        for g in GRADES:
            if norm == g.lower():
                return g, i
    return None, None


def basis_cell(row: list[str], header: list[str], grade_idx: int | None) -> str:
    """The Basis cell: the column whose header says 'basis', else the cell after the grade."""
    for i, h in enumerate(header):
        if "basis" in h.lower() and i < len(row):
            return row[i].strip()
    if grade_idx is not None and grade_idx + 1 < len(row):
        return row[grade_idx + 1].strip()
    return ""


def quotation_in(basis: str) -> str | None:
    """The first quoted span of real words in a basis cell, or None if it quotes nothing.

    A span of punctuation - "..." , "-" - is not a quotation, so the span has to carry a
    letter or a digit before it counts.
    """
    for m in QUOTE_RE.finditer(basis):
        span = next((g for g in m.groups() if g is not None), "").strip()
        if len(span) >= 3 and re.search(r"[A-Za-z0-9]", span):
            return span
    return None


def percent_as_likelihood(block: str) -> list[str]:
    hits = []
    low = block.lower()
    for m in PERCENT_RE.finditer(low):
        window = low[max(0, m.start() - 45): m.end() + 45]
        if LIKELIHOOD_RE.search(window):
            hits.append(block[max(0, m.start() - 30): m.end() + 30].replace("\n", " ").strip())
    return hits


def likelihood_field(b4: str) -> str:
    """Block 4's 'Likelihood it materialises' field: the label line and its continuation.

    Bands are read here rather than anywhere in block 4 because `Even` and `Signed` are
    ordinary English - "Even so, the timing is theirs to lose", "Signed before 31 October" -
    so a block that committed to no band at all certified one it had never named.
    """
    out: list[str] = []
    collecting = False
    for ln in b4.splitlines():
        s = ln.strip()
        if re.search(r"likelihood\s+it\s+materiali[sz]e?s?", s, re.I):
            out.append(ln)
            collecting = True
            continue
        if collecting:
            if not s or s.startswith(("-", "*", "#", "|", ">")):
                collecting = False
                continue
            out.append(ln)
    return "\n".join(out)


# A markdown list item starts with a bullet marker and a space. A wrapped continuation
# line that happens to begin with a bold run - "**Say instead:** ..." - starts with "*"
# but is not a new item, and reading it as one split the do-not-say bullet in half and
# reported a complete item as having no replacement line. Where the line wraps is not
# something the sheet's author controls.
LIST_ITEM_RE = re.compile(r"^[-*+]\s")


def starts_list_item(line: str) -> bool:
    return bool(LIST_ITEM_RE.match(line.strip()))


def field_content(block: str, pattern: str) -> str | None:
    """What a labelled field actually says, or None if the label is absent.

    The text after the label to the end of its bullet or its table cell. The longest
    occurrence wins, because a label can be named in passing before the field answering it.
    """
    best: str | None = None
    lines = block.splitlines()
    for i, ln in enumerate(lines):
        m = re.search(pattern, ln, re.I)
        if not m:
            continue
        rest = ln[m.end():]
        if ln.strip().startswith("|"):
            rest = rest.lstrip()
            if rest.startswith("|"):
                rest = rest[1:]
            rest = rest.split("|", 1)[0]
        else:
            for nxt in lines[i + 1:]:
                s = nxt.strip()
                if not s or starts_list_item(nxt) or s.startswith(("#", "|", ">")):
                    break
                rest += " " + nxt
        content = strip_markup(rest).strip(" :.,;*_`–—")
        if best is None or len(content) > len(best):
            best = content
    return best


def scannable_block4(b4: str) -> str:
    """Block 4 minus the fields whose correct answer legitimately contains the phrases.

    'What would have to be true for it to be as weak as we would like' is answered with
    sentences like 'they would have to have no alternative buyer'. Scanning it made a
    correct sheet fail, and the fix the model reached for was deleting the honest line.
    The counterparty's own quoted sentence sits in a blockquote and is theirs, not ours.
    """
    kept: list[str] = []
    skipping = False
    for ln in b4.splitlines():
        s = ln.strip()
        if skipping:
            # The bullet ends at a blank line or at the start of the next block element.
            if not s or s.startswith(("-", "*", "#", "|", ">")):
                skipping = False
            else:
                continue
        if "would have to be true" in s.lower():
            skipping = True
            continue
        if s.startswith(">"):
            continue
        kept.append(ln)
    return "\n".join(kept)


def audit(text: str) -> list[Finding]:
    blocks = split_blocks(text)
    f: list[Finding] = []

    missing = [n for n in REQUIRED_BLOCKS if n not in blocks or not blocks[n].strip()]
    if missing:
        names = ", ".join(f"{n} ({REQUIRED_BLOCKS[n]})" for n in missing)
        f.append(Finding("B1-blocks", False, f"missing or empty blocks: {names}"))
        return f
    f.append(Finding("B1-blocks", True, "all nine blocks present and non-empty"))

    b3, b4, b5, b6, b7, b8, b9 = (blocks[i] for i in (3, 4, 5, 6, 7, 8, 9))

    # B2 - the asymmetry failure, with an absolute floor.
    w3, w4 = word_count(b3), word_count(b4)
    if w4 < MIN_BLOCK4_WORDS:
        f.append(Finding(
            "B2-asymmetry", False,
            f"block 4 is {w4} words. Their alternative is not built below "
            f"{MIN_BLOCK4_WORDS} words; a short block 4 passes no test just because "
            f"block 3 is also short (block 3 is {w3})."))
    elif w4 < w3:
        f.append(Finding(
            "B2-asymmetry", False,
            f"block 4 (their alternative) is {w4} words against block 3's {w3}. "
            "Their alternative must be built at least as fully as yours."))
    else:
        f.append(Finding("B2-asymmetry", True,
                         f"block 4 is {w4} words against block 3's {w3}"))

    # B2b - block 4 actually contains its required fields.
    absent4 = missing_labels(b4, BLOCK4_LABELS)
    if absent4:
        f.append(Finding(
            "B2b-block4-fields", False,
            "block 4 is missing required field(s): " + "; ".join(absent4)
            + ". Every label in the skill's block 4 must appear."))
    else:
        f.append(Finding("B2b-block4-fields", True,
                         "block 4 carries all six labels and the strongest-sentence line"))

    # B2c - block 3 actually contains its required fields. Block 9's zone is arithmetic on
    # the reservation value this block is supposed to state.
    absent3 = missing_labels(b3, BLOCK3_LABELS)
    if absent3:
        f.append(Finding(
            "B2c-block3-fields", False,
            "block 3 is missing required field(s): " + "; ".join(absent3)
            + ". Your own alternative has to be built before block 9 can price it, and "
            "it closes with one line naming its soft spot - \"What is weak about this: "
            "nobody has confirmed the unit is still available\"."))
    else:
        f.append(Finding("B2c-block3-fields", True,
                         "block 3 carries all six labels, including what is weak about "
                         "it"))

    # B3 - wishful-thinking language, excluding the fields that legitimately contain it.
    low4 = scannable_block4(b4).lower()
    found = sorted({p for p in NO_ALTERNATIVE_PHRASES if p in low4})
    if found:
        f.append(Finding(
            "B3-no-alternative-language", False,
            "block 4 asserts the counterparty has no alternative: "
            + "; ".join(f'"{p}"' for p in found)
            + ". State their best alternative and grade its likelihood instead."))
    else:
        f.append(Finding("B3-no-alternative-language", True,
                         "block 4 contains no no-alternative language"))

    # B4 - a single likelihood band, read on the likelihood line and nowhere else
    band_text = likelihood_field(b4)
    bands_found = [b for b in BANDS if re.search(rf"\b{b}\b", band_text)]
    menu = all(b in band_text for b in BANDS)
    if not bands_found or menu:
        f.append(Finding(
            "B4-band", False,
            "block 4 does not commit to a likelihood band on its 'Likelihood it "
            "materialises' line. Name exactly one of "
            + " / ".join(BANDS) + " there (the unedited template menu does not count)."))
    elif len(bands_found) > 1:
        f.append(Finding(
            "B4-band", False,
            "block 4's likelihood line names more than one band ("
            + ", ".join(bands_found) + "). Commit to exactly one."))
    else:
        f.append(Finding("B4-band", True,
                         f"likelihood band committed: {bands_found[0]}"))

    # B5 - evidence ledger
    rows5 = table_rows(b5)
    header5 = rows5[0] if rows5 else []
    data5 = rows5[1:] if rows5 else []
    counts = {g: 0 for g in GRADES}
    graded_ok = False
    if len(data5) < 2:
        f.append(Finding("B5-ledger", False,
                         f"block 5 has {len(data5)} claim rows; at least 2 are required"))
    else:
        ungraded = []
        for r in data5:
            match, _ = find_grade(r)
            if match is None:
                ungraded.append(r[0][:60] if r else "(blank row)")
            else:
                counts[match] += 1
        if ungraded:
            f.append(Finding(
                "B5-ledger", False,
                f"{len(ungraded)} block 5 row(s) carry no valid grade "
                f"({'/'.join(GRADES)}): " + "; ".join(ungraded)))
        else:
            graded_ok = True
            f.append(Finding(
                "B5-ledger", True,
                "every block 5 row graded: "
                + ", ".join(f"{g} {counts[g]}" for g in GRADES)))
            if counts["Assumed"] * 2 > len(data5):
                f.append(Finding(
                    "B5-assumed-majority", False,
                    f"{counts['Assumed']} of {len(data5)} claims about them are Assumed. "
                    "This sheet is a hypothesis; say so and name what would confirm them.",
                    severity="warn"))

    # B5b - an Observed row has to rest on something: the words, and when they were said.
    if graded_ok:
        bad_basis = []
        for r in data5:
            match, gi = find_grade(r)
            if match != "Observed":
                continue
            basis = basis_cell(r, header5, gi)
            claim = (r[0][:45] if r else "(row)")
            if len(basis) < MIN_BASIS_CHARS:
                bad_basis.append(f'{claim} -> basis "{basis}" is not a source')
            elif JUNK_BASIS_RE.match(basis):
                bad_basis.append(f'{claim} -> basis "{basis[:40]}" is a feeling, not a source')
            else:
                lacks = []
                if quotation_in(basis) is None and not firsthand_in(basis):
                    lacks.append("neither quotes a source nor states something you saw "
                                 "yourself")
                if not DATE_RE.search(basis):
                    lacks.append("carries no date")
                if lacks:
                    bad_basis.append(
                        f'{claim} -> basis "{basis[:40]}" ' + " and ".join(lacks))
        if bad_basis:
            f.append(Finding(
                "B5b-observed-basis", False,
                "Observed means a document you hold, words said to you, or something you "
                "saw for yourself - and in every case a date at least as precise as a "
                'month and a year ("recently" and "on the call" are not dates). Fix each '
                "row one of three ways: put the words themselves in quotation marks with "
                'the date ("the list is 700 a seat", 22 July); or write what you saw '
                'first-hand, in the first person, with the date ("we have walked past the '
                'unit daily since February 2026 and it is unlit and unfurnished"); or '
                "regrade the row Reported (a named third party told you), Inferred "
                "(deduced from their behaviour) or Assumed - the claim stays in the ledger "
                "either way, carrying the weaker label: " + "; ".join(bad_basis)))
        else:
            f.append(Finding("B5b-observed-basis", True,
                             f"{counts['Observed']} Observed row(s), each quoting a dated "
                             "source"))

    # B6 - concessions paired with asks
    rows6 = table_rows(b6)
    if not rows6:
        f.append(Finding("B6-concessions", False, "block 6 has no table"))
    else:
        header = [c.lower() for c in rows6[0]]
        ask_idx = next((i for i, c in enumerate(header)
                        if "ask" in c or "return" in c or "exchange" in c), None)
        data6 = [r for r in rows6[1:] if any(c for c in r)]
        if ask_idx is None:
            f.append(Finding("B6-concessions", False,
                             "block 6 table has no 'what we ask in return' column"))
        elif len(data6) != 3:
            f.append(Finding("B6-concessions", False,
                             f"block 6 has {len(data6)} concessions; exactly 3 are required"))
        else:
            unpaired = [r[1][:50] if len(r) > 1 else "(row)"
                        for r in data6
                        if ask_idx >= len(r) or not r[ask_idx].strip()]
            if unpaired:
                f.append(Finding("B6-concessions", False,
                                 "concession with no paired ask: " + "; ".join(unpaired)))
            else:
                f.append(Finding("B6-concessions", True,
                                 "3 concessions, each with a paired ask"))

    # B7 - exactly two do-not-say items
    items: list[str] = []
    for ln in b7.splitlines():
        if starts_list_item(ln):
            items.append(ln.strip())
        elif items and ln.strip():
            items[-1] += " " + ln.strip()
    donts = [it for it in items if "do not say" in it.lower()]
    if len(donts) != 2:
        f.append(Finding("B7-do-not-say", False,
                         f"block 7 has {len(donts)} 'Do not say' items; exactly 2 are required"))
    else:
        missing_sub = [d[:50] for d in donts if "say instead" not in d.lower()]
        if missing_sub:
            f.append(Finding("B7-do-not-say", False,
                             "a 'Do not say' item has no replacement line. Each one ends "
                             "with the sentence to use instead - **Say instead:** \"...\" "
                             "- because a line the user cannot replace is one they will "
                             "say anyway: " + "; ".join(missing_sub)))
        else:
            f.append(Finding("B7-do-not-say", True,
                             "2 do-not-say items, each with a replacement"))

    # B8 - feared question and an answer
    has_q = "?" in b8
    answer = re.search(r"your answer\s*:?\**\s*(.+)", b8, re.IGNORECASE)
    answer_text = strip_markup(answer.group(1)) if answer else ""
    if not has_q:
        f.append(Finding("B8-feared-question", False,
                         "block 8 contains no question. Write it as they would ask it."))
    elif len(answer_text.split()) < 8:
        f.append(Finding("B8-feared-question", False,
                         "block 8 has a question but no spoken answer of substance "
                         "after 'Your answer:'"))
    else:
        f.append(Finding("B8-feared-question", True,
                         "feared question present with a spoken answer"))

    # B9 - the zone, the opening, the walk-away
    absent9 = missing_labels(b9, BLOCK9_LABELS)
    unfilled9 = []
    if not absent9:
        for name, pat in BLOCK9_LABELS:
            said = field_content(b9, pat)
            if not said or EMPTY_FIELD_RE.match(said):
                unfilled9.append(name)
    if absent9:
        f.append(Finding(
            "B9-zone", False,
            "block 9 is missing required field(s): " + "; ".join(absent9)
            + ". The sheet must state the zone, the opening and the walk-away."))
    elif unfilled9:
        f.append(Finding(
            "B9-zone", False,
            "block 9 carries the label but states no value for: " + "; ".join(unfilled9)
            + ". A label with nothing under it is not a zone, an opening or a walk-away."))
    else:
        f.append(Finding("B9-zone", True,
                         "block 9 states both reservation values, the ZOPA, the opening "
                         "and the walk-away"))

    # B9b - the grade the zone is priced at, carried across from block 5. The skill prices
    # block 9 off block 4's value-to-them "carrying its grade from block 5", and the whole
    # ZOPA, the opening and the walk-away rest on that one estimate - but nothing read it.
    # B5-assumed-majority counts Assumed rows flat across the ledger, so a sheet could
    # print "0 warning(s)" while the single row block 9 actually spends was a guess. This
    # check asks the question in the place it matters: how well is *that* number known?
    if not absent9 and not unfilled9:
        their_rv = field_content(b9, r"their\s+reservation\s+value") or ""
        named = [g for g in GRADES
                 if re.search(GRADE_MENTION[g], their_rv, re.I)]
        supported = [g for g in named if counts[g] > 0]
        if not named:
            f.append(Finding(
                "B9b-zone-grade", False,
                "block 9's estimate of their reservation value names no grade, so the "
                "sheet does not say how well the number the whole zone rests on is known. "
                "Write the grade its block 5 row carries beside it - \"around 3,400 a "
                "month (grade Inferred, from the void-period row in block 5)\" - using one "
                "of " + " / ".join(GRADES) + ". If there is no basis for a number at all, "
                "say so and grade the line Assumed: an ungrounded estimate stays in the "
                "sheet carrying its label, it is not left blank."))
        elif graded_ok and not supported:
            f.append(Finding(
                "B9b-zone-grade", False,
                "block 9 prices the zone at grade " + "/".join(named)
                + ", but block 5 holds no row at that grade. A grade in block 9 is carried "
                "across from a row in the ledger, not assigned here. Either add the block 5 "
                "row that carries it, with its basis, or write the grade the ledger "
                "actually supports (" + ", ".join(g for g in GRADES if counts[g]) + ")."))
        else:
            f.append(Finding("B9b-zone-grade", True,
                             "block 9's estimate of their reservation value carries its "
                             "block 5 grade: " + ", ".join(named)))
            if "Assumed" in named and not grade_negated(
                    their_rv, GRADE_MENTION["Assumed"]):
                f.append(Finding(
                    "B9-assumed-zone", False,
                    "the estimate of their reservation value is graded Assumed, so the "
                    "zone, the opening and the walk-away all rest on a guess. Say that on "
                    "the sheet - the zone is a hypothesis and the opening provisional "
                    "until that row moves - give the number as a range rather than a "
                    "point, and name what would move it.",
                    severity="warn"))

    # B10 - false precision
    pct = percent_as_likelihood(b4) + percent_as_likelihood(b5) + percent_as_likelihood(b9)
    if pct:
        f.append(Finding("B10-false-precision", False,
                         "likelihood expressed as a percentage in block 4, 5 or 9: "
                         + "; ".join(f'"{p}"' for p in pct[:3])
                         + ". Use the five bands."))
    else:
        f.append(Finding("B10-false-precision", True,
                         "no percentage used as a likelihood"))

    # B11 - the closing objection, which nothing checked for.
    om = OBJECTION_RE.search(text)
    if not om:
        f.append(Finding(
            "B11-objection", False,
            "the sheet does not close with 'One objection you will not want to hear'. "
            "Every sheet ends with that paragraph, naming the strongest argument against "
            "the user's plan, and opens with no praise for their position."))
    else:
        tail = re.split(r"(?m)^#{1,6}\s", text[om.end():])[0]
        tail = re.split(r"(?mi)^\s*\**\s*contested\b", tail)[0]
        if len(strip_markup(tail).split()) < 20:
            f.append(Finding(
                "B11-objection", False,
                "'One objection you will not want to hear' has no paragraph under it. "
                "Name the strongest argument against the user's plan, specific to this "
                "deal."))
        else:
            f.append(Finding("B11-objection", True,
                             "closes with the objection paragraph"))

    return f


def render(findings: list[Finding], label: str) -> str:
    lines = [f"Prep sheet audit: {label}", "-" * 56]
    for fi in findings:
        tag = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}[fi.severity]
        lines.append(f"[{tag}] {fi.check}: {fi.message}")
    fails = [x for x in findings if x.severity == "fail"]
    warns = [x for x in findings if x.severity == "warn"]
    lines.append("-" * 56)
    lines.append(f"{len(fails)} failed, {len(warns)} warning(s), "
                 f"{len([x for x in findings if x.ok])} passed")
    if fails:
        lines.append("Sheet is not ready. Fix the failures above and re-run.")
    return "\n".join(lines)


TOTAL_CHECKS = 15

EXPECTED_WEAK = {
    "B2-asymmetry",
    "B2b-block4-fields",
    "B3-no-alternative-language",
    "B4-band",
    "B5-ledger",
    "B6-concessions",
    "B7-do-not-say",
    "B8-feared-question",
    "B9-zone",
    "B10-false-precision",
    "B11-objection",
}

# The sheet the audit used to certify: every block present, every row graded Observed,
# and nothing behind any of it.
EXPECTED_HOLLOW = {
    "B2-asymmetry",
    "B2b-block4-fields",
    "B2c-block3-fields",
    "B5b-observed-basis",
    "B9-zone",
    "B11-objection",
}


def _fail(msg: str) -> int:
    sys.stderr.write(f"check_prep --verify: {msg}\n")
    return 2


def verify() -> int:
    good = FIXTURES / "good-sheet.md"
    weak = FIXTURES / "weak-sheet.md"
    hollow = FIXTURES / "hollow-sheet.md"
    for p in (good, weak, hollow):
        if not p.exists():
            return _fail(f"missing fixture {p}")

    good_text = read_sheet(good)
    gf = audit(good_text)
    g_fail = sorted(x.check for x in gf if x.severity == "fail")
    if g_fail:
        sys.stderr.write(render(gf, "good-sheet.md") + "\n")
        return _fail("the clean fixture failed checks it should pass: " + ", ".join(g_fail))
    if len(gf) != TOTAL_CHECKS:
        return _fail(f"clean fixture produced {len(gf)} findings, expected {TOTAL_CHECKS}")

    wf = audit(read_sheet(weak))
    w_fail = {x.check for x in wf if x.severity == "fail"}
    if w_fail != EXPECTED_WEAK:
        return _fail(
            "the deliberately weak fixture did not produce the expected findings.\n"
            f"  missed:     {sorted(EXPECTED_WEAK - w_fail) or 'none'}\n"
            f"  unexpected: {sorted(w_fail - EXPECTED_WEAK) or 'none'}")

    hf = audit(read_sheet(hollow))
    h_fail = {x.check for x in hf if x.severity == "fail"}
    if h_fail != EXPECTED_HOLLOW:
        return _fail(
            "the hollow fixture did not produce the expected findings. This fixture is "
            "the sheet the audit used to certify at exit 0.\n"
            f"  missed:     {sorted(EXPECTED_HOLLOW - h_fail) or 'none'}\n"
            f"  unexpected: {sorted(h_fail - EXPECTED_HOLLOW) or 'none'}")

    # Assertion 4: the good fixture answers "what would have to be true" with a sentence
    # that contains "no alternative", and B3 must not fire on it.
    b4_good = split_blocks(good_text)[4]
    if "no alternative" not in b4_good.lower():
        return _fail("good-sheet.md block 4 no longer contains the 'what would have to be "
                     "true ... no alternative' line that B3 must not fire on")

    # Assertion 5: heading robustness. One wrong heading level, or a 'Block N.' prefix,
    # must not report the sheet as entirely missing.
    h4 = re.sub(r"(?m)^## (\d)\.", r"#### \1.", good_text)
    hb = re.sub(r"(?m)^## (\d)\.", r"## Block \1 -", good_text)
    for label, variant in (("h4 headings", h4), ("'Block N -' headings", hb)):
        got = sorted(split_blocks(variant))
        if got != list(range(1, 10)):
            return _fail(f"heading variant ({label}) parsed as blocks {got}, expected 1-9")
        vf = audit(variant)
        if [x.check for x in vf if x.severity == "fail"]:
            return _fail(f"heading variant ({label}) produced failures on a clean sheet")

    # Assertion 6: the grade is found by value, not by column index.
    indexed = re.sub(r"(?m)^\| (Their FY|They are|The Dalston|Their commercial|"
                     r"[A-Z][^|\n]{3,60}?) \| (Observed|Reported|Inferred|Assumed) \|",
                     r"| 1 | \1 | \2 |", good_text)
    if indexed != good_text:
        idf = audit(indexed)
        if any(x.check == "B5-ledger" and x.severity == "fail" for x in idf):
            return _fail("adding a leading index column to block 5 broke the ledger check")

    # Assertion 7: an Observed row has to quote its source and date it. The audit tested a
    # length floor and a junk-word prefix and nothing else, so "This is completely invented
    # by us" was certified as evidence - the grade doing the work of the evidence again, in
    # the one block the rest of the sheet is priced off.
    good_basis = ('Their account manager said "the list is 700 a seat and I have nothing '
                  'below it" on the 22 July call, and the quote document dated 22 July '
                  'that we hold carries the same number')
    if good_basis not in good_text:
        return _fail("good-sheet.md no longer carries the quoted-and-dated Observed basis "
                     "that B5b is asserted against")
    uncertifiable = (
        ("neither a quotation nor a date", "This is completely invented by us"),
        ("a quotation and no date", 'He said "the list is 700 a seat" on the call'),
        ("a date and no quotation",
         "Their account manager confirmed the number on the 22 July call"),
        ("a vague time in place of a date", 'He said "the list is 700 a seat" recently'),
    )
    for label, basis in uncertifiable:
        variant = good_text.replace(good_basis, basis)
        vf = audit(variant)
        if not any(x.check == "B5b-observed-basis" and x.severity == "fail" for x in vf):
            return _fail(f"an Observed basis with {label} was certified as evidence")
    # A month and a year is a date, and a quoted document line is a quotation.
    month_year = ('The renewal notice we hold says "the seat price rises to 700", '
                  'March 2026')
    my_fail = [x.check for x in audit(good_text.replace(good_basis, month_year))
               if x.severity == "fail"]
    if my_fail:
        return _fail("a quoted line dated to a month and a year was rejected on an "
                     "Observed row: " + ", ".join(my_fail))
    # The date vocabulary itself, since DATE_RE is where this check can silently narrow
    # again. Every form here is one a true citation gets written in; none of the second
    # list is a date, and a bare year is not one either - in this skill's own material a
    # four-digit number is usually a price.
    for form in ("22 July", "22nd of July 2026", "July 22", "Jan. 5", "March 2026",
                 "Sep. 26", "2026-07-22", "2026-07", "22/07/2026", "Q3 2026", "H1 2026",
                 "FY26"):
        if not DATE_RE.search(f'He said "the list is 700 a seat", {form}'):
            return _fail(f'"{form}" was not read as a date on an Observed basis')
    for vague in ("recently", "last week", "on the call", "yesterday", "in 2026"):
        if DATE_RE.search(f'He said "the list is 700 a seat" {vague}'):
            return _fail(f'"{vague}" was read as a date on an Observed basis')
    # And the way out is a lower grade, not a deleted claim: the same unciteable basis
    # graded Inferred leaves the sheet clean.
    downgraded = good_text.replace(good_basis, "Deduced from two unprompted calls")
    downgraded = downgraded.replace("| Observed |", "| Inferred |", 1)
    d_fail = [x.check for x in audit(downgraded) if x.severity == "fail"]
    if d_fail:
        return _fail("downgrading an unciteable Observed row to Inferred did not clear the "
                     "sheet: " + ", ".join(d_fail))

    # Assertion 8: an Observed row may rest on something the user saw for themselves. The
    # four grades had no home for first-hand observation - "the unit next door has been
    # empty since February, I walk past it every day" - and routing it down to Inferred
    # understated the best evidence on the sheet, which block 9 then carried across.
    firsthand_ok = (
        "We have walked past Unit 5 every working day since February 2026; it is unlit, "
        "unfurnished and still carries the letting agent's board",
        "I counted eleven empty bays on the forecourt when I visited on 4 August 2026",
        "Our operations lead was in the room on 22 July 2026 and watched him take the call",
        "Seen first-hand at their open day, 3 March 2026: two of the four lines were idle",
    )
    for basis in firsthand_ok:
        vf = [x.check for x in audit(good_text.replace(good_basis, basis))
              if x.severity == "fail"]
        if vf:
            return _fail(f'a dated first-hand observation was refused as an Observed '
                         f'basis ("{basis[:40]}..."): ' + ", ".join(vf))
    # And what first-hand does not licence: an undated sighting, and hearsay wearing the
    # first person. Both stay off the Observed row.
    firsthand_bad = (
        ("an undated sighting",
         "We have walked past the unit every day and it is plainly empty"),
        ("hearsay in the first person",
         "We were told on 22 July 2026 that they saw the yard standing empty"),
        ("a conclusion rather than an observation",
         "We reckon they are struggling to let it, March 2026"),
    )
    for label, basis in firsthand_bad:
        vf = audit(good_text.replace(good_basis, basis))
        if not any(x.check == "B5b-observed-basis" and x.severity == "fail" for x in vf):
            return _fail(f"{label} was certified as an Observed basis")

    # Assertion 9: block 9's estimate of their reservation value carries its block 5 grade.
    # The zone, the opening and the walk-away are all priced off that one number, and
    # nothing read it: B5-assumed-majority counts Assumed rows flat across the ledger, so a
    # sheet whose zone rested entirely on a guess still printed "0 warning(s)".
    b9_anchor = "- **Their reservation value, estimated:**"
    if b9_anchor not in good_text:
        return _fail("good-sheet.md no longer carries the block 9 'Their reservation "
                     "value, estimated' bullet that B9b is asserted against")
    b9_field = good_text.split(b9_anchor, 1)[1].split("\n- **ZOPA", 1)[0]
    ungraded_zone = (b9_anchor
                     + " around 96k a year, on the pipeline comparator in block 4.")
    vf = audit(good_text.replace(b9_anchor + b9_field, ungraded_zone))
    if not any(x.check == "B9b-zone-grade" and x.severity == "fail" for x in vf):
        return _fail("block 9 priced the zone with no grade on it and the sheet certified")
    # A grade is carried across from the ledger, not assigned in block 9. Claiming Observed
    # when no row is graded Observed is the grade inflating in the one place it is spent.
    inflated = good_text.replace(b9_anchor + b9_field,
                                 b9_anchor + " 96k a year (grade `Observed`, block 5).")
    inflated = inflated.replace("| Observed |", "| Inferred |", 1)
    inflated = inflated.replace(good_basis, "Deduced from two unprompted calls")
    vf = audit(inflated)
    if not any(x.check == "B9b-zone-grade" and x.severity == "fail" for x in vf):
        return _fail("block 9 claimed a grade the block 5 ledger does not hold and the "
                     "sheet certified")
    # An Assumed zone warns; it does not fail. The sheet is buildable on a guess as long as
    # it says it is a guess, which is the same bargain the Assumed grade itself strikes.
    assumed_zone = (b9_anchor + " near 96k a year, but this is a guess: grade `Assumed`, "
                    "and nothing in block 5 prices their cost base.")
    vf = audit(good_text.replace(b9_anchor + b9_field, assumed_zone))
    if [x.check for x in vf if x.severity == "fail"]:
        return _fail("an honestly Assumed-graded zone was failed rather than warned")
    if not any(x.check == "B9-assumed-zone" and x.severity == "warn" for x in vf):
        return _fail("a zone graded Assumed produced no warning")
    # And the forms a real sheet writes the grade in - bolded, lowercase in prose, after a
    # dash - all count. Rejecting one of these pushes the model to reword a true line.
    for form in ("96k a year (grade `Inferred`, from the pipeline row in block 5)",
                 "96k a year. Grade **Reported**, carried from the block 5 row",
                 "96k a year — this is inferred from their behaviour, per block 5",
                 "96k a year, Observed, per the quote document we hold"):
        vf = [x.check for x in audit(good_text.replace(b9_anchor + b9_field,
                                                       b9_anchor + " " + form))
              if x.severity == "fail"]
        if vf:
            return _fail(f'block 9 grade written as "{form[:40]}..." was refused: '
                         + ", ".join(vf))

    # Assertion 10: the Contested line. SKILL.md puts it at the foot of the sheet and B11
    # is documented as "closes with the objection paragraph"; both cannot be last, and the
    # only way to find out which won was to append it and re-run.
    contested = (good_text.rstrip() + "\n\n**Contested:** the user believes the three "
                 "pipeline deals are invented, the sheet holds them Reported, unresolved "
                 "pending evidence.\n")
    vf = [x.check for x in audit(contested) if x.severity == "fail"]
    if vf:
        return _fail("appending the documented 'Contested:' line broke the sheet: "
                     + ", ".join(vf))
    # It is tolerated below the objection paragraph; it may not stand in for one. B11
    # counts the words under the heading, and a long Contested note is not an objection.
    om = OBJECTION_RE.search(good_text)
    padded = (good_text[:om.end()] + ":** they may refuse.\n\n**Contested:** the user "
              "believes the three pipeline deals were named to create urgency and do not "
              "exist; the sheet holds them Reported on the account manager's own words to "
              "our operations lead on 29 July, and treats the disagreement as unresolved "
              "pending the October check on which of the three actually signed.\n")
    if not any(x.check == "B11-objection" and x.severity == "fail" for x in audit(padded)):
        return _fail("a Contested note was counted as the objection paragraph")

    # Assertion 11: the first-hand vocabulary is wide enough that a true citation is not
    # rejected. A narrow verb list is not a safe default here: the cheapest way out of a
    # wrongly refused Observed row is to downgrade it, which is the understatement the
    # first-hand basis was added to stop.
    wide_ok = (
        "We heard only one of the four presses running when we collected our order on "
        "14 July 2026",
        "I toured their Leeds plant on 12 May 2026 and two of the six lines were idle",
        "I noticed on 12 July 2026 that the queue was out of the door",
        "I read the notice on their door on 4 August 2026 and it said closed until further "
        "notice",
        "We were at their AGM on 26 June 2026 when the chair announced the site review",
        "Photographed the empty forecourt myself on 2026-07-14",
        "Our warehouse manager checked the yard on 2 August 2026 and counted eleven idle "
        "pallets",
    )
    for basis in wide_ok:
        vf = [x.check for x in audit(good_text.replace(good_basis, basis))
              if x.severity == "fail"]
        if vf:
            return _fail(f'a dated first-hand observation was refused as an Observed '
                         f'basis ("{basis[:45]}..."): ' + ", ".join(vf))
    # Assertion 12: and not having seen something is not a sighting. SKILL.md rules the
    # absence of a competing bid out as evidence; without this it reads as a dated
    # first-person account and certifies Observed.
    not_a_sighting = (
        ("absence of evidence",
         "We have seen no sign of a competing bid at any point since March 2026"),
        ("a negated sighting",
         "I have not seen a single customer go in since 4 August 2026"),
        ("a third party's sighting that mentions us",
         "Their agent saw us at the open day on 4 August 2026"),
    )
    for label, basis in not_a_sighting:
        vf = audit(good_text.replace(good_basis, basis))
        if not any(x.check == "B5b-observed-basis" and x.severity == "fail" for x in vf):
            return _fail(f"{label} was certified as an Observed basis")

    # Assertion 11b: block 3 has to name its own soft spot. SKILL.md requires the line and
    # nothing read it, so a sheet could price block 9 off a reservation value resting on an
    # alternative nobody had confirmed exists and still certify clean.
    weak_line = re.search(r"(?mi)^.*what\s+is\s+weak\s+about\s+this.*$", good_text)
    if not weak_line:
        return _fail("good-sheet.md no longer carries block 3's 'What is weak about this' "
                     "line that B2c is asserted against")
    stripped = good_text[:weak_line.start()] + good_text[weak_line.end():]
    if not any(x.check == "B2c-block3-fields" and x.severity == "fail"
               for x in audit(stripped)):
        return _fail("block 3 with no 'What is weak about this' line certified clean")

    # Assertion 12b: and the absence test is clause by clause. A true citation often says
    # both what was there and what was not, and vetoing the cell for the second half
    # rejects the evidence for being thorough.
    mixed = ("We drove up to the mast on 3 June 2026 and again on 11 August 2026; both "
             "times there were contractor vans in the compound, which we had not seen in "
             "three years of visits")
    vf = [x.check for x in audit(good_text.replace(good_basis, mixed))
          if x.severity == "fail"]
    if vf:
        return _fail("a dated sighting was refused because a later clause said what was "
                     "not seen: " + ", ".join(vf))

    # Assertion 12c: a do-not-say item is one item however its line wraps. The template
    # writes it as a single long bullet with two bold runs in it, and a wrap landing in
    # front of "**Say instead:**" used to split the bullet and report the complete item as
    # having no replacement line - a failure the author could only clear by reflowing text.
    wrapped_b7 = ('## 7. Two things not to say\n\n'
                  '- **Do not say:** "We have nowhere else to put the aerial." *\n'
                  '  **Why:** it hands them the whole zone in one sentence. *\n'
                  '  **Say instead:** "We have costed the alternative."\n'
                  '- **Do not say:** "Our board meets on 17 September." *\n'
                  '  **Why:** it is a deadline we imposed on ourselves. *\n'
                  '  **Say instead:** "Ofcom needs the address confirmed on 30 September."\n')
    b7_start = good_text.index("## 7.")
    b7_end = good_text.index("## 8.")
    vf = [x.check for x in audit(good_text[:b7_start] + wrapped_b7 + good_text[b7_end:])
          if x.severity == "fail"]
    if vf:
        return _fail("a do-not-say bullet wrapped in front of its bold runs was read as "
                     "several items: " + ", ".join(vf))

    # Assertion 13: block 9 may name its grade in the words a person writes it in, and a
    # grade named only to disclaim it does not raise the Assumed warning.
    for form in ("about 90k a year, which we infer from the pipeline row in block 5",
                 "about 90k a year; this is an inference from block 5, not a quoted figure"):
        vf = [x.check for x in audit(good_text.replace(b9_anchor + b9_field,
                                                       b9_anchor + " " + form))
              if x.severity == "fail"]
        if vf:
            return _fail(f'block 9 naming its grade as "{form[:45]}..." was refused: '
                         + ", ".join(vf))
    disclaimed = (b9_anchor + " about 90k a year, Inferred from the pipeline row. We have "
                  "assumed nothing about their cost base.")
    vd = audit(good_text.replace(b9_anchor + b9_field, disclaimed))
    if [x.check for x in vd if x.severity == "fail"]:
        return _fail("block 9 disclaiming a grade it does not carry was failed")
    if any(x.check == "B9-assumed-zone" for x in vd):
        return _fail("a zone graded Inferred warned as Assumed because the line said it "
                     "had assumed nothing")

    # Assertion 14: the report never lands on the sheet. --json writes wherever it is
    # pointed and the sheet is the one file whose loss costs the user the deliverable; a
    # slipped argument used to replace it with the report and still exit 0.
    with tempfile.TemporaryDirectory() as td:
        victim = Path(td) / "prep-sheet-victim.md"
        victim.write_text(good_text, encoding="utf-8")
        argv = sys.argv
        try:
            sys.argv = ["check_prep.py", str(victim), "--json", str(victim)]
            with open(os.devnull, "w") as quiet, \
                    contextlib.redirect_stdout(quiet), \
                    contextlib.redirect_stderr(quiet):
                rc = main()
        finally:
            sys.argv = argv
        if rc != 2:
            return _fail(f"--json pointed at the sheet returned {rc}, expected 2")
        if victim.read_text(encoding="utf-8") != good_text:
            return _fail("--json pointed at the sheet overwrote it with the report")

    print(f"verify: good-sheet.md passes all {TOTAL_CHECKS} checks")
    print(f"verify: weak-sheet.md fails exactly the expected {len(EXPECTED_WEAK)} checks")
    print(f"verify: hollow-sheet.md fails exactly the expected {len(EXPECTED_HOLLOW)} checks "
          "(block 4 floor, block 4 fields, block 3 fields, Observed basis, block 9, "
          "closing objection)")
    print("verify: B3 does not fire on the 'what would have to be true' field")
    print("verify: headings parse at any level and with a 'Block N' prefix")
    print("verify: block 5 grade is located by value, not by column index")
    print("verify: an Observed basis that quotes nothing, or carries no date, is refused; "
          "a month and a year is a date; the row downgrades instead of being deleted")
    print("verify: a dated first-hand observation is a legitimate Observed basis; an "
          "undated sighting and first-person hearsay are not")
    print("verify: block 9's estimate of their reservation value carries a grade the "
          "ledger holds; an Assumed zone warns rather than fails")
    print("verify: the 'Contested:' line at the foot of the sheet does not break B11")
    print("verify: the first-hand vocabulary accepts a true citation written in ordinary "
          "words; not having seen something is not a sighting")
    print("verify: block 3 has to name what is weak about its own alternative")
    print("verify: a citation that also says what was not seen is still a sighting, and "
          "a do-not-say bullet is one item however its line wraps")
    print("verify: block 9 may name its grade in prose, and a disclaimed grade does not "
          "raise the Assumed warning")
    print("verify: --json refuses to write the report over the sheet it audited")
    print("verify: OK")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Audit a negotiation prep sheet produced by the negotiation-prep skill.")
    ap.add_argument("sheet", nargs="?", help="path to the prep sheet markdown file")
    ap.add_argument("--json", dest="json_out", metavar="PATH",
                    help="also write a machine-readable report to PATH")
    ap.add_argument("--verify", action="store_true",
                    help="run the bundled fixtures and assert the expected findings")
    args = ap.parse_args()

    if args.verify:
        return verify()

    if not args.sheet:
        sys.stderr.write("check_prep: give a prep sheet path, or use --verify\n")
        return 2

    path = Path(args.sheet).expanduser()
    findings = audit(read_sheet(path))
    print(render(findings, path.name))

    if args.json_out:
        out = Path(args.json_out).expanduser()
        # --json writes wherever it is pointed, and the sheet is the one file in the
        # working directory whose loss costs the user the whole deliverable. A slipped
        # argument used to replace it with the report and still exit 0.
        try:
            same = out.resolve() == path.resolve()
        except OSError:
            same = str(out) == str(path)
        if same:
            sys.stderr.write(
                f"check_prep: --json would overwrite the prep sheet at {path}. The report "
                f"is a second file: run it again with --json "
                f"{path.with_suffix('')}-report.json (or any other path). The sheet has "
                f"not been touched.\n")
            return 2
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(
                {"sheet": str(path), "findings": [x.as_dict() for x in findings]},
                indent=2), encoding="utf-8")
        except OSError as exc:
            sys.stderr.write(f"check_prep: cannot write report to {out}: {exc}\n")
            return 2
        print(f"report written to {out}")

    return 1 if any(x.severity == "fail" for x in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
