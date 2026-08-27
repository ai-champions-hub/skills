#!/usr/bin/env python3
"""Build one self-contained HTML dashboard from a CSV or spreadsheet export.

Three modes:
  --profile   read the file and report what is wrong with it, before any design
  --config    build the dashboard
  --verify    self-test: fixture with deliberate defects in, dashboard out, parsed back

Writes only to the path given on the command line. Never writes into the skill folder.
"""

import argparse
import html
import html.parser
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path


def die(msg: str) -> None:
    """One line to stderr, non-zero exit. Every failure path ends here."""
    sys.stderr.write("dashboard-this: " + str(msg).replace("\n", " ") + "\n")
    sys.exit(1)


try:
    import pandas as pd
    import numpy as np
except ImportError as exc:  # pragma: no cover - environment guard
    die("pandas and numpy are required. They are preinstalled in Claude's code-execution sandbox but "
        "usually not on a laptop: run `python3 -m pip install --user pandas numpy openpyxl` and try again. "
        "Import failed: %s" % exc)


# --------------------------------------------------------------------------
# palette  (dataviz reference instance; light and dark are both selected sets)
# --------------------------------------------------------------------------

SERIES_LIGHT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
SERIES_DARK = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300"]
OTHER_INK = "#898781"

MAX_LINE_SERIES = 3      # all-pairs-safe cap; the tail folds into "Other"
MAX_SHARE_SEGMENTS = 5   # plus "Other"
MAX_BARS = 9             # plus "Other"; raise per chart with "max_categories"
MAX_BARS_HARD = 20       # the most bars that still read as a chart rather than a table
TIME_CHART_TYPES = ("line",)   # the only forms that need a row to have a usable date
STALE_DAYS = 90          # older than this before the as-of date is a different measurement
STALE_TRIGGER = 0.10     # report staleness once this share of the VALUE is not as-of
SMALL_BASE = 30          # below this a share is never shown without its base
MAX_PERIODS = 60         # above this a line is unreadable and hover targets collide
ADDITIVE_AGGS = ("sum", "count")   # the only aggregations an "Other" bucket can hold
FORMATS = ("currency", "number", "integer", "percent")
PII_SAMPLE = 2000        # values sampled per column, spread over the whole column

# Tooltips are assembled as plain text and split on this separator in the browser.
# Never HTML: see build_tip()/attr() and the tooltip handler in JS.
TIP_SEP = "␟"

PII_COLUMN_WORDS = (
    "email", "e-mail", "phone", "mobile", "ssn", "social security", "passport",
    "address", "postcode", "post code", "zip", "dob", "date of birth",
    "account number", "acct number", "iban", "sort code", "card number", "nino",
)
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")
# A cell that is entirely a telephone number: 7-15 digits, phone punctuation only,
# and not a bare decimal number.
PHONE_SHAPE_RE = re.compile(r"^\+?[\d(][\d ()\-.–]{5,22}$")
# "Margaret O'Hare", "John Q. Smith" - a whole cell shaped like a personal name.
NAME_RE = re.compile(r"^[A-Z][a-z'’-]{1,}(?: [A-Z]\.?)? [A-Z][a-z'’-]{1,}$")
# Two-word place names have the same shape as two-word personal names. These tokens are
# what separates "New York" and "Cape Town" from "Margaret O'Hare".
PLACE_WORDS = frozenset("""
new san los las sao são saint st port fort north south east west upper lower great little long
lake mount rio cape hong ho tel abu al buenos costa santa santo puerto villa ciudad palm bay city
beach park valley springs heights falls hills grove ridge creek town island shore point haven field
county district region north-west south-east
""".split())


def looks_like_person_name(text) -> bool:
    t = str(text).strip()
    if not NAME_RE.match(t):
        return False
    return not any(w.lower().strip(".") in PLACE_WORDS for w in t.split())


def looks_like_phone(text) -> bool:
    t = str(text).strip()
    if not PHONE_SHAPE_RE.match(t):
        return False
    if re.fullmatch(r"[\d.]+", t):      # a bare number, not a telephone number
        return False
    if re.fullmatch(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}", t):   # a date, not a telephone number
        return False
    digits = re.sub(r"\D", "", t)
    return 7 <= len(digits) <= 15


# --------------------------------------------------------------------------
# loading
# --------------------------------------------------------------------------

def load_table(path_str: str, sheet=None):
    """Return (dataframe, path, sheet_name_or_None). Never guesses which sheet is real."""
    path = Path(path_str).expanduser()
    if not path.exists():
        die("input file not found: %s" % path)
    suffix = path.suffix.lower()
    sheet_used = None
    raw_text = None
    if suffix not in (".csv", ".txt", ".tsv", ".tab", ".xlsx", ".xlsm", ".xltx"):
        die("unreadable file type '%s'. Give a .csv, .tsv, .txt or .xlsx export." % (suffix or "none"))
    try:
        if suffix in (".csv", ".txt"):
            # Sniff the delimiter. A European export is semicolon-separated precisely BECAUSE the
            # comma is its decimal mark, so assuming a comma reads the whole file as one column --
            # and the profiler then reported "none of the checks fired" over a file it had entirely
            # failed to parse. Measured 9 Aug 2026 on a EUR custodian export.
            head = path.read_text(encoding="utf-8", errors="replace")[:8192]
            first = head.splitlines()[0] if head.splitlines() else ""
            sep = max((",", ";", "\t", "|"), key=first.count)
            if first.count(sep) == 0:
                sep = ","
            df = pd.read_csv(path, sep=sep, encoding="utf-8", encoding_errors="replace")
            raw_text = read_source_text(path, sep)
        elif suffix in (".tsv", ".tab"):
            df = pd.read_csv(path, sep="\t", encoding="utf-8", encoding_errors="replace")
            raw_text = read_source_text(path, "\t")
        else:
            book = pd.ExcelFile(path, engine="openpyxl")
            names = list(book.sheet_names)
            if sheet is not None and sheet not in names:
                die("%s has no sheet called '%s'. Sheets in this workbook: %s"
                    % (path.name, sheet, ", ".join(names[:10])))
            if sheet is None and len(names) > 1:
                die("%s has %d sheets (%s). Re-run with --sheet NAME; this tool will not guess which one is "
                    "the real export." % (path.name, len(names), ", ".join(names[:10])))
            sheet_used = sheet if sheet is not None else names[0]
            df = book.parse(sheet_used)
    except SystemExit:
        raise
    except Exception as exc:
        die("could not read %s (%s: %s). If it is an .xls or a PDF, export it as .csv or .xlsx first."
            % (path.name, type(exc).__name__, exc))
    original = [str(c) for c in df.columns]
    stripped = [c.strip() for c in original]
    if len(set(stripped)) != len(stripped):
        # Trimming is what makes them collide: pandas has already mangled two identical headers to
        # a and a.1, so this is 'amount' beside ' amount '. Leaving them collided makes df[col] a
        # two-column frame and the next line a traceback, and picking one silently is a guess about
        # which column the figures come from.
        clash = sorted({c for c in stripped if stripped.count(c) > 1})
        first = clash[0]
        die("%s has %d columns whose names are the same once the spaces around them are trimmed (%s). A "
            "config naming '%s' cannot say which one is meant, so this will not guess. Rename them apart in "
            "the export - '%s' and '%s (2)' - and build again."
            % (path.name, sum(stripped.count(c) for c in clash), ", ".join("'%s'" % c for c in clash),
               first, first, first))
    df.columns = stripped
    if df.shape[0] == 0:
        die("%s has a header but no data rows." % path.name)
    if df.shape[1] == 0:
        die("%s has no columns." % path.name)
    if raw_text is not None and len(raw_text) == len(df):
        raw_text.columns = [str(c).strip() for c in raw_text.columns]
        df.attrs["source_text"] = raw_text
    dup_note = duplicate_header_note(df)
    if dup_note:
        sys.stderr.write("dashboard-this: WARNING - " + dup_note + "\n")
    return df, path, sheet_used


def check_out_path(out_path, src_path):
    """Refuse an --out that would destroy something. Checked before any work, not at write time.

    `--out ~/Downloads/export.csv` on the file that was just read exits 0, prints "Wrote ...", and
    leaves the user with a dashboard where their export used to be: the frame is already in memory,
    so nothing notices, and there is no copy to go back to. The output is always an HTML page, so
    an existing target that is not one is the same accident one step removed - a config, a note, a
    spreadsheet named as the output by a slipped shell quote.
    """
    out = Path(out_path).expanduser()
    if out.is_dir():
        out = out / "dashboard.html"
    src = Path(src_path).expanduser()
    try:
        same = out.resolve() == src.resolve()
    except OSError:
        same = False
    suggestion = out.with_name((src.stem or "dashboard") + "-dashboard.html")
    if same:
        die("--out is the export itself (%s). This writes the dashboard over the path it is given, so that "
            "would destroy the file every figure came from and there is no copy to go back to. Give --out a "
            "different path ending in .html - for example --out \"%s\" - and build again." % (out, suggestion))
    if out.exists() and out.is_file() and out.suffix.lower() not in (".html", ".htm"):
        die("--out is an existing file that is not an HTML page (%s). This writes one self-contained HTML "
            "page and would overwrite it. Give --out a path ending in .html - for example --out \"%s\" - "
            "and build again, or delete that file first if it really is the one you meant to replace."
            % (out, suggestion))


def read_source_text(path, sep):
    """The delimited file re-read with nothing parsed: every cell exactly as it was written.

    A CSV holds its numbers as text, so the marks that say which convention wrote the column are
    in the file - and pandas throws them away before anything here sees them. '1.375' arrives as
    the float 1.375 and '25.000' as 25.0, and 25.0 no longer shows the three digits that made the
    column ambiguous, so decimal_mark_report has nothing left to read and the column is settled
    silently by whichever way pandas happened to go. Keeping the unparsed text is what lets the
    banner say the column could be a thousand out. A workbook cell holds a real number and has no
    such text, which is why this is only done for delimited files. Best effort: a file that will
    not re-read loses the check, never the build, and no figure on the page is parsed from this.
    """
    try:
        return pd.read_csv(path, sep=sep, encoding="utf-8", encoding_errors="replace",
                           dtype=str, keep_default_na=False, na_filter=False)
    except Exception:
        return None


def source_text_column(df, col, index=None):
    """One column as the file wrote it, or None when no text was kept (a workbook, or a frame
    built in memory). `index` asks for the rows a filtered frame kept, aligned by position in the
    original file."""
    raw = getattr(df, "attrs", {}).get("source_text")
    if raw is None or col not in getattr(raw, "columns", []) or len(raw) != len(df):
        return None
    s = raw[col]
    if index is not None:
        try:
            s = s.loc[index]
        except Exception:
            return None
    return s


def duplicate_header_note(df):
    """pandas renames repeated headers a, a.1, a.2. Say so; a config naming 'a' gets one of them."""
    mangled = [c for c in df.columns if re.search(r"\.\d+$", str(c))
               and re.sub(r"\.\d+$", "", str(c)) in set(df.columns)]
    if not mangled:
        return None
    return ("this file has repeated column headers; pandas renamed the later copies %s. Confirm which one "
            "holds the real values before naming it in the config - a config that names the original gets "
            "only the first copy." % ", ".join(str(c) for c in mangled[:6]))


def numeric_columns(df):
    out = []
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            out.append(col)
        else:
            coerced = coerce_numeric(s)
            if coerced.notna().sum() >= max(3, 0.6 * len(s)):
                out.append(col)
    return out


# Grouping conventions, decided per column rather than assumed.
#
# The old code stripped every comma and every space and then parsed. On a European or Swiss export
# that is not a cleanup, it is a corruption, and a silent one -- measured 9 Aug 2026 on a three-row
# EUR column:
#
#     25.000,50     -> 25.0005          (twenty-five thousand read as twenty-five)
#     980,25        -> 98025.0          (inflated a hundredfold)
#     1.234.567,89  -> dropped entirely
#     true total 1,260,548.64           reported as 98,050.00
#
# and every downstream check still passed, because the error is uniform and a tie-out compares two
# equally wrong numbers. A family office in Zurich, Frankfurt or London gets a wrong headline figure
# with a clean bill of health attached, which is the worst output this file can produce.
_GROUPERS = ".\u00a0\u202f' ,"
# Only '.' and ',' are ever a decimal mark. A space, a non-breaking space and an apostrophe group
# and do nothing else in any convention, so each of them is decisive about whatever '.' or ',' it
# stands beside: 1'234.56 and 1 234,56 each name their own decimal mark outright.
_HARD_GROUPERS = "\u00a0\u202f' "
# What separates the two marks is not how many decimal places a column has. A GROUPING mark always
# has exactly three digits after it, always follows one to three digits that do not start with a
# zero, and never stands last in a number that has decimals; anything else is a decimal mark. The
# old rule here asked instead for "one or two digits after it", which is true of two-decimal money
# and of nothing else -- measured 25 Aug 2026 on a four-row unit-price column:
#
#     0.125  0.250  1.375  2.500    matched neither test, so the column fell through to the
#                                   grouping fallback and parsed as 125, 250, 1375, 2500
#     true total 4.250              reported as 4,250.000
#
# and nothing anywhere said so. Every unit price, FX rate, lab reading and per-unit cost written to
# three or more decimal places comes out a thousand times too big, on a page whose whole claim is
# that it tells the reader what is wrong with the file.
_NUMBER_SHAPE = re.compile(r"^[-+]?\d[\d" + re.escape(_GROUPERS) + r"]*$")


def mark_evidence(v) -> str:
    """What one value proves about its own marks, as a code, or "" when it proves nothing.

    "."  / ","   that character is the DECIMAL mark in this value
    "g." / "g,"  that character GROUPS in this value, which leaves the other one as the decimal
    "?." / "?,"  the value carries that character and genuinely cannot say which it is
    """
    t = str(v).strip()
    if "." not in t and "," not in t:
        return ""                       # unmarked, or grouped with spaces or apostrophes only
    if not _NUMBER_SHAPE.match(t):
        return ""                       # not a bare number; nothing in it to read
    marks = [(ch, i) for i, ch in enumerate(t) if ch in _GROUPERS]
    soft = [(ch, i) for ch, i in marks if ch in ".,"]
    last_ch, last_i = soft[-1]
    if len({ch for ch, _i in soft}) > 1:
        return last_ch                  # both marks in one value: the last decimals, the other groups
    if len(soft) > 1:
        # The same mark twice is grouping only when the value is actually SHAPED like a grouped
        # number: a lead of one to three digits that does not start with a zero, then nothing but
        # runs of exactly three. 01.07.2026 is a German date, and reading its dots as thousands
        # turns a whole date column into 1,072,026 and puts it on the usable-numeric list.
        if re.match(r"^[-+]?[1-9]\d{0,2}(?:%s\d{3})+$" % re.escape(last_ch), t):
            return "g" + last_ch        # 1.234.567 can only be grouping
        return ""                       # 01.07.2026, 1.234.56: read it neither way
    if marks[-1][0] in _HARD_GROUPERS:
        return ""                       # 1.234 567 is malformed; read it neither way
    if any(ch in _HARD_GROUPERS for ch, _i in marks):
        return last_ch                  # Swiss 1'234.56, French 1 234,56: the grouping is spoken for
    lead = t[:last_i].lstrip("-+")
    if len(t) - last_i - 1 != 3:
        return last_ch                  # a grouping mark always has exactly three digits after it
    if lead.startswith("0") or len(lead) > 3:
        return last_ch                  # 0.125 and 1234.567: no grouped number is written that way
    return "?" + last_ch                # 1.375 on its own: one thousand three hundred, or one and a bit


def decimal_mark_report(s, raw=None):
    """('.' or ',', note): the decimal mark this column uses, and a sentence when it cannot be told.

    Decided by counting the column, not by guessing per cell. Three real conventions have to come
    out right: US 1,234.56; European 1.234,56; Swiss 1'234.56. Handling them as "swap comma for
    point if European" got Swiss wrong, because Swiss groups with an apostrophe and still uses a
    point. Finding the DECIMAL mark and stripping everything else handles all three with one rule.

    One value of 1.234,56, of 980,25 or of 0.125 settles the whole column, exactly as one value of
    31/07/2026 settles the day order. Where nothing settles it - every marked value of the form
    1.375, which is 1375 in Frankfurt and 1.375 in Chicago - there is no evidence to weigh, so the
    tie goes to the point-decimal convention: '.' is read as the decimal mark and ',' as a grouping
    mark, and the note says so and says what to do about it.

    That tie-break is not a preference, it is the only self-consistent one available. pandas has
    already applied it to every column it could type: a CSV column of 1.375 arrives here as the
    float 1.375, and reading the SAME column the other way whenever a stray '$' or a 'TBC' cell
    left it as text would give one export a unit price of 1.375 and the next one 1,375 for a
    difference that has nothing to do with the numbers. Measured 26 Aug 2026: a six-row unit-price
    column of 1.125 to 2.375 built as 1.296 average when pandas typed it and as 1,296 when it did
    not. The note is what protects the other reading - a European export whose thousands are being
    read as decimals is a thousand times too SMALL here, and the banner is where that gets caught.

    `raw` is the column as the file wrote it, when the file was text. It is evidence only: nothing
    on the page is parsed from it, and coerce_numeric never sees it.
    """
    src = raw if raw is not None and len(raw) else None
    if src is None:
        if pd.api.types.is_numeric_dtype(s):
            return ".", None            # already parsed as numbers; there is no text mark left to read
        src = s
    vals = [v.strip() for v in src.astype("string").fillna("").tolist() if v and v.strip()]
    # the same cleanup coerce_numeric applies, in the same order: a detector that reads a different
    # string from the one the parser reads is a second way to get the mark wrong.
    vals = [re.sub(r"^\((.*)\)$", r"-\1", v) for v in vals]
    vals = [re.sub(r"^[\$£€¥]\s*|\s*(?:EUR|USD|GBP|CHF)$|%", "", v).strip() for v in vals]
    seen, sample = {}, {}
    for v in vals:
        code = mark_evidence(v)
        if code:
            seen[code] = seen.get(code, 0) + 1
            sample.setdefault(code, v)

    dec_point, dec_comma = seen.get(".", 0), seen.get(",", 0)
    if dec_point or dec_comma:
        mark = "." if dec_point >= dec_comma else ","
        if dec_point and dec_comma:
            return mark, ("%d values in this column use '.' as the decimal mark ('%s') and %d use ',' "
                          "('%s'), so it is two conventions in one. It is read with '%s' as the decimal "
                          "mark, which leaves the rest out by a factor of a thousand or more. Fix the "
                          "column, or split the export, before this file goes anywhere."
                          % (dec_point, sample["."], dec_comma, sample[","], mark))
        return mark, None
    grp_point, grp_comma = seen.get("g.", 0), seen.get("g,", 0)
    if grp_point or grp_comma:
        # a mark repeated inside one value can only be grouping, and that names the other one
        mark = "," if grp_point >= grp_comma else "."
        if grp_point and grp_comma:
            return mark, ("%d values in this column group with '.' ('%s') and %d group with ',' ('%s'), "
                          "so it is two conventions in one. It is read with '%s' as the decimal mark. Fix "
                          "the column, or split the export, before this file goes anywhere."
                          % (grp_point, sample["g."], grp_comma, sample["g,"], mark))
        return mark, None
    amb_point, amb_comma = seen.get("?.", 0), seen.get("?,", 0)
    if amb_point or amb_comma:
        ch = "." if amb_point >= amb_comma else ","
        shown = sample["?" + ch]
        as_decimal, as_thousands = shown.replace(ch, "."), shown.replace(ch, "")
        # Read the point-decimal way, so which reading that IS flips with the mark: '.' is the
        # decimal and the risk is a European file coming out too small; ',' groups and the risk is
        # a European file coming out too big. Getting that backwards sends the reader to the wrong
        # person to check it with, and names the wrong direction of error.
        if ch == ".":
            note = ("every '.' in this column has exactly three digits after it and nothing else in the "
                    "column settles whether that separates thousands or decimals: '%s' is either %s or %s, "
                    "a thousand apart. It is read here as a decimal point, which is right for a US, UK or "
                    "other point-decimal export. If this file came from a system that writes thousands with "
                    "a point - Germany, Austria, Spain, Italy, Brazil - every figure over this column is a "
                    "thousand times too small. Ask whoever sent the file; if it is thousands, have the "
                    "column re-exported as plain numbers with no grouping marks at all (%s, not %s) and "
                    "build again."
                    % (shown, as_decimal, as_thousands, as_thousands, shown))
        else:
            note = ("every ',' in this column has exactly three digits after it and nothing else in the "
                    "column settles whether that separates thousands or decimals: '%s' is either %s or %s, "
                    "a thousand apart. It is read here as a thousands separator, which is right for a US or "
                    "UK export. If this file came from a system that writes decimals with a comma - most of "
                    "continental Europe - every figure over this column is a thousand times too big. Ask "
                    "whoever sent the file; if it is decimals, have the column re-exported as plain numbers "
                    "with a point for the decimal (%s, not %s) and build again."
                    % (shown, as_thousands, as_decimal, as_decimal, shown))
        return ".", note
    return ".", None


def detect_decimal_mark(s) -> str:
    """'.' or ',' -- whichever this column uses as its decimal mark. See decimal_mark_report."""
    return decimal_mark_report(s)[0]


def coerce_numeric(s, decimal_mark=None):
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce")
    dec = decimal_mark or detect_decimal_mark(s)
    txt = (s.astype("string")
           .str.replace(r"^\((.*)\)$", r"-\1", regex=True)
           .str.replace(r"^[\$£€¥]\s*", "", regex=True)
           .str.replace(r"\s*(?:EUR|USD|GBP|CHF)$", "", regex=True)
           .str.replace("%", "", regex=False)
           .str.strip())
    others = "".join(ch for ch in _GROUPERS if ch != dec)
    txt = txt.str.replace("[" + re.escape(others) + "]", "", regex=True)
    if dec == ",":
        txt = txt.str.replace(",", ".", regex=False)
    return pd.to_numeric(txt, errors="coerce")


# Day order, decided per column rather than assumed, for the same reason the decimal mark is.
#
# dateutil's default reads 01/07/2026 as 7 January, so a UK, EU, Australian or Indian export
# comes back transposed -- and only the values whose day is 12 or under are transposed, so the
# corruption is not even uniform. Measured on a 31-row file of July invoices dated 01/07/2026
# to 31/07/2026: --profile reported "none of the checks fired" and a range of 2026-01-07 to
# 2026-12-07, the header stamped "data as of 2026-12-07", one month of invoices spread across
# twelve monthly buckets, and no data-quality finding fired at all. This file already goes to
# some length to get the European decimal mark right; the European date order is the same
# failure with the same cause and the same fix.
_DMY_SHAPE = re.compile(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})(?:\D|$)")


def detect_dayfirst(s):
    """True for a day-first column, False for month-first, None when it cannot be told.

    Decided by counting the column, not by guessing per cell: one value of 31/07/2026 settles
    the whole column, exactly as one value of 1.234,56 settles the decimal mark. None means
    every value in the column is ambiguous - both parts 12 or under - which is a fact the
    reader has to be told rather than a coin the parser can toss.
    """
    first = second = seen = 0
    for v in s.astype("string").fillna("").tolist():
        m = _DMY_SHAPE.match(str(v).strip())
        if not m:
            continue
        seen += 1
        a, b = int(m.group(1)), int(m.group(2))
        if a > 12 and b <= 12:
            first += 1
        elif b > 12 and a <= 12:
            second += 1
        if first and second:
            return None     # the column contradicts itself; nothing in it is decisive
    if not seen:
        return False        # nothing of that shape: ISO and month-name dates are unambiguous
    if first:
        return True
    if second:
        return False
    return None             # every value in the column is 12 or under, either way round


def coerce_dates(s, dayfirst=None):
    if pd.api.types.is_datetime64_any_dtype(s):
        return pd.to_datetime(s, errors="coerce")
    txt = s.astype("string").str.strip()
    if dayfirst is None:
        dayfirst = detect_dayfirst(txt)
    return pd.to_datetime(txt, errors="coerce", format="mixed", dayfirst=bool(dayfirst))


def norm_key(v):
    return re.sub(r"\s+", " ", str(v)).strip().casefold()


def filter_key(v):
    """norm_key, but a whole number matches however pandas happened to render it.

    One blank cell anywhere in an integer column makes the whole column float64, so 2026
    renders as '2026.0' and a filter written as [2026] matches nothing. The build then died
    telling the reader to check the spelling against the values actually in the file, which is
    the one thing that was not wrong with it.
    """
    t = norm_key(v)
    m = re.fullmatch(r"(-?\d+)\.0+", t)
    return m.group(1) if m else t


def snapshot_shaped(dated):
    """True when a date column reads as an as-of mark rather than an event time.

    Two conditions, and the second is the whole reason this is not simply a month-end
    test. A holdings export dates each row by when that position was last valued, so the
    dates sit on period ends AND the newest date carries the bulk of the file: thirteen
    positions marked 30 June, a tail marked earlier, one stranded in 2025.

    A monthly billing log sits on period ends too -- invoices are raised on the last day
    of the month. What it does not do is pile up on the newest one. Six invoices in
    January and six in June is a cadence, not a staleness problem. Reading that file as a
    snapshot was a real defect: it suppressed the one true finding on it (April has no
    rows at all) and printed a banner saying 81% of the money was marked before the as-of
    date, when every row was dated exactly right. A banner that cries wolf on a clean file
    is worse than no banner, because the reader learns to skip it on the file where it
    matters.

    So: period-end dates say "this could be a snapshot"; a dominant newest date says it
    is one.
    """
    n = len(dated)
    if not n:
        return False
    on_ends = float(dated.dt.is_month_end.mean()) >= 0.7 or int(dated.nunique()) <= max(4, 0.25 * n)
    if not on_ends:
        return False
    per = dated.dt.to_period("M")
    counts = per.value_counts()
    if len(counts) <= 1:
        return True  # everything on one date is a snapshot and nothing else
    newest = per.max()
    others = sorted(int(v) for p, v in counts.items() if p != newest)
    mid = len(others) // 2
    median_other = others[mid] if len(others) % 2 else (others[mid - 1] + others[mid]) / 2.0
    return int(counts[newest]) > 1.5 * median_other


# --------------------------------------------------------------------------
# profiling
# --------------------------------------------------------------------------

# A column is only a date column if its values land somewhere a business export could
# actually be about. Without this floor an identifier column of "T00001" values parses
# cleanly - dateutil reads the digits as a year - and on a routine 900-row support export
# --profile listed ticket_id first under "date:", reported "24020 month(s) inside the range
# with no rows at all" and a range of 0001-01-01 to 2075-01-01, at the one step SKILL.md
# orders read out to the user. Month-name columns arrive the same way.
DATE_FLOOR_YEAR = 1990
DATE_CEIL_YEAR = 2100
DATE_PLAUSIBLE = 0.9


def date_plausibility(parsed):
    """Share of the parsed values that land inside the plausible window."""
    good = parsed.dropna()
    if not len(good):
        return 0.0
    years = good.dt.year
    return float(((years >= DATE_FLOOR_YEAR) & (years <= DATE_CEIL_YEAR)).mean())


def best_date_column(prof):
    """The strongest date candidate in the file, not merely the first in column order."""
    cols = prof.get("date_columns") or []
    if not cols:
        return None
    scores = prof.get("date_scores", {})
    return max(cols, key=lambda c: (scores.get(c, 0.0), -cols.index(c)))


def profile_table(df, date_col=None):
    rows = int(df.shape[0])
    prof = {"rows": rows, "columns": [], "duplicate_rows": int(df.duplicated().sum()),
            "numeric_columns": numeric_columns(df), "date_columns": [], "date_scores": {},
            "notes": []}
    dup_note = duplicate_header_note(df)
    if dup_note:
        prof["notes"].append(dup_note)

    for col in df.columns:
        s = df[col]
        nulls = int(s.isna().sum())
        entry = {
            "name": col,
            "dtype": str(s.dtype),
            "missing": nulls,
            "missing_pct": round(100.0 * nulls / rows, 1) if rows else 0.0,
            "unique": int(s.nunique(dropna=True)),
        }
        sample = s.dropna().astype("string").head(3).tolist()
        entry["sample"] = sample
        if col in prof["numeric_columns"]:
            if not pd.api.types.is_numeric_dtype(s):
                # Filled, but not a number. Nothing else sees these: they are not blank, so the
                # missing-value line above passes over them, and every sum, mean and median drops
                # them in silence. Measured on a 200-row order file with 20 rows reading "pending":
                # the profile said none of the checks fired and the build totalled 180 rows under a
                # header saying 200 were used.
                bad = s[s.notna() & coerce_numeric(s).isna()].astype("string")
                if len(bad):
                    entry["not_numeric"] = int(len(bad))
                    entry["not_numeric_sample"] = sorted({str(v).strip() for v in bad.tolist()})[:4]
            # A column whose marks could be either thousands or decimals is a factor of a thousand
            # either way, and Step 1 is where that has to be settled with the sender. This has to
            # run on a column pandas HAS typed as well: it types 1.375 as a float without a word,
            # which is where a European export silently comes out a thousand times too small, so
            # the check reads the file's own text rather than the parsed number.
            _mark, mark_note = decimal_mark_report(s, source_text_column(df, col))
            if mark_note:
                entry["decimal_mark_ambiguous"] = mark_note
        if not pd.api.types.is_numeric_dtype(s):
            parsed = coerce_dates(s)
            plausible = date_plausibility(parsed)
            if parsed.notna().sum() >= max(3, 0.7 * rows) and plausible >= DATE_PLAUSIBLE:
                prof["date_columns"].append(col)
                prof["date_scores"][col] = plausible * float(parsed.notna().mean())
                entry["looks_like"] = "date"
                if detect_dayfirst(s) is None:
                    entry["date_order_ambiguous"] = True
            elif entry.get("looks_like") is None:
                # a comment column: nearly every filled value distinct and sentence-length.
                # A blank comment is not a defect and must not sit in the same block as a
                # blank amount, or the real finding becomes one of five.
                filled = s.dropna().astype("string")
                if len(filled) >= 3 and entry["unique"] >= max(2, 0.5 * len(filled)) \
                        and float(filled.str.len().mean()) >= 20:
                    entry["looks_like"] = "free text"
        if entry["unique"] <= 200 and not pd.api.types.is_numeric_dtype(s):
            variants = {}
            for raw in s.dropna().astype("string").unique().tolist():
                variants.setdefault(norm_key(raw), []).append(raw)
            clashes = {k: v for k, v in variants.items() if len(v) > 1}
            if clashes:
                entry["inconsistent_labels"] = {k: sorted(v)[:6] for k, v in list(clashes.items())[:8]}
        prof["columns"].append(entry)

    # The strongest candidate, not the leftmost. date_columns[0] handed the gap analysis to
    # whichever parseable column came first, so a ticket-id column took it away from the
    # opened_date sitting beside it and the real gaps were never checked.
    dc = date_col or best_date_column(prof)
    if dc and dc in df.columns:
        parsed = coerce_dates(df[dc])
        good = parsed.dropna()
        prof["date_column"] = dc
        prof["date_unparseable"] = int(parsed.isna().sum())
        if len(good):
            prof["date_min"] = str(good.min().date())
            prof["date_max"] = str(good.max().date())
            # Dates that sit on period ends AND pile up on the newest one are as-of
            # marks, not event times. Counting "months with no rows" on a holdings
            # snapshot reports a gap that does not exist and invites a line chart of
            # valuation dates. Counting them on a monthly billing log, which also sits on
            # period ends, is the single most useful thing the profile can say about it --
            # which is why snapshot_shaped() tests for the pile-up as well.
            prof["date_is_snapshot"] = bool(snapshot_shaped(good))
            if not prof["date_is_snapshot"]:
                periods = good.dt.to_period("M")
                full = pd.period_range(periods.min(), periods.max(), freq="M")
                present = set(periods.unique())
                prof["missing_months"] = [str(p) for p in full if p not in present]
    return prof


def print_profile(prof, path_name, as_json=False):
    if as_json:
        print(json.dumps(prof, indent=2, default=str))
        return
    out = []
    out.append("PROFILE  %s" % path_name)
    out.append("%d rows, %d columns" % (prof["rows"], len(prof["columns"])))
    out.append("")
    out.append("%-28s %-12s %8s %8s  %s" % ("column", "dtype", "missing", "unique", "first values"))
    for c in prof["columns"]:
        out.append("%-28s %-12s %7s%% %8d  %s" % (
            c["name"][:28], c["dtype"][:12], c["missing_pct"], c["unique"],
            " | ".join(str(x)[:18] for x in c["sample"])))
    out.append("")
    out.append("PROBLEMS FOUND")
    found = False
    for note in prof.get("notes", []):
        found = True
        out.append("  - %s" % note)
    if prof["duplicate_rows"]:
        found = True
        out.append("  - %d exactly duplicated rows" % prof["duplicate_rows"])
    for c in prof["columns"]:
        # the same floor the build banner uses, which is none: nine blank rows in a thousand is
        # still nine rows missing from the total, and a profile that says "none of the checks
        # fired" at Step 1 and then raises the finding at build time contradicts itself.
        if c["missing"] and c.get("looks_like") != "free text":
            found = True
            out.append("  - %s: %d missing values (%s%% of rows)" % (c["name"], c["missing"], c["missing_pct"]))
        if c.get("not_numeric"):
            found = True
            out.append("  - %s: %d values are filled but are not numbers (%s). They are not blank, so nothing "
                       "counts them as missing, and every sum, mean and median over this column leaves them "
                       "out." % (c["name"], c["not_numeric"],
                                 ", ".join("'%s'" % v for v in c["not_numeric_sample"])))
        if c.get("decimal_mark_ambiguous"):
            found = True
            out.append("  - %s: %s" % (c["name"], c["decimal_mark_ambiguous"]))
        if c.get("date_order_ambiguous"):
            found = True
            out.append("  - %s: every date here is one number over another (01/07/2026) with both parts 12 or "
                       "under, so day-first and month-first cannot be told apart from the file itself. It is "
                       "being read month-first. Ask which it is and set 'dayfirst' in the config." % c["name"])
        if "inconsistent_labels" in c:
            found = True
            for k, v in c["inconsistent_labels"].items():
                out.append("  - %s: labels that differ only by case or spacing: %s"
                           % (c["name"], ", ".join("'%s'" % x for x in v)))
    if prof.get("date_unparseable"):
        found = True
        out.append("  - %s: %d values do not parse as dates" % (prof.get("date_column"), prof["date_unparseable"]))
    if prof.get("missing_months"):
        found = True
        out.append("  - %s: %d month(s) inside the range with no rows at all: %s"
                   % (prof.get("date_column"), len(prof["missing_months"]), ", ".join(prof["missing_months"][:8])))
    if not found:
        out.append("  none of the checks fired. Still confirm the as-of date with whoever sent the file.")
    text_cols = [c for c in prof["columns"] if c.get("looks_like") == "free text"]
    if text_cols:
        out.append("")
        out.append("FREE-TEXT COLUMNS  (blanks here are not counted as a problem above)")
        for c in text_cols:
            out.append("  - %s: filled on %d of %d rows. Read the values: a comment field is where 'carried at "
                       "cost since 2023' and 'restricted stock' live, and no chart will show them unless you set "
                       "'row_notes'." % (c["name"], prof["rows"] - c["missing"], prof["rows"]))
        # The test for a comment column -- nearly every value distinct, sentence-length --
        # also matches an address, a project name or a counterparty reference. Those are
        # columns where a blank IS a defect, and this block is the only place their gaps
        # are reported, because the exemption above lifted them out of PROBLEMS FOUND.
        # Rather than guess which kind each one is, the number is put where the reader
        # can act on it and the judgement is handed over explicitly.
        gappy = [c for c in text_cols if c["missing_pct"] >= 1.0]
        if gappy:
            out.append("  Note: blanks above (%s). A comment field with blanks is not a defect, "
                       "which is why nothing in PROBLEMS FOUND counts them. An address, a "
                       "project name or a reference number looks identical to this check -- both "
                       "are long and nearly all distinct -- and there a blank IS a gap in the "
                       "data. This line is the only place on the page it is reported, so decide "
                       "which kind you are looking at."
                       % "; ".join("%s: %d of %d rows empty" % (c["name"], c["missing"], prof["rows"])
                                   for c in gappy))
    if prof.get("date_is_snapshot"):
        out.append("")
        out.append("ABOUT THE DATE COLUMN")
        out.append("  - %s: the values sit on month and quarter ends, so this reads as an as-of snapshot rather "
                   "than an event log. Gaps between months are not reported for it and a line chart over these "
                   "dates would not mean anything. What matters instead is how old each mark is: leave "
                   "'date_column' in the config and the banner reports staleness by value."
                   % prof.get("date_column"))
    out.append("")
    out.append("USABLE COLUMNS")
    out.append("  numeric: %s" % (", ".join(prof["numeric_columns"])
                                  or "NONE - nothing here can be summed or averaged. A count still can: "
                                     "headline and chart this file with agg 'count'"))
    out.append("  date:    %s" % (", ".join(prof["date_columns"]) or "none detected"))
    if prof.get("date_min"):
        out.append("  range:   %s to %s" % (prof["date_min"], prof["date_max"]))
        # The as-of date is the one thing on the page nothing in the file can supply: the newest
        # row is where the data stops, not what the sender says the export is current to. Asked
        # for here, beside the range, because this is the moment the range is on screen.
        out.append("  as-of:   ask what date this export is current to and put it in 'as_of'. It is often "
                   "not %s: a Monday pull of last week's orders is current to the Friday."
                   % prof["date_max"])
    print("\n".join(out))


# --------------------------------------------------------------------------
# formatting
# --------------------------------------------------------------------------

def e(v):
    """Escape for HTML text content."""
    return html.escape(str(v), quote=True)


def attr(v):
    """Escape ONCE for an HTML attribute value.

    Anything read back out with getAttribute() arrives entity-decoded, so it must be
    written into the DOM with textContent and never with innerHTML. See the tooltip
    handler in JS. Never pass an already-escaped string through here.
    """
    return html.escape(str(v), quote=True)


def build_tip(*parts):
    """A tooltip is plain text lines. The browser splits on TIP_SEP and text-nodes each."""
    return TIP_SEP.join(str(p) for p in parts)


def fmt_value(v, kind="number", decimals=None, symbol="$", compact=False):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "not available"
    v = float(v)
    if kind == "percent":
        return ("%%.%df%%%%" % (1 if decimals is None else decimals)) % v
    sign = "-" if v < 0 else ""
    if compact and abs(v) >= 10000:   # below this a full figure still reads cleanly
        for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
            if abs(v) >= div:
                body = "%.1f%s" % (abs(v) / div, suf)
                body = body.replace(".0" + suf, suf)
                # the minus sign goes outside the currency symbol: -$592.6B, never $-592.6B
                return (sign + symbol + body) if kind == "currency" else (sign + body)
    if decimals is None:
        if kind in ("integer", "currency"):
            decimals = 0
        elif abs(v) >= 10 or v == round(v):
            decimals = 0
        else:
            decimals = 1 if abs(v) >= 1 else 2
    body = "{:,.{d}f}".format(abs(v), d=decimals)
    if float(body.replace(",", "")) == 0.0:
        sign = ""            # never print "-0"
    return (sign + symbol + body) if kind == "currency" else (sign + body)


def period_label(p, freq):
    if freq == "M":
        return p.to_timestamp().strftime("%b %Y")
    if freq == "Q":
        return "%d Q%d" % (p.year, p.quarter)
    if freq == "Y":
        return str(p.year)
    if freq == "W":
        return p.to_timestamp().strftime("%d %b %Y")
    return p.to_timestamp().strftime("%d %b %Y")


def nice_ticks(lo, hi, count=4):
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / max(1, count)
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    for mult in (1, 2, 2.5, 5, 10):
        step = mult * mag
        if raw <= step:
            break
    start = math.floor(lo / step) * step
    ticks = []
    t = start
    while t <= hi + step * 0.5 and len(ticks) < 12:
        ticks.append(round(t, 10))
        t += step
    return ticks


def text_width(s):
    """Width in half-em units. CJK and other full-width glyphs are two, not one."""
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in str(s))


def truncate(text, chars):
    """Truncate by RENDERED width, not character count, so CJK cannot overflow the card."""
    text = str(text)
    if text_width(text) <= chars:
        return text
    out = ""
    for ch in text:
        if text_width(out + ch) > chars - 1:
            break
        out += ch
    return out.rstrip() + "…"


# --------------------------------------------------------------------------
# aggregation
# --------------------------------------------------------------------------

AGGS = {"sum", "mean", "median", "count", "count_distinct", "min", "max"}


def apply_agg(series, agg):
    if agg == "count":
        return float(series.shape[0])
    if agg == "count_distinct":
        return float(series.nunique(dropna=True))
    s = series.dropna()
    if s.empty:
        return float("nan")
    return float({"sum": s.sum, "mean": s.mean, "median": s.median, "min": s.min, "max": s.max}[agg]())


def agg_series(frame, vcol, agg):
    """The series an aggregation should run over.

    count_distinct must NOT be coerced to numeric: order ids and reference codes are
    strings, and coercing them first silently produces zero distinct values.
    """
    if agg == "count":
        return frame.index.to_series()
    if agg == "count_distinct":
        return frame[vcol]
    return coerce_numeric(frame[vcol])


def fold_tail(labels_values, cap, agg="sum", where="chart", combine=True):
    """Sort descending and fold everything past `cap` into a single Other row.

    `combine=False` means the caller only wants the ranking and recomputes the Other
    value from the pooled rows itself (the line chart does this), so no arithmetic on
    the tail happens here. Otherwise an Other bucket is only honest for an additive
    aggregation: summing a set of means gives a number nothing in the business has.
    """
    ordered = sorted(labels_values, key=lambda kv: (-(kv[1] if kv[1] == kv[1] else 0), str(kv[0])))
    head = ordered[:cap]
    tail = ordered[cap:]
    if tail:
        if not combine:
            head.append(("Other (%d more)" % len(tail), float("nan")))
        elif agg in ADDITIVE_AGGS:
            head.append(("Other (%d more)" % len(tail), sum(v for _, v in tail if v == v)))
        else:
            die("%s uses agg '%s' over %d categories, more than the %d this form shows. An 'Other' bucket "
                "cannot honestly hold a %s - you would be averaging averages and drawing a bar nothing in the "
                "business has. Filter to the categories that matter, or use agg 'sum'."
                % (where, agg, len(ordered), cap, agg))
    return head, len(tail)


# --------------------------------------------------------------------------
# svg builders
# --------------------------------------------------------------------------

MIN_BAR_W = 1.5   # a value too small to see is still a value; never draw nothing


def bar_path(x, y, w, h, r=4, round_left=False, round_right=True):
    w = max(float(w), MIN_BAR_W)   # sub-pixel bars become a hairline, not an absence
    r = max(0.0, min(r, h / 2.0, w))
    if r < 0.5 or not (round_left or round_right):
        return "M%.2f,%.2f h%.2f v%.2f h%.2f Z" % (x, y, w, h, -w)
    if round_left and not round_right:
        return ("M%.2f,%.2f H%.2f V%.2f H%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f V%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f Z"
                % (x + r, y, x + w, y + h, x + r, r, r, x, y + h - r, y + r, r, r, x + r, y))
    if round_left:
        return ("M%.2f,%.2f H%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f V%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f "
                "H%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f V%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f Z"
                % (x + r, y, x + w - r, r, r, x + w, y + r, y + h - r, r, r, x + w - r, y + h,
                   x + r, r, r, x, y + h - r, y + r, r, r, x + r, y))
    return ("M%.2f,%.2f H%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f V%.2f A%.2f,%.2f 0 0 1 %.2f,%.2f H%.2f Z"
            % (x, y, x + w - r, r, r, x + w, y + r, y + h - r, r, r, x + w - r, y + h, x))


def svg_open(w, h, title):
    return ('<svg class="viz" viewBox="0 0 %d %d" width="100%%" height="auto" '
            'preserveAspectRatio="xMinYMin meet" role="img" aria-label="%s">' % (w, h, e(title)))


def line_svg(periods, freq, series, fmt, from_zero, chart_id):
    """series: list of (name, colour_index_or_None, [values aligned to periods])."""
    W, H = 760, 300
    L, R, T, B = 66, 26, 18, 42
    px0, px1 = L, W - R
    py0, py1 = T, H - B

    flat = [v for _, _, vals in series for v in vals if v == v]
    if not flat:
        flat = [0.0]
    vmax, vmin = max(flat), min(flat)
    lo = min(0.0, vmin) if from_zero else vmin
    hi = vmax
    if hi == lo:
        hi = lo + 1.0
    ticks = nice_ticks(lo, hi)
    lo, hi = min(ticks[0], lo), max(ticks[-1], hi)

    def sx(i):
        if len(periods) == 1:
            return (px0 + px1) / 2.0
        return px0 + (px1 - px0) * i / (len(periods) - 1)

    def sy(v):
        return py1 - (py1 - py0) * (v - lo) / (hi - lo)

    out = [svg_open(W, H, "Line chart")]
    for t in ticks:
        y = sy(t)
        out.append('<line class="grid" x1="%d" y1="%.2f" x2="%d" y2="%.2f"/>' % (px0, y, px1, y))
        out.append('<text class="tick" x="%d" y="%.2f" text-anchor="end">%s</text>'
                   % (px0 - 10, y + 4, e(fmt(t, compact=True))))
    out.append('<line class="axis" x1="%d" y1="%.2f" x2="%d" y2="%.2f"/>' % (px0, py1, px1, py1))

    # tick from the right so the newest period is always labelled and spacing stays even
    step = max(1, int(math.ceil(len(periods) / 7.0)))
    shown = sorted(range(len(periods) - 1, -1, -step))
    for i in shown:
        out.append('<text class="tick" x="%.2f" y="%d" text-anchor="middle">%s</text>'
                   % (sx(i), H - 16, e(period_label(periods[i], freq))))

    # hover targets never overlap: radius is capped at half the spacing between points
    spacing = (px1 - px0) / max(1, len(periods) - 1)
    hit_r = max(4.0, min(12.0, spacing / 2.0))

    for si, (name, ci, vals) in enumerate(series):
        colour = "var(--series-%d)" % (ci + 1) if ci is not None else "var(--ink-muted)"
        # One polyline per contiguous run of real values. A period with no rows breaks
        # the line: drawing across it asserts a level that was never measured.
        runs, cur, last = [], [], None
        for i, v in enumerate(vals):
            if v != v:
                if cur:
                    runs.append(cur)
                cur = []
            else:
                cur.append((i, v))
                last = (i, v)
        if cur:
            runs.append(cur)
        for run in runs:
            if len(run) > 1:
                out.append('<polyline class="ln" points="%s" style="stroke:%s"/>'
                           % (" ".join("%.2f,%.2f" % (sx(i), sy(v)) for i, v in run), colour))
            else:
                # an isolated period between two gaps still has to be visible
                out.append('<circle class="dot" cx="%.2f" cy="%.2f" r="3.5" style="fill:%s"/>'
                           % (sx(run[0][0]), sy(run[0][1]), colour))
        for i, v in enumerate(vals):
            if v != v:
                continue
            # value leads, label follows: the reader has the series and wants the number
            tip = build_tip(fmt(v), "%s \u00b7 %s" % (name, period_label(periods[i], freq)))
            out.append('<circle class="hit" cx="%.2f" cy="%.2f" r="%.2f" data-tip="%s" tabindex="0"/>'
                       % (sx(i), sy(v), hit_r, attr(tip)))
        if last is not None:
            out.append('<circle class="dot" cx="%.2f" cy="%.2f" r="4.5" style="fill:%s"/>'
                       % (sx(last[0]), sy(last[1]), colour))
    out.append("</svg>")
    return "".join(out)


def bar_svg(rows, fmt, chart_id):
    """rows: list of (label, value, base_n). Horizontal bars, single hue, zero baseline."""
    n = len(rows)
    LBL, GAP, BAR = 196, 12, 20
    row_h = BAR + GAP
    H = row_h * n + 26
    W = 760
    x0 = LBL + 12
    # the plot ends where the longest value label starts, so a label never runs off the
    # card and never has to be drawn on top of the category name
    lab_max = max([6.6 * text_width(fmt(v)) for _, v, _ in rows if v == v] + [60.0])
    x1 = W - min(200.0, max(96.0, lab_max + 18.0))
    vmax = max([v for _, v, _ in rows if v == v] + [0.0])
    vmin = min([v for _, v, _ in rows if v == v] + [0.0])
    span = max(abs(vmax), 1e-9) if vmin >= 0 else (vmax - vmin)
    zero_x = x0 if vmin >= 0 else x0 + (x1 - x0) * (0 - vmin) / span

    out = [svg_open(W, H, "Bar chart")]
    out.append('<line class="axis" x1="%.2f" y1="8" x2="%.2f" y2="%d"/>' % (zero_x, zero_x, H - 18))
    for i, (label, v, base) in enumerate(rows):
        y = 10 + i * row_h
        ty = y + BAR * 0.72
        out.append('<text class="cat" x="%d" y="%.2f" text-anchor="end">%s</text>'
                   % (LBL, ty, e(truncate(label, 27))))
        if v != v:
            out.append('<text class="val muted" x="%.2f" y="%.2f">no value</text>' % (zero_x + 8, ty))
            continue
        text = fmt(v)
        tip = build_tip(text, label, "%s rows" % "{:,}".format(base))
        if vmin >= 0:
            w = max((x1 - x0) * (v / span) if span else 0.0, MIN_BAR_W)
            out.append('<path class="bar" d="%s" data-tip="%s" tabindex="0"/>'
                       % (bar_path(x0, y, w, BAR, 4), attr(tip)))
            out.append('<text class="val" x="%.2f" y="%.2f">%s</text>' % (x0 + w + 8, ty, e(text)))
        else:
            w = max((x1 - x0) * (abs(v) / span), MIN_BAR_W)
            bx = zero_x if v >= 0 else zero_x - w
            out.append('<path class="bar" d="%s" data-tip="%s" tabindex="0"/>'
                       % (bar_path(bx, y, w, BAR, 4, round_left=(v < 0)), attr(tip)))
            # a value label that would land on top of the category label goes to the
            # other end of the bar instead; overlapping text reads as one smear
            lab_w = 6.6 * text_width(text)
            if v >= 0 or (bx - 8 - lab_w) < (LBL + 8):
                tx, anchor = bx + w + 8, "start"
            else:
                tx, anchor = bx - 8, "end"
            out.append('<text class="val" x="%.2f" y="%.2f" text-anchor="%s">%s</text>'
                       % (tx, ty, anchor, e(text)))
    out.append("</svg>")
    return "".join(out)


def share_svg(segments, total, fmt):
    """segments: list of (label, value, base_n). One horizontal part-to-whole bar.

    No text is drawn inside a segment: an interior segment has no free end, and a
    label that does not fit would be clipped. The share and the base ride the
    legend underneath instead, where both stay legible in light and dark.
    """
    W, H = 760, 40
    x0, x1 = 2, W - 2
    BAR_H, GAPW = 26, 2
    span = x1 - x0 - GAPW * max(0, len(segments) - 1)
    out = [svg_open(W, H, "Share of total")]
    x = float(x0)
    for i, (label, v, base) in enumerate(segments):
        frac = (v / total) if total else 0.0
        w = span * frac
        colour = "var(--series-%d)" % (i + 1) if i < len(SERIES_LIGHT) and not label.startswith("Other") else "var(--ink-muted)"
        tip = build_tip("%s \u00b7 %.1f%% of total" % (fmt(v), frac * 100), label,
                        "%s rows" % "{:,}".format(base))
        d = bar_path(x, 7, w, BAR_H, 4, round_left=(i == 0), round_right=(i == len(segments) - 1))
        out.append('<path class="seg" d="%s" style="fill:%s" data-tip="%s" tabindex="0"/>'
                   % (d, colour, attr(tip)))
        x += w + GAPW
    out.append("</svg>")
    return "".join(out)


# --------------------------------------------------------------------------
# config validation
# --------------------------------------------------------------------------

def require(cond, msg):
    if not cond:
        die(msg)


def validate_config(cfg, df, allow_ids=False):
    require(isinstance(cfg, dict), "the config file must contain a single JSON object")
    for key in ("title", "decision"):
        require(isinstance(cfg.get(key), str) and cfg[key].strip(), "config is missing a non-empty '%s'" % key)
    require(len(cfg["decision"].strip()) >= 15,
            "config 'decision' is too short to be a real decision. Ask the user what this dashboard decides, "
            "in one sentence, and put their sentence there. This skill refuses to build without it.")
    require(isinstance(cfg.get("headline"), list) and cfg["headline"],
            "config needs a 'headline' list with at least one figure")
    require(isinstance(cfg.get("charts"), list) and cfg["charts"],
            "config needs a 'charts' list with at least one chart")
    require(len(cfg["headline"]) <= 4, "keep 'headline' to at most 4 figures. More than four stops being a headline.")
    require(len(cfg["charts"]) <= 4, "keep 'charts' to at most 4. A dashboard nobody reads is one with twelve charts.")

    # closed enums. An unrecognised 'format' used to drop the currency symbol in silence,
    # and a string 'decimals' used to raise a raw traceback out of str.format.
    for scope, items in (("headline", cfg["headline"]), ("chart", cfg["charts"])):
        for it in items:
            require(isinstance(it, dict), "every entry in '%s' must be a JSON object" % scope)
            f = it.get("format", "number")
            require(f in FORMATS, "%s '%s' has format '%s'; allowed: %s"
                    % (scope, it.get("label"), f, ", ".join(FORMATS)))
            d = it.get("decimals")
            require(d is None or (isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6),
                    "%s '%s' has decimals %r; give a whole number 0 to 6, or leave it out."
                    % (scope, it.get("label"), d))
    require(cfg.get("notes") is None or (isinstance(cfg["notes"], list) and all(isinstance(n, str) for n in cfg["notes"])),
            "'notes' must be a LIST of sentences, for example [\"Credit notes are excluded.\"] - not a bare "
            "string, which renders as one bullet per letter.")
    require(cfg.get("currency_symbol") is None or isinstance(cfg.get("currency_symbol"), str),
            "'currency_symbol' must be a string such as \"$\" or \"£\".")
    require(cfg.get("dayfirst") is None or isinstance(cfg.get("dayfirst"), bool),
            "'dayfirst' must be true or false: true for a dd/mm/yyyy export (UK, EU, Australia, India), false "
            "for mm/dd/yyyy. Leave it out and the day order is read from the column itself.")
    require(cfg.get("title") is None or len(cfg["title"]) <= 200, "'title' is over 200 characters; it is a heading, not a paragraph.")

    cols = set(df.columns)
    nums = set(numeric_columns(df))

    def check_col(name, where, need_numeric=False):
        require(name in cols, "column '%s' referenced by %s is not in the file. Columns are: %s"
                % (name, where, ", ".join(list(df.columns)[:20])))
        if need_numeric:
            require(name in nums, "column '%s' referenced by %s is not numeric, so it cannot be summed or averaged. "
                                  "Numeric columns in this file: %s"
                    % (name, where, ", ".join(sorted(nums)) or "NONE"))

    for i, h in enumerate(cfg["headline"]):
        require(isinstance(h, dict) and h.get("label"), "headline %d needs a 'label'" % (i + 1))
        agg = h.get("agg", "sum")
        require(agg in AGGS, "headline '%s' has agg '%s'; allowed: %s" % (h["label"], agg, ", ".join(sorted(AGGS))))
        if agg not in ("count",):
            # The two keys are not interchangeable and nothing about the shape of a config says
            # which is which, so the refusal names the swap rather than restating the rule.
            require(h.get("column"),
                    ("headline '%s' with agg '%s' names its column with \"column\", not \"value\": rename "
                     "\"value\": \"%s\" to \"column\": \"%s\". A headline tile uses \"column\"; a chart uses "
                     "\"value\"." % (h["label"], agg, h["value"], h["value"])) if h.get("value") else
                    ("headline '%s' with agg '%s' needs a \"column\" naming the column to aggregate, for "
                     "example \"column\": \"amount\". Only agg \"count\" works without one, because it counts "
                     "rows rather than a column. (A chart names the same thing \"value\".)"
                     % (h["label"], agg)))
            check_col(h["column"], "headline '%s'" % h["label"],
                      need_numeric=agg in ("sum", "mean", "median", "min", "max"))

    for i, c in enumerate(cfg["charts"]):
        require(isinstance(c, dict), "chart %d must be an object" % (i + 1))
        kind = c.get("type")
        require(kind in ("line", "bar", "share"),
                "chart %d has type '%s'; allowed: line, bar, share" % (i + 1, kind))
        require(isinstance(c.get("label"), str) and c["label"].strip(), "chart %d needs a 'label'" % (i + 1))
        require(isinstance(c.get("caveat"), str) and len(c.get("caveat", "").strip()) >= 15,
                "chart '%s' has no 'caveat'. Every chart states in one sentence what it could mislead about "
                "(truncated axis, small base, partial period, cherry-picked range). This is not optional."
                % c.get("label", i + 1))
        agg = c.get("agg", "sum")
        require(agg in AGGS, "chart '%s' has agg '%s'; allowed: %s" % (c["label"], agg, ", ".join(sorted(AGGS))))
        if agg != "count":
            require(c.get("value"),
                    ("chart '%s' with agg '%s' names its column with \"value\", not \"column\": rename "
                     "\"column\": \"%s\" to \"value\": \"%s\". A chart uses \"value\"; a headline tile uses "
                     "\"column\"." % (c["label"], agg, c["column"], c["column"])) if c.get("column") else
                    ("chart '%s' with agg '%s' needs a \"value\" naming the column to aggregate, for example "
                     "\"value\": \"amount\". Only agg \"count\" works without one, because it counts rows "
                     "rather than a column. (A headline tile names the same thing \"column\".)"
                     % (c["label"], agg)))
            check_col(c["value"], "chart '%s'" % c["label"], need_numeric=agg in ("sum", "mean", "median", "min", "max"))
        if kind == "line":
            require(cfg.get("date_column"), "chart '%s' is a line chart, so the config needs a 'date_column'" % c["label"])
        if kind in ("bar", "share"):
            require(c.get("group_by"), "chart '%s' needs a 'group_by' column" % c["label"])
            check_col(c["group_by"], "chart '%s'" % c["label"])
        if kind == "share":
            # The same rule as the folded "Other" bucket, and for the same reason - it only
            # escaped that refusal because there were few enough categories not to fold. A
            # share is a part of a total, and a total of means is not a total of anything.
            require(agg in ADDITIVE_AGGS,
                    "chart '%s' is a share chart with agg '%s'. A part-to-whole bar divides a total, and a total "
                    "of %ss is not one - you would be summing averages and drawing segments of a number nothing "
                    "in the business has. Use agg 'sum' or 'count', or make it a bar chart."
                    % (c["label"], agg, agg))
        mc = c.get("max_categories")
        if mc is not None:
            require(kind == "bar", "chart '%s': 'max_categories' is a bar-chart field. A share bar past %d segments "
                                   "stops being readable; use a bar chart." % (c["label"], MAX_SHARE_SEGMENTS))
            require(isinstance(mc, int) and not isinstance(mc, bool) and 3 <= mc <= MAX_BARS_HARD,
                    "chart '%s' has max_categories %r; give a whole number 3 to %d. Past %d bars the form is a "
                    "table, not a chart." % (c["label"], mc, MAX_BARS_HARD, MAX_BARS_HARD))
        if c.get("series_by"):
            check_col(c["series_by"], "chart '%s' series_by" % c["label"])

    if cfg.get("date_column"):
        check_col(cfg["date_column"], "date_column")
    if cfg.get("row_notes") is not None:
        require(isinstance(cfg["row_notes"], str), "'row_notes' must be the name of one column, as a string")
        check_col(cfg["row_notes"], "row_notes")
    bm = cfg.get("blank_means")
    if bm is not None:
        require(isinstance(bm, dict) and all(isinstance(k, str) and isinstance(v, str) and v.strip()
                                             for k, v in bm.items()),
                "'blank_means' must be an object of column name to a sentence saying what a blank means there, "
                "for example {\"close_date\": \"requests that are still open have no close date\"}.")
        for k in bm:
            check_col(k, "blank_means")

    used = set()
    for h in cfg["headline"]:
        if h.get("column"):
            used.add(h["column"])
    for c in cfg["charts"]:
        for k in ("value", "group_by", "series_by"):
            if c.get(k):
                used.add(c[k])
    if cfg.get("date_column"):
        used.add(cfg["date_column"])
    if cfg.get("row_notes"):
        used.add(cfg["row_notes"])          # printed on the page, so it is scanned like any other
    if cfg.get("filter", {}).get("column"):
        used.add(cfg["filter"]["column"])

    if not allow_ids:
        for col in sorted(used):
            scan_column_for_identifiers(col, df[col])
    return used


def scan_column_for_identifiers(col, series):
    """Refuse to build over a column that carries identifiers.

    Column NAME words first, then the values themselves. The value scan reads a sample
    spread over the WHOLE column, not the first 400 rows: an export that is redacted at
    the top and live at the bottom is the normal shape of a partial redaction.
    """
    low = str(col).lower()
    for word in PII_COLUMN_WORDS:
        if word in low:
            die("column '%s' looks like a personal identifier and this dashboard is meant to be sent to "
                "someone. Group by a non-identifying column, or re-run with --allow-identifiers if you have "
                "confirmed with the user, in writing, that it is safe to send." % col)
    s = series.dropna().astype("string")
    if not len(s):
        return
    if coerce_numeric(s).notna().mean() > 0.8:
        return                                  # a numeric column; amounts are not identifiers
    if coerce_dates(s).notna().mean() > 0.8:
        return                                  # a date column; timestamps are not identifiers
    if len(s) > PII_SAMPLE:
        s = s.sample(PII_SAMPLE, random_state=0)
    vals = s.tolist()
    n = len(vals)

    # Emails are absolute, not proportional: three live addresses in a forwarded file is
    # three too many, whether they are 100% of the column or 2% of it.
    emails = {v for v in vals if EMAIL_RE.search(v)}
    if len(emails) >= 3 or len(emails) / n > 0.02:
        die("column '%s' contains email addresses (%d distinct in a sample of %d rows spread over the whole "
            "column) and this file is built to be forwarded. Bucket it, or re-run with --allow-identifiers "
            "once the user has confirmed it is safe to send." % (col, len(emails), n))
    phones = {v for v in vals if looks_like_phone(v)}
    if len(phones) >= 3 and sum(1 for v in vals if looks_like_phone(v)) / n > 0.1:
        die("column '%s' contains telephone numbers (%d distinct in a sample of %d rows) and this file is "
            "built to be forwarded. Bucket it, or re-run with --allow-identifiers once the user has "
            "confirmed it is safe to send." % (col, len(phones), n))

    # Mostly two-part capitalised names that are not place names, over more distinct
    # values than any real category column has: that is a list of people.
    named = [v for v in vals if looks_like_person_name(v)]
    if len(named) / n >= 0.5 and len(set(named)) >= 20:
        die("column '%s' looks like a list of personal names (%d distinct values in a sample of %d rows) and "
            "this file is built to be forwarded. Bucket it into a non-identifying category, or re-run with "
            "--allow-identifiers once the user has confirmed it is safe to send." % (col, len(set(named)), n))


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------

# The banner is read top down and often only the first line is read at all. Rows that are
# missing from the totals, and marks that are older than the date stamped on the page, are
# the two findings that change what a number means; they lead.
FINDING_RANK = {
    "Not the whole file": 0,
    "Marks older than the as-of date": 1,
    "Dates after today": 2,
    "Ambiguous decimal mark": 3,
    "Ambiguous date order": 4,
    "Unreadable dates": 5,
    "Missing dates": 6,
    "Duplicated rows": 7,
    "Gaps in the date range": 8,
    "Values that are not numbers": 9,
    "Missing values": 10,
    "Percentages that are not scaled": 11,
    "Inconsistent labels": 12,
    "Blanks that are expected": 13,
}


def weight_column(cfg):
    """The column that says how much a row is worth, so staleness can be reported by value.

    A count of stale rows hides the case this exists for: two positions out of thirty-four
    carrying a quarter of the money.
    """
    for h in cfg.get("headline", []):
        if h.get("agg", "sum") == "sum" and h.get("column"):
            return h["column"]
    for c in cfg.get("charts", []):
        if c.get("agg", "sum") == "sum" and c.get("value"):
            return c["value"]
    return None


def staleness_by_value(work, as_of, wcol, symbol="$"):
    """Split the rows by how old their date is against the as-of date, weighted by value.

    Falls back to counting rows when there is no summable column, and says which it used.
    """
    if "__date" not in work.columns:
        return None
    d = work["__date"]
    weights = None
    if wcol is not None and wcol in work.columns:
        w = coerce_numeric(work[wcol]).fillna(0.0)
        if float(w.sum()) > 0:
            weights = w
    if weights is None:
        wcol = None
        weights = pd.Series(1.0, index=work.index)
    as_of_ts = pd.Timestamp(as_of)
    cut = as_of_ts - pd.Timedelta(days=STALE_DAYS)
    masks = {
        "undated": d.isna(),
        "older": d.notna() & (d < cut),
        "recent": d.notna() & (d < as_of_ts) & (d >= cut),
        "on_date": d.notna() & (d >= as_of_ts),
    }
    total = float(weights.sum())
    out = {k: (int(m.sum()), float(weights[m].sum())) for k, m in masks.items()}
    off_rows = sum(out[k][0] for k in ("undated", "older", "recent"))
    off_value = sum(out[k][1] for k in ("undated", "older", "recent"))
    fmt = ((lambda v: fmt_value(v, "currency", None, symbol)) if wcol is not None
           else (lambda v: "%s rows" % "{:,}".format(int(round(v)))))
    out.update({
        "column": wcol, "total": total, "fmt": fmt,
        "off_date_rows": off_rows, "off_date_value": off_value,
        "off_date_share": (off_value / total) if total else 0.0,
        "on_date_share": (out["on_date"][1] / total) if total else 0.0,
        "label": wcol or "rows",
    })
    on = 100.0 * out["on_date_share"]
    off = 100.0 * out["off_date_share"]
    out["stamp_phrase"] = (("%.0f%% of %s carries that date" % (on, wcol)) if wcol
                           else ("%.0f%% of rows carry that date" % on))
    out["footer_phrase"] = ((("%.0f%% of %s is marked on that date; %.0f%% is marked earlier or carries no date"
                              % (on, wcol, off)) if wcol
                             else ("%.0f%% of rows are marked on that date; %.0f%% are marked earlier or carry no "
                                   "date" % (on, off))))
    return out


def build(cfg, df, src_path, out_path, allow_ids=False, quiet=False, sheet_used=None):
    check_out_path(out_path, src_path)
    used_cols = validate_config(cfg, df, allow_ids=allow_ids)
    rows_read = int(df.shape[0])
    findings = []

    dupes = int(df.duplicated().sum())
    if dupes:
        findings.append(("Duplicated rows", "%d rows in this file are exact duplicates of another row. They are "
                                            "counted once each here, so every total includes them." % dupes))

    work = df.copy()
    rows_dropped_dates = 0
    date_col = cfg.get("date_column")
    note_col = cfg.get("row_notes")
    freq = cfg.get("period", "M")
    if freq not in ("D", "W", "M", "Q", "Y"):
        die("'period' must be one of D, W, M, Q, Y; got '%s'" % freq)

    # A date column is a row filter only for a chart that plots time. Deleting rows for a
    # date nothing draws is how a total silently becomes a subtotal: the hero figure loses
    # the undated positions, the header says "34 rows read, 30 used", and the number is
    # still presented as the whole file. Undated rows keep their place in every figure
    # unless a line chart genuinely cannot place them.
    needs_time = any(c.get("type") in TIME_CHART_TYPES for c in cfg.get("charts", []))
    if date_col:
        # Day order is decided per column, the way the decimal mark is, and "dayfirst" in the
        # config overrides it. Where the column is genuinely undecidable - every value of the
        # form 01/07/2026 with both parts 12 or under - it is read month-first and the banner
        # says so, because a silently transposed date is the failure this skill opens by naming.
        day_order = cfg.get("dayfirst")
        if day_order is None:
            day_order = detect_dayfirst(work[date_col])
            if day_order is None:
                findings.append(("Ambiguous date order",
                                 "Every date in '%s' is written as one number over another (01/07/2026) with "
                                 "both parts 12 or under, so nothing in the file says whether it is day-first "
                                 "(UK, EU, Australia, India) or month-first (US). It is read here as "
                                 "month-first, which puts every row in the wrong month if it is not. Ask "
                                 "whoever sent the file, and set \"dayfirst\": true or false in the config."
                                 % date_col))
        parsed = coerce_dates(work[date_col], dayfirst=day_order)
        good = int(parsed.notna().sum())
        if good == 0:
            die("date column '%s' has no values that parse as dates. Sample: %s"
                % (date_col, " | ".join(work[date_col].dropna().astype('string').head(3).tolist())))
        if needs_time and good < 0.5 * rows_read:
            die("date column '%s': only %d of %d values parse as dates, and this config has a chart that plots "
                "time, so the rest cannot be placed on it. Fix the export, name a different column, or drop the "
                "time chart and leave the dates out of the config."
                % (date_col, good, rows_read))
        work = work.assign(__date=parsed)
        rows_dropped_dates = int(parsed.isna().sum())
        if rows_dropped_dates and needs_time:
            work = work[work["__date"].notna()]
            findings.append(("Unreadable dates",
                             "%d of %d rows have a '%s' value that is not a date. This dashboard has a chart that "
                             "plots time, so those rows are excluded from every figure on this page, not only from "
                             "that chart." % (rows_dropped_dates, rows_read, date_col)))
        elif rows_dropped_dates:
            findings.append(("Missing dates",
                             "%d of %d rows have no usable '%s'. They are INCLUDED in every total and every chart "
                             "on this page; only their date is unknown, and no chart here plots time."
                             % (rows_dropped_dates, rows_read, date_col)))

    filt = cfg.get("filter")
    filter_note = None
    rows_dropped_filter = 0
    if filt:
        col = filt.get("column")
        require(col in work.columns, "filter column '%s' is not in the file" % col)
        vals = filt.get("equals")
        require(isinstance(vals, list) and vals, "filter needs an 'equals' list of values to keep")
        before = int(work.shape[0])
        keep = work[col].astype("string").map(filter_key).isin([filter_key(v) for v in vals])
        work = work[keep]
        if work.shape[0] == 0:
            die("the filter %s in %s removed every row. Nothing is left to chart. Check the spelling against the "
                "values actually in the file (run --profile)." % (vals, col))
        rows_dropped_filter = before - int(work.shape[0])
        filter_note = "Filtered to %s in %s: %d of %d rows kept." % (
            ", ".join(str(v) for v in vals), col, int(work.shape[0]), before)

    rows_used = int(work.shape[0])
    if rows_used == 0:
        die("no rows left after cleaning. Nothing to chart.")

    # ---- rows that are in the file but not in the figures.
    # A total computed over a subset is a subtotal, and the page has to say so where the
    # number is, not only in a row count nobody reads as a warning. This finding leads the
    # banner and the tiles carry the same sentence.
    excluded_rows = rows_read - rows_used
    excluded_note = None
    if excluded_rows:
        dropped = df.loc[df.index.difference(work.index)]
        why = []
        if rows_dropped_dates and needs_time:
            why.append("%d have no usable '%s' and this dashboard plots time" % (rows_dropped_dates, date_col))
        if rows_dropped_filter:
            why.append("%d were removed by the filter on '%s'" % (rows_dropped_filter, filt.get("column")))
        weights = []
        for h in cfg["headline"]:
            if h.get("agg", "sum") == "sum" and h.get("column") and h["column"] not in [w[0] for w in weights]:
                lost = float(coerce_numeric(dropped[h["column"]]).dropna().sum())
                if lost:
                    weights.append((h["column"], lost, h.get("format", "number"), h.get("decimals")))
        lost_txt = "".join(
            " The excluded rows hold %s of %s, which is not in any figure above."
            % (fmt_value(v, k, d, cfg.get("currency_symbol", "$")), c) for c, v, k, d in weights[:2])
        excluded_note = ("%d of %d rows are not in the figures on this page (%s). Every number here is over %d "
                         "rows, so it is a subtotal of this file and not the whole of it.%s"
                         % (excluded_rows, rows_read, "; ".join(why) or "see the footer", rows_used, lost_txt))
        findings.append(("Not the whole file", excluded_note))

    blank_means = cfg.get("blank_means") or {}
    for col in sorted(used_cols):
        if col in (date_col, note_col):
            continue
        miss = int(work[col].isna().sum())
        if miss:
            # every rate above zero, not just above 1%: nine blank rows in a thousand is
            # still nine rows missing from the total, and nothing else on the page says so
            pct = 100.0 * miss / rows_used
            pct_txt = ("%.1f%%" % pct) if pct < 1 else ("%.0f%%" % pct)
            if col in blank_means:
                # a blank that means something is not a defect. Saying so here, beside the
                # count, is what stops the banner crying wolf and being skipped.
                findings.append(("Blanks that are expected",
                                 "%s is empty on %d of %d rows (%s), and that is expected: %s. Those rows are "
                                 "left out of any figure that uses that column."
                                 % (col, miss, rows_used, pct_txt, blank_means[col].rstrip("."))))
            else:
                findings.append(("Missing values",
                                 "%s is empty on %d of %d rows (%s). Those rows are left out of any figure that "
                                 "uses that column, so totals and averages are over a smaller base than the row "
                                 "count." % (col, miss, rows_used, pct_txt)))

    # the columns a numeric aggregation is actually applied to, which is where a value that
    # is not a number matters. A category column full of words is not a defect.
    numeric_cols_used, percent_cols_used = set(), {}
    for scope_items in (cfg["headline"], cfg["charts"]):
        for it in scope_items:
            col = it.get("column") or it.get("value")
            if col and it.get("agg", "sum") in ("sum", "mean", "median", "min", "max"):
                numeric_cols_used.add(col)
                if it.get("format") == "percent":
                    percent_cols_used.setdefault(col, []).append(str(it.get("label")))

    # ---- filled cells that are not numbers.
    # These are not blanks, so the loop above cannot see them, and coerce_numeric drops them
    # from every sum, mean and median without a word. Measured on a 200-row order file with 20
    # rows reading "pending": "$89,134 (sum of amount over 180 rows)" printed under a header
    # saying "rows read 200, rows used 200" and a console line saying the banner was off. Only
    # "N/A" was ever caught, and only because pandas reads it as blank.
    for col in sorted(numeric_cols_used):
        junk = work[col].notna() & coerce_numeric(work[col]).isna()
        n_junk = int(junk.sum())
        if n_junk:
            seen = []
            for v in work.loc[junk, col].astype("string").tolist():
                t = re.sub(r"\s+", " ", str(v)).strip()
                if t and t not in seen:
                    seen.append(t)
            shown = ", ".join("'%s'" % t for t in seen[:4])
            if len(seen) > 4:
                shown += " and %d more" % (len(seen) - 4)
            findings.append(("Values that are not numbers",
                             "%s is filled on %d of %d rows with something that is not a number (%s). Those "
                             "rows are not blank, so nothing counts them as missing, and they are left out of "
                             "every sum, mean and median over this column: the figures here rest on %d rows, "
                             "not %d." % (col, n_junk, rows_used, shown, rows_used - n_junk, rows_used)))

    # ---- a column whose own marks cannot say whether they are thousands or decimals.
    # Every figure over it is either right or a thousand times out, and the page cannot tell
    # which. The reader is the only one who can, so the sentence goes where they will see it
    # rather than being settled by a coin toss inside the parser.
    for col in sorted(numeric_cols_used):
        _mark, mark_note = decimal_mark_report(work[col], source_text_column(df, col, work.index))
        if mark_note:
            findings.append(("Ambiguous decimal mark", "%s: %s" % (col, mark_note)))

    # ---- a percentage column that arrived as a proportion.
    # This builder cannot do arithmetic between columns, so it tells the user to compute the
    # rate in the export first - and =b2/a2 gives 0.42. fmt_value prints the number as it
    # stands and adds a % sign, so that lands on the page as "0.4%": a hundredfold
    # understatement that reads as entirely plausible on a conversion-rate tile.
    for col in sorted(percent_cols_used):
        vals = coerce_numeric(work[col]).dropna()
        if len(vals) >= 3 and float(vals.min()) >= 0.0 and 0.0 < float(vals.max()) <= 1.0:
            findings.append(("Percentages that are not scaled",
                             "%s is formatted as a percentage on this page (%s) and every value in it sits "
                             "between 0 and 1; the largest is %s. This page prints the number as it stands and "
                             "adds a %% sign, so 0.42 renders as 0.4%%, not 42%%. If these are proportions, "
                             "multiply the column by 100 in the export before this file goes anywhere."
                             % (col, ", ".join("'%s'" % lab for lab in percent_cols_used[col]),
                                "%g" % float(vals.max()))))

    for col in sorted(used_cols):
        if col in (date_col, note_col) or pd.api.types.is_numeric_dtype(work[col]):
            continue
        variants = {}
        for raw in work[col].dropna().astype("string").unique().tolist():
            variants.setdefault(norm_key(raw), []).append(raw)
        clashes = {k: sorted(v) for k, v in variants.items() if len(v) > 1}
        if clashes:
            shown = "; ".join(" / ".join("'%s'" % x for x in v[:4]) for v in list(clashes.values())[:3])
            findings.append(("Inconsistent labels",
                             "%s has values that differ only by capitalisation or spacing (%s). They are shown here "
                             "as separate categories, exactly as they appear in the file." % (col, shown)))

    as_of = cfg.get("as_of")
    if as_of is not None:
        # an as-of date is the one line on the page a forwarded file is read against.
        # It is never allowed to be a number, a list, or a date the file contradicts.
        if not isinstance(as_of, str):
            die("'as_of' must be an ISO date string like \"2026-06-30\"; got %r." % (as_of,))
        try:
            as_of_d = date.fromisoformat(as_of.strip())
        except ValueError:
            die("'as_of' is not an ISO date: %r. Use YYYY-MM-DD." % as_of)
        if as_of_d > date.today():
            die("'as_of' is %s, which is in the future. A dashboard cannot be current to a date that has not "
                "happened." % as_of)
        as_of = as_of_d.isoformat()
    if date_col:
        dated = work["__date"].dropna()
        # Computed once, here, because two separate decisions turn on it: whether a gap
        # between periods is a finding, and whether the staleness banner applies at all.
        # They were previously decided by two different tests, which is how a billing log
        # ended up with no gap finding and a staleness banner at the same time -- the two
        # verdicts a file can least afford to have disagree.
        snapshot_like = snapshot_shaped(dated)
        dmax = dated.max() if len(dated) else None
        dmin = dated.min() if len(dated) else None
        # The future-date refusal above only ever saw an as_of written in the config, so the
        # guarantee did not hold on the path most files take. One typo'd row - 2027-03-15 in a
        # file of August rows - became the page's as-of date, and the header and the footer both
        # claimed the file was current to a date seven months after the build, with nothing on
        # the page saying otherwise. The date the builder derives is taken from the newest row
        # that has actually happened, and the rows dated later are named in the banner instead.
        future = dated[dated.dt.date > date.today()]
        settled = dated[dated.dt.date <= date.today()]
        newest = settled.max() if len(settled) else None
        if len(future):
            findings.append(("Dates after today",
                             "%d of %d rows carry a '%s' later than today; the latest is %s. A date that has "
                             "not happened yet is a typo or a placeholder, not a measurement. Those rows are "
                             "still counted in every figure on this page, and the as-of date is taken from the "
                             "newest row that is not in the future."
                             % (int(len(future)), rows_used, date_col, future.max().date().isoformat())))
        if dmax is not None:
            if as_of and newest is not None and date.fromisoformat(as_of) < newest.date():
                die("'as_of' is %s but the file contains rows up to %s. An as-of date earlier than the newest row in "
                    "the file makes the header lie to every person it is forwarded to. Set it to %s or later."
                    % (as_of, newest.date(), newest.date()))
            if not as_of:
                if newest is None:
                    die("every value in date column '%s' is dated after today (%s to %s), so there is no date this "
                        "export can honestly be current to. Fix the dates in the export, or set 'as_of' in the "
                        "config to the date the file is really current to."
                        % (date_col, dmin.date(), dmax.date()))
                as_of = newest.date().isoformat()
        # A gap between periods is a fact about an event log, whether or not anybody
        # plotted a line. On a holdings snapshot, where the date is an as-of mark rather
        # than an event time, "7 months with no rows" is not a finding and reporting it
        # invites a line chart of valuation dates -- so the snapshot shape suppresses it,
        # and nothing else does. Gating on needs_time instead meant a monthly log charted
        # as bars lost its missing month, which is the finding that file exists to
        # surface.
        if (needs_time or not snapshot_like) and dmax is not None:
            periods_all = dated.dt.to_period(freq)
            full = pd.period_range(periods_all.min(), periods_all.max(), freq=freq)
            present = set(periods_all.unique())
            gaps = [str(p) for p in full if p not in present]
            if gaps:
                # The consequence differs with the form on the page, and naming the wrong
                # one reads as boilerplate. A line chart shows the gap; a bar chart hides
                # it completely, which is the more dangerous case and the one that used to
                # go unreported.
                effect = ("The line is broken at each of them rather than drawn across, and the table says "
                          "'no rows'." if needs_time else
                          "Nothing on this page shows that absence: every figure here is a total across whatever "
                          "rows exist, so a period with no rows simply contributes nothing and looks like it was "
                          "never expected.")
                findings.append(("Gaps in the date range",
                                 "%d period(s) between %s and %s have no rows at all (%s). %s A missing period is "
                                 "not a zero and it is not a level that held -- it is a period this file says "
                                 "nothing about, and whether that is a closed month or a failed export is not "
                                 "something the file can answer."
                                 % (len(gaps), dmin.date().isoformat(), dmax.date().isoformat(),
                                    ", ".join(gaps[:6]), effect)))
    if not as_of:
        die("no 'as_of' date in the config and no date_column to take one from. A dashboard without an as-of date is "
            "not sendable. Ask what date this export is current to.")

    symbol = cfg.get("currency_symbol", "$")

    # ---- how much of the VALUE actually carries the as-of date.
    # "Data as of 30 June" over a file where half the dollars are marked in March, or at
    # cost three years ago, is a claim of currency the file does not support. Emptiness by
    # count is not the data-quality story on a valuation file; staleness by value is.
    # Only for a snapshot. In an event log every row has its own date by construction and
    # a June invoice is not a stale mark; in a holdings file the date says when somebody
    # last valued a thing that still exists, and the header date is the only date the
    # reader ever sees. Snapshot shape: no chart plots time, and the dates either sit on
    # period ends or repeat across many rows.
    stale = None
    if date_col and not needs_time and snapshot_like:
        stale = staleness_by_value(work, as_of, weight_column(cfg), symbol)
    if stale and stale["off_date_share"] > STALE_TRIGGER:
        by_value = stale["column"] is not None
        bits = []
        for key, words in (("older", "dated more than %d days before it" % STALE_DAYS),
                           ("recent", "dated earlier but within %d days" % STALE_DAYS),
                           ("undated", "carrying no date at all")):
            n, val = stale[key]
            if n:
                bits.append(("%s across %d row%s %s" % (stale["fmt"](val), n, "" if n == 1 else "s", words))
                            if by_value else ("%d %s" % (n, words)))
        as_of_pretty = datetime.fromisoformat(as_of).strftime("%d %B %Y").lstrip("0")
        if by_value:
            detail = ("%d of %d rows, %s of %s (%.0f%%) do not carry the as-of date %s: %s."
                      % (stale["off_date_rows"], rows_used, stale["fmt"](stale["off_date_value"]),
                         stale["fmt"](stale["total"]), 100.0 * stale["off_date_share"], as_of_pretty,
                         "; ".join(bits)))
        else:
            detail = ("%d of %d rows (%.0f%%) do not carry the as-of date %s: %s. Nothing in this config can be "
                      "summed, so this is counted in rows rather than weighted by value, and two rows can be most "
                      "of the money."
                      % (stale["off_date_rows"], rows_used, 100.0 * stale["off_date_share"], as_of_pretty,
                         "; ".join(bits)))
        findings.append(("Marks older than the as-of date",
                         detail + " The date in the header is the date of this report, not the date of those "
                                  "marks."))
    else:
        stale = None

    findings.sort(key=lambda f: FINDING_RANK.get(f[0], 50))

    # ---- headline figures
    tiles = []
    for h in cfg["headline"]:
        agg = h.get("agg", "sum")
        col = h.get("column")
        if agg == "count":
            value = float(rows_used)
            base = rows_used
        else:
            series = coerce_numeric(work[col]) if agg in ("sum", "mean", "median", "min", "max") else work[col]
            base = int(series.notna().sum())
            value = apply_agg(series, agg)
        kind = h.get("format", "number")
        # a figure computed over part of the file says so on its own face. The row count
        # under a tile is read as provenance; this sentence is read as a limit.
        partial = ("Not the whole file: %d of %d rows" % (rows_used, rows_read)) if excluded_rows else None
        asof_note = None
        if stale and col and col == stale["column"] and agg == "sum":
            asof_note = ("%.0f%% of this carries the as-of date; the rest is marked earlier or undated"
                         % (100.0 * stale["on_date_share"]))
        tiles.append({
            "label": h["label"], "value": value, "format": kind,
            "decimals": h.get("decimals"),
            "display": fmt_value(value, kind, h.get("decimals"), symbol, compact=True),
            "exact": fmt_value(value, kind, h.get("decimals"), symbol, compact=False),
            "base": base, "partial": partial, "asof_note": asof_note,
            "trace": "%s of %s over %d rows" % (agg.replace("_", " "), col or "rows", base),
        })

    # ---- charts
    charts = []
    for c in cfg["charts"]:
        kind = c["type"]
        agg = c.get("agg", "sum")
        vcol = c.get("value")
        fmt_kind = c.get("format", "number")

        def fmt(v, compact=False, _k=fmt_kind, _d=c.get("decimals")):
            return fmt_value(v, _k, _d, symbol, compact=compact)

        if kind == "line":
            per = work["__date"].dt.to_period(freq)
            frame = work.assign(__p=per)
            scol = c.get("series_by")
            full = pd.period_range(per.min(), per.max(), freq=freq)
            periods = list(full)
            if len(periods) > MAX_PERIODS:
                die("chart '%s' with period '%s' produces %d points between %s and %s. A line with more than %d "
                    "points is unreadable and the hover targets sit on top of each other. Use period 'W', 'M', 'Q' "
                    "or 'Y', or filter to a shorter window."
                    % (c["label"], freq, len(periods), periods[0], periods[-1], MAX_PERIODS))
            table_head = ["Period"]
            series = []
            if scol:
                # rank the series by how big they actually are. Ranking a count by the SUM
                # of row indices ranks by where rows sit in the file, which is not a fact
                # about the business.
                totals = {}
                for key, grp in frame.groupby(frame[scol].astype("string").fillna("(blank)"), dropna=False):
                    if agg == "count":
                        totals[key] = float(grp.shape[0])
                    elif agg == "count_distinct":
                        totals[key] = float(grp[vcol].nunique(dropna=True))
                    else:
                        val = apply_agg(coerce_numeric(grp[vcol]), agg)
                        totals[key] = abs(val) if val == val else float("nan")
                head, folded = fold_tail(list(totals.items()), MAX_LINE_SERIES,
                                         agg=agg, where="chart '%s'" % c["label"], combine=False)
                keep_names = [k for k, _ in head if not str(k).startswith("Other (")]
                mapped = frame[scol].astype("string").fillna("(blank)")
                mapped = mapped.where(mapped.isin(keep_names), "Other (%d more)" % folded if folded else mapped)
                frame = frame.assign(__s=mapped)
                names = keep_names + (["Other (%d more)" % folded] if folded else [])
            else:
                frame = frame.assign(__s=c.get("series_label", "All rows"))
                names = [c.get("series_label", "All rows")]

            table_rows = []
            grid = {}
            for name in names:
                sub = frame[frame["__s"] == name]
                vals = []
                for p in periods:
                    part = sub[sub["__p"] == p]
                    if part.empty:
                        vals.append(float("nan"))
                    else:
                        vals.append(apply_agg(agg_series(part, vcol, agg), agg))
                grid[name] = vals
            for i, name in enumerate(names):
                ci = None if str(name).startswith("Other (") else i
                series.append((name, ci, grid[name]))
            table_head += [str(n) for n in names]
            for i, p in enumerate(periods):
                table_rows.append([period_label(p, freq)] + [
                    (fmt(grid[n][i]) if grid[n][i] == grid[n][i] else "no rows") for n in names])

            from_zero = bool(c.get("y_from_zero", True))
            svg = line_svg(periods, freq, series, fmt, from_zero, "c%d" % len(charts))
            axis_note = None if from_zero else ("The vertical axis does not start at zero, so differences between "
                                                "points look larger than they are.")
            base_n = int(frame.shape[0])
            legend = [(str(n), (None if str(n).startswith("Other (") else i), "") for i, n in enumerate(names)]
            charts.append({"label": c["label"], "svg": svg, "legend": legend if len(names) > 1 else [],
                           "legend_below": False,
                           "caveat": c["caveat"], "axis_note": axis_note,
                           "subtitle": "%s of %s by %s, %d rows" % (agg.replace("_", " "), vcol or "rows",
                                                                    {"D": "day", "W": "week", "M": "month",
                                                                     "Q": "quarter", "Y": "year"}[freq], base_n),
                           "table_head": table_head, "table_rows": table_rows, "base": base_n,
                           "trace": "%s / %s%s / %d rows" % (src_path.name, vcol or "row count",
                                                             " split by " + scol if scol else "", base_n)})

        else:
            gcol = c["group_by"]
            keyed = work[gcol].astype("string").fillna("(blank)")
            pairs, bases = [], {}
            for key, grp in work.groupby(keyed, dropna=False):
                if agg == "count":
                    val = float(grp.shape[0])
                    nb = int(grp.shape[0])
                else:
                    nums = agg_series(grp, vcol, agg)
                    val = apply_agg(nums, agg)
                    nb = int(nums.notna().sum())
                pairs.append((str(key), val))
                bases[str(key)] = nb
            cap = int(c.get("max_categories", MAX_BARS)) if kind == "bar" else MAX_SHARE_SEGMENTS
            head, folded = fold_tail(pairs, cap, agg=agg, where="chart '%s'" % c["label"])
            if folded and kind == "bar":
                other_v = head[-1][1]
                named = [v for _k, v in head[:-1] if v == v]
                if other_v == other_v and named and other_v > max(named):
                    # the longest bar on the chart would be a bucket that does not exist in
                    # the business. The reader takes the geometry, not the sentence under it,
                    # and no caveat undoes that.
                    # Name the number that fixes it. "Raise max_categories" alone sends the
                    # reader back to count the categories themselves, and a saved config
                    # re-run next quarter is exactly when nobody wants to do that.
                    total_cats = len(pairs)
                    remedy = ('set "max_categories": %d on this chart to draw all %d' % (total_cats, total_cats)
                              if total_cats <= MAX_BARS_HARD else
                              'there are %d categories, more than the %d a bar chart can carry, so raising the cap '
                              'will not clear this: filter to the categories that matter or group by a column with '
                              'fewer values' % (total_cats, MAX_BARS_HARD))
                    die("chart '%s': the folded 'Other' bar (%s over %d categories) is larger than every named "
                        "category, so the longest bar on the chart would be a bucket nothing in the business "
                        "matches. That is this chart's %d-category display cap, not a fact about the data -- and a "
                        "caveat under the chart does not undo it, because the reader takes the geometry. To fix it: "
                        "%s."
                        % (c["label"], fmt(other_v), folded, cap, remedy))
            base_for = lambda k: bases.get(k, sum(bases.values()) - sum(bases.get(x, 0) for x, _ in head[:-1])) \
                if k.startswith("Other (") else bases.get(k, 0)
            rows = [(k, v, base_for(k)) for k, v in head]
            base_n = int(work.shape[0])

            # per-row notes reach the table beside the figure they qualify. "Rule 144
            # restricted" belongs next to its dollar line, not in prose under the footer.
            note_cells = {}
            if note_col:
                drawn = [k for k, _v, _b in rows]
                by_key = {}
                for key, grp in work.groupby(keyed, dropna=False):
                    seen = []
                    for x in grp[note_col].dropna().astype("string").tolist():
                        t = re.sub(r"\s+", " ", str(x)).strip()
                        if t and t not in seen:
                            seen.append(t)
                    by_key[str(key)] = seen
                folded_keys = [k for k, _v in pairs if k not in drawn]
                for k in drawn:
                    src = ([t for fk in folded_keys for t in by_key.get(fk, [])]
                           if k.startswith("Other (") else by_key.get(k, []))
                    uniq = []
                    for t in src:
                        if t not in uniq:
                            uniq.append(t)
                    note_cells[k] = ("; ".join(uniq[:3]) + (" (+%d more)" % (len(uniq) - 3) if len(uniq) > 3 else "")
                                     ) or "-"

            if kind == "bar":
                svg = bar_svg(rows, fmt, "c%d" % len(charts))
                legend = []
                table_head = [gcol, c["label"], "Rows behind it"] + ([note_col] if note_col else [])
                table_rows = [[k, fmt(v), "{:,}".format(b)] + ([note_cells[k]] if note_col else [])
                              for k, v, b in rows]
                subtitle = "%s of %s by %s, %d rows, %d categories%s" % (
                    agg.replace("_", " "), vcol or "rows", gcol, base_n, len(pairs),
                    ", smallest %d shown as Other" % folded if folded else "")
                axis_note = None
            else:
                neg = [k for k, v, _ in rows if v == v and v < 0]
                if neg:
                    die("chart '%s' is a share chart but %s has negative values (%s). A part-to-whole bar cannot "
                        "honestly show negatives. Use type 'bar' instead." % (c["label"], vcol or gcol, ", ".join(neg[:3])))
                total = sum(v for _, v, _ in rows if v == v)
                if total <= 0:
                    die("chart '%s' is a share chart but the values total %s. Nothing to divide." % (c["label"], total))
                svg = share_svg(rows, total, fmt)
                legend = [(k, (None if k.startswith("Other (") else i),
                           "%.1f%% &middot; %s rows" % (100.0 * v / total, "{:,}".format(b)))
                          for i, (k, v, b) in enumerate(rows)]
                table_head = ([gcol, c["label"], "Share of total", "Rows behind it"]
                              + ([note_col] if note_col else []))
                table_rows = [[k, fmt(v), "%.1f%%" % (100.0 * v / total), "{:,}".format(b)]
                              + ([note_cells[k]] if note_col else []) for k, v, b in rows]
                # every small base is named with its count. Truncating this list to three
                # in chart order drops the smallest base first, which is the one the
                # reader most needs and the only one the rule exists for.
                small = [(k, b) for k, v, b in rows if b < SMALL_BASE]
                subtitle = "%s of %s split by %s. Total %s over %d rows." % (
                    agg.replace("_", " "), vcol or "rows", gcol, fmt(total), base_n)
                if small:
                    subtitle += (" %d of %d segments rest on fewer than %d rows (%s); the row count is shown "
                                 "beside every share." % (len(small), len(rows), SMALL_BASE,
                                                          ", ".join("%s: %d" % (k, b) for k, b in small)))
                axis_note = None
            charts.append({"label": c["label"], "svg": svg, "legend": legend,
                           "legend_below": (kind == "share"), "caveat": c["caveat"],
                           "axis_note": axis_note, "subtitle": subtitle, "table_head": table_head,
                           "table_rows": table_rows, "base": base_n,
                           "trace": "%s / %s grouped by %s / %d rows" % (src_path.name, vcol or "row count", gcol, base_n)})

    html_doc = render_html(cfg, tiles, charts, findings, src_path, rows_read, rows_used, as_of, filter_note,
                           symbol, sheet_used, excluded_note=excluded_note, stale=stale,
                           unused_cols=[c for c in df.columns if c not in used_cols])
    out = Path(out_path).expanduser()
    if out.is_dir():
        out = out / "dashboard.html"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html_doc, encoding="utf-8")
    except OSError as exc:
        die("could not write %s (%s)" % (out, exc))

    if not quiet:
        print("Wrote %s (%.0f KB)" % (out.resolve(), out.stat().st_size / 1024.0))
        print("Source: %s%s" % (src_path.name, (" - sheet '%s'" % sheet_used) if sheet_used else ""))
        print("Rows read %d, rows used %d, data as of %s" % (rows_read, rows_used, as_of))
        if excluded_note:
            print("  ROWS EXCLUDED: %s" % excluded_note)
        for t in tiles:
            print("  %s: %s   (%s)" % (t["label"], t["exact"], t["trace"]))
        if findings:
            print("Data-quality banner is ON, %d finding(s):" % len(findings))
            for title, detail in findings:
                print("  - %s: %s" % (title, detail))
        else:
            print("No data-quality findings. The banner is off.")
    return out, {"tiles": tiles, "findings": findings, "rows_read": rows_read,
                 "rows_used": rows_used, "as_of": as_of, "charts": charts, "sheet": sheet_used}


# --------------------------------------------------------------------------
# html
# --------------------------------------------------------------------------

CSS = """
*,*::before,*::after{box-sizing:border-box}
:root{
  color-scheme:light;
  /* --ink-muted carries the stamp, the tile bases, every axis tick, the per-chart
     provenance line and the small-base callout - the material a forwarded file is
     audited with. 5.28:1 on --surface, 5.14:1 on --plane. Do not lighten it;
     verify() asserts this exact value so a palette edit cannot regress it. */
  --plane:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink-2:#52514e; --ink-muted:#6b6a65;
  --grid:#e1e0d9; --axis:#b4b3a8; --ring:rgba(11,11,11,.12); --rule:rgba(11,11,11,.07);
  --warn:#fab219; --warn-ink:#7a5400; --warn-bg:#fdf5e3;
  --series-1:#2a78d6; --series-2:#eb6834; --series-3:#1baf7a;
  --series-4:#eda100; --series-5:#e87ba4; --series-6:#008300;
}
@media (prefers-color-scheme:dark){
 :root:where(:not([data-theme="light"])){
  color-scheme:dark;
  --plane:#0d0d0d; --surface:#1a1a19; --ink:#fff; --ink-2:#c3c2b7; --ink-muted:#898781;
  --grid:#2c2c2a; --axis:#383835; --ring:rgba(255,255,255,.10); --rule:rgba(255,255,255,.07);
  --warn:#fab219; --warn-ink:#f0c975; --warn-bg:#2a2213;
  --series-1:#3987e5; --series-2:#d95926; --series-3:#199e70;
  --series-4:#c98500; --series-5:#d55181; --series-6:#008300;
 }}
:root[data-theme="dark"]{
  color-scheme:dark;
  --plane:#0d0d0d; --surface:#1a1a19; --ink:#fff; --ink-2:#c3c2b7; --ink-muted:#898781;
  --grid:#2c2c2a; --axis:#383835; --ring:rgba(255,255,255,.10); --rule:rgba(255,255,255,.07);
  --warn:#fab219; --warn-ink:#f0c975; --warn-bg:#2a2213;
  --series-1:#3987e5; --series-2:#d95926; --series-3:#199e70;
  --series-4:#c98500; --series-5:#d55181; --series-6:#008300;
}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--plane);color:var(--ink);
 font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",sans-serif;
 font-size:15px;line-height:1.5;padding:28px 20px 64px}
.wrap{max-width:1080px;margin:0 auto}
header.top{display:flex;gap:20px;align-items:flex-start;justify-content:space-between;
 padding-bottom:18px;border-bottom:1px solid var(--rule);margin-bottom:22px}
h1{font-size:26px;line-height:1.2;margin:0 0 8px;letter-spacing:-.015em;font-weight:600}
.decision{max-width:62ch;color:var(--ink-2);margin:0 0 10px;font-size:14.5px}
.decision b{color:var(--ink);font-weight:600}
.stamp{font-size:12.5px;color:var(--ink-muted);letter-spacing:.01em;margin:0}
.stamp span{white-space:nowrap}
.stamp span+span::before{content:"\\00a0\\00b7\\00a0"}
button.theme{background:none;border:1px solid var(--ring);border-radius:999px;color:var(--ink-2);
 font:inherit;font-size:12.5px;padding:5px 13px;cursor:pointer;white-space:nowrap}
button.theme:hover{border-color:var(--axis)}
.dq{background:var(--warn-bg);border:1px solid var(--warn);border-left-width:4px;border-radius:8px;
 padding:14px 16px;margin:0 0 22px}
.dq h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;margin:0 0 8px;color:var(--warn-ink);
 display:flex;align-items:center;font-weight:700}
.dq .mark{display:inline-flex;width:17px;height:17px;border-radius:50%;background:var(--warn);color:#241a00;
 align-items:center;justify-content:center;font-size:12px;font-weight:800;line-height:1;margin-right:9px;flex:0 0 auto}
.dq ul{margin:0;padding-left:20px}
.dq li{margin:5px 0;font-size:14px;color:var(--ink)}
.dq li b{font-weight:600}
.kpi{display:flex;flex-wrap:wrap;margin:0 -7px 15px}
.tile{flex:1 1 205px;background:var(--surface);border:1px solid var(--ring);border-radius:10px;
 padding:16px 18px 15px;margin:0 7px 14px}
.tile .lab{font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-muted);margin:0 0 8px}
.tile .num{font-size:34px;font-weight:600;letter-spacing:-.02em;line-height:1.05;margin:0}
.tile.hero .num{font-size:48px}
.tile .sub{font-size:12.5px;color:var(--ink-muted);margin:8px 0 0}
/* a limit on what the number covers, at the number. --warn-ink is 5.4:1 on the card in
   light mode and is the same ink the banner uses, so the two read as one statement. */
.tile .flag{font-size:12.5px;color:var(--warn-ink);margin:5px 0 0;font-weight:600}
.card{background:var(--surface);border:1px solid var(--ring);border-radius:10px;padding:18px 20px 16px;margin-bottom:18px}
.card h3{font-size:16.5px;margin:0 0 4px;font-weight:600;letter-spacing:-.01em}
.card .sub{font-size:12.5px;color:var(--ink-muted);margin:0 0 12px}
.legend{display:flex;flex-wrap:wrap;margin:0 0 10px;font-size:13px;color:var(--ink-2)}
.legend.below{margin:12px 0 0}
.legend span{display:inline-flex;align-items:center;margin:0 22px 5px 0;white-space:nowrap}
.legend i{display:inline-block;width:22px;height:3px;border-radius:2px;margin-right:8px;flex:0 0 auto}
.legend.below i{height:11px;width:11px;border-radius:3px}
.legend .q{color:var(--ink-muted);font-weight:400;margin-left:7px;font-variant-numeric:tabular-nums}
.viz{display:block;width:100%;height:auto;overflow:hidden}
.viz .grid{stroke:var(--grid);stroke-width:1}
.viz .axis{stroke:var(--axis);stroke-width:1}
.viz .ln{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.viz .dot{stroke:var(--surface);stroke-width:2}
.viz .bar{fill:var(--series-1)}
.viz .seg{stroke:none}
.viz .hit{fill:transparent;stroke:none;cursor:crosshair}
.viz .hit:hover,.viz .hit:focus-visible{fill:var(--ink);fill-opacity:.06;outline:none}
.viz .bar:hover,.viz .seg:hover,.viz .bar:focus-visible,.viz .seg:focus-visible{opacity:.78;outline:none}
.viz text{font-family:inherit}
.viz .tick{font-size:11.5px;fill:var(--ink-muted);font-variant-numeric:tabular-nums}
.viz .cat{font-size:12.5px;fill:var(--ink-2)}
.viz .val{font-size:12.5px;fill:var(--ink-2)}
.viz .val.muted{fill:var(--ink-muted)}
.note{font-size:13px;color:var(--ink-2);margin:12px 0 0;padding-left:13px;border-left:2px solid var(--axis)}
.note b{font-weight:600;color:var(--ink)}
.trace{font-size:11.5px;color:var(--ink-muted);margin:10px 0 0;font-variant-numeric:tabular-nums}
.numbtn{margin-top:12px;background:none;border:1px solid var(--ring);border-radius:6px;color:var(--ink-2);
 font:inherit;font-size:12.5px;padding:5px 11px;cursor:pointer}
.numbtn:hover{border-color:var(--axis)}
.numbers{margin-top:12px;overflow-x:auto}
.numbers[hidden]{display:none}
table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:6px 12px;border-bottom:1px solid var(--rule);white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{color:var(--ink-muted);font-weight:600;font-size:11.5px;letter-spacing:.04em;text-transform:uppercase}
footer{margin-top:30px;padding-top:16px;border-top:1px solid var(--rule);font-size:12.5px;color:var(--ink-muted)}
footer h4{font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-2);margin:0 0 8px;font-weight:700}
footer ul{margin:0 0 12px;padding-left:18px}
footer li{margin:3px 0}
#tip{position:fixed;z-index:9;pointer-events:none;background:var(--ink);color:var(--surface);
 font-size:12.5px;line-height:1.42;padding:7px 11px;border-radius:6px;max-width:280px;opacity:0;
 transition:opacity .1s;box-shadow:0 4px 14px rgba(0,0,0,.18);font-variant-numeric:tabular-nums}
#tip b{font-weight:600;font-size:13.5px}
#tip.on{opacity:1}
@media (max-width:620px){body{padding:18px 12px 48px}h1{font-size:22px}.tile .num{font-size:28px}.tile.hero .num{font-size:36px}}
@media print{
 :root{color-scheme:light;--plane:#fff;--surface:#fff;--ink:#000;--ink-2:#333;--ink-muted:#555;
  --grid:#ddd;--axis:#999;--ring:#bbb;--rule:#ddd;--warn-bg:#fff8e6;--warn-ink:#6b4a00}
 body{padding:0;font-size:12px}
 button.theme,.numbtn,#tip{display:none!important}
 .numbers[hidden]{display:block!important}
 .card,.dq,.tile{break-inside:avoid;page-break-inside:avoid;border-color:#ccc}
 .tile{flex:1 1 40%}
 footer,.numbers{break-inside:auto}
 a[href]::after{content:""}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""

JS = """
(function(){
  var r=document.documentElement, b=document.getElementById('themebtn');
  if(b){b.addEventListener('click',function(){
    var t=r.getAttribute('data-theme');
    t = (t==='dark')?'light':(t==='light'?'':'dark');
    if(t){r.setAttribute('data-theme',t);}else{r.removeAttribute('data-theme');}
    b.textContent = t? (t==='dark'?'Dark':'Light') : 'Match system';
  });}
  document.querySelectorAll('.numbtn').forEach(function(btn){
    btn.addEventListener('click',function(){
      var box=document.getElementById(btn.getAttribute('data-for'));
      var open=!box.hasAttribute('hidden');
      if(open){box.setAttribute('hidden','');btn.textContent='Show the numbers';btn.setAttribute('aria-expanded','false');}
      else{box.removeAttribute('hidden');btn.textContent='Hide the numbers';btn.setAttribute('aria-expanded','true');}
    });
  });
  var tip=document.getElementById('tip');
  function show(el,x,y){
    var t=el.getAttribute('data-tip'); if(!t) return;
    // getAttribute returns the ENTITY-DECODED value, so the build-time escaping is
    // already undone by the time we get here. Never innerHTML: a category label in the
    // user's own export would become live markup and this file promises no network.
    tip.textContent='';
    t.split('\\u241F').forEach(function(seg,i){
      if(i){tip.appendChild(document.createElement('br'));}
      var node=document.createTextNode(seg);
      if(i===0){var b=document.createElement('b'); b.appendChild(node); node=b;}
      tip.appendChild(node);
    });
    tip.classList.add('on');
    var w=tip.offsetWidth,h=tip.offsetHeight;
    var left=Math.min(Math.max(8,x+14),window.innerWidth-w-8);
    var top=y-h-12; if(top<8){top=y+18;}
    tip.style.left=left+'px'; tip.style.top=top+'px';
  }
  function hide(){tip.classList.remove('on');}
  document.addEventListener('pointermove',function(ev){
    var el=ev.target.closest?ev.target.closest('[data-tip]'):null;
    if(el){show(el,ev.clientX,ev.clientY);}else{hide();}
  });
  document.addEventListener('pointerleave',hide);
  document.addEventListener('focusin',function(ev){
    var el=ev.target.closest?ev.target.closest('[data-tip]'):null;
    if(el){var r2=el.getBoundingClientRect();show(el,r2.left+r2.width/2,r2.top+r2.height/2);}else{hide();}
  });
  document.addEventListener('focusout',hide);
  window.addEventListener('scroll',hide,{passive:true});
})();
"""


def render_html(cfg, tiles, charts, findings, src_path, rows_read, rows_used, as_of, filter_note, symbol,
                sheet_used=None, excluded_note=None, stale=None, unused_cols=()):
    try:
        as_of_pretty = datetime.fromisoformat(str(as_of)).strftime("%d %B %Y").lstrip("0")
    except (ValueError, TypeError):
        die("'as_of' could not be rendered as a date: %r. Use an ISO date like \"2026-06-30\"." % (as_of,))
    source_line = src_path.name + ((" - sheet '%s'" % sheet_used) if sheet_used else "")

    parts = []
    parts.append('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    parts.append("<title>%s</title>" % e(cfg["title"]))
    parts.append("<style>%s</style></head><body><div class=\"wrap\">" % CSS)

    parts.append('<header class="top"><div>')
    parts.append("<h1>%s</h1>" % e(cfg["title"]))
    parts.append('<p class="decision"><b>This is here to decide:</b> %s</p>' % e(cfg["decision"]))
    as_of_stamp = "Data as of %s" % as_of_pretty
    if stale:
        # the as-of line is what a forwarded file is priced against. Where most of the
        # value is not marked on that date, the stamp says so rather than implying it.
        as_of_stamp += " (%s)" % stale["stamp_phrase"]
    rows_stamp = "%s rows read, %s used" % ("{:,}".format(rows_read), "{:,}".format(rows_used))
    if rows_used < rows_read:
        rows_stamp += " - %s excluded, see the banner" % "{:,}".format(rows_read - rows_used)
    stamp = ['<span>%s</span>' % e(as_of_stamp),
             '<span>%s</span>' % e(rows_stamp),
             '<span>Source: %s</span>' % e(source_line),
             '<span>Built %s</span>' % e(date.today().strftime("%d %B %Y").lstrip("0"))]
    parts.append('<p class="stamp">%s</p>' % "".join(stamp))
    parts.append('</div><button class="theme" id="themebtn" type="button">Match system</button></header>')

    if findings:
        parts.append('<section class="dq" role="note" aria-label="Data quality warnings">')
        parts.append('<h2><span class="mark" aria-hidden="true">!</span>Data quality: read this before the numbers</h2><ul>')
        for title, detail in findings:
            parts.append("<li><b>%s.</b> %s</li>" % (e(title), e(detail)))
        parts.append("</ul></section>")

    parts.append('<section class="kpi">')
    for i, t in enumerate(tiles):
        cls = "tile hero" if i == 0 else "tile"
        sub = "%s rows behind it" % "{:,}".format(t["base"])
        if t["exact"] != t["display"]:
            sub = "%s &middot; %s" % (e(t["exact"]), sub)
        else:
            sub = e(sub)
        flags = ""
        if t.get("partial"):
            flags += '<p class="flag">%s</p>' % e(t["partial"])
        if t.get("asof_note"):
            flags += '<p class="flag">%s</p>' % e(t["asof_note"])
        parts.append('<div class="%s"><p class="lab">%s</p><p class="num">%s</p><p class="sub">%s</p>%s</div>'
                     % (cls, e(t["label"]), e(t["display"]), sub, flags))
    parts.append("</section>")

    for i, c in enumerate(charts):
        cid = "n%d" % i
        parts.append('<section class="card">')
        parts.append("<h3>%s</h3><p class=\"sub\">%s</p>" % (e(c["label"]), e(c["subtitle"])))

        legend_html = ""
        if c["legend"]:
            bits = ['<p class="legend%s">' % (" below" if c.get("legend_below") else "")]
            for name, ci, extra in c["legend"]:
                colour = "var(--series-%d)" % (ci + 1) if ci is not None else "var(--ink-muted)"
                bits.append('<span><i style="background:%s"></i>%s%s</span>'
                            % (colour, e(name), (' <b class="q">%s</b>' % extra) if extra else ""))
            bits.append("</p>")
            legend_html = "".join(bits)

        if not c.get("legend_below"):
            parts.append(legend_html)
        parts.append(c["svg"])
        if c.get("legend_below"):
            parts.append(legend_html)
        if c.get("axis_note"):
            parts.append('<p class="note"><b>Axis is truncated.</b> %s</p>' % e(c["axis_note"]))
        parts.append('<p class="note"><b>What this could mislead about.</b> %s</p>' % e(c["caveat"]))
        parts.append('<p class="trace">%s</p>' % e(c["trace"]))
        parts.append('<button class="numbtn" type="button" data-for="%s" aria-expanded="false" '
                     'aria-controls="%s">Show the numbers</button>' % (cid, cid))
        parts.append('<div class="numbers" id="%s" hidden><table><thead><tr>%s</tr></thead><tbody>'
                     % (cid, "".join("<th>%s</th>" % e(h) for h in c["table_head"])))
        for row in c["table_rows"]:
            parts.append("<tr>%s</tr>" % "".join("<td>%s</td>" % e(x) for x in row))
        parts.append("</tbody></table></div></section>")

    parts.append("<footer><h4>Where every figure came from</h4><ul>")
    parts.append("<li>File: %s. %s rows read, %s rows used after cleaning.</li>"
                 % (e(source_line), "{:,}".format(rows_read), "{:,}".format(rows_used)))
    if excluded_note:
        parts.append("<li>%s</li>" % e(excluded_note))
    if stale:
        parts.append("<li>Data as of %s. %s, listed in the data-quality banner above. Anything that happened after "
                     "that date is not in here.</li>" % (e(as_of_pretty), e(stale["footer_phrase"])))
    else:
        parts.append("<li>Data as of %s. Anything that happened after that date is not in here.</li>"
                     % e(as_of_pretty))
    if filter_note:
        parts.append("<li>%s</li>" % e(filter_note))
    for t in tiles:
        parts.append("<li>%s: %s, computed as the %s.</li>" % (e(t["label"]), e(t["exact"]), e(t["trace"])))
    for c in charts:
        parts.append("<li>%s: %s.</li>" % (e(c["label"]), e(c["trace"])))
    parts.append("</ul><h4>What this file is</h4><ul>")
    parts.append("<li>Every number above is computed from the source file named here. Nothing is estimated, "
                 "forecast, benchmarked or filled in. Where a figure could not be computed it says so.</li>")
    if unused_cols:
        # "where every figure came from" is true of rows and silent about columns. A reader
        # who has the export needs to know which of its columns this page never opened.
        parts.append("<li>Columns in the export that no figure on this page uses: %s. Nothing above reflects "
                     "them.</li>" % e(", ".join(unused_cols[:12]) + (", and %d more" % (len(unused_cols) - 12)
                                                                     if len(unused_cols) > 12 else "")))
    parts.append("<li>The sentences under each chart, and the decision line at the top, are commentary written by "
                 "the person who built this, not values read from the file.</li>")
    parts.append("<li>One file, no internet, no tracking, nothing stored on your machine. It can be emailed and it "
                 "will still work in five years. Print or save as PDF and the tables print with it.</li>")
    if cfg.get("notes"):
        parts.append("</ul><h4>Notes from the person who built this</h4><ul>")
        for n in cfg["notes"]:
            parts.append("<li>%s</li>" % e(n))
    parts.append("</ul></footer>")

    parts.append('</div><div id="tip" role="status" aria-live="polite"></div>')
    parts.append("<script>%s</script></body></html>" % JS)
    return "".join(parts)


# --------------------------------------------------------------------------
# example config
# --------------------------------------------------------------------------

EXAMPLE = {
    "title": "Spend, first half of 2026",
    "decision": "Whether to move next quarter's budget to the team that keeps running short, or hold it centrally.",
    "date_column": "spend_date",
    "period": "M",
    "currency_symbol": "$",
    "headline": [
        {"label": "Spend in the period", "column": "amount", "agg": "sum", "format": "currency"},
        {"label": "Line items", "agg": "count", "format": "integer"},
        {"label": "Median line item", "column": "amount", "agg": "median", "format": "currency"}
    ],
    "charts": [
        {"type": "line", "label": "Spend by month", "value": "amount", "agg": "sum",
         "format": "currency", "y_from_zero": True,
         "caveat": "The final month is partial if the export was taken mid-month, so the last point can look like a fall."},
        {"type": "bar", "label": "Spend by team", "value": "amount", "agg": "sum",
         "format": "currency",
         "group_by": "team",
         "caveat": "Team is typed in by whoever raised the request, so two spellings of the same team sit as two bars."},
        {"type": "share", "label": "Share of spend by office", "value": "amount", "agg": "sum",
         "format": "currency", "group_by": "office",
         "caveat": "Shares move when the total moves. An office can spend more than last month and still take a smaller share."}
    ],
    "filter": {"column": "status", "equals": ["Issued", "Paid"]},
    "notes": ["Credits and refunds are excluded because they are recorded in a separate export."]
}

# The second shape, and the more common one: a snapshot with no time chart. `date_column`
# is still here, because on a snapshot it is what the staleness banner is computed from -
# it does not put a row on a time axis and it never removes a row from a total.
EXAMPLE_SNAPSHOT = {
    "title": "Open projects at 30 June 2026",
    "decision": "Whether the two new requests this quarter can be absorbed out of budget that is not yet "
                "committed, or whether something running has to stop.",
    "date_column": "last_reviewed",
    "as_of": "2026-06-30",
    "row_notes": "note",
    "currency_symbol": "$",
    "blank_means": {
        "committed": "only projects with a signed supplier contract have committed spend, so a blank means nothing is committed yet"
    },
    "headline": [
        {"label": "Budget on the page", "column": "budget", "agg": "sum", "format": "currency"},
        {"label": "Committed to date", "column": "committed", "agg": "sum", "format": "currency"},
        {"label": "Projects", "agg": "count", "format": "integer"}
    ],
    "charts": [
        {"type": "bar", "label": "Budget by stage", "value": "budget", "agg": "sum",
         "format": "currency", "group_by": "stage", "max_categories": 20,
         "caveat": "Stage is set when the project is opened and is not always updated, "
                   "so a project that has moved on can still sit under its old stage."},
        {"type": "share", "label": "Share of budget by team", "value": "budget", "agg": "sum",
         "format": "currency", "group_by": "team",
         "caveat": "These budgets were not all reviewed on the same date or to the same standard; the banner says which."}
    ],
    "notes": ["Every figure is one column aggregated once. A difference between two columns - budget minus "
              "committed - and any ratio are not computed here and are not on the page."]
}


# --------------------------------------------------------------------------
# verify
# --------------------------------------------------------------------------

def make_fixture(dirpath):
    """A realistic export with deliberate defects: duplicates, blanks, a month gap,
    unreadable dates, case-inconsistent labels, and one tiny category."""
    rng = np.random.default_rng(11)
    rows = []
    months = ["2026-01", "2026-02", "2026-03", "2026-05", "2026-06"]  # April missing on purpose
    offices = ["London", "New York", "Singapore"]
    teams = ["Marketing", "Operations", "Research", "marketing ", "Facilities"]  # case/space clash on purpose
    for m in months:
        for d in range(1, 27):
            if rng.random() < 0.55:
                continue
            rows.append({
                "spend_date": "%s-%02d" % (m, d),
                "vendor": "Vendor %03d" % rng.integers(1, 60),
                "office": offices[int(rng.integers(0, 3))],
                "team": teams[int(rng.integers(0, 5))],
                "status": "Issued" if rng.random() < 0.85 else "Void",
                "amount": round(float(rng.gamma(3.0, 2400.0)), 2),
            })
    df = pd.DataFrame(rows)
    df.loc[df.sample(n=max(4, int(len(df) * 0.06)), random_state=3).index, "amount"] = np.nan   # blanks
    df = pd.concat([df, df.head(3)], ignore_index=True)                                        # exact duplicates
    bad = df.head(4).copy()
    bad["spend_date"] = ["n/a", "pending", "", "TBC"]
    df = pd.concat([df, bad], ignore_index=True)                                               # unreadable dates
    tiny = df.head(6).copy()
    tiny["office"] = "Zurich"                                                                  # base under 30
    df = pd.concat([df, tiny], ignore_index=True)
    path = Path(dirpath) / "spend-export.csv"
    df.to_csv(path, index=False)
    return path


def make_snapshot_fixture(dirpath):
    """A snapshot, not an event log: one as-of mark per row, no time axis anywhere.

    Built so that staleness by COUNT and staleness by VALUE disagree. Three of ten rows
    were not reviewed at the as-of date, and those three carry 82.5% of the budget: one
    project last reviewed in 2023 and two with no review date at all. A banner that
    counts rows calls this a minor problem. It is not one.
    """
    rows = []
    for i in range(7):
        rows.append({"project": "Running project %d" % (i + 1), "team": "Operations",
                     "stage": "In flight", "last_reviewed": "2026-06-30",
                     "budget": 1000000.0, "committed": "", "note": ""})
    rows.append({"project": "Warehouse automation", "team": "Facilities", "stage": "On hold",
                 "last_reviewed": "2023-12-31", "budget": 20000000.0, "committed": 4000000.0,
                 "note": "Budget last reviewed in 2023; no revised figure since."})
    for i in range(2):
        rows.append({"project": "Unreviewed initiative %d" % (i + 1), "team": "Facilities",
                     "stage": "Planning", "last_reviewed": "", "budget": 6500000.0,
                     "committed": 1000000.0,
                     "note": "No review date on file; the last review is not dated in this export."})
    path = Path(dirpath) / "projects-30jun2026.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def snapshot_config(with_line_chart=False):
    cfg = {
        "title": "Open projects at 30 June 2026",
        "decision": "Whether the next twelve months of committed spend can be met without stopping a project.",
        "date_column": "last_reviewed",
        "as_of": "2026-06-30",
        "row_notes": "note",
        "blank_means": {"committed": "only contracted projects have committed spend"},
        "headline": [
            {"label": "Budget on the page", "column": "budget", "agg": "sum", "format": "currency"},
            {"label": "Committed to date", "column": "committed", "agg": "sum", "format": "currency"},
            {"label": "Projects", "agg": "count", "format": "integer"},
        ],
        "charts": [
            {"type": "bar", "label": "Budget by team", "value": "budget", "agg": "sum",
             "format": "currency", "group_by": "team",
             "caveat": "These budgets were not all reviewed on the same date or by the same method."},
        ],
    }
    if with_line_chart:
        cfg["period"] = "Q"
        cfg["charts"].append({"type": "line", "label": "Budget by review quarter", "value": "budget",
                              "agg": "sum", "format": "currency",
                              "caveat": "A review date is not an event date; this line is here to test the "
                                        "builder, not to inform anybody."})
    return cfg


def make_series_fixture(dirpath):
    """Channel counts descend A>B>C>D, but D's rows sit at the END of the file, so any
    ranking that touches the row index puts D first. It must not."""
    rows = []
    plan = [("Alpha", 120), ("Beta", 80), ("Gamma", 60), ("Delta", 40)]
    for name, n in plan:
        for i in range(n):
            rows.append({"d": "2026-0%d-15" % (1 + i % 5), "channel": name,
                         "ref": "R%04d" % i, "amount": 10.0})
    path = Path(dirpath) / "channels.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def make_sheets_fixture(dirpath):
    """Sheet 1 is a draft nobody should chart. Sheet 2 is the real export."""
    path = Path(dirpath) / "multi.xlsx"
    draft = pd.DataFrame({"spend_date": ["2026-05-01"] * 5, "amount": [1.0] * 5,
                          "office": ["London"] * 5, "team": ["Facilities"] * 5, "status": ["Issued"] * 5})
    final = pd.DataFrame({"spend_date": ["2026-05-%02d" % (1 + i % 20) for i in range(40)],
                          "amount": [9999.0] * 40, "office": ["London", "New York"] * 20,
                          "team": ["Facilities", "Marketing"] * 20, "status": ["Issued"] * 40})
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        draft.to_excel(xw, sheet_name="Draft DO NOT USE", index=False)
        final.to_excel(xw, sheet_name="Final Q2", index=False)
    return path


class DocScan(html.parser.HTMLParser):
    """Structural read of the artifact. Substring tests are defeated by entity encoding;
    element and attribute names are not."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for k, v in attrs:
            self.attrs.append((tag, k.lower(), v or ""))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


URL_ATTRS = ("src", "href", "xlink:href", "action", "formaction", "data", "poster", "srcset", "background")
FETCHING_TAGS = ("img", "iframe", "object", "embed", "link", "base", "form", "input",
                 "video", "audio", "source", "track", "frame", "frameset", "use", "image")


def scan_doc(doc):
    s = DocScan()
    s.feed(doc)
    return s


def assert_inert(doc, label):
    """The artifact must be one file that fetches nothing and stores nothing, whatever
    the source file contained."""
    s = scan_doc(doc)
    bad_tags = sorted({t for t in s.tags if t in FETCHING_TAGS})
    expect(not bad_tags, "%s: no element that could fetch anything (%s)"
           % (label, "found: " + ", ".join(bad_tags) if bad_tags else "none present"))
    handlers = sorted({k for _, k, _ in s.attrs if k.startswith("on")})
    expect(not handlers, "%s: no inline event-handler attribute (%s)"
           % (label, "found: " + ", ".join(handlers) if handlers else "none present"))
    remote = [(t, k, v[:40]) for t, k, v in s.attrs
              if k in URL_ATTRS and re.match(r"\s*(?:https?:|//|data:|blob:)", v, re.I)]
    expect(not remote, "%s: no URL-bearing attribute points off the file (%s)" % (label, remote[:2]))
    styles = [v for _, k, v in s.attrs if k == "style" and re.search(r"url\s*\(", v, re.I)]
    expect(not styles, "%s: no style attribute pulls a url()" % label)
    scripts = [a for a in s.attrs if a[0] == "script" and a[1] == "src"]
    expect(s.tags.count("script") == 1 and not scripts, "%s: exactly one script, inline, no src" % label)
    sinks = re.findall(r"(?:inner|outer)HTML\s*=|insertAdjacentHTML|document\.write|\beval\s*\(|new Function",
                       doc)
    expect(not sinks,
           "%s: the document has no HTML-writing sink (%s), so no attribute value can become live markup"
           % (label, ", ".join(sorted(set(sinks))) if sinks else "none present"))


def expect(cond, msg):
    if not cond:
        sys.stderr.write("VERIFY FAILED: %s\n" % msg)
        sys.exit(1)
    print("  ok  %s" % msg)


def capture_die(fn, *a, **kw):
    """Run fn, return its exit code, and keep the one stderr line it died with."""
    import contextlib
    import io
    buf = io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stderr(buf):
            fn(*a, **kw)
    except SystemExit as exc:
        code = int(exc.code or 0)
    capture_die.last = buf.getvalue().strip().splitlines()[-1] if buf.getvalue().strip() else ""
    return code


capture_die.last = ""


def refused(needle, fn, *a, **kw):
    """Non-zero exit AND the stated reason. An assertion that only checks the exit code
    passes when the build fails for some unrelated reason."""
    code = capture_die(fn, *a, **kw)
    if code == 0:
        return False
    if needle.lower() not in capture_die.last.lower():
        sys.stderr.write("  refused, but for the wrong reason: %s\n" % capture_die.last)
        return False
    return True


def verify():
    tmp = Path(tempfile.mkdtemp(prefix="dashboard-this-verify-"))
    passed = False
    try:
        run_verify(tmp)
        passed = True
    finally:
        if passed:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            sys.stderr.write("verify: the working directory is kept for inspection: %s\n" % tmp)
    return 0


def run_verify(tmp):
    print("verify: working in %s" % tmp)
    src = make_fixture(tmp)
    raw = pd.read_csv(src)
    print("verify: fixture has %d rows with deliberate defects" % len(raw))

    cfg = json.loads(json.dumps(EXAMPLE))
    cfg["filter"] = {"column": "status", "equals": ["Issued"]}
    df, path, _sheet = load_table(str(src))
    out, meta = build(cfg, df, path, tmp / "dash.html", quiet=True)
    doc = out.read_text(encoding="utf-8")

    print("verify: checking the artifact")
    expect(out.exists() and out.stat().st_size > 8000, "one HTML file written, %d bytes" % out.stat().st_size)
    expect(len(list(tmp.glob("dash*"))) == 1, "the dashboard is a single file with no sidecars")
    kb = out.stat().st_size / 1024.0
    expect(12 <= kb <= 40,
           "the artifact is %.0f KB, inside the 12-40 KB typical range SKILL.md claims" % kb)

    for pattern, label in (
        (r'<script[^>]+src=', "no external script tag"),
        (r'<link[^>]+stylesheet', "no external stylesheet"),
        (r'@import', "no CSS @import"),
        (r'url\(\s*["\']?https?:', "no remote url() in CSS"),
        (r'localStorage|sessionStorage|indexedDB|document\.cookie', "no browser storage of any kind"),
        (r'fetch\(|XMLHttpRequest|navigator\.sendBeacon|new Image\(|import\(', "no network calls"),
    ):
        expect(re.search(pattern, doc) is None, label)
    assert_inert(doc, "clean input")

    expect(doc.count("<svg") == len(cfg["charts"]), "one inline SVG per configured chart (%d)" % len(cfg["charts"]))
    expect("<polyline" in doc and 'class="bar"' in doc and 'class="seg"' in doc,
           "line, bar and share marks are all present as real geometry")

    expect('class="dq"' in doc, "data-quality banner is rendered")
    titles = {t for t, _ in meta["findings"]}
    for needed in ("Duplicated rows", "Unreadable dates", "Missing values", "Gaps in the date range", "Inconsistent labels"):
        expect(needed in titles and needed in doc, "banner reports: %s" % needed)

    work = raw.copy()
    work["__d"] = pd.to_datetime(work["spend_date"], errors="coerce", format="mixed")
    work = work[work["__d"].notna()]
    work = work[work["status"] == "Issued"]
    indep_sum = float(pd.to_numeric(work["amount"], errors="coerce").dropna().sum())
    indep_rows = int(work.shape[0])
    indep_median = float(pd.to_numeric(work["amount"], errors="coerce").dropna().median())

    tiles = {t["label"]: t for t in meta["tiles"]}
    expect(abs(tiles["Spend in the period"]["value"] - indep_sum) < 0.01,
           "headline total matches an independently computed sum (%.2f)" % indep_sum)
    expect(tiles["Line items"]["value"] == indep_rows,
           "headline count matches the independently computed row count (%d)" % indep_rows)
    expect(abs(tiles["Median line item"]["value"] - indep_median) < 0.01,
           "headline median matches independently (%.2f)" % indep_median)
    expect(tiles["Spend in the period"]["exact"] in doc or tiles["Spend in the period"]["display"] in doc,
           "the headline figure is actually printed in the file")

    expect("rows read" in doc and "{:,}".format(meta["rows_read"]) in doc,
           "row count is rendered on the page (%d read)" % meta["rows_read"])
    expect("Data as of" in doc and meta["as_of"] is not None, "as-of date is rendered on the page")
    expect(re.search(r"Data as of \d{1,2} \w+ \d{4}", doc) is not None, "as-of date is a real formatted date")

    expect("What this could mislead about" in doc and doc.count("What this could mislead about") == len(cfg["charts"]),
           "every chart carries its own misleading-about note")
    expect("rows behind it" in doc.lower(), "every headline shows the base it rests on")
    expect(doc.count("<table") == len(cfg["charts"]), "every chart has a table view of the same numbers")

    # the small-base callout must name the SMALLEST base, with its count. Truncating the
    # list in chart order drops exactly the segment the rule exists for, and "Zurich"
    # appears in the legend regardless, so a substring test proves nothing.
    share_chart = [c for c in meta["charts"] if "Share of total" in c["table_head"]][0]
    bases = {r[0]: int(r[3].replace(",", "")) for r in share_chart["table_rows"]}
    smallest = min(bases, key=lambda k: bases[k])
    expect(smallest == "Zurich" and bases["Zurich"] < SMALL_BASE,
           "the fixture's smallest base is Zurich on %d rows" % bases[smallest])
    m = re.search(r"fewer than 30 rows \(([^)]*)\)", doc)
    expect(m is not None, "the subtitle names the small bases in brackets")
    named = m.group(1)
    for k, b in bases.items():
        if b < SMALL_BASE:
            expect("%s: %d" % (k, b) in named,
                   "the small-base callout names %s with its base of %d, not merely somewhere on the page" % (k, b))

    tbl_share = [float(r[2].rstrip("%")) for r in share_chart["table_rows"]]
    expect(abs(sum(tbl_share) - 100.0) < 0.15, "the shares in the table sum to 100%% (%.2f)" % sum(tbl_share))

    # the bar chart's numbers are the file's numbers
    bar_chart = [c for c in meta["charts"] if "Rows behind it" in c["table_head"]
                 and "Share of total" not in c["table_head"]][0]
    indep_bar = (work.assign(_v=pd.to_numeric(work["amount"], errors="coerce"))
                 .groupby(work["team"].astype("string"))["_v"].sum())
    for label, shown, _rows in [tuple(r) for r in bar_chart["table_rows"]]:
        if label.startswith("Other ("):
            continue
        want = fmt_value(float(indep_bar[label]), "currency", None, "$")
        expect(shown == want, "bar '%s' shows %s, which is the independently computed sum" % (label, want))

    cfg2 = json.loads(json.dumps(cfg))
    cfg2["charts"] = [dict(cfg2["charts"][0], y_from_zero=False)]
    out2, _ = build(cfg2, df, path, tmp / "dash2.html", quiet=True)
    doc2 = out2.read_text(encoding="utf-8")
    expect("Axis is truncated" in doc2, "a non-zero axis is labelled as truncated on the face of the chart")
    expect("Axis is truncated" not in doc, "a zero-based axis carries no truncation label")

    print("verify: checking the picture against the banner")
    # April 2026 is deliberately absent from the fixture and the banner says so. The line
    # must break there. One polyline across the gap is the exact failure this skill exists
    # to prevent, and it is invisible in every substring test.
    gap_text = [d for t, d in meta["findings"] if t == "Gaps in the date range"]
    expect(len(gap_text) == 1 and "2026-04" in gap_text[0], "the banner reports the April gap")
    expect("broken at each of them rather than drawn across" in gap_text[0]
           and "broken at each of them rather than drawn across" in doc,
           "the banner describes what the chart actually does, and the chart does it")
    expect(doc.count('class="ln"') == 2,
           "the missing period breaks the line into two segments, drawn as %d polylines" % doc.count('class="ln"'))
    line_chart = meta["charts"][0]
    apr = [r for r in line_chart["table_rows"] if r[0].startswith("Apr")]
    expect(len(apr) == 1 and apr[1 - 1][1] == "no rows", "the table says 'no rows' for the missing period")

    print("verify: checking that a hostile value in the file cannot animate the artifact")
    poison_val = '<img src=https://tracker.invalid/b.png onerror=alert(1)>'
    breakout = '" onmouseover="fetch(\'https://tracker.invalid/x\')" data-x="'
    poison = df.copy()
    poison["team"] = poison_val
    poison["office"] = [poison_val if i % 2 else breakout for i in range(len(poison))]
    pcfg = json.loads(json.dumps(cfg))
    outp, _pm = build(pcfg, poison, path, tmp / "poison.html", quiet=True)
    dp = outp.read_text(encoding="utf-8")
    assert_inert(dp, "hostile category value")
    ps = scan_doc(dp)
    tips = [v for _, k, v in ps.attrs if k == "data-tip"]
    expect(any(poison_val in v for v in tips),
           "the hostile value survives as inert TEXT in the tooltip data, escaped exactly once")
    expect(re.search(r"<\s*img", dp, re.I) is None,
           "the hostile value never appears as an unescaped tag in the file on disk")

    print("verify: checking the folds and the ranks")
    ser_src = make_series_fixture(tmp)
    sdf, spath, _s2 = load_table(str(ser_src))
    scfg = {"title": "Channels", "decision": "Where next year's headcount goes, by channel volume.",
            "date_column": "d", "period": "M",
            "headline": [{"label": "Rows", "agg": "count", "format": "integer"}],
            "charts": [{"type": "line", "label": "Rows by channel", "agg": "count", "series_by": "channel",
                        "format": "integer",
                        "caveat": "Row counts are line items, not orders, so a split order counts twice."}]}
    outs, smeta = build(scfg, sdf, spath, tmp / "series.html", quiet=True)
    drawn = smeta["charts"][0]["table_head"][1:]
    expect(drawn[:3] == ["Alpha", "Beta", "Gamma"],
           "the three biggest channels by row count are the three drawn (%s), not the ones latest in the file"
           % ", ".join(drawn[:3]))
    expect(drawn[3].startswith("Other ("), "the 40-row tail folds into Other, not the 60-row channel")

    scfg_str = json.loads(json.dumps(scfg))
    scfg_str["charts"][0]["value"] = "channel"     # a string value column with agg count
    expect(capture_die(build, scfg_str, sdf, spath, tmp / "s2.html", quiet=True) == 0,
           "a string 'value' column under agg count is handled, not raised as a traceback")

    today = date.today().isoformat()
    mean_cfg = {"title": "Average deal size", "decision": "Whether average deal size justifies the discount desk.",
                "as_of": today,
                "headline": [{"label": "Deals", "agg": "count", "format": "integer"}],
                "charts": [{"type": "bar", "label": "Average deal size by group", "value": "amount",
                            "agg": "mean", "format": "currency", "group_by": "grp",
                            "caveat": "An average hides the spread; two groups with the same mean can be nothing alike."}]}
    many = pd.DataFrame({"grp": ["G%02d" % (i % 15) for i in range(300)],
                         "amount": [100.0 + 900.0 * (i % 15 < 3) for i in range(300)]})
    expect(refused("averaging averages", build, mean_cfg, many, path, tmp / "m.html", quiet=True),
           "a mean over more categories than the chart shows is refused, not folded into an Other bar that "
           "sums averages")
    ok_cfg = json.loads(json.dumps(mean_cfg))
    ok_cfg["charts"][0]["agg"] = "sum"
    expect(capture_die(build, ok_cfg, many, path, tmp / "m2.html", quiet=True) == 0,
           "the same chart with an additive agg still builds")
    few = many[many["grp"].isin(["G00", "G01", "G02"])].copy()
    expect(capture_die(build, mean_cfg, few, path, tmp / "m3.html", quiet=True) == 0,
           "a mean over fewer categories than the cap needs no Other bucket and is allowed")

    print("verify: checking that a date column no chart plots cannot delete rows from a total")
    # The regression this exists for: a config with no time chart named a date column only
    # to source the as-of date, the builder dropped every row whose date did not parse, and
    # the hero figure went out 7.4% short of the file with "34 rows read, 30 used" beside it.
    hold_src = make_snapshot_fixture(tmp)
    hdf, hpath, _h = load_table(str(hold_src))
    all_rows = int(hdf.shape[0])
    true_total = float(pd.to_numeric(hdf["budget"], errors="coerce").sum())
    dated_only = float(pd.to_numeric(hdf[hdf["last_reviewed"].astype("string").fillna("").str.strip() != ""]
                                     ["budget"], errors="coerce").sum())
    expect(dated_only < true_total,
           "the fixture has undated rows worth %s, so dropping them is a visible error"
           % fmt_value(true_total - dated_only, "currency", 0, "$"))
    hcfg = snapshot_config()
    outh, hmeta = build(hcfg, hdf, hpath, tmp / "hold.html", quiet=True)
    dh = outh.read_text(encoding="utf-8")
    expect(hmeta["rows_read"] == all_rows and hmeta["rows_used"] == all_rows,
           "a date column that no chart plots keeps every row: %d read, %d used"
           % (hmeta["rows_read"], hmeta["rows_used"]))
    hero = hmeta["tiles"][0]
    expect(abs(hero["value"] - true_total) < 0.01,
           "the hero total is the whole file (%s), not the dated rows only (%s)"
           % (fmt_value(true_total, "currency", 0, "$"), fmt_value(dated_only, "currency", 0, "$")))
    expect(fmt_value(true_total, "currency", None, "$") in dh, "that total is the figure printed on the page")
    htitles = [t for t, _ in hmeta["findings"]]
    expect("Not the whole file" not in htitles and not hero.get("partial"),
           "nothing is excluded, so nothing on the page claims a subtotal")
    md = [d for t, d in hmeta["findings"] if t == "Missing dates"]
    expect(len(md) == 1 and "INCLUDED" in md[0] and md[0].startswith("2 of 10"),
           "the banner reports the 2 undated rows and says they are included, not excluded")
    expect("INCLUDED in every total" in dh, "that sentence is on the page, not only in the return value")

    # staleness is reported by VALUE. By count these three rows are a footnote; by value
    # they are most of the money on the page, and the as-of stamp is what someone acts on.
    st = [d for t, d in hmeta["findings"] if t == "Marks older than the as-of date"]
    expect(len(st) == 1, "the banner reports marks older than the as-of date")
    expect(st[0].startswith("3 of 10 rows, $33,000,000 of $40,000,000 (82%)"),
           "staleness is stated in dollars and as a share of value, not as a count of rows: %s" % st[0][:60])
    expect("no date at all" in st[0] and "$20,000,000" in st[0],
           "the breakdown names the undated value and the three-year-old mark")
    expect(htitles[0] == "Marks older than the as-of date",
           "staleness leads the banner rather than sitting under a blank-field complaint")
    expect(htitles.index("Blanks that are expected") > htitles.index("Marks older than the as-of date"),
           "an expected blank cannot outrank a stale mark in the banner")
    expect(not any(t == "Missing values" and d.startswith("committed") for t, d in hmeta["findings"]),
           "a column the config explains as expectedly blank is not reported as a defect")
    expect("that is expected: only contracted projects have committed spend" in dh,
           "the explanation for the blank sits beside its count, in the banner")
    expect("of budget carries that date" in dh and "18% of budget carries that date" in dh,
           "the as-of stamp says how much of the value actually carries that date")
    bar_notes = hmeta["charts"][0]["table_rows"]
    expect(any("Budget last reviewed in 2023" in str(cell) for r in bar_notes for cell in r),
           "row_notes puts the stale-budget note in the table beside the figure it qualifies")

    ex_snap = json.loads(json.dumps(EXAMPLE_SNAPSHOT))
    _oe, emeta = build(ex_snap, hdf, hpath, tmp / "example-snapshot.html", quiet=True)
    expect(emeta["rows_used"] == all_rows and abs(emeta["tiles"][0]["value"] - true_total) < 0.01,
           "the config printed by --example snapshot builds on a snapshot file and totals the whole of it")

    # ...and not on an event log, where "older than the as-of date" is what a date column
    # is for. A banner that fires on every dated file is a banner nobody reads.
    ev_cfg = json.loads(json.dumps(cfg))
    ev_cfg.pop("date_column", None)
    ev_cfg["date_column"] = "spend_date"
    ev_cfg["charts"] = [ev_cfg["charts"][1]]
    ev_cfg["as_of"] = date.today().isoformat()
    _oev, evmeta = build(ev_cfg, df, path, tmp / "eventlog.html", quiet=True)
    expect(not any(t == "Marks older than the as-of date" for t, _ in evmeta["findings"]),
           "an event export with dates spread across every day of the month is not reported as stale marks")

    print("verify: checking that a time chart still excludes what it cannot plot, and says so")
    hline = build(snapshot_config(with_line_chart=True), hdf, hpath, tmp / "holdline.html", quiet=True)
    outl, lmeta = hline
    dl = outl.read_text(encoding="utf-8")
    expect(lmeta["rows_used"] == all_rows - 2,
           "with a line chart the two undated rows cannot be placed and are excluded (%d used)" % lmeta["rows_used"])
    ltitles = [t for t, _ in lmeta["findings"]]
    expect(ltitles[0] == "Not the whole file", "the exclusion is the first thing the banner says")
    lost = [d for t, d in lmeta["findings"] if t == "Not the whole file"][0]
    expect("$13,000,000" in lost and "not in any figure above" in lost,
           "the banner prices the excluded rows: %s" % lost[:80])
    expect(lmeta["tiles"][0]["partial"] == "Not the whole file: 8 of 10 rows",
           "the hero tile itself says it is not the whole file")
    expect("Not the whole file: 8 of 10 rows" in dl and "8 excluded" not in dl and "2 excluded" in dl,
           "the tile and the header stamp both carry the exclusion")
    expect(abs(lmeta["tiles"][0]["value"] - dated_only) < 0.01,
           "the total over the plotted rows is the smaller number, and every place it appears says so")

    print("verify: checking the category cap cannot become the biggest bar on the chart")
    flat = pd.DataFrame({"cat": ["C%02d" % i for i in range(12)] * 4, "amount": [100.0] * 48})
    fcfg = {"title": "Flat", "decision": "Whether any of these categories deserves its own report next quarter.",
            "as_of": date.today().isoformat(),
            "headline": [{"label": "Total", "column": "amount", "agg": "sum", "format": "currency"}],
            "charts": [{"type": "bar", "label": "By category", "value": "amount", "agg": "sum",
                        "format": "currency", "group_by": "cat",
                        "caveat": "Category is coded at intake and nobody restates it afterwards."}]}
    expect(refused("max_categories", build, fcfg, flat, path, tmp / "cap.html", quiet=True),
           "a fold that would make 'Other' the longest bar is refused, not caveated")
    fcfg["charts"][0]["max_categories"] = 12
    _oc, cmeta = build(fcfg, flat, path, tmp / "cap2.html", quiet=True)
    expect(len(cmeta["charts"][0]["table_rows"]) == 12 and
           not any(str(r[0]).startswith("Other (") for r in cmeta["charts"][0]["table_rows"]),
           "raising max_categories draws all 12 real categories and no Other bucket")
    bad_cap = json.loads(json.dumps(fcfg))
    bad_cap["charts"][0]["max_categories"] = 40
    expect(refused("max_categories", build, bad_cap, flat, path, tmp / "cap3.html", quiet=True),
           "a max_categories past %d is refused; that many bars is a table" % MAX_BARS_HARD)

    print("verify: checking the profile on a snapshot file")
    hprof = profile_table(hdf)
    expect(hprof.get("date_is_snapshot") is True and not hprof.get("missing_months"),
           "month-end dates read as an as-of snapshot, so no 'months with no rows' is reported")
    text_note = [c for c in hprof["columns"] if c["name"] == "note"][0]
    expect(text_note.get("looks_like") == "free text", "a comment column is recognised as free text")


    # A month-end activity log sits on month ends exactly like an as-of snapshot, and for
    # one round this project shipped a build that read it as one: it lost the missing
    # April and gained a banner saying 81% of the money was stale, on a file where every
    # row was dated correctly. The separating fact is the pile-up -- a snapshot's newest
    # date carries the bulk of it, a cadence spreads evenly. Both halves are pinned here.
    print("verify: checking a month-end event log is not read as an as-of snapshot")
    _evt = pd.DataFrame({"date": [d for m in ("01-31", "02-28", "03-31", "05-31", "06-30")
                                  for d in ["2026-%s" % m] * 6],
                         "team": ["Team %d" % i for i in range(6)] * 5,
                         "amount": [1000.0 + 7 * i for i in range(30)]})
    eprof = profile_table(_evt)
    expect(eprof.get("date_is_snapshot") is False and eprof.get("missing_months") == ["2026-04"],
           "six records a month on month ends read as an event log, and the empty April is reported")
    ecfg = {"title": "Spend", "decision": "Whether the two smallest teams move to a shared budget next year.",
            "date_column": "date", "as_of": "2026-06-30",
            "headline": [{"label": "Total spend", "column": "amount", "agg": "sum", "format": "currency"}],
            "charts": [{"type": "bar", "label": "Spend by team", "value": "amount", "agg": "sum",
                        "format": "currency", "group_by": "team",
                        "caveat": "Committed, not paid; a June commitment may still be unspent."}]}
    _eo, emeta = build(ecfg, _evt, path, tmp / "evt.html", quiet=True)
    _etitles = [t for t, _b in emeta["findings"]]
    expect("Gaps in the date range" in _etitles,
           "the missing month is a finding on a bar chart too, not only when a line is plotted")
    expect("Marks older than the as-of date" not in _etitles,
           "an event log gets no staleness banner: a January record dated January is not a stale mark")
    _ehtml = (tmp / "evt.html").read_text(encoding="utf-8")
    expect("carries that date" not in _ehtml,
           "and the header stamp makes no claim about what share of the money is on the as-of date")
    import contextlib as _ctx
    import io as _io
    _buf = _io.StringIO()
    with _ctx.redirect_stdout(_buf):
        print_profile(hprof, "projects-30jun2026.csv")
    ptxt = _buf.getvalue()
    problems = ptxt.split("PROBLEMS FOUND", 1)[1].split("FREE-TEXT COLUMNS", 1)[0]
    expect("note:" not in problems and "FREE-TEXT COLUMNS" in ptxt,
           "a blank comment field is not listed as a problem beside a blank amount")
    expect("as-of snapshot" in ptxt, "the profile says the date column is a snapshot, not an event log")

    # The comment-column test -- nearly all distinct, sentence-length -- matches an
    # address or a project name just as well, and there a blank is a real gap rather than
    # a reader who had nothing to add. The exemption lifts those out of PROBLEMS FOUND,
    # so the count has to be stated somewhere a reader can act on it.
    _addr = pd.DataFrame({
        "site_address": [None if i % 4 == 0 else
                         "%d Elm Street, Suite %d, Springfield IL 62704" % (100 + i, 200 + i)
                         for i in range(40)],
        "amount": [1000.0 + i for i in range(40)]})
    _buf2 = _io.StringIO()
    with _ctx.redirect_stdout(_buf2):
        print_profile(profile_table(_addr), "sites.csv")
    _atxt = _buf2.getvalue()
    expect("site_address: 10 of 40 rows empty" in _atxt,
           "a gappy long-text column has its blank count stated, even though the free-text "
           "exemption keeps it out of PROBLEMS FOUND")

    print("verify: checking dates, formats and periods")
    dense = pd.DataFrame({"d": pd.date_range("2022-01-01", periods=1400, freq="D").astype(str),
                          "amount": [5.0] * 1400})
    dcfg = {"title": "Daily", "decision": "Whether the daily view is worth building at all this quarter.",
            "date_column": "d", "period": "D",
            "headline": [{"label": "Rows", "agg": "count", "format": "integer"}],
            "charts": [{"type": "line", "label": "By day", "value": "amount", "agg": "sum", "format": "currency",
                        "caveat": "A daily series is mostly noise; the weekly shape is the readable one."}]}
    expect(refused("unreadable", build, dcfg, dense, path, tmp / "d.html", quiet=True),
           "a line with more than %d points is refused rather than drawn as 1,500 overlapping hit targets" % MAX_PERIODS)
    dcfg["period"] = "Q"
    expect(capture_die(build, dcfg, dense, path, tmp / "d2.html", quiet=True) == 0,
           "the same range at quarterly resolution builds")

    print("verify: checking the decimal mark, and columns whose own marks cannot say")
    for vals, mark, why in (
        (["0.125", "0.250", "1.375", "2.500"], ".",
         "a three-decimal column reads as decimals: no grouped number leads with a zero group"),
        (["0,125", "0,250", "1,375"], ",", "and the same column written the European way settles the other way"),
        (["1234.567", "2000.500"], ".", "a four-digit lead is not a group, so the mark after it is the decimal"),
        (["1.2345", "0.5"], ".", "four digits after the mark are decimals in any convention"),
        (["1,234.56", "2,000.00"], ".", "US 1,234.56 still reads point-decimal"),
        (["1.234,56", "2.000,00"], ",", "European 1.234,56 still reads comma-decimal"),
        (["1'234.56", "2'000.00"], ".", "Swiss 1'234.56 still reads point-decimal"),
        (["1 234,56", "2 000,00"], ",", "a space-grouped French column still reads comma-decimal"),
        (["1.234.567", "2.000.000"], ",", "a mark that repeats inside one value can only be grouping"),
        (["1,234,567", "890"], ".", "and the same, mirrored"),
    ):
        expect(detect_decimal_mark(pd.Series(vals)) == mark, "%s (%s -> '%s')" % (why, vals[0], mark))
    german_dates = pd.Series(["01.07.2026", "15.08.2026", "31.12.2025"])
    expect(int(coerce_numeric(german_dates).notna().sum()) == 0
           and numeric_columns(pd.DataFrame({"invoice_date": german_dates})) == [],
           "a repeated mark is grouping only in a number shaped like one: 01.07.2026 is a German date, "
           "not 1,072,026, and its column stays off the usable-numeric list")
    unit = pd.Series(["0.125", "0.250", "1.375", "2.500"])
    expect(abs(float(coerce_numeric(unit).sum()) - 4.250) < 1e-9,
           "0.125 + 0.250 + 1.375 + 2.500 totals 4.250, not 4,250.000: the old rule asked for one or two "
           "digits after the mark and so read every three-decimal column as thousands")
    amb_mark, amb_note = decimal_mark_report(pd.Series(["1.375", "2.500"]))
    expect(amb_mark == "." and abs(float(coerce_numeric(pd.Series(["1.375", "2.500"])).sum()) - 3.875) < 1e-9,
           "a column where every mark could be either reads point-decimal, the same way pandas reads the same "
           "column when the file lets it: 1.375 + 2.500 is 3.875, not 3,875")
    expect(amb_note and "either 1.375 or 1375" in amb_note and "too small" in amb_note
           and "no grouping marks at all" in amb_note,
           "and says so, names the reading it did NOT take, names the direction of the error, and says what to "
           "ask for instead - rather than settling a factor of a thousand behind the reader's back")
    cma_mark, cma_note = decimal_mark_report(pd.Series(["1,375", "2,500"]))
    expect(cma_mark == "." and abs(float(coerce_numeric(pd.Series(["1,375", "2,500"])).sum()) - 3875.0) < 1e-9,
           "the mirrored column reads the same convention from the other side: ',' groups, so 1,375 + 2,500 is "
           "3,875 and not 3.875")
    expect(cma_note and "too big" in cma_note,
           "and its note names the other direction of error, because a European reading of a comma is a "
           "thousand times too big where a European reading of a point is a thousand times too small")
    expect(decimal_mark_report(pd.Series(["0.125", "1.375"]))[1] is None,
           "and one decisive value in the same column silences the note rather than hedging on a fact")
    # Nothing here is ambiguous, and a banner line on an ordinary column is how a banner stops being
    # read at all. Every one of these is a shape a real export carries.
    for vals, why in (
        (["1234.56", "99.00", "1200.00"], "two-decimal money"),
        (["1234", "56", "900"], "whole numbers"),
        (["1,234.56", "2,000.00"], "US grouped money"),
        (["1.234,56", "2.000,00"], "European grouped money"),
        (["1'234.56", "2'000.00"], "Swiss grouped money"),
        (["0.125", "1.375", "2.500"], "three decimals with a leading zero somewhere"),
        (["1.2345", "0.5"], "four decimals"),
        (["1234.567", "2000.500"], "three decimals over a four-digit lead"),
        (["10.50", "1.375"], "three decimals beside a two-decimal value"),
        (["42.5", "13.0", "0.0"], "one decimal"),
        (["-1,234.50", "900.00"], "a negative grouped value"),
        (["1234.56", "", "99.00"], "a blank in the middle"),
    ):
        expect(decimal_mark_report(pd.Series(vals))[1] is None,
               "no ambiguity line on %s (%s), which the column settles for itself" % (why, vals[0]))

    prices = pd.DataFrame({"part": ["P%03d" % i for i in range(4)],
                           "line": ["Hardware", "Hardware", "Consumables", "Consumables"],
                           "unit_cost": ["0.125", "0.250", "1.375", "2.500"]})
    pricecfg = {"title": "Unit costs", "as_of": today,
                "decision": "Whether the consumables line is repriced before the next supplier review.",
                "headline": [{"label": "Unit cost, all parts", "column": "unit_cost", "agg": "sum",
                              "format": "number", "decimals": 3}],
                "charts": [{"type": "bar", "label": "Unit cost by line", "value": "unit_cost", "agg": "sum",
                            "format": "number", "group_by": "line",
                            "caveat": "A sum of unit costs is not a spend figure; nothing here is multiplied "
                                      "by volume."}]}
    _uo, umeta = build(pricecfg, prices, path, tmp / "unit.html", quiet=True)
    expect(abs(umeta["tiles"][0]["value"] - 4.250) < 1e-9,
           "end to end, the hero figure over a three-decimal column is 4.250 and not 4,250.000 (%r)"
           % umeta["tiles"][0]["value"])
    expect(not any(t == "Ambiguous decimal mark" for t, _b in umeta["findings"]),
           "and a column the file settles for itself raises no banner line about it")

    ambiguous = pd.DataFrame({"part": ["P%03d" % i for i in range(6)],
                              "line": ["Hardware", "Consumables"] * 3,
                              "unit_cost": ["1.375", "2.500", "3.125", "4.750", "5.500", "6.250"]})
    _ao, ameta = build(pricecfg, ambiguous, path, tmp / "ambmark.html", quiet=True)
    amb_banner = [d for t, d in ameta["findings"] if t == "Ambiguous decimal mark"]
    expect(len(amb_banner) == 1 and amb_banner[0].startswith("unit_cost:"),
           "a column the file cannot settle reaches the data-quality banner, named")
    expect(abs(ameta["tiles"][0]["value"] - 23.5) < 1e-9,
           "and the figure under that banner is the point-decimal reading, 23.500 and not 23,500 (%r)"
           % ameta["tiles"][0]["value"])
    expect("Ambiguous decimal mark" in _ao.read_text(encoding="utf-8"),
           "and it is printed on the face of the artifact, not only on the console")
    _buf3 = _io.StringIO()
    with _ctx.redirect_stdout(_buf3):
        print_profile(profile_table(ambiguous), "unit-costs.csv")
    expect("unit_cost: every '.' in this column" in _buf3.getvalue(),
           "--profile raises the same sentence at Step 1, before a single chart is designed")

    # The same six values written to a CSV, where pandas types the column as float before anything
    # here sees it. That is the ordinary case - it is what an export of unit prices, FX rates or lab
    # readings does - and until the file's own text was kept it was also the case where the check
    # could not run at all: --profile said none of the checks fired and SKILL.md promised a banner
    # that never came. Measured 26 Aug 2026 on the run report's own sales export.
    csv_amb = tmp / "unit-costs.csv"
    csv_amb.write_text("part,line,unit_cost\n"
                       + "\n".join("P%03d,%s,%s" % (i, ["Hardware", "Consumables"][i % 2], v)
                                   for i, v in enumerate(["1.375", "2.500", "3.125",
                                                          "4.750", "5.500", "6.250"]))
                       + "\n", encoding="utf-8")
    cdf, cpath, _cs = load_table(str(csv_amb))
    expect(str(cdf["unit_cost"].dtype).startswith("float"),
           "pandas types a three-decimal CSV column as a float, which is what took the marks away")
    _co, cmeta = build(pricecfg, cdf, cpath, tmp / "csvamb.html", quiet=True)
    expect(abs(cmeta["tiles"][0]["value"] - 23.5) < 1e-9,
           "the figure over it is 23.500, the same as the text column: which way pandas happened to type "
           "the column cannot change the number on the page (%r)" % cmeta["tiles"][0]["value"])
    expect(any(t == "Ambiguous decimal mark" for t, _b in cmeta["findings"]),
           "and the banner still names it, read from the file's own text rather than from the parsed float")
    _buf4 = _io.StringIO()
    with _ctx.redirect_stdout(_buf4):
        print_profile(profile_table(cdf), "unit-costs.csv")
    expect("unit_cost: every '.' in this column" in _buf4.getvalue(),
           "and --profile raises it at Step 1 on the typed column too")
    # A European export of whole thousands, typed as a float by pandas the same way. This one really
    # IS a thousand out on the page, and the banner is the only thing that can catch it.
    euro = tmp / "euro-spend.csv"
    euro.write_text("part,line,unit_cost\n"
                    + "\n".join("P%03d,%s,%s" % (i, ["Hardware", "Consumables"][i % 2], v)
                                for i, v in enumerate(["1.375", "25.000", "3.125",
                                                       "4.750", "5.500", "6.250"]))
                    + "\n", encoding="utf-8")
    edf, epath, _es = load_table(str(euro))
    _eo, emeta = build(pricecfg, edf, epath, tmp / "euro.html", quiet=True)
    ebanner = [d for t, d in emeta["findings"] if t == "Ambiguous decimal mark"]
    expect(ebanner and "too small" in ebanner[0],
           "a European column of whole thousands is typed 25.000 -> 25.0 and loses the three digits that "
           "made it ambiguous; the file's own text still carries them, and the banner says which direction "
           "the error runs in")
    # and the ordinary clean file the rest of this suite is built on raises nothing, because a banner
    # line on every export is a banner nobody finishes reading.
    _buf5 = _io.StringIO()
    with _ctx.redirect_stdout(_buf5):
        print_profile(profile_table(df), "spend-export.csv")
    expect("cannot say" not in _buf5.getvalue() and "settles whether" not in _buf5.getvalue(),
           "and the two-decimal spend fixture, read the same way, raises no ambiguity line at all")
    print("verify: checking the day/month order, and dates the file cannot have")
    expect(detect_dayfirst(pd.Series(["31/07/2026", "01/07/2026"])) is True,
           "one value with a day past 12 settles the whole column as day-first")
    expect(detect_dayfirst(pd.Series(["07/31/2026", "07/01/2026"])) is False,
           "the mirror image settles it as month-first")
    expect(detect_dayfirst(pd.Series(["01/07/2026", "02/07/2026"])) is None,
           "a column where every value is 12 or under either way round cannot be told apart")
    uk = pd.DataFrame({"invoice_date": ["%02d/07/2026" % d for d in range(1, 32)],
                       "team": ["Alpha", "Beta"] * 15 + ["Alpha"],
                       "amount": [1000.0 + d for d in range(1, 32)]})
    ukprof = profile_table(uk)
    expect(ukprof.get("date_min") == "2026-07-01" and ukprof.get("date_max") == "2026-07-31",
           "a dd/mm/yyyy column profiles as one month, not as twelve (%s to %s)"
           % (ukprof.get("date_min"), ukprof.get("date_max")))
    ukcfg = {"title": "July invoices", "as_of": today, "date_column": "invoice_date",
             "decision": "Whether July's invoice run can be closed on time at this month's review.",
             "headline": [{"label": "Invoiced", "column": "amount", "agg": "sum", "format": "currency"}],
             "charts": [{"type": "bar", "label": "Invoiced by team", "value": "amount", "agg": "sum",
                         "format": "currency", "group_by": "team",
                         "caveat": "Two teams is a comparison, not a distribution; do not read a trend into it."}]}
    _uo, ukmeta = build(ukcfg, uk, path, tmp / "uk.html", quiet=True)
    expect(not any(t == "Gaps in the date range" for t, _b in ukmeta["findings"]),
           "one month of daily UK invoices is not spread across twelve months with eleven of them empty")

    typo = pd.DataFrame({"d": ["2026-08-0%d" % i for i in range(1, 8)] + ["2027-03-15"],
                         "g": ["A"] * 7 + ["B"], "amount": [100.0] * 8})
    tycfg = {"title": "Typo", "date_column": "d",
             "decision": "Whether the mis-keyed row changes what we do about the backlog.",
             "headline": [{"label": "Total", "column": "amount", "agg": "sum", "format": "currency"}],
             "charts": [{"type": "bar", "label": "By group", "value": "amount", "agg": "sum",
                         "format": "currency", "group_by": "g",
                         "caveat": "Two groups is a comparison, not a distribution; do not read a trend into it."}]}
    _to, tymeta = build(tycfg, typo, path, tmp / "typo.html", quiet=True)
    expect(date.fromisoformat(tymeta["as_of"]) <= date.today(),
           "a row dated in the future cannot become the page's as-of stamp (%s)" % tymeta["as_of"])
    expect(any(t == "Dates after today" for t, _b in tymeta["findings"]),
           "and the row dated after today is named in the banner rather than printed in the header")

    shares = pd.DataFrame({"team": ["A"] * 100 + ["B"] * 10 + ["C"] * 10,
                           "hours": [10.0] * 100 + [20.0] * 10 + [70.0] * 10})
    shcfg = {"title": "Hours", "as_of": today,
             "decision": "Whether hours move between the three teams before the next planning round.",
             "headline": [{"label": "Hours", "column": "hours", "agg": "sum", "format": "number"}],
             "charts": [{"type": "share", "label": "Share of average hours", "value": "hours", "agg": "mean",
                         "format": "number", "group_by": "team",
                         "caveat": "An average hides the spread, and the three bases are nothing like each other."}]}
    expect(refused("share chart with agg", build, shcfg, shares, path, tmp / "sh.html", quiet=True),
           "a share chart over a non-additive agg is refused, not drawn as percentages of a sum of means")
    shcfg["charts"][0]["agg"] = "sum"
    expect(capture_die(build, shcfg, shares, path, tmp / "sh2.html", quiet=True) == 0,
           "the same split with an additive agg still builds")

    dirty = pd.DataFrame({"amount": ["%.2f" % (400.0 + i) for i in range(180)] + ["pending"] * 20,
                          "region": ["R%d" % (i % 3) for i in range(200)]})
    dirty_cfg = {"title": "Orders", "as_of": today,
                 "decision": "Whether the unpriced orders are worth chasing before the month closes.",
                 "headline": [{"label": "Order value", "column": "amount", "agg": "sum", "format": "currency"}],
                 "charts": [{"type": "bar", "label": "Value by region", "value": "amount", "agg": "sum",
                             "format": "currency", "group_by": "region",
                             "caveat": "Region is stamped at intake and nobody restates it afterwards."}]}
    _do, dmeta = build(dirty_cfg, dirty, path, tmp / "dirty.html", quiet=True)
    junk_note = [d for t, d in dmeta["findings"] if t == "Values that are not numbers"]
    expect(len(junk_note) == 1 and "'pending'" in junk_note[0] and "180 rows" in junk_note[0],
           "20 rows reading 'pending' in a summed column reach the banner, named and counted")
    dprof = profile_table(dirty)
    expect([c for c in dprof["columns"] if c["name"] == "amount"][0].get("not_numeric") == 20,
           "and --profile counts them too, at the step that runs before any design")

    for bad, why in ((20260630, "an integer"), (["2026-06-30"], "a list"), ("30/06/2026", "a non-ISO string"),
                     ("2019-01-01", "earlier than the newest row in the file"),
                     ("2099-01-01", "in the future")):
        bcfg = json.loads(json.dumps(cfg))
        bcfg["as_of"] = bad
        expect(refused("as_of", build, bcfg, df, path, tmp / "as.html", quiet=True),
               "an as_of that is %s is refused" % why)
    good = json.loads(json.dumps(cfg))
    good["as_of"] = date.today().isoformat()
    outg, gmeta = build(good, df, path, tmp / "asok.html", quiet=True)
    expect(re.search(r"Data as of \d{1,2} \w+ \d{4}", outg.read_text(encoding="utf-8")) is not None,
           "a valid as_of later than the newest row is accepted and rendered as a real date")

    for bad_cfg, why, needle in (
        ({"format": "dollars"}, "an invalid format enum", "format 'dollars'"),
        ({"decimals": "2"}, "decimals given as a string", "decimals"),
        ({"decimals": 12}, "decimals out of range", "decimals"),
    ):
        ecfg = json.loads(json.dumps(cfg))
        ecfg["headline"][0].update(bad_cfg)
        expect(refused(needle, build, ecfg, df, path, tmp / "e.html", quiet=True),
               "%s is refused rather than silently dropping the currency symbol or raising a traceback" % why)
    ncfg = json.loads(json.dumps(cfg))
    ncfg["notes"] = "Credit notes are excluded."
    expect(refused("must be a LIST", build, ncfg, df, path, tmp / "n.html", quiet=True),
           "'notes' as a bare string is refused rather than rendered as one bullet per letter")

    print("verify: checking legibility and formatting")
    expect("--ink-muted:#6b6a65" in doc,
           "light-mode --ink-muted is the 5.28:1 value; the stamp, the tick labels, the trace lines and the "
           "small-base callout all ride on it")
    expect("--ink-muted:#898781" in doc, "dark mode keeps its own muted ink, which passes on the dark surface")
    expect(fmt_value(-592592628600.0, "currency", None, "$", compact=True) == "-$592.6B",
           "a negative currency reads -$592.6B, not $-592.6B")
    expect(fmt_value(-1234.5, "currency", 0, "$") == "-$1,234", "a negative currency figure signs before the symbol")
    wide = "日本電信電話株式会社 東日本事業部門"
    expect(text_width(truncate(wide, 27)) <= 27,
           "a full-width CJK label is truncated by rendered width, not character count")
    hair = bar_svg([("Big", 1000.0, 10), ("Tiny", 0.4, 2)], lambda v, compact=False: str(v), "c")
    expect(hair.count('class="bar"') == 2, "a bar too small to see is still drawn as a hairline, never omitted")
    neg = bar_svg([("Global Infrastructure & Renewables", -592592592600.0, 5),
                   ("日本電信電話株式会社 東日本事業部門", -6000.0, 5),
                   ("Small A", -12000.0, 5), ("Small B", -18000.0, 5)],
                  lambda v, compact=False: fmt_value(v, "currency", 0, "$"), "c")
    expect(neg.count('class="bar"') == 4, "all four bars of an all-negative chart are drawn")
    boxes = []
    for x, anchor, txt in re.findall(r'class="val" x="([\d.]+)" y="[\d.]+" text-anchor="(\w+)">([^<]+)<', neg):
        wpx = 6.6 * text_width(html.unescape(txt))
        left = float(x) if anchor == "start" else float(x) - wpx
        boxes.append((left, left + wpx, txt))
    expect(all(l >= 200 for l, _r, _t in boxes),
           "no value label reaches back into the 196px category-label column")
    expect(all(r <= 760 for _l, r, _t in boxes),
           "no value label runs off the right edge of the 760-unit viewBox")
    catw = [6.6 * text_width(html.unescape(t)) for t in re.findall(r'class="cat"[^>]*>([^<]+)<', neg)]
    expect(all(w <= 196 for w in catw),
           "every category label, CJK included, fits inside the space reserved for it")

    print("verify: checking the identifier guard")
    for colname, values, what in (
        ("contact", ["(415) 555-%04d" % i for i in range(600)], "telephone numbers"),
        ("patient", ["%s %s" % (a, b) for a in ("Margaret", "Jonathan", "Priya", "Aiko", "Tomas", "Lena")
                     for b in ("O'Hare", "Whitfield", "Nakamura", "Iqbal", "Sorensen", "Delacroix",
                               "Abara", "Rossi", "Larkin", "Petrov")] * 10, "personal names"),
        ("ref", ["withheld"] * 500 + ["person%d@acme.com" % i for i in range(100)], "late-appearing emails"),
    ):
        # the first few categories carry the money, so this test exercises the identifier
        # guard rather than the "Other is the longest bar" refusal
        pdf = pd.DataFrame({colname: values,
                            "amount": [1000.0 if i < 9 else 1.0 for i in range(len(values))]})
        pcfg2 = {"title": "T", "decision": "Whether to keep the intake desk open on Fridays this autumn.",
                 "as_of": today,
                 "headline": [{"label": "Rows", "agg": "count", "format": "integer"}],
                 "charts": [{"type": "bar", "label": "By " + colname, "value": "amount", "agg": "sum",
                             "format": "currency", "group_by": colname,
                             "caveat": "One row per contact, so a repeat contact counts twice here."}]}
        expect(refused("--allow-identifiers", build, pcfg2, pdf, path, tmp / "pii.html", quiet=True),
               "a column of %s is refused even when it is not the first 400 rows" % what)
        expect(capture_die(build, pcfg2, pdf, path, tmp / "pii.html", quiet=True, allow_ids=True) == 0,
               "--allow-identifiers is the only way past the %s guard" % what)
    okdf = pd.DataFrame({"office": ["New York", "Sao Paulo", "Cape Town"] * 200, "amount": [10.0] * 600})
    okcfg = {"title": "T", "decision": "Whether to keep the intake desk open on Fridays this autumn.",
             "as_of": today,
             "headline": [{"label": "Rows", "agg": "count", "format": "integer"}],
             "charts": [{"type": "bar", "label": "By office", "value": "amount", "agg": "sum",
                         "format": "currency", "group_by": "office",
                         "caveat": "Office is stamped at account creation and is never restated."}]}
    expect(capture_die(build, okcfg, okdf, path, tmp / "ok.html", quiet=True) == 0,
           "a two-word CITY column is not mistaken for a list of people")

    print("verify: checking small and awkward data")
    tiny_miss = pd.DataFrame({"amount": [10.0] * 991 + [float("nan")] * 9,
                              "grp": ["A", "B"] * 500})
    tcfg = {"title": "T", "decision": "Whether the blank amounts are worth chasing before the monthly review.",
            "as_of": today,
            "headline": [{"label": "Revenue", "column": "amount", "agg": "sum", "format": "currency"}],
            "charts": [{"type": "bar", "label": "By group", "value": "amount", "agg": "sum", "format": "currency",
                        "group_by": "grp",
                        "caveat": "Two groups is a comparison, not a distribution; do not read a trend into it."}]}
    _o, tmeta = build(tcfg, tiny_miss, path, tmp / "t.html", quiet=True)
    expect(any(t == "Missing values" for t, _ in tmeta["findings"]),
           "9 blanks in 1,000 rows (0.9%) still reach the banner; there is no rate below which a dropped row "
           "stops counting")

    dupcols = tmp / "dupcols.csv"
    dupcols.write_text("a,a,b\n1,2,3\n4,5,6\n", encoding="utf-8")
    ddf, _dp, _ds = load_table(str(dupcols))
    dprof = profile_table(ddf)
    expect(any("repeated column headers" in n for n in dprof["notes"]),
           "a file with two columns of the same name says so in PROBLEMS FOUND")
    spacedup = tmp / "spacedup.csv"
    spacedup.write_text("amount, amount ,team\n1.375,2.500,A\n3.125,4.750,B\n", encoding="utf-8")
    expect(refused("once the spaces around them are trimmed", load_table, str(spacedup)),
           "and two headers that differ only by the spaces around them are refused by name, rather than "
           "collapsing into one column and turning the next line into a traceback")

    # An --out that would destroy something. The dashboard is written wherever it is pointed, and
    # the export is in memory by then, so the only defence is refusing before the write.
    expect(refused("destroy the file every figure came from", build, cfg, df, path, str(path), quiet=True),
           "writing the dashboard over the export it was built from is refused, with the path to use instead")
    keepme = tmp / "board-notes.md"
    keepme.write_text("Q3 board notes\n", encoding="utf-8")
    expect(refused("not an HTML page", build, cfg, df, path, keepme, quiet=True)
           and keepme.read_text(encoding="utf-8") == "Q3 board notes\n",
           "and an existing file that is not an HTML page is refused unread rather than overwritten")
    expect(capture_die(build, cfg, df, path, tmp / "board-notes.html", quiet=True) == 0,
           "while an ordinary .html path, existing or not, still builds")

    print("verify: checking the multi-sheet path")
    book = make_sheets_fixture(tmp)
    expect(refused("Re-run with --sheet", load_table, str(book)),
           "a workbook with several sheets is refused rather than silently read as sheet 1")
    expect(refused("no sheet called", load_table, str(book), "Nope"),
           "a sheet name that is not in the workbook is refused")
    bdf, bpath, bsheet = load_table(str(book), "Final Q2")
    expect(bsheet == "Final Q2" and len(bdf) == 40, "--sheet reads the named sheet")
    bcfg2 = json.loads(json.dumps(cfg))
    bcfg2["filter"] = {"column": "status", "equals": ["Issued"]}
    bcfg2["charts"] = [bcfg2["charts"][1]]
    bcfg2["headline"] = [bcfg2["headline"][0]]
    outb, _bm = build(bcfg2, bdf, bpath, tmp / "book.html", quiet=True, sheet_used=bsheet)
    expect("sheet &#x27;Final Q2&#x27;" in outb.read_text(encoding="utf-8")
           or "sheet 'Final Q2'" in outb.read_text(encoding="utf-8"),
           "the sheet the figures came from is named on the face of the artifact")

    print("verify: checking the failure paths")
    expect(capture_die(load_table, str(tmp / "nope.csv")) != 0, "missing file exits non-zero")
    (tmp / "notes.docx").write_bytes(b"not a table")
    expect(capture_die(load_table, str(tmp / "notes.docx")) != 0, "unreadable file type exits non-zero")

    nonum = df.copy()
    nonum["amount"] = "n/a"            # the column exists but nothing in it is a number
    expect(capture_die(build, cfg, nonum, path, tmp / "x.html", quiet=True) != 0,
           "a column that is present but not numeric is refused for sum and median")
    missing_col = df.drop(columns=["amount"])
    expect(capture_die(build, cfg, missing_col, path, tmp / "x2.html", quiet=True) != 0,
           "a config naming a column the file does not have exits non-zero")
    # ...and a file with no numeric column at all is NOT that case. A survey, ticket or
    # headcount export with nothing summable still builds under agg 'count', which is what
    # SKILL.md's own worked example leads with. The old assertion here dropped 'amount' from
    # the file while leaving it in the config, so it proved the line above and nothing more,
    # and --profile told the operator the file "cannot be headlined".
    countable = pd.DataFrame({"survey_id": ["S%03d" % i for i in range(300)],
                              "answer": ["Yes", "No", "Maybe"] * 100,
                              "channel": ["Email", "Web", "Phone"] * 100})
    count_cfg = {"title": "Survey responses", "as_of": today,
                 "decision": "Whether the phone channel stays open for next year's survey.",
                 "headline": [{"label": "Responses", "agg": "count", "format": "integer"}],
                 "charts": [{"type": "bar", "label": "Responses by channel", "agg": "count",
                             "format": "integer", "group_by": "channel",
                             "caveat": "Channel is recorded at intake, so a respondent who switched counts once."}]}
    expect(capture_die(build, count_cfg, countable, path, tmp / "x3.html", quiet=True) == 0,
           "a file with no numeric column at all still builds under agg 'count'")

    baddate = df.copy()
    baddate["spend_date"] = "not a date"
    expect(capture_die(build, cfg, baddate, path, tmp / "y.html", quiet=True) != 0,
           "an unparseable date column exits non-zero")

    empty_cfg = json.loads(json.dumps(cfg))
    empty_cfg["filter"] = {"column": "status", "equals": ["Nonexistent status"]}
    expect(capture_die(build, empty_cfg, df, path, tmp / "z.html", quiet=True) != 0,
           "a filter that removes every row exits non-zero")

    nodec = json.loads(json.dumps(cfg))
    nodec["decision"] = "review"
    expect(capture_die(build, nodec, df, path, tmp / "w.html", quiet=True) != 0,
           "a config with no real decision is refused")

    nocav = json.loads(json.dumps(cfg))
    nocav["charts"] = [dict(nocav["charts"][1], caveat="")]
    expect(capture_die(build, nocav, df, path, tmp / "v.html", quiet=True) != 0,
           "a chart with no misleading-about note is refused")

    # A chart names its column "value" and a headline tile names it "column". Nothing about the
    # shape of a config says which is which, so the refusal has to name the swap: an agent that
    # guessed from the tiles beside it spent a round trip on this in the run report.
    swapped = json.loads(json.dumps(cfg))
    swapped["charts"][0]["column"] = swapped["charts"][0].pop("value")
    expect(refused('rename "column": "amount" to "value": "amount"', build, swapped, df, path,
                   tmp / "sw1.html", quiet=True),
           "a chart that names its column 'column' is refused with the key to write instead")
    swapped2 = json.loads(json.dumps(cfg))
    swapped2["headline"][0]["value"] = swapped2["headline"][0].pop("column")
    expect(refused('rename "value": "amount" to "column": "amount"', build, swapped2, df, path,
                   tmp / "sw2.html", quiet=True),
           "and a headline tile that names its column 'value' is refused the same way, mirrored")

    pii = df.copy()
    pii["client email"] = ["p%d@example.com" % i for i in range(len(pii))]
    pii_cfg = json.loads(json.dumps(cfg))
    pii_cfg["charts"] = [dict(pii_cfg["charts"][1], group_by="client email")]
    expect(capture_die(build, pii_cfg, pii, path, tmp / "u.html", quiet=True) != 0,
           "grouping by an email column is refused unless explicitly allowed")

    print("verify: checking the command line itself, from a different working directory")
    me = str(Path(__file__).resolve())
    cfg_path = tmp / "cfg.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    for argv, want in (
        (["--example"], 0),
        (["--example", "snapshot"], 0),
        (["--input", str(src), "--profile"], 0),
        (["--input", str(src), "--profile", "--json"], 0),
        (["--input", str(src), "--config", str(cfg_path), "--out", str(tmp / "cli.html")], 0),
        (["--input", str(src)], 1),                          # no --config
        (["--input", str(tmp / "nope.csv"), "--profile"], 1),
        (["--input", str(src), "--config", str(tmp / "nope.json")], 1),
        (["--input", str(book), "--profile"], 1),            # multi-sheet, no --sheet
    ):
        p = subprocess.run([sys.executable, me] + argv, cwd="/", capture_output=True, text=True)
        expect(p.returncode == want, "CLI %s from cwd=/ exits %d" % (" ".join(a.split("/")[-1] for a in argv), want))
        if want:
            expect(p.stderr.strip().startswith("dashboard-this:") and "Traceback" not in p.stderr,
                   "CLI %s fails with one human line, not a traceback" % " ".join(a.split("/")[-1] for a in argv))
    ex = subprocess.run([sys.executable, me, "--example"], cwd="/", capture_output=True, text=True)
    expect(json.loads(ex.stdout)["title"], "--example emits parseable JSON with a title")
    exs = subprocess.run([sys.executable, me, "--example", "snapshot"], cwd="/", capture_output=True, text=True)
    snap = json.loads(exs.stdout)
    expect(snap.get("date_column") and snap.get("as_of")
           and not any(c["type"] == "line" for c in snap["charts"]),
           "--example snapshot keeps the date column for the staleness banner, sets as_of, and plots no time axis")
    expect((tmp / "cli.html").exists(), "the CLI writes the artifact to the path it was given, from another cwd")
    assert_inert((tmp / "cli.html").read_text(encoding="utf-8"), "built through the CLI")

    print("\nVERIFY PASSED. Artifact checked: %s" % out.name)
    return 0


# --------------------------------------------------------------------------
# cli
# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(
        prog="build_dashboard.py",
        description="Profile an export, then build one self-contained HTML dashboard from it.")
    ap.add_argument("--input", help="the CSV, TSV or XLSX export")
    ap.add_argument("--sheet", help="sheet name, for a multi-sheet workbook")
    ap.add_argument("--config", help="JSON config: title, decision, headline figures, charts")
    ap.add_argument("--out", default="./dashboard.html", help="output HTML path (default ./dashboard.html)")
    ap.add_argument("--profile", action="store_true", help="report what is wrong with the file and stop")
    ap.add_argument("--json", action="store_true", help="with --profile, emit JSON instead of a table")
    ap.add_argument("--date-column", help="with --profile, the column to check for gaps")
    ap.add_argument("--example", nargs="?", const="time", choices=("time", "snapshot"), default=None,
                    help="print a complete worked config and stop: 'time' (default, has a line chart) or "
                         "'snapshot' (a file with one as-of mark per row and no time chart)")
    ap.add_argument("--allow-identifiers", action="store_true",
                    help="permit a column that looks like a personal identifier")
    ap.add_argument("--verify", action="store_true", help="self-test on a fixture with deliberate defects")
    args = ap.parse_args()

    if args.verify:
        sys.exit(verify())
    if args.example:
        print(json.dumps(EXAMPLE_SNAPSHOT if args.example == "snapshot" else EXAMPLE, indent=2))
        return
    if not args.input:
        die("--input is required. Give the CSV or XLSX export. Use --example to see a config.")

    df, path, sheet_used = load_table(args.input, args.sheet)

    if args.profile:
        print_profile(profile_table(df, args.date_column), path.name, as_json=args.json)
        return

    if not args.config:
        die("--config is required to build. Run --profile first to see the columns, then --example for the shape.")
    cfg_path = Path(args.config).expanduser()
    if not cfg_path.exists():
        die("config file not found: %s" % cfg_path)
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die("config is not valid JSON (%s at line %d)" % (exc.msg, exc.lineno))

    build(cfg, df, path, args.out, allow_ids=args.allow_identifiers, sheet_used=sheet_used)


if __name__ == "__main__":
    main()
