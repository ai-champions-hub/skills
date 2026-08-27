#!/usr/bin/env python3
"""trace_check.py - mechanical evidence for a prompt-doctor diagnosis.

Does the checks a person reads past: which numbers in the output cannot be found
in anything the model was given, where each number that CAN be found actually sits
in the material, which quoted spans are not in the source, and which structural
defects are present in the prompt itself.

It does not diagnose. It produces the evidence the diagnosis is written against.

Python 3.11, standard library only. Writes to the path you give it, never into
the skill folder.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_DIR = SKILL_ROOT / "assets" / "example-case"

# A number's value is four things - sign, magnitude, currency, and whether it is a
# percentage - and a pattern that reads the digit run alone loses three of them. -5
# came back as 5, so a loss read as a gain; -$4.2 million lost both the minus and
# the dollar; .05 was invisible; 1e-5 came back as 1, wrong by five orders of
# magnitude. All four parts are captured here and all four travel with the value.
#
# A minus is not always a hyphen. Word, Excel, PDF exports and the assistants
# themselves emit U+2212 MINUS SIGN and U+2013 EN DASH for a negative, and reading
# those as unsigned is the same loss-reads-as-a-gain failure the ASCII case was fixed
# for. A dash directly after a digit is a range or an ISO date, never a sign, and the
# first lookbehind already blocks it, so 12-15 and 5–10% keep both endpoints positive.
# U+2014 EM DASH is left out: it is punctuation far more often than arithmetic.
MINUS_SIGNS = "-−–"
SIGN_CLASS = r"[-+−–]"

# Finance, procurement and pharma documents write the currency as an ISO code far more
# often than as a symbol - "a net loss of EUR 1,400,000" - and a symbols-only pattern
# read that as an unqualified 1,400,000. An output re-denominating it as USD 1,400,000
# then traced cleanly, which is the euro-reported-as-dollars flip this check exists to
# catch. Codes are matched uppercase only, and only touching a number, so ordinary prose
# is unaffected. TRY, ALL and PHP are deliberately absent: in caps they are an English
# verb, an English determiner and a programming language far more often than they are
# the lira, the lek and the peso.
CURRENCY_SYMBOLS = "$£€¥"
CURRENCY_CODES = {
    "USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥",
    "AED": "AED", "AUD": "AUD", "BRL": "BRL", "CAD": "CAD", "CHF": "CHF",
    "CNY": "CNY", "RMB": "CNY", "CZK": "CZK", "DKK": "DKK", "HKD": "HKD",
    "IDR": "IDR", "ILS": "ILS", "INR": "INR", "KRW": "KRW", "MXN": "MXN",
    "MYR": "MYR", "NOK": "NOK", "NZD": "NZD", "PLN": "PLN", "RUB": "RUB",
    "SAR": "SAR", "SEK": "SEK", "SGD": "SGD", "THB": "THB", "TWD": "TWD",
    "VND": "VND", "ZAR": "ZAR",
}
CODE_ALT = "|".join(sorted(CURRENCY_CODES))
# The words, for the registers that spell the unit out. "Pounds" is left out on purpose:
# it is a unit of mass often enough that reading "4.2 pounds of material" as sterling
# would invent a currency clash against a figure that has none.
CURRENCY_WORD_ALT = "dollars?|euros?|yen"
CURRENCY_WORDS = {"dollar": "$", "dollars": "$", "euro": "€", "euros": "€", "yen": "¥"}

# A digit run not glued to a letter, so Q2, H1, GPT-5, COVID-19 and ISO8601 do
# not contribute phantom numbers. The second lookbehind catches the letter-hyphen
# forms; an ISO date is digit-hyphen-digit, which no lookbehind can tell from the
# range 12-15, so it is masked instead - see below. Both lookbehinds are tested at
# the first character of the literal, which is now the sign, so GPT-5 is still
# nothing while a minus sign after a space survives as a minus sign.
NUM_RE = re.compile(
    r"(?<![A-Za-z0-9._,])(?<![A-Za-z]-)"
    r"(?P<paren>\()?"                             # accounting negative: (1,234) is -1234
    rf"(?P<sign>{SIGN_CLASS})?"
    rf"(?:(?:(?P<symbol>[{CURRENCY_SYMBOLS}])|(?P<code>{CODE_ALT}))[ \u00a0]?)?"
    rf"(?P<sign2>{SIGN_CLASS})?"
    r"(?P<magnitude>\d[\d,]*(?:\.\d+)?|\.\d+)"    # 1,234.5 and the leading decimal .05
    r"(?P<exponent>[eE][-+]?\d+(?![A-Za-z]))?"    # 1e-5 and 1.2E+06, but not 2.3x
    r"(?P<percent>%)?"
    r"(?(paren)\))")                              # close only if it opened

# "61 percent" is not the number 61, and outside a spreadsheet the unit is written
# as a word far more often than as a symbol. Read from the same window after the
# literal that the multiplier and the trailing currency are read from.
PERCENT_TAIL_RE = re.compile(r"^\s*(?:%|percent(?:age)?s?\b|per\s?cent\b|pct\b)", re.I)

# "1,400,000 EUR", "1.400.000 €" and "12.4 million dollars" put the unit after the figure -
# the trailing symbol is the standard form in German, French, Italian and Spanish
# accounts, so a prefix-only reading is blind to a whole continent's filings. Anchored,
# so only a unit touching the number counts - at most one multiplier word may sit
# between. The window has to hold "<space>million<space>dollars"; the anchor, not the
# width, is what stops a currency named later in the sentence being attached here.
TAIL_WIDTH = 24
CURRENCY_TAIL_RE = re.compile(
    rf"^[\s\u00a0]*(?:(?:k|m|mm|bn|b|thousand|million|billion)[\s\u00a0]+)?"
    rf"(?:(?P<sym>[{CURRENCY_SYMBOLS}])|(?P<code>{CODE_ALT})\b"
    rf"|(?P<word>(?i:{CURRENCY_WORD_ALT}))\b)")

# 2026-08-25 is one date, not the three numbers 2026, 08 and 25. An output that
# renders a date this way against a source that writes "14 May 2026" would inject
# three phantom rows into the central evidence table. Masked to an equal-length
# run, so every offset into the masked text is still an offset into the original
# and the context columns keep quoting the real text.
ISO_DATE_RE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")

# "7. ITEMS NOT COVERED BY THIS REVIEW" is a heading, not the number seven. Read as a
# number it matched a genuine "7 per cent" in the output and printed a fabricated clash
# in the one table this skill treats as a finding on its own; numbered sources also put
# a row in the evidence table for every list item they contain. A marker is masked only
# where a digit run at the start of a line is closed by a dot or a bracket AND followed
# by a space, so "12.4 million in revenue" at the start of a line is untouched. The mask
# applies to the output too, where the same markers would otherwise arrive as phantom
# numbers. Consequence, stated in the report: an output that cites "item 3" finds no
# marker to match and shows as untraceable, or lands in the mismatch table where the
# same digit sits in the material as a percentage.
# The bracketed form stops at two digits on purpose. "(842) reflects the impairment" at
# the start of a line is an accounting negative, not item 842, and masking it deleted a
# figure the material does contain - a fabricated untraceable row, which is the
# expensive direction. "(1)" through "(99)" covers every real sub-clause marker.
# Two-level numbering - "2.1 Definitions", "4.2 Scope" - is left alone: no rule
# separates it from "12.4 million booked" at the start of a line, and losing a real
# figure costs more than the extra row. Stated in NOT_CHECKED.
LIST_MARKER_RE = re.compile(
    r"(?m)^[ \t]*(?:[-*•>]\s*|\#{1,6}\s*)?"
    r"(?:\d{1,3}(?:\.\d{1,3}){0,3}[.)]"      # 7.  7)  4.2.1)
    r"|\(\d{1,2}\)"                          # (1) (12) - never (842)
    r"|\d{1,3}(?:\.\d{1,3}){2,3})(?=[ \t])")

# A year repeated through a document is a date, not a quantity, and it was printing a
# row per occurrence - seven rows for "2026" on one 300-word output, burying the figures
# that mattered. It still traces, and still shows its context; only the number of
# duplicate rows is capped.
YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")
YEAR_ROWS = 2

# Straight AND typographic quotation marks. ChatGPT, Claude and Gemini all emit
# U+201C/U+201D; a straight-quote-only pattern silently finds nothing in any real
# pasted output. re.S plus a non-greedy body so a quotation that wraps across a
# line is still matched, without swallowing the text between two quotations.
# U+2019 is BOTH the closing single quote and the ordinary apostrophe those same
# assistants emit. Letting it close a double-quoted span drops "It's the strongest
# signal" entirely - and the report then prints a clean bill on a fabricated
# quotation - or truncates the span at the apostrophe. So it closes only a span
# that opened with U+2018, and only when no letter follows. Group 1 is the
# double-quoted body, group 2 the single-quoted one.
QUOTE_RE = re.compile(
    r'["“«]([^"”»]{12,400}?)["”»]'
    r"|‘([^‘’]{12,400}?)’(?![A-Za-z])", re.S)

PROHIBITION_RE = re.compile(r"\b(do not|don't|never|avoid|must not|no need to)\b", re.I)
EMPHASIS_RE = re.compile(r"\b(CRITICAL|IMPORTANT|YOU MUST|ALWAYS|NEVER)\b")

EXPANSIVE = ["comprehensive", "thorough", "exhaustive", "detailed", "in depth",
             "in-depth", "complete", "everything", "full analysis"]
COMPRESSIVE = ["brief", "concise", "short", "succinct", "one page", "one-page",
               "one paragraph", "a few sentences", "tl;dr", "no more than"]

MULTIPLIER = {"k": 1_000, "thousand": 1_000, "m": 1_000_000, "mm": 1_000_000,
              "million": 1_000_000, "bn": 1_000_000_000, "b": 1_000_000_000,
              "billion": 1_000_000_000}

# A digit can sit in several places in the material under several different labels.
# Every place gets its own row, because the output may be using any of them; the cap
# only stops a digit repeated through a long source from burying the rest of the table.
MATERIAL_ROWS_PER_NUMBER = 8

LABEL_CAVEAT = (
    "This check tests whether the DIGITS appear somewhere in the material. It does not test\n"
    "whether they were used for the thing the output claims. A number reported as traced may\n"
    "still be the wrong number lifted from a different field. Confirm the label, not the digit."
)

# What the reader has to do by hand, said in the report itself rather than left to be
# discovered. A limit nobody states is read as a capability.
NOT_CHECKED = (
    "Not read here at all: numbers written as words - \"within six weeks\", \"a third of\n"
    "respondents\", \"doubled\". Read the output once for those and check them against the\n"
    "material yourself. A numbered heading or list marker (\"7. Items not covered\", \"4.2.1\n"
    "Scope\") is read as a label and not as a quantity, so an output citing \"item 3\" appears\n"
    "below as untraceable - or in the mismatch table, if that digit also sits in the\n"
    "material as a percentage. Two-level numbering (\"2.1 Definitions\") is still read as a\n"
    "quantity. A currency is compared only where BOTH sides state one: material that names\n"
    "its currency once in a column header cannot be compared figure by figure."
)


def die(msg: str, code: int = 2) -> None:
    print(f"trace_check: {msg}", file=sys.stderr)
    raise SystemExit(code)


def read(path_str: str, label: str) -> str:
    p = Path(path_str).expanduser()
    if not p.is_file():
        die(f"{label} file not found: {p}. Save the {label} text to that path - plain .txt, "
            f"pasted verbatim - and run the same command again.")
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        die(f"could not read {label} file {p}: {exc}. Copy the {label} text into a new "
            f".txt file in a folder you can write to, and point --{label} at that instead.")
    if not text.strip():
        die(f"{label} file is empty: {p}. Paste the verbatim text, not a description of it.")
    return text


def norm_number(raw: str, trailing: str) -> str:
    """Canonical MAGNITUDE for one numeric literal, expanding a unit suffix.

    The magnitude only. Sign, currency and percent travel beside it, so a figure can
    match the material on its digits and still be reported as a different number.
    """
    val = float(raw.replace(",", ""))
    if not math.isfinite(val):
        # 1e999 and a 400-digit run both float to inf, and int(inf) raises. That would
        # abort the whole run and leave no report at all over one absurd literal, so the
        # literal becomes its own key: no arithmetic on it could be right anyway.
        return raw.replace(",", "")
    suffix = trailing.strip().lower().split()[0].strip(".,;:)") if trailing.strip() else ""
    if suffix in MULTIPLIER:
        val *= MULTIPLIER[suffix]
    if val == int(val):
        return str(int(val))
    # Six places absorb the float noise in 12.4 * 1_000_000, which is how "12.4 million"
    # reaches the 12,400,000 in the source. Below that they erase the number instead:
    # 1e-5 would round to 0 and match every zero in the material, so it keeps its own form.
    rounded = f"{val:.6f}".rstrip("0").rstrip(".")
    return rounded if float(rounded) else f"{val:.12g}"


def core_key(sign: str, is_percent: bool, magnitude: str) -> str:
    """Sign, magnitude and percent in one key. -5, 5 and 5% are three different numbers."""
    return f"{sign}{magnitude}{'%' if is_percent else ''}"


def currency_agrees(a: str, b: str) -> bool:
    """Whether two currencies can be the same figure.

    Equal is agreement, and so is silence on either side. Business material states its
    currency once in a column header or a "all figures in EUR thousands" note and then
    writes bare numbers; calling every one of those a currency clash would fill the
    mismatch table with rows that are not errors, and a table people learn to ignore
    protects nobody. A clash needs both sides to name a currency and to name different
    ones - EUR against USD - which is the case this table exists for.
    """
    return not a or not b or a == b


def currency_of(m: re.Match, tail: str) -> tuple[str, str]:
    """The currency this literal carries: a symbol, an ISO code, or the unit word.

    Returns (normalised, as the document writes it). Normalised so that a source written
    in € and an output written in EUR are the same currency and an output in USD against
    a source in EUR is not; as-written so the report names the token the reader can
    search their own document for, rather than a symbol that never appears in it.
    """
    if m.group("symbol"):
        return m.group("symbol"), m.group("symbol")
    code = (m.group("code") or "").strip()
    if code:
        return CURRENCY_CODES[code], code
    after = CURRENCY_TAIL_RE.match(tail)
    if after and after.group("sym"):
        return after.group("sym"), after.group("sym")
    if after and after.group("code"):
        return CURRENCY_CODES[after.group("code")], after.group("code")
    if after and after.group("word"):
        word = after.group("word")
        return CURRENCY_WORDS[word.lower()], word
    return "", ""


def occurrences(text: str) -> list[dict]:
    """Every numeric literal in the text, in reading order, with its canonical keys.

    One entry per OCCURRENCE, not per value. A digit used twice under two different
    labels has to produce two rows, or the reuse the Traced table exists to expose is
    deduplicated away before anyone reads it. Both keys belong to the one occurrence,
    so "12.4 million" against a source that writes 12,400,000 is a single traced
    number and not a traced row plus an untraceable row for the same figure.

    Each occurrence carries its magnitudes separately from its core keys: the magnitudes
    find the digits in the material, the core key decides whether what was found is the
    same NUMBER, and the currency is compared beside it - see currency_agrees.
    """
    masked = ISO_DATE_RE.sub(lambda m: "d" * len(m.group(0)), text)
    masked = LIST_MARKER_RE.sub(lambda m: "#" * len(m.group(0)), masked)
    found: list[dict] = []
    for m in NUM_RE.finditer(masked):
        raw = m.group("magnitude") + (m.group("exponent") or "")
        tail = masked[m.end():m.end() + TAIL_WIDTH]
        written_signs = (m.group("sign") or "") + (m.group("sign2") or "")
        sign = "-" if (m.group("paren")
                       or any(c in MINUS_SIGNS for c in written_signs)) else ""
        currency, currency_text = currency_of(m, tail)
        is_percent = bool(m.group("percent")) or bool(PERCENT_TAIL_RE.match(tail))
        magnitudes = list(dict.fromkeys([norm_number(raw, tail), norm_number(raw, "")]))
        found.append({
            "as_written": m.group(0),
            "start": m.start(),
            "end": m.end(),
            "sign": sign,
            "currency": currency,
            "currency_text": currency_text,
            "is_percent": is_percent,
            "magnitudes": magnitudes,
            "core_keys": [core_key(sign, is_percent, mag) for mag in magnitudes],
        })
    return found


def differences(out_occ: dict, material_occ: dict) -> str:
    """Which parts of the value differ, in words, for a magnitude that did match."""
    bits = []
    if out_occ["sign"] != material_occ["sign"]:
        bits.append(f"sign: {out_occ['sign'] or '+'} in the output, "
                    f"{material_occ['sign'] or '+'} in the material")
    if (out_occ["currency"] and material_occ["currency"]
            and out_occ["currency"] != material_occ["currency"]):
        bits.append(f"currency: {out_occ['currency_text']} in the output, "
                    f"{material_occ['currency_text']} in the material")
    if out_occ["is_percent"] != material_occ["is_percent"]:
        bits.append("percent: a percentage in the output, a plain number in the material"
                    if out_occ["is_percent"] else
                    "percent: a plain number in the output, a percentage in the material")
    return "; ".join(bits)


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower())


def flat(text: str) -> str:
    """Whitespace-normalised, so a span that wrapped across a line still matches."""
    return " ".join(text.split())


def phrases_in(text: str, terms: list[str]) -> list[str]:
    """Whole-phrase matches only, never a naked substring.

    "complete" must not fire on "completed" and "short" must not fire on "shortfall":
    briefing, debrief, completion and short-term are ordinary vocabulary here, and a
    substring match turns them into a length contradiction that is not in the prompt.
    """
    low = text.lower()
    return sorted({t for t in terms
                   if re.search(rf"(?<![a-z]){re.escape(t)}(?![a-z])", low)})


def cell(text: str, width: int = 90) -> str:
    """Make a string safe to drop into a markdown table cell.

    An unescaped pipe or newline in a quoted span silently breaks every row after
    it in the report the model reads. Escape first, then truncate.
    """
    s = " ".join(str(text).split()).replace("|", "\\|")
    return s if len(s) <= width else s[: width - 1] + "…"


def snippet_at(text: str, start: int, end: int, width: int = 70) -> str:
    """Context around one occurrence, addressed by position and not by text.find().

    The first occurrence of a digit is not necessarily the one in play; locating it by
    search is what let a correctly used number be shown beside the wrong label.
    """
    a, b = max(0, start - width // 2), min(len(text), end + width // 2)
    return " ".join(text[a:b].split())


def rows_cap(occ: dict) -> int:
    """How many material rows one output number may print.

    A bare year is the exception: it is a date, it recurs on every page, and one row per
    occurrence buries the figures the table exists to show. It still traces and still
    shows its context; the rest are counted rather than listed.
    """
    if (not occ["sign"] and not occ["currency"] and not occ["is_percent"]
            and YEAR_RE.match(occ["as_written"].replace(",", ""))):
        return YEAR_ROWS
    return MATERIAL_ROWS_PER_NUMBER


def analyse(prompt: str, output: str, source: str | None) -> dict:
    material = ([("prompt", prompt, o) for o in occurrences(prompt)]
                + [("source", source or "", o) for o in occurrences(source or "")])
    core_index: dict[str, list[int]] = {}
    magnitude_index: dict[str, list[int]] = {}
    for i, (_, _, occ) in enumerate(material):
        for key in occ["core_keys"]:
            core_index.setdefault(key, []).append(i)
        for mag in occ["magnitudes"]:
            magnitude_index.setdefault(mag, []).append(i)

    out_occ = occurrences(output)
    untraceable, traced, mismatched = [], [], []
    for o in out_occ:
        # Sets, not lists with an `in` test: a spreadsheet export repeats one digit
        # hundreds of times, and a linear membership scan per candidate turns the two
        # index lookups quadratic - 92 seconds on a 60k-character source, against 0.6.
        # Reading order is restored by sorted() below, so nothing about the report moves.
        same_value: set[int] = set()
        for key in o["core_keys"]:
            same_value.update(core_index.get(key, ()))
        # A currency clash on an otherwise identical value is not support for the figure:
        # it drops out of hits and falls through to the mismatch bucket below.
        hits = {i for i in same_value
                if currency_agrees(o["currency"], material[i][2]["currency"])}
        # Same digits, different number: the magnitude is in the material but the sign,
        # the currency or the percent is not. A magnitude match across one of those is
        # not support for the figure and not agreement with it - it is the mismatch, and
        # it gets its own bucket so the Untraceable count cannot report it as nothing.
        near: set[int] = set()
        for mag in o["magnitudes"]:
            near.update(magnitude_index.get(mag, ()))
        near -= hits
        row = {"canonical": o["core_keys"][0], "as_written": o["as_written"],
               "output_context": snippet_at(output, o["start"], o["end"]),
               "position": o["start"]}
        if not hits and not near:
            untraceable.append({**row, "context": row["output_context"]})
            continue
        cap = rows_cap(o)
        for i in sorted(hits)[:cap]:
            where, text, occ = material[i]
            traced.append({**row, "where_found": where,
                           "material_context": snippet_at(text, occ["start"], occ["end"])})
        extra = len(hits) - cap
        if extra > 0:
            traced.append({**row, "where_found": "material",
                           "material_context": f"and {extra} further occurrence"
                                               f"{'s' if extra > 1 else ''} of this digit, "
                                               "not listed"})
        for i in sorted(near)[:cap]:
            where, text, occ = material[i]
            mismatched.append({**row, "where_found": where,
                               "what_differs": differences(o, occ),
                               "material_context": snippet_at(text, occ["start"], occ["end"])})
        extra = len(near) - cap
        if extra > 0:
            mismatched.append({**row, "where_found": "material",
                               "what_differs": "sign, currency or percent",
                               "material_context": f"and {extra} further occurrence"
                                                   f"{'s' if extra > 1 else ''} of this "
                                                   "digit, not listed"})
    untraceable.sort(key=lambda d: d["position"])
    traced.sort(key=lambda d: d["position"])
    mismatched.sort(key=lambda d: d["position"])

    quotes = []
    hay = flat(squash(source)) if source is not None else None
    seen = set()
    for m in QUOTE_RE.finditer(output):
        body = m.group(1) if m.group(1) is not None else m.group(2)
        span = flat(body)
        if len(span.split()) < 4 or "\n\n" in body or span in seen:
            continue
        seen.add(span)
        if hay is None:
            status = "NO SOURCE SUPPLIED - cannot be checked"
        elif flat(squash(span)) in hay:
            status = "found in source"
        else:
            status = "NOT IN SOURCE"
        quotes.append({"span": span, "status": status})

    expansive = phrases_in(prompt, EXPANSIVE)
    compressive = phrases_in(prompt, COMPRESSIVE)
    prohibitions = [m.group(0) for m in PROHIBITION_RE.finditer(prompt)]
    emphasis = [m.group(0) for m in EMPHASIS_RE.finditer(prompt)]

    source_in_prompt = None
    if source:
        head = flat(squash(source))[:120]
        flat_prompt = flat(squash(prompt))
        if head and head in flat_prompt:
            idx = flat_prompt.find(head)
            source_in_prompt = "before the ask" if idx < len(flat_prompt) / 2 else "after the ask"

    return {
        "prompt_words": len(prompt.split()),
        "output_words": len(output.split()),
        "source_supplied": source is not None,
        "source_words": len(source.split()) if source else 0,
        "untraceable_numbers": untraceable,
        "mismatched_numbers": mismatched,
        "traced_numbers": traced,
        "output_number_count": len(out_occ),
        "quotations": quotes,
        "unsupported_quotations": sum(1 for q in quotes if q["status"] == "NOT IN SOURCE"),
        "expansive_terms": expansive,
        "compressive_terms": compressive,
        "length_contradiction": bool(expansive and compressive),
        "prohibitions": prohibitions,
        "emphasis_tokens": emphasis,
        "source_position": source_in_prompt,
    }


def render(r: dict) -> str:
    L = ["# Trace check", "",
         "Mechanical evidence only. It reports what cannot be traced, not what is false.",
         "A number absent from the supplied material may still be correct; it is unverified here.",
         "", "## Counts", "",
         "| Measure | Value |", "|---|---|",
         f"| Prompt length | {r['prompt_words']} words |",
         f"| Output length | {r['output_words']} words |",
         f"| Source supplied | {'yes, ' + str(r['source_words']) + ' words' if r['source_supplied'] else 'NO'} |",
         f"| Numbers in output | {r['output_number_count']} |",
         f"| Untraceable numbers | {len(r['untraceable_numbers'])} |",
         f"| Same digits, different number | {len(r['mismatched_numbers'])} |",
         f"| Unsupported quotations | {r['unsupported_quotations']} |",
         f"| Prohibitions in prompt | {len(r['prohibitions'])} |",
         f"| Length contradiction | {'YES' if r['length_contradiction'] else 'no'} |", ""]

    L += ["## Untraceable numbers", "", LABEL_CAVEAT, "", NOT_CHECKED, ""]
    if not r["source_supplied"]:
        L += ["No source material was supplied to this check, so a number can be traced only",
              "to the prompt itself. Anything the model was given separately - an upload, a",
              "retrieved page, a paste that was not included here - cannot be checked at all,",
              "and a figure that traces to the prompt is only as good as the prompt. If the",
              "model was never given the material either, this is a CONTEXT failure and not a",
              "prompt failure, and that is itself the finding.", ""]
    if r["untraceable_numbers"]:
        L += ["| As written | Where it appears in the output |", "|---|---|"]
        L += [f"| {cell(u['as_written'], 24)} | {cell(u['context'])} |"
              for u in r["untraceable_numbers"]]
    else:
        L.append("None. Every number in the output appears in the prompt or the source.")
    L.append("")

    L += ["## Same digits, different number - sign, currency, percent", ""]
    if r["mismatched_numbers"]:
        L += ["Every magnitude below IS in the material - under a different sign, under a",
              "different currency, or as a plain number against a percentage. That is not",
              "support for the figure and not agreement with it: it is the mismatch, and it",
              "is usually the error you came here to find. A loss reported as a gain and euros",
              "reported as dollars both land in this table. Currency is read from a symbol, an",
              "ISO code (EUR, USD) or the word, before or after the figure, and is compared",
              "only where both texts state one. A figure in parentheses is read as an",
              "accounting negative, so (1,234) is -1234, and a typographic minus or en dash",
              "counts as a minus. A figure that ALSO has a row under Traced numbers matched",
              "exactly somewhere else in the material: read both rows and decide which",
              "occurrence the output is using before calling it an error.", "",
              "| As written | What differs | How the OUTPUT uses it | Where it sits in the MATERIAL |",
              "|---|---|---|---|"]
        L += [f"| {cell(m['as_written'], 24)} | {cell(m['what_differs'], 70)} | "
              f"{cell(m['output_context'])} | {cell(m['material_context'])} "
              f"({m['where_found']}) |"
              for m in r["mismatched_numbers"]]
    else:
        L.append("None. Every number found in the material matched on sign, currency and "
                 "percent as well as on digits.")
    L.append("")

    L += ["## Traced numbers - check the label, not the digit", ""]
    if r["traced_numbers"]:
        L += ["The digits below were found. Read each pair across: if the output calls it one",
              "thing and the material calls it another, the number is fabricated even though",
              "this check traced it. That is the failure this table exists to expose.",
              "Where a digit appears more than once in the material, every occurrence is",
              "listed as its own row - the output may be using any of them, so read them all",
              "before concluding the label matches.", "",
              "| As written | How the OUTPUT uses it | Where it sits in the MATERIAL |",
              "|---|---|---|"]
        L += [f"| {cell(t['as_written'], 24)} | {cell(t['output_context'])} | "
              f"{cell(t['material_context'])} ({t['where_found']}) |"
              for t in r["traced_numbers"]]
    else:
        L.append("No number in the output was found in the prompt or the source.")
    L.append("")

    L += ["## Quoted spans", ""]
    if r["quotations"]:
        L += ["| Status | Span |", "|---|---|"]
        L += [f"| {q['status']} | {cell(q['span'], 160)} |" for q in r["quotations"]]
    else:
        L.append("No quoted spans of four or more words in the output. If the output visibly "
                 "contains one, the paste lost its quotation marks - re-paste it.")
    L.append("")

    L += ["## Prompt structure", "",
          f"- Expansive terms: {', '.join(r['expansive_terms']) or 'none'}",
          f"- Compressive terms: {', '.join(r['compressive_terms']) or 'none'}",
          f"- Length contradiction: {'YES - the prompt asks for both at once' if r['length_contradiction'] else 'no'}",
          f"- Prohibitions: {', '.join(r['prohibitions']) or 'none'}",
          f"- Emphasis tokens: {', '.join(r['emphasis_tokens']) or 'none'}",
          f"- Source position inside the prompt: {r['source_position'] or 'not embedded in the prompt text'}",
          ""]
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- verify

FAB_OUTPUT = (
    "Q2 saw churn of 52 accounts and margin of 37 percent, with 11,900,000 in ARR.\n"
    "The review states “retention is the strongest signal we have seen” this year.\n"
)
WRAPPED_OUTPUT = (  # a span that IS in the source, re-wrapped across a line break
    "The review records that “the renewals team closed 37 of the\n"
    "52 contracts that were up for renewal”.\n"
)
PIPE_OUTPUT = (
    "The board | committee saw 99.9 percent uptime and 86 heads.\n"
)
APOSTROPHE_OUTPUT = (  # a fabricated quotation that opens on a contraction
    "The report concludes, “It’s the strongest retention signal we have seen all year.”\n"
)
MIDSPAN_OUTPUT = (  # apostrophe mid-span, behind a prefix drawn from the source
    "The review states “the renewals team didn’t hit its stretch target of 90 percent”.\n"
)
MILLIONS_OUTPUT = (  # the source writes the figure out in full
    "Revenue reached 12.4 million dollars this quarter.\n"
)
REUSED_OUTPUT = (  # one digit, two labels, only one of them supported
    "Gross margin was 61 percent and net promoter score was 61.\n"
)
DATED_OUTPUT = (
    "The audit on 2026-08-25 covered the GPT-5 rollout and the COVID-19 backlog.\n"
)
LOOSE_PROMPT = (  # ordinary vocabulary, no length contradiction anywhere in it
    "Use the attached briefing pack. Summarise the Q2 review, note the shortfall in "
    "headcount and the completed migration, and give a complete picture.\n"
)
DUAL_LABEL_SOURCE = (  # the same digit under two labels
    "Gross margin was 61 percent for the quarter.\n"
    "Net promoter score was 61 at the end of the period.\n"
)
SIGNED_OUTPUT = (  # the five formats a digit-run pattern loses or mangles
    "Operating margin moved -5 points, the write-down was -$4.2 million, closing\n"
    "cash was (1,234), the effect held at p=.05 and the impurity limit is 1e-5 g.\n"
)
SIGNED_SOURCE = (
    "Operating margin moved -5 points in the quarter.\n"
    "The write-down was -$4.2 million against plan.\n"
    "Closing cash was (1,234) after the buyback.\n"
    "The effect held at p=.05 across both arms.\n"
    "The impurity limit is 1e-5 g per litre.\n"
)
FLIPPED_OUTPUT = "Margin moved -5 points and the write-down was -$4.2 million.\n"
FLIPPED_SOURCE = (  # the same magnitudes, the opposite sign and another currency
    "Operating margin moved 5 points in the quarter.\n"
    "The write-down was €4.2 million against plan.\n"
)
SCI_OUTPUT = "The impurity limit is 1e-5 g per litre.\n"
SCI_SOURCE = "The impurity limit is 1 g per litre.\n"
UNICODE_MINUS_OUTPUT = (  # the minus a spreadsheet, a PDF or an assistant actually emits
    "Operating margin moved −5 points and closing cash fell –1,234 on the quarter.\n")
UNICODE_MINUS_SOURCE = (
    "Operating margin moved 5 points in the quarter.\n"
    "Closing cash rose 1,234 after the buyback.\n")
RANGE_OUTPUT = "Renewals ran at 5–10% across the 12-15 accounts in scope.\n"
HUGE_OUTPUT = "The solver reported a likelihood of 1e999 before it overflowed.\n"
# The notation finance and procurement actually write: an ISO code, not a symbol.
CODE_OUTPUT = "The supplier reported a net loss of USD 1,400,000 for the year.\n"
CODE_SOURCE = "The company reported a net loss of EUR 1,400,000 for the year.\n"
CODE_SUFFIX_OUTPUT = "The provision stands at 250,000 USD.\n"
CODE_SUFFIX_SOURCE = "The provision stands at 250,000 EUR.\n"
WORD_CURRENCY_OUTPUT = "The write-down was 1.4 million dollars.\n"
WORD_CURRENCY_SOURCE = "The write-down was 1.4 million euros.\n"
SYMBOL_OUTPUT = "The write-down was EUR 4.2 million against plan.\n"
SYMBOL_SOURCE = "The write-down was €4.2 million against plan.\n"
SILENT_SOURCE = (  # the currency is stated once in a header, then never again
    "All figures in USD thousands.\n"
    "Revenue 1,400 for the year.\n")
SILENT_OUTPUT = "Revenue was USD 1,400 for the year.\n"
MASS_OUTPUT = "The shipment weighed 4.2 pounds.\n"
MASS_SOURCE = "The write-down was $4.2 million against plan.\n"
# A numbered heading in a contract, an SOP or a review, against a genuine percentage.
NUMBERED_SOURCE = (
    "1. FINANCIAL POSITION\n"
    "Revenue was 12.4 million in the year.\n"
    "4.2.1 Scope of works\n"
    "7. ITEMS NOT COVERED BY THIS REVIEW\n"
    "Sub-tier mapping was out of scope.\n")
NUMBERED_OUTPUT = ("The supplier flagged a price increase of 7 per cent and booked\n"
                   "12.4 million in revenue, with a tolerance of 4.2 millimetres.\n")
# A bracketed value at the start of a line, against a bracketed list marker two lines up.
PAREN_SOURCE = ("SITE REVIEW\n(3) FINDINGS\nVariance to budget\n"
                "(842) reflects the impairment charge.\n")
PAREN_OUTPUT = "The variance was (842) against budget.\n"
# The continental form: the symbol follows the figure.
TRAIL_SYMBOL_SOURCE = "Der Verlust betrug 1,400 € im Jahr.\n"
TRAIL_SYMBOL_OUTPUT = "The loss was USD 1,400 for the year.\n"
YEAR_SOURCE = ("2026 review.\nIn 2026 the plant ran at capacity.\n"
               "By 2026 the backlog cleared.\n2026 targets were met.\n2026 close.\n")
YEAR_OUTPUT = "The 2026 contract was signed.\n"


def run_verify() -> int:
    """Assert the code against the bundled fixture and against the regressions below.

    WARNING TO ANYONE SWAPPING THE FIXTURE: the assertions built on assets/example-case
    are hard-wired to that fixture's literals - 18.4, 2.3, 41, 12,400,000, 86, 61, the
    "renewal" and "Q1" labels, the two prohibitions and the comprehensive/brief clash.
    Replacing assets/example-case therefore fails roughly half of them, and the failure
    is in the fixture, not the code. Editing the fixture means editing these literals and
    the worked example in SKILL.md to match. The self-contained checks further down do
    not touch the fixture and should keep passing either way.
    """
    for name in ("prompt.txt", "output.txt", "source.txt"):
        if not (EXAMPLE_DIR / name).is_file():
            die(f"bundled example file missing: {EXAMPLE_DIR / name}. --verify asserts "
                "against the three files in assets/example-case; restore that folder from "
                "the skill package, or skip --verify and run the check on your own files.")
    prompt = (EXAMPLE_DIR / "prompt.txt").read_text(encoding="utf-8")
    source = (EXAMPLE_DIR / "source.txt").read_text(encoding="utf-8")
    r = analyse(prompt, (EXAMPLE_DIR / "output.txt").read_text(encoding="utf-8"), source)
    got = {u["as_written"] for u in r["untraceable_numbers"]}
    body = render(r)

    # The red team's demonstrated false negative: every figure lifted from an
    # unrelated field of the source, plus an invented curly-quoted span.
    fab = analyse(prompt, FAB_OUTPUT, source)
    fab_body = render(fab)
    fab_traced = {t["as_written"]: t["material_context"] for t in fab["traced_numbers"]}
    fab_mismatched = {m["as_written"]: m["material_context"]
                      for m in fab["mismatched_numbers"]}
    fab_shown = {**fab_traced, **fab_mismatched}

    wrapped = analyse(prompt, WRAPPED_OUTPUT, source)
    piped = analyse(prompt, PIPE_OUTPUT, source)
    pipe_rows = [ln for ln in render(piped).splitlines()
                 if ln.startswith("| 99.9 ") or ln.startswith("| 99.9…")]

    # Regressions that do not depend on the bundled fixture's literals.
    apos = analyse(prompt, APOSTROPHE_OUTPUT, source)
    midspan = analyse(prompt, MIDSPAN_OUTPUT, source)
    millions = analyse(prompt, MILLIONS_OUTPUT, source)
    reused = analyse(prompt, REUSED_OUTPUT, source)
    dated = analyse(prompt, DATED_OUTPUT, source)
    loose = analyse(LOOSE_PROMPT, FAB_OUTPUT, source)
    dual = analyse("", "NPS came in at 61.", DUAL_LABEL_SOURCE)
    traced_pairs = {(t["as_written"], t["where_found"]) for t in r["traced_numbers"]}
    # Every row about one output number, whichever bucket it landed in.
    reused_rows = reused["traced_numbers"] + reused["mismatched_numbers"]
    dual_rows = dual["traced_numbers"] + dual["mismatched_numbers"]

    # Sign, currency, leading decimal and scientific notation: four parts of a value
    # the digit-run pattern could not see, and -5 reading as 5 is a loss reading as a gain.
    signed_occ = occurrences(SIGNED_OUTPUT)
    signed = analyse("", SIGNED_OUTPUT, SIGNED_SOURCE)
    flipped = analyse("", FLIPPED_OUTPUT, FLIPPED_SOURCE)
    flipped_rows = [ln for ln in render(flipped).splitlines()
                    if ln.startswith("| -5 ") or ln.startswith("| -$4.2 ")]
    sci = analyse("", SCI_OUTPUT, SCI_SOURCE)
    uni = analyse("", UNICODE_MINUS_OUTPUT, UNICODE_MINUS_SOURCE)
    ranged = occurrences(RANGE_OUTPUT)

    # A currency written as an ISO code or as the unit word, which is how the material
    # this skill is used on is actually written.
    coded = analyse("", CODE_OUTPUT, CODE_SOURCE)
    coded_suffix = analyse("", CODE_SUFFIX_OUTPUT, CODE_SUFFIX_SOURCE)
    worded = analyse("", WORD_CURRENCY_OUTPUT, WORD_CURRENCY_SOURCE)
    symbolic = analyse("", SYMBOL_OUTPUT, SYMBOL_SOURCE)
    silent = analyse("", SILENT_OUTPUT, SILENT_SOURCE)
    mass = analyse("", MASS_OUTPUT, MASS_SOURCE)
    numbered = analyse("", NUMBERED_OUTPUT, NUMBERED_SOURCE)
    yearly = analyse("", YEAR_OUTPUT, YEAR_SOURCE)
    paren = analyse("", PAREN_OUTPUT, PAREN_SOURCE)
    trailing = analyse("", TRAIL_SYMBOL_OUTPUT, TRAIL_SYMBOL_SOURCE)
    paren_values = [o["sign"] + o["magnitudes"][0] for o in occurrences(PAREN_SOURCE)]
    year_rows = yearly["traced_numbers"]

    checks = [
        ("untraceable numbers are exactly 18.4, 2.3 and 41",
         got == {"18.4", "2.3", "41"}, sorted(got)),
        # Positively present in the Traced table, not merely absent from Untraceable:
        # "not in got" passes for any figure the output never mentions at all.
        ("12,400,000 is traced to the source",
         ("12,400,000", "source") in traced_pairs, sorted(traced_pairs)),
        ("86 is traced to the source", ("86", "source") in traced_pairs, sorted(traced_pairs)),
        ("61 is traced to the source", ("61", "source") in traced_pairs, sorted(traced_pairs)),
        ("exactly one unsupported quotation",
         r["unsupported_quotations"] == 1, r["unsupported_quotations"]),
        ("the length contradiction is detected",
         r["length_contradiction"] is True, r["length_contradiction"]),
        ("both prohibitions are counted", len(r["prohibitions"]) == 2, r["prohibitions"]),
        # Quotation marks that real assistants actually emit.
        ("a curly-quoted fabricated span is caught, not skipped",
         [q["status"] for q in fab["quotations"]] == ["NOT IN SOURCE"],
         fab["quotations"]),
        ("a real quotation wrapped across two lines is still matched and traced",
         [q["status"] for q in wrapped["quotations"]] == ["found in source"],
         wrapped["quotations"]),
        # The false-negative the report must not hide.
        ("fabricated numbers lifted from other fields still report as traced",
         set(fab_traced) == {"52", "11,900,000"}, sorted(fab_traced)),
        ("...except a count reported as a percentage, which is flagged rather than traced",
         set(fab_mismatched) == {"37"}
         and "percent" in fab["mismatched_numbers"][0]["what_differs"],
         (sorted(fab_mismatched), [m["what_differs"] for m in fab["mismatched_numbers"]])),
        ("...and each one is shown beside the material label that contradicts it",
         "renewal" in fab_shown.get("52", "") and "renewal" in fab_shown.get("37", "")
         and "Q1" in fab_shown.get("11,900,000", ""), fab_shown),
        ("the label caveat is printed under Untraceable numbers",
         "Confirm the label, not the digit." in fab_body
         and fab_body.index("## Untraceable numbers") < fab_body.index("Confirm the label"),
         "caveat missing or misplaced"),
        # An apostrophe is not a closing quote: both of these used to vanish or truncate.
        ("a fabricated quotation opening on a contraction is caught, not dropped",
         [q["status"] for q in apos["quotations"]] == ["NOT IN SOURCE"]
         and apos["quotations"][0]["span"].startswith("It’s the strongest"),
         apos["quotations"]),
        ("an apostrophe mid-span does not truncate the quotation at it",
         [q["status"] for q in midspan["quotations"]] == ["NOT IN SOURCE"]
         and midspan["quotations"][0]["span"].endswith("90 percent"),
         midspan["quotations"]),
        # One occurrence, one verdict; and every occurrence gets a row.
        ("a figure written 12.4 million against a source writing it in full is traced once",
         millions["output_number_count"] == 1 and not millions["untraceable_numbers"]
         and [t["as_written"] for t in millions["traced_numbers"]] == ["12.4"],
         (millions["output_number_count"], millions["untraceable_numbers"],
          millions["traced_numbers"])),
        ("a digit used twice in the output gets a row each, not one deduplicated row",
         len([t for t in reused_rows if t["as_written"] == "61"]) == 2
         and len({t["position"] for t in reused_rows}) == 2,
         reused_rows),
        ("both material occurrences of a repeated digit are listed, not just the first",
         len(dual_rows) == 2
         and any("promoter" in t["material_context"] for t in dual_rows),
         [t["material_context"] for t in dual_rows]),
        # A value is (sign, magnitude, currency, percent). The digit run alone read -5 as
        # 5, dropped .05 entirely, and read 1e-5 as 1 - wrong by five orders of magnitude.
        ("a sign, accounting parentheses, a currency symbol, .05 and 1e-5 are all seen",
         [s["as_written"] for s in signed_occ] == ["-5", "-$4.2", "(1,234)", ".05", "1e-5"],
         [s["as_written"] for s in signed_occ]),
        ("...and each of them traces to the material that carries the same value",
         len(signed["traced_numbers"]) == 5 and not signed["untraceable_numbers"]
         and not signed["mismatched_numbers"],
         (signed["traced_numbers"], signed["untraceable_numbers"],
          signed["mismatched_numbers"])),
        ("a minus against a plus is a mismatch, never support",
         [m["as_written"] for m in flipped["mismatched_numbers"]] == ["-5", "-$4.2"]
         and not flipped["traced_numbers"] and not flipped["untraceable_numbers"],
         (flipped["mismatched_numbers"], flipped["traced_numbers"],
          flipped["untraceable_numbers"])),
        ("...and a differing currency is named beside the differing sign, in one row",
         "sign" in flipped["mismatched_numbers"][1]["what_differs"]
         and "€" in flipped["mismatched_numbers"][1]["what_differs"]
         and len(flipped_rows) == 2
         and all(ln.count("|") - ln.count("\\|") == 5 for ln in flipped_rows),
         (flipped_rows, [m["what_differs"] for m in flipped["mismatched_numbers"]])),
        ("1e-5 is not the number 1 and does not trace to it",
         [u["as_written"] for u in sci["untraceable_numbers"]] == ["1e-5"]
         and not sci["traced_numbers"] and not sci["mismatched_numbers"],
         (sci["untraceable_numbers"], sci["traced_numbers"], sci["mismatched_numbers"])),
        # A minus pasted from a spreadsheet or a PDF is U+2212 or an en dash, not a hyphen.
        # Read as unsigned it agrees with the opposite figure and reports a loss as a gain.
        ("a typographic minus and an en dash are minus signs, not gains",
         [m["as_written"] for m in uni["mismatched_numbers"]] == ["−5", "–1,234"]
         and not uni["traced_numbers"] and not uni["untraceable_numbers"],
         (uni["mismatched_numbers"], uni["traced_numbers"], uni["untraceable_numbers"])),
        ("...but a dash straight after a digit is still a range, not a sign",
         [o["as_written"] for o in ranged] == ["5", "10%", "12", "15"],
         [o["as_written"] for o in ranged]),
        # int(inf) raises, and an unhandled raise means no report at all.
        ("a literal that overflows to infinity does not abort the run",
         [o["as_written"] for o in occurrences(HUGE_OUTPUT)] == ["1e999"]
         and analyse("", HUGE_OUTPUT, "nothing here")["output_number_count"] == 1,
         [o["as_written"] for o in occurrences(HUGE_OUTPUT)]),
        ("an ISO date and a hyphenated identifier contribute no phantom numbers",
         dated["output_number_count"] == 0 and not dated["untraceable_numbers"],
         (dated["output_number_count"], dated["untraceable_numbers"])),
        # The flag is an assertion about the prompt, so it must not fire on a substring.
        ("briefing, shortfall and completed do not fabricate a length contradiction",
         loose["length_contradiction"] is False and loose["compressive_terms"] == []
         and loose["expansive_terms"] == ["complete"],
         (loose["expansive_terms"], loose["compressive_terms"])),
        # An ISO currency code is a currency. Symbols-only reading traced a euro loss
        # re-denominated in dollars as a clean match, which is the flip this table exists
        # for and the notation finance and procurement documents use.
        ("EUR re-denominated as USD is a mismatch, not a traced number",
         [m["as_written"] for m in coded["mismatched_numbers"]] == ["USD 1,400,000"]
         and not coded["traced_numbers"] and not coded["untraceable_numbers"]
         and "USD in the output" in coded["mismatched_numbers"][0]["what_differs"]
         and "EUR in the material" in coded["mismatched_numbers"][0]["what_differs"],
         (coded["mismatched_numbers"], coded["traced_numbers"])),
        ("...also when the code follows the figure",
         [m["as_written"] for m in coded_suffix["mismatched_numbers"]] == ["250,000"]
         and "USD" in coded_suffix["mismatched_numbers"][0]["what_differs"],
         coded_suffix["mismatched_numbers"]),
        ("...and when the unit is spelled out as a word",
         [m["as_written"] for m in worded["mismatched_numbers"]] == ["1.4"]
         and "dollars" in worded["mismatched_numbers"][0]["what_differs"]
         and "euros" in worded["mismatched_numbers"][0]["what_differs"],
         worded["mismatched_numbers"]),
        ("a symbol AFTER the figure is a currency - 1,400 € against USD 1,400 clashes",
         [m["as_written"] for m in trailing["mismatched_numbers"]] == ["USD 1,400"]
         and "€ in the material" in trailing["mismatched_numbers"][0]["what_differs"]
         and not trailing["traced_numbers"],
         (trailing["mismatched_numbers"], trailing["traced_numbers"])),
        ("EUR and € are the same currency, so a code against a symbol traces",
         len(symbolic["traced_numbers"]) == 1 and not symbolic["mismatched_numbers"]
         and not symbolic["untraceable_numbers"],
         (symbolic["traced_numbers"], symbolic["mismatched_numbers"])),
        # The over-correction this must not become: material states its currency once in
        # a column header and writes bare numbers below it. Flagging every one of those
        # is a table people stop reading.
        ("a currency in the output against a source that states none is not a clash",
         len(silent["traced_numbers"]) == 1 and not silent["mismatched_numbers"],
         (silent["traced_numbers"], silent["mismatched_numbers"])),
        ("a weight in pounds is not read as sterling",
         len(mass["traced_numbers"]) == 1 and not mass["mismatched_numbers"],
         (mass["traced_numbers"], mass["mismatched_numbers"])),
        # A numbered heading is a label. Read as a number it put a fabricated clash in
        # the mismatch table against a genuine percentage.
        ("a numbered heading is not support for a percentage of the same digit",
         [u["as_written"] for u in numbered["untraceable_numbers"]] == ["7", "4.2"]
         and not numbered["mismatched_numbers"],
         (numbered["untraceable_numbers"], numbered["mismatched_numbers"])),
        ("...and clause numbering 4.2.1 is not the figure 4.2",
         "4.2" in [u["as_written"] for u in numbered["untraceable_numbers"]] or
         not any(t["as_written"] == "4.2" for t in numbered["traced_numbers"]),
         (numbered["untraceable_numbers"], numbered["traced_numbers"])),
        ("...but a figure at the start of a line is still a figure",
         any(t["as_written"] == "12.4" for t in numbered["traced_numbers"]),
         numbered["traced_numbers"]),
        # "(3) FINDINGS" is a marker and carries no value; "(842) reflects..." is an
        # accounting negative and must survive, or a figure the material does contain
        # reports as untraceable.
        ("a bracketed value at the start of a line is a number, not a list marker",
         paren_values == ["-842"] and len(paren["traced_numbers"]) == 1
         and not paren["untraceable_numbers"] and not paren["mismatched_numbers"],
         (paren_values, paren["traced_numbers"], paren["untraceable_numbers"])),
        # A year recurs on every page; one row per occurrence buried the real figures.
        ("a year repeated through the material is capped, counted and still traced",
         len(year_rows) == 3  # two contexts, then the count of the rest
         and "further occurrence" in year_rows[-1]["material_context"],
         [t["material_context"] for t in year_rows]),
        # Table integrity.
        ("a pipe in the output does not break the report table",
         len(pipe_rows) == 1 and pipe_rows[0].count("|") - pipe_rows[0].count("\\|") == 3,
         pipe_rows),
        ("the worked-example report has no malformed table row",
         all(ln.count("|") - ln.count("\\|") == 3
             for ln in body.splitlines()
             if ln.startswith("| ") and "---" not in ln and ln.count("|") > 2
             and "| How the OUTPUT" not in ln and ln.count("|") - ln.count("\\|") != 4),
         "a row carries an unescaped pipe"),
    ]
    failed = [(n, a) for n, ok, a in checks if not ok]
    for name, ok, actual in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  (actual: {actual})"))
    if failed:
        print(f"trace_check --verify: {len(failed)} of {len(checks)} assertions failed. "
              "Either the code changed, or assets/example-case was swapped: the fixture "
              "checks are hard-wired to that example's literals, so a replaced fixture "
              "means updating them and the worked example in SKILL.md to match.",
              file=sys.stderr)
        return 1
    print(f"\nAll {len(checks)} assertions passed against assets/example-case.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Mechanical evidence for a prompt-doctor diagnosis: untraceable "
                    "numbers, traced numbers beside their label in the material, "
                    "unsupported quotations, prompt structure defects.")
    ap.add_argument("--prompt", help="file containing the prompt exactly as sent")
    ap.add_argument("--output", help="file containing the output exactly as received")
    ap.add_argument("--source", help="file containing the material the model was given, if any")
    ap.add_argument("--out", default="prompt-doctor-trace.md",
                    help="report path, default ./prompt-doctor-trace.md")
    ap.add_argument("--verify", action="store_true",
                    help="assert the worked example in SKILL.md and exit non-zero on mismatch")
    a = ap.parse_args()

    if a.verify:
        return run_verify()
    if not a.prompt or not a.output:
        die("both --prompt and --output are required. This check refuses to run on one "
            "of the two; a prompt alone cannot be diagnosed and an output alone cannot "
            "be attributed. Run: trace_check.py --prompt prompt.txt --output output.txt "
            "[--source source.txt] --out ./prompt-doctor-trace.md")

    out_path = Path(a.out).expanduser()
    given = {"prompt": a.prompt, "output": a.output, "source": a.source}
    for label, given_path in given.items():
        if given_path and Path(given_path).expanduser().resolve() == out_path.resolve():
            die(f"--out points at the {label} file ({out_path}). Writing the report there "
                f"would overwrite the verbatim {label}, and a diagnosis cannot be rebuilt "
                "from a paraphrase of it. Re-run with --out ./prompt-doctor-trace.md")

    prompt = read(a.prompt, "prompt")
    output = read(a.output, "output")
    source = read(a.source, "source") if a.source else None

    report = render(analyse(prompt, output, source))
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report, encoding="utf-8")
    except OSError as exc:
        die(f"could not write report to {out_path}: {exc}. Re-run with --out set to a "
            "path you can write to, for example --out ./prompt-doctor-trace.md")

    print(report)
    print(f"Report written to {out_path.resolve()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # never a bare traceback: stderr is the only channel back
        print(f"trace_check: unexpected failure ({type(exc).__name__}: {exc}). "
              "No report was written; do not proceed as though the check passed. "
              "Run the same script with --verify: if that passes, the fault is in one of "
              "your three files - most often a paste that is not plain text - so re-save "
              "them as .txt and try again.",
              file=sys.stderr)
        sys.exit(3)
