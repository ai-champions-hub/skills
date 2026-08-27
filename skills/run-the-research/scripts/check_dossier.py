#!/usr/bin/env python3
"""Lint a Research Dossier produced by the run-the-research skill.

    python3 check_dossier.py DOSSIER.md
    python3 check_dossier.py DOSSIER.md --out report.txt
    python3 check_dossier.py --verify

Exit 0 clean, 1 findings, 2 unreadable input or unwritable report, 3 self-test failed.

The linter checks the shape of the evidence, not its truth. It cannot tell you a quote is
real. It can tell you a finding has no quote at all, which is the failure that actually
ships.

Python 3.11, standard library only.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
import urllib.parse

REQUIRED_SECTIONS = [
    "The short answer",
    "Findings",
    "Disagreements",
    "What we could not establish",
    "Integrity notes",
    "Coverage",
]

SOURCE_TYPES = {"primary", "secondary", "promotional"}

# The Findings columns, and where they sit in the template. Lookup is by header name;
# these positions are only the fallback for a table whose header has been renamed.
FINDING_COLUMNS = {"#": 0, "finding": 1, "source": 2, "type": 3, "as of": 4, "read": 5,
                   "quote": 6}

# A verbatim quote is the source's words, not the dossier's verdict. Both Disagreements
# cells are required to carry one, and "We conclude that…" is ordinary abstract language, so
# the patterns below are matched with the quoted spans blanked out. An unbalanced quote
# blanks nothing, so a stray " cannot switch the check off.
QUOTED_SPAN_RE = re.compile(
    r'"[^"\n]{2,}"|\u201c[^\u201d\n]{2,}\u201d|\u00ab[^\u00bb\n]{2,}\u00bb')

# Language that resolves a disagreement instead of presenting it. The Disagreements
# section exists to hand the conflict to a human; a dossier that picks a winner has
# quietly done the deciding it was told not to do.
RESOLUTION_PATTERNS = [
    r"\bthe correct (figure|number|answer|value) is\b",
    r"\bwe conclude\b",
    r"\bthe more (reliable|credible|accurate) (source|figure|study)\b",
    r"\bshould be (?:dis)?regarded\b",
    r"\bis simply wrong\b",
    r"\bsupersedes\b",
    r"\bwe (?:therefore )?(?:side|go) with\b",
]

DATE_RE = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4})\b",
    re.I,
)
URL_RE = re.compile(r"https?://\S+")
# A general web-search results page is a pointer, not a source. Citing one is how a search
# snippet becomes a finding — the failure Step 4 exists to prevent — and it is the one form
# of that failure visible in the URL itself. Only general engines are listed, and a match
# needs the host, the results path and a search term together: a registry's or a journal's
# own search page, and an ordinary page that happens to live on a search engine's domain,
# are left alone.
SEARCH_HOST_RE = re.compile(
    r"^(?:www\.|news\.|scholar\.|search\.|m\.)?"
    r"(?:google\.(?:[a-z]{2,3}\.)?[a-z]{2,3}|bing\.com|duckduckgo\.com|ecosia\.org"
    r"|startpage\.com|brave\.com|yahoo\.com|baidu\.com|yandex\.(?:com|ru))$", re.I)
SEARCH_PATH_RE = re.compile(r"^/(?:search|scholar|s|html|web|do/search|sp/search)?/?$", re.I)
SEARCH_QUERY_RE = re.compile(r"[?&](?:q|query|p|wd|text|as_q)=", re.I)
# Trailing characters that belong to the sentence around a URL, not to the URL.
URL_TRAILING = "\"'\u201d\u2019)]}>,.;:!?*_\u2026|"
# Campaign parameters that make one page look like two when the sources are counted.
TRACKING_PARAMS_RE = re.compile(r"^(?:utm_|mc_c?id$|mc_eid$|fbclid$|gclid$|igshid$)", re.I)
# A short-answer sentence has to name the findings it rests on — "(findings 1, 4)".
FINDING_REF_RE = re.compile(
    r"\(\s*(?:see|per|from|cf\.?|source:)?\s*findings?\s+[#\d][^)]*\)", re.I)
# The one other thing such a sentence may rest on: the absence of evidence, said in those
# words by pointing at its "What we could not establish" entry.
NOT_ESTABLISHED_REF_RE = re.compile(
    r"what[\s*_]+we[\s*_]+could[\s*_]+not[\s*_]+establish", re.I)
# Nothing may follow the finding numbers but punctuation and markdown. A clause smuggled in
# behind the marker is a claim the marker does not cover.
AFTER_REF_RE = re.compile(r"[\s.,;:!?…*_\"'’”)\]}»—–-]*")
ARITHMETIC_RE = re.compile(r"\d[\d,.]*\s*(?:/|÷|\bof\b)\s*\d[\d,.]*\s*=|\=\s*\d[\d,.]*\s*%")

# Sentence splitting for the short answer. Each guard below is here because a false
# boundary is not cosmetic: it either invents an uncited sentence out of half of a real one,
# or hides one by merging it into its cited neighbour.
TERMINATOR_RE = re.compile(r"[.!?…]+")
SENTENCE_START_RE = re.compile(r"[\"'“‘(\[*_A-Z0-9]")
WORD_BEFORE_RE = re.compile(r"([A-Za-z][A-Za-z.]*)$")
# What may sit between the full stop and the space and still belong to the sentence that
# just ended: a closing quote or bracket, or the markdown that closes an emphasis span.
# Without this, `said "a wash." Trials found…` reads as one sentence and an uncited claim
# rides into its cited neighbour.
CLOSERS_RE = re.compile(r"[\"'”’»)\]}*_]*")
# Abbreviations that carry a full stop mid-sentence. Dotted ones — U.S., i.e., a.m. — are
# caught by the dot inside the word, and single letters by their length, so neither needs
# listing here.
ABBREVIATIONS = {
    "al", "approx", "cf", "co", "corp", "dept", "dr", "ed", "eds", "est", "etc", "fig",
    "figs", "inc", "jr", "llc", "ltd", "mr", "mrs", "ms", "no", "nos", "pp", "prof", "sr",
    "st", "vol", "vs",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
}
# A bullet, a numbered item, a heading or a table row starts its own chunk — as does a blank
# line — so that two of them can never be read as one sentence.
CHUNK_START_RE = re.compile(r"(?:[-*+]\s|\d+[.)]\s|#{1,6}\s|\|)")
# The list marker itself comes off the front of the item, because "1." left in place reads
# as a finished sentence resting on nothing.
LIST_MARKER_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


class Finding:
    __slots__ = ("code", "line", "message")

    def __init__(self, code: str, line: int, message: str) -> None:
        self.code, self.line, self.message = code, line, message

    def __str__(self) -> str:
        where = f"line {self.line}" if self.line else "document"
        return f"{self.code:<24} {where:<12} {self.message}"


def split_sections(text: str) -> dict[str, tuple[int, list[str]]]:
    """heading -> (line number, body lines)"""
    out: dict[str, tuple[int, list[str]]] = {}
    current, buf, start = None, [], 0
    for i, line in enumerate(text.split("\n"), 1):
        m = re.match(r"^##\s+(.*?)\s*$", line)
        if m:
            if current is not None:
                out[current] = (start, buf)
            current, buf, start = m.group(1), [], i
        elif current is not None:
            buf.append(line)
    if current is not None:
        out[current] = (start, buf)
    return out


def table_rows(body: list[str], start_line: int) -> tuple[list[str], list[tuple[int, list[str]]]]:
    """Header cells and data rows of the first markdown table in a section."""
    header: list[str] = []
    rows: list[tuple[int, list[str]]] = []
    seen_header = False
    for offset, line in enumerate(body, 1):
        s = line.strip()
        if not s.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not seen_header:
            seen_header, header = True, cells
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append((start_line + offset, cells))
    return header, rows


def finding_columns(header: list[str]) -> dict[str, int]:
    """Where each Findings column sits, by header name, position as the fallback.

    Read by name so that an extra column — a Modality column, say — shifts nothing.
    A column whose header is missing or renamed falls back to its template position.
    """
    idx = dict(FINDING_COLUMNS)
    for i, cell in enumerate(header):
        key = cell.strip().strip("*").strip().lower()
        if key in FINDING_COLUMNS:
            idx[key] = i
    return idx


def cell_at(cells: list[str], i: int) -> str:
    return cells[i] if 0 <= i < len(cells) else ""


def first_url(cell: str) -> str:
    """The first URL in a table cell, with the surrounding punctuation trimmed off.

    A closing bracket is kept where the URL opened one — Wikipedia titles really do end
    in "(disambiguation)" — and stripped where it is the tail of a markdown link.
    """
    m = URL_RE.search(cell)
    if not m:
        return ""
    url = m.group(0)
    while url and url[-1] in URL_TRAILING:
        if url[-1] == ")" and url.count("(") >= url.count(")"):
            break
        url = url[:-1]
    return url


def is_search_results_page(url: str) -> bool:
    """True for a general web-search results page, which is a pointer and never a source."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    return bool(SEARCH_HOST_RE.match((parts.hostname or "").lower())
                and SEARCH_PATH_RE.match(parts.path or "/")
                and SEARCH_QUERY_RE.search("?" + (parts.query or "")))


def source_key(url: str) -> str:
    """One page, one key.

    http/https, a leading www., a trailing slash, a #fragment and a campaign parameter all
    name the same page, and counting them as separate sources would fault a Coverage block
    that is right.
    """
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return url.strip().lower()
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = (parts.path or "").rstrip("/").lower()
    query = "&".join(sorted(
        kv for kv in (parts.query or "").split("&")
        if kv and not TRACKING_PARAMS_RE.match(kv.split("=")[0])))
    return f"{host}{path}?{query}" if query else f"{host}{path}"


def aside_spans(text: str) -> list[tuple[int, int]]:
    """Character ranges of every bracket pair that actually closes.

    Matched with a stack rather than counted, because a stray unclosed "(" would otherwise
    suppress every boundary after it and merge an uncited sentence into its cited neighbour —
    a one-character way to switch the check off.
    """
    spans: list[tuple[int, int]] = []
    open_at: dict[str, list[int]] = {"(": [], "[": []}
    for i, ch in enumerate(text):
        if ch in open_at:
            open_at[ch].append(i)
        elif ch in (")", "]"):
            stack = open_at["(" if ch == ")" else "["]
            if stack:
                spans.append((stack.pop(), i))
    return spans


def split_sentences(text: str) -> list[tuple[int, str]]:
    """(offset, sentence) for one paragraph of prose.

    Splits on terminal punctuation, but only where it really terminates: not inside a
    figure (3.5), a version or a bare domain, not after an abbreviation, and not inside a
    bracketed aside such as "(findings 1, 4)" or "[NOT FOUND]". A closing quote or bracket
    between the stop and the space belongs to the sentence that just ended.
    """
    pieces: list[tuple[int, str]] = []
    asides = aside_spans(text)
    start = 0
    for m in TERMINATOR_RE.finditer(text):
        if any(a < m.start() < b for a, b in asides):
            continue  # inside a bracketed aside — nothing ends there
        end = CLOSERS_RE.match(text, m.end()).end()
        if text[end:end + 1] not in ("", " "):
            continue  # 3.5, v1.2, example.com — a full stop with a word glued to it
        nxt = text[end:].lstrip()
        if nxt and not SENTENCE_START_RE.match(nxt):
            continue  # what follows does not open a sentence
        word = WORD_BEFORE_RE.search(text[:m.start()])
        if word and (len(word.group(1)) == 1 or "." in word.group(1)
                     or word.group(1).lower() in ABBREVIATIONS):
            continue  # e.g. / U.S. / Fig. — an abbreviation, not an ending
        pieces.append((start, text[start:end]))
        start = end
    pieces.append((start, text[start:]))
    return [(off + len(s) - len(s.lstrip()), s.strip()) for off, s in pieces if s.strip()]


def section_sentences(body: list[str], start_line: int) -> list[tuple[int, str]]:
    """(line number, sentence) for a section's prose.

    Lines are joined into their paragraph before splitting, because a sentence in the
    template wraps across several of them; each sentence is reported at the line it starts
    on. A blockquote or list marker is stripped rather than skipped — a claim inside one is
    still a claim, and a marker left in place ("1.") reads as a sentence of its own.
    """
    out: list[tuple[int, str]] = []
    chunk: list[tuple[int, str]] = []

    def flush() -> None:
        if not chunk:
            return
        text, offsets = "", []
        for line, s in chunk:
            if text:
                text += " "
            offsets.append((len(text), line))
            text += s
        for off, sentence in split_sentences(text):
            line = offsets[0][1]
            for at, ln in offsets:
                if at <= off:
                    line = ln
            out.append((line, sentence))
        chunk.clear()

    for offset, raw in enumerate(body, 1):
        line = re.sub(r"^\s*>+\s*", "", raw).strip()
        if not line:
            flush()
            continue
        if CHUNK_START_RE.match(line):
            flush()
            line = LIST_MARKER_RE.sub("", line)
            if not line:
                continue
        chunk.append((start_line + offset, line))
    flush()
    return out


def names_what_it_rests_on(sentence: str) -> bool:
    """True where a short-answer sentence names what it rests on.

    Either it ends with the finding numbers — nothing after them but punctuation and
    markdown, so a clause smuggled in behind the marker is not covered by it — or it rests
    on the absence of evidence and points at its "What we could not establish" entry, which
    is prose and may sit anywhere in the sentence.
    """
    if NOT_ESTABLISHED_REF_RE.search(sentence):
        return True
    return any(AFTER_REF_RE.fullmatch(sentence[m.end():])
               for m in FINDING_REF_RE.finditer(sentence))


def check(text: str) -> list[Finding]:
    out: list[Finding] = []
    sections = split_sections(text)

    # --- structure -------------------------------------------------------------
    present = [s for s in REQUIRED_SECTIONS if s in sections]
    for name in REQUIRED_SECTIONS:
        if name not in sections:
            out.append(Finding("MISSING_SECTION", 0,
                               f"required section '## {name}' is absent — add it, in the "
                               f"template's order ({', '.join(REQUIRED_SECTIONS)}); a "
                               f"section with nothing honest to put in it is a finding "
                               f"about the sweep, not a section to delete"))

    ordered = sorted(present, key=lambda n: sections[n][0])
    if ordered != present:
        out.append(Finding("SECTION_ORDER", sections[ordered[0]][0],
                           f"sections are out of order: expected {present}, found "
                           f"{ordered} — move them back into the expected order so a "
                           f"reader meets the answer before the evidence"))

    # --- the short answer ------------------------------------------------------
    # The paragraph that gets repeated in a meeting. An uncited sentence here is a
    # conclusion nobody can trace back to a source, which is the failure this skill exists
    # to prevent — so it is read sentence by sentence, because one uncited sentence sitting
    # beside three cited ones is the version of that failure that travels furthest.
    if "The short answer" in sections:
        line0, body = sections["The short answer"]
        sentences = section_sentences(body, line0)
        if not sentences:
            out.append(Finding("SHORT_ANSWER_UNCITED", line0,
                               "The short answer is empty; it has to state what the record "
                               "supports and name the findings that support it"))
        for line, sentence in sentences:
            if not names_what_it_rests_on(sentence):
                out.append(Finding("SHORT_ANSWER_UNCITED", line,
                                   f"this sentence rests on nothing a reader can trace: "
                                   f"{sentence[:70]!r} — end it with the finding numbers it "
                                   f"rests on, '(findings 1, 4)', or, where it rests on the "
                                   f"absence of evidence, say so and point at its 'What we "
                                   f"could not establish' entry"))

    # --- findings table --------------------------------------------------------
    derived_rows: set[str] = set()
    cited_sources: set[str] = set()
    if "Findings" in sections:
        line0, body = sections["Findings"]
        header, rows = table_rows(body, line0)
        col = finding_columns(header)
        if not rows:
            out.append(Finding("FINDING_NO_SOURCE", line0,
                               "Findings section contains no table rows — a sweep that "
                               "opened nothing has no dossier to write; if every route "
                               "really was refused, say so in Integrity notes and put the "
                               "questions in 'What we could not establish' instead"))
        for line, cells in rows:
            _num, claim, source, stype, read, quote = (
                cell_at(cells, col[name]) for name in
                ("#", "finding", "source", "type", "read", "quote"))
            ref = _num or (cells[0] if cells else "?")

            url = first_url(source)
            if not url:
                out.append(Finding("FINDING_NO_SOURCE", line,
                                   f"finding {ref}: Source column has no URL — put the "
                                   f"address of the page you read in it, so the reader can "
                                   f"open the same page you did"))
            elif is_search_results_page(url):
                out.append(Finding("FINDING_NO_SOURCE", line,
                                   f"finding {ref}: Source is a search results page, which "
                                   f"is a pointer and not a source — open the page it points "
                                   f"to, quote that page, and cite its URL here; if the "
                                   f"finding is about what the search itself returned, it "
                                   f"belongs in 'What we could not establish' instead"))
            else:
                cited_sources.add(source_key(url))
            if re.sub(r"[*_`]", "", stype).strip().lower() not in SOURCE_TYPES:
                out.append(Finding("BAD_SOURCE_TYPE", line,
                                   f"finding {ref}: Type is {stype!r}, expected one of "
                                   f"{sorted(SOURCE_TYPES)} — 'primary' is the thing "
                                   f"itself, 'secondary' is someone writing about it, "
                                   f"'promotional' is anyone selling it or funded by "
                                   f"them; pick the one that tells the reader how much "
                                   f"to discount the row"))
            if not DATE_RE.search(read):
                out.append(Finding("FINDING_NO_DATE", line,
                                   f"finding {ref}: Read column has no parseable date — "
                                   f"put the day you fetched the page in it, as "
                                   f"'2026-08-19' or '19 August 2026'; 'last week' and "
                                   f"'recently' cannot be re-checked"))
            stripped = quote.strip().strip('"').strip("'").strip("*").strip()
            if len(stripped) < 15:
                out.append(Finding("FINDING_NO_QUOTE", line,
                                   f"finding {ref}: Quote is missing or too short to be a "
                                   f"real passage — paste the source's own words, roughly "
                                   f"a sentence, enough that the claim still stands when "
                                   f"the quote is read on its own; a single adjective is "
                                   f"a testimonial, not evidence"))
            if ARITHMETIC_RE.search(claim) and "derived" not in claim.lower():
                out.append(Finding("UNLABELLED_DERIVED", line,
                                   f"finding {ref}: contains computed arithmetic but is not "
                                   f"labelled derived — the sum is yours, not the source's, "
                                   f"so open the Finding cell with 'Derived:', leave the "
                                   f"arithmetic visible, and list the row under 'Derived "
                                   f"figures' in Coverage"))
            if "derived" in claim.lower():
                derived_rows.add(_num.strip())

    # --- disagreements ---------------------------------------------------------
    if "Disagreements" in sections:
        line0, body = sections["Disagreements"]
        for offset, line in enumerate(body, 1):
            unquoted = QUOTED_SPAN_RE.sub(" ", line)
            for pat in RESOLUTION_PATTERNS:
                if re.search(pat, unquoted, re.I):
                    out.append(Finding("RESOLVED_DISAGREEMENT", line0 + offset,
                                       f"disagreement is resolved rather than presented: "
                                       f"{line.strip()[:70]!r} — leave both quotes standing "
                                       f"and use the last column for why they may differ "
                                       f"(different populations, tasks, question wording, "
                                       f"funding), without naming a winner; deciding is the "
                                       f"reader's job, not the dossier's"))
                    break

    # --- what we could not establish -------------------------------------------
    if "What we could not establish" in sections:
        line0, body = sections["What we could not establish"]
        content = "\n".join(body).strip()
        entries = [ln for ln in body if ln.strip()]
        # Matches a bare denial however it is dressed up — "None", "None.",
        # "None — every question was resolved", "N/A", "- nothing outstanding" — but only
        # when the denial *is* the whole section. A real gap that happens to open "Nothing
        # in the record…" or "None of the five sources measured…" is an entry, not a denial.
        denial = len(entries) <= 1 and re.fullmatch(
            r"[-*\s]*(?:(?:none|nothing)(?!\s+(?:of|in|on|that|which|from|about|among|across|we"
            r"|the|any|published|measured|reported|stated|surveyed|tracked)\b)"
            r"|n/?a|not applicable|no gaps|everything (?:was )?(?:resolved|established))\b[^\n]{0,60}",
            content, re.I)
        if not content or denial:
            out.append(Finding("EMPTY_NOT_ESTABLISHED", line0,
                               "section is empty or claims nothing was left unestablished; a "
                               "sweep that resolved every question almost certainly stopped "
                               "early — name at least one question the record did not "
                               "answer, and where you looked for it: '- Cost of exit. The "
                               "contract is not public and no customer wrote one up.'"))

    # --- coverage --------------------------------------------------------------
    if "Coverage" in sections:
        line0, body = sections["Coverage"]
        content = " ".join(body)

        m = re.search(r"Modalities run:\s*([^.\n]*)", content, re.I)
        if m:
            listed = [x.strip() for x in re.split(r"[,;]", m.group(1)) if x.strip()]
            if len(listed) < 5:
                out.append(Finding("COVERAGE_MISMATCH", line0,
                                   f"only {len(listed)} of 5 modalities recorded as run "
                                   f"({', '.join(listed)}); a skipped modality stays in this "
                                   f"list with its reason in brackets — 'Record (skipped: no "
                                   f"public register)' — not in a sentence after it"))
        else:
            out.append(Finding("COVERAGE_MISMATCH", line0,
                               "Coverage block does not record which modalities ran — add "
                               "the line 'Modalities run: Claim, Opponent, Record, Time, "
                               "Practitioner.', keeping any skip inside the list with its "
                               "reason in brackets"))

        m = re.search(r"Sources opened:\s*(\d+)\s*of\s*(\d+)", content, re.I)
        if m:
            opened, found = int(m.group(1)), int(m.group(2))
            if opened > found:
                out.append(Finding("COVERAGE_MISMATCH", line0,
                                   f"Coverage claims {opened} sources opened of {found} "
                                   f"found; every source you opened is one you found, so "
                                   f"'found' can never be the smaller number — recount both, "
                                   f"counting each distinct work once"))
            elif opened < len(cited_sources):
                out.append(Finding("COVERAGE_MISMATCH", line0,
                                   f"Coverage claims {opened} sources opened, but the "
                                   f"Findings table cites {len(cited_sources)} distinct "
                                   f"addresses, and no finding may come from a page you did "
                                   f"not open — raise 'Sources opened' to at least "
                                   f"{len(cited_sources)}, raising 'found' with it if that "
                                   f"is now the smaller number; if two rows are the same "
                                   f"document under two addresses, cite it once, the same "
                                   f"way, in both"))
        else:
            out.append(Finding("COVERAGE_MISMATCH", line0,
                               "Coverage block does not record sources opened of sources "
                               "found — add the line 'Sources opened: 14 of 31 found.', "
                               "where 'found' counts the distinct works your searches put "
                               "in front of you and 'opened' counts the ones you read"))

        m = re.search(r"Derived figures:\s*([^.\n]*)", content, re.I)
        if m and "Findings" in sections:
            claimed = {x.strip().lstrip("#") for x in re.split(r"[,;]", m.group(1))
                       if x.strip() and x.strip().lower() not in {"none", "-", "0"}}
            for ref in sorted(claimed - derived_rows):
                out.append(Finding("UNLABELLED_DERIVED", line0,
                                   f"Coverage lists finding {ref} as derived, but that row is "
                                   f"not labelled derived — open that Finding cell with "
                                   f"'Derived:', or take the row off the 'Derived figures' "
                                   f"list; the two halves of the document have to agree"))

    return out


def self_test() -> int:
    here = pathlib.Path(__file__).resolve().parent
    assets = here.parent / "assets"
    good, bad = assets / "example-dossier.md", assets / "example-dossier-bad.md"
    problems: list[str] = []

    if not good.is_file() or not bad.is_file():
        print(f"--verify FAILED: bundled examples missing under {assets}", file=sys.stderr)
        return 3

    got = check(good.read_text(encoding="utf-8"))
    if got:
        problems.append("example-dossier.md should lint clean but produced: "
                        + "; ".join(f"{f.code}@{f.line}" for f in got))

    # Every code this skill documents must actually fire on the bad example.
    expected = {
        "SHORT_ANSWER_UNCITED", "FINDING_NO_SOURCE", "FINDING_NO_QUOTE", "FINDING_NO_DATE",
        "BAD_SOURCE_TYPE", "RESOLVED_DISAGREEMENT", "COVERAGE_MISMATCH",
        "UNLABELLED_DERIVED", "EMPTY_NOT_ESTABLISHED",
    }
    fired = {f.code for f in check(bad.read_text(encoding="utf-8"))}
    for code in sorted(expected - fired):
        problems.append(f"example-dossier-bad.md should trigger {code} and did not")

    # The short answer is read sentence by sentence, so a sentence resting on nothing has to
    # be caught standing next to cited ones — in the bad example above, and in the first two
    # cases here, both of which a check over the section as a whole let straight past.
    good_text = good.read_text(encoding="utf-8")

    def with_short_answer(paragraph: str) -> str:
        head, _, rest = good_text.partition("## The short answer\n")
        _body, sep, tail = rest.partition("\n## Findings")
        return head + "## The short answer\n" + paragraph + sep + tail

    smuggled = good_text.replace("## The short answer\n",
                                 "## The short answer\nVendor X is the clear choice.\n", 1)
    if not any(f.code == "SHORT_ANSWER_UNCITED" for f in check(smuggled)):
        problems.append("an uncited sentence alongside cited ones should trigger "
                        "SHORT_ANSWER_UNCITED")

    trailing = good_text.replace("(findings 1, 3, 4). Controlled",
                                 "(findings 1, 3, 4) and we should commit now. Controlled", 1)
    if not any(f.code == "SHORT_ANSWER_UNCITED" for f in check(trailing)):
        problems.append("a claim smuggled in after the finding numbers should trigger "
                        "SHORT_ANSWER_UNCITED")

    if not any(f.code == "SHORT_ANSWER_UNCITED" for f in check(with_short_answer("\n"))):
        problems.append("an empty short answer should trigger SHORT_ANSWER_UNCITED")

    # Two ways a boundary can go missing, each of which hides an uncited sentence by merging
    # it into its cited neighbour: a closing quote after the full stop, and a stray "(" that
    # would make every later stop look like it sat inside an aside.
    quoted = ('The panel summarised the record as "a wash." Controlled trials found no '
              'speed-up (findings 1, 2).\n')
    if not any(f.code == "SHORT_ANSWER_UNCITED" for f in check(with_short_answer(quoted))):
        problems.append("an uncited sentence ending in a quotation should trigger "
                        "SHORT_ANSWER_UNCITED")

    unclosed = ('The evidence strongly supports adoption (per the vendor. Controlled trials '
                'found no speed-up (findings 1, 2).\n')
    if not any(f.code == "SHORT_ANSWER_UNCITED" for f in check(with_short_answer(unclosed))):
        problems.append("an unclosed bracket should not suppress the sentence boundaries "
                        "after it")

    # And the splitting must not invent boundaries: an abbreviation, a decimal figure and a
    # dotted acronym are not sentence endings, and the absence-of-evidence sentence names no
    # finding on purpose.
    unbroken = ("The controlled trials, e.g. the 2025 and 2026 runs, disagree with the U.S. "
                "vendor surveys by some 19.5 percentage points (findings 1, 3). No source in "
                "this sweep priced the maintenance tail (see *What we could not establish*).\n")
    misread = check(with_short_answer(unbroken))
    if misread:
        problems.append("abbreviations, decimals and a 'What we could not establish' pointer "
                        "should not be read as uncited sentences: "
                        + "; ".join(f"{f.code}@{f.line}" for f in misread))

    # Nor may the list marker of a short answer written as points be read as a sentence.
    listed = ("1. The evidence splits by who is measuring what (findings 1, 3, 4).\n"
              "2. Controlled trials found no speed-up (findings 1, 2).\n")
    mislisted = check(with_short_answer(listed))
    if mislisted:
        problems.append("a short answer written as numbered points, every point cited, "
                        "should lint clean: "
                        + "; ".join(f"{f.code}@{f.line}" for f in mislisted))

    # A search results page in the Source column is a snippet wearing a source's clothes:
    # the one form of "cited the snippet, not the page" that is visible in the URL.
    HBR = "https://hbr.org/2025/09/ai-generated-workslop-is-destroying-productivity"
    serp = good_text.replace(HBR, "https://www.google.com/search?q=review+burden+ai", 1)
    if not any(f.code == "FINDING_NO_SOURCE" for f in check(serp)):
        problems.append("a search results page in the Source column should trigger "
                        "FINDING_NO_SOURCE")

    # And it must not fire on a real page that merely lives on a search engine's domain, on
    # a registry's or publisher's own search page — which can legitimately be the document a
    # finding is about — or on a URL that simply carries a "q" parameter.
    for url in ("https://books.google.com/books?id=Zx9tAAAAMAAJ&q=productivity",
                "https://scholar.google.com/citations?user=Ab3dEfGhIjK",
                "https://clinicaltrials.gov/search?cond=low+back+pain",
                "https://www.sciencedirect.com/science/article/pii/S0003687018301479",
                "https://duckduckgo.com/about",
                "https://europepmc.org/article/MED/29578368?query=sit-stand"):
        innocent = check(good_text.replace(HBR, url, 1))
        if any(f.code == "FINDING_NO_SOURCE" for f in innocent):
            problems.append(f"{url} is a source, not a search results page, and should not "
                            f"trigger FINDING_NO_SOURCE")

    # Every finding rests on a page that was opened, so "Sources opened" cannot be smaller
    # than the number of distinct pages the Findings table cites.
    undercount = good_text.replace("Sources opened: 14 of 31 found.",
                                   "Sources opened: 3 of 31 found.", 1)
    if not any(f.code == "COVERAGE_MISMATCH" for f in check(undercount)):
        problems.append("a Coverage block opening fewer sources than the Findings table "
                        "cites should trigger COVERAGE_MISMATCH")

    # But http/https, www., a trailing slash, a #fragment and a campaign parameter are one
    # page and not five, and a count that says so must pass.
    same_page = good_text.replace(
        "https://metr.org/blog/2026-02-24-uplift-update/",
        "http://www.metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study"
        "?utm_source=newsletter#results", 1
    ).replace("Sources opened: 14 of 31 found.", "Sources opened: 4 of 31 found.", 1)
    variants = check(same_page)
    if variants:
        problems.append("two rows citing the same page under different URL forms are one "
                        "source, not two: "
                        + "; ".join(f"{f.code}@{f.line}" for f in variants))

    # Both Disagreements cells are required to carry a verbatim quote, and "We conclude
    # that…" is how a paper's own abstract talks. The source's words are not the dossier
    # deciding, so resolution language is looked for outside the quotes only.
    quoted_conclusion = good_text.replace(
        '(finding 4) "measured against a defined set of benchmark implementation tasks"',
        '(finding 4) "We conclude that assisted coding is faster, measured against a defined '
        'set of benchmark implementation tasks"', 1)
    quoted = check(quoted_conclusion)
    if any(f.code == "RESOLVED_DISAGREEMENT" for f in quoted):
        problems.append("a verbatim quote containing 'We conclude' is the source talking, "
                        "not the dossier resolving, and should not trigger "
                        "RESOLVED_DISAGREEMENT")
    # But the same words in the dossier's own column still resolve the disagreement.
    own_voice = good_text.replace(
        "The authors themselves state the task mix changed.",
        "The authors themselves state the task mix changed, so we conclude the later study "
        "is the one to use.", 1)
    if not any(f.code == "RESOLVED_DISAGREEMENT" for f in check(own_voice)):
        problems.append("resolution language outside the quotes should still trigger "
                        "RESOLVED_DISAGREEMENT")

    # Markdown emphasis around a source type is emphasis, not a fourth type.
    emphasised = good_text.replace("| promotional |", "| **promotional** |", 1)
    if any(f.code == "BAD_SOURCE_TYPE" for f in check(emphasised)):
        problems.append("'**promotional**' is the promotional type in bold and should not "
                        "trigger BAD_SOURCE_TYPE")

    # A sentence that names its findings names them whether or not it says "see".
    see_ref = good_text.replace("(findings 1, 3, 4)", "(see findings 1, 3, 4)", 1)
    if any(f.code == "SHORT_ANSWER_UNCITED" for f in check(see_ref)):
        problems.append("'(see findings 1, 3, 4)' names the findings the sentence rests on "
                        "and should not trigger SHORT_ANSWER_UNCITED")

    # --out names a report. Writing it over the dossier would destroy the sweep, so the two
    # paths are compared through ./, .. and a symlink before anything is written.
    if not same_file(good, pathlib.Path(str(good.parent) + "/./" + good.name)):
        problems.append("same_file should see through a ./ segment, or --out could still "
                        "overwrite the dossier")
    if same_file(good, bad):
        problems.append("same_file should not call two different files the same file")

    # With no Findings table there is no row to be unlabelled: MISSING_SECTION is the whole
    # story, and a second code pointing at a row that does not exist sends the reader hunting.
    headless = ("# Research Dossier — headless\n\n## Coverage\nModalities run: Claim, "
                "Opponent, Record, Time, Practitioner. Rounds: 2.\nSources opened: 4 of 9 "
                "found.\nDerived figures: 3.\n")
    if any(f.code == "UNLABELLED_DERIVED" for f in check(headless)):
        problems.append("a dossier with no Findings section should report the missing "
                        "section, not accuse a row that does not exist of being unlabelled")

    # A dossier missing everything must report every structural code.
    stub = check("# Research Dossier — nothing\n")
    if not any(f.code == "MISSING_SECTION" for f in stub):
        problems.append("an empty dossier should trigger MISSING_SECTION")

    # Sections in the wrong order must report SECTION_ORDER.
    reordered = check("# Research Dossier — reordered\n\n## Findings\n\n## The short answer\n")
    if not any(f.code == "SECTION_ORDER" for f in reordered):
        problems.append("a dossier with reordered sections should trigger SECTION_ORDER")

    if problems:
        print("--verify FAILED", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 3
    print("--verify OK: the bundled fixtures behave as this script asserts.\n"
          "           SKILL.md is not read — if you edited it, check the prose yourself.")
    return 0


def same_file(a: pathlib.Path, b: pathlib.Path) -> bool:
    """True where two paths name the same file — through ./, .., a symlink or a hard link."""
    try:
        if a.samefile(b):
            return True
    except OSError:
        pass
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("dossier", nargs="?", help="path to the dossier markdown file")
    ap.add_argument("--out", help="also write the report to this path")
    ap.add_argument("--verify", action="store_true", help="self-test against bundled examples")
    args = ap.parse_args()

    if args.verify:
        return self_test()
    if not args.dossier:
        ap.error("provide a dossier path, or --verify")

    path = pathlib.Path(args.dossier)
    # --out names a report, never the dossier. Writing the report over the dossier would
    # replace the whole sweep with three lines saying it was clean, and exit 0 while doing
    # it, so it is refused before anything is read or printed.
    if args.out and same_file(pathlib.Path(args.out), path):
        print(f"refusing to write the report over the dossier itself ({path}) — that would "
              f"replace the dossier with the lint report and lose the sweep; give --out a "
              f"different path, such as {path.with_suffix('.lint.txt')}, or drop --out and "
              f"read the report on screen", file=sys.stderr)
        return 2

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        print(f"cannot read {path}: {e}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"cannot read {path}: it is not UTF-8 text — if this is the dossier, re-save "
              f"it as UTF-8 (a file pasted out of a word processor is often UTF-16 or "
              f"Latin-1); if it is not, check the path", file=sys.stderr)
        return 2

    findings = check(text)
    lines = [f"check_dossier.py — {path.name}", ""]
    if findings:
        lines += [f"{len(findings)} finding(s):", ""]
        lines += ["  " + str(f) for f in findings]
        lines += ["", "Fix the dossier, not the linter."]
    else:
        lines.append("clean — every finding carries a source, a type, a date and a quote; "
                     "disagreements are left open; coverage is internally consistent.")

    report = "\n".join(lines)
    print(report)
    if args.out:
        try:
            pathlib.Path(args.out).write_text(report + "\n", encoding="utf-8")
        except OSError as e:
            print(f"cannot write {args.out}: {e}", file=sys.stderr)
            return 2
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
