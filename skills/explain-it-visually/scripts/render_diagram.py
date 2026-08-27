#!/usr/bin/env python3
"""Render a structured diagram spec into a self-contained SVG, a wrapper HTML
file and an editable copy of the source spec.

Every painted element carries explicit fill and stroke attributes, so the SVG
renders correctly in a slide deck, a word processor or an email client that
ignores stylesheets. The embedded stylesheet only supplies the dark-mode
alternative for viewers that support it. No network, no CDN, no external
fonts, no stored state.
"""

import argparse
import base64
import json
import math
import sys
from datetime import date
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_MAX_NODES = 12
VALID_TYPES = ("flow", "tree", "timeline", "matrix", "network")
VALID_KINDS = ("step", "decision", "terminal")

# A line means different things and has to look different. "direct" is the
# relationship the diagram is about -- the next step, the line of authority,
# the holding. The other two exist because drawing a fee or a severance in the
# same stroke as a holding is how an entity chart gets misread.
VALID_EDGE_KINDS = ("direct", "service", "structural")

# How much clear space every label and every line must keep from anything it
# does not belong to. Three pixels reads as contact once a 1.4px stroke is
# antialiased and the page is printed, so the floor is six.
CLEARANCE = 6.0


class SpecError(Exception):
    """A problem with the spec that the user has to fix."""


# --------------------------------------------------------------------------
# Text metrics.
#
# The advance widths below are the real advances of DejaVu Sans and DejaVu Sans
# Bold, read from the shipped font at 2000 upm and rounded up. DejaVu is the
# widest of the faces a `system-ui` stack lands on in practice (it beats
# Liberation/Arial by ~10% and Helvetica by more), so a string that fits here
# fits when Arial, Liberation, Roboto or San Francisco renders it.
#
# Anything outside this table gets a per-script advance from _adv(). A CJK
# ideograph, a Hangul syllable or an emoji is full-width -- one em or more --
# and guessing 0.62em for it, as a single fallback number does, under-measures
# it by 60% and spills the text out of the box. --verify re-measures every
# string against the real font files and fails on any real overflow, so a wrong
# number here is caught rather than shipped.
# --------------------------------------------------------------------------

_ORD = (" !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`"
        "abcdefghijklmnopqrstuvwxyz{|}~")

_W = dict(zip(_ORD, [
    0.318, 0.401, 0.46, 0.838, 0.636, 0.95, 0.78, 0.275, 0.39, 0.39, 0.5,
    0.838, 0.318, 0.361, 0.318, 0.337, 0.636, 0.636, 0.636, 0.636, 0.636,
    0.636, 0.636, 0.636, 0.636, 0.636, 0.337, 0.337, 0.838, 0.838, 0.838,
    0.531, 1.0, 0.684, 0.686, 0.698, 0.77, 0.632, 0.575, 0.775, 0.752, 0.295,
    0.295, 0.656, 0.557, 0.863, 0.748, 0.787, 0.603, 0.787, 0.695, 0.635,
    0.611, 0.732, 0.684, 0.989, 0.685, 0.611, 0.685, 0.39, 0.337, 0.39, 0.838,
    0.5, 0.5, 0.613, 0.635, 0.55, 0.635, 0.615, 0.352, 0.635, 0.634, 0.278,
    0.278, 0.579, 0.278, 0.974, 0.634, 0.612, 0.635, 0.635, 0.411, 0.521,
    0.392, 0.634, 0.592, 0.818, 0.592, 0.592, 0.525, 0.636, 0.337, 0.636,
    0.838]))

_WB = dict(zip(_ORD, [
    0.348, 0.456, 0.521, 0.838, 0.696, 1.002, 0.872, 0.306, 0.457, 0.457,
    0.523, 0.838, 0.38, 0.415, 0.38, 0.365, 0.696, 0.696, 0.696, 0.696, 0.696,
    0.696, 0.696, 0.696, 0.696, 0.696, 0.4, 0.4, 0.838, 0.838, 0.838, 0.58,
    1.0, 0.774, 0.762, 0.734, 0.83, 0.683, 0.683, 0.821, 0.837, 0.372, 0.372,
    0.775, 0.637, 0.995, 0.837, 0.85, 0.733, 0.85, 0.77, 0.72, 0.682, 0.812,
    0.774, 1.103, 0.771, 0.724, 0.725, 0.457, 0.365, 0.457, 0.838, 0.5, 0.5,
    0.675, 0.716, 0.593, 0.716, 0.678, 0.435, 0.716, 0.712, 0.343, 0.343,
    0.665, 0.343, 1.042, 0.712, 0.687, 0.716, 0.716, 0.493, 0.595, 0.478,
    0.712, 0.652, 0.924, 0.645, 0.652, 0.582, 0.712, 0.365, 0.712, 0.838]))

# Codepoint ranges that are full-width (or wider) in every font that has them:
# Hangul, CJK ideographs and radicals, Hiragana, Katakana, Hangul syllables,
# CJK compatibility, full-width forms, and the emoji planes.
_WIDE_RANGES = (
    (0x1100, 0x115F), (0x2E80, 0xA4CF), (0xA960, 0xA97F), (0xAC00, 0xD7A3),
    (0xF900, 0xFAFF), (0xFE10, 0xFE19), (0xFE30, 0xFE6F), (0xFF00, 0xFF60),
    (0xFFE0, 0xFFE6), (0x1F300, 0x1FAFF), (0x20000, 0x3FFFD),
)
# Combining marks add no advance of their own.
_ZERO_RANGES = ((0x0300, 0x036F), (0x200B, 0x200F), (0xFE00, 0xFE0F))

WIDE_ADV = 1.05          # one em, plus a little, for a full-width glyph
FALLBACK_ADV = 0.62      # a Latin-ish letter the table does not carry


def _adv(ch, table):
    v = table.get(ch)
    if v is not None:
        return v
    o = ord(ch)
    for a, b in _ZERO_RANGES:
        if a <= o <= b:
            return 0.0
    for a, b in _WIDE_RANGES:
        if a <= o <= b:
            return WIDE_ADV
    return FALLBACK_ADV


# A small cushion on top of real DejaVu advances, for hinting and for the
# rounding a rasteriser does at small sizes.
_SAFETY = 1.02
# system-ui at weight 500 is a medium face where one exists and the regular
# face where it does not; it never reaches bold width.
_MEDIUM = 1.05


def measure(text, size, weight="400", ls=0.0):
    """Approximate rendered width in px. Over-estimates on purpose."""
    s = str(text)
    w = str(weight)
    heavy = w in ("600", "700", "800", "900", "bold")
    table = _WB if heavy else _W
    total = sum(_adv(ch, table) for ch in s)
    k = 1.0 if heavy else (_MEDIUM if w == "500" else 1.0)
    return total * float(size) * k * _SAFETY + ls * len(s)


# --------------------------------------------------------------------------
# Colour tokens and the paint table. One source of truth for the presentation
# attributes, the dark-mode stylesheet and the verifier.
# --------------------------------------------------------------------------

# Every ink token here is held to WCAG AA (4.5:1) against every surface it can
# land on, in both tables. --verify computes the contrast and fails below 4.5.
# The INFERRED tag is the safety marker this whole skill turns on, so it is
# painted in ink2, not in muted, and set at 11px rather than 9.5px.
LIGHT = {
    "surface": "#fcfcfb", "node-fill": "#ffffff", "node-stroke": "#86857d",
    "ink": "#0b0b0b", "ink2": "#4a4946", "muted": "#67665f",
    "hair": "#dcdbd3", "accent": "#1b5fb0", "warn": "#a52a26",
    "group-fill": "#f1f0ec", "wash": "#f4f3ef", "infer-fill": "#f7f6f3",
}
DARK = {
    "surface": "#1a1a19", "node-fill": "#242423", "node-stroke": "#7d7c74",
    "ink": "#ffffff", "ink2": "#d3d2c8", "muted": "#aeaca3",
    "hair": "#3d3d38", "accent": "#7fb2f2", "warn": "#f0a09b",
    "group-fill": "#212120", "wash": "#202020", "infer-fill": "#2e2e2b",
}

# Surfaces a glyph can be painted on, per theme. The verifier checks every text
# class against all of them.
TEXT_BACKDROPS = ("surface", "node-fill", "group-fill", "wash", "infer-fill")

# Long dash: reserved for "the source did not state this", on any element.
DASH = "5 3.5"
# Fine dot: a service line. Deliberately unlike DASH at a glance and unlike it
# under a magnifier, so the two never trade places in a reader's head.
DOT = "1.4 3.4"
# Long dash then a dot: a service line the source did not confirm. It is the two
# meanings composed rather than one overwriting the other.
#
# The overwriting version shipped. Marking a fee line `inferred` repainted it with
# plain DASH, byte-identical to an unconfirmed ownership line, so on an entity chart
# the difference between an unconfirmed fee and an unconfirmed holding came down to
# whether a nine-pixel arrowhead was filled -- and the key still printed "a dotted
# line with a hollow head is a service" beside a dotted sample, with no dotted line
# anywhere on the picture. Step 4.5 of SKILL.md tells the reader to check the key
# against the drawing; on that diagram the check failed.
#
# Kind is the load-bearing claim: a fee misread as ownership is a lawyer's error.
# Confidence must never erase it.
DOTDASH = "5 3.4 1.4 3.4"

CLASS_PAINT = {
    "plane": {"fill": "$surface"},
    "b": {"fill": "$node-fill", "stroke": "$node-stroke", "stroke-width": "1.25"},
    "b-t": {"fill": "$node-fill", "stroke": "$accent", "stroke-width": "1.6"},
    "b-i": {"fill": "$infer-fill", "stroke": "$node-stroke",
            "stroke-width": "1.25", "stroke-dasharray": DASH},
    "b-t-i": {"fill": "$infer-fill", "stroke": "$accent",
              "stroke-width": "1.6", "stroke-dasharray": DASH},
    "cell": {"fill": "none", "stroke": "$hair", "stroke-width": "1"},
    "cell-w": {"fill": "$wash", "stroke": "none"},
    "cell-i": {"fill": "$infer-fill", "stroke": "$node-stroke",
               "stroke-width": "1.1", "stroke-dasharray": DASH},
    "grp": {"fill": "$group-fill", "stroke": "$hair", "stroke-width": "1"},
    "edge": {"fill": "none", "stroke": "$ink2", "stroke-width": "1.4",
             "stroke-linecap": "round", "stroke-linejoin": "round"},
    "edge-i": {"fill": "none", "stroke": "$muted", "stroke-width": "1.4",
               "stroke-dasharray": DASH, "stroke-linecap": "round",
               "stroke-linejoin": "round"},
    "edge-svc": {"fill": "none", "stroke": "$muted", "stroke-width": "1.15",
                 "stroke-dasharray": DOT, "stroke-linecap": "round",
                 "stroke-linejoin": "round"},
    "edge-svc-i": {"fill": "none", "stroke": "$muted", "stroke-width": "1.15",
                   "stroke-dasharray": DOTDASH, "stroke-linecap": "round",
                   "stroke-linejoin": "round"},
    "edge-str": {"fill": "none", "stroke": "$ink2", "stroke-width": "1.3",
                 "stroke-linecap": "round", "stroke-linejoin": "round"},
    "edge-str-i": {"fill": "none", "stroke": "$muted", "stroke-width": "1.3",
                   "stroke-dasharray": DASH, "stroke-linecap": "round",
                   "stroke-linejoin": "round"},
    "arw": {"fill": "$ink2", "stroke": "none"},
    "arw-i": {"fill": "$muted", "stroke": "none"},
    # An open chevron, never filled: a service line does not carry the solid
    # head that reads as a holding.
    "arw-o": {"fill": "none", "stroke": "$muted", "stroke-width": "1.3",
              "stroke-linecap": "round", "stroke-linejoin": "round"},
    # A hollow diamond at the tail of a structural line.
    "dia": {"fill": "$surface", "stroke": "$ink2", "stroke-width": "1.3"},
    "dia-i": {"fill": "$infer-fill", "stroke": "$muted", "stroke-width": "1.3"},
    "axis": {"fill": "none", "stroke": "$accent", "stroke-width": "1.6",
             "stroke-linecap": "round"},
    "hair": {"fill": "none", "stroke": "$hair", "stroke-width": "1"},
    "arc": {"fill": "none", "stroke": "$node-stroke", "stroke-width": "2.5",
            "stroke-linecap": "round"},
    "dot": {"fill": "$accent", "stroke": "$surface", "stroke-width": "2"},
    "lbl-bg": {"fill": "$surface", "stroke": "none"},
}

# cls -> (size, weight, fill token, letter-spacing px, uppercase)
TEXT_STYLES = {
    "t-title": (20, "600", "$ink", 0.0, False),
    "t-sub": (13, "400", "$ink2", 0.0, False),
    "t-node": (13, "500", "$ink", 0.0, False),
    "t-note": (11, "400", "$ink2", 0.0, False),
    "t-edge": (11, "400", "$ink2", 0.0, False),
    "t-when": (11, "500", "$ink2", 0.0, False),
    "t-key": (11, "400", "$ink2", 0.0, False),
    "t-warn": (11, "700", "$warn", 0.0, False),
    "t-tag": (11, "700", "$ink2", 0.6, True),
    "t-group": (11, "700", "$ink2", 0.85, True),
    "t-hdr": (11, "600", "$ink2", 0.0, False),
}


def _srgb(hexstr):
    h = hexstr.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _lum(hexstr):
    def f(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in _srgb(hexstr))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg):
    a, b = _lum(fg), _lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)

FONT_STACK = ('system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", '
              "Arial, sans-serif")


def tok(v, table):
    return table[v[1:]] if isinstance(v, str) and v.startswith("$") else v


def paint(cls, table=LIGHT):
    d = CLASS_PAINT[cls]
    out = [f'class="{cls}"']
    out += [f'{k}="{tok(v, table)}"' for k, v in d.items()]
    return " ".join(out)


def theme_rules(prefix, table):
    """CSS that repaints every class for one theme, with literal colours."""
    rules = []
    for cls, d in CLASS_PAINT.items():
        props = {k: tok(v, table) for k, v in d.items()
                 if isinstance(v, str) and v.startswith("$")}
        if props:
            body = "".join(f"{k}:{v};" for k, v in props.items())
            rules.append(f"{prefix} .{cls}{{{body}}}")
    for cls, (_s, _w, fillv, _ls, _u) in TEXT_STYLES.items():
        rules.append(f"{prefix} .{cls}{{fill:{tok(fillv, table)};}}")
    return "".join(rules)


def svg_css():
    # The print block comes last and repaints light. Without it, an SVG opened
    # on a machine in dark mode prints as a black slab, on paper that is white.
    return ("@media (prefers-color-scheme:dark){"
            + theme_rules("svg.dg", DARK) + "}"
            + "@media print{" + theme_rules("svg.dg", LIGHT) + "}")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def plural(n, word, suffix="s"):
    """"1 stated relationships" printed on the face of a board pack once."""
    return f"{n} {word}" + ("" if n == 1 else suffix)


def lh(size):
    return round(size * 1.38, 1)


def eff_width(s, cls):
    size, weight, _fill, ls, upper = TEXT_STYLES[cls]
    t = str(s).upper() if upper else str(s)
    return measure(t, size, weight, ls)


def _too_long(what, s, keep, total, max_w, cls):
    """Refuse rather than cut. A silently shortened label is the failure this
    whole skill exists to prevent: the reader sees a sentence that looks
    complete and is not."""
    room = max(8, int(len(str(s)) * keep / max(total, 1)) - 3)
    raise SpecError(
        f'{what} does not fit and would be cut off mid-sentence: "{s}". '
        f"Nothing here is silently shortened, so this is a refusal, not a "
        f"warning. Shorten it to about {room} characters, move the detail into "
        f'"note", or raise "node_width".')


def wrap(text, cls, max_w, max_lines=None, on_truncate=None):
    """Greedy wrap using the class's own metrics. Hard-breaks a long word.

    With `max_lines` set, overflowing the line budget raises rather than
    truncating: see _too_long."""
    words = str(text).split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if eff_width(trial, cls) <= max_w or not cur:
            if eff_width(trial, cls) > max_w and not cur:
                piece = ""
                for ch in w:
                    if eff_width(piece + ch, cls) > max_w and piece:
                        lines.append(piece)
                        piece = ch
                    else:
                        piece += ch
                cur = piece
                continue
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if not lines:
        lines = [""]
    if max_lines and len(lines) > max_lines:
        _too_long(on_truncate or "a piece of text", text,
                  max_lines, len(lines), max_w, cls)
    return lines


def fit(s, cls, max_w, on_truncate=None):
    """A single-line slot. Too long is a refusal, never a quiet trim."""
    s = str(s)
    if eff_width(s, cls) <= max_w:
        return s
    fits = s
    while fits and eff_width(fits, cls) > max_w:
        fits = fits[:-1]
    _too_long(on_truncate or "a piece of text", s,
              max(len(fits), 1), max(len(s), 1), max_w, cls)


def text(x, y, s, cls, anchor="start", maxw=None):
    size, weight, fillv, ls, upper = TEXT_STYLES[cls]
    body = str(s).upper() if upper else str(s)
    a = [f'class="{cls}"', f'x="{x:.1f}"', f'y="{y:.1f}"',
         f'font-size="{size}"', f'font-weight="{weight}"',
         f'fill="{tok(fillv, LIGHT)}"']
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if ls:
        a.append(f'letter-spacing="{ls}"')
    if maxw:
        a.append(f'data-maxw="{maxw:.1f}"')
    return "<text " + " ".join(a) + f">{esc(body)}</text>"


# --------------------------------------------------------------------------
# Spec loading and validation
# --------------------------------------------------------------------------

_SMART_QUOTES = "\u2018\u2019\u201c\u201d"


def _json_hint(raw, err):
    """Name the edit that fixes the file, not just the position that broke it.

    The spec is hand-written, and everyone hand-writing one hits the same two
    first: a comma after the last entry in a list or an object, and a curly
    quote carried in from a document. `json` reports those as "Expecting
    property name enclosed in double quotes", which tells anyone who does not
    already read JSON nothing they can act on. So each candidate repair is
    applied to a copy and re-parsed: the hint is only given when it is the
    repair that actually makes the file load, and where none of them does the
    message falls back to the three usual causes rather than guessing."""
    import re
    straight = raw
    for ch in _SMART_QUOTES:
        straight = straight.replace(ch, '"')
    candidates = (
        (re.sub(r",(\s*[}\]])", r"\1", raw),
         "there is a comma after the last entry in a list or an object, and "
         "JSON does not allow one: delete that comma"),
        (straight,
         "the file contains a curly quote where JSON needs the straight \" "
         "character -- usually from text pasted out of a document: retype "
         "those quote marks"),
        (re.sub(r",(\s*[}\]])", r"\1", straight),
         "the file has both a comma after a last entry and a curly quote where "
         'JSON needs a straight " character: delete that comma and retype '
         "those quote marks"),
    )
    for fixed, hint in candidates:
        if fixed == raw:
            continue
        try:
            json.loads(fixed)
        except json.JSONDecodeError:
            continue
        return hint + ", then re-run the identical command"
    if err.msg.startswith("Expecting ',' delimiter"):
        return ("a comma is missing between two entries: put one at the end of "
                "the entry above the position named, then re-run the identical "
                "command")
    if err.msg.startswith("Unterminated string"):
        return ('the closing " is missing from the text that starts at the '
                "position named, or the file stops before its end: close that "
                "quote, then re-run the identical command")
    if err.msg.startswith("Invalid control character"):
        return ("a line break falls inside a piece of text, which JSON does "
                'not allow: either the closing " is missing from the text on '
                "the line named, or a sentence has been split across two "
                "lines and needs joining onto one, then re-run the identical "
                "command")
    return ("it is one of the three usual causes: a comma after the last entry "
            "in a list or an object (delete it), a curly quote where JSON "
            'needs a straight " character (retype it), or a missing comma '
            "between two entries (add it). If none of those is it, run the "
            "renderer with --example, copy that spec and edit it in place")


def load_spec(path):
    p = Path(path)
    if not p.exists():
        raise SpecError(
            f"spec file not found: {p}. --spec takes the path of the JSON "
            "spec, written out before this command runs; --out takes the same "
            "path without the .spec.json ending, and decides where the three "
            "files land. Both are safest as absolute paths.")
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as e:
        raise SpecError(f"cannot read spec file {p}: {e}")
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as e:
        lines = raw.splitlines()
        shown = lines[e.lineno - 1].strip() if 0 < e.lineno <= len(lines) else ""
        where = f"line {e.lineno}, column {e.colno}"
        if shown:
            where += f' (that line reads: {shown[:120]})'
        raise SpecError(f"spec is not valid JSON ({p}): {e.msg} at {where}. "
                        f"Most likely {_json_hint(raw, e)}.")
    if not isinstance(spec, dict):
        raise SpecError(
            "spec must be a JSON object at the top level: the file has to "
            'start with { and end with }, with "type", "title" and the rest '
            "inside it. Run the renderer with --example to see the shape.")
    return spec


def _req_str(spec, key, why):
    v = spec.get(key)
    if not isinstance(v, str) or not v.strip():
        raise SpecError(f'spec is missing "{key}": {why}')
    return v.strip()


# Closed allowlists. Anything in the spec is copied verbatim into the HTML the
# user is told they can forward as a single attachment, and into the .spec.json
# beside it. A key the renderer does not draw would travel inside a file
# nobody reviews by looking at the picture, so an unknown key is refused.
# The list is per type, because a field only counts as drawn on the type that
# draws it. "when" is a date on a timeline and nothing anywhere else; "rows"
# and "cols" build a matrix, and "options_axis" says which of those two the
# options run along and prints that in the key. Allowing one everywhere
# read as leniency and was the same leak: a date put on a flow step drew
# nothing, raised nothing, and still travelled into the file the user forwards.
_TOP_KEYS = {
    "type", "direction", "directed", "title", "subtitle", "why_this_type",
    "source", "simplified_away", "assumptions", "nodes", "edges",
    "node_width", "max_nodes",
}
_TOP_KEYS_BY_TYPE = {"matrix": {"rows", "cols", "options_axis"}}
_NODE_KEYS = {"id", "label", "note", "inferred"}
_NODE_KEYS_BY_TYPE = {
    "flow": {"kind", "group"},
    "tree": {"kind", "group"},
    "network": {"kind", "group"},
    "timeline": {"kind", "group", "when"},
    # "group" is let through on a matrix only so the matrix check further down
    # can refuse it in its own words; nothing on a matrix draws it.
    "matrix": {"group", "row", "col"},
}
_EDGE_KEYS = {"from", "to", "label", "kind", "inferred", "directed"}
_HEAD_KEYS = {"id", "label"}

_LEAK_HINT = ("Everything in the spec is copied verbatim into the HTML the "
              "user is told to forward and into the .spec.json beside it, so "
              "a field the renderer never draws would travel unseen. Delete "
              "it, or move the content into a node label or note.")

# Numeric knobs, with the range each one is drawable in and why.
_NUM_LIMITS = (
    ("node_width", 90, 600,
     "A negative width makes every <rect> invalid, so a conforming viewer "
     "disables the box and the label floats free while the script still "
     "reports success. A huge one makes an SVG nothing will rasterise."),
    ("max_nodes", 1, 40,
     "Below one nothing can be drawn; above forty the picture is a blank "
     "strip whatever flag is passed."),
)

# No layout survives this, with or without --allow-crowded.
HARD_MAX_NODES = 40

_NUM_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
              "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
              "twelve": 12}

# A number word is a claim about the drawing only when it is attached to one of
# these. "Three options" is checkable; "the two siblings own it between them" is
# a sentence about the world, and refusing that sent drafters in circles looking
# for a count they were never making.
#
# Each noun below is a count of one particular thing, and the noun the number is
# attached to decides which count it is held against. Pooling every count on the
# page into one set and accepting any match was the same as not reading the noun
# at all: a matrix with nine cells, three criteria and three options accepted
# "Eight criteria compared", a false claim printed in the HTML header beside a
# picture that shows three.
#
# "box" is split out because on a matrix it is not the same count as the rest.
# The grid draws a rectangle at every row-and-column crossing, including the one
# that prints NOT STATED, so what a reader counts as boxes is rows x columns.
_NOUNS_BOXES = ("box", "boxes")
_NOUNS_CELLS = ("cell", "cells")
# The words the artifact uses for one of its own entries: "node" is the key in
# the spec, an "entry" is a square the source filled in, and "N elements" is
# what the footer prints. A number on one of these counts what was filled in,
# and nothing else.
_NOUNS_ENTRIES = ("element", "elements", "node", "nodes", "entry", "entries")
# The everyday words for a thing in the world. Off a matrix they are boxes, like
# everything else. On a matrix they name no role -- an "item" is not a claim
# about which axis is which -- so they read every way the grid honestly reads: a
# square the source filled in, a heading down the side, or a heading across the
# top. Nothing in the spec settles which was meant, so any of the three carries
# them. "Three items compared" beside three columns is true of the page, and so
# is "four stages" beside the four stages the options are held against, whether
# or not the spec says which axis carries the options. Refusing either refused a
# caption a reader would check and agree with. What they never reach is the cell
# count: a square printing NOT STATED is not an item anybody stated.
_NOUNS_THINGS = ("step", "steps", "stage", "stages", "item", "items",
                 "event", "events", "party", "parties")
_NOUNS_LINES = ("line", "lines", "arrow", "arrows", "relationship",
                "relationships")
# The two role words on a matrix. Each names one of the two axes -- the options
# being compared, and the criteria they are held against -- and which axis holds
# which role is the one thing about a matrix the renderer cannot see: both axes
# are lists of headings, and only the words in them say what they are.
# "options_axis" says it outright, and each role word is then held against that
# one axis. Without it a role word is held against the two axes as a pair: the
# number must be the length of one of them, and the options and the criteria
# cannot both be the same axis. Binding the options to the columns come what may
# refused a transposed matrix -- criteria across the top, options down the side
# -- whose caption counted correctly, and transposing a comparison is an
# ordinary thing to do.
_NOUNS_OPTIONS = ("option", "options")
_NOUNS_CRITERIA = ("criterion", "criteria")
# "row" and "column" are geometry rather than role: a row is a row whichever way
# round the comparison is written, so a number on one of them is held against
# that axis and takes no part in the pairing. Off a matrix there are no rows, no
# columns and no cells at all, and a number attached to one of those words is
# refused rather than matched against whatever else happens to agree.
_NOUNS_ROWS = ("row", "rows")
_NOUNS_COLS = ("column", "columns")

_COUNT_NOUNS = frozenset(_NOUNS_BOXES + _NOUNS_CELLS + _NOUNS_ENTRIES
                         + _NOUNS_THINGS + _NOUNS_LINES + _NOUNS_OPTIONS
                         + _NOUNS_CRITERIA + _NOUNS_ROWS + _NOUNS_COLS)


def _check_keys(obj, allowed, what):
    extra = sorted(k for k in obj if k not in allowed)
    if extra:
        raise SpecError(
            f'{what} carries {"a field" if len(extra) == 1 else "fields"} the '
            f'renderer does not draw: {", ".join(extra)}. ' + _LEAK_HINT)


def _req_text(obj, key, what, required=True):
    """Every visible string must actually be a string. A dict where a label
    belongs otherwise prints its Python repr, {'x': 1}, in a box."""
    if key not in obj or obj[key] is None:
        if required:
            raise SpecError(f"{what} has no {key}")
        return ""
    v = obj[key]
    if not isinstance(v, str):
        raise SpecError(
            f'{what} has a non-text {key} ({type(v).__name__}); it must be a '
            f"string. Anything else prints as raw Python on the face of the "
            f"diagram.")
    if required and not v.strip():
        raise SpecError(f"{what} has an empty {key}")
    return v.strip()


def _req_bool(obj, key, what):
    if key in obj and not isinstance(obj[key], bool):
        raise SpecError(f'{what} has "{key}" set to {obj[key]!r}; it must be '
                        "true or false")


def _matrix_axes(spec):
    """The readings of a matrix's two axes: [(options axis, criteria axis)].

    A matrix draws two axes and the renderer knows exactly how long each one
    is. What it cannot see is which of them carries the options being compared
    and which carries the criteria they are held against -- both are lists of
    headings, and only the words in them say so. "options_axis" says it in the
    spec, and there is then one reading and the check is exact. Without it both
    readings stand: a number on a role word must be the length of one axis or
    the other, and the options and the criteria cannot both be the same axis.
    Assuming one orientation instead refused a transposed matrix whose caption
    counted correctly, which is a picture that is right."""
    rows = spec.get("rows") if isinstance(spec.get("rows"), list) else []
    cols = spec.get("cols") if isinstance(spec.get("cols"), list) else []
    across = ((len(cols), "columns"), (len(rows), "rows"))
    down = ((len(rows), "rows"), (len(cols), "columns"))
    axis = spec.get("options_axis")
    if axis == "cols":
        return [across]
    if axis == "rows":
        return [down]
    return [across] if across == down else [across, down]


def _count_table(spec, nodes, reading=None):
    """noun -> the counts it could be a count of, for this type.

    The noun is the claim, so almost every noun has exactly one count: "eight
    cells" and "eight criteria" are different sentences about the same matrix
    and only one of them can be true. A noun has more than one only where the
    page genuinely reads both ways, and then either makes the sentence true."""
    n_nodes = len(nodes)
    n_edges = len(spec.get("edges") or [])
    table = {}
    if spec.get("type") == "matrix":
        rows = spec.get("rows") if isinstance(spec.get("rows"), list) else []
        cols = spec.get("cols") if isinstance(spec.get("cols"), list) else []
        options, criteria = reading or _matrix_axes(spec)[0]
        entries = (n_nodes, "filled entries")
        # A cell is drawn at every crossing, filled or not, so the count a
        # reader gets from the picture is rows x columns -- not the number of
        # entries in "nodes". A grid of two rows and three columns with one
        # gap draws six cells and prints NOT STATED in the sixth, and
        # "five cells" beside it is exactly the false claim this check exists
        # to stop.
        table.update({w: ((len(rows) * len(cols), "cells"),)
                      for w in _NOUNS_CELLS + _NOUNS_BOXES})
        table.update({w: (entries,) for w in _NOUNS_ENTRIES})
        table.update({w: ((len(rows), "rows"),) for w in _NOUNS_ROWS})
        table.update({w: ((len(cols), "columns"),) for w in _NOUNS_COLS})
        # An everyday word names no role, so it takes no part in the pairing
        # below and is held against every count the grid honestly shows: what
        # was filled in, and each axis of headings. Binding it to the options
        # axis refused "three options across four stages" over exactly three
        # options and four stages, which is a picture that is right.
        table.update({w: (entries, (len(rows), "rows"), (len(cols), "columns"))
                      for w in _NOUNS_THINGS})
        table.update({w: (options,) for w in _NOUNS_OPTIONS})
        table.update({w: (criteria,) for w in _NOUNS_CRITERIA})
    else:
        table.update({w: ((n_nodes, "boxes"),)
                      for w in _NOUNS_BOXES + _NOUNS_ENTRIES + _NOUNS_THINGS})
        table.update({w: ((n_nodes, "boxes"),) for w in _NOUNS_OPTIONS})
        # A timeline takes no edges, so it has no lines to count either.
        if spec.get("type") != "timeline":
            table.update({w: ((n_edges, "lines"),) for w in _NOUNS_LINES})
    return table


def _claims(sentence):
    """Every (number word, its value, the noun it is attached to), in order."""
    words = sentence.lower().replace(",", " ").replace(".", " ")
    words = [w.strip("\"'()") for w in words.split()]
    out = []
    for i, w in enumerate(words[:-1]):
        k = _NUM_WORDS.get(w)
        if k is None:
            continue
        # One adjective is allowed between the number and the noun: "six dated
        # events" is the same claim as "six events".
        nouns = [n for n in words[i + 1:i + 3] if n in _COUNT_NOUNS]
        if nouns:
            out.append((w, k, nouns[0]))
    return out


def _counted(cands):
    return " or ".join(f"{n} {what}" for n, what in cands)


def _check_counts(spec, nodes):
    """A number written in "why_this_type" prints on the artifact and in the
    HTML header. If it disagrees with what was drawn, the diagram ships a false
    claim about itself, which is exactly the confident-wrong output this skill
    exists to stop. So a number word there must equal the count of the noun it
    is attached to -- not merely some count somewhere on the page.

    The one thing a matrix does not settle is which axis carries the options
    and which the criteria, unless "options_axis" says. Where it does not, the
    sentence is refused only if no reading of the two axes makes it true: an
    accurate caption on a transposed grid is a caption a reader checks and
    agrees with, and refusing it refuses a correct picture."""
    claims = _claims(spec["why_this_type"])
    if not claims:
        return
    readings = _matrix_axes(spec) if spec.get("type") == "matrix" else [None]
    # Only on a matrix does a noun's count depend on which axis is which, and
    # only for the two words that name an axis by its role. Off a matrix,
    # "option" is a box like everything else. An everyday word -- item, stage --
    # names no role, so it is checked exactly, against every count the grid
    # shows, and never drags a role word into one reading with it.
    roles = (set(_NOUNS_OPTIONS + _NOUNS_CRITERIA)
             if spec.get("type") == "matrix" else set())
    tail = ("That sentence prints in the HTML header beside the picture, where "
            "a reader checks it against the drawing. Fix the sentence, or fix "
            'the spec. A number attached to anything else -- "the two '
            'siblings" -- is left alone.')
    # Worth saying only where saying it would change the answer: on a square
    # grid both readings check the same numbers, so naming the axis settles
    # nothing.
    axis_hint = ""
    if (len(readings) > 1 and readings[0][0][0] != readings[1][0][0]
            and any(n in roles for _w, _k, n in claims)):
        axis_hint = (
            'On a matrix "options" and "criteria" name the two axes, and '
            "nothing in this spec says which axis holds which: add "
            '"options_axis": "rows" or "cols" and each number is then held '
            "against the one axis its noun names. ")

    table = _count_table(spec, nodes, readings[0])
    countable, named = [], set()
    for cands in table.values():
        for n, what in cands:
            if what not in named:
                named.add(what)
                countable.append(f"{n} {what}")

    def wrong(w, k, noun, cands, hint=""):
        return SpecError(
            f'"why_this_type" says "{w} ... {noun}", and this diagram '
            f"draws {_counted(cands)}, not {k}. A number word attached to a "
            "count noun in that sentence is checked against the count "
            f"that noun names, and this page has: "
            f'{", ".join(countable)}. ' + hint + tail)

    # Everything whose count is the same whichever way the grid is read.
    for w, k, noun in claims:
        if noun in roles:
            continue
        if noun not in table:
            raise SpecError(
                f'"why_this_type" says "{w} ... {noun}", and a '
                f'{spec["type"]} draws no {noun} at all. A number word '
                "attached to a count noun in that sentence is checked "
                "against the count that noun names, and this page has: "
                f'{", ".join(countable)}. ' + tail)
        if not any(k == n for n, _what in table[noun]):
            raise wrong(w, k, noun, table[noun])

    # Then the words that name a role rather than a shape. Where the spec did
    # not say which axis carries which role, both readings are tried and the
    # sentence stands if either one makes every number in it true.
    role_claims = [c for c in claims if c[2] in roles]
    if not role_claims:
        return
    failed = []
    for reading in readings:
        cells = _count_table(spec, nodes, reading)
        bad = None
        for i, (w, k, noun) in enumerate(role_claims):
            if not any(k == n for n, _what in cells[noun]):
                bad = (i, cells[noun])
                break
        if bad is None:
            return
        failed.append(bad)

    # Every reading fails. If one claim is false under all of them, that claim
    # is the thing to fix and the message names it. If instead each reading
    # trips over a different claim, no single number is wrong on its own: the
    # sentence has put the options and the criteria on the same axis.
    if len({i for i, _c in failed}) == 1:
        w, k, noun = role_claims[failed[0][0]]
        cands = []
        for _i, cs in failed:
            for c in cs:
                if c not in cands:
                    cands.append(c)
        raise wrong(w, k, noun, cands, axis_hint)
    said = " and ".join(f'"{role_claims[i][0]} ... {role_claims[i][2]}"'
                        for i in sorted({i for i, _c in failed}))
    raise SpecError(
        f'"why_this_type" says {said}, and no reading of this matrix makes '
        f'them both true at once: this page has {", ".join(countable)}, and '
        "the options being compared and the criteria they are held against "
        "cannot be the same axis of the grid. " + axis_hint + tail)


def validate(spec, allow_crowded=False):
    # The type is settled first, because which keys the renderer draws depends
    # on it.
    dtype = spec.get("type")
    if dtype not in VALID_TYPES:
        raise SpecError(
            f'"type" must be one of {", ".join(VALID_TYPES)}; got {dtype!r}. '
            "Pick the type from the structure of the content, not from taste."
        )
    _check_keys(spec, _TOP_KEYS | _TOP_KEYS_BY_TYPE.get(dtype, set()),
                "the spec")
    node_keys = _NODE_KEYS | _NODE_KEYS_BY_TYPE.get(dtype, set())
    _req_str(spec, "title", "the diagram needs a title on its face")
    _req_str(spec, "why_this_type",
             "state in one sentence why this diagram type fits this content")
    _req_str(spec, "source",
             "record who stated this content and when, so the diagram is traceable")
    _req_text(spec, "subtitle", "the spec", required=False)
    _req_bool(spec, "directed", "the spec")
    if "direction" in spec and spec["direction"] not in ("LR", "TB"):
        raise SpecError(
            f'"direction" must be "LR" or "TB"; got {spec["direction"]!r}. '
            '"LR" lays a flow out left to right and makes a wide strip; "TB" '
            "runs it top to bottom and makes a column. It is optional: leave "
            'it out and a tree takes "TB" and everything else "LR".')

    # Which axis carries the options is the one thing about a matrix that is
    # invisible to the renderer: both axes are lists of headings. Saying so is
    # optional, but a value it cannot read is worse than silence, because the
    # key would print an orientation nobody meant.
    if "options_axis" in spec and spec["options_axis"] not in ("rows", "cols"):
        raise SpecError(
            f'"options_axis" must be "rows" or "cols"; got '
            f"{spec['options_axis']!r}. It names the axis the options being "
            "compared run along -- the other axis is then the criteria they "
            "are held against. It is optional: leave it out and the renderer "
            "holds a number on either word against the two axes as a pair "
            "instead of naming one.")

    for key, lo, hi, why in _NUM_LIMITS:
        if key not in spec or spec[key] is None:
            continue
        v = spec[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or not (lo <= v <= hi):
            raise SpecError(
                f'"{key}" must be a number between {lo} and {hi}; got {v!r}. '
                + why)

    simp = spec.get("simplified_away")
    if not isinstance(simp, list) or not simp:
        raise SpecError(
            '"simplified_away" must list at least one line. If genuinely nothing '
            'was left out, write "Nothing omitted; every element here was stated."'
        )
    for i, s in enumerate(simp):
        if not isinstance(s, str) or not s.strip():
            raise SpecError(
                f'"simplified_away" entry {i} is {s!r}; every entry must be a '
                "non-empty sentence. This list prints on the face of the "
                "diagram, so a non-string prints as raw Python there.")

    # "assumptions" is not the same list as "simplified_away", and only one of
    # them is a liability. simplified_away is what you left off the picture.
    # assumptions is where the source admitted more than one reading and you
    # picked one. That choice is invisible in the drawing unless it is written
    # down, so it is required -- an empty list has to be typed deliberately.
    if "assumptions" not in spec:
        raise SpecError(
            '"assumptions" is missing. It is a separate list from '
            '"simplified_away": simplified_away is what you left off the '
            "picture, assumptions is every point where the source allowed "
            "more than one reading and you chose one. The commonest are the "
            "direction of an arrow, whether two steps run in sequence or side "
            "by side, and who decides versus who is only consulted. Go back "
            "through the source, name each choice in a sentence, and put it in "
            '"assumptions" -- for example "Legal review is drawn after brand '
            'sign-off; the walkthrough equally supports the two running '
            'alongside". If there genuinely was no such point, write '
            '"assumptions": [] and mean it.')
    asm = spec["assumptions"]
    if not isinstance(asm, list):
        raise SpecError('"assumptions" must be a list of sentences; got '
                        f"{type(asm).__name__}")
    for i, s in enumerate(asm):
        if not isinstance(s, str) or not s.strip():
            raise SpecError(
                f'"assumptions" entry {i} is {s!r}; every entry must be a '
                "non-empty sentence. This list prints on the face of the "
                "diagram, so a non-string prints as raw Python there.")

    nodes = spec.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise SpecError("spec has no nodes; there is nothing to draw")

    ids, seen, labels, decisions = [], set(), {}, {}
    for i, n in enumerate(nodes):
        if not isinstance(n, dict):
            raise SpecError(f"node {i} is not an object")
        nid = n.get("id")
        if not isinstance(nid, str) or not nid.strip():
            raise SpecError(f"node {i} has no id")
        if nid in seen:
            raise SpecError(f'duplicate node id "{nid}"')
        seen.add(nid)
        ids.append(nid)
        what = f'node "{nid}"'
        _check_keys(n, node_keys, what)
        label = _req_text(n, "label", what, required=False)
        if not label:
            raise SpecError(f'node "{nid}" has no label; every box must say '
                            "something")
        labels[nid] = label
        for k in ("note", "group", "when"):
            _req_text(n, k, what, required=False)
        _req_bool(n, "inferred", what)
        kind = n.get("kind", "step")
        if kind not in VALID_KINDS:
            raise SpecError(
                f'node "{nid}" has kind {kind!r}; use one of {", ".join(VALID_KINDS)}'
            )
        if kind == "decision":
            decisions[nid] = label

    if len(nodes) > HARD_MAX_NODES:
        raise SpecError(
            f"{len(nodes)} nodes cannot be drawn at any size; --allow-crowded "
            f"stops at {HARD_MAX_NODES}. At forty steps in a line the SVG is "
            "already about twelve thousand pixels wide, and in the HTML viewer "
            "it shrinks to a blank strip with the unreadability warning itself "
            "below one pixel. Split the content into separate diagrams.")

    cap = int(spec.get("max_nodes", DEFAULT_MAX_NODES))
    if len(nodes) > cap and not allow_crowded:
        raise SpecError(
            f"{len(nodes)} nodes is past the readable limit of {cap}. A diagram this "
            "dense stops communicating. Split it into two diagrams, or raise the "
            "level of abstraction and group steps together. To draw it anyway, pass "
            "--allow-crowded; the diagram will then carry a visible warning on its "
            "face that it is unreadable."
        )

    _check_counts(spec, nodes)

    edges = spec.get("edges") or []
    if not isinstance(edges, list):
        raise SpecError('"edges" must be a list')

    if dtype in ("timeline", "matrix") and edges:
        raise SpecError(
            f'a {dtype} takes no edges. A {dtype} gets its structure from the order '
            "and position of its entries. If the content really has arrows between "
            f'items, the type is "flow" or "network", not "{dtype}".'
        )
    for i, e in enumerate(edges):
        if not isinstance(e, dict):
            raise SpecError(f"edge {i} is not an object")
        what = f'edge {i} ("{e.get("from")}" to "{e.get("to")}")'
        _check_keys(e, _EDGE_KEYS, what)
        elabel = _req_text(e, "label", what, required=False)
        _req_bool(e, "inferred", what)
        _req_bool(e, "directed", what)
        ekind = e.get("kind", "direct")
        if ekind not in VALID_EDGE_KINDS:
            raise SpecError(
                f'{what} has kind {ekind!r}; use one of '
                f'{", ".join(VALID_EDGE_KINDS)}. "direct" is the relationship '
                'the diagram is about, "service" is a fee, a payment, a '
                'report or any other non-structural obligation, and '
                '"structural" is a division or severance within one thing.')
        if ekind == "structural" and e.get("directed") is True:
            raise SpecError(
                f'{what} is "structural" and also asks for an arrowhead. A '
                "structural line never carries one: a filled head pointing "
                "from A to B says A leads to B, and on an org or entity chart "
                "that A sits above or holds B, which is the misreading "
                '"structural" exists to prevent. Drop "directed": true from '
                'this edge, or change the kind to "direct" if A really does '
                "lead to, sit above or hold B.")
        for side in ("from", "to"):
            v = e.get(side)
            if v not in seen:
                raise SpecError(
                    f'edge {i} ("{e.get("from")}" to "{e.get("to")}") points at '
                    f'"{v}", which is not a declared node id. Every arrow must '
                    "connect two things the user actually named."
                )
        if e.get("from") == e.get("to"):
            raise SpecError(f'edge {i} connects "{e.get("from")}" to itself')
        # Every arrow leaving a decision box has to say which answer it is.
        # An unlabelled fork is the one failure a reader cannot work around:
        # they are looking at the diagram to find out which way their own case
        # goes, and a bare line does not tell them. The kind of the line makes
        # no difference. A dotted notification hanging off a decision raises
        # exactly the same question -- does this happen on yes, on no, or
        # either way -- and answering it costs one word.
        if e["from"] in decisions and not elabel:
            raise SpecError(
                f'{what} leaves the decision box "{decisions[e["from"]]}" '
                'with nothing written on it. Every arrow out of a decision '
                'carries its answer: "yes", "no", "under the limit", or '
                '"either way" for a line that runs whichever way the decision '
                "goes. An unlabelled fork cannot be followed -- the reader "
                "cannot tell which way their own case goes, and that is the "
                "only reason they are looking at it. If this line is not a "
                "branch, the box above it is not a decision: drop its "
                '"kind": "decision".')

    if dtype == "tree":
        # Only a "direct" line is a hierarchy line. A fee or a severance drawn
        # across a tree is not a second parent, and refusing it as one would
        # push the drafter into deleting the very line that carries the
        # distinction.
        hier = [e for e in edges if e.get("kind", "direct") == "direct"]
        parents = {}
        for e in hier:
            parents.setdefault(e["to"], []).append(e["from"])
        for child, ps in parents.items():
            if len(ps) > 1:
                raise SpecError(
                    f'"{child}" has {len(ps)} parents ({", ".join(ps)}), so this is '
                    'not a tree. Use type "flow" for a structure where lines '
                    'converge, or "network" for relationships without a top.'
                )
        cyc = find_cycle(ids, hier)
        if cyc:
            raise SpecError(
                "the content declared as a tree contains a loop: "
                + " -> ".join(cyc)
                + '. A hierarchy cannot loop. Use type "flow" or "network".'
            )
        roots = [i for i in ids if i not in parents]
        if not roots:
            raise SpecError(
                "tree has no root: every box has a line pointing into it, so "
                "there is nothing at the top. A tree needs one box nothing "
                "points at. Either a line is drawn the wrong way round -- "
                'check every "from" and "to" -- or the content genuinely has '
                'no top, in which case the type is "network".')
        # A tree has one thing at the top. Two root-and-children pairs with no
        # line between them are two hierarchies, and putting them on one page
        # says they are one -- a missing line looks exactly like no line, so
        # the reader has nothing to notice. Zero roots was refused and any
        # number above one was not, which let a second unrelated structure ride
        # in beside the first under the first one's title.
        #
        # Any kind of line counts as a join here. A service or a structural
        # line does not set a box's row and does not give it a parent, but it
        # does say the two are part of one picture, and a box attached only by
        # a service line is a shape this skill documents and draws.
        touching = {i: set() for i in ids}
        for e in edges:
            touching[e["from"]].add(e["to"])
            touching[e["to"]].add(e["from"])
        piece = {}
        for i in ids:
            if i in piece:
                continue
            piece[i], stack = i, [i]
            while stack:
                u = stack.pop()
                for v in touching[u]:
                    if v not in piece:
                        piece[v] = i
                        stack.append(v)
        home = piece[roots[0]]
        stray = [i for i in roots if piece[i] != home]
        if stray:
            others = len({piece[i] for i in stray})
            names = ", ".join(f'"{labels[i]}"' for i in stray)
            raise SpecError(
                f"this spec draws {others + 1} separate structures with no "
                f"line between them, not one tree. {names} "
                f'{"heads" if len(stray) == 1 else "each head"} a structure '
                f'standing clear of "{labels[roots[0]]}" and everything under '
                "it, so nothing on the page says how the pieces relate -- and "
                "a reader sees one chart with one title. A tree has one thing "
                "at the top. Draw each piece as its own diagram, add the line "
                'that joins them, or use "network" if they are related with '
                "no top.")

    if dtype == "timeline":
        for n in nodes:
            if not str(n.get("when", "")).strip():
                raise SpecError(
                    f'timeline entry "{n["id"]}" has no "when". A timeline without '
                    "stated times is a flow. Either supply the date or period the "
                    'user stated, or change the type to "flow".'
                )
        _validate_timeline_groups(nodes)

    if dtype == "matrix":
        rows, cols = spec.get("rows"), spec.get("cols")
        for name, v in (("rows", rows), ("cols", cols)):
            if not isinstance(v, list) or not v:
                raise SpecError(f'a matrix needs a non-empty "{name}" list')
        for name, v in (("row", rows), ("col", cols)):
            for i, h in enumerate(v):
                if not isinstance(h, dict):
                    raise SpecError(f"{name} {i} is not an object")
                _check_keys(h, _HEAD_KEYS, f"{name} {i}")
                _req_text(h, "id", f"{name} {i}")
                _req_text(h, "label", f"{name} {i}")
        rids = [r["id"] for r in rows]
        cids = [c["id"] for c in cols]
        if len(set(rids)) != len(rids) or len(set(cids)) != len(cids):
            raise SpecError('two entries in "rows" or "cols" share an id')
        used = set()
        for n in nodes:
            r, c = n.get("row"), n.get("col")
            if r not in rids:
                raise SpecError(f'cell "{n["id"]}" has row {r!r}, which is not declared')
            if c not in cids:
                raise SpecError(f'cell "{n["id"]}" has col {c!r}, which is not declared')
            if (r, c) in used:
                raise SpecError(f'two cells occupy row "{r}", column "{c}"')
            used.add((r, c))
        if any(str(n.get("group", "")).strip() for n in nodes):
            raise SpecError(
                'a matrix does not take "groups"; the rows and the columns are the '
                "grouping"
            )
    return True


def find_cycle(ids, edges):
    adj = {i: [] for i in ids}
    for e in edges:
        adj[e["from"]].append(e["to"])
    WHITE, GREY, BLACK = 0, 1, 2
    color = {i: WHITE for i in ids}
    stack = []

    def dfs(u):
        color[u] = GREY
        stack.append(u)
        for v in adj[u]:
            if color[v] == GREY:
                return stack[stack.index(v):] + [v]
            if color[v] == WHITE:
                r = dfs(v)
                if r:
                    return r
        color[u] = BLACK
        stack.pop()
        return None

    for i in ids:
        if color[i] == WHITE:
            r = dfs(i)
            if r:
                return r
    return None


def _validate_timeline_groups(nodes):
    seen_order, last = [], object()
    for n in nodes:
        g = str(n.get("group", "")).strip()
        if g != last:
            if g and g in seen_order:
                raise SpecError(
                    f'timeline group "{g}" is split across the sequence. Groups on a '
                    "timeline must cover a contiguous run of entries, because they "
                    "are drawn as periods. Reorder the entries or drop the grouping."
                )
            seen_order.append(g)
            last = g


# --------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------

def rpath(pts, r=9):
    pts = [p for i, p in enumerate(pts)
           if i == 0 or abs(p[0] - pts[i - 1][0]) > .01
           or abs(p[1] - pts[i - 1][1]) > .01]
    if len(pts) < 2:
        return ""
    d = ["M %.1f %.1f" % pts[0]]
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        v0 = (p1[0] - p0[0], p1[1] - p0[1])
        v1 = (p2[0] - p1[0], p2[1] - p1[1])
        l0 = math.hypot(*v0) or 1.0
        l1 = math.hypot(*v1) or 1.0
        rr = min(r, l0 / 2, l1 / 2)
        a = (p1[0] - v0[0] / l0 * rr, p1[1] - v0[1] / l0 * rr)
        b = (p1[0] + v1[0] / l1 * rr, p1[1] + v1[1] / l1 * rr)
        d.append("L %.1f %.1f Q %.1f %.1f %.1f %.1f"
                 % (a[0], a[1], p1[0], p1[1], b[0], b[1]))
    d.append("L %.1f %.1f" % pts[-1])
    return " ".join(d)


AR_LEN, AR_HALF = 9.0, 3.4
DIA_LEN, DIA_HALF = 11.0, 3.6


def edge_paint(kind, inferred):
    """The stroke class for one line, from its kind and its confidence.

    Kind and confidence are orthogonal on purpose, and both have to survive being
    combined. Kind decides the terminator and the base pattern; "inferred" adds the
    long dash to it rather than replacing it. A service line stays dotted when it is
    unconfirmed -- it becomes dash-then-dot -- because the key promises the reader
    that a dot means a service, and a promise the picture does not keep is worse
    than no key at all. A structural line carries its meaning in the hollow diamond
    at its tail, which no stroke can overwrite, so there the long dash is enough."""
    if kind == "service":
        return "edge-svc-i" if inferred else "edge-svc"
    if kind == "structural":
        return "edge-str-i" if inferred else "edge-str"
    return "edge-i" if inferred else "edge"


def arrowhead(pts, inferred):
    """A drawn triangle. Markers are skipped on purpose: several slide and
    document renderers ignore SVG markers and would drop the arrows."""
    if len(pts) < 2:
        return "", pts
    tip = pts[-1]
    prev = pts[-2]
    dx, dy = tip[0] - prev[0], tip[1] - prev[1]
    ln = math.hypot(dx, dy)
    if ln < 0.5:
        return "", pts
    ux, uy = dx / ln, dy / ln
    back = min(AR_LEN, ln * 0.9)
    base = (tip[0] - ux * back, tip[1] - uy * back)
    px, py = -uy, ux
    poly = "%.1f,%.1f %.1f,%.1f %.1f,%.1f" % (
        tip[0], tip[1],
        base[0] + px * AR_HALF, base[1] + py * AR_HALF,
        base[0] - px * AR_HALF, base[1] - py * AR_HALF)
    shortened = list(pts)
    shortened[-1] = (tip[0] - ux * back * 0.75, tip[1] - uy * back * 0.75)
    cls = "arw-i" if inferred else "arw"
    return f'<polygon {paint(cls)} points="{poly}"/>', shortened


def open_head(pts, _inferred=False):
    """An unfilled chevron, for a service line. Hollow at every size, so it
    never reads as the solid head that means a holding."""
    if len(pts) < 2:
        return "", pts
    tip, prev = pts[-1], pts[-2]
    dx, dy = tip[0] - prev[0], tip[1] - prev[1]
    ln = math.hypot(dx, dy)
    if ln < 0.5:
        return "", pts
    ux, uy = dx / ln, dy / ln
    back = min(AR_LEN, ln * 0.9)
    base = (tip[0] - ux * back, tip[1] - uy * back)
    px, py = -uy, ux
    d = ("M %.1f %.1f L %.1f %.1f L %.1f %.1f" % (
        base[0] + px * (AR_HALF + 0.6), base[1] + py * (AR_HALF + 0.6),
        tip[0], tip[1],
        base[0] - px * (AR_HALF + 0.6), base[1] - py * (AR_HALF + 0.6)))
    shortened = list(pts)
    shortened[-1] = (tip[0] - ux * 1.5, tip[1] - uy * 1.5)
    return f'<path {paint("arw-o")} d="{d}"/>', shortened


def tail_diamond(pts, inferred):
    """A hollow diamond at the tail of a structural line: the box at the tail
    is the whole, the box at the head is a part of it. Not an arrowhead, and
    deliberately at the other end of the line from where one would sit."""
    if len(pts) < 2:
        return "", pts
    a, b = pts[0], pts[1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    if ln < DIA_LEN + 1:
        return "", pts
    ux, uy = dx / ln, dy / ln
    px, py = -uy, ux
    mid = (a[0] + ux * DIA_LEN / 2, a[1] + uy * DIA_LEN / 2)
    end = (a[0] + ux * DIA_LEN, a[1] + uy * DIA_LEN)
    poly = "%.1f,%.1f %.1f,%.1f %.1f,%.1f %.1f,%.1f" % (
        a[0], a[1],
        mid[0] + px * DIA_HALF, mid[1] + py * DIA_HALF,
        end[0], end[1],
        mid[0] - px * DIA_HALF, mid[1] - py * DIA_HALF)
    cls = "dia-i" if inferred else "dia"
    shortened = list(pts)
    shortened[0] = end
    return f'<polygon {paint(cls)} points="{poly}"/>', shortened


def edge_terminator(pts, kind, inferred, directed):
    """The glyph at the end of one line, and the shortened route to draw."""
    if kind == "structural":
        return tail_diamond(pts, inferred)
    if not directed:
        return "", pts
    if kind == "service":
        return open_head(pts, inferred)
    return arrowhead(pts, inferred)


def rect_exit(cx, cy, w, h, tx, ty, pad=5):
    dx, dy = tx - cx, ty - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return cx, cy
    sx = (w / 2 + pad) / abs(dx) if abs(dx) > 1e-6 else float("inf")
    sy = (h / 2 + pad) / abs(dy) if abs(dy) > 1e-6 else float("inf")
    s = min(sx, sy)
    return cx + dx * s, cy + dy * s


def seg_hits_rect(p, q, r, inset=3.0):
    """Does the segment p-q cross into the rect r, past a small inset?"""
    x1, y1 = r["x"] + inset, r["y"] + inset
    x2, y2 = r["x"] + r["w"] - inset, r["y"] + r["h"] - inset
    if x2 <= x1 or y2 <= y1:
        return False
    t0, t1 = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for d, lo, hi, s in ((dx, x1, x2, p[0]), (dy, y1, y2, p[1])):
        if abs(d) < 1e-9:
            if s < lo or s > hi:
                return False
            continue
        a, b = (lo - s) / d, (hi - s) / d
        if a > b:
            a, b = b, a
        t0, t1 = max(t0, a), min(t1, b)
        if t0 > t1:
            return False
    return t1 - t0 > 1e-6


def overlaps(a, b, tol=0.5):
    ox = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    oy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return ox > tol and oy > tol


# --------------------------------------------------------------------------
# The layout audit.
#
# Every defect a reader of this skill's output has actually been burned by was
# visible-only: a label printed through a box, two labels printed over each
# other, a line drawn across a third box so the picture reads as a chain of
# ownership that does not exist. None of them raised anything. All of them are
# geometry the renderer already holds.
#
# So the audit below runs on EVERY render, not only under --verify, and a
# collision it cannot place its way out of is a refusal before any file is
# written. Clearance is CLEARANCE px, not zero: a 3px graze reads as contact
# once a 1.4px stroke is antialiased onto paper.
# --------------------------------------------------------------------------

def crossed_boxes(pts, boxes, ends, clear=CLEARANCE):
    """Node ids whose box this polyline runs into, other than its own ends."""
    bad = []
    for nid, bx in boxes.items():
        if nid in ends or "x" not in bx:
            continue
        if any(seg_hits_rect(pts[i], pts[i + 1], bx, inset=-clear)
               for i in range(len(pts) - 1)):
            bad.append(nid)
    return sorted(bad)


def bend_clear(p, q, boxes, ends, clear=CLEARANCE):
    """A straight run that would cross a third box, bowed aside until it does
    not. Returns None if no offset clears, which is a refusal."""
    if not crossed_boxes([p, q], boxes, ends, clear):
        return [p, q]
    dx, dy = q[0] - p[0], q[1] - p[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln, dx / ln
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    for off in (20, -20, 34, -34, 50, -50, 70, -70, 95, -95, 125, -125,
                160, -160):
        cand = [p, (mx + nx * off, my + ny * off), q]
        if not crossed_boxes(cand, boxes, ends, clear):
            return cand
    return None


def poly_at(pts, t):
    """Point and unit normal a fraction t along a polyline."""
    segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs]
    total = sum(lens)
    if total <= 0:
        return pts[0], (0.0, -1.0)
    want = t * total
    for (a, b), ln in zip(segs, lens):
        if ln <= 0:
            continue
        if want <= ln:
            f = want / ln
            ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
            return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f), \
                (-uy, ux)
        want -= ln
    a, b = segs[-1]
    ln = lens[-1] or 1.0
    return b, (-(b[1] - a[1]) / ln, (b[0] - a[0]) / ln)


def label_candidates(pts, first=None):
    """Where a line's label may sit, best first: on the line at its middle,
    then stepped off it, then slid along it."""
    out = list(first or [])
    for t in (0.5, 0.4, 0.6, 0.3, 0.7, 0.22, 0.78):
        (px, py), (nx, ny) = poly_at(pts, t)
        for off in (0, 13, -13, 26, -26, 40, -40):
            out.append((px + nx * off, py + ny * off))
    return out


def new_label(text_s, pts, first=None, where=""):
    w = eff_width(text_s, "t-edge") + 10
    return {"text": text_s, "w": w, "h": 18.0, "where": where,
            "cands": label_candidates(pts, first)}


def place_labels(labels, boxes, clear=CLEARANCE):
    """Give every edge label a slot that touches no box and no other label.

    Returns (placed, None) or (None, the label that had nowhere to go)."""
    placed = []
    for lab in labels:
        got = None
        for cx, cy in lab["cands"]:
            r = {"x": cx - lab["w"] / 2, "y": cy - lab["h"] / 2,
                 "w": lab["w"], "h": lab["h"]}
            if any(overlaps(r, b, tol=-clear)
                   for b in boxes.values() if "x" in b):
                continue
            if any(overlaps(r, p["rect"], tol=-clear) for p in placed):
                continue
            got = (cx, cy, r)
            break
        if got is None:
            return None, lab
        lab["x"], lab["y"], lab["rect"] = got
        placed.append(lab)
    return placed, None


def label_svg(lab):
    r = lab["rect"]
    return [f'<rect {paint("lbl-bg")} x="{r["x"]:.1f}" y="{r["y"]:.1f}" '
            f'width="{r["w"]:.1f}" height="{r["h"]:.1f}" rx="4"/>',
            text(lab["x"], lab["y"] + 4, lab["text"], "t-edge",
                 anchor="middle", maxw=lab["w"])]


def audit_layout(boxes, labels, routes, clear=CLEARANCE, box_tol=None,
                 names=None):
    """Everything the renderer can check about the picture it just built.
    Returns a list of plain-English problems; empty means the page is clean.

    `box_tol` is separate because a matrix is a grid: its cells share their
    borders by design, and holding them six pixels apart would be a bug report
    about the shape of a table."""
    bad = []
    bt = -clear if box_tol is None else box_tol
    real = [(nid, b) for nid, b in boxes.items() if "x" in b]
    for i in range(len(real)):
        for j in range(i + 1, len(real)):
            if overlaps(real[i][1], real[j][1], tol=bt):
                bad.append(f'the boxes "{real[i][0]}" and "{real[j][0]}" '
                           "overlap, or sit closer together than the "
                           "picture can carry")
    for lab in labels:
        if "rect" not in lab:
            continue
        for nid, b in real:
            if overlaps(lab["rect"], b, tol=-clear):
                bad.append(f'the label "{lab["text"]}" {lab["where"]} is '
                           f'printed on the box "{nid}"')
    for i in range(len(labels)):
        for j in range(i + 1, len(labels)):
            a, b = labels[i], labels[j]
            if "rect" in a and "rect" in b and overlaps(a["rect"], b["rect"],
                                                        tol=-clear):
                bad.append(f'the labels "{a["text"]}" and "{b["text"]}" '
                           "print over each other")
    # `names` maps node id to node label. This one problem is not only a line
    # on stderr for the drafter: build_svg prints it in the key, on the face of
    # the diagram, so it has to name boxes the way the reader sees them. The
    # person holding the board pack has never seen "sib1".
    say = (lambda i: names.get(i, i)) if names else (lambda i: i)
    for r in routes:
        for nid in crossed_boxes(r["pts"], boxes, r["ends"], clear):
            bad.append(f'the line "{say(r["ends"][0])}" -> '
                       f'"{say(r["ends"][1])}" is drawn across the box '
                       f'"{say(nid)}", which it does not connect, '
                       "so the picture reads as a chain through that box")
    return bad


_CROWDING_FIX = (
    "Nothing here is drawn over anything else, so this is a refusal rather "
    "than a diagram you would have had to catch by eye. The picture has more "
    "in it than the space allows. In order: shorten the line labels, move "
    'detail out of labels into a box "note", raise "node_width" so the boxes '
    "sit further apart, or split the content into two diagrams.")


# --------------------------------------------------------------------------
# Node boxes
# --------------------------------------------------------------------------

PAD_X, PAD_Y = 13, 12


def size_box(n, width):
    inner = width - 2 * PAD_X
    lines = wrap(n["label"], "t-node", inner, max_lines=4,
                 on_truncate=f'the label on box "{n["id"]}"')
    note = str(n.get("note", "")).strip()
    nlines = (wrap(note, "t-note", inner, max_lines=3,
                   on_truncate=f'the note on box "{n["id"]}"') if note else [])
    h = PAD_Y * 2 + len(lines) * lh(TEXT_STYLES["t-node"][0])
    if nlines:
        h += 3 + len(nlines) * lh(TEXT_STYLES["t-note"][0])
    if n.get("inferred"):
        h += 13
    return {"w": float(width), "h": max(48.0, round(h, 1)), "lines": lines,
            "nlines": nlines, "inner": inner}


def box_class(n):
    cls = "b-t" if n.get("kind") == "terminal" else "b"
    return cls + "-i" if n.get("inferred") else cls


def emit_box(out, n, box):
    x, y, w, h = box["x"], box["y"], box["w"], box["h"]
    kind = n.get("kind", "step")
    cls = box_class(n)
    out.append(f'<g data-node="{esc(n["id"])}">')
    if kind == "decision":
        ch = 13
        pts = [(x + ch, y), (x + w - ch, y), (x + w, y + ch), (x + w, y + h - ch),
               (x + w - ch, y + h), (x + ch, y + h), (x, y + h - ch), (x, y + ch)]
        d = " ".join("%.1f,%.1f" % p for p in pts)
        out.append(f'<polygon {paint(cls)} points="{d}"/>')
    else:
        r = h / 2 if kind == "terminal" else 7
        out.append(f'<rect {paint(cls)} x="{x:.1f}" y="{y:.1f}" '
                   f'width="{w:.1f}" height="{h:.1f}" rx="{r:.1f}"/>')
    ty = y + PAD_Y + lh(TEXT_STYLES["t-node"][0]) * 0.78
    for ln in box["lines"]:
        out.append(text(x + w / 2, ty, ln, "t-node", anchor="middle",
                        maxw=box["inner"]))
        ty += lh(TEXT_STYLES["t-node"][0])
    if box["nlines"]:
        ty += 3
        for ln in box["nlines"]:
            out.append(text(x + w / 2, ty, ln, "t-note", anchor="middle",
                            maxw=box["inner"]))
            ty += lh(TEXT_STYLES["t-note"][0])
    if n.get("inferred"):
        out.append(text(x + w / 2, y + h - 8, "inferred", "t-tag",
                        anchor="middle", maxw=box["inner"]))
    out.append("</g>")


# --------------------------------------------------------------------------
# Layered layout (flow, tree)
# --------------------------------------------------------------------------

def layout_layered(spec, boxes, order):
    dtype = spec["type"]
    direction = spec.get("direction") or ("TB" if dtype == "tree" else "LR")
    if direction not in ("LR", "TB"):
        raise SpecError('"direction" must be "LR" or "TB", or left out, in '
                        'which case a tree takes "TB" and everything else "LR"')
    edges = spec.get("edges") or []
    ids = list(order)

    back = set()
    cyc = find_cycle(ids, edges)
    while cyc:
        back.add((cyc[-2], cyc[-1]))
        cyc = find_cycle(ids, [e for e in edges
                               if (e["from"], e["to"]) not in back])
    fwd = [e for e in edges if (e["from"], e["to"]) not in back]

    # On a tree, rank by hierarchy lines only -- the same definition the validator
    # uses when it counts parents. The two disagreed, and the disagreement drew the
    # wrong picture: a fee line from a manager company to an LLC was excluded from
    # the parent count (correctly, a fee is not ownership) but still counted as a
    # rank edge, so the manager was laid out on the root row beside the trust with
    # the LLC directly beneath it. On a tree, position IS the hierarchy, so that is
    # a chart saying the fee payer owns the entity it bills -- the lender's-counsel
    # misreading the whole edge-kind distinction exists to prevent, arriving through
    # the layout instead of through the stroke.
    ranking = ([e for e in fwd if e.get("kind", "direct") == "direct"]
               if dtype == "tree" else fwd)

    preds = {i: [] for i in ids}
    for e in ranking:
        preds[e["to"]].append(e["from"])

    layer = {i: 0 for i in ids}
    for _ in range(len(ids) + 1):
        changed = False
        for i in ids:
            for p in preds[i]:
                if layer[p] + 1 > layer[i]:
                    layer[i] = layer[p] + 1
                    changed = True
        if not changed:
            break

    if dtype == "tree" and len(ranking) != len(fwd):
        # A node held only by a fee or a severance has no place in the hierarchy, so
        # longest-path leaves it at layer 0 -- the root row, which is the claim we
        # just removed from the stroke. Put it level with what it connects to
        # instead. Beside is the honest position for a service provider: it is not
        # above the entity and it is not below it.
        touched = {e["from"] for e in ranking} | {e["to"] for e in ranking}
        for _ in range(len(ids) + 1):
            moved = False
            for e in fwd:
                if e.get("kind", "direct") == "direct":
                    continue
                for a, b in ((e["from"], e["to"]), (e["to"], e["from"])):
                    if a not in touched and layer[a] < layer[b]:
                        layer[a] = layer[b]
                        moved = True
            if not moved:
                break

    # An edge that skips a layer would be drawn straight through whatever box
    # sits in between. Give it a waypoint in every layer it crosses, so the
    # route bends around instead.
    chains, dboxes, exp = {}, {}, []
    rank = {i: idx for idx, i in enumerate(ids)}
    for e in fwd:
        u, v = e["from"], e["to"]
        if layer[v] - layer[u] <= 1:
            exp.append((u, v))
            continue
        prev, ch = u, []
        for L in range(layer[u] + 1, layer[v]):
            did = "__d%d" % len(dboxes)
            dboxes[did] = {"w": 6.0, "h": 6.0, "dummy": True}
            layer[did] = L
            rank[did] = len(ids) + len(dboxes)
            ch.append(did)
            exp.append((prev, did))
            prev = did
        exp.append((prev, v))
        chains[(u, v)] = ch
    boxes.update(dboxes)
    ids = ids + list(dboxes)

    preds = {i: [] for i in ids}
    succs = {i: [] for i in ids}
    for u, v in exp:
        preds[v].append(u)
        succs[u].append(v)

    layers = {}
    for i in ids:
        layers.setdefault(layer[i], []).append(i)
    for k in layers:
        layers[k].sort(key=lambda i: rank[i])

    pos = {i: layers[layer[i]].index(i) for i in ids}
    for sweep in range(6):
        keys = sorted(layers)
        seq = keys if sweep % 2 == 0 else keys[::-1]
        ref = preds if sweep % 2 == 0 else succs
        for k in seq:
            def bary(i, _ref=ref):
                r = [pos[p] for p in _ref[i]]
                return sum(r) / len(r) if r else pos[i]
            layers[k].sort(key=lambda i: (bary(i), pos[i]))
            for idx, i in enumerate(layers[k]):
                pos[i] = idx

    # A label sits in the gap between two layers. Widen the gap so it fits,
    # rather than letting it print across the boxes on either side.
    def labw(e):
        s = str(e.get("label", "")).strip()
        if not s:
            return 0.0
        return eff_width(s + (" (inferred)" if e.get("inferred") else ""), "t-edge")
    widest = max([labw(e) for e in fwd] or [0.0])
    across_gap = 26
    if direction == "LR":
        along_gap = max(96.0, min(widest + 30, 300.0))
        lab_budget = along_gap - 22
    else:
        along_gap = 64.0
        lab_budget = max(110.0, max(b["w"] for b in boxes.values()) - 20)

    lay_extent, lay_off, cursor = {}, {}, 0.0
    for k in sorted(layers):
        ext = max((boxes[i]["w"] if direction == "LR" else boxes[i]["h"])
                  for i in layers[k])
        lay_extent[k], lay_off[k] = ext, cursor
        cursor += ext + along_gap

    def csize(i):
        return boxes[i]["h"] if direction == "LR" else boxes[i]["w"]

    cross = {}
    for k in sorted(layers):
        c = 0.0
        for i in layers[k]:
            cross[i] = c
            c += csize(i) + across_gap
        total = c - across_gap
        for i in layers[k]:
            cross[i] -= total / 2

    for it in range(4):
        keys = sorted(layers)
        seq = keys if it % 2 == 0 else keys[::-1]
        ref = preds if it % 2 == 0 else succs
        for k in seq:
            desired = {}
            for i in layers[k]:
                r = [cross[p] + csize(p) / 2 for p in ref[i]]
                desired[i] = (sum(r) / len(r) - csize(i) / 2) if r else cross[i]
            prev_end = None
            for i in layers[k]:
                v = desired[i]
                if prev_end is not None and v < prev_end + across_gap:
                    v = prev_end + across_gap
                cross[i] = v
                prev_end = v + csize(i)

    for i in ids:
        k = layer[i]
        if direction == "LR":
            boxes[i]["x"] = lay_off[k] + (lay_extent[k] - boxes[i]["w"]) / 2
            boxes[i]["y"] = cross[i]
        else:
            boxes[i]["y"] = lay_off[k] + (lay_extent[k] - boxes[i]["h"]) / 2
            boxes[i]["x"] = cross[i]

    for did in dboxes:
        dboxes[did] = boxes.pop(did)
    return {"direction": direction, "back": back, "chains": chains,
            "dboxes": dboxes, "lab_budget": lab_budget}


def back_route(a, b, boxes, ends, direction, i, minx, miny, maxx, maxy):
    """A return line, routed outside everything rather than back through it.

    The short version -- straight down from one box to a lane and straight up
    into the other -- runs through whatever is stacked between them, and a
    reader follows that as a chain of steps that does not exist. Each candidate
    below is tested against the boxes before it is drawn."""
    lo_y, hi_y = miny - 26 - i * 15, maxy + 28 + i * 16
    lo_x, hi_x = minx - 26 - i * 15, maxx + 28 + i * 16
    acy, bcy = a["y"] + a["h"] / 2, b["y"] + b["h"] / 2
    acx, bcx = a["x"] + a["w"] / 2, b["x"] + b["w"] / 2
    if direction == "LR":
        cands = [
            # straight down to the bottom lane and up again
            ([(acx, a["y"] + a["h"]), (acx, hi_y), (bcx, hi_y),
              (bcx, b["y"] + b["h"])], ((acx + bcx) / 2, hi_y)),
            # up over the top instead
            ([(acx, a["y"]), (acx, lo_y), (bcx, lo_y), (bcx, b["y"])],
             ((acx + bcx) / 2, lo_y)),
            # right, round the bottom, back in from the left
            ([(a["x"] + a["w"], acy), (hi_x, acy), (hi_x, hi_y), (lo_x, hi_y),
              (lo_x, bcy), (b["x"], bcy)], ((hi_x + lo_x) / 2, hi_y)),
            # right, round the top, back in from the left
            ([(a["x"] + a["w"], acy), (hi_x, acy), (hi_x, lo_y), (lo_x, lo_y),
              (lo_x, bcy), (b["x"], bcy)], ((hi_x + lo_x) / 2, lo_y)),
        ]
    else:
        cands = [
            ([(a["x"] + a["w"], acy), (hi_x, acy), (hi_x, bcy),
              (b["x"] + b["w"], bcy)], (hi_x, (acy + bcy) / 2)),
            ([(a["x"], acy), (lo_x, acy), (lo_x, bcy), (b["x"], bcy)],
             (lo_x, (acy + bcy) / 2)),
            ([(acx, a["y"] + a["h"]), (acx, hi_y), (hi_x, hi_y), (hi_x, lo_y),
              (bcx, lo_y), (bcx, b["y"])], (hi_x, (hi_y + lo_y) / 2)),
            ([(acx, a["y"] + a["h"]), (acx, hi_y), (lo_x, hi_y), (lo_x, lo_y),
              (bcx, lo_y), (bcx, b["y"])], (lo_x, (hi_y + lo_y) / 2)),
        ]
    for pts, (lx, ly) in cands:
        if not crossed_boxes(pts, boxes, ends):
            return pts, lx, ly
    pts, (lx, ly) = cands[0]
    return pts, lx, ly


def emit_layered_edges(out, labels, spec, boxes, info):
    direction = info["direction"]
    back, chains, dboxes = info["back"], info["chains"], info["dboxes"]
    edges = spec.get("edges") or []
    default_dir = spec.get("directed", True)

    minx = min(b["x"] for b in boxes.values())
    miny = min(b["y"] for b in boxes.values())
    maxx = max(b["x"] + b["w"] for b in boxes.values())
    maxy = max(b["y"] + b["h"] for b in boxes.values())

    def anchor_box(e, side):
        """The box the route heads toward first, so ports fan out sensibly."""
        ch = chains.get((e["from"], e["to"]))
        if ch:
            return dboxes[ch[0] if side == "out" else ch[-1]]
        return boxes[e["to"] if side == "out" else e["from"]]

    outs, ins = {}, {}
    for e in edges:
        if (e["from"], e["to"]) in back:
            continue
        outs.setdefault(e["from"], []).append(e)
        ins.setdefault(e["to"], []).append(e)

    def port(nid, group, e, side):
        b = boxes[nid]
        lst = group[nid]
        key = (lambda x: anchor_box(x, side)["y"]) if direction == "LR" \
            else (lambda x: anchor_box(x, side)["x"])
        lst_sorted = sorted(lst, key=key)
        i = next(j for j, x in enumerate(lst_sorted) if x is e)
        k = len(lst_sorted)
        span = min(16.0, (b["h"] if direction == "LR" else b["w"]) / (k + 1))
        off = (i - (k - 1) / 2) * span
        if direction == "LR":
            return (b["x"] + b["w"] if side == "out" else b["x"],
                    b["y"] + b["h"] / 2 + off)
        return (b["x"] + b["w"] / 2 + off,
                b["y"] + b["h"] if side == "out" else b["y"])

    def through(x1, y1, x2, y2, waypoints):
        """Orthogonal route from a port, through each waypoint band, to a port."""
        pts = [(x1, y1)]
        px, py = x1, y1
        for d in waypoints:
            if direction == "LR":
                a, bnd = d["x"], d["x"] + d["w"]
                cross = d["y"] + d["h"] / 2
                mid = (px + a) / 2
                if abs(cross - py) > 0.5:
                    pts += [(mid, py), (mid, cross)]
                pts.append((bnd, cross))
                px, py = bnd, cross
            else:
                a, bnd = d["y"], d["y"] + d["h"]
                cross = d["x"] + d["w"] / 2
                mid = (py + a) / 2
                if abs(cross - px) > 0.5:
                    pts += [(px, mid), (cross, mid)]
                pts.append((cross, bnd))
                px, py = cross, bnd
        if direction == "LR":
            mid = (px + x2) / 2
            if abs(y2 - py) > 0.5:
                pts += [(mid, py), (mid, y2)]
        else:
            mid = (py + y2) / 2
            if abs(x2 - px) > 0.5:
                pts += [(px, mid), (x2, mid)]
        pts.append((x2, y2))
        return pts

    back_i = 0
    routes = []
    for e in edges:
        inf = bool(e.get("inferred"))
        ekind = e.get("kind", "direct")
        cls = edge_paint(ekind, inf)
        directed = e.get("directed", default_dir)
        a, b = boxes[e["from"]], boxes[e["to"]]
        if (e["from"], e["to"]) in back:
            back_i += 1
            pts, lx, ly = back_route(a, b, boxes, (e["from"], e["to"]),
                                     direction, back_i, minx, miny,
                                     maxx, maxy)
        else:
            x1, y1 = port(e["from"], outs, e, "out")
            x2, y2 = port(e["to"], ins, e, "in")
            way = [dboxes[d] for d in chains.get((e["from"], e["to"]), [])]
            pts = through(x1, y1, x2, y2, way)
            if len(pts) == 2:
                lx, ly = (((x1 + x2) / 2, y1 - 8) if direction == "LR"
                          else (x1, (y1 + y2) / 2 - 2))
            else:
                m = pts[len(pts) // 2]
                lx, ly = m[0], m[1]
        ends = (e["from"], e["to"])
        if len(pts) == 2:
            bent = bend_clear(pts[0], pts[1], boxes, ends)
            if bent is not None:
                pts = bent
        routes.append({"ends": ends, "pts": list(pts)})
        route = " ".join("%.1f,%.1f" % p for p in pts)
        head, pts = edge_terminator(pts, ekind, inf, directed)
        out.append(f'<path {paint(cls)} data-edge="{esc(e["from"])}-&gt;'
                   f'{esc(e["to"])}" data-route="{route}" d="{rpath(pts)}"/>')
        if head:
            out.append(head)
        lab = edge_label_text(e)
        if lab:
            if ends not in back:
                lab = fit(lab, "t-edge", info["lab_budget"],
                          on_truncate=f'the label on the line '
                                      f'{e["from"]} -> {e["to"]}')
            labels.append(new_label(
                lab, routes[-1]["pts"], first=[(lx, ly)],
                where=f'on the line {e["from"]} -> {e["to"]}'))
    return routes


def edge_label_text(e):
    """The words that go on one line.

    An inferred line always carries the tag, in the capitals the key promises,
    even when the drafter gave it no label of its own. Before this, an inferred
    line with no label carried no mark in words at all and the key's promise
    was not kept."""
    lab = str(e.get("label", "")).strip()
    if e.get("inferred"):
        lab = (lab + " (INFERRED)") if lab else "(INFERRED)"
    return lab


# --------------------------------------------------------------------------
# Groups
# --------------------------------------------------------------------------

def group_boxes(spec, boxes, order):
    groups = {}
    by_id = {n["id"]: n for n in spec["nodes"]}
    for nid in order:
        g = str(by_id[nid].get("group", "")).strip()
        if g:
            groups.setdefault(g, []).append(nid)
    if not groups:
        return [], {}
    rects = []
    for g, members in groups.items():
        x1 = min(boxes[m]["x"] for m in members)
        y1 = min(boxes[m]["y"] for m in members)
        x2 = max(boxes[m]["x"] + boxes[m]["w"] for m in members)
        y2 = max(boxes[m]["y"] + boxes[m]["h"] for m in members)
        rects.append({"name": g, "x": x1 - 15, "y": y1 - 27,
                      "w": x2 - x1 + 30, "h": y2 - y1 + 42, "members": members})
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            if overlaps(rects[i], rects[j], tol=2):
                return [], groups
    for r in rects:
        for nid, b in boxes.items():
            if nid not in r["members"] and overlaps(r, b, tol=2):
                return [], groups
    return rects, groups


# --------------------------------------------------------------------------
# Renderers per type
# --------------------------------------------------------------------------

def render_body_layered(spec, warn_lines):
    width = float(spec.get("node_width") or (204 if spec["type"] == "flow" else 180))
    order = [n["id"] for n in spec["nodes"]]
    boxes = {n["id"]: size_box(n, width) for n in spec["nodes"]}
    info = layout_layered(spec, boxes, order)
    rects, groups = group_boxes(spec, boxes, order)
    if groups and not rects:
        # Printed in the key, so the members are named by label. An id here
        # would be unresolvable for the reader, who never sees the spec.
        say = {n["id"]: n["label"] for n in spec["nodes"]}
        warn_lines.append(
            "Groups are listed here rather than drawn as containers, because their "
            "members are not adjacent in this layout: "
            + "; ".join(f"{g} = {', '.join(say.get(i, i) for i in m)}"
                        for g, m in groups.items()))
    body = []
    for r in rects:
        body.append(f'<rect {paint("grp")} x="{r["x"]:.1f}" y="{r["y"]:.1f}" '
                    f'width="{r["w"]:.1f}" height="{r["h"]:.1f}" rx="11"/>')
        body.append(text(r["x"] + 13, r["y"] + 17,
                         fit(r["name"], "t-group", r["w"] - 26,
                             on_truncate=f'the group name "{r["name"]}"'),
                         "t-group", maxw=r["w"] - 26))
    labels = []
    routes = emit_layered_edges(body, labels, spec, boxes, info)
    for n in spec["nodes"]:
        emit_box(body, n, boxes[n["id"]])
    geo = list(boxes.values()) + rects
    x1 = min(g["x"] for g in geo)
    y1 = min(g["y"] for g in geo)
    x2 = max(g["x"] + g["w"] for g in geo)
    y2 = max(g["y"] + g["h"] for g in geo)
    return body, (x1, y1, x2, y2), boxes, {"labels": labels, "routes": routes}


def render_body_timeline(spec, warn_lines):
    card_w = float(spec.get("node_width") or 430)
    axis_x, card_x = 132.0, 166.0
    boxes, body, group_rows = {}, [], []
    y, last_group = 0.0, object()
    for n in spec["nodes"]:
        g = str(n.get("group", "")).strip()
        if g != last_group:
            if g:
                y += 10
                group_rows.append((g, y))
                y += 24
            last_group = g
        b = size_box(n, card_w)
        b["x"], b["y"] = card_x, y
        boxes[n["id"]] = b
        y += b["h"] + 20
    total_h = y - 20
    right = card_x + card_w

    body.append(f'<path {paint("axis")} d="M {axis_x:.1f} -4 L {axis_x:.1f} '
                f'{total_h + 4:.1f}"/>')
    for g, gy in group_rows:
        body.append(f'<path {paint("hair")} d="M 0 {gy - 7:.1f} L '
                    f'{right:.1f} {gy - 7:.1f}"/>')
        body.append(text(0, gy + 8,
                         fit(g, "t-group", right - 4,
                             on_truncate=f'the period name "{g}"'),
                         "t-group", maxw=right - 4))
    for n in spec["nodes"]:
        b = boxes[n["id"]]
        cy = b["y"] + 24
        body.append(f'<path {paint("hair")} d="M {axis_x + 6:.1f} {cy:.1f} L '
                    f'{card_x:.1f} {cy:.1f}"/>')
        body.append(f'<circle {paint("dot")} cx="{axis_x:.1f}" cy="{cy:.1f}" '
                    f'r="5.5"/>')
        when_w = axis_x - 16
        for i, ln in enumerate(
                wrap(n["when"], "t-when", when_w, max_lines=2,
                     on_truncate=f'the date on "{n["id"]}"')):
            body.append(text(axis_x - 14,
                             cy + 4 + i * lh(TEXT_STYLES["t-when"][0]),
                             ln, "t-when", anchor="end", maxw=when_w))
        emit_box(body, n, b)
    y1 = min([b["y"] for b in boxes.values()] + [-6])
    y2 = max(b["y"] + b["h"] for b in boxes.values())
    return body, (0.0, y1, right, y2), boxes, {"labels": [], "routes": []}


def render_body_matrix(spec, warn_lines):
    rows, cols = spec["rows"], spec["cols"]
    cw = float(spec.get("node_width") or 176)
    hdr_w = 170.0
    inner = cw - 18
    cells = {(n["row"], n["col"]): n for n in spec["nodes"]}
    sized = {n["id"]: size_box(n, cw) for n in spec["nodes"]}

    col_lines = {c["id"]: wrap(c["label"], "t-hdr", inner, max_lines=3,
                               on_truncate=f'the column heading "{c["label"]}"')
                 for c in cols}
    row_lines = {r["id"]: wrap(r["label"], "t-hdr", hdr_w - 20, max_lines=4,
                               on_truncate=f'the row heading "{r["label"]}"')
                 for r in rows}
    hdr_h = max([34.0] + [len(v) * lh(TEXT_STYLES["t-hdr"][0]) + 12
                          for v in col_lines.values()])
    row_h = {}
    for r in rows:
        hs = [sized[cells[(r["id"], c["id"])]["id"]]["h"]
              for c in cols if (r["id"], c["id"]) in cells]
        row_h[r["id"]] = max([46.0] + hs
                             + [len(row_lines[r["id"]])
                                * lh(TEXT_STYLES["t-hdr"][0]) + 22])

    total_w = hdr_w + len(cols) * cw
    body, boxes = [], {}
    for j, c in enumerate(cols):
        x = hdr_w + j * cw
        ty = hdr_h - 10 - (len(col_lines[c["id"]]) - 1) * lh(TEXT_STYLES["t-hdr"][0])
        for ln in col_lines[c["id"]]:
            body.append(text(x + cw / 2, ty, ln, "t-hdr", anchor="middle",
                             maxw=inner))
            ty += lh(TEXT_STYLES["t-hdr"][0])
    y = hdr_h
    for i, r in enumerate(rows):
        h = row_h[r["id"]]
        if i % 2 == 1:
            body.append(f'<rect {paint("cell-w")} x="0" y="{y:.1f}" '
                        f'width="{total_w:.1f}" height="{h:.1f}"/>')
        ty = y + h / 2 - (len(row_lines[r["id"]]) - 1) \
            * lh(TEXT_STYLES["t-hdr"][0]) / 2 + 4
        for ln in row_lines[r["id"]]:
            body.append(text(13, ty, ln, "t-hdr", maxw=hdr_w - 20))
            ty += lh(TEXT_STYLES["t-hdr"][0])
        for j, c in enumerate(cols):
            x = hdr_w + j * cw
            body.append(f'<rect {paint("cell")} x="{x:.1f}" y="{y:.1f}" '
                        f'width="{cw:.1f}" height="{h:.1f}"/>')
            n = cells.get((r["id"], c["id"]))
            if n is None:
                body.append(text(x + cw / 2, y + h / 2 + 4, "not stated", "t-tag",
                                 anchor="middle", maxw=inner))
                continue
            b = sized[n["id"]]
            b["x"], b["y"], b["h"] = x, y, h
            boxes[n["id"]] = b
            body.append(f'<g data-node="{esc(n["id"])}">')
            if n.get("inferred"):
                body.append(f'<rect {paint("cell-i")} x="{x + 5:.1f}" '
                            f'y="{y + 5:.1f}" width="{cw - 10:.1f}" '
                            f'height="{h - 10:.1f}" rx="6"/>')
            th = len(b["lines"]) * lh(TEXT_STYLES["t-node"][0]) \
                + len(b["nlines"]) * lh(TEXT_STYLES["t-note"][0])
            ty = y + h / 2 - th / 2 + 12
            for ln in b["lines"]:
                body.append(text(x + cw / 2, ty, ln, "t-node", anchor="middle",
                                 maxw=inner))
                ty += lh(TEXT_STYLES["t-node"][0])
            for ln in b["nlines"]:
                body.append(text(x + cw / 2, ty, ln, "t-note", anchor="middle",
                                 maxw=inner))
                ty += lh(TEXT_STYLES["t-note"][0])
            if n.get("inferred"):
                body.append(text(x + cw / 2, y + h - 10, "inferred", "t-tag",
                                 anchor="middle", maxw=inner))
            body.append("</g>")
        body.append(f'<path {paint("hair")} d="M 0 {y:.1f} L {total_w:.1f} '
                    f'{y:.1f}"/>')
        y += h
    body.append(f'<path {paint("hair")} d="M 0 {y:.1f} L {total_w:.1f} '
                f'{y:.1f}"/>')
    return body, (0.0, 0.0, total_w, y), boxes, {"labels": [], "routes": []}


def render_body_network(spec, warn_lines):
    nodes = spec["nodes"]
    width = float(spec.get("node_width") or 160)
    boxes = {n["id"]: size_box(n, width) for n in nodes}
    k = len(nodes)
    maxh = max(b["h"] for b in boxes.values())
    R = max(170.0, k * (width + 84) / (2 * math.pi), k * (maxh + 54) / (2 * math.pi))
    ang = {}
    for i, n in enumerate(nodes):
        a = -math.pi / 2 + 2 * math.pi * i / k
        ang[n["id"]] = a
        b = boxes[n["id"]]
        b["cx"], b["cy"] = R * math.cos(a), R * math.sin(a)
        b["x"], b["y"] = b["cx"] - b["w"] / 2, b["cy"] - b["h"] / 2

    body, extra, labels = [], [], []
    groups, ids = {}, [n["id"] for n in nodes]
    for n in nodes:
        g = str(n.get("group", "")).strip()
        if g:
            groups.setdefault(g, []).append(n["id"])
    contiguous = all(
        sorted(ids.index(m) for m in ms)
        == list(range(min(ids.index(m) for m in ms),
                      min(ids.index(m) for m in ms) + len(ms)))
        for ms in groups.values())
    # far enough out to clear the corner of every box, not just its height
    arc_r = max(math.hypot(bx, by)
                for b in boxes.values()
                for bx in (b["x"], b["x"] + b["w"])
                for by in (b["y"], b["y"] + b["h"])) + 26
    if groups and contiguous:
        for g, members in groups.items():
            a0 = min(ang[m] for m in members) - 0.11
            a1 = max(ang[m] for m in members) + 0.11
            p0 = (arc_r * math.cos(a0), arc_r * math.sin(a0))
            p1 = (arc_r * math.cos(a1), arc_r * math.sin(a1))
            large = 1 if (a1 - a0) > math.pi else 0
            body.append(f'<path {paint("arc")} d="M {p0[0]:.1f} {p0[1]:.1f} '
                        f'A {arc_r:.1f} {arc_r:.1f} 0 {large} 1 {p1[0]:.1f} '
                        f'{p1[1]:.1f}"/>')
            steps = 12
            for s in range(steps + 1):
                aa = a0 + (a1 - a0) * s / steps
                px, py = arc_r * math.cos(aa), arc_r * math.sin(aa)
                extra.append({"x": px - 2, "y": py - 2, "w": 4, "h": 4})
            am = (a0 + a1) / 2
            lx, ly = (arc_r + 17) * math.cos(am), (arc_r + 17) * math.sin(am)
            anchor = "middle"
            if math.cos(am) > 0.35:
                anchor = "start"
            elif math.cos(am) < -0.35:
                anchor = "end"
            lw = eff_width(g, "t-group") + 2
            body.append(text(lx, ly + 4, g, "t-group", anchor=anchor, maxw=lw))
            lx0 = lx if anchor == "start" else (lx - lw if anchor == "end"
                                               else lx - lw / 2)
            extra.append({"x": lx0, "y": ly - 6, "w": lw, "h": 16})
    elif groups:
        # Printed in the key, so the members are named by label. An id here
        # would be unresolvable for the reader, who never sees the spec.
        say = {n["id"]: n["label"] for n in nodes}
        warn_lines.append(
            "Groups are listed here rather than drawn as arcs, because their "
            "members are not adjacent around the circle: "
            + "; ".join(f"{g} = {', '.join(say.get(i, i) for i in m)}"
                        for g, m in groups.items()))

    default_dir = spec.get("directed", False)
    routes = []
    for e in spec.get("edges") or []:
        a, b = boxes[e["from"]], boxes[e["to"]]
        x1, y1 = rect_exit(a["cx"], a["cy"], a["w"], a["h"], b["cx"], b["cy"])
        x2, y2 = rect_exit(b["cx"], b["cy"], b["w"], b["h"], a["cx"], a["cy"])
        inf = bool(e.get("inferred"))
        ekind = e.get("kind", "direct")
        cls = edge_paint(ekind, inf)
        ends = (e["from"], e["to"])
        # A chord across the circle that would run through a third box makes
        # the picture read as a chain through that box. Bow it aside instead.
        pts = bend_clear((x1, y1), (x2, y2), boxes, ends) or [(x1, y1), (x2, y2)]
        routes.append({"ends": ends, "pts": list(pts)})
        route = " ".join("%.1f,%.1f" % p for p in pts)
        head, pts = edge_terminator(pts, ekind, inf,
                                    e.get("directed", default_dir))
        body.append(f'<path {paint(cls)} data-edge="{esc(e["from"])}-&gt;'
                    f'{esc(e["to"])}" data-route="{route}" d="{rpath(pts)}"/>')
        if head:
            body.append(head)
        lab = edge_label_text(e)
        if lab:
            mx, my = poly_at(routes[-1]["pts"], 0.5)[0]
            seg = math.hypot(x2 - x1, y2 - y1)
            need = eff_width(lab, "t-edge") + 26
            first = [(mx, my)]
            if seg < need:
                # the label would blot out the whole line; step it aside first
                ux, uy = (x2 - x1) / (seg or 1), (y2 - y1) / (seg or 1)
                first = [(mx - uy * 15, my + ux * 15), (mx, my)]
            labels.append(new_label(lab, routes[-1]["pts"], first=first,
                                    where=f"on the line {e['from']} -> "
                                          f"{e['to']}"))
    for n in nodes:
        emit_box(body, n, boxes[n["id"]])
    geo = list(boxes.values()) + extra
    pad = 8
    return body, (min(g["x"] for g in geo) - pad,
                  min(g["y"] for g in geo) - pad,
                  max(g["x"] + g["w"] for g in geo) + pad,
                  max(g["y"] + g["h"] for g in geo) + pad), boxes, \
        {"labels": labels, "routes": routes}


RENDERERS = {
    "flow": render_body_layered,
    "tree": render_body_layered,
    "timeline": render_body_timeline,
    "matrix": render_body_matrix,
    "network": render_body_network,
}


# --------------------------------------------------------------------------
# Whole-SVG assembly
# --------------------------------------------------------------------------

MARGIN = 32


GLYPH_W = 34.0          # width of one sample line in the key
GLYPH_GAP = 42.0        # where the key text starts when a sample is drawn


def key_sample(gname, x, ymid):
    """A drawn sample of one line style, for the key. The key names a style, so
    the key has to show it: a reader matching prose to a line on the picture
    gets it wrong, and did.

    The terminator is part of the style, so the sample carries one only when
    the diagram draws one. A network draws no heads unless a line asks for one,
    and a flow with "directed": false draws none at all; a sample with a head
    beside words that say there is none puts the two halves of one key line in
    contradiction, and sends a reader hunting the picture for an arrow that was
    never drawn. The "-plain" names are what build_key asks for in that case."""
    pts = [(x, ymid), (x + GLYPH_W, ymid)]
    if gname == "service":
        head, pts = open_head(pts)
        return [f'<path {paint("edge-svc")} d="{rpath(pts)}"/>', head]
    if gname == "service-plain":
        return [f'<path {paint("edge-svc")} d="{rpath(pts)}"/>']
    if gname == "structural":
        head, pts = tail_diamond(pts, False)
        return [f'<path {paint("edge-str")} d="{rpath(pts)}"/>', head]
    if gname == "inferred":
        return [f'<path {paint("edge-i")} d="{rpath(pts)}"/>']
    if gname == "direct-plain":
        return [f'<path {paint("edge")} d="{rpath(pts)}"/>']
    head, pts = arrowhead(pts, False)
    return [f'<path {paint("edge")} d="{rpath(pts)}"/>', head]


# What a solid line means, in the words of the diagram it is on. This used to be
# one fixed sentence about ownership charts, and it printed on the face of every
# process map, org chart and study timeline that used any line other than the
# default: a lab intake diagram carried "on an ownership chart, the box at the
# tail holds an interest in the box at the head", which is both baffling to the
# reader and false about the picture it sits under. The key may only say what is
# true of the diagram it is printed on, so the clause comes from the type.
_DIRECT_KEY = {
    "flow": "the box at the tail comes before the box at the head",
    "timeline": "the box at the tail comes before the box at the head",
    "tree": "the box at the tail sits above the box at the head",
}


def _headed(spec, edges, kind):
    """Whether any line of this kind is actually drawn with a terminator.

    A network draws no heads unless a line asks for one, so the key may not
    describe a head the reader cannot find on the picture."""
    default = spec.get("directed", spec.get("type") != "network")
    return any(e.get("directed", default) for e in edges
               if e.get("kind", "direct") == kind)


def build_key(spec, warn_lines):
    """The lines printed under the picture, as (class, text, sample-or-None).

    Nothing here may claim more than the renderer can check. The renderer knows
    what the drafter marked; it has never seen the source and cannot certify
    that the drawing matches it. So the key describes the marks, and the
    drafter's own assumptions are printed as the drafter's."""
    lines = [("t-warn", w, None) for w in warn_lines]
    nodes = spec["nodes"]
    edges = spec.get("edges") or []
    any_inf = any(n.get("inferred") for n in nodes) or \
        any(e.get("inferred") for e in edges)

    asm = [str(s).strip() for s in (spec.get("assumptions") or [])
           if str(s).strip()]
    if asm:
        lines.append((
            "t-warn",
            f"{plural(len(asm), 'reading')} chosen where the source allowed "
            "more than one, and the drawing shows only the choice: "
            + " ".join(s if s.endswith(".") else s + "." for s in asm)
            + " Confirm before relying on this.", None))
    else:
        lines.append(("t-key",
                      "The drafter recorded no point where the source allowed "
                      "more than one reading.", None))

    if any_inf:
        lines.append(("t-key",
                      "A long-dashed line or outline, carrying the tag INFERRED "
                      "in words, marks what the drafter could not find stated in "
                      "the source.", "inferred"))
    else:
        lines.append(("t-key", "Nothing on this diagram is marked INFERRED.",
                      None))

    ekinds = {e.get("kind", "direct") for e in edges}
    if ekinds - {"direct"}:
        if "direct" in ekinds:
            if _headed(spec, edges, "direct"):
                opener, glyph = "A solid line with a filled head is ", "direct"
                clause = _DIRECT_KEY.get(
                    spec["type"],
                    "it runs from the box at the tail to the box at the head")
            else:
                opener, glyph = "A plain solid line is ", "direct-plain"
                clause = ("it joins the two boxes it touches, and nothing on "
                          "it says which way round it runs")
            lines.append((
                "t-key",
                opener + "the relationship this diagram is about: " + clause
                + ".", glyph))
        if "service" in ekinds:
            svc_inferred = any(e.get("kind") == "service" and e.get("inferred")
                               for e in edges)
            svc_headed = _headed(spec, edges, "service")
            lines.append((
                "t-key",
                ("A dotted line with a hollow head is " if svc_headed
                 else "A dotted line is ")
                + "a report, a notification, "
                "a copy-in, a fee or an invoice: it carries no authority and is "
                "not a step."
                + (" Where such a line is not confirmed by the source it "
                   "is drawn as a long dash followed by a dot: still a "
                   "service, and still unconfirmed." if svc_inferred else ""),
                "service" if svc_headed else "service-plain"))
        if "structural" in ekinds:
            lines.append((
                "t-key",
                "A line with a hollow diamond at its tail is a division within "
                "one thing: the box at the head is a part of the box at the "
                "tail, or was carved out of it. It is not a step and claims no "
                "authority.", "structural"))

    kinds = {n.get("kind", "step") for n in nodes}
    shape = []
    if "terminal" in kinds:
        shape.append("a fully rounded pill is a start or an end point")
    if "decision" in kinds:
        shape.append("a box with cut corners is a decision, and the arrows leaving "
                     "it are its answers")
    if shape:
        lines.append(("t-key", "Shapes: " + "; ".join(shape) + ".", None))
    if spec["type"] == "matrix":
        # Only when the spec said so. Printing an orientation the drafter did
        # not state would be the renderer asserting the one thing about a
        # matrix it cannot see, on the face of the diagram.
        axis = spec.get("options_axis")
        if axis:
            lines.append((
                "t-key",
                "The options being compared run "
                + ("down the rows, and the criteria they are held against run "
                   "across the columns." if axis == "rows" else
                   "across the columns, and the criteria they are held against "
                   "run down the rows."), None))
        lines.append(("t-key", "A cell reading NOT STATED means the source did not "
                               "cover that combination. It does not mean no.", None))
    simp = [str(s).strip() for s in spec["simplified_away"] if str(s).strip()]
    lines.append(("t-key", "Simplified away: " + " ".join(
        s if s.endswith(".") else s + "." for s in simp), None))
    return lines


def tally_text(spec):
    """Both numbers, always, so a zero is visible as a zero.

    This line is the one a lender quotes back. It counted inferred lines as
    stated once; it prints stated and inferred separately now, and --verify
    fails on a fixture that carries inferred content if it does not."""
    nodes = spec["nodes"]
    edges = spec.get("edges") or []
    ni = len([n for n in nodes if n.get("inferred")])
    ei = len([e for e in edges if e.get("inferred")])
    t = f"{plural(len(nodes), 'element')}, {ni} marked inferred"
    if spec["type"] not in ("timeline", "matrix"):
        t += f". {plural(len(edges), 'relationship')}, {ei} marked inferred"
    return t


def build_svg(spec, allow_crowded=False, today=None):
    validate(spec, allow_crowded)
    today = today or date.today().isoformat()
    warn_lines = []
    # The warning threshold never rises above twelve. "max_nodes" may raise the
    # refusal threshold, but a diagram past twelve still says so on its face.
    cap = min(int(spec.get("max_nodes", DEFAULT_MAX_NODES)), DEFAULT_MAX_NODES)
    if len(spec["nodes"]) > cap:
        warn_lines.insert(0, (
            f"UNREADABLE: {len(spec['nodes'])} elements on one diagram, past the "
            f"limit of {cap} that a reader can hold at once. Split this into two "
            "diagrams, or raise the level of abstraction, before using it."))

    body, (bx1, by1, bx2, by2), boxes, meta = \
        RENDERERS[spec["type"]](spec, warn_lines)

    # Place the line labels, then audit the whole page, before a single file is
    # written. Everything below this point is geometry the renderer already
    # holds and used to ship without looking at.
    placed, stuck = place_labels(meta["labels"], boxes)
    if stuck is not None:
        raise SpecError(
            f'the label "{stuck["text"]}" {stuck["where"]} cannot be put '
            "anywhere on this page without printing over a box or over another "
            "label. " + _CROWDING_FIX)
    for lab in placed:
        body += label_svg(lab)
    problems = audit_layout(
        boxes, placed, meta["routes"],
        box_tol=0.5 if spec["type"] == "matrix" else None,
        names={n["id"]: n["label"] for n in spec["nodes"]})
    # Overlap is a refusal; a line passing an unrelated box is a warning on the face.
    #
    # The distinction is whether the author can do anything about it. Two boxes printed on top of
    # each other, or a label over a box, is a broken picture and the author can shorten a label or
    # split the diagram. A line routed past a box it does not connect is different: it is what a
    # decision node with a skip edge looks like -- "over the limit? no -> straight to Pay" -- and
    # that is the commonest shape in any approval process. Refusing it meant the skill could not
    # draw the diagram this audience most often wants, with a remedy (shorten your labels) that
    # does not apply. Measured 9 Aug 2026 on a four-node payment approval.
    crossing = [p for p in problems if "does not connect" in p]
    blocking = [p for p in problems if p not in crossing]
    if blocking:
        raise SpecError(blocking[0] + ". " + _CROWDING_FIX)
    for p_ in crossing:
        warn_lines.append(
            "READ THE ARROWS, NOT THE PATH: " + p_[0].upper() + p_[1:] +
            ". Follow the arrowheads; the boxes a line passes are not on its path.")
    # Lines and labels can be routed outside the boxes, so the canvas is sized
    # from everything drawn, not from the boxes alone. Anything left out here
    # is cropped at the edge of the file.
    for r in (lab["rect"] for lab in placed):
        bx1, by1 = min(bx1, r["x"]), min(by1, r["y"])
        bx2 = max(bx2, r["x"] + r["w"])
        by2 = max(by2, r["y"] + r["h"])
    for rt in meta["routes"]:
        for px, py in rt["pts"]:
            bx1, by1 = min(bx1, px - 6), min(by1, py - 6)
            bx2, by2 = max(bx2, px + 6), max(by2, py + 6)

    body_w, body_h = bx2 - bx1, by2 - by1
    canvas_w = max(680.0, body_w + 2 * MARGIN)
    text_w = canvas_w - 2 * MARGIN

    head = []
    y = MARGIN + lh(TEXT_STYLES["t-title"][0]) * 0.76
    for ln in wrap(spec["title"].strip(), "t-title", text_w, max_lines=3,
                   on_truncate="the title"):
        head.append(text(MARGIN, y, ln, "t-title", maxw=text_w))
        y += lh(TEXT_STYLES["t-title"][0])
    sub = str(spec.get("subtitle", "")).strip()
    if sub:
        y += 3
        for ln in wrap(sub, "t-sub", text_w, max_lines=3,
                       on_truncate="the subtitle"):
            head.append(text(MARGIN, y, ln, "t-sub", maxw=text_w))
            y += lh(TEXT_STYLES["t-sub"][0])
    y += 13
    head.append(f'<path {paint("hair")} d="M {MARGIN} {y:.1f} L '
                f'{canvas_w - MARGIN:.1f} {y:.1f}"/>')
    body_top = y + 28

    foot = []
    fy = body_top + body_h + 32
    foot.append(f'<path {paint("hair")} d="M {MARGIN} {fy:.1f} L '
                f'{canvas_w - MARGIN:.1f} {fy:.1f}"/>')
    fy += 21
    for cls, line, sample in build_key(spec, warn_lines):
        indent = GLYPH_GAP if sample else 0.0
        avail = text_w - indent
        if sample:
            foot += key_sample(sample, MARGIN, fy - 4)
        for ln in wrap(line, cls, avail):
            foot.append(text(MARGIN + indent, fy, ln, cls, maxw=avail))
            fy += lh(TEXT_STYLES[cls][0])
        fy += 4
    for ln in wrap(f"Source: {spec['source'].rstrip('.')}. Drawn {today}. "
                   f"{tally_text(spec)}.", "t-key", text_w):
        foot.append(text(MARGIN, fy + 6, ln, "t-key", maxw=text_w))
        fy += lh(TEXT_STYLES["t-key"][0])
    canvas_h = fy + 6 + MARGIN

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" class="dg" '
        f'viewBox="0 0 {canvas_w:.0f} {canvas_h:.0f}" width="{canvas_w:.0f}" '
        f'height="{canvas_h:.0f}" font-family=\'{FONT_STACK}\' role="img" '
        f'aria-label="{esc(spec["title"])}">',
        f"<title>{esc(spec['title'])}</title>",
        f"<style>{svg_css()}</style>",
        f'<rect {paint("plane")} x="0" y="0" width="{canvas_w:.0f}" '
        f'height="{canvas_h:.0f}"/>',
    ]
    out += head
    dx = MARGIN + (canvas_w - 2 * MARGIN - body_w) / 2 - bx1
    dy = body_top - by1
    out.append(f'<g transform="translate({dx:.1f},{dy:.1f})">')
    out += body
    out.append("</g>")
    out += foot
    out.append("</svg>")

    for b in boxes.values():
        b["x"] += dx
        b["y"] += dy
    for lab in placed:
        lab["rect"] = {**lab["rect"], "x": lab["rect"]["x"] + dx,
                       "y": lab["rect"]["y"] + dy}
    return "\n".join(out), boxes, {"labels": placed, "routes": meta["routes"],
                                   "shift": (dx, dy),
                                   "size": (canvas_w, canvas_h)}


# --------------------------------------------------------------------------
# HTML wrapper
# --------------------------------------------------------------------------

HTML_TMPL = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
  :root {
    --page:#f9f9f7; --card:#fcfcfb; --ink:#0b0b0b; --ink2:#4a4946;
    --muted:#63625c; --hair:#dcdbd3; --accent:#1b5fb0; --ring:rgba(11,11,11,.14);
    color-scheme:light;
  }
  @media (prefers-color-scheme:dark) {
    :root:not([data-theme="light"]) {
      --page:#0d0d0d; --card:#1a1a19; --ink:#fff; --ink2:#d3d2c8;
      --muted:#aeaca3; --hair:#3d3d38; --accent:#7fb2f2;
      --ring:rgba(255,255,255,.16); color-scheme:dark;
    }
  }
  :root[data-theme="dark"] {
    --page:#0d0d0d; --card:#1a1a19; --ink:#fff; --ink2:#d3d2c8;
    --muted:#aeaca3; --hair:#3d3d38; --accent:#7fb2f2;
    --ring:rgba(255,255,255,.16); color-scheme:dark;
  }
  {darkrules}
  {lightrules}
  * { box-sizing:border-box; }
  body {
    margin:0; background:var(--page); color:var(--ink);
    font-family:{font}; font-size:15px; line-height:1.55;
    -webkit-font-smoothing:antialiased;
  }
  .shell { max-width:1120px; margin:0 auto; padding:44px 26px 76px; }
  header { display:flex; align-items:flex-start; gap:22px; flex-wrap:wrap;
           justify-content:space-between; margin-bottom:26px; }
  .head-main { flex:1 1 380px; min-width:0; }
  h1 { font-size:24px; line-height:1.22; font-weight:600; margin:0 0 7px;
       letter-spacing:-.012em; }
  .eyebrow { font-size:11px; letter-spacing:.12em; text-transform:uppercase;
             color:var(--muted); margin:0 0 10px; }
  .why { font-size:14px; color:var(--ink2); margin:0; max-width:64ch; }
  .tools { display:flex; gap:8px; flex:0 0 auto; }
  button, .btn {
    font:inherit; font-size:12.5px; color:var(--ink2); background:var(--card);
    border:1px solid var(--ring); border-radius:8px; padding:7px 13px;
    cursor:pointer; text-decoration:none; white-space:nowrap;
  }
  button:hover, .btn:hover { color:var(--ink); border-color:var(--muted); }
  button:focus-visible, .btn:focus-visible {
    outline:2px solid var(--accent); outline-offset:2px; }
  .frame { background:var(--card); border:1px solid var(--ring);
           border-radius:14px; padding:16px; overflow-x:auto; }
  /* Pinned to the authored pixel size, so 13px node text is 13px in every
     diagram this skill produces. Stretching the SVG to the container made a
     wide diagram render its labels at 9px and a tall one at 18px, and two
     artifacts from one skill stopped looking like one system. */
  .frame svg { display:block; width:auto; height:auto; max-width:100%;
               margin:0 auto; }
  @media (max-width:760px) {
    .frame { overflow-x:auto; }
    .frame svg { max-width:none; }
  }
  .notes { margin-top:28px; display:grid; gap:20px;
           grid-template-columns:repeat(auto-fit,minmax(270px,1fr)); }
  .note h2 { font-size:11px; letter-spacing:.12em; text-transform:uppercase;
             color:var(--muted); margin:0 0 9px; font-weight:600; }
  .note ul { margin:0; padding-left:18px; }
  .note li { font-size:13.5px; color:var(--ink2); margin-bottom:6px; }
  .note p { font-size:13.5px; color:var(--ink2); margin:0; }
  details { margin-top:28px; border-top:1px solid var(--hair); padding-top:16px; }
  summary { font-size:12.5px; color:var(--muted); cursor:pointer; }
  pre { background:var(--card); border:1px solid var(--ring); border-radius:10px;
        padding:15px; overflow-x:auto; font-size:12px; line-height:1.5;
        color:var(--ink2); margin-top:12px;
        font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
  footer { margin-top:32px; font-size:12px; color:var(--muted);
           border-top:1px solid var(--hair); padding-top:15px; max-width:78ch; }
  /* Print. The dark-mode selectors above are (0,3,1); a bare :root here would
     be (0,1,0) and lose to them whatever the order, which printed white ink on
     white paper for anyone whose OS is in dark mode or who had clicked the
     toggle. So every ink token is reset here, and the SVG is repainted light
     under all three theme selectors, from the last block in the sheet. */
  @media print {
    :root, :root[data-theme="dark"], :root[data-theme="light"] {
      --page:#fff; --card:#fff; --ink:#0b0b0b; --ink2:#4a4946;
      --muted:#63625c; --hair:#dcdbd3; --accent:#1b5fb0;
      --ring:rgba(11,11,11,.28); color-scheme:light;
    }
    {printrules}
    body { background:#fff; color:#0b0b0b; }
    .tools, details { display:none; }
    .shell { padding:0; max-width:none; }
    .frame { border:none; padding:0; break-inside:avoid; background:#fff; }
    .frame svg { max-width:100%; }
    .notes { break-inside:avoid; }
    footer { break-inside:avoid; }
  }
</style>
</head>
<body>
<div class="shell">
  <header>
    <div class="head-main">
      <p class="eyebrow">{eyebrow}</p>
      <h1>{title}</h1>
      <p class="why">{why}</p>
    </div>
    <div class="tools">
      <button id="tg" type="button">Light / dark</button>
      <a class="btn" download="{stem}.svg" href="{svgdata}">Save the SVG</a>
    </div>
  </header>
  <div class="frame">
{svg}
  </div>
  <div class="notes">
    <div class="note"><h2>Assumed, not stated</h2>{assumed}</div>
    <div class="note"><h2>Simplified away</h2><ul>{simp}</ul></div>
    <div class="note"><h2>What is not stated</h2><p>{inferred}</p></div>
    <div class="note"><h2>Source</h2><p>{source} Drawn {today}.</p></div>
  </div>
  <details>
    <summary>Editable source. Paste this back to Claude, say what you want
      changed, and the diagram is rebuilt from it. You never have to start
      again.</summary>
    <pre>{spec}</pre>
  </details>
  <footer>This file is self-contained. It works offline, stores nothing, and can
    be forwarded as a single attachment. The SVG beside it drops straight into a
    slide or a document. Nothing here is legal, tax, investment or compliance
    advice.</footer>
</div>
<script>
(function () {
  var b = document.getElementById('tg');
  b.addEventListener('click', function () {
    var r = document.documentElement;
    var cur = r.getAttribute('data-theme');
    if (!cur) {
      cur = (window.matchMedia &&
        window.matchMedia('(prefers-color-scheme: dark)').matches)
        ? 'dark' : 'light';
    }
    r.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
  });
})();
</script>
</body>
</html>
"""

_HTML_KEYS = ("title", "why", "eyebrow", "svg", "simp", "assumed", "inferred",
              "source", "today", "spec", "stem", "svgdata", "darkrules",
              "lightrules", "printrules", "font")


def build_html(spec, svg_text, stem, today=None):
    today = today or date.today().isoformat()
    simp = "".join(f"<li>{esc(s)}</li>" for s in spec["simplified_away"]
                   if str(s).strip())
    asm = [str(s).strip() for s in (spec.get("assumptions") or [])
           if str(s).strip()]
    if asm:
        assumed = ("<ul>" + "".join(f"<li>{esc(s)}</li>" for s in asm)
                   + "</ul><p>Each of these is a reading the source allowed and "
                     "the drafter chose. The picture shows only the choice. "
                     "Confirm each one before this is relied on.</p>")
    else:
        assumed = ("<p>The drafter recorded no point where the source allowed "
                   "more than one reading.</p>")
    # Node labels, never ids. Step 5 asks the drafter to walk this list back to
    # the person who described the structure, and that person has never seen
    # "sib1".
    by_id = {n["id"]: n["label"] for n in spec["nodes"]}
    inf_nodes = [n["label"] for n in spec["nodes"] if n.get("inferred")]
    inf_edges = [f'the line from "{by_id[e["from"]]}" to "{by_id[e["to"]]}"'
                 for e in (spec.get("edges") or []) if e.get("inferred")]
    if inf_nodes or inf_edges:
        inferred = ("Drawn dashed and tagged INFERRED, because the source did not "
                    "state it: " + esc("; ".join(inf_nodes + inf_edges)) +
                    ". Confirm each one before this goes to anybody.")
    else:
        inferred = ("Nothing on this diagram is marked INFERRED: every box and "
                    "every line was drawn as stated. Nothing checked that "
                    "against the source, so read the diagram back, box by box, "
                    "to the person who described it.")
    dark_media = ("@media (prefers-color-scheme:dark){"
                  + theme_rules(':root:not([data-theme="light"]) svg.dg', DARK)
                  + "}")
    body = HTML_TMPL.replace("{", "{{").replace("}", "}}")
    for k in _HTML_KEYS:
        body = body.replace("{{" + k + "}}", "{" + k + "}")
    return body.format(
        title=esc(spec["title"]),
        eyebrow=spec["type"].upper() + " DIAGRAM",
        why=esc(spec["why_this_type"]),
        svg="\n".join("    " + ln for ln in svg_text.split("\n")),
        simp=simp,
        assumed=assumed,
        inferred=inferred,
        source=esc(spec["source"].rstrip(".") + "."),
        today=today,
        spec=esc(json.dumps(spec, indent=2, ensure_ascii=False)),
        stem=esc(stem),
        svgdata="data:image/svg+xml;base64,"
                + base64.b64encode(svg_text.encode("utf-8")).decode("ascii"),
        darkrules=dark_media
                  + theme_rules(':root[data-theme="dark"] svg.dg', DARK),
        lightrules=theme_rules(':root[data-theme="light"] svg.dg', LIGHT),
        printrules="".join(
            theme_rules(pfx + " svg.dg", LIGHT)
            for pfx in (":root", ':root[data-theme="dark"]',
                        ':root[data-theme="light"]',
                        ':root:not([data-theme="light"])')),
        font=FONT_STACK,
    )


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------

def require_cairosvg():
    """--png needs a rasteriser. Say so before rendering anything, not after.

    Three different failures used to print one identical line saying cairosvg
    was not installed. The expensive one is a `pip` that belongs to a different
    interpreter than the one running this script: the install reports success,
    the next --png run prints the same message, and a reader with no way to tell
    the two apart concludes the tool is broken and skips Step 4.5. So name the
    interpreter to install into, and separate "not installed" from "installed
    but its own dependency is missing" and from "installed but the native cairo
    library is not on this machine", which no pip command fixes."""
    here = sys.executable or "python3"
    fallback = (" Without it, run the identical command with --png removed: "
                "that needs nothing but the standard library and writes the "
                ".svg and the .html, and the .html opens in any browser and "
                "shows the same picture.")
    try:
        import cairosvg           # noqa: F401
        return cairosvg
    except ImportError as e:
        missing = (getattr(e, "name", None) or "cairosvg").split(".")[0]
        if missing == "cairosvg":
            raise SpecError(
                "--png needs cairosvg to turn the SVG into an image, and this "
                f"Python cannot import it. Install it into the interpreter "
                f"that runs this script: {here} -m pip install cairosvg. Use "
                "that whole line rather than a bare `pip install cairosvg`: a "
                "bare pip often belongs to a different Python, in which case it "
                "reports success and this same message comes back."
                + fallback)
        raise SpecError(
            f"--png found cairosvg, but importing it failed because {missing!r} "
            f"is missing. Install that into the same interpreter: {here} -m pip "
            f"install {missing}, then re-run the identical command." + fallback)
    except OSError as e:
        raise SpecError(
            "--png found cairosvg, but it cannot load the cairo graphics "
            f"library underneath it ({e}). That is a system library rather than "
            "a Python package, so pip will not fix it: install it with `brew "
            "install cairo` on macOS or `apt-get install libcairo2` on Debian "
            "or Ubuntu, then re-run the identical command." + fallback)


def render_to_files(spec, out_arg, allow_crowded=False, today=None,
                    spec_path=None, png=False):
    cairosvg = require_cairosvg() if png else None
    out = Path(out_arg).expanduser()
    stem = out.name
    for ext in (".svg", ".html", ".htm", ".json"):
        if stem.lower().endswith(ext):
            stem = stem[: -len(ext)]
    if stem.endswith(".spec"):
        stem = stem[:-5]
    if not stem:
        raise SpecError("output path has no file name")
    parent = out.parent if str(out.parent) else Path(".")
    try:
        parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise SpecError(f"cannot create output directory {parent}: {e}")
    svg_text, boxes, meta = build_svg(spec, allow_crowded, today)
    html = build_html(spec, svg_text, stem, today)
    p_svg = parent / (stem + ".svg")
    p_html = parent / (stem + ".html")
    p_spec = parent / (stem + ".spec.json")
    p_png = parent / (stem + ".png")

    # The .spec.json beside the diagram is the file the skill calls the source
    # and tells the user to edit. Re-running from a stale copy elsewhere would
    # overwrite that edit without a word, so refuse instead.
    if p_spec.exists() and spec_path is not None:
        try:
            same_file = p_spec.resolve() == Path(spec_path).expanduser().resolve()
        except OSError:
            same_file = False
        if not same_file:
            unreadable = None
            try:
                on_disk = json.loads(p_spec.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                on_disk, unreadable = None, e
            # A file of this name that will not parse used to be treated as
            # absent and overwritten in silence. It is the likeliest thing in
            # the directory to be a hand-edit that broke -- a trailing comma or
            # a curly quote, which is the failure this renderer now hints at by
            # name -- so it is the last file to overwrite without asking.
            if unreadable is not None:
                raise SpecError(
                    f"{p_spec} already exists and cannot be read as JSON "
                    f"({unreadable}). That is the name this command writes the "
                    "editable source to, so the file sitting there is most "
                    "likely an edit of it that broke; overwriting it would "
                    "discard the edit without a word. Run this command with "
                    f"--spec {p_spec} to be told which character to change, or "
                    "pick a different --out.")
            if on_disk is not None and on_disk != spec:
                raise SpecError(
                    f"{p_spec} already exists and differs from the spec you "
                    "passed in. That file is the editable source beside the "
                    "diagram; overwriting it would silently discard whatever "
                    f"was changed in it. Re-run with --spec {p_spec}, or pick "
                    "a different --out.")
    try:
        p_svg.write_text(svg_text, encoding="utf-8")
        p_html.write_text(html, encoding="utf-8")
        p_spec.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")
        if cairosvg is not None:
            cairosvg.svg2png(bytestring=svg_text.encode("utf-8"),
                             write_to=str(p_png), scale=2.0,
                             background_color="#ffffff")
    except OSError as e:
        raise SpecError(f"cannot write output files into {parent}: {e}")
    return (p_svg, p_html, p_spec, svg_text, html, boxes, meta,
            p_png if cairosvg is not None else None)


EXAMPLE = {
    "type": "flow",
    "direction": "LR",
    "title": "How a new request gets picked up",
    "subtitle": "As described by the team lead, 6 August 2026",
    "why_this_type": ("A fixed sequence with one decision point, so a flow. It is "
                      "not a tree: nothing here reports to anything else."),
    "source": "Walkthrough with the team lead, 6 August 2026",
    "simplified_away": [
        "How long each step usually takes is not shown",
        "The three people who can approve are drawn as one box"
    ],
    "assumptions": [
        "The query back to the requester was described as happening "
        "'sometimes'; it is drawn as a return to the start, which is one "
        "reading of that"
    ],
    "nodes": [
        {"id": "notice", "label": "Request comes in", "kind": "terminal",
         "note": "Through the team's intake form", "group": "Intake"},
        {"id": "check", "label": "Check it against the intake criteria",
         "group": "Intake"},
        {"id": "size", "label": "Is it over the standing limit?",
         "kind": "decision"},
        {"id": "auto", "label": "The owner schedules it"},
        {"id": "approve", "label": "Second sign-off required",
         "note": "Any one of the three named approvers"},
        {"id": "pay", "label": "Work starts and is logged", "kind": "terminal"}
    ],
    "edges": [
        {"from": "notice", "to": "check"},
        {"from": "check", "to": "size"},
        {"from": "size", "to": "auto", "label": "no"},
        {"from": "size", "to": "approve", "label": "yes"},
        {"from": "auto", "to": "pay"},
        {"from": "approve", "to": "pay"},
        {"from": "check", "to": "notice", "label": "query back to the requester"}
    ]
}


# --------------------------------------------------------------------------
# Verification
# --------------------------------------------------------------------------

def _fixtures():
    fx = {"flow": json.loads(json.dumps(EXAMPLE))}
    fx["tree"] = {
        "type": "tree", "title": "Who decides what",
        "why_this_type": "One chain of authority with a single top, so a tree.",
        "source": "Governance memo dated 1 July 2026",
        "simplified_away": ["Advisers with no vote are not shown"],
        "assumptions": [],
        "nodes": [
            {"id": "board", "label": "Board", "group": "Standing"},
            {"id": "inv", "label": "Investment committee", "group": "Standing"},
            {"id": "ops", "label": "Operating committee", "group": "Standing"},
            {"id": "pub", "label": "Public markets", "note": "Quarterly review"},
            {"id": "priv", "label": "Private markets"},
            {"id": "hr", "label": "Staffing", "inferred": True,
             "note": "Not in the memo; placed on the reporting line"},
        ],
        "edges": [
            {"from": "board", "to": "inv"}, {"from": "board", "to": "ops"},
            {"from": "inv", "to": "pub"}, {"from": "inv", "to": "priv"},
            {"from": "ops", "to": "hr", "inferred": True},
        ],
    }
    fx["timeline"] = {
        "type": "timeline", "title": "The sale, start to close",
        "why_this_type": "Dated events in one order, so a timeline.",
        "source": "Closing checklist circulated 20 May 2026",
        "simplified_away": ["Diligence workstreams ran in parallel and are one row"],
        "assumptions": ["The checklist gave no year, so these are read as the same calendar year"],
        "nodes": [
            {"id": "a", "label": "Letter of intent signed", "when": "12 January",
             "group": "Before signing"},
            {"id": "b", "label": "Diligence opens", "when": "26 January",
             "note": "Data room live", "group": "Before signing"},
            {"id": "c", "label": "Price adjusted", "when": "9 March",
             "group": "Before signing"},
            {"id": "d", "label": "Signing", "when": "2 April", "kind": "terminal",
             "group": "Closing"},
            {"id": "e", "label": "Regulatory clearance", "when": "late May",
             "inferred": True, "note": "Timing not stated; the team expects May",
             "group": "Closing"},
        ],
    }
    fx["matrix"] = {
        "type": "matrix", "title": "Three options against what matters",
        "why_this_type": "Options compared on the same criteria, so a matrix.",
        "source": "Options paper, 14 June 2026",
        "simplified_away": ["Cost is stated as a band, not a figure"],
        "assumptions": [],
        "rows": [{"id": "cost", "label": "Cost to run"},
                 {"id": "speed", "label": "Time to first output"},
                 {"id": "ctrl", "label": "Control retained"}],
        "cols": [{"id": "a", "label": "Keep in house"},
                 {"id": "b", "label": "Outsource"},
                 {"id": "c", "label": "Hybrid"}],
        "nodes": [
            {"id": "c1", "row": "cost", "col": "a", "label": "Highest"},
            {"id": "c2", "row": "cost", "col": "b", "label": "Lowest"},
            {"id": "c3", "row": "cost", "col": "c", "label": "Middle",
             "inferred": True, "note": "Not costed in the paper"},
            {"id": "c4", "row": "speed", "col": "a", "label": "Nine months"},
            {"id": "c5", "row": "speed", "col": "b", "label": "Six weeks"},
            {"id": "c6", "row": "speed", "col": "c", "label": "Three months"},
            {"id": "c7", "row": "ctrl", "col": "a", "label": "Full"},
            {"id": "c8", "row": "ctrl", "col": "c", "label": "Shared"},
        ],
    }
    # The same comparison the other way round: the options down the side and
    # the criteria across the top. It is an ordinary way to write a matrix, the
    # caption counts it correctly, and it is here because binding the options
    # to the columns come what may refused it.
    fx["matrix_t"] = {
        "type": "matrix", "title": "Three ways to run it, side by side",
        "why_this_type": ("Three options held against the same two criteria, "
                          "so a matrix."),
        "source": "Options paper, 14 June 2026",
        "options_axis": "rows",
        "simplified_away": ["Cost is stated as a band, not a figure"],
        "assumptions": [],
        "rows": [{"id": "in", "label": "Keep in house"},
                 {"id": "out", "label": "Outsource"},
                 {"id": "mix", "label": "Hybrid"}],
        "cols": [{"id": "cost", "label": "Cost to run"},
                 {"id": "speed", "label": "Time to first output"}],
        "nodes": [
            {"id": "t1", "row": "in", "col": "cost", "label": "Highest"},
            {"id": "t2", "row": "out", "col": "cost", "label": "Lowest"},
            {"id": "t3", "row": "in", "col": "speed", "label": "Nine months"},
            {"id": "t4", "row": "out", "col": "speed", "label": "Six weeks"},
            {"id": "t5", "row": "mix", "col": "speed", "label": "Three months"},
        ],
    }
    fx["network"] = {
        "type": "network", "title": "Who talks to whom on this deal",
        "why_this_type": ("Relationships with no top and no fixed order, so a "
                          "network rather than a tree."),
        "source": "Stated by the deal lead, 3 August 2026",
        "simplified_away": ["How often people speak is not shown"],
        "assumptions": [],
        "nodes": [
            {"id": "fam", "label": "Family principal", "group": "Inside"},
            {"id": "cio", "label": "Chief investment officer", "group": "Inside"},
            {"id": "cnsl", "label": "Outside counsel", "group": "Advisers"},
            {"id": "acct", "label": "Accountant", "group": "Advisers"},
            {"id": "sell", "label": "Seller", "group": "Counterparty"},
            {"id": "bank", "label": "Seller's banker", "group": "Counterparty"},
        ],
        "edges": [
            {"from": "fam", "to": "cio", "label": "weekly"},
            {"from": "cio", "to": "cnsl"},
            {"from": "cio", "to": "acct"},
            {"from": "cio", "to": "bank", "label": "all price talk",
             "directed": True},
            {"from": "bank", "to": "sell"},
            {"from": "cnsl", "to": "acct", "label": "tax structure",
             "inferred": True},
        ],
    }
    # The chart that went out wrong. It is a fixture now: ten boxes, a fee line
    # that must not look like a holding, two severance lines that must not look
    # like holdings either, and two lines converging on one box across a circle
    # where the straight chord runs through a third box.
    fx["entity"] = {
        "type": "network",
        "title": "How the family holding structure fits together",
        "subtitle": "Ownership solid; the management fee on its own kind of line",
        "why_this_type": ("The management company is held directly by both "
                          "siblings and sits outside the trust, so no single "
                          "top exists and a tree would assert one: a network."),
        "source": "Structure walkthrough with the principal, 6 August 2026",
        "simplified_away": [
            "No ownership percentages were stated, so no line carries one",
            "Trustee, trust protector and distribution committee roles were "
            "not mentioned",
            "The three operating subsidiaries were not named",
        ],
        "assumptions": [
            "The dynasty trust is drawn holding the LLC directly and the "
            "branch sub-trusts holding no LLC interest; the source is equally "
            "consistent with the sub-trusts holding it",
            "Which sibling belongs to which branch was not stated and no line "
            "is drawn between them",
        ],
        "nodes": [
            {"id": "dyn", "label": "Dynasty trust", "note": "South Dakota",
             "group": "Trusts"},
            {"id": "br1", "label": "Branch sub-trust A", "group": "Trusts"},
            {"id": "br2", "label": "Branch sub-trust B", "group": "Trusts"},
            {"id": "llc", "label": "Delaware LLC", "group": "Holding"},
            {"id": "op1", "label": "Operating subsidiary one",
             "group": "Holding"},
            {"id": "op2", "label": "Operating subsidiary two",
             "group": "Holding"},
            {"id": "op3", "label": "Operating subsidiary three",
             "group": "Holding"},
            {"id": "mgmt", "label": "Management company",
             "note": "Outside the trust", "group": "Management"},
            {"id": "sib1", "label": "First sibling", "group": "Management"},
            {"id": "sib2", "label": "Second sibling", "group": "Management"},
        ],
        "edges": [
            {"from": "dyn", "to": "llc", "label": "owns", "directed": True},
            {"from": "dyn", "to": "br1", "label": "severed into",
             "kind": "structural"},
            {"from": "dyn", "to": "br2", "label": "severed into",
             "kind": "structural"},
            {"from": "llc", "to": "op1", "label": "holds", "directed": True},
            {"from": "llc", "to": "op2", "directed": True},
            {"from": "llc", "to": "op3", "directed": True},
            # Deliberately BOTH a non-direct kind and inferred. No fixture combined
            # the two, so the interaction went unexercised and shipped broken: the
            # inferred stroke overwrote the service stroke, the key described a
            # dotted line that was nowhere on the picture, and Step 4.5 told the
            # reader to check exactly that.
            {"from": "llc", "to": "mgmt", "label": "pays a fee",
             "kind": "service", "directed": True, "inferred": True},
            {"from": "sib1", "to": "mgmt", "label": "owns", "directed": True},
            {"from": "sib2", "to": "mgmt", "label": "owns", "directed": True},
        ],
    }
    return fx


def _local(tag):
    return tag.split("}")[-1] if isinstance(tag, str) else ""


# --------------------------------------------------------------------------
# Independent text measurement for --verify.
#
# measure() decides where wrap() breaks a line and also writes data-maxw. A
# verifier that re-ran measure() would be checking wrap() against itself and
# could never fail. So --verify re-measures every string with real TrueType
# faces it did not write: DejaVu for Latin, and a CJK face for full-width
# codepoints, exactly as a browser's font fallback would.
# --------------------------------------------------------------------------

# Linux first (the sandbox this normally runs in), then macOS, then Windows. The
# list was Linux-only, so --verify failed on any laptop: no face found meant the
# overflow check could not run independently and the whole run reported FAIL, on a
# machine where nothing was actually wrong. Liberation and FreeSans were already
# accepted as stand-ins for DejaVu, so the metrics here were never required to
# match a single face exactly — the Arial/Helvetica entries below sit in the same
# tolerance the Liberation fallback already assumed.
_FACE_PATHS = {
    "latin": ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
              "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
              "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/Library/Fonts/Arial.ttf",
              "/System/Library/Fonts/Helvetica.ttc",
              "C:/Windows/Fonts/arial.ttf"),
    "latin-bold": ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                   "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                   "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
                   "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                   "/Library/Fonts/Arial Bold.ttf",
                   "C:/Windows/Fonts/arialbd.ttf"),
    "wide": ("/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
             "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
             "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
             "/System/Library/Fonts/Hiragino Sans GB.ttc",
             "C:/Windows/Fonts/msgothic.ttc"),
}


def _load_faces(px=64):
    """Return {role: font} for every face that is actually on this machine."""
    from PIL import ImageFont
    faces = {}
    for role, paths in _FACE_PATHS.items():
        for p in paths:
            if not Path(p).exists():
                continue
            try:
                faces[role] = (ImageFont.truetype(p, px), p)
                break
            except (OSError, ValueError):
                continue
    return faces


def real_width(s, size, weight, ls, faces, px=64):
    """Advance width in px from the real font files, char by char, with the
    same per-script fallback a browser does. Returns None if no face exists."""
    if "latin" not in faces:
        return None
    heavy = str(weight) in ("600", "700", "800", "900", "bold")
    latin = faces.get("latin-bold" if heavy else "latin", faces["latin"])[0]
    wide = faces.get("wide", (None, None))[0]
    total = 0.0
    for ch in str(s):
        o = ord(ch)
        is_wide = any(a <= o <= b for a, b in _WIDE_RANGES)
        if is_wide and wide is not None:
            total += wide.getlength(ch)
        elif is_wide:
            total += px          # full-width, by definition of the range
        else:
            total += latin.getlength(ch)
    return total / px * float(size) + ls * len(str(s))


# Claims the renderer is not in a position to make. It has never seen the
# source; it knows only what the drafter marked. A chart that certifies its own
# completeness and is wrong is worse than one that is merely wrong, because the
# certification tells the reader to stop checking.
_FORBIDDEN_CLAIMS = (
    "Nothing is inferred",
    "was stated in the source",
    "were stated in the source",
    "Every solid element was stated",
    "traces to something stated in the source",
)

# Sentences that assert the diagram is a particular kind of chart. This skill
# draws process maps, org charts, study timelines and entity structures from
# one renderer, and the renderer knows which shape it drew but never which
# subject. Wording that leaks one subject into all of them printed "on an
# ownership chart, the box at the tail holds an interest in the box at the
# head" onto a lab intake diagram, and put "on an ownership chart the commonest
# is which entity holds what" into the refusal a marketer sees first. Naming
# entity charts as *one* case a rule matters for is fine and the docs do it;
# stating the diagram is one is not.
_DOMAIN_BLEED = (
    "ownership chart",
    "holds an interest in the box",
    "confers no interest",
    "nobody owns anybody",
    "which entity holds what",
)


def _check_artifact(name, spec, svg_text, html, boxes, problems, faces=None,
                    meta=None):
    from lxml import etree
    try:
        root = etree.fromstring(svg_text.encode("utf-8"))
    except etree.XMLSyntaxError as e:
        problems.append(f"{name}: the SVG is not well-formed XML: {e}")
        return

    texts, node_els, edge_ids, painted = [], {}, set(), []
    for el in root.iter():
        t = _local(el.tag)
        if t == "text":
            texts.append(el)
        if t in ("rect", "polygon", "circle", "path", "text"):
            painted.append(el)
        if el.get("data-node"):
            node_els[el.get("data-node")] = el
        if el.get("data-edge"):
            edge_ids.add(el.get("data-edge"))

    all_text = " ".join("".join(el.itertext()) for el in texts)
    # Wrapping inserts line breaks, and a script with no spaces (CJK) breaks
    # mid-run, so compare with all whitespace removed. Every character of every
    # label must survive to the SVG: this is what catches a silent trim.
    dense = "".join(all_text.split())

    for n in spec["nodes"]:
        if n["id"] not in node_els:
            problems.append(f'{name}: node "{n["id"]}" was declared but is not in '
                            "the rendered SVG")
        for field in ("label", "note", "when"):
            want = "".join(str(n.get(field, "")).split())
            if want and want not in dense:
                problems.append(
                    f'{name}: the {field} on "{n["id"]}" does not appear in '
                    f'full in the SVG: "{n[field]}". Something shortened it.')
    if len(node_els) != len(spec["nodes"]):
        problems.append(f"{name}: {len(node_els)} nodes drawn for "
                        f"{len(spec['nodes'])} declared")
    for e in spec.get("edges") or []:
        key = f'{e["from"]}->{e["to"]}'
        if key not in edge_ids:
            problems.append(f"{name}: edge {key} was declared but is not drawn")
    if len(edge_ids) != len(spec.get("edges") or []):
        problems.append(f"{name}: {len(edge_ids)} edges drawn for "
                        f"{len(spec.get('edges') or [])} declared")

    # Every text fits the slot it was measured into, measured with a font this
    # script did not write. Re-running measure() here would only prove wrap()
    # agrees with itself.
    for el in texts:
        mw = el.get("data-maxw")
        if not mw:
            continue
        s = "".join(el.itertext())
        cls = (el.get("class") or "").split()[0]
        size, weight, _f, ls, _u = TEXT_STYLES[cls]
        if float(el.get("font-size")) != float(size):
            problems.append(f"{name}: text carries font-size "
                            f"{el.get('font-size')} but class {cls} is {size}")
        w = measure(s, size, weight, ls)
        if w > float(mw) + 0.6:
            problems.append(f'{name}: text "{s}" is {w:.0f}px wide in a '
                            f"{float(mw):.0f}px slot; it would overflow")
        if faces:
            rw = real_width(s, size, weight, ls, faces)
            if rw is not None and rw > float(mw) + 0.6:
                problems.append(
                    f'{name}: text "{s}" really measures {rw:.0f}px in the '
                    f"installed {faces['latin'][1].rsplit('/', 1)[-1]} face but "
                    f"sits in a {float(mw):.0f}px slot; it overflows when a "
                    "browser draws it")

    # nothing is drawn outside the canvas, so nothing is cropped
    vb = [float(v) for v in (root.get("viewBox") or "0 0 0 0").split()]
    gel = next((e for e in root.iter()
                if (e.get("transform") or "").startswith("translate(")), None)
    gtx, gty = 0.0, 0.0
    if gel is not None:
        gtx, gty = (float(v) for v in
                    gel.get("transform")[10:].rstrip(")").split(","))
    for el in texts:
        cls = (el.get("class") or "").split()[0]
        s = "".join(el.itertext())
        size, weight, _f, ls, upper = TEXT_STYLES[cls]
        w = eff_width(s, cls)
        if faces:
            rw = real_width(s.upper() if upper else s, size, weight, ls, faces)
            if rw is not None:
                w = max(w, rw)
        x = float(el.get("x"))
        if gel is not None and gel in list(el.iterancestors()):
            x += gtx
        a = el.get("text-anchor") or "start"
        left = x - (0 if a == "start" else (w if a == "end" else w / 2))
        if left < -1 or left + w > vb[2] + 1:
            problems.append(f'{name}: the text "{s}" runs off the edge of the '
                            "canvas and would be cropped")

    # boxes do not collide
    rects = [b for b in boxes.values() if "x" in b]
    hit = False
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            if overlaps(rects[i], rects[j]) and not hit:
                problems.append(f"{name}: two node boxes overlap")
                hit = True

    # no line is drawn through a box it does not connect.
    # Routes are recorded inside the translated body group; the node geometry
    # is in page coordinates, so undo the translate before comparing.
    tx, ty = 0.0, 0.0
    for el in root.iter():
        tr = el.get("transform") or ""
        if tr.startswith("translate("):
            tx, ty = (float(v) for v in tr[10:].rstrip(")").split(","))
            break
    for el in root.iter():
        rt = el.get("data-route")
        if not rt:
            continue
        key = (el.get("data-edge") or "").replace("&gt;", ">")
        ends = key.split("->")
        pts = [(float(p.split(",")[0]) + tx, float(p.split(",")[1]) + ty)
               for p in rt.split()]
        crossed = sorted({nid for i in range(len(pts) - 1)
                          for nid, bx in boxes.items()
                          if nid not in ends and "x" in bx
                          and seg_hits_rect(pts[i], pts[i + 1], bx)})
        for nid in crossed:
            # build_svg draws this one and stamps READ THE ARROWS, NOT THE PATH
            # on the face of the diagram instead of refusing it, because a
            # decision node with a skip edge is the commonest approval shape
            # there is. So what is checked here is that the warning reached the
            # picture, not that the crossing is absent.
            if "READTHEARROWS,NOTTHEPATH" in dense:
                continue
            problems.append(f"{name}: the line {key} is drawn straight through "
                            f'the box "{nid}", which it does not connect, and '
                            "no READ THE ARROWS warning is printed on the face "
                            "of the diagram")

    # renders without the stylesheet: every painted element states its colours
    for el in painted:
        if el.get("fill") is None and el.get("stroke") is None:
            problems.append(f"{name}: a <{_local(el.tag)}> element has no fill or "
                            "stroke attribute, so it would vanish in a renderer "
                            "that ignores stylesheets")
            break
    if "var(--" in svg_text:
        problems.append(f"{name}: the SVG uses CSS custom properties, which several "
                        "slide and document renderers ignore")

    # self-contained
    for blob, what in ((svg_text, "SVG"), (html, "HTML")):
        clean = blob.replace("http://www.w3.org/2000/svg", "").replace("url(#", "")
        for bad in ("http://", "https://", "@import", "<image", "xlink:",
                    "localStorage", "sessionStorage", "<script src", "<link "):
            if bad in clean:
                problems.append(f"{name}: the {what} contains {bad!r}; the artifact "
                                "must be self-contained and storage-free")

    # inferred content is marked in shape and in words, never by colour alone
    for n in spec["nodes"]:
        if not n.get("inferred"):
            continue
        el = node_els.get(n["id"])
        if el is None:
            continue
        shapes = [c for c in el.iter()
                  if _local(c.tag) in ("rect", "polygon", "circle")]
        if not any("dasharray" in (s.get("stroke-dasharray") or "") or
                   s.get("stroke-dasharray") for s in shapes):
            problems.append(f'{name}: node "{n["id"]}" is flagged inferred but is '
                            "not drawn with a dashed outline")
        words = " ".join("".join(c.itertext()) for c in el.iter()
                         if _local(c.tag) == "text").lower()
        if "inferred" not in words:
            problems.append(f'{name}: node "{n["id"]}" carries no visible '
                            "INFERRED tag")
    n_inf_edges = 0
    for e in spec.get("edges") or []:
        if not e.get("inferred"):
            continue
        n_inf_edges += 1
        key = f'{e["from"]}->{e["to"]}'
        el = next((x for x in root.iter() if x.get("data-edge") == key), None)
        # A service line keeps its dot when it is unconfirmed, so the pattern it
        # gets is the long dash WITH the dot appended rather than the long dash
        # alone. Both begin with the long dash, which is what the reader is being
        # asked to recognise; requiring the bare pattern here would have forced
        # confidence to keep overwriting kind.
        want = {DOTDASH} if e.get("kind") == "service" else {DASH}
        if el is None or el.get("stroke-dasharray") not in want:
            problems.append(f"{name}: edge {key} is flagged inferred but is "
                            "not drawn with the long dash that is reserved "
                            "for inferred content (expected %s, got %r)"
                            % ("/".join(sorted(want)),
                               None if el is None else el.get("stroke-dasharray")))
    # The key promises the tag INFERRED, in capitals. Every inferred line has
    # to carry it, including one the drafter gave no label to -- which used to
    # leave that line with no mark in words anywhere on the page.
    if all_text.count("(INFERRED)") < n_inf_edges:
        problems.append(
            f"{name}: {n_inf_edges} line(s) are flagged inferred but only "
            f'{all_text.count("(INFERRED)")} carry the literal tag the key '
            "promises")

    # every edge kind gets its own stroke, and the key draws a sample of it
    for e in spec.get("edges") or []:
        want_cls = edge_paint(e.get("kind", "direct"), bool(e.get("inferred")))
        key = f'{e["from"]}->{e["to"]}'
        el = next((x for x in root.iter() if x.get("data-edge") == key), None)
        if el is not None and (el.get("class") or "") != want_cls:
            problems.append(f"{name}: edge {key} is kind "
                            f'{e.get("kind", "direct")!r} but is painted '
                            f'{el.get("class")!r}, not {want_cls!r}')
    kinds_used = {e.get("kind", "direct") for e in (spec.get("edges") or [])}
    if kinds_used - {"direct"}:
        samples = {(x.get("class") or "") for x in root.iter()
                   if _local(x.tag) == "path" and not x.get("data-edge")}
        for k in kinds_used:
            if edge_paint(k, False) not in samples:
                problems.append(
                    f"{name}: the diagram carries {k!r} lines but the key "
                    "draws no sample of one, so a reader has only prose to "
                    "match against the picture")

    # the tally printed in the footer is arithmetically true, with stated and
    # inferred counted apart, and reads as English for a count of one
    want = tally_text(spec)
    if want not in all_text:
        problems.append(f'{name}: the footer does not carry the true tally '
                        f'"{want}"')
    for wrong in ("1 elements", "1 relationships", "1 stated relationships"):
        if wrong in all_text:
            problems.append(f'{name}: the artifact prints "{wrong}"')

    # no claim the renderer is not in a position to keep
    for blob, what in ((all_text, "SVG"), (html, "HTML")):
        for claim in _FORBIDDEN_CLAIMS:
            if claim in blob:
                problems.append(
                    f"{name}: the {what} carries the claim {claim!r}. The "
                    "renderer has never seen the source and cannot keep that "
                    "promise; it may say what was marked, not what is true.")

    # A declared orientation reaches the face of the diagram. The count check
    # reads "options_axis"; if the key kept it to itself, the reader would be
    # holding the sentence against a grid that never says which axis is which.
    axis = spec.get("options_axis")
    if axis:
        want = "".join(("The options being compared run down the rows"
                        if axis == "rows"
                        else "The options being compared run across the "
                             "columns").split())
        if want not in dense:
            problems.append(f'{name}: "options_axis" is declared and the key '
                            "does not say which axis carries the options")

    # every recorded assumption reaches the face of the diagram
    for s_ in spec.get("assumptions") or []:
        head = str(s_).strip().split()[0]
        if head and head not in all_text:
            problems.append(f'{name}: the recorded assumption "{s_}" is not '
                            "printed on the diagram")
    if "why_this_type" in spec:
        _check_counts(spec, spec["nodes"])

    # nothing on the page is printed over anything else
    if meta is not None:
        shifted = [{"ends": r["ends"],
                    "pts": [(p[0] + meta["shift"][0], p[1] + meta["shift"][1])
                            for p in r["pts"]]} for r in meta["routes"]]
        for line in audit_layout(
                boxes, meta["labels"], shifted,
                box_tol=0.5 if spec["type"] == "matrix" else None):
            if "does not connect" in line:
                # The same split build_svg makes: a crossing is a warning on
                # the face, an overlap is a refusal.
                if "READTHEARROWS,NOTTHEPATH" not in dense:
                    problems.append(f"{name}: {line}, and no READ THE ARROWS "
                                    "warning is printed on the face of the "
                                    "diagram")
                continue
            problems.append(f"{name}: {line}")

    # every simplified_away line reaches the face of the diagram
    for s in spec["simplified_away"]:
        head = str(s).strip().split()[0]
        if head and head not in all_text:
            problems.append(f'{name}: the simplified-away line "{s}" is not '
                            "printed on the diagram")

    if "<svg" not in html:
        problems.append(f"{name}: the HTML does not contain the diagram inline")
    if "&quot;type&quot;" not in html or "<pre>" not in html:
        problems.append(f"{name}: the HTML does not carry the editable source")
    for needed in ("Simplified away", "data-theme", "@media print", "Save the SVG"):
        if needed not in html:
            problems.append(f"{name}: the HTML is missing {needed!r}")
    _check_print_css(name, html, problems)
    _check_svg_scaling(name, html, problems)


def _css_block(html, opener):
    """The text of one balanced brace block starting at `opener`."""
    i = html.find(opener)
    if i < 0:
        return None
    j = html.find("{", i)
    depth, k = 0, j
    while k < len(html):
        if html[k] == "{":
            depth += 1
        elif html[k] == "}":
            depth -= 1
            if depth == 0:
                return html[j:k + 1]
        k += 1
    return None


def _check_print_css(name, html, problems):
    """Printing must not put white ink on white paper. The dark-mode selectors
    are (0,3,1); a print block that only resets --page loses to them."""
    block = _css_block(html, "@media print")
    if block is None:
        problems.append(f"{name}: the HTML has no @media print block")
        return
    for tokname in ("--ink:", "--ink2:", "--muted:", "--page:", "--card:"):
        if tokname not in block:
            problems.append(f"{name}: the print block does not reset {tokname}; "
                            "printing from dark mode would put white text on "
                            "white paper")
    if '[data-theme="dark"]' not in block:
        problems.append(f"{name}: the print block does not override the "
                        "data-theme=dark selector, which outranks it")
    plane = f'.plane{{fill:{LIGHT["surface"]};}}'
    if plane not in block.replace(" ", ""):
        problems.append(f"{name}: the print block does not repaint svg.dg in "
                        "light colours, so the diagram prints as a dark slab")
    if f'.t-node{{fill:{LIGHT["ink"]};}}' not in block.replace(" ", ""):
        problems.append(f"{name}: the print block does not repaint the SVG "
                        "text in light-theme ink")
    # Both dark selectors in the page are (0,3,1). The print repaint has to
    # match or beat them on specificity AND come later in the sheet, or the
    # diagram prints as a dark slab on white paper.
    flat = html.replace(" ", "")
    start = flat.find("@mediaprint")
    for sel in (':root[data-theme="dark"]svg.dg',
                ':root:not([data-theme="light"])svg.dg'):
        if sel + ".plane{fill:" + LIGHT["surface"] not in flat[start:]:
            problems.append(f"{name}: the print block does not repaint "
                            f"{sel} in light colours, so that theme prints "
                            "as a dark slab")
        dark_here = sel + ".plane{fill:" + DARK["surface"]
        if dark_here in flat and flat.rfind(dark_here) > start:
            problems.append(f"{name}: a dark rule for {sel} appears after the "
                            "print block and would win on source order")


def _decls(rule):
    body = rule[rule.find("{") + 1:]
    return {d.split(":", 1)[0].strip(): d.split(":", 1)[1].strip()
            for d in body.split(";") if ":" in d}


def _check_svg_scaling(name, html, problems):
    """The SVG must render at its authored size, not stretched to the frame."""
    i = html.find(".frame svg {")
    rule = html[i:html.find("}", i)] if i >= 0 else ""
    d = _decls(rule)
    if d.get("width") == "100%":
        problems.append(f"{name}: .frame svg is stretched to the container "
                        "width, so identical type renders at different sizes "
                        "in different diagrams")
    if d.get("width") != "auto":
        problems.append(f"{name}: .frame svg does not pin the diagram to its "
                        f"authored pixel size (width is {d.get('width')!r})")


def _check_contrast(problems):
    """The INFERRED tag is the safety marker this skill turns on. It has to be
    legible, in both themes, on every surface it can land on."""
    for tname, table in (("light", LIGHT), ("dark", DARK)):
        for cls, (size, _w, fillv, _ls, _u) in TEXT_STYLES.items():
            fg = tok(fillv, table)
            need = 4.5 if size < 18 else 3.0
            for bgk in TEXT_BACKDROPS:
                c = contrast(fg, table[bgk])
                if c < need:
                    problems.append(
                        f"contrast: {tname} text class {cls} at {size}px is "
                        f"{fg} on {table[bgk]} = {c:.2f}:1, under the {need}:1 "
                        "WCAG AA floor")
        for stroke in ("node-stroke", "accent", "warn"):
            for bgk in ("surface", "node-fill", "group-fill", "infer-fill"):
                c = contrast(table[stroke], table[bgk])
                if c < 3.0:
                    problems.append(
                        f"contrast: {tname} {stroke} on {bgk} is {c:.2f}:1, "
                        "under the 3:1 floor for a shape outline")


def _check_geometry_audit(problems):
    """The audit itself, on geometry built to break it.

    Every defect that reached a reader was visible-only and exited zero: a
    label printed through a box, two labels printed over each other, a line
    drawn across a third box. Those three cases are pinned here, against the
    functions the renderer actually calls, so that a future edit that quietly
    stops checking one of them fails this run instead of a board pack."""
    boxes = {
        "a": {"x": 0.0, "y": 0.0, "w": 100.0, "h": 50.0},
        "b": {"x": 400.0, "y": 0.0, "w": 100.0, "h": 50.0},
        "mid": {"x": 220.0, "y": 5.0, "w": 60.0, "h": 40.0},
    }

    # 1. a straight run from a to b goes through "mid" and is caught
    if crossed_boxes([(100.0, 25.0), (400.0, 25.0)], boxes, ("a", "b")) \
            != ["mid"]:
        problems.append("audit: a line drawn straight through a box it does "
                        "not connect is no longer detected")
    else:
        print("  audited  a line drawn through a box it does not connect")

    # ... and is bowed clear rather than refused, when there is room
    bent = bend_clear((100.0, 25.0), (400.0, 25.0), boxes, ("a", "b"))
    if bent is None or crossed_boxes(bent, boxes, ("a", "b")):
        problems.append("audit: a crossing line is no longer routed around "
                        "the box it crossed")
    else:
        print("  audited  the same line routed around it instead")

    # 2. a label with nowhere to go is refused, not printed over a box
    tight = {"a": {"x": 0.0, "y": 0.0, "w": 1000.0, "h": 1000.0}}
    lab = new_label("owns directly", [(20.0, 500.0), (980.0, 500.0)],
                    where="on the line sib2 -> mgmt")
    placed, stuck = place_labels([lab], tight)
    if stuck is None:
        problems.append("audit: a label with no clear space was placed on top "
                        "of a box instead of being refused")
    else:
        print("  refused  a line label with nowhere to sit clear of a box")

    # 3. two labels forced onto the same baseline do not overprint
    open_space = {"a": {"x": -400.0, "y": -400.0, "w": 10.0, "h": 10.0}}
    l1 = new_label("branch not stated (INFERRED)",
                   [(-70.0, 0.0), (-70.0, 60.0)], first=[(-70.5, 0.0)],
                   where="on the line dyn -> sib1")
    l2 = new_label("branch not stated (INFERRED)",
                   [(70.0, 0.0), (70.0, 60.0)], first=[(70.5, 0.0)],
                   where="on the line dyn -> sib2")
    placed, stuck = place_labels([l1, l2], open_space)
    if stuck is not None:
        problems.append("audit: two labels on one baseline were refused "
                        "outright when moving one of them would have cleared "
                        "them")
    elif audit_layout(open_space, placed, []):
        problems.append("audit: two labels on one baseline still print over "
                        "each other")
    else:
        print("  audited  two labels on one baseline moved apart, not "
              "overprinted")

    # 4. the audit reports an overprint it is handed
    bad_lab = dict(l1)
    bad_lab["rect"] = {"x": -10.0, "y": -9.0, "w": 40.0, "h": 18.0}
    if not audit_layout({"a": {"x": 0.0, "y": 0.0, "w": 30.0, "h": 30.0}},
                        [bad_lab], []):
        problems.append("audit: a label sitting on a box is no longer "
                        "reported")
    else:
        print("  audited  a label sitting on a box is reported")


_NUMBER_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS_WORDS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
               "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}


def _spell(n):
    """A count as this skill's documentation writes it: in words, under 100."""
    if n < 20:
        return _NUMBER_WORDS[n]
    tens = {v: k for k, v in _TENS_WORDS.items()}
    if n % 10 == 0:
        return tens.get(n - n % 10, str(n))
    return f"{tens[n - n % 10]}-{_NUMBER_WORDS[n % 10]}"


def _check_doc_counts(doc, refused, drawn, problems):
    """SKILL.md prints the size of this self-test, and it drifted.

    SKILL.md said --verify "refuses forty-six bad specs, draws seven correct
    ones" while the run refused forty-eight and drew nine. Nobody was harmed by
    it, but it is exactly the number a reviewer checks first, and a wrong one
    there costs the rest of the document its credit. Checking it here means the
    sentence cannot go stale again without this run saying so, and saying what
    to write instead."""
    import re
    if not doc.exists():
        problems.append(f"bundled file missing: {doc}")
        return
    text = doc.read_text(encoding="utf-8")
    for pattern, actual, what in (
            (r"refuses ([a-z]+(?:-[a-z]+)?) bad specs", refused,
             "bad specs refused"),
            (r"draws ([a-z]+(?:-[a-z]+)?) correct ones", drawn,
             "good specs drawn")):
        m = re.search(pattern, text)
        want = _spell(actual)
        if m is None:
            problems.append(
                f"{doc.name} no longer states how many {what} --verify covers. "
                f'Restore the sentence, with "{want}".')
        elif m.group(1) != want:
            problems.append(
                f'{doc.name} says --verify covers "{m.group(1)}" {what}; this '
                f'run covered {actual}. Change that word to "{want}".')
    print("  checked  SKILL.md's stated self-test size against this run")


def _check_json_hints(problems, out_root):
    """A hand-edited spec that will not parse is told which character to change.

    The spec is written by hand, and the two things that break it first are a
    comma after the last entry and a curly quote carried in from a document.
    `json` calls both "Expecting property name enclosed in double quotes",
    which strands anyone who does not already read JSON. Both directions are
    pinned here: the fault is named, and a curly apostrophe sitting legally
    inside a label is not blamed when something else broke the file."""
    good = json.dumps({"a": [1, 2], "b": "x"}, indent=2)
    cases = [
        ("a comma after the last entry in a list",
         good.replace("2\n", "2,\n", 1), "delete that comma"),
        ("a curly quote where JSON needs a straight one",
         good.replace('"b"', "\u201cb\u201d", 1), "retype those quote marks"),
        ("a missing comma between two entries",
         good.replace("],", "]", 1), "a comma is missing"),
        ("a string whose closing quote was deleted",
         good.replace('"x"', '"x', 1), "a line break falls inside a piece of "
         "text"),
        ("a file that stops part way through",
         good[:good.index('"b"') + 6], 'the closing " is missing'),
    ]
    # Through load_spec, not through _json_hint alone: the hint has to reach
    # the line the reader actually sees on stderr.
    where = out_root / "broken-json"
    where.mkdir(parents=True, exist_ok=True)
    for i, (label, raw, want) in enumerate(cases):
        f = where / f"case{i}.spec.json"
        f.write_text(raw, encoding="utf-8")
        try:
            load_spec(f)
        except SpecError as e:
            if want not in str(e):
                problems.append(
                    f'a spec broken by {label} is not told to "{want}"; the '
                    f"message reads: {e}")
            elif "not valid JSON" not in str(e):
                problems.append(f"a spec broken by {label} is not told that it "
                                f"is the JSON that is wrong: {e}")
            else:
                print(f"  hinted   {label}")
            continue
        problems.append(f"the fixture for {label} loaded, so nothing about that "
                        "failure is being tested")

    # The other direction. A curly apostrophe inside a label is legal JSON and
    # ordinary English, and blaming it for an unrelated break would send
    # somebody retyping every quote mark in a file whose real fault is a comma.
    legal = json.dumps({"label": "the manager\u2019s register", "a": [1, 2]},
                       indent=2, ensure_ascii=False)
    if json.loads(legal)["label"] != "the manager\u2019s register":
        problems.append("the legal-apostrophe fixture does not round-trip")
    broken = legal.replace("2\n", "2,\n", 1)
    try:
        json.loads(broken)
    except json.JSONDecodeError as e:
        hint = _json_hint(broken, e)
        if "quote marks" in hint:
            problems.append(
                "a curly apostrophe sitting legally inside a label was blamed "
                f"for a fault that is a trailing comma: {hint}")
        elif "delete that comma" not in hint:
            problems.append(f"a trailing comma alongside a legal apostrophe was "
                            f"not named as the fault: {hint}")
        else:
            print("  hinted   the comma, not the apostrophe legally in a label")
    else:
        problems.append("the mixed fixture parses, so nothing is being tested")


def _check_cairosvg_advice(problems, out_root):
    """--png printed one message for three different failures.

    The costly one is a `pip` belonging to a different interpreter than the one
    running this script: it installs, reports success, and the next --png run
    prints the identical "not installed" line, which is where a reader decides
    the tool is broken and skips Step 4.5 -- the step this skill is most
    insistent about. Each cause now names the command that fixes it, and each
    is exercised here against a stub, so a machine that has cairosvg installed
    still tests all three."""
    import shutil
    saved_path = list(sys.path)
    saved_mod = sys.modules.get("cairosvg", "absent")
    root = out_root / "cairosvg-stubs"
    cases = [
        ("cairosvg missing from this interpreter", None,
         (sys.executable, "-m pip install cairosvg", "--png removed")),
        ("cairosvg present but a dependency of its own is missing",
         "import cairo_backend_not_here  # noqa\n",
         ("-m pip install cairo_backend_not_here", "--png removed")),
        ("cairosvg present but the native cairo library is not",
         "raise OSError('no library called cairo-2 was found')\n",
         ("brew install cairo", "apt-get install libcairo2", "--png removed")),
    ]
    try:
        for i, (label, body, wants) in enumerate(cases):
            sys.modules.pop("cairosvg", None)
            here = None
            if body is None:
                sys.modules["cairosvg"] = None
            else:
                here = root / f"case{i}"
                here.mkdir(parents=True, exist_ok=True)
                (here / "cairosvg.py").write_text(body, encoding="utf-8")
                sys.path.insert(0, str(here))
            try:
                require_cairosvg()
                problems.append(f"--png went ahead with {label}")
            except SpecError as e:
                absent = [w for w in wants if w not in str(e)]
                if absent:
                    problems.append(
                        f"the --png refusal for {label} leaves the reader "
                        f"stuck: {absent} missing from: {e}")
                elif "\n" in str(e):
                    problems.append(f"the --png refusal for {label} runs to "
                                    "more than the one line on stderr the "
                                    "documentation promises")
                else:
                    print(f"  advised  {label}")
            finally:
                if here is not None:
                    sys.path.remove(str(here))
    finally:
        sys.path[:] = saved_path
        sys.modules.pop("cairosvg", None)
        if saved_mod != "absent":
            sys.modules["cairosvg"] = saved_mod
        shutil.rmtree(root, ignore_errors=True)


def _check_key_wording(problems):
    """The key describes the diagram it is printed on, and no other kind.

    The line explaining a solid arrow read "on an ownership chart, the box at
    the tail holds an interest in the box at the head" on every diagram using
    any line but the default -- including a lab intake diagram for new
    starters, where it is both baffling and false. It is the one piece of text
    on the picture the drafter cannot change from the spec, so it may only say
    what is true of this diagram. Only the renderer's own sentences are scanned:
    a drafter is free to write "ownership chart" in a title."""
    base = {
        "title": "A title", "why_this_type": "Because.", "source": "A source",
        "simplified_away": ["Nothing was left out"], "assumptions": [],
        "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"},
                  {"id": "c", "label": "C"}, {"id": "d", "label": "D"}],
        "edges": [{"from": "a", "to": "b", "directed": True},
                  {"from": "b", "to": "c", "kind": "service", "label": "copy",
                   "directed": True},
                  {"from": "b", "to": "d", "kind": "structural"}],
    }
    wanted = {"flow": "comes before", "tree": "sits above",
              "network": "the relationship this diagram is about"}
    for dtype, want in wanted.items():
        mine = " ".join(t for _c, t, samp in build_key({**base, "type": dtype}, [])
                        if samp)
        if want not in mine:
            problems.append(
                f"key wording: on a {dtype}, the line explaining a solid arrow "
                f'no longer says "{want}". It reads: {mine}')
        for bleed in _DOMAIN_BLEED + ("org chart", "entity chart"):
            if bleed in mine.lower():
                problems.append(
                    f"key wording: the key on a {dtype} prints {bleed!r} on the "
                    "face of the diagram, which asserts a kind of chart the "
                    "spec never said this was")
        print(f"  checked  the key on a {dtype} describes a {dtype}")

    # A network draws no heads unless a line asks for one, and the key may not
    # describe a terminator the reader cannot find on the picture.
    loose = {**base, "type": "network",
             "edges": [{k: v for k, v in e.items() if k != "directed"}
                       for e in base["edges"]]}
    mine = " ".join(t for _c, t, samp in build_key(loose, []) if samp)
    if "filled head" in mine or "hollow head" in mine:
        problems.append("key wording: a network drawn without arrowheads still "
                        "tells the reader to look for one: " + mine)
    else:
        print("  checked  a network with no arrowheads describes none")


def _check_key_glyphs(problems):
    """The glyph drawn in the key is the glyph the words beside it name.

    Making the wording head-aware without making the sample head-aware put the
    two halves of one key line in contradiction: a network with no "directed"
    anywhere -- which is a network's documented default -- printed "A plain
    solid line is ... nothing on it says which way round it runs" beside a
    drawn sample carrying a filled arrowhead, and "A dotted line is a report"
    beside a hollow chevron, with neither terminator anywhere on the picture.
    Step 4.5 of SKILL.md tells the reader to find each key sample on the
    diagram; on that diagram the check failed. Both directions are pinned:
    heads drawn when the words promise them, and none when they do not."""
    base = {
        "title": "A title", "why_this_type": "Because.", "source": "A source",
        "simplified_away": ["Nothing was left out"], "assumptions": [],
        "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"},
                  {"id": "c", "label": "C"}],
        "edges": [{"from": "a", "to": "b"},
                  {"from": "b", "to": "c", "kind": "service", "label": "copy"}],
    }
    # The words and the glyph name come out of one call, so they cannot drift.
    for label, spec in (("a headless network", {**base, "type": "network"}),
                        ('a flow with "directed": false',
                         {**base, "type": "flow", "directed": False}),
                        ("a network whose lines ask for heads",
                         {**base, "type": "network", "directed": True}),
                        ("an ordinary flow", {**base, "type": "flow"})):
        for _cls, words, glyph in build_key(spec, []):
            if glyph not in ("direct", "direct-plain", "service",
                             "service-plain"):
                continue
            promised = "head" in words
            drawn = not glyph.endswith("-plain")
            if promised != drawn:
                problems.append(
                    f"key glyph: on {label} the key says {words!r} but the "
                    f"sample drawn beside it is {glyph!r}, so the words and "
                    "the picture in one key line disagree")
        svg, _boxes, _meta = build_svg(spec, today="2026-08-06")
        heads = svg.count("<polygon")
        headless = (spec.get("directed") is False
                    or (spec["type"] == "network" and "directed" not in spec))
        if headless:
            if heads:
                problems.append(
                    f"key glyph: {label} draws no arrowheads, but its SVG "
                    f"still contains {heads} filled head(s) -- the key sample "
                    "is showing a terminator the picture never uses")
        elif not heads:
            problems.append(f"key glyph: {label} draws arrowheads, but none "
                            "appears anywhere in the SVG")
        print(f"  checked  the key sample on {label} matches its words")


def _check_broken_durable_spec(problems, out_root):
    """A .spec.json that will not parse is the likeliest broken hand-edit.

    The guard against overwriting the user's editable source read the file and
    treated a parse failure as "no file there", so a spec someone had edited
    and broken -- a trailing comma, a curly quote, the two faults this renderer
    now names by character -- was silently replaced by a re-render from an
    older copy. That is the one file in the directory the skill tells the user
    to edit."""
    where = out_root / "broken-durable"
    where.mkdir(parents=True, exist_ok=True)
    theirs = where / "d.spec.json"
    theirs.write_text('{"title": "half an edit",\n', encoding="utf-8")
    before = theirs.read_text(encoding="utf-8")
    fx = _fixtures()
    try:
        render_to_files(fx["flow"], where / "d", today="2026-08-06",
                        spec_path=str(where / "somewhere-else.json"))
    except SpecError as e:
        if theirs.read_text(encoding="utf-8") != before:
            problems.append("a .spec.json that will not parse was overwritten "
                            "even though the render was refused")
        elif "cannot be read as JSON" not in str(e) or "--spec" not in str(e):
            problems.append("the guard on an unparseable .spec.json fired for "
                            f"the wrong reason, or names no way out: {e}")
        else:
            print("  refused  overwriting a .spec.json that will not parse")
        return
    problems.append("a .spec.json that will not parse was overwritten from a "
                    "stale copy without a word; that is the user's source file")


def verify(tmpdir):
    # `re` is not a module-level import in this file; it is pulled in where it is
    # used. It is needed twice in here, so it is taken once at the top -- a second
    # `import re` further down would make the name function-local for the whole
    # function and break the first use with UnboundLocalError.
    import re
    import tempfile
    for mod, why in (("lxml", "to parse the SVG back"),
                     ("PIL", "to re-measure text against the real fonts")):
        try:
            __import__(mod)
        except ImportError:
            print(f"--verify needs {mod} {why}, and it is not installed. "
                  f"Install it with: pip install {mod}", file=sys.stderr)
            return 1
    problems = []
    out_root = Path(tmpdir) if tmpdir else Path(
        tempfile.mkdtemp(prefix="diagram-verify-"))
    out_root.mkdir(parents=True, exist_ok=True)

    faces = _load_faces()
    if "latin" in faces:
        got = ", ".join(sorted(p.rsplit("/", 1)[-1] for _f, p in faces.values()))
        print(f"  measuring text against real font files: {got}")
    else:
        problems.append(
            "no TrueType face was found on this machine, so text could only be "
            "measured with this script's own table, which is what wrap() "
            "already used. Install fonts-dejavu-core and re-run; until then "
            "the overflow check is not independent. Looked in: "
            + ", ".join(_FACE_PATHS["latin"]))

    _check_contrast(problems)

    try:
        import cairosvg           # noqa: F401
        has_png = True
        print("  rasterising every fixture through cairosvg as well")
    except ImportError:
        has_png = False
        print("  cairosvg is not installed, so --png and the raster pass are "
              "skipped; the geometry audit below still runs")

    fx = _fixtures()
    for name, spec in fx.items():
        try:
            (p_svg, p_html, p_spec, svg_text, html, boxes, meta,
             _p_png) = render_to_files(spec, out_root / name,
                                       today="2026-08-06", png=has_png)
        except SpecError as e:
            problems.append(f"{name}: fixture failed to render: {e}")
            continue
        if not (p_svg.exists() and p_html.exists() and p_spec.exists()):
            problems.append(f"{name}: not all three files were written")
            continue
        _check_artifact(name, spec, svg_text, html, boxes, problems, faces,
                        meta)
        # Every kind named in the key has to be findable on the picture. The key is
        # not decoration: Step 4.5 tells the reader to hold it against the drawing,
        # and a key that describes a stroke nothing uses trains them to stop
        # checking. This reads the strokes actually emitted rather than trusting
        # that the paint table was consulted.
        dashes = set(re.findall(r'stroke-dasharray="([^"]+)"', svg_text))
        for e in spec.get("edges") or []:
            kind, inf = e.get("kind", "direct"), bool(e.get("inferred"))
            if kind == "service" and DOT not in dashes:
                problems.append(
                    f"{name}: a service line is on this diagram and the key says a "
                    f"dotted line is a service, but no dotted stroke was emitted")
            if kind == "service" and inf and DOTDASH not in dashes:
                problems.append(
                    f"{name}: an unconfirmed service line lost its dot. Confidence "
                    f"must not overwrite kind: a fee misread as a holding is the "
                    f"error the kinds exist to prevent")
        print(f"  rendered {name:9s} {p_svg.name}, {p_html.name}, {p_spec.name}")

    # the .spec.json beside a diagram is never quietly overwritten from a
    # stale copy of itself
    stale = out_root / "clobber"
    try:
        render_to_files(fx["flow"], stale, today="2026-08-06",
                        spec_path=str(out_root / "elsewhere.json"))
        edited = json.loads(json.dumps(fx["flow"]))
        edited["nodes"][0]["label"] = "Call notice arrives by fax"
        (stale.parent / "clobber.spec.json").write_text(
            json.dumps(edited, indent=2), encoding="utf-8")
        render_to_files(fx["flow"], stale, today="2026-08-06",
                        spec_path=str(out_root / "elsewhere.json"))
        problems.append("re-rendering over an edited .spec.json overwrote it "
                        "without a word; that is the user's source file")
    except SpecError as e:
        if "discard" not in str(e):
            problems.append(f"the stale-source guard fired for the wrong "
                            f"reason: {e}")
        else:
            print("  refused  overwriting an edited .spec.json from a stale "
                  "input")

    # Three options down the side, four stages across the top, and a caption
    # that counts both. The everyday word names the axis the options are held
    # against, which is a thing captions ordinarily do; binding those words to
    # the options axis refused this whole grid.
    stagewise = {
        "type": "matrix", "title": "Three suppliers, stage by stage",
        "why_this_type": "Three options across four stages, so a matrix.",
        "source": "Procurement note, 2 July 2026",
        "simplified_away": ["Prices are shown as bands, not figures"],
        "assumptions": [],
        "rows": [{"id": "n", "label": "Northgate"},
                 {"id": "b", "label": "Bellway"},
                 {"id": "c", "label": "Carrow"}],
        "cols": [{"id": "s1", "label": "Quote"},
                 {"id": "s2", "label": "Sample"},
                 {"id": "s3", "label": "Pilot"},
                 {"id": "s4", "label": "Rollout"}],
        "nodes": [
            {"id": "p1", "row": "n", "col": "s1", "label": "Two weeks"},
            {"id": "p2", "row": "b", "col": "s1", "label": "Same day"},
            {"id": "p3", "row": "c", "col": "s1", "label": "Four days"},
            {"id": "p4", "row": "n", "col": "s2", "label": "Passed"},
            {"id": "p5", "row": "b", "col": "s2", "label": "Failed"},
            {"id": "p6", "row": "n", "col": "s3", "label": "Ran to plan"},
        ],
    }

    negatives = [
        ("an edge to an undefined node",
         {**fx["flow"], "edges": fx["flow"]["edges"]
          + [{"from": "pay", "to": "ghost"}]}, "not a declared node id"),
        ("a loop in a tree",
         {**fx["tree"], "edges": fx["tree"]["edges"]
          + [{"from": "pub", "to": "board"}]}, "loop"),
        ("two parents in a tree",
         {**fx["tree"], "edges": fx["tree"]["edges"]
          + [{"from": "ops", "to": "pub"}]}, "not a tree"),
        ("an empty spec", {**fx["flow"], "nodes": []}, "nothing to draw"),
        ("no reason given for the type",
         {**fx["flow"], "why_this_type": ""}, "why_this_type"),
        ("nothing said about what was left out",
         {**fx["flow"], "simplified_away": []}, "simplified_away"),
        ("no source recorded", {**fx["flow"], "source": ""}, "source"),
        ("edges on a timeline",
         {**fx["timeline"], "edges": [{"from": "a", "to": "b"}]}, "takes no edges"),
        ("a timeline entry with no date",
         {**fx["timeline"], "nodes": [{**n, "when": ""} if n["id"] == "c" else n
                                      for n in fx["timeline"]["nodes"]]},
         'no "when"'),
        ("a timeline group split in two",
         {**fx["timeline"], "nodes": [{**n, "group": "Before signing"}
                                      if n["id"] == "e" else n
                                      for n in fx["timeline"]["nodes"]]},
         "contiguous"),
        ("more nodes than a reader can hold",
         {**fx["flow"], "nodes": fx["flow"]["nodes"]
          + [{"id": f"x{i}", "label": f"Extra step {i}"} for i in range(9)]},
         "past the readable limit"),
        ("an unknown diagram type", {**fx["flow"], "type": "sankey"},
         "must be one of"),
        ("a duplicate node id",
         {**fx["flow"], "nodes": fx["flow"]["nodes"]
          + [{"id": "pay", "label": "Again"}]}, "duplicate node id"),
        ("a field that would ship unrendered inside the artifact",
         {**fx["flow"], "internal_notes": "account 4821-9930, do not share"},
         "does not draw"),
        ("an unrendered field on a node",
         {**fx["flow"], "nodes": [{**fx["flow"]["nodes"][0],
                                   "draft_label": "REDACTED"}]
          + fx["flow"]["nodes"][1:]}, "does not draw"),
        ("a node label that is not text",
         {**fx["flow"], "nodes": [{**fx["flow"]["nodes"][0], "label": {"x": 1}}]
          + fx["flow"]["nodes"][1:]}, "non-text label"),
        ("a simplified-away entry that is not text",
         {**fx["flow"], "simplified_away": [{"a": 1}]}, "must be a non-empty"),
        ("a node width that is not a number",
         {**fx["flow"], "node_width": "wide"}, "must be a number between 90"),
        ("a negative node width, which makes the box vanish",
         {**fx["flow"], "node_width": -300}, "must be a number between 90"),
        ("a node width wider than any renderer will rasterise",
         {**fx["flow"], "node_width": 100000}, "must be a number between 90"),
        ("a node cap of zero", {**fx["flow"], "max_nodes": 0},
         "must be a number between 1"),
        ("a node cap that is not a number",
         {**fx["flow"], "max_nodes": "lots"}, "must be a number between 1"),
        ("a direction that is not LR or TB",
         {**fx["flow"], "direction": "sideways"}, '"direction" must be'),
        ('"inferred" set to a string',
         {**fx["flow"], "nodes": [{**fx["flow"]["nodes"][0], "inferred": "yes"}]
          + fx["flow"]["nodes"][1:]}, "must be true or false"),
        ("a reason for the type that miscounts the elements",
         {**fx["timeline"],
          "why_this_type": "Six dated events in one order, so a timeline."},
         'says "six ... events"'),
        ("more nodes than can be drawn at any size",
         {**fx["flow"], "max_nodes": 40,
          "nodes": [{"id": f"n{i}", "label": f"Step {i}"} for i in range(41)],
          "edges": []},
         "cannot be drawn at any size"),
        # The choice the drafter made silently, which the key then certified
        # had not been made.
        ("no answer at all about what was assumed",
         {k: v for k, v in fx["entity"].items() if k != "assumptions"},
         '"assumptions" is missing'),
        ("an assumption that is not text",
         {**fx["flow"], "assumptions": [{"a": 1}]},
         '"assumptions" entry 0'),
        ("an edge kind the renderer cannot draw",
         {**fx["entity"], "edges": [{**fx["entity"]["edges"][0],
                                     "kind": "controls"}]
          + fx["entity"]["edges"][1:]}, "use one of direct"),
        ("a structural line asked to carry an arrowhead",
         {**fx["entity"], "edges": [{**e, "directed": True}
                                    if e.get("kind") == "structural" else e
                                    for e in fx["entity"]["edges"]]},
         "never carries one"),
        # The fork nobody can follow. Both answers came off the bundled
        # decision example and it still built: a reader arriving to find out
        # which way their own case goes was handed two identical lines.
        ("a decision branch with no answer on it",
         {**fx["flow"], "edges": [{k: v for k, v in e.items() if k != "label"}
                                  if e["from"] == "size" else e
                                  for e in fx["flow"]["edges"]]},
         "leaves the decision box"),
        # Two hierarchies under one title. Zero roots was refused and two were
        # not, so an unrelated second structure rendered as part of the first.
        ("a tree holding a second hierarchy nothing joins to the first",
         {**fx["tree"],
          "nodes": fx["tree"]["nodes"]
          + [{"id": "reg", "label": "Regional council"},
             {"id": "panel", "label": "Local panel"}],
          "edges": fx["tree"]["edges"] + [{"from": "reg", "to": "panel"}]},
         "separate structures"),
        # The right number on the wrong noun. Eight is the number of entries
        # filled in, so pooling every count on the page certified "eight
        # criteria" over a matrix with three.
        ("a number word pinned to a noun it is not the count of",
         {**fx["matrix"],
          "why_this_type": "Eight criteria compared, so a matrix."},
         'says "eight ... criteria"'),
        ("a count of something this diagram type does not draw",
         {**fx["flow"], "why_this_type": "Six rows of steps, so a flow."},
         "draws no rows"),
        # A cell is drawn at every crossing whether the source filled it or
        # not, so this grid shows nine and the entry count is eight. Reading
        # "cells" off len(nodes) both refused the true sentence and passed the
        # false one.
        ("a cell count that skips the gaps in the grid",
         {**fx["matrix"], "why_this_type": "Eight cells, so a matrix."},
         "draws 9 cells"),
        # The same miscount from the other side. "Options" and "criteria" name
        # the two axes whichever way round the grid is written, so neither of
        # them may be satisfied by the squares or by the entries.
        ("an option count taken off the filled entries",
         {**fx["matrix"],
          "why_this_type": "Eight options compared, so a matrix."},
         'says "eight ... options"'),
        ("a word that reads two ways used as though it read any way",
         {**fx["matrix"], "why_this_type": "Nine items compared, so a matrix."},
         'says "nine ... items"'),
        ("a miscounted option on a transposed matrix",
         {**fx["matrix_t"],
          "why_this_type": "Four options held against two criteria, so a matrix."},
         'says "four ... options"'),
        # Neither number is wrong on its own -- three is one axis and two is the
        # other -- but both cannot be the options.
        ("a caption putting the options and the criteria on one axis",
         {k: v for k, v in fx["matrix_t"].items() if k != "options_axis"}
         | {"why_this_type": "Three options held against three criteria, so a "
                             "matrix."},
         "no reading of this matrix"),
        # Once the spec says which axis carries the options, the number is held
        # against that axis and the other reading is gone.
        ("a declared orientation contradicted by the caption",
         {**fx["matrix"], "options_axis": "cols",
          "why_this_type": "Three options held against three criteria, so a "
                           "matrix.", "rows": fx["matrix"]["rows"][:2],
          "nodes": [n for n in fx["matrix"]["nodes"] if n["row"] != "ctrl"]},
         'says "three ... criteria"'),
        ("an options_axis the renderer cannot read",
         {**fx["matrix"], "options_axis": "columns"},
         '"options_axis" must be "rows" or "cols"'),
        # An everyday word reads every way the grid reads, and no further: five
        # is neither axis and is not what was filled in.
        ("an everyday word stretched past both axes and the entries",
         {**stagewise,
          "why_this_type": "Three options across five stages, so a matrix."},
         'says "five ... stages"'),
        ("an everyday word taking the cell count on a gappy grid",
         {**stagewise,
          "why_this_type": "Twelve stages compared, so a matrix."},
         'says "twelve ... stages"'),
    ]
    # Truncation is a refusal, not a silent edit, so these are checked through
    # a full render rather than through validate() alone.
    long_negatives = [
        ("an edge label too long for the gap it sits in",
         {**fx["flow"], "edges": [{**e, "label":
                                   "once the sanctions screen, the KYC file and "
                                   "the second signature are all complete and "
                                   "evidenced"}
                                  if e["from"] == "size" and e["to"] == "auto"
                                  else e
                                  for e in fx["flow"]["edges"]]},
         "the label on the line size -> auto"),
        ("a node label too long for its box",
         {**fx["flow"], "nodes": [
             {**fx["flow"]["nodes"][0],
              "label": "Confirm the counterparty is not on the sanctions list "
                       "before any funds move, and record the check in the "
                       "register that the auditors read every quarter"}]
          + fx["flow"]["nodes"][1:]},
         "the label on box"),
        ("a note too long for its box",
         {**fx["flow"], "nodes": [
             {**fx["flow"]["nodes"][0],
              "note": "This note describes the four separate registers that "
                      "have to be searched and who signs off on each of them "
                      "and exactly when they do it"}]
          + fx["flow"]["nodes"][1:]},
         "the note on box"),
        ("a date too long for the timeline gutter",
         {**fx["timeline"], "nodes": [
             {**fx["timeline"]["nodes"][0],
              "when": "some time in the first quarter, once the lawyers "
                      "have finished"}] + fx["timeline"]["nodes"][1:]},
         "the date on"),
        ("a title too long for the canvas",
         {**fx["flow"], "title": "How a capital call gets paid " * 40},
         "the title"),
    ]
    for label, bad, fragment in long_negatives:
        try:
            build_svg(bad, today="2026-08-06")
        except SpecError as e:
            if fragment not in str(e):
                problems.append(f'the bad spec "{label}" was refused for the '
                                f"wrong reason: {e}")
            elif "cut off mid-sentence" not in str(e):
                problems.append(f'"{label}" was refused without saying the text '
                                f"would be cut off: {e}")
            else:
                print(f"  refused  {label}")
            continue
        problems.append(f'"{label}" rendered anyway; the text was silently '
                        "truncated, which is the failure this refusal exists "
                        "to prevent")

    for label, bad, fragment in negatives:
        try:
            validate(bad)
        except SpecError as e:
            if fragment not in str(e):
                problems.append(f'the bad spec "{label}" was refused for the wrong '
                                f"reason: {e}")
            else:
                print(f"  refused  {label}")
            # A refusal is read by whoever is drawing, on whatever they are
            # drawing. One of these swerved into ownership charts halfway
            # through and was being read by someone mapping a lab workflow.
            for bleed in _DOMAIN_BLEED:
                if bleed in str(e).lower():
                    problems.append(
                        f'the refusal for "{label}" says {bleed!r}, which tells '
                        "someone drawing a process map or a study timeline that "
                        "they are drawing something else")
            continue
        problems.append(f'the bad spec "{label}" was accepted; it must be refused')

    # The other direction, and it is a failure in its own right. A validator
    # that refuses correct work stops being run, and findings nobody runs
    # protect nobody. Every caption below is one a reader would check against
    # the picture and agree with, and the axis binding that closed the miscount
    # above refused the first five of them.
    positives = [
        ("a transposed matrix whose caption counts correctly",
         {k: v for k, v in fx["matrix_t"].items() if k != "options_axis"}),
        ("the same caption with the criteria named first",
         {k: v for k, v in fx["matrix_t"].items() if k != "options_axis"}
         | {"why_this_type": "Two criteria applied to three options, so a "
                             "matrix."}),
        ("a matrix counting the things it compares as items",
         {**fx["matrix"], "why_this_type": "Three items compared on the same "
                                           "three criteria, so a matrix."}),
        ("a matrix counting the things it compares as parties",
         {**fx["matrix"],
          "why_this_type": "Three parties held against three criteria, so a "
                           "matrix."}),
        ("a transposed matrix that says which axis carries the options",
         fx["matrix_t"]),
        ("an upright matrix that says which axis carries the options",
         {**fx["matrix"], "options_axis": "cols",
          "why_this_type": "Three options held against three criteria, so a "
                           "matrix."}),
        # The words the artifact uses for its own parts stayed exact: nothing
        # above loosened them into the axes.
        ("a matrix counting what the source filled in",
         {**fx["matrix"],
          "why_this_type": "Eight entries against three criteria, so a matrix."}),
        # A caption that counts both axes, one of them in a word that names no
        # role. Holding "stages" to the options axis refused it in both states
        # of the declaration, which is why both are here.
        ("a matrix counting the axis its options are held against", stagewise),
        ("the same matrix once it says which axis carries the options",
         {**stagewise, "options_axis": "rows"}),
    ]
    for label, good in positives:
        try:
            build_svg(good, today="2026-08-06")
            print(f"  accepted {label}")
        except SpecError as e:
            problems.append(f'the good spec "{label}" was refused: {e}')

    # Every spec printed in this skill's own documentation must still render,
    # and the count per file is pinned: renaming a fence to ```jsonc used to
    # drop the coverage to zero with no output and no failure.
    expected = {"SKILL.md": 1, "spec-format.md": 1, "worked-example.md": 1,
                "choosing-the-type.md": 1}
    docs = [SKILL_ROOT / "SKILL.md",
            SKILL_ROOT / "references" / "spec-format.md",
            SKILL_ROOT / "references" / "worked-example.md",
            SKILL_ROOT / "references" / "choosing-the-type.md"]
    checked = 0
    for doc in docs:
        if not doc.exists():
            problems.append(f"bundled file missing: {doc}")
            continue
        here = 0
        for i, block in enumerate(re.findall(r"```json\n(.*?)```",
                                             doc.read_text(encoding="utf-8"),
                                             re.S)):
            try:
                obj = json.loads(block)
            except json.JSONDecodeError as e:
                problems.append(f"{doc.name} block {i} is not valid JSON: {e}")
                continue
            if not isinstance(obj, dict) or "nodes" not in obj:
                continue
            here += 1
            checked += 1
            try:
                build_svg(obj, today="2026-08-06")
            except SpecError as e:
                problems.append(f"the example in {doc.name} no longer renders: {e}")
        want = expected.get(doc.name, 0)
        if here != want:
            problems.append(
                f"{doc.name} contributes {here} renderable spec(s) but {want} "
                "are expected; a ```json fence was renamed, removed or added "
                "and the documentation is no longer covered by --verify")
    print(f"  rendered {checked} spec(s) quoted in the skill's own documentation")

    crowded = {**fx["flow"],
               "nodes": fx["flow"]["nodes"]
               + [{"id": f"x{i}", "label": f"Extra {i}"} for i in range(9)]}
    try:
        svg_text, _b, _m = build_svg(crowded, allow_crowded=True,
                                     today="2026-08-06")
        if "UNREADABLE" not in svg_text:
            problems.append("--allow-crowded did not stamp the unreadability "
                            "warning on the face of the diagram")
        else:
            print("  stamped  the unreadability warning under --allow-crowded")
    except SpecError as e:
        problems.append(f"--allow-crowded still refused to render: {e}")

    # --allow-crowded is not a way past the hard ceiling
    huge = {**fx["flow"], "max_nodes": 40, "edges": [],
            "nodes": [{"id": f"n{i}", "label": f"Step {i}"} for i in range(400)]}
    try:
        build_svg(huge, allow_crowded=True, today="2026-08-06")
        problems.append("--allow-crowded drew 400 nodes; at that size the SVG "
                        "is a blank strip and the unreadability stamp is "
                        "sub-pixel")
    except SpecError as e:
        if "cannot be drawn at any size" not in str(e):
            problems.append(f"the hard ceiling fired for the wrong reason: {e}")
        else:
            print("  refused  400 nodes even under --allow-crowded")

    _check_geometry_audit(problems)
    _check_json_hints(problems, out_root)
    _check_broken_durable_spec(problems, out_root)
    _check_cairosvg_advice(problems, out_root)
    _check_key_wording(problems)
    _check_key_glyphs(problems)
    _check_doc_counts(SKILL_ROOT / "SKILL.md",
                      len(negatives) + len(long_negatives), len(positives),
                      problems)

    if problems:
        for p in problems:
            print("FAIL: " + p, file=sys.stderr)
        print(f"verify failed: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(f"verify passed. {len(fx)} fixtures rendered and checked back "
          f"against the installed fonts, {len(negatives) + len(long_negatives)} "
          f"bad specs refused, {len(positives)} good ones drawn. Artifacts in "
          f"{out_root}")
    return 0


def shape_note(spec, meta):
    """The canvas the layout actually produced, and the lever that changes it.

    "direction" is the one field whose effect is invisible until the picture
    exists: the same seven-step flow is a 2279x527 strip as "LR" and a 680x1372
    column as "TB", and neither is neutral on a 16:9 slide. Printing the size
    and naming the flip turns a field people copied by cargo cult into a choice
    they can make after looking. Only flow and tree read "direction", so only
    those two are offered the flip."""
    w, h = meta["size"]
    note = f"{w:.0f} x {h:.0f} px"
    other = {"LR": "TB", "TB": "LR"}[
        spec.get("direction") or ("TB" if spec["type"] == "tree" else "LR")]
    swap = (f' Set "direction": "{other}" and re-render to turn it the other '
            "way." if spec["type"] in ("flow", "tree") else "")
    if w > 2.2 * h:
        return note + (" -- a wide strip. It suits a banner across a slide, and "
                       "is too wide for a page." + swap)
    if h > 1.4 * w:
        return note + (" -- a tall column. It suits a page or a handout, and is "
                       "taller than a slide." + swap)
    return note + " -- close to the proportions of a slide."


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Render a diagram spec into a self-contained SVG, a wrapper "
                    "HTML file and the editable source.")
    ap.add_argument("--spec", help="path to the JSON spec")
    ap.add_argument("--out", default="./diagram",
                    help="output path without an extension; three files are "
                         "written next to it (default: ./diagram)")
    ap.add_argument("--allow-crowded", action="store_true",
                    help="render past the readable node limit and stamp a visible "
                         "unreadability warning on the diagram")
    ap.add_argument("--png", action="store_true",
                    help="also write name.png, so the diagram can be looked at "
                         "in a session with no browser")
    ap.add_argument("--example", action="store_true",
                    help="print a complete worked spec to standard output")
    ap.add_argument("--verify", action="store_true",
                    help="render a fixture of every diagram type, parse the SVG "
                         "back and assert it is correct; refuse a set of bad specs")
    ap.add_argument("--verify-out", default=None,
                    help="directory for --verify artifacts (default: a temp dir)")
    args = ap.parse_args(argv)

    if args.example:
        print(json.dumps(EXAMPLE, indent=2, ensure_ascii=False))
        return 0
    if args.verify:
        return verify(args.verify_out)
    if not args.spec:
        print("nothing to do: pass --spec SPEC.json, or --example, or --verify",
              file=sys.stderr)
        return 2
    spec = load_spec(args.spec)
    (p_svg, p_html, p_spec, _svg, _html, _boxes, meta,
     p_png) = render_to_files(spec, args.out, args.allow_crowded,
                              spec_path=args.spec, png=args.png)
    n_inf = len([n for n in spec["nodes"] if n.get("inferred")]) + \
        len([e for e in (spec.get("edges") or []) if e.get("inferred")])
    asm = [s for s in (spec.get("assumptions") or []) if str(s).strip()]
    print(f"Diagram:  {p_svg}")
    print(f"Viewer:   {p_html}")
    print(f"Source:   {p_spec}   (edit this and re-run to change the diagram)")
    if p_png is not None:
        print(f"Picture:  {p_png}   (open this and look at it)")
    print(f"Type:     {spec['type']} -- {spec['why_this_type']}")
    print(f"Shape:    {shape_note(spec, meta)}")
    print(f"Drawn:    {tally_text(spec)}")
    print(f"Assumed:  {plural(len(asm), 'reading')} chosen where the source "
          "allowed more than one")
    for s in asm:
        print(f"          - {s}")
    if n_inf:
        print("Take every element tagged INFERRED back to the user before this "
              "diagram is sent to anybody.")
    if asm:
        print("Take every assumption above back too. The picture shows only "
              "the reading that was chosen.")
    return 0


if __name__ == "__main__":
    sys.setrecursionlimit(3000)
    try:
        sys.exit(main())
    except SpecError as exc:
        print(f"cannot draw this: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        sys.exit(130)
    except RecursionError:
        # A deeply nested JSON document, or a pathological graph.
        print("cannot draw this: the spec is nested far deeper than any "
              "diagram needs. Flatten it to a list of nodes and a list of "
              "edges.", file=sys.stderr)
        sys.exit(1)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError,
            ZeroDivisionError, OverflowError) as exc:
        # Anything reaching here is a spec the validator did not anticipate.
        # A raw traceback tells the model nothing it can act on; one line does.
        print(f"cannot draw this: the spec is malformed "
              f"({type(exc).__name__}: {exc}). Compare it against "
              f"`--example` and against references/spec-format.md.",
              file=sys.stderr)
        sys.exit(1)
