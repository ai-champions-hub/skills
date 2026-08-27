#!/usr/bin/env python3
"""Build one self-contained HTML calculator from a JSON spec.

The output is a single file. No network requests, no CDN, no fonts to
download, no localStorage or sessionStorage, no cookies, no eval(). It opens
by double-clicking and it works with the machine offline.

  python3 scripts/build_tool.py --spec spec.json --out ./tool.html
  python3 scripts/build_tool.py --verify
  python3 scripts/build_tool.py --example > spec.json

Every failure exits non-zero with one line on stderr.
"""

import argparse
import colorsys
import datetime as _dt
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import (Decimal as _Decimal, ROUND_HALF_UP as _ROUND_HALF_UP,
                     localcontext as _localcontext,
                     InvalidOperation as _InvalidOperation)
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
# The skill directory may be read-only, and it is never ours to write into.
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from expr import (ExprError, parse_expr, py_eval, to_js, pretty_tokens,  # noqa: E402
                  names_used, power_exponents, rounds_to_whole,
                  ALLOWED_FUNCS, JS_HELPERS, RESERVED)

ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")

FORMATS = {
    # name: (default_decimals, prefix, suffix, scale)
    "currency":     (2, "@CUR@", "", 1.0),
    "number":       (2, "", "", 1.0),
    "integer":      (0, "", "", 1.0),
    "percent":      (2, "", "%", 1.0),
    "percent_of_1": (1, "", "%", 100.0),
    "multiple":     (2, "", "×", 1.0),
    "months":       (0, "", " months", 1.0),
    "years":        (1, "", " years", 1.0),
}

INPUT_TYPES = ("number", "slider", "select", "toggle")


class SpecError(Exception):
    pass


# --------------------------------------------------------------------------
# spec loading and validation
# --------------------------------------------------------------------------

def _req(obj, key, where, kind=None):
    if key not in obj or obj[key] is None:
        raise SpecError("%s: missing required field '%s'" % (where, key))
    val = obj[key]
    if kind and not isinstance(val, kind):
        raise SpecError("%s: field '%s' must be %s" % (where, key, _kindname(kind)))
    if isinstance(val, str) and not val.strip():
        raise SpecError("%s: field '%s' is empty" % (where, key))
    return val


def _kindname(kind):
    names = {str: "text", list: "a list", dict: "an object",
             (int, float): "a number", bool: "true or false"}
    return names.get(kind, str(kind))


def _num(obj, key, where, default=None):
    if key not in obj or obj[key] is None:
        return default
    v = obj[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SpecError("%s: '%s' must be a number, got %r" % (where, key, v))
    if not math.isfinite(float(v)):
        raise SpecError("%s: '%s' must be a finite number" % (where, key))
    return float(v)


def load_spec(path):
    p = Path(path)
    if not p.is_file():
        raise SpecError("spec file not found: %s" % p)
    try:
        raw = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise SpecError("spec file %s is not UTF-8 text (a UTF-16 or 'Unicode' save "
                        "from Notepad does this). Re-save it as UTF-8 JSON." % p)
    except OSError as exc:
        raise SpecError("cannot read spec file %s (%s)" % (p, exc))
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SpecError("spec is not valid JSON: line %d column %d: %s"
                        % (exc.lineno, exc.colno, exc.msg))
    if not isinstance(spec, dict):
        raise SpecError("spec must be a JSON object at the top level")
    return spec


# Closed key sets. A misspelled key used to be dropped in silence, which shipped a
# tool with the wrong format, the wrong unit, or the user's limitations missing.
_KEYS_TOP = {"title", "subtitle", "eyebrow", "formula_source", "currency_symbol",
             "accent", "built_on", "inputs", "intermediates", "outputs",
             "limitations", "tests"}
_KEYS_INPUT = {"id", "label", "type", "unit", "help", "min", "max", "step",
               "default", "decimals", "options", "true_value", "false_value"}
_KEYS_INTER = {"id", "label", "formula", "plain", "part_period"}
_KEYS_OUTPUT = {"id", "label", "formula", "plain", "format", "decimals", "primary",
                "note", "prefix", "suffix", "part_period"}
_KEYS_TEST = {"name", "inputs", "expect", "tolerance", "invariant"}
_KEYS_OPTION = {"label", "value"}


def _strict(obj, allowed, where):
    """Refuse unknown keys, and suggest the field the author probably meant."""
    if not isinstance(obj, dict):
        raise SpecError("%s: must be an object" % where)
    extra = sorted(set(obj) - allowed)
    if not extra:
        return
    import difflib
    bits = []
    for k in extra:
        near = difflib.get_close_matches(str(k), sorted(allowed), 1, 0.6)
        bits.append("'%s'%s" % (k, (" (did you mean '%s'?)" % near[0]) if near else ""))
    raise SpecError("%s: unknown field(s): %s. Nothing outside the documented field "
                    "list is used, so a misspelled key would be dropped in silence. "
                    "Allowed here: %s" % (where, "; ".join(bits), ", ".join(sorted(allowed))))


def _label_key(label):
    return " ".join(str(label).lower().split())


def _claim_label(label, where, labels_seen):
    """Every label is printed inside the displayed formula, so two inputs called
    'Rate' render as 'Rate - Rate' and the calculation becomes unauditable."""
    key = _label_key(label)
    if key in labels_seen:
        raise SpecError(
            "%s: the label %r is already used by %s. Every label is printed inside "
            "the formula shown on screen, so duplicates make the calculation "
            "unreadable ('Rate - Rate'). Ask the user what they call each one."
            % (where, label, labels_seen[key]))
    labels_seen[key] = where
    return label


# --------------------------------------------------------------------------
# prose: the words the page prints about its own arithmetic
#
# Two things have to hold, and neither is a matter of style.
#
# 1. A number written into a sentence is a claim about a calculation the reader
#    can change underneath it. "once the 8 percent preferred return and the
#    80/20 split are applied" sits above sliders running 0-12% and 0-25%: move
#    one, press Print, and the PDF misstates its own terms. So a numeral that
#    equals a live control's value is refused, and `{input_id}` substitutes the
#    value that control actually holds, updated on every keystroke.
# 2. Nothing else in the file is checkable by machine, so the builder writes the
#    sentences it CAN derive from the arithmetic itself - see the compounding
#    convention below.
# --------------------------------------------------------------------------

_BRACE_RE = re.compile(r"\{([^{}]*)\}")
_NUMERAL_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Dates and years are prose, not claims about a control. Written dates count too: the
# first version matched only the ISO form and a bare year, so "confirmed on 8 August
# 2026" was read as the numeral 8 and refused whenever some control happened to hold 8 --
# while the ISO date beside it passed. A date-checker that only knows one date format
# refuses the format people actually write.
_MONTHS = ("Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
           "Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?")
_DATE_FORMS = (
    r"\d{4}-\d{2}-\d{2}"                                        # 2026-08-09
    r"|\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b"                        # 9/8/2026
    r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:%s)\b,?(?:\s+\d{4})?"      # 8 August 2026
    r"|\b(?:%s)\s+\d{1,2}(?:st|nd|rd|th)?\b,?(?:\s+\d{4})?"      # August 8, 2026
    r"|\bQ[1-4]\s+\d{4}\b" % (_MONTHS, _MONTHS))                 # Q3 2026
# A bare four-digit year is date-shaped, so it is not read as a figure the reader
# can dial. It is not a DATE, though, and letting it stand as one exempted the whole
# sentence it sat in: "It excludes the 2000 dollar software bill and assumes the 46
# weeks you work now" shipped over a slider set to 46, because a 2000-hour year, a
# 2050 target or 1950 units reads as a year to a regex. The exemption needs a real
# date; the numeral scan below still ignores both.
_DATEISH_RE = re.compile(_DATE_FORMS + r"|\b(?:19|20)\d{2}\b", re.I)
_DATED_RE = re.compile(_DATE_FORMS, re.I)
# A statement is dated when it carries a date. SKILL.md already requires this of any
# figure that was true on a particular day, so it is the standard the skill states, not a
# new one.
_SENTENCE_SPLIT = re.compile(r"(?<=[.;:])\s+")

# The footer is the only record the finished file carries of where its arithmetic
# came from, and the file outlives the conversation that made it. A formula_source
# reading "the account director" - a role, and nothing said about when - used
# to build cleanly, so a tool still in use in three years said nothing about when its
# formula was agreed. SKILL.md has always listed this among the refusals; the code did
# not have it. What is checked is shape, not truth: a who and a when. A role counts as
# a who, and every date form people actually write counts as a when, because a checker
# that knows one format refuses the format people use.
_WORD_RE = re.compile(r"[^\W\d_]{2,}", re.UNICODE)
_PROV_FILLER = frozenset("""
a an and as at back before built by confirmed dated during for from in is it its
line of on or read stated that the then this to tool was were with
""".split())
_MONTH_WORD_RE = re.compile(r"(?:%s)\Z" % _MONTHS, re.I)


def _provenance_who(text):
    """The words in a formula_source that could be naming somebody."""
    return [w for w in _WORD_RE.findall(text)
            if w.lower() not in _PROV_FILLER and not _MONTH_WORD_RE.match(w)]


def _check_provenance(source):
    """'formula_source' has to record who stated the calculation and when."""
    text = " ".join(source.split())
    shown = text if len(text) <= 90 else text[:87] + "..."
    today = _dt.date.today().isoformat()
    if not _DATEISH_RE.search(text):
        raise SpecError(
            "spec: 'formula_source' has to record who stated the calculation and "
            "when, and %r says nothing about when. It is printed in the footer and "
            "is the only record the finished file carries of where its arithmetic "
            "came from, for a reader who was not in the room. Write the date in: "
            "\"Stated by the account director on %s and confirmed line by line\" is "
            "the shape. A role is fine in place of a name, and a bare year counts as "
            "a date; \"in our last call\" does not." % (shown, today))
    if not _provenance_who(text):
        raise SpecError(
            "spec: 'formula_source' has to name who stated the calculation, and %r "
            "gives a date and nothing else. Name the person or the role you got the "
            "arithmetic from: \"Stated by the lab manager on %s and read back line by "
            "line\". If you proposed the formula yourself, say so and name who "
            "confirmed it: \"Proposed by the assistant on %s from the published rate "
            "card, confirmed by the account director in the same session\"."
            % (shown, today, today))


def _prose_numbers(text):
    """Every number a reader would read out of this sentence, minus dates and
    anything inside a {placeholder}."""
    stripped = _DATEISH_RE.sub(" ", _BRACE_RE.sub(" ", text))
    out = []
    for tok in _NUMERAL_RE.findall(stripped):
        try:
            out.append((tok, float(tok.replace(",", ""))))
        except ValueError:
            continue
    return out


def _check_placeholders(text, live, where):
    """A {placeholder} must name something the page computes."""
    for mo in _BRACE_RE.finditer(text):
        key = mo.group(1).strip()
        if key not in live:
            raise SpecError(
                "%s: '{%s}' is no input, step or output of this tool, so it would "
                "print as literal text. Available: %s"
                % (where, mo.group(1), ", ".join(sorted(live))))


def _audit_prose(text, where, live, dialable, literals, header=False):
    """Refuse a sentence whose numbers can go stale under the reader's hands.

    `dialable` maps a value the user can change to the control that holds it.
    `literals` are numbers that genuinely appear in the arithmetic, so prose is
    free to name them - "divided by 12", "rounded up to a whole person".
    """
    if not text:
        return
    _check_placeholders(text, live, where)
    if header:
        for tok, _val in _prose_numbers(text):
            raise SpecError(
                "%s: this line prints above the result and goes into the PDF, so "
                "the number %s in it is a claim about a calculation the reader can "
                "change underneath it. Write {id} to substitute the live value "
                "(available: %s), or say it in words with no figure."
                % (where, tok, ", ".join(sorted(live))))
        return
    # Sentence by sentence, because the exemption is a property of the sentence. A
    # figure taken from an executed document is not a claim about a control and must
    # not be turned into one: substituting {pref_rate} into "the agreement fixes the
    # preferred return at 8 percent" makes the sentence say 10 the moment anyone moves
    # the slider, which is a distribution document misstating an LPA -- the exact
    # failure this audit exists to prevent, produced by the audit's own advice.
    # What separates the two is a date. A dated sentence states what was true on a day
    # and stays true; an undated one silently claims to describe the current state of
    # the arithmetic. SKILL.md already requires the date on any figure that was true on
    # a particular date, so this enforces the skill's own rule rather than adding one.
    for sentence in _SENTENCE_SPLIT.split(text):
        if _DATED_RE.search(sentence):
            continue
        for tok, val in _prose_numbers(sentence):
            for known, holder in dialable.items():
                if abs(val - known) <= 1e-9 * max(1.0, abs(known)) and val not in literals:
                    raise SpecError(
                        "%s: this line says %s, which is the value the control '%s' "
                        "happens to hold right now, not a fixed part of the arithmetic. "
                        "Anyone who moves that control gets a file whose words and "
                        "figures disagree, and the printed copy carries the disagreement "
                        "with it. Three ways out: write {%s} to substitute the live "
                        "value; describe it without the figure; or, if the figure comes "
                        "from a document and is not what the control currently holds, "
                        "date the sentence -- \"%s is the rate in the partnership "
                        "agreement as of 2026-08-09\" is a statement about the agreement "
                        "and is left alone."
                        % (where, tok, holder[1], holder[0], tok))


def _formula_literals(order):
    """Every number written into the arithmetic itself."""
    import ast as _ast
    lits = set()
    for _k, _i, _l, node, _t, _p, _r in order:
        for n in _ast.walk(node):
            if isinstance(n, _ast.Constant) and not isinstance(n.value, bool) \
                    and isinstance(n.value, (int, float)):
                lits.add(float(n.value))
    return lits


def _input_is_dialable(inp):
    """Can the reader turn this control to a DIFFERENT number?

    A toggle's two values and a one-option dropdown are fixed by the spec, so
    naming them in prose stays true. A slider, a number box and a real dropdown
    do not.
    """
    if inp["type"] == "toggle":
        return False
    if inp["type"] == "select":
        return len({o["value"] for o in inp["options"]}) > 1
    return True


def _input_can_be_fractional(inp):
    """Can this control produce a value that is not a whole number?"""
    if inp["type"] == "toggle":
        vals = [inp["true_value"], inp["false_value"]]
    elif inp["type"] == "select":
        vals = [o["value"] for o in inp["options"]]
    else:
        if int(inp.get("decimals") or 0) > 0:
            return True
        vals = [inp.get("min"), inp.get("max"), inp.get("step"), inp["default_value"]]
    for v in vals:
        if v is None:
            continue
        f = float(v)
        if f != int(f):
            return True
    return False


_PART_PERIOD_TEXT = {
    "fractional":
        "How part periods are treated in %s: the period is used as a fractional "
        "exponent, so a part period earns the same rate per unit of time as a whole "
        "one and the figure grows smoothly. That is not annual compounding with "
        "simple interest across the stub period, which is what many agreements "
        "specify. Whenever the period is not a whole number the two differ.",
    "whole":
        "How part periods are treated in %s: the period is rounded before it is "
        "compounded, so a part period earns nothing on its own and the figure steps "
        "up only as a period completes.",
    # The same declaration, where the formula also does something with the
    # remainder - a stub accrual. Saying "earns nothing" there would be a lie.
    "whole_remainder":
        "How part periods are treated in %s: the period is rounded before it is "
        "compounded, so a part period does not compound. The formula handles what "
        "is left over separately, on the line above.",
}


def _count_name(node, nm):
    import ast as _ast
    return sum(1 for n in _ast.walk(node)
               if isinstance(n, _ast.Name) and n.id == nm)


def _expr_makes_fractions(node):
    """Can this expression produce a fraction out of whole numbers alone?

    `months_out / 12` over a slider that steps in whole months is a fractional
    exponent even though every name in it is whole, and so is `months_out *
    0.0833333` and `sqrt(months_out)`. Checking only the names let a whole
    quantity be laundered into smooth compounding with no convention stated.
    Floor division and `%` stay whole, so they are not listed.
    """
    import ast as _ast
    for n in _ast.walk(node):
        if isinstance(n, _ast.BinOp) and isinstance(n.op, _ast.Div):
            return True
        if isinstance(n, _ast.Constant) and not isinstance(n.value, bool) \
                and isinstance(n.value, (int, float)) and float(n.value) != int(n.value):
            return True
        if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Name) \
                and n.func.id in ("sqrt", "log", "log10", "exp"):
            return True
    return False


def _audit_part_periods(order, model_inputs):
    """A power whose exponent can be a fraction is a compounding convention.

    `(1 + r) ** t` with a t that steps in quarters is not annual compounding: it
    compounds smoothly at an annual rate, and on a large balance the two are
    different money. The builder cannot tell which one the agreement says, so it
    makes the author declare it and then writes the true sentence onto the page
    itself, where it cannot drift away from the arithmetic.
    """
    fractional = {i["id"] for i in model_inputs if _input_can_be_fractional(i)}
    labels = {i["id"]: i["label"] for i in model_inputs}
    conventions = {}
    for kind, iid, label, node, text, _plain, raw in order:
        labels[iid] = label
        where = "%s ('%s')" % ("outputs" if kind == "output" else "intermediates", iid)
        declared = (raw or {}).get("part_period")
        if declared is not None and declared not in ("fractional", "whole"):
            raise SpecError("%s: 'part_period' must be \"fractional\" or \"whole\", "
                            "not %r" % (where, declared))
        kinds, culprits = set(), set()
        exponents = power_exponents(node)
        for exponent in exponents:
            free = names_used(exponent)
            used = free & fractional
            # A constant exponent is fixed by the spec and raises no question; one
            # that reads a control does, either because the control itself can hold
            # a fraction or because the arithmetic around it makes one.
            if used or (free and _expr_makes_fractions(exponent)):
                culprits |= (used or free)
                kinds.add("whole" if rounds_to_whole(exponent) else "fractional")
        # Does the formula also do something with the period outside the exponent?
        remainder = any(_count_name(node, c) > sum(_count_name(e, c) for e in exponents)
                        for c in culprits)
        # A derived step carries a part period forward unless it is rounded. This
        # used to fire only when a name already known to be fractional appeared in
        # the step, so `months_out / 12` over a whole-stepped slider laundered a
        # whole quantity into a fractional exponent and the page shipped undeclared
        # smooth compounding. Fail safe: anything not explicitly rounded can hold a
        # fraction.
        if not rounds_to_whole(node):
            fractional.add(iid)
        if not kinds:
            if declared is not None:
                raise SpecError(
                    "%s: 'part_period' is set, but nothing in this formula is raised "
                    "to a power that can be a fraction, so there is no convention for "
                    "it to describe. Remove it." % where)
            continue
        if len(kinds) > 1:
            raise SpecError(
                "%s: this formula compounds a part period two different ways at once, "
                "one rounded and one not. Split it into separate 'intermediates' so "
                "each one can say what it does." % where)
        actual = kinds.pop()
        named = ", ".join("'%s'" % labels.get(c, c) for c in sorted(culprits))
        if declared is None:
            raise SpecError(
                "%s: this formula raises something to the power of %s, which can "
                "come out as a value that is not a whole number, and a "
                "fractional exponent is not annual compounding - it compounds "
                "smoothly at the annual rate, which on a large balance is different "
                "money. Say which one this tool does by adding to this step either "
                "\"part_period\": \"fractional\" (the arithmetic as written), or "
                "\"part_period\": \"whole\" together with a floor() around the "
                "exponent so a part period earns nothing. If the agreement compounds "
                "in whole periods and accrues simple interest across the stub, write "
                "that instead: (1 + r) ** floor(t) * (1 + r * (t - floor(t))). "
                "Whichever you pick, the page states it beside the formula."
                % (where, named))
        if declared != actual:
            if declared == "whole":
                raise SpecError(
                    "%s: this step says \"part_period\": \"whole\", but the exponent "
                    "is not rounded, so a part period does compound. Either wrap the "
                    "exponent in floor(), or declare \"fractional\"." % where)
            raise SpecError(
                "%s: this step says \"part_period\": \"fractional\", but the exponent "
                "is rounded, so a part period earns nothing. Either take the floor() "
                "off, or declare \"whole\"." % where)
        key = "whole_remainder" if (actual == "whole" and remainder) else actual
        conventions[iid] = _PART_PERIOD_TEXT[key] % label
    return conventions


def validate(spec):
    """Validate and compile the spec. Returns a build model or raises."""
    _strict(spec, _KEYS_TOP, "spec")
    title = _req(spec, "title", "spec", str)
    formula_source = _req(spec, "formula_source", "spec", str)
    _check_provenance(formula_source)
    currency = spec.get("currency_symbol", "$")
    if not isinstance(currency, str) or len(currency) > 4:
        raise SpecError("spec: 'currency_symbol' must be a short string")

    inputs = _req(spec, "inputs", "spec", list)
    if not inputs:
        raise SpecError("spec: 'inputs' must contain at least one input")
    outputs = _req(spec, "outputs", "spec", list)
    if not outputs:
        raise SpecError("spec: 'outputs' must contain at least one output")
    limitations = _req(spec, "limitations", "spec", list)
    if not limitations or not all(isinstance(x, str) and x.strip() for x in limitations):
        raise SpecError("spec: 'limitations' must list at least one thing this tool "
                        "does not account for, written in plain language")
    tests = _req(spec, "tests", "spec", list)
    if not tests:
        raise SpecError("spec: 'tests' must contain at least one worked test case "
                        "with known inputs and a known expected result")

    seen = {}
    labels_seen = {}
    model_inputs = []
    for i, raw in enumerate(inputs):
        model_inputs.append(_validate_input(raw, i, seen, currency, labels_seen))

    names = dict(seen)
    order = []          # [(kind, id, label, ast, source_text)]

    for i, raw in enumerate(spec.get("intermediates") or []):
        where = "intermediates[%d]" % i
        _strict(raw, _KEYS_INTER, where)
        iid = _check_id(_req(raw, "id", where, str), where, names)
        text = _req(raw, "formula", where, str)
        node = parse_expr(text, set(names), "%s ('%s')" % (where, iid))
        label = _claim_label(raw.get("label") or iid, where, labels_seen)
        names[iid] = label
        order.append(("intermediate", iid, label, node, text, raw.get("plain"), raw))

    model_outputs = []
    for i, raw in enumerate(outputs):
        where = "outputs[%d]" % i
        _strict(raw, _KEYS_OUTPUT, where)
        oid = _check_id(_req(raw, "id", where, str), where, names)
        label = _claim_label(_req(raw, "label", where, str), where, labels_seen)
        text = _req(raw, "formula", where, str)
        plain = _req(raw, "plain", where, str)
        fmt = raw.get("format", "number")
        if fmt not in FORMATS:
            raise SpecError("%s: unknown format '%s' (allowed: %s)"
                            % (where, fmt, ", ".join(sorted(FORMATS))))
        node = parse_expr(text, set(names), "%s ('%s')" % (where, oid))
        dec, pre, suf, scale = FORMATS[fmt]
        dec = raw.get("decimals", dec)
        if isinstance(dec, bool) or not isinstance(dec, int) or not (0 <= dec <= 8):
            raise SpecError("%s: 'decimals' must be a whole number from 0 to 8" % where)
        names[oid] = label
        order.append(("output", oid, label, node, text, plain, raw))
        model_outputs.append({
            "id": oid, "label": label, "plain": plain, "note": raw.get("note", ""),
            "format": fmt, "decimals": dec,
            "prefix": raw.get("prefix", pre.replace("@CUR@", currency)),
            "suffix": raw.get("suffix", suf),
            "scale": scale,
            "primary": bool(raw.get("primary", False)),
            "formula_text": text,
        })

    if not any(o["primary"] for o in model_outputs):
        model_outputs[0]["primary"] = True

    # ---- the words the page prints about itself
    live = set(names)
    literals = _formula_literals(order)
    dialable = {}
    for inp in model_inputs:
        if _input_is_dialable(inp):
            dialable.setdefault(float(inp["default_value"]), (inp["id"], inp["label"]))
    _audit_prose(title, "spec: 'title'", live, dialable, literals)
    _audit_prose(spec.get("subtitle") or "", "spec: 'subtitle'", live, dialable,
                 literals, header=True)
    _audit_prose(spec.get("eyebrow") or "", "spec: 'eyebrow'", live, dialable,
                 literals, header=True)
    for i, lim in enumerate(limitations):
        _audit_prose(lim, "limitations[%d]" % i, live, dialable, literals)
    for i, inp in enumerate(model_inputs):
        _audit_prose(inp.get("help") or "", "inputs[%d] ('%s') 'help'" % (i, inp["id"]),
                     live, dialable, literals)
    for kind, iid, _label, _node, _text, plain, raw in order:
        tag = "outputs" if kind == "output" else "intermediates"
        _audit_prose(plain or "", "%s ('%s') 'plain'" % (tag, iid),
                     live, dialable, literals)
        _audit_prose((raw or {}).get("note") or "", "%s ('%s') 'note'" % (tag, iid),
                     live, dialable, literals)

    # ---- compounding conventions, stated by the builder from the arithmetic
    conventions = _audit_part_periods(order, model_inputs)
    limitations = list(limitations) + [conventions[step[1]] for step in order
                                       if step[1] in conventions]

    # smoke test: everything must evaluate at the declared defaults
    defaults = {inp["id"]: inp["default_value"] for inp in model_inputs}
    try:
        env = compute(order, defaults)
    except ExprError as exc:
        raise SpecError("the tool does not compute at its own default inputs: %s" % exc)

    model_tests = _validate_tests(tests, model_inputs, model_outputs, order, defaults)

    return {
        "title": title,
        "subtitle": spec.get("subtitle", ""),
        "eyebrow": spec.get("eyebrow", "Interactive tool"),
        "formula_source": formula_source,
        "currency": currency,
        "accent": _accent(spec.get("accent")),
        "inputs": model_inputs,
        "outputs": model_outputs,
        "order": order,
        "limitations": limitations,
        "conventions": conventions,
        "tests": model_tests,
        "names": names,
        "defaults": defaults,
        "default_env": env,
        "built": spec.get("built_on") or _dt.date.today().isoformat(),
    }


# The worst surface the accent has to read against in each mode. In light mode the
# formula panel (--bg #f4f2ec) is darker than the card, in dark mode the card
# (--panel #1b1e23) is lighter than the page. Fit against the harder one.
LIGHT_PANEL = "#f4f2ec"
DARK_PANEL = "#1b1e23"
ACCENT_MIN_CONTRAST = 4.5   # WCAG AA for the 13px formula variables, the smallest
                            # text the accent is ever used on


def _relum(hexs):
    """WCAG relative luminance."""
    c = [int(hexs[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _contrast(hex_a, hex_b):
    a, b = sorted((_relum(hex_a), _relum(hex_b)), reverse=True)
    return (a + .05) / (b + .05)


def _fit(h, s, bg_hex, target, darken):
    """Walk HLS lightness and keep the first candidate that MEASURES at `target`
    contrast against the real background. Clamping lightness alone is not enough:
    HLS lightness 0.36 is a wholly different luminance for yellow than for blue,
    which is how a warm accent ends up at 2.8:1 on the panel it is printed on.
    """
    lo, hi = (0.02, 0.60) if darken else (0.42, 0.97)
    steps = 60
    best = None
    for i in range(steps):
        frac = i / float(steps - 1)
        lum = hi - (hi - lo) * frac if darken else lo + (hi - lo) * frac
        cand = _hex(h, lum, s)
        if _contrast(cand, bg_hex) >= target:
            return cand
        best = cand
    return best or _hex(h, 0.24 if darken else 0.80, s)


def _accent(value):
    """Return (light-mode accent, dark-mode accent).

    A single hex from the spec is re-lit for each mode until it MEASURES at least
    4.5:1 against the panel it will sit on. Using one colour for both modes, or
    guessing at a lightness, is how these files end up illegible.
    """
    if value is None:
        return ("#0d6357", "#6ed3c0")
    if not isinstance(value, str) or not re.match(r"^#[0-9a-fA-F]{6}$", value):
        raise SpecError("spec: 'accent' must be a hex colour like #0d6e5e")
    r, g, b = (int(value[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    h, _lum, s = colorsys.rgb_to_hls(r, g, b)
    s = 0.0 if s < 0.08 else min(max(s, 0.25), 0.72)
    light = _fit(h, s, LIGHT_PANEL, ACCENT_MIN_CONTRAST, True)
    dark = _fit(h, min(s, 0.60), DARK_PANEL, ACCENT_MIN_CONTRAST, False)
    return (light, dark)


def _hex(h, lum, s):
    r, g, b = colorsys.hls_to_rgb(h, max(0.0, min(1.0, lum)), s)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def _check_id(iid, where, taken):
    if not ID_RE.match(iid):
        raise SpecError("%s: id '%s' must be lowercase letters, digits and "
                        "underscores, starting with a letter" % (where, iid))
    if iid in RESERVED or iid in ALLOWED_FUNCS:
        raise SpecError("%s: id '%s' is a reserved word, pick another name" % (where, iid))
    if iid in taken:
        raise SpecError("%s: id '%s' is used more than once" % (where, iid))
    return iid


def _validate_input(raw, i, seen, currency, labels_seen):
    where = "inputs[%d]" % i
    _strict(raw, _KEYS_INPUT, where)
    iid = _check_id(_req(raw, "id", where, str), where, seen)
    label = _claim_label(_req(raw, "label", where, str), where, labels_seen)
    itype = raw.get("type", "number")
    if itype not in INPUT_TYPES:
        raise SpecError("%s: type '%s' is not one of %s"
                        % (where, itype, ", ".join(INPUT_TYPES)))
    out = {"id": iid, "label": label, "type": itype,
           "unit": raw.get("unit", ""), "help": raw.get("help", "")}
    if raw.get("unit") == "currency":
        out["unit"] = currency

    if itype in ("number", "slider"):
        lo = _check_magnitude(_num(raw, "min", where), where, "'min'")
        hi = _check_magnitude(_num(raw, "max", where), where, "'max'")
        if itype == "slider" and (lo is None or hi is None):
            raise SpecError("%s: a slider needs both 'min' and 'max'" % where)
        if lo is not None and hi is not None and lo >= hi:
            raise SpecError("%s: 'min' (%g) must be below 'max' (%g)" % (where, lo, hi))
        step = _check_magnitude(_num(raw, "step", where, None), where, "'step'")
        if step is not None and step <= 0:
            raise SpecError("%s: 'step' must be greater than zero" % where)
        dv = _check_magnitude(_num(raw, "default", where), where, "'default'")
        if dv is None:
            raise SpecError("%s: needs a 'default' value, the number the user "
                            "would most often start from" % where)
        if lo is not None and dv < lo or hi is not None and dv > hi:
            raise SpecError("%s: default %g is outside the stated range" % (where, dv))
        dec = raw.get("decimals", 2)
        if isinstance(dec, bool) or not isinstance(dec, int) or not (0 <= dec <= 8):
            raise SpecError("%s: 'decimals' must be a whole number from 0 to 8" % where)
        out.update({"min": lo, "max": hi, "step": step, "default_value": dv, "decimals": dec})
    elif itype == "select":
        opts = raw.get("options")
        if not isinstance(opts, list) or not opts:
            raise SpecError("%s: a select needs a non-empty 'options' list" % where)
        clean = []
        for j, o in enumerate(opts):
            ow = "%s.options[%d]" % (where, j)
            if not isinstance(o, dict):
                raise SpecError("%s: must be an object with 'label' and 'value'" % ow)
            _strict(o, _KEYS_OPTION, ow)
            olabel = _req(o, "label", ow, str)
            ovalue = _check_magnitude(_num(o, "value", ow), ow, "'value'")
            if ovalue is None:
                raise SpecError("%s: 'value' must be a number, because the formula "
                                "does arithmetic on it" % ow)
            clean.append({"label": olabel, "value": ovalue})
        dv = _num(raw, "default", where, clean[0]["value"])
        if dv not in [c["value"] for c in clean]:
            raise SpecError("%s: default %g is not one of the option values" % (where, dv))
        out.update({"options": clean, "default_value": dv})
    else:  # toggle
        tv = _check_magnitude(_num(raw, "true_value", where, 1.0), where, "'true_value'")
        fv = _check_magnitude(_num(raw, "false_value", where, 0.0), where, "'false_value'")
        dv_raw = raw.get("default", False)
        if not isinstance(dv_raw, bool):
            raise SpecError("%s: a toggle 'default' must be true or false" % where)
        out.update({"true_value": tv, "false_value": fv,
                    "default_on": dv_raw, "default_value": tv if dv_raw else fv})

    seen[iid] = label
    return out


def _sweep_points(inp):
    """A handful of values this control can really take.

    Used to move everything an invariant does not fix. The points are the ends of
    the stated range, three places across it and the default, because an invariant
    that only survives the middle of a slider is not one.
    """
    if inp["type"] == "toggle":
        return [inp["true_value"], inp["false_value"]]
    if inp["type"] == "select":
        return [o["value"] for o in inp["options"]]
    dv = float(inp["default_value"])
    lo = inp.get("min")
    hi = inp.get("max")
    # A number box may state neither end. Reach either side of the default instead,
    # far enough to break anything that only holds where it happens to sit.
    lo = float(lo) if lo is not None else dv - abs(dv) - 1.0
    hi = float(hi) if hi is not None else dv + abs(dv) + 1.0
    span = hi - lo
    pts = [lo, lo + span * 0.25, lo + span * 0.5, lo + span * 0.75, hi, dv]
    if int(inp.get("decimals") or 0) == 0:
        # A control declared whole is whole everywhere, exactly as the page treats it.
        pts = [float(round(p)) for p in pts]
    return sorted(set(pts))


def _input_cone(oid, order, input_ids):
    """Every input whose value can reach this output, through the intermediates.

    Sweeping an input the output never reads proves nothing about the output. This
    is what separates "the answer survives everything the property does not fix"
    from "the answer cannot hear the thing I moved".
    """
    reads = {iid: names_used(node) for _k, iid, _l, node, _t, _p, _r in order}
    cone, stack, seen = set(), [oid], {oid}
    while stack:
        for dep in reads.get(stack.pop(), ()):
            if dep in input_ids:
                cone.add(dep)
            elif dep not in seen:
                seen.add(dep)
                stack.append(dep)
    return cone


def _audit_invariant(inv, name, where, expect, tol, pinned, model_inputs, order, env_in):
    """An invariant has to hold across a family of inputs, not at one point.

    This is the only check in the file that can catch a misunderstanding shared by
    the formula and the person who stated it, so "invariant" cannot be a label an
    author sticks on a hand-worked case. The check's own 'inputs' are the values the
    property fixes; everything else is moved across its whole range and the expected
    values have to survive. A worked example fails that on the first move, which is
    the difference between the two.
    """
    if not isinstance(inv, str) or not inv.strip():
        raise SpecError("%s ('%s'): 'invariant' must say what the property is, in "
                        "words - \"at a zero commission rate the payout is zero\" - "
                        "because the page prints it beside the check." % (where, name))
    free = [i for i in model_inputs if i["id"] not in pinned]
    if not free and len(model_inputs) > 1:
        raise SpecError(
            "%s ('%s'): this check is declared an invariant but fixes every input the "
            "tool has, so it is one worked case with a label on it. List only the "
            "inputs the property itself fixes - the rate that is zero, the two "
            "concentrations that are equal - and leave the rest out. The builder moves "
            "those and the property has to survive." % (where, name))
    # Leaving an input free is not the same as exercising the answer with it. Pin
    # every input an output actually reads and the sweep can only move controls that
    # output cannot hear: the value cannot budge, so the check cannot fail, and a
    # worked example ships under "Holds whatever the inputs are". That is how a tool
    # whose "margin" is really markup passes - pin cost and price, sweep only a
    # jobs-per-month control that margin never reads.
    #
    # Such a check is not refused: "no price on this page moves the staffing" is a
    # true and worth-printing independence claim. It just cannot be the invariant
    # the spec is required to carry, because it is a tautology given the formula and
    # so can never catch a misunderstanding the formula already contains. `binds`
    # says whether this one has that power; a spec needs at least one that does.
    input_ids = {i["id"] for i in model_inputs}
    free_ids = {i["id"] for i in free}
    binds = len(model_inputs) == 1     # a one-control tool is auditable by eye
    for oid in expect:
        if _input_cone(oid, order, input_ids) & free_ids:
            binds = True
    sweep = [(inp, _sweep_points(inp)) for inp in free]
    cases = []
    for inp, points in sweep:
        for value in points:
            env = dict(env_in)
            env[inp["id"]] = value
            cases.append((inp["label"], value, env))
    # And every free input moved at once, because a property can hold one at a time
    # and still fail on the corners.
    for k in range(max([len(p) for _i, p in sweep] or [0])):
        env = dict(env_in)
        for inp, points in sweep:
            env[inp["id"]] = points[k % len(points)]
        cases.append((", ".join(inp["label"] for inp, _p in sweep), None, env))
    for label, value, env in cases:
        try:
            got_env = compute(order, env)
        except ExprError:
            continue        # the tool cannot compute there; that disproves nothing
        for oid, want in expect.items():
            got = got_env[oid]
            if not math.isfinite(got):
                continue
            if abs(got - float(want)) > max(tol, 1e-9 * max(1.0, abs(float(want)))):
                moved = ("'%s' at %s" % (label, _gtol(value)) if value is not None
                         else "%s moved together" % label)
                raise SpecError(
                    "%s ('%s'): this check is declared an invariant, but it does not "
                    "hold as one. With %s - which the check does not fix - output '%s' "
                    "comes out at %s, not %s. An invariant is a property that survives "
                    "everything it does not pin, so a check that only holds at one set "
                    "of numbers is a worked example, and a worked example cannot catch "
                    "a misunderstanding that is already in the formula. Either fix the "
                    "input the property needs by listing it, or assert the quantity "
                    "that really is fixed - expose it as an output: the gap that has to "
                    "be zero, the total that has to collapse to the plain sum."
                    % (where, name, moved, oid, _g(got), _g(want)))
    return binds


def _validate_tests(tests, model_inputs, model_outputs, order, defaults):
    ids = {i["id"] for i in model_inputs}
    out_ids = {o["id"]: o for o in model_outputs}
    clean = []
    binding = []        # invariants the sweep could actually disprove
    for i, t in enumerate(tests):
        where = "tests[%d]" % i
        _strict(t, _KEYS_TEST, where)
        name = t.get("name") or ("Check %d" % (i + 1))
        tin = t.get("inputs", {})
        if not isinstance(tin, dict):
            raise SpecError("%s: 'inputs' must be an object of input id to value" % where)
        env_in = dict(defaults)
        for k, v in tin.items():
            if k not in ids:
                raise SpecError("%s: test sets '%s', which is not an input of this tool"
                                % (where, k))
            if isinstance(v, bool):
                v = 1.0 if v else 0.0
            if not isinstance(v, (int, float)):
                raise SpecError("%s: value for '%s' must be a number" % (where, k))
            env_in[k] = float(v)
        expect = t.get("expect")
        if not isinstance(expect, dict) or not expect:
            raise SpecError("%s: 'expect' must name at least one output and the value "
                            "it should produce" % where)
        # Rounding slack belongs to the OUTPUT, not to the test: half of the
        # smallest digit that output DISPLAYS. For a rescaled format that is not
        # half a unit of the raw value - percent_of_1 shows the raw number times
        # 100, so a raw cap of 0.01 there is a whole percentage point.
        def _slack(oid, want):
            o = out_ids[oid]
            shown = 0.5 * 10 ** (-int(o["decimals"])) / float(o["scale"])
            # The digits on screen are the cap, and nothing lifts it. A flat floor
            # of 0.01 used to be allowed to raise it, which on an output shown to
            # eight places was two million times the last digit it prints: an
            # expectation of 1.00000000 was certified by a formula giving
            # 1.00400000, two numbers the page displays differently, under "all
            # checks pass". A floor that outruns the display is not rounding slack.
            # On a figure smaller than the digits it is shown to, half a digit WAS
            # the answer: a dilution of 0.002 mL certified an expectation of 0.01, a
            # five-fold error. Bound it by the figure so it cannot do that.
            if float(want) != 0:
                shown = min(shown, 0.005 * abs(float(want)))
            return shown

        lims = [_slack(oid, want) for oid, want in expect.items()
                if oid in out_ids and isinstance(want, (int, float))
                and not isinstance(want, bool)]
        # Default to the tightest slack any output in this check allows, so a spec
        # that never wrote a tolerance is not refused over one it never set.
        tol = _num(t, "tolerance", where, min([0.01] + lims))
        if tol < 0:
            raise SpecError("%s: 'tolerance' cannot be negative" % where)
        try:
            env = compute(order, env_in)
        except ExprError as exc:
            raise SpecError("%s ('%s'): the tool cannot compute these inputs: %s"
                            % (where, name, exc))
        checks = []
        for oid, want in expect.items():
            if oid not in out_ids:
                # A check can only assert something the page prints, and the usual
                # reason for landing here is naming an intermediate: the quantity the
                # property is really about is computed but never shown. Saying only
                # "not an output" leaves the author to guess, and the guess is often
                # to drop the check.
                shown = ", ".join(sorted(out_ids))
                if oid in {i for _k, i, _l, _n, _t, _p, _r in order}:
                    raise SpecError(
                        "%s: expects '%s', which this tool computes as a step but "
                        "never displays, and a check can only assert a number the "
                        "page prints. Move '%s' into 'outputs' with its own 'plain' "
                        "sentence - a quantity worth checking is worth showing the "
                        "reader - or assert one of the outputs instead: %s"
                        % (where, oid, oid, shown))
                if oid in ids:
                    raise SpecError(
                        "%s: expects '%s', which is an input rather than something "
                        "the tool works out, so there is nothing for the check to "
                        "prove. Set it under 'inputs' in this test and assert the "
                        "output it moves: %s" % (where, oid, shown))
                raise SpecError(
                    "%s: expects '%s', which is not an output of this tool. The "
                    "outputs it has are: %s. Check the spelling, or add '%s' to "
                    "'outputs' if the tool should be showing it."
                    % (where, oid, shown, oid))
            if isinstance(want, bool) or not isinstance(want, (int, float)):
                raise SpecError("%s: expected value for '%s' must be a number" % (where, oid))
            # Tolerance is rounding slack, not disagreement slack. Left unbounded it
            # is an escape hatch: widen it far enough and a wrong formula certifies
            # itself, and the shipped file tells its recipient "Self-check: all
            # checks pass".
            # Rounding slack means half of the smallest digit this output actually
            # shows, and never more, whatever the figure. It used to be a
            # percentage of the expected value, which held at household scale and
            # fell apart above it: 0.5% of a $20,000,000 carry is $100,000, and
            # $100,000 on a distribution notice is not rounding.
            dp = out_ids[oid]["decimals"]
            lim = _slack(oid, want)
            if tol > lim:
                raise SpecError(
                    "%s ('%s'): tolerance %s is wider than rounding slack for '%s', "
                    "which shows %d decimal place(s), so the most a rounded answer "
                    "can be out by is %s. A tolerance above that lets this check pass "
                    "over two numbers this page displays differently. Tighten it, or "
                    "take the disagreement back to the user. Never widen tolerance to "
                    "make a check pass."
                    % (where, name, _gtol(tol), oid, dp, _gtol(lim)))
            got = env[oid]
            if abs(got - float(want)) > tol:
                raise SpecError(
                    "%s ('%s'): the formula does not produce the expected answer. "
                    "Output '%s' expected %s, formula gives %s (tolerance %s). "
                    "Either the formula or the expected value is wrong. Stop and "
                    "confirm the calculation with the user before rebuilding."
                    % (where, name, oid, _g(want), _g(got), _gtol(tol)))
            checks.append({"output": oid, "label": out_ids[oid]["label"],
                           "expect": float(want)})
        inv = t.get("invariant")
        if inv is not None:
            if _audit_invariant(inv, name, where, expect, tol, set(tin),
                                model_inputs, order, env_in):
                binding.append(name)
        clean.append({"name": name, "inputs": env_in, "checks": checks,
                      "tolerance": tol, "invariant": (inv or "").strip()})
    # A hand-worked example is written by whoever stated the formula, so a
    # misunderstanding they hold goes into the formula AND into the number meant to
    # catch it, and the file ships saying "all checks pass". SKILL.md has always
    # required one check that does not come from the user's own arithmetic; without
    # this the requirement was advice, and advice is what gets skipped at 6pm.
    declared = sum(1 for c in clean if c["invariant"])
    if not declared:
        raise SpecError(
            "spec: none of the %d check(s) is an invariant. Every one of them re-runs "
            "the arithmetic the tool already implements, so all of them pass if the "
            "formula is wrong in the same way the worked examples are. Add "
            "\"invariant\": \"<the property, in words>\" to a check that holds whatever "
            "the inputs are: zero the rate and the fee is zero, switch every add-on off "
            "and the total collapses to the plain sum, double one input and the answer "
            "doubles, go below the threshold and the answer stops moving. List only the "
            "inputs the property fixes - the builder moves the rest and the property has "
            "to survive. If none of those fits, the zero case almost always does: set "
            "the input that drives the answer to zero and ask the user what the answer "
            "has to be. If even that produces nothing, the calculation is not understood "
            "well enough to build yet - say so rather than shipping a file whose checks "
            "only prove it agrees with itself." % len(clean))
    # Declaring one is not enough. If every declared invariant asserts outputs whose
    # inputs it has all pinned, the sweep can only move controls those outputs never
    # read, so not one of them can fail whatever the formula says - and the file
    # still ships claiming an invariant holds. That is the same circular
    # self-certification with an extra step.
    if not binding:
        raise SpecError(
            "spec: %s declared an invariant, but none of them can fail. Each one pins "
            "every input its expected outputs actually read, so the builder can only "
            "move controls those outputs never look at - the value cannot move, the "
            "check cannot fail, and it proves nothing about the formula. An "
            "independence claim like \"no price on this page moves the staffing\" is "
            "worth printing, but it is true by construction and cannot catch a "
            "misunderstanding the formula already contains. At least one invariant has "
            "to leave free an input that its asserted output really depends on: zero "
            "the rate and the fee is zero WHATEVER the balance; switch every add-on off "
            "and the total collapses to the plain sum WHATEVER the quantities."
            % ("1 check" if declared == 1 else "%d checks" % declared))
    return clean


def _g(x):
    """Readable, LOSSY. For prose in error messages and CLI output only.

    Never use this for an HTML attribute: it rounds to six decimals, which turns a
    0.25 basis-point fee rate into zero and ships a calculator that charges nothing.
    """
    return ("%.6f" % float(x)).rstrip("0").rstrip(".")


def _gtol(x):
    """A rounding slack, printed so it can be read and copied.

    _g() stops at six decimals, so an output shown to eight places has a cap of
    5e-09 and the message that names it read "the most a rounded answer can be out
    by is 0" - a refusal that tells the author nothing to tighten to.
    """
    x = float(x)
    return _g(x) if x == 0 or abs(x) >= 1e-6 else "%g" % x


def _attr(x):
    """Round-trip-exact decimal for an HTML attribute. repr() is shortest-exact."""
    x = float(x)
    if not math.isfinite(x):
        raise SpecError("a non-finite number cannot be written into the page")
    s = repr(x)
    return s[:-2] if s.endswith(".0") else s


# Below this magnitude a value is almost always a units mistake, and it also stops
# round-tripping through browser number parsing in any readable way.
_TINY = 1e-12


def _check_magnitude(v, where, what):
    if v is None:
        return v
    f = float(v)
    if f != 0.0 and abs(f) < _TINY:
        raise SpecError(
            "%s: %s is %r, which is smaller than 1e-12. A number that small will not "
            "survive being typed into a browser field. Rescale the input (basis points "
            "instead of a fraction, for example) and adjust the formula to match."
            % (where, what, f))
    return v


def compute(order, input_env):
    env = dict(input_env)
    for kind, iid, label, node, text, _plain, _raw in order:
        env[iid] = py_eval(node, env, where="%s '%s'" % (kind, iid))
    return env


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def _e(s):
    return html.escape(str(s), quote=True)


def _jsonjs(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _fmt_static(x, decimals):
    # Half away from zero, to match the page's NUMFMT/toFixed. Python's own
    # formatter rounds half to even, so 1234.5 printed "1,234" here and "1,235"
    # in the browser. Decimal(float) is the exact binary value, which is what
    # toFixed rounds, so multiply-then-floor is not a substitute: it disagrees
    # on 2.675 and 0.615, where this agrees.
    # A molecule count, an astronomy figure or a hyperinflated currency needs more
    # digits than the default 28-digit context allows, and quantize raised
    # InvalidOperation AFTER the file had been written: a traceback where the result
    # line should be. Widen the context to cover every finite double, and fall back
    # to plain formatting for anything it still cannot take.
    q = _Decimal(1).scaleb(-int(decimals))
    try:
        with _localcontext() as ctx:
            ctx.prec = 400
            y = _Decimal(float(x)).quantize(q, rounding=_ROUND_HALF_UP)
    except (_InvalidOperation, ValueError, OverflowError):
        return "{:,.{d}f}".format(float(x), d=decimals)
    return "{:,.{d}f}".format(y, d=decimals)


def _fmt_out(o, raw):
    """Exactly what the page shows for this output. The minus sign goes outside the
    currency symbol: $-300,000.00 is not how anyone writes a loss."""
    y = float(raw) * o["scale"]
    sign = "-" if y < 0 else ""
    return "%s%s%s%s" % (sign, o["prefix"], _fmt_static(abs(y), o["decimals"]), o["suffix"])


def _jsnum(x):
    """The string JavaScript's String(Number) produces. The page and the file it
    was written from have to agree character for character, or the sentence a
    reader printed changes the moment the script runs."""
    x = float(x)
    if x == 0:
        return "0"
    r = repr(x)
    if "e" not in r and "E" not in r:
        return r[:-2] if r.endswith(".0") else r
    mant, exp = r.split("e")
    if 1e-6 <= abs(x) < 1e21:
        return format(_Decimal(r), "f")
    return mant + ("e+" if int(exp) >= 0 else "e-") + str(abs(int(exp)))


def _loose(x):
    """The Python twin of the page's LOOSE(): the number as it appears inside a
    substituted sentence. --verify asserts the two never disagree."""
    x = float(x)
    if not math.isfinite(x):
        return "n/a"
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 1e-6 and abs(x - round(x)) < 1e-9:
        return _fmt_static(x, 0)
    if a >= 0.01:
        return _fmt_static(x, 4).rstrip("0").rstrip(".")
    return _jsnum(float("%.6g" % x))


def _live_text(m, iid):
    """What a {placeholder} shows before the script has run: the value at the
    defaults, in the same units the reader sees everywhere else."""
    val = m["default_env"][iid]
    for o in m["outputs"]:
        if o["id"] == iid:
            return _fmt_out(o, val)
    return _loose(val)


def _prose(text, m, ctx):
    """Escape a sentence and turn every {id} into a span carrying the live value."""
    if not text:
        return ""
    parts, pos = [], 0
    for mo in _BRACE_RE.finditer(text):
        parts.append(_e(text[pos:mo.start()]))
        iid = mo.group(1).strip()
        eid = "lv_%d" % len(ctx)
        ctx.append({"el": eid, "id": iid})
        parts.append('<span class="live" id="%s">%s</span>'
                     % (eid, _e(_live_text(m, iid))))
        pos = mo.end()
    parts.append(_e(text[pos:]))
    return "".join(parts)


def render_formula_html(tokens, names):
    parts = []
    for t in tokens:
        if "t" in t:
            parts.append('<span class="op">%s</span>' % _e(t["t"]))
        else:
            parts.append('<span class="var">%s</span>' % _e(names.get(t["n"], t["n"])))
    return "".join(parts)


def build_html(m):
    accent, accent_dark = m["accent"]
    live = []          # every {placeholder} the page keeps in step with the inputs

    # ---- inputs markup
    in_html = []
    for inp in m["inputs"]:
        iid = _e(inp["id"])
        label = _e(inp["label"])
        unit = _e(inp["unit"])
        helptxt = ('<p class="help">%s</p>' % _prose(inp["help"], m, live)) \
            if inp["help"] else ""
        unit_html = ('<span class="unit">%s</span>' % unit) if unit else ""
        if inp["type"] == "slider":
            step = inp["step"] or _step_for(inp["decimals"])
            in_html.append(
                '<div class="field" data-for="{i}">'
                '<div class="flabel"><label for="f_{i}">{l}</label>{u}</div>'
                '<div class="sliderrow">'
                '<input type="range" id="f_{i}" data-id="{i}" min="{mn}" max="{mx}" '
                'step="{st}" value="{dv}">'
                '<input type="number" class="mirror" id="n_{i}" data-id="{i}" '
                'min="{mn}" max="{mx}" step="{st}" value="{dv}" '
                'aria-label="{l} (typed value)">'
                '</div>{h}<p class="rangenote" id="w_{i}"></p></div>'.format(
                    i=iid, l=label, u=unit_html, mn=_attr(inp["min"]),
                    mx=_attr(inp["max"]), st=_attr(step),
                    dv=_attr(inp["default_value"]), h=helptxt))
        elif inp["type"] == "number":
            attrs = ""
            # step only. min/max are deliberately NOT emitted on a number box: the
            # tool warns about an out-of-range value in words and still computes with
            # the number the user typed, rather than silently clamping it.
            attrs += ' step="%s"' % _attr(inp["step"] or _step_for(inp["decimals"]))
            in_html.append(
                '<div class="field" data-for="{i}">'
                '<div class="flabel"><label for="f_{i}">{l}</label>{u}</div>'
                '<input type="number" id="f_{i}" data-id="{i}" value="{dv}"{a}>'
                '{h}<p class="rangenote" id="w_{i}"></p></div>'.format(
                    i=iid, l=label, u=unit_html, dv=_attr(inp["default_value"]),
                    a=attrs, h=helptxt))
        elif inp["type"] == "select":
            opts = "".join(
                '<option value="%s"%s>%s</option>'
                % (_attr(o["value"]),
                   " selected" if o["value"] == inp["default_value"] else "",
                   _e(o["label"]))
                for o in inp["options"])
            in_html.append(
                '<div class="field" data-for="{i}">'
                '<div class="flabel"><label for="f_{i}">{l}</label>{u}</div>'
                '<select id="f_{i}" data-id="{i}">{o}</select>{h}'
                '<p class="rangenote" id="w_{i}"></p></div>'.format(
                    i=iid, l=label, u=unit_html, o=opts, h=helptxt))
        else:
            in_html.append(
                '<div class="field toggle" data-for="{i}">'
                '<label class="switch" for="f_{i}">'
                '<input type="checkbox" id="f_{i}" data-id="{i}"{c}>'
                '<span class="track" aria-hidden="true"></span>'
                '<span class="tlabel">{l}</span></label>{h}'
                '<p class="rangenote" id="w_{i}"></p></div>'.format(
                    i=iid, l=label, c=" checked" if inp["default_on"] else "",
                    h=helptxt))

    # ---- results markup
    primary = [o for o in m["outputs"] if o["primary"]][0]
    others = [o for o in m["outputs"] if not o["primary"]]
    res = ['<div class="primary">'
           '<p class="olabel">%s</p>'
           '<p class="ovalue" id="o_%s" aria-live="polite">&mdash;</p>%s</div>'
           % (_e(primary["label"]), _e(primary["id"]),
              ('<p class="onote">%s</p>' % _prose(primary["note"], m, live))
              if primary["note"] else "")]
    if others:
        rows = "".join(
            '<div class="orow"><span class="orlabel">%s%s</span>'
            '<span class="orvalue" id="o_%s">&mdash;</span></div>'
            % (_e(o["label"]),
               ('<span class="ornote">%s</span>' % _prose(o["note"], m, live))
               if o["note"] else "",
               _e(o["id"]))
            for o in others)
        res.append('<div class="others">%s</div>' % rows)

    # ---- calculation panel
    calc = []
    for kind, iid, label, node, text, plain, raw in m["order"]:
        toks = pretty_tokens(node)
        formula_html = render_formula_html(toks, m["names"])
        plain_html = ('<p class="plain">%s</p>' % _prose(plain, m, live)) if plain else ""
        # Written by the builder from the arithmetic, not by the author, so the
        # sentence beside a power cannot claim a compounding this file is not doing.
        conv = m.get("conventions", {}).get(iid)
        conv_html = ('<p class="convention">%s</p>' % _e(conv)) if conv else ""
        tag = "" if kind == "output" else '<span class="steptag">step</span>'
        calc.append(
            '<div class="calcstep">'
            '<h3>{lab}{tag}</h3>{plain}'
            '<p class="formula">{f}</p>'
            '<p class="trace" id="t_{i}"></p>{conv}'
            '</div>'.format(lab=_e(label), tag=tag, plain=plain_html,
                            f=formula_html, i=_e(iid), conv=conv_html))

    limits = "".join("<li>%s</li>" % _prose(x, m, live) for x in m["limitations"])
    sub_html = ('<p class="sub">%s</p>' % _prose(m["subtitle"], m, live)) \
        if m["subtitle"] else ""

    # ---- javascript payload
    spec_js = {
        "inputs": [{k: v for k, v in inp.items()} for inp in m["inputs"]],
        "outputs": [{"id": o["id"], "label": o["label"], "decimals": o["decimals"],
                     "prefix": o["prefix"], "suffix": o["suffix"], "scale": o["scale"]}
                    for o in m["outputs"]],
        "traces": {iid: pretty_tokens(node)
                   for _k, iid, _l, node, _t, _p, _r in m["order"]},
        "steps": [iid for _k, iid, _l, _n, _t, _p, _r in m["order"]],
        # The trace and the self-check table must speak the same units as the big
        # number above them. percent_of_1 is exactly where a reader who follows the
        # arithmetic gets 0.075 while the headline says 7.5%.
        "fmt": {o["id"]: {"scale": o["scale"], "suffix": o["suffix"],
                          "prefix": o["prefix"], "decimals": o["decimals"]}
                for o in m["outputs"]},
        "primary": [o["id"] for o in m["outputs"] if o["primary"]][0],
        # Sentences that name a live value. Written into the file at the defaults
        # and rewritten on every edit, so the words never describe a calculation
        # the page has stopped doing.
        "live": live,
    }
    tests_js = m["tests"]

    compute_js = _compute_js(m)

    css = _CSS.replace("__ACCENT__", accent).replace("__ACCENT_DARK__", accent_dark)

    page = _PAGE
    page = page.replace("__TITLE__", _e(m["title"]))
    page = page.replace("__EYEBROW__", _e(m["eyebrow"]))
    page = page.replace("__SUBTITLE__", sub_html)
    page = page.replace("__CSS__", css)
    page = page.replace("__INPUTS__", "\n".join(in_html))
    page = page.replace("__RESULTS__", "\n".join(res))
    page = page.replace("__CALC__", "\n".join(calc))
    page = page.replace("__LIMITS__", limits)
    page = page.replace("__SOURCE__", _e(m["formula_source"]))
    page = page.replace("__BUILT__", _e(m["built"]))
    page = page.replace("__NTESTS__", str(sum(len(t["checks"]) for t in m["tests"])))
    page = page.replace("__COMPUTE__", compute_js)
    page = page.replace("__SPEC__", _jsonjs(spec_js))
    page = page.replace("__TESTS__", _jsonjs(tests_js))
    return page


def _step_for(decimals):
    """Always > 0. Emitted through _attr, so 8 decimals gives step="1e-08", which is
    valid HTML. step="0" is not, and browsers silently fall back to step=1 and mark
    the field invalid."""
    return 10.0 ** (-int(decimals)) if decimals else 1.0


def _compute_js(m):
    lines = [JS_HELPERS.strip(), ""]
    lines.append("var DEFAULTS = %s;" % _jsonjs(m["defaults"]))
    lines.append("var TESTS = %s;" % _jsonjs(m["tests"]))
    lines.append("function COMPUTE(inp){")
    lines.append("  var v = {};")
    for inp in m["inputs"]:
        lines.append("  v.%s = inp.%s;" % (inp["id"], inp["id"]))
    for kind, iid, _label, node, text, _p, _r in m["order"]:
        # A block comment on one collapsed line. A `//` comment plus a newline in the
        # source text used to terminate the statement early and kill the whole script,
        # producing a page where every answer sat at an em-dash and nothing said why.
        note = re.sub(r"\s+", " ", str(text)).replace("*/", "* /").strip()
        lines.append("  v.%s = %s;   /* %s */" % (iid, to_js(node), note))
    lines.append("  return v;")
    lines.append("}")
    lines.append("""
function SELFCHECK(){
  var rows = [];
  for (var i = 0; i < TESTS.length; i++){
    var t = TESTS[i];
    var v = COMPUTE(t.inputs);
    for (var j = 0; j < t.checks.length; j++){
      var c = t.checks[j];
      var got = v[c.output];
      var ok = isFinite(got) && Math.abs(got - c.expect) <= t.tolerance;
      rows.push({test: t.name, inv: t.invariant, output: c.output, label: c.label,
                 expect: c.expect, got: got, tolerance: t.tolerance, pass: ok});
    }
  }
  return rows;
}""".strip())
    return "\n".join(lines)


# --------------------------------------------------------------------------
# the page template
# --------------------------------------------------------------------------

_CSS = """
:root{
  --bg:#f4f2ec; --panel:#fffefb; --ink:#1c1e1c; --muted:#6a6d67;
  --line:#ddd9cf; --line2:#eae6dc; --accent:__ACCENT__; --accent-ink:#ffffff;
  --ok:#1c6b4a; --bad:#a12d24; --shadow:0 1px 2px rgba(28,30,28,.05),0 8px 24px rgba(28,30,28,.05);
  --display:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
  --body:"Avenir Next","Avenir","Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
}
@media (prefers-color-scheme: dark){
  :root{ --bg:#14161a; --panel:#1b1e23; --ink:#e9e7e1; --muted:#9aa0a6;
    --line:#2c3037; --line2:#23272d; --accent:__ACCENT_DARK__; --accent-ink:#0d1113;
    --ok:#59c08c; --bad:#e08d84; --shadow:none; }
}
html[data-theme="light"]{ --bg:#f4f2ec; --panel:#fffefb; --ink:#1c1e1c; --muted:#6a6d67;
  --line:#ddd9cf; --line2:#eae6dc; --accent:__ACCENT__; --accent-ink:#ffffff;
  --ok:#1c6b4a; --bad:#a12d24; --shadow:0 1px 2px rgba(28,30,28,.05),0 8px 24px rgba(28,30,28,.05); }
html[data-theme="dark"]{ --bg:#14161a; --panel:#1b1e23; --ink:#e9e7e1; --muted:#9aa0a6;
  --line:#2c3037; --line2:#23272d; --accent:__ACCENT_DARK__; --accent-ink:#0d1113;
  --ok:#59c08c; --bad:#e08d84; --shadow:none; }

*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--body);
  font-size:16px;line-height:1.5;-webkit-font-smoothing:antialiased}
.wrap{max-width:1080px;margin:0 auto;padding:40px 24px 64px}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:24px;
  border-bottom:1px solid var(--line);padding-bottom:22px;margin-bottom:26px}
.eyebrow{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);
  margin:0 0 8px}
h1{font-family:var(--display);font-weight:600;font-size:34px;line-height:1.15;margin:0;
  letter-spacing:-.01em}
.sub{color:var(--muted);margin:8px 0 0;max-width:60ch}
.grid{display:grid;grid-template-columns:minmax(280px,360px) 1fr;gap:20px;align-items:start}
@media (max-width:840px){ .grid{grid-template-columns:1fr} header{flex-direction:column} }
.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;
  padding:22px;box-shadow:var(--shadow);min-width:0}
.panel + .panel, .grid + .panel{margin-top:20px}
h2{font-family:var(--display);font-size:12px;font-weight:700;letter-spacing:.13em;
  text-transform:uppercase;color:var(--muted);margin:0 0 16px;font-variant:normal}
h3{font-family:var(--body);font-size:14px;font-weight:600;margin:0 0 6px}
.field{margin-bottom:16px}
.field:last-child{margin-bottom:0}
.flabel{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:5px}
label{font-size:14px;font-weight:500}
.unit{font-size:12px;color:var(--muted);font-family:var(--mono)}
input[type=number],select{width:100%;padding:9px 10px;font:inherit;font-size:15px;
  font-variant-numeric:tabular-nums;color:var(--ink);background:var(--bg);
  border:1px solid var(--line);border-radius:7px}
select{background-image:none}
input[type=number]:focus,select:focus,input[type=range]:focus-visible,
button:focus-visible,input[type=checkbox]:focus-visible + .track{
  outline:2px solid var(--accent);outline-offset:2px}
.sliderrow{display:flex;gap:10px;align-items:center}
input[type=range]{flex:1;accent-color:var(--accent);height:22px}
.mirror{width:104px;flex:none}
.help{font-size:12.5px;color:var(--muted);margin:5px 0 0}
.rangenote{font-size:12.5px;color:var(--bad);margin:5px 0 0;min-height:0}
.rangenote:empty{display:none}
.switch{display:flex;align-items:center;gap:10px;cursor:pointer;font-size:14px;font-weight:500}
.switch input{position:absolute;opacity:0;width:38px;height:22px;margin:0;cursor:pointer}
.track{width:38px;height:22px;border-radius:11px;background:var(--line);
  border:1px solid var(--line);position:relative;transition:background .15s;flex:none}
.track:after{content:"";position:absolute;top:2px;left:2px;width:16px;height:16px;
  border-radius:50%;background:var(--panel);transition:transform .15s;
  box-shadow:0 1px 2px rgba(0,0,0,.2)}
.switch input:checked + .track{background:var(--accent)}
.switch input:checked + .track:after{transform:translateX(16px)}
.primary{border-top:3px solid var(--accent);padding-top:16px}
.olabel{font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin:0}
.ovalue{font-family:var(--display);font-size:clamp(38px,7vw,58px);line-height:1.05;
  margin:8px 0 0;font-variant-numeric:tabular-nums;letter-spacing:-.02em;word-break:break-word}
.onote{color:var(--muted);font-size:13px;margin:8px 0 0}
.others{margin-top:22px;border-top:1px solid var(--line2);padding-top:6px}
.orow{display:flex;justify-content:space-between;align-items:baseline;gap:16px;
  padding:11px 0;border-bottom:1px solid var(--line2);flex-wrap:wrap}
.orlabel{min-width:0;flex:1 1 60%}
.orow:last-child{border-bottom:none}
.orlabel{font-size:14px}
.ornote{display:block;color:var(--muted);font-size:12.5px}
.orvalue{font-family:var(--display);font-size:21px;font-variant-numeric:tabular-nums;
  white-space:nowrap;margin-left:auto}
.calcstep{padding:14px 0;border-bottom:1px solid var(--line2)}
.calcstep:first-of-type{padding-top:0}
.calcstep:last-child{border-bottom:none;padding-bottom:0}
.steptag{font-size:10px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);
  border:1px solid var(--line);border-radius:4px;padding:1px 5px;margin-left:8px;
  vertical-align:middle;font-weight:500}
.plain{margin:0 0 9px;color:var(--muted);font-size:14px;max-width:76ch}
.formula,.trace{font-family:var(--mono);font-size:13px;margin:0;padding:9px 11px;
  background:var(--bg);border:1px solid var(--line2);border-radius:7px;overflow-x:auto}
.trace{margin-top:6px;border-style:dashed;color:var(--muted);font-variant-numeric:tabular-nums}
.formula .var{color:var(--accent);font-weight:600}
.convention{margin:7px 0 0;color:var(--muted);font-size:13px;max-width:76ch}
.live{font-weight:600;white-space:nowrap;font-variant-numeric:tabular-nums}
.limits li{margin-bottom:7px;max-width:80ch}
.limits ul{margin:0;padding-left:20px}
.checkhead{display:flex;justify-content:space-between;align-items:center;gap:14px;
  flex-wrap:wrap;margin-bottom:10px}
.status{font-size:14px;font-weight:600}
.status.ok{color:var(--ok)} .status.bad{color:var(--bad)}
#checktable{overflow-x:auto;-webkit-overflow-scrolling:touch}
#checktable table{min-width:420px}
table{width:100%;border-collapse:collapse;font-size:13.5px;margin-top:8px}
th{text-align:left;font-weight:600;font-size:11px;letter-spacing:.09em;text-transform:uppercase;
  color:var(--muted);padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:8px;border-bottom:1px solid var(--line2);font-variant-numeric:tabular-nums}
td.num{text-align:right;font-family:var(--mono)}
.verdict.ok{color:var(--ok);font-weight:600} .verdict.bad{color:var(--bad);font-weight:600}
.checkinv{display:block;margin-top:3px;color:var(--muted);font-size:12px;max-width:44ch}
button{font:inherit;font-size:13px;padding:7px 13px;border-radius:7px;cursor:pointer;
  border:1px solid var(--line);background:var(--panel);color:var(--ink)}
button:hover{border-color:var(--accent)}
button.solid{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.tools{display:flex;gap:8px;flex-wrap:wrap;margin-top:18px}
footer{margin-top:26px;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);
  font-size:12.5px}
footer p{margin:0 0 6px;max-width:80ch}
.caption{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);
  margin:22px 0 0}
.noscript{margin:0;padding:14px 18px;background:#fdf3d8;color:#4a3600;
  border-bottom:1px solid #e0c98a;font-family:var(--body);font-size:15px;line-height:1.5}
.summary{font-family:var(--mono);font-size:12.5px;white-space:pre-wrap;color:var(--muted);
  margin:7px 0 0;padding:10px 11px;background:var(--bg);border:1px solid var(--line2);
  border-radius:7px;user-select:all}
@media print{
  /* Every token is reset. Forcing only body colour left the panels at their dark
     values, so anyone whose OS was in dark mode printed black text on #1b1e23. */
  :root, html, html[data-theme="dark"], html[data-theme="light"]{
    --bg:#fff; --panel:#fff; --ink:#000; --muted:#3f3f3f; --line:#b4b4b4;
    --line2:#d6d6d6; --accent:#000; --accent-ink:#fff; --ok:#0a5c3a; --bad:#8c1d16;
    --shadow:none;
  }
  body{background:#fff;color:#000}
  .panel{box-shadow:none;border:1px solid #ccc;break-inside:avoid}
  .formula,.trace,.summary{background:#fff;border-color:#c9c9c9}
  .formula .var{color:#000;text-decoration:underline;text-underline-offset:2px}
  .tools,#themebtn,#checkbtn,noscript{display:none}
  /* The evidence has to be on the paper. Printing "all N checks pass" with the
     table collapsed and its reveal button hidden proves nothing. */
  #checktable[hidden]{display:block !important}
  #checktable table{min-width:0}
  .wrap{max-width:none;padding:0}
  a[href]:after{content:""}
}
"""

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>__TITLE__</title>
<style>
__CSS__
</style>
</head>
<body>
<noscript><p class="noscript">This tool does its arithmetic in your browser, and this
viewer has scripting switched off, so every result below shows as a dash. Save the file
and open it in a browser by double-clicking it. It still makes no network requests and
still stores nothing.</p></noscript>
<main class="wrap">
<header>
  <div>
    <p class="eyebrow">__EYEBROW__</p>
    <h1>__TITLE__</h1>
    __SUBTITLE__
  </div>
  <button id="themebtn" type="button">Light / dark</button>
</header>

<div class="grid">
  <section class="panel" aria-labelledby="h-inputs">
    <h2 id="h-inputs">Inputs</h2>
    __INPUTS__
    <div class="tools"><button type="button" id="resetbtn">Reset to defaults</button></div>
  </section>
  <section class="panel" aria-labelledby="h-results">
    <h2 id="h-results">Result</h2>
    __RESULTS__
    <p class="caption">Summary to copy into an email</p>
    <pre class="summary" id="summary"></pre>
  </section>
</div>

<section class="panel" aria-labelledby="h-calc">
  <h2 id="h-calc">How this is calculated</h2>
  __CALC__
</section>

<section class="panel limits" aria-labelledby="h-limits">
  <h2 id="h-limits">What this does not account for</h2>
  <ul>__LIMITS__</ul>
</section>

<section class="panel" aria-labelledby="h-check">
  <h2 id="h-check">Self-check</h2>
  <div class="checkhead">
    <p class="status" id="status">Running __NTESTS__ checks.</p>
    <button type="button" id="checkbtn">Show the checks</button>
  </div>
  <p class="plain">Known inputs with answers worked out by hand before this tool was
  built. At least one line is an invariant - something that has to be true whatever
  the inputs are - because that is the only kind of check that can catch a mistake
  shared by the formula and the person who stated it. If any line says FAIL, do not
  use the numbers above.</p>
  <div id="checktable" hidden></div>
</section>

<footer>
  <p>Formula source: __SOURCE__</p>
  <p>Built __BUILT__. This file is self-contained: it makes no network requests, loads
  nothing from the internet, stores nothing on your machine and sends nothing anywhere.
  It works offline and can be emailed as a single attachment.</p>
  <p>This tool is a calculator, not advice. Check the assumptions above before relying
  on any number it produces.</p>
  <div class="tools"><button type="button" onclick="window.print()">Print or save as PDF</button></div>
</footer>
</main>

<script>
/*BEGIN_COMPUTE*/
__COMPUTE__
/*END_COMPUTE*/

/*BEGIN_SPEC*/
var SPEC = __SPEC__;
/*END_SPEC*/

function NUMFMT(x, d){
  if(!isFinite(x)) return "n/a";
  var neg = x < 0; var a = Math.abs(x).toFixed(d);
  var p = a.split(".");
  p[0] = p[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g, ",");
  return (neg ? "-" : "") + p.join(".");
}
/* The number as it appears inside the substituted calculation line. Four decimal
   places alone printed a 0.25 basis-point rate as "0", so the audit line read
   "1,000,000,000 x 0 = 2,500". Below a hundredth it switches to significant
   digits so the reader always sees the number that was actually used. */
function LOOSE(x){
  if(!isFinite(x)) return "n/a";
  if(x === 0) return "0";
  var a = Math.abs(x);
  if(a >= 1e-6 && Math.abs(x - Math.round(x)) < 1e-9) return NUMFMT(x, 0);
  if(a >= 0.01) return NUMFMT(x, 4).replace(/0+$/, "").replace(/\\.$/, "");
  return String(parseFloat(x.toPrecision(6)));
}
function FMTOUT(o, x){
  if(!isFinite(x)) return "check inputs";
  var y = x * o.scale, neg = y < 0;
  return (neg ? "-" : "") + o.prefix + NUMFMT(Math.abs(y), o.decimals) + o.suffix;
}
/* The value in the units the reader sees above, so the calculation panel and the
   result panel never disagree. loose=true keeps the extra digits that make a failing
   self-check row readable. */
function DISPLAY(id, x, loose){
  var f = SPEC.fmt[id];
  if(!isFinite(x)) return "check inputs";
  if(!f) return LOOSE(x);
  var y = x * f.scale, neg = y < 0;
  var body = loose ? LOOSE(Math.abs(y)) : NUMFMT(Math.abs(y), f.decimals);
  return (neg ? "-" : "") + f.prefix + body + f.suffix;
}
var BYID = {}, STATE = {};
for(var _i = 0; _i < SPEC.inputs.length; _i++){
  BYID[SPEC.inputs[_i].id] = SPEC.inputs[_i];
  STATE[SPEC.inputs[_i].id] = DEFAULTS[SPEC.inputs[_i].id];
}
function ABSORB(el){
  var id = el.getAttribute("data-id"), s = BYID[id];
  if(!s) return;
  if(s.type === "toggle"){ STATE[id] = el.checked ? s.true_value : s.false_value; }
  else {
    var val = parseFloat(el.value);
    STATE[id] = isNaN(val) ? null : val;
  }
}
function READ(){
  var vals = {}, warn = {};
  for(var i = 0; i < SPEC.inputs.length; i++){
    var s = SPEC.inputs[i], val = STATE[s.id];
    if(val === null || val === undefined || !isFinite(val)){
      val = DEFAULTS[s.id];
      warn[s.id] = "Not a number. Using the default, " + LOOSE(val) + ".";
    } else if(s.type === "number" || s.type === "slider"){
      /* An input declared with decimals 0 and a whole step says this quantity has
         no part values -- which is what lets the spec skip a part_period
         declaration. The slider honours that; the typed mirror did not, because
         it parses whatever is in the box. So 5.5 years reached a compounding
         formula with no convention stated anywhere on the page, and the escape
         hatch documented in spec-format.md was not one. Snapping here is what
         makes the declaration true.
         It warns rather than snapping quietly: a number that changes under the
         reader without a sentence is the failure this tool exists to avoid. */
      var msgs = [];
      var st = (s.step === null || s.step === undefined) ? 1 : s.step;
      if(Number(s.decimals) === 0 && isFinite(st) && st > 0 && st === Math.round(st)){
        /* Snap to a whole number, which is what the declaration says and all the
           part_period escape hatch needs. It used to snap to the slider's step grid
           as well, so 103 guests on a step-5 slider was read as 105 -- a figure the
           reader never typed -- under the advice "type a whole number to control it
           exactly", which 103 already was and no whole number off the grid could
           satisfy. */
        var snapped = Math.round(val);
        if(snapped !== val){
          msgs.push("This tool counts in whole units, so " + LOOSE(val) +
                    " was read as " + LOOSE(snapped) +
                    ". Type a whole number to control it exactly.");
          val = snapped;
        }
      }
      if(s.min !== null && s.min !== undefined && val < s.min){
        msgs.push("Below the range you called realistic (" + LOOSE(s.min) +
                  "). The answer still uses the number you typed.");
      } else if(s.max !== null && s.max !== undefined && val > s.max){
        msgs.push("Above the range you called realistic (" + LOOSE(s.max) +
                  "). The answer still uses the number you typed.");
      }
      if(msgs.length) warn[s.id] = msgs.join(" ");
    }
    vals[s.id] = val;
  }
  return {vals: vals, warn: warn};
}
function TRACE(id, v){
  var toks = SPEC.traces[id], out = "";
  for(var i = 0; i < toks.length; i++){
    out += (toks[i].t !== undefined) ? toks[i].t : LOOSE(v[toks[i].n]);
  }
  var f = SPEC.fmt[id];
  var tail = LOOSE(v[id]);
  if(f && (f.scale !== 1 || f.prefix || f.suffix)){
    tail = tail + ", shown above as " + DISPLAY(id, v[id]);
  }
  return "= " + out + "  =  " + tail;
}
function RENDER(){
  var r = READ(), v = COMPUTE(r.vals), lines = [];
  /* Paint the headline number before anything else. If a later line throws, the
     reader sees an answer rather than a page of em-dashes with no explanation. */
  for(var p = 0; p < SPEC.outputs.length; p++){
    if(SPEC.outputs[p].id === SPEC.primary){
      document.getElementById("o_" + SPEC.primary).textContent =
        FMTOUT(SPEC.outputs[p], v[SPEC.primary]);
    }
  }
  for(var i = 0; i < SPEC.outputs.length; i++){
    var o = SPEC.outputs[i];
    document.getElementById("o_" + o.id).textContent = FMTOUT(o, v[o.id]);
    lines.push(o.label + ": " + FMTOUT(o, v[o.id]));
  }
  for(var j = 0; j < SPEC.steps.length; j++){
    var sid = SPEC.steps[j];
    document.getElementById("t_" + sid).textContent = TRACE(sid, v);
  }
  for(var k = 0; k < SPEC.inputs.length; k++){
    var s = SPEC.inputs[k];
    document.getElementById("w_" + s.id).textContent = r.warn[s.id] || "";
    if(s.type === "slider"){
      var mirror = document.getElementById("n_" + s.id);
      var range = document.getElementById("f_" + s.id);
      if(document.activeElement !== mirror) mirror.value = r.vals[s.id];
      if(document.activeElement !== range) range.value = r.vals[s.id];
    }
  }
  /* Sentences that quote a live value. A sentence that names a rate the reader
     can move is only true while it is kept in step with the control, and the
     printed copy has to carry the values it was printed at. */
  for(var L = 0; L < SPEC.live.length; L++){
    var lv = SPEC.live[L];
    document.getElementById(lv.el).textContent = DISPLAY(lv.id, v[lv.id]);
  }
  var inlines = [];
  for(var q = 0; q < SPEC.inputs.length; q++){
    inlines.push(SPEC.inputs[q].label + ": " + LOOSE(r.vals[SPEC.inputs[q].id]));
  }
  document.getElementById("summary").textContent =
    inlines.join("\\n") + "\\n----\\n" + lines.join("\\n");
}
function DRAWCHECK(){
  var rows = SELFCHECK(), bad = 0, h = "";
  h += "<table><thead><tr><th>Check</th><th>Output</th><th>Expected</th>";
  h += "<th>This tool</th><th>Verdict</th></tr></thead><tbody>";
  for(var i = 0; i < rows.length; i++){
    var r = rows[i];
    if(!r.pass) bad++;
    h += "<tr><td>" + ESC(r.test);
    /* The recipient is told to look for one check that is not a re-run of the
       arithmetic it is checking. Say which one it is, on the page, in words. */
    if(r.inv) h += "<span class='checkinv'>Holds whatever the inputs are: " + ESC(r.inv) + "</span>";
    h += "</td><td>" + ESC(r.label) + "</td>";
    h += "<td class='num'>" + DISPLAY(r.output, r.expect, true) + "</td>";
    h += "<td class='num'>" + DISPLAY(r.output, r.got, true) + "</td>";
    h += "<td class='verdict " + (r.pass ? "ok'>PASS" : "bad'>FAIL") + "</td></tr>";
  }
  h += "</tbody></table>";
  document.getElementById("checktable").innerHTML = h;
  var st = document.getElementById("status");
  st.textContent = bad === 0
    ? ("Self-check: all " + rows.length + " checks pass.")
    : ("Self-check: " + bad + " of " + rows.length + " checks FAIL. Do not rely on this tool.");
  st.className = "status " + (bad === 0 ? "ok" : "bad");
  if(bad > 0) document.getElementById("checktable").hidden = false;
}
function ESC(s){
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
function ONEDIT(e){
  if(e.target && e.target.getAttribute && e.target.getAttribute("data-id")){
    ABSORB(e.target);
    RENDER();
  }
}
document.addEventListener("input", ONEDIT);
document.addEventListener("change", ONEDIT);
document.getElementById("resetbtn").addEventListener("click", function(){
  for(var i = 0; i < SPEC.inputs.length; i++){
    var s = SPEC.inputs[i], el = document.getElementById("f_" + s.id);
    STATE[s.id] = DEFAULTS[s.id];
    if(s.type === "toggle") el.checked = !!s.default_on;
    else el.value = DEFAULTS[s.id];
    if(s.type === "slider") document.getElementById("n_" + s.id).value = DEFAULTS[s.id];
  }
  RENDER();
});
document.getElementById("checkbtn").addEventListener("click", function(){
  var t = document.getElementById("checktable");
  t.hidden = !t.hidden;
  this.textContent = t.hidden ? "Show the checks" : "Hide the checks";
});
document.getElementById("themebtn").addEventListener("click", function(){
  var el = document.documentElement, cur = el.getAttribute("data-theme");
  var dark = cur ? cur === "dark"
    : (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  el.setAttribute("data-theme", dark ? "light" : "dark");
});
RENDER();
DRAWCHECK();
</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# example spec, verification, CLI
# --------------------------------------------------------------------------

EXAMPLE_SPEC = {
    "title": "Hourly rate needed to hit a target year",
    "subtitle": "What you have to charge, after unbillable time and costs, to end the "
                "year with the take-home you actually want.",
    "eyebrow": "Interactive tool",
    "formula_source": "Stated by the user in the session of 2026-08-06 and confirmed "
                      "in plain language before this tool was built.",
    "currency_symbol": "$",
    "inputs": [
        {"id": "target_take_home", "label": "Take-home you want for the year",
         "type": "number", "unit": "currency", "default": 240000, "min": 20000,
         "max": 5000000, "decimals": 0,
         "help": "After business costs, before personal income tax."},
        {"id": "fixed_costs", "label": "Business costs for the year", "type": "number",
         "unit": "currency", "default": 60000, "min": 0, "max": 2000000, "decimals": 0},
        {"id": "weeks_worked", "label": "Weeks worked in the year", "type": "slider",
         "unit": "weeks", "default": 46, "min": 30, "max": 52, "step": 1, "decimals": 0},
        {"id": "hours_per_week", "label": "Hours available each week", "type": "slider",
         "unit": "hours", "default": 40, "min": 10, "max": 70, "step": 1, "decimals": 0},
        {"id": "billable_share", "label": "Share of those hours that are billable",
         "type": "slider", "unit": "%", "default": 60, "min": 10, "max": 100,
         "step": 1, "decimals": 0,
         "help": "Admin, sales and rework are not billable."},
        {"id": "collection_rate", "label": "Share of invoiced work actually collected",
         "type": "slider", "unit": "%", "default": 97, "min": 50, "max": 100,
         "step": 1, "decimals": 0}
    ],
    "intermediates": [
        {"id": "billable_hours", "label": "Billable hours in the year",
         "formula": "weeks_worked * hours_per_week * billable_share / 100",
         "plain": "Weeks worked, times hours available each week, times the billable share."}
    ],
    "outputs": [
        {"id": "required_rate", "label": "Rate you need to charge", "primary": True,
         "format": "currency", "decimals": 0,
         "formula": "(target_take_home + fixed_costs) / (billable_hours * collection_rate / 100)",
         "plain": "Everything you need to bring in, divided by the billable hours you "
                  "will actually collect on.",
         "note": "Per billable hour, before personal income tax."},
        {"id": "billable_hours_out", "label": "Billable hours you can invoice",
         "format": "integer", "formula": "billable_hours",
         "plain": "The hours you can actually invoice, carried down from the step above."},
        {"id": "revenue_needed", "label": "Revenue you have to invoice",
         "format": "currency", "decimals": 0,
         "formula": "(target_take_home + fixed_costs) / (collection_rate / 100)",
         "plain": "Take-home plus costs, grossed up for the share you never collect."},
        # Exposed so the invariant below has something on screen to assert: at full
        # collection this has to be zero, whatever the target, the costs or the hours.
        {"id": "uncollected", "label": "Revenue you invoice but never collect",
         "format": "currency", "decimals": 0,
         "formula": "revenue_needed - target_take_home - fixed_costs",
         "plain": "What the collection rate costs you: the gap between what you have "
                  "to invoice and what you have to end up with."}
    ],
    "limitations": [
        "Personal income tax. The take-home figure here is before it.",
        "Timing. It assumes the year's work is spread evenly and says nothing about cash flow.",
        "Whether the market will pay this rate. It answers what you need, not what you can get.",
        "Price changes during the year, discounts, and work written off after invoicing "
        "beyond the collection rate."
    ],
    "tests": [
        {"name": "Round numbers", "tolerance": 0.5,
         "inputs": {"target_take_home": 240000, "fixed_costs": 60000, "weeks_worked": 50,
                    "hours_per_week": 40, "billable_share": 50, "collection_rate": 100},
         "expect": {"billable_hours_out": 1000, "required_rate": 300,
                    "revenue_needed": 300000}},
        {"name": "Collection loss raises the rate", "tolerance": 0.5,
         "inputs": {"target_take_home": 240000, "fixed_costs": 60000, "weeks_worked": 50,
                    "hours_per_week": 40, "billable_share": 50, "collection_rate": 50},
         "expect": {"required_rate": 600, "revenue_needed": 600000}},
        {"name": "Fewer billable hours, same target", "tolerance": 0.5,
         "inputs": {"target_take_home": 100000, "fixed_costs": 0, "weeks_worked": 40,
                    "hours_per_week": 25, "billable_share": 50, "collection_rate": 100},
         "expect": {"billable_hours_out": 500, "required_rate": 200}},
        {"name": "Collect everything and nothing is written off", "tolerance": 0.5,
         "invariant": "At a 100 percent collection rate you invoice exactly what you "
                      "need, so nothing is written off - whatever the target, the "
                      "costs, the weeks or the billable share.",
         "inputs": {"collection_rate": 100}, "expect": {"uncollected": 0}}
    ]
}


# Used only by --verify: exercises every input type, an intermediate, a rounding
# function, a conditional and all eight output formats.
_FIXTURE_ALLTYPES = {
    "title": "Every input type",
    "formula_source": "Fixture stated by the build script's own --verify mode on 2026-08-19.",
    "inputs": [
        {"id": "units", "label": "Units", "type": "number", "default": 240,
         "min": 0, "max": 10000, "decimals": 0},
        {"id": "price", "label": "Price each", "type": "slider", "unit": "currency",
         "default": 25, "min": 1, "max": 100, "step": 1, "decimals": 0},
        {"id": "tier", "label": "Discount tier", "type": "select", "default": 10,
         "options": [{"label": "None", "value": 0}, {"label": "Ten percent", "value": 10},
                     {"label": "Twenty percent", "value": 20}]},
        {"id": "rush", "label": "Rush handling", "type": "toggle", "default": True,
         "true_value": 150, "false_value": 0},
    ],
    "intermediates": [
        {"id": "gross", "label": "Gross", "formula": "units * price",
         "plain": "Units times price."}
    ],
    "outputs": [
        {"id": "net", "label": "Net", "primary": True, "format": "currency", "decimals": 2,
         "formula": "gross * (1 - tier / 100) + rush",
         "plain": "Gross less the tier discount, plus rush handling."},
        {"id": "boxes", "label": "Boxes", "format": "integer",
         "formula": "ceil(units / 24)", "plain": "Units per box of 24, rounded up."},
        {"id": "disc", "label": "Discount", "format": "percent", "decimals": 1,
         "formula": "tier", "plain": "The tier, straight through."},
        {"id": "share", "label": "Rush share", "format": "percent_of_1", "decimals": 2,
         "formula": "rush / max(1, gross)", "plain": "Rush handling over gross."},
        {"id": "mult", "label": "Multiple", "format": "multiple",
         "formula": "gross / max(1, rush)", "plain": "Gross over rush handling."},
        {"id": "cycle", "label": "Cycle", "format": "months",
         "formula": "12 if units > 100 else 6", "plain": "Twelve months above 100 units."},
        {"id": "life", "label": "Life", "format": "years", "formula": "units / 120",
         "plain": "Units over 120."},
        {"id": "plainnum", "label": "Plain", "format": "number",
         "formula": "round(gross / units, 2)", "plain": "Gross per unit, rounded."},
    ],
    "limitations": ["This fixture exists only to test the builder."],
    "tests": [
        {"name": "Defaults", "tolerance": 0.001,
         "inputs": {}, "expect": {"net": 5550, "boxes": 10, "cycle": 12, "life": 2,
                                  "plainnum": 25, "disc": 10}},
        {"name": "No discount, no rush", "tolerance": 0.001,
         "inputs": {"units": 100, "price": 10, "tier": 0, "rush": 0},
         "expect": {"net": 1000, "boxes": 5, "cycle": 6, "mult": 1000}},
        {"name": "Rush handling switched off", "tolerance": 0.00005,
         "invariant": "With rush handling off, rush is zero percent of the order, "
                      "whatever the units, the price or the tier.",
         "inputs": {"rush": 0}, "expect": {"share": 0}},
    ],
}


# Used only by --verify: the numeric edge cases that used to ship silently wrong.
# A fee tier below a millionth, a percentage the display rescales by 100, and an
# output that is negative at the defaults.
_FIXTURE_EDGES = {
    "title": "Fee, margin and a loss",
    "formula_source": "Fixture stated by the build script's own --verify mode on 2026-08-19.",
    "inputs": [
        {"id": "aum", "label": "Assets under management", "type": "number",
         "unit": "currency", "default": 1000000000, "min": 0, "max": 1000000000000,
         "decimals": 0},
        {"id": "fee_rate", "label": "Fee tier", "type": "select", "default": 0.0000025,
         "options": [{"label": "2.5 bps", "value": 0.00025},
                     {"label": "0.25 bps", "value": 0.0000025},
                     {"label": "0.025 bps", "value": 0.00000025}]},
        {"id": "cost", "label": "Cost of running the mandate", "type": "number",
         "unit": "currency", "default": 5000, "min": 0, "max": 1000000, "decimals": 2,
         "step": 0.01},
    ],
    "intermediates": [
        {"id": "fee", "label": "Fee earned", "formula": "aum * fee_rate",
         "plain": "Assets times the tier."}
    ],
    "outputs": [
        {"id": "fee_out", "label": "Annual fee", "primary": True, "format": "currency",
         "decimals": 2, "formula": "fee", "plain": "What the client pays."},
        {"id": "margin", "label": "Margin on the mandate", "format": "currency",
         "decimals": 2, "formula": "fee - cost",
         "plain": "The fee less what it costs to run. Negative here on purpose."},
        {"id": "share", "label": "Fee as a share of assets", "format": "percent_of_1",
         "decimals": 6, "formula": "fee / max(1, aum)",
         "plain": "The fee over the assets, shown as a percentage."},
    ],
    "limitations": ["This fixture exists only to test the builder."],
    "tests": [
        {"name": "Default tier", "tolerance": 0.001, "inputs": {},
         "expect": {"fee_out": 2500, "margin": -2500}},
        {"name": "The cheapest tier is not free", "tolerance": 0.001,
         "inputs": {"fee_rate": 0.00000025}, "expect": {"fee_out": 250}},
        {"name": "No assets, no fee", "tolerance": 0.001,
         "invariant": "With nothing under management the fee is zero on every tier.",
         "inputs": {"aum": 0}, "expect": {"fee_out": 0}},
    ],
}


# Used only by --verify: the case that shipped a file whose words contradicted it.
# A subtitle that quoted two live sliders as though they were fixed terms, and a
# compounding claim the arithmetic was not honouring. Both are now structural:
# the sentences carry {placeholders} that move with the controls, and the
# convention beside the power is written by the builder from the formula.
_FIXTURE_PROSE = {
    "title": "Preferred return owed on a commitment",
    "subtitle": "What the {rate}% preferred return comes to over {years} years, "
                "compounded as this file actually compounds it.",
    "formula_source": "Fixture stated by the build script's own --verify mode on 2026-08-19.",
    "inputs": [
        {"id": "principal", "label": "Capital contributed", "type": "number",
         "unit": "currency", "default": 100000000, "min": 0, "max": 400000000,
         "decimals": 0},
        {"id": "rate", "label": "Preferred return rate", "type": "slider", "unit": "%",
         "default": 8, "min": 0, "max": 12, "step": 0.25, "decimals": 2,
         "help": "A quarter point here is {tiny} of the commitment per basis point."},
        {"id": "years", "label": "Years outstanding", "type": "slider", "unit": "years",
         "default": 5, "min": 0, "max": 15, "step": 0.25, "decimals": 2},
    ],
    "intermediates": [
        {"id": "tiny", "label": "Rate as a fraction of a basis point",
         "formula": "rate / 4000000", "plain": "A deliberately small number."},
        {"id": "tinier", "label": "Rate scaled far down",
         "formula": "rate / 40000000000", "plain": "A deliberately tiny number."},
        {"id": "grown", "label": "Commitment grown at the preferred return",
         "formula": "principal * (1 + rate / 100) ** years",
         "plain": "The commitment compounded at the preferred return over the period.",
         "part_period": "fractional"},
    ],
    "outputs": [
        {"id": "pref", "label": "Preferred return owed", "primary": True,
         "format": "currency", "decimals": 0, "formula": "grown - principal",
         "plain": "The growth, less the capital itself.",
         "note": "On a commitment of {principal}, before any carry."},
    ],
    "limitations": [
        "This fixture exists only to test the builder. It grows {principal} to "
        "{pref_check} and nothing else.",
        "The smallest quantity it carries is {tinier}.",
    ],
    "tests": [
        {"name": "A zero rate owes nothing", "tolerance": 0.01,
         "invariant": "At a zero preferred return nothing is owed, whatever the "
                      "commitment or the period.",
         "inputs": {"rate": 0}, "expect": {"pref": 0}},
        {"name": "Ten percent over one year", "tolerance": 0.01,
         "inputs": {"principal": 100, "rate": 10, "years": 1}, "expect": {"pref": 10}},
    ],
}
_FIXTURE_PROSE["outputs"].append(
    {"id": "pref_check", "label": "Total paid out", "format": "currency",
     "decimals": 0, "formula": "grown",
     "plain": "Capital and preferred return together."})


def build(spec_dict, out_path):
    m = validate(spec_dict)
    page = build_html(m)
    out = Path(out_path)
    if out.is_dir():
        raise SpecError("output path %s is a directory, give a filename" % out)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8")
    except OSError as exc:
        raise SpecError("cannot write %s (%s)" % (out, exc))
    return m, out


def _check_out_path(spec_path, out_path):
    """Refuse an --out that would write the page over a spec file.

    The spec is the only editable form of a built tool, and SKILL.md now tells you
    to keep it beside the finished file with the same stem - event-budget.spec.json
    next to event-budget.html. That is the right place for it, and it puts the two
    paths one word apart, so an --out naming the spec is a plausible slip. The
    builder would write HTML over it without a word, and the tool would be
    un-editable from that moment on: nothing else in the package can reconstruct a
    spec from a built page.
    """
    out = Path(out_path)
    suggestion = out.parent / ((out.name.split(".", 1)[0] or "tool") + ".html")
    try:
        same = out.exists() and Path(spec_path).samefile(out)
    except OSError:
        same = False
    if same:
        raise SpecError(
            "--out points at the spec file itself (%s). Writing the page there would "
            "overwrite the only editable form of this tool with its own output, and "
            "nothing here can rebuild a spec from a built page. Give --out the HTML "
            "path instead: --out %s" % (out, suggestion))
    if out.suffix.lower() == ".json":
        raise SpecError(
            "--out ends in .json (%s), and this builder writes HTML. That path is a "
            "spec file's name; writing the page there destroys whatever spec is at "
            "it. Give --out the HTML path instead: --out %s" % (out, suggestion))


def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return (s or "tool")[:60]


# ---- verification ---------------------------------------------------------

FORBIDDEN_PATTERNS = [
    ("http://", "an http link"),
    ("https://", "an https link"),
    ("localStorage", "localStorage"),
    ("sessionStorage", "sessionStorage"),
    ("indexedDB", "indexedDB"),
    ("document.cookie", "cookies"),
    ("XMLHttpRequest", "XMLHttpRequest"),
    ("fetch(", "fetch()"),
    ("eval(", "eval()"),
    ("new Function", "new Function()"),
    ("@import", "a CSS import"),
    ("<script src", "an external script tag"),
    ("<img", "an image tag (images cannot be external in a portable file)"),
    ("<iframe", "an iframe"),
    ("<link", "a link tag"),
    ("googleapis", "a Google font or API host"),
    ("cdn.", "a CDN host"),
]


_DOM_SHIM = """
var ELS = {};
__ELEMENTS__.forEach(function(s){
  ELS[s.id] = {
    id: s.id, value: s.value, checked: !!s.checked, textContent: "", innerHTML: "",
    hidden: true, className: "",
    getAttribute: function(k){ return k === "data-id" ? s.dataId : null; },
    setAttribute: function(){}, addEventListener: function(){},
    classList: { contains: function(){ return false; } }
  };
});
var MISSING = [];
var document = {
  getElementById: function(i){
    if(!ELS[i]){ MISSING.push(i); throw new Error("the page refers to a missing element: " + i); }
    return ELS[i];
  },
  addEventListener: function(){},
  activeElement: null,
  documentElement: { getAttribute: function(){ return null; }, setAttribute: function(){} }
};
var window = { matchMedia: function(){ return { matches: false }; }, print: function(){} };
"""


def _lxml():
    """One guarded import for every place --verify parses the built page."""
    try:
        from lxml import html as lhtml
    except ImportError:
        raise SpecError("--verify needs lxml to inspect the built page. It is "
                        "preinstalled in the Cowork VM; elsewhere install it with: "
                        "python3 -m pip install lxml")
    return lhtml


def _element_inventory(text):
    """Every element the page script may look up, read out of the built HTML."""
    doc = _lxml().fromstring(text)
    seen, dupes, els = set(), [], []
    for el in doc.iter():
        eid = el.get("id")
        if not eid:
            continue
        if eid in seen:
            dupes.append(eid)
        seen.add(eid)
        els.append({"id": eid, "value": el.get("value", ""),
                    "checked": el.get("checked") is not None,
                    "dataId": el.get("data-id")})
    labels = [(el.get("for"), el.tag) for el in doc.iter("label") if el.get("for")]
    orphans = [f for f, _t in labels if f not in seen]
    return els, dupes, orphans


def _display_number(shown, prefix, suffix):
    """Read a number back out of exactly what the page printed, sign outside the
    currency symbol."""
    t = str(shown).strip()
    sign = 1.0
    if t.startswith("-"):
        sign, t = -1.0, t[1:]
    if prefix and t.startswith(prefix):
        t = t[len(prefix):]
    if suffix and t.endswith(suffix):
        t = t[:-len(suffix)]
    return sign * float(t.replace(",", "").strip())


def _attr_roundtrip(text, m, tag):
    """Every number the page carries in an HTML attribute must be the number the
    spec gave, exactly. This is the check that catches a 0.25 basis-point fee tier
    being rounded to value="0" and shipping a calculator that charges nothing."""
    failures = []
    doc = _lxml().fromstring(text)
    by_id = {inp["id"]: inp for inp in m["inputs"]}
    for el in doc.iter():
        did = el.get("data-id")
        if not did or did not in by_id:
            continue
        inp = by_id[did]
        if inp["type"] == "toggle":
            continue
        if inp["type"] == "select":
            want = [o["value"] for o in inp["options"]]
            got, sel = [], []
            for opt in el.iter("option"):
                raw = opt.get("value")
                try:
                    got.append(float(raw))
                except (TypeError, ValueError):
                    failures.append("%s: option value %r on '%s' is not a number"
                                    % (tag, raw, did))
                    continue
                if opt.get("selected") is not None:
                    sel.append(float(raw))
            if got != want:
                failures.append("%s: the option values written for '%s' are %r, the "
                                "spec said %r" % (tag, did, got, want))
            if sel != [inp["default_value"]]:
                failures.append("%s: the pre-selected option for '%s' is %r, the "
                                "default is %r" % (tag, did, sel, inp["default_value"]))
            continue
        checks = [("value", inp["default_value"]),
                  ("min", inp.get("min")), ("max", inp.get("max")),
                  ("step", inp["step"] or _step_for(inp["decimals"]))]
        for attr, want in checks:
            raw = el.get(attr)
            if want is None:
                continue
            if raw is None:
                if attr in ("min", "max"):
                    continue
                failures.append("%s: '%s' has no %s attribute" % (tag, did, attr))
                continue
            try:
                got = float(raw)
            except ValueError:
                failures.append("%s: %s=%r on '%s' is not a number a browser can read"
                                % (tag, attr, raw, did))
                continue
            if got != float(want):
                failures.append(
                    "%s: '%s' %s is written as %r, which reads back as %r, but the "
                    "spec said %r. A number rounded on its way into the page ships a "
                    "tool that is wrong the moment anyone touches it"
                    % (tag, did, attr, raw, got, float(want)))
            if attr == "step" and got <= 0:
                failures.append("%s: '%s' has step=%r, which is invalid HTML; browsers "
                                "fall back to step=1 and mark the field invalid"
                                % (tag, did, raw))
    return failures


def _live_entries(text):
    """The substitution table the built page carries in its own SPEC."""
    mo = re.search(r"var SPEC = (\{.*?\});\n", text, re.S)
    if not mo:
        return []
    return json.loads(mo.group(1)).get("live", [])


def _select_options(text, data_id):
    doc = _lxml().fromstring(text)
    for el in doc.iter("select"):
        if el.get("data-id") == data_id:
            return [(o.get("value"), (o.text or "").strip()) for o in el.iter("option")]
    return []


def _whole_step_probe(node, tmp, text, m, tag):
    """Type a fraction into a control declared whole and see what the page uses.

    spec-format.md offers "step 1, decimals 0" as the way to avoid declaring a
    compounding convention: no part periods, nothing to declare. That was only true of
    the slider track. The number box beside it did parseFloat on whatever was in it, so
    5.5 reached the formula, produced a fractional exponent, and printed no convention
    anywhere -- the documented escape hatch was a hole. A presence check on the source
    would not have caught it; this types the number and reads back what was used.
    """
    failures = []
    # `f_<id>` is the control itself for every numeric type; the `n_` mirror exists only
    # beside a slider. Using the field that always exists keeps this probe honest on
    # plain number boxes too, which have the same hole.
    whole = [i for i in m["inputs"]
             if i["type"] in ("number", "slider") and int(i.get("decimals") or 0) == 0
             and (i.get("step") in (None, 1) or float(i.get("step") or 1).is_integer())]
    if not whole:
        return failures
    s = whole[0]
    script = re.search(r"<script>(.*?)</scr" + "ipt>", text, re.S)
    if not script:
        return ["%s: no script block found in the output" % tag]
    els, _dupes, _orphans = _element_inventory(text)
    runner = tmp / ("whole_%s.js" % tag)
    runner.write_text(
        _DOM_SHIM.replace("__ELEMENTS__", _jsonjs(els))
        + script.group(1)
        + ('\nvar el = document.getElementById("f_%s");\n' % s["id"])
        + ('el.value = "%s";\n' % (float(s["default_value"]) + 0.5))
        + ('el.getAttribute = function(a){ return a === "data-id" ? "%s" : null; };\n' % s["id"])
        + 'ABSORB(el);\nvar r = READ();\n'
        + ('console.log(JSON.stringify({used: r.vals["%s"], warn: r.warn["%s"] || ""}));\n'
           % (s["id"], s["id"])),
        encoding="utf-8")
    proc = subprocess.run([node, str(runner)], capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        return ["%s: the whole-step probe could not run: %s"
                % (tag, (proc.stderr.strip().splitlines() or ["unknown"])[-1])]
    res = json.loads(proc.stdout)
    if float(res["used"]) != int(float(res["used"])):
        failures.append(
            "%s: '%s' is declared decimals 0 with a whole step, but typing %s into its "
            "number box put %s into the arithmetic. A control declared whole has to be "
            "whole wherever the value can be entered, or the part_period declaration it "
            "excuses is not excused at all."
            % (tag, s["id"], float(s["default_value"]) + 0.5, res["used"]))
    if not res["warn"]:
        failures.append(
            "%s: '%s' snapped a typed fraction to a whole number and said nothing. A "
            "figure that changes under the reader without a sentence is the failure this "
            "tool exists to prevent." % (tag, s["id"]))
    return failures


def _dom_probe(node, tmp, text, m, tag):
    """Run the page's own script against a DOM shim and check what it DISPLAYS.

    Presence checks are not enough. Everything here reads the rendered string back
    and compares it with Python, at the defaults and again after a control is moved.
    """
    failures = _attr_roundtrip(text, m, tag)
    els, dupes, orphans = _element_inventory(text)
    if dupes:
        failures.append("%s: duplicate element ids in the output: %s" % (tag, sorted(set(dupes))))
    if orphans:
        failures.append("%s: label points at a control that does not exist: %s" % (tag, orphans))

    script = re.search(r"<script>(.*?)</scr" + "ipt>", text, re.S)
    if not script:
        failures.append("%s: no script block found in the output" % tag)
        return failures

    primary = [o for o in m["outputs"] if o["primary"]][0]

    # --- poke 1: type into a slider mirror, else a number field
    poke = None
    for inp in m["inputs"]:
        if inp["type"] == "slider":
            poke = (inp, "n_" + inp["id"])
            break
    if poke is None:
        for inp in m["inputs"]:
            if inp["type"] == "number":
                poke = (inp, "f_" + inp["id"])
                break
    probe_js, expect_poke = "", None
    live_env = dict(m["defaults"])
    if poke:
        inp, elid = poke
        newval = inp["default_value"] + (inp["step"] or 1) * 3
        if inp.get("max") is not None:
            newval = min(newval, inp["max"])
        if newval == inp["default_value"]:
            newval = inp["default_value"] - (inp["step"] or 1)
        live_env[inp["id"]] = newval
        expect_poke = compute(m["order"], dict(live_env))[primary["id"]]
        probe_js = ('ELS["%s"].value = "%s"; ONEDIT({target: ELS["%s"]});\n'
                    'var after = ELS["o_%s"].textContent;\n'
                    % (elid, _attr(newval), elid, primary["id"]))
    else:
        probe_js = 'var after = ELS["o_%s"].textContent;\n' % primary["id"]

    # --- poke 2: re-pick every option of the first dropdown, using the exact
    # attribute string the browser would hand back. This is where a rounded
    # option value turns a live tool into a wrong one.
    sel_js, sel_expect = "", []
    sel_input = next((i for i in m["inputs"] if i["type"] == "select"), None)
    if sel_input:
        elid = "f_" + sel_input["id"]
        for raw, _lab in _select_options(text, sel_input["id"]):
            env = dict(live_env)
            try:
                env[sel_input["id"]] = float(raw)
            except (TypeError, ValueError):
                continue
            sel_expect.append(compute(m["order"], env)[primary["id"]])
            sel_js += ('ELS["%s"].value = %s; ONEDIT({target: ELS["%s"]}); '
                       'PICKED.push(ELS["o_%s"].textContent);\n'
                       % (elid, json.dumps(raw), elid, primary["id"]))

    traces_js = "{" + ", ".join(
        '%s: ELS["t_%s"].textContent' % (json.dumps(oid), oid)
        for _k, oid, _l, _n, _t, _p, _r in m["order"]) + "}"
    outs_js = "{" + ", ".join(
        '%s: ELS["o_%s"].textContent' % (json.dumps(o["id"]), o["id"])
        for o in m["outputs"]) + "}"

    # Every sentence that quotes a live value, read before and after the poke.
    grab_live = ('var G = function(){ var o = {}; for(var _L = 0; _L < SPEC.live.length; '
                 '_L++){ o[SPEC.live[_L].el] = ELS[SPEC.live[_L].el].textContent; } '
                 'return o; };\n')

    runner = tmp / ("probe_%s.js" % tag)
    runner.write_text(
        _DOM_SHIM.replace("__ELEMENTS__", _jsonjs(els))
        + script.group(1)
        + '\nvar PICKED = [];\n'
        + grab_live
        + 'var live0 = G();\n'
        + 'var before = ELS["o_%s"].textContent;\n' % primary["id"]
        + 'var status = ELS["status"].textContent;\n'
        + 'var outs = %s;\n' % outs_js
        + 'var traces = %s;\n' % traces_js
        + 'var table = ELS["checktable"].innerHTML;\n'
        + probe_js
        + 'var live1 = G();\n'
        + sel_js
        + 'console.log(JSON.stringify({before: before, status: status, outs: outs, '
          'traces: traces, table: table, picked: PICKED, after: after, '
          'live0: live0, live1: live1, '
          'summary: ELS["summary"].textContent, '
          'trace: ELS["t_%s"].textContent}));\n' % primary["id"],
        encoding="utf-8")
    proc = subprocess.run([node, str(runner)], capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        last = (proc.stderr.strip().splitlines() or ["unknown error"])[-1]
        failures.append("%s: the page script fails when executed: %s" % (tag, last))
        return failures

    res = json.loads(proc.stdout)

    # every output, not only the primary, must display what Python computes
    for o in m["outputs"]:
        want = m["default_env"][o["id"]] * o["scale"]
        tol = 0.51 * 10 ** (-o["decimals"])
        shown = res["outs"].get(o["id"], "")
        try:
            got = _display_number(shown, o["prefix"], o["suffix"])
        except ValueError:
            failures.append("%s: output '%s' displays %r, which is not a readable "
                            "number" % (tag, o["id"], shown))
            continue
        if abs(got - want) > tol:
            failures.append("%s: output '%s' displays %s at the defaults, the formula "
                            "gives %s" % (tag, o["id"], shown, _g(want)))
        if want < 0 and not shown.startswith("-"):
            failures.append("%s: negative output '%s' displays as %r; the minus sign "
                            "belongs outside the currency symbol" % (tag, o["id"], shown))

    # every step has a live trace, and a rescaled output states its displayed value
    by_out = {o["id"]: o for o in m["outputs"]}
    for _k, oid, _l, _n, _t, _p, _r in m["order"]:
        tr = res["traces"].get(oid, "")
        if not tr.startswith("=") or len(tr) < 5:
            failures.append("%s: the live calculation trace for '%s' is empty" % (tag, oid))
            continue
        o = by_out.get(oid)
        if o and o["scale"] != 1:
            shown = res["outs"].get(oid, "")
            if shown and shown not in tr:
                failures.append(
                    "%s: the calculation panel for '%s' ends at %r while the result "
                    "panel says %r. A reader who follows the arithmetic must land on "
                    "the number in large type." % (tag, oid, tr[-40:], shown))

    # ---- sentences that quote a live value
    # This is the check that would have caught a subtitle reading "the 8 percent
    # preferred return" over a slider set to 10: the words have to be written into
    # the file at the defaults, and they have to move when the control moves.
    doc = _lxml().fromstring(text)
    in_file = {el.get("id"): (el.text or "")
               for el in doc.iter("span") if (el.get("id") or "").startswith("lv_")}
    spec_live = _live_entries(text)
    if len(in_file) != len(spec_live):
        failures.append("%s: the page carries %d substituted values but its script "
                        "knows about %d" % (tag, len(in_file), len(spec_live)))
    for ent in spec_live:
        want_static = _live_text(m, ent["id"])
        if in_file.get(ent["el"]) != want_static:
            failures.append(
                "%s: the sentence quoting '%s' is written into the file as %r, but "
                "the value at the defaults is %r. A file whose words change the "
                "moment the script runs was printed wrong."
                % (tag, ent["id"], in_file.get(ent["el"]), want_static))
        if res["live0"].get(ent["el"]) != want_static:
            failures.append(
                "%s: after the page renders, the sentence quoting '%s' reads %r, "
                "the file says %r"
                % (tag, ent["id"], res["live0"].get(ent["el"]), want_static))
    if spec_live and poke:
        env_after = compute(m["order"], dict(live_env))
        moved = False
        for ent in spec_live:
            o = next((x for x in m["outputs"] if x["id"] == ent["id"]), None)
            want = _fmt_out(o, env_after[ent["id"]]) if o else _loose(env_after[ent["id"]])
            got = res["live1"].get(ent["el"])
            if got != want:
                failures.append(
                    "%s: after %s was moved, the sentence quoting '%s' reads %r; the "
                    "value is now %r. A sentence that does not follow its own control "
                    "is a claim about a calculation the page has stopped doing."
                    % (tag, poke[0]["label"], ent["id"], got, want))
            if got != res["live0"].get(ent["el"]):
                moved = True
        if not moved:
            failures.append("%s: no substituted value changed when %s was moved"
                            % (tag, poke[0]["label"]))

    if "all" not in res["status"] or "pass" not in res["status"]:
        failures.append("%s: self-check status line reads %r" % (tag, res["status"]))
    if "<table" not in res["table"] or "PASS" not in res["table"]:
        failures.append("%s: the self-check table was not drawn" % tag)

    tolp = 0.51 * 10 ** (-primary["decimals"])
    if expect_poke is not None:
        want2 = expect_poke * primary["scale"]
        try:
            got2 = _display_number(res["after"], primary["prefix"], primary["suffix"])
        except ValueError:
            got2 = float("nan")
        if not (abs(got2 - want2) <= tolp):
            failures.append("%s: typing a new value into %s displays %s, the formula "
                            "gives %s" % (tag, poke[1], res["after"], _g(want2)))
    for i, want3 in enumerate(sel_expect):
        shown = res["picked"][i] if i < len(res["picked"]) else ""
        try:
            got3 = _display_number(shown, primary["prefix"], primary["suffix"])
        except ValueError:
            got3 = float("nan")
        if not (abs(got3 - want3 * primary["scale"]) <= tolp):
            failures.append(
                "%s: picking dropdown option %d displays %r, the formula gives %s. "
                "The option value written into the page does not round-trip."
                % (tag, i + 1, shown, _g(want3 * primary["scale"])))
    return failures


def verify(verbose=True):
    def say(msg):
        if verbose:
            print(msg)

    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="make-me-a-tool-verify-"))
    try:
        # 1. build the fixture
        m, out = build(json.loads(json.dumps(EXAMPLE_SPEC)), tmp / "fixture.html")
        text = out.read_text(encoding="utf-8")
        say("PASS  built fixture tool (%d bytes)" % len(text))

        # 2. one file, nothing beside it
        siblings = [p.name for p in tmp.iterdir() if p.name != "fixture.html"]
        if siblings:
            failures.append("build produced extra files beside the html: %s" % siblings)
        else:
            say("PASS  single file, no sidecar assets")

        # 3. no external references, no browser storage, no eval
        hits = [why for pat, why in FORBIDDEN_PATTERNS if pat in text]
        if hits:
            failures.append("output contains " + "; ".join(hits))
        else:
            say("PASS  no external references, no browser storage, no eval")

        # 4. the formula is VISIBLE in the page, with content, not just a class name.
        # An earlier version asserted 'class="formula"' was present, which a renderer
        # emitting empty panels passed cleanly.
        body = text.split("<script>")[0]
        for _k, iid, _lab, node_ast, _t, _p, _r in m["order"]:
            if ('id="t_%s"' % iid) not in body:
                failures.append("step '%s' has no live calculation trace" % iid)
            frag = render_formula_html(pretty_tokens(node_ast), m["names"])
            if len(re.sub(r"<[^>]+>", "", frag).strip()) < 3:
                failures.append("the rendered formula for '%s' is blank" % iid)
            elif frag not in body:
                failures.append("the calculation for '%s' is not rendered in the page" % iid)
        for inp in m["inputs"]:
            if html.escape(inp["label"], quote=True) not in body:
                failures.append("input '%s' is not labelled in the page" % inp["id"])
        if not failures:
            say("PASS  every formula and every label rendered in the interface, in full")

        # 5. limitations and provenance present, compared in full, not truncated
        for lim in m["limitations"]:
            # Compared segment by segment, because a limitation may quote a live
            # value and that arrives in the page as a span, not as literal text.
            for seg in _BRACE_RE.split(lim)[::2]:
                if seg.strip() and html.escape(seg, quote=True) not in body:
                    failures.append("limitation not rendered in full: %s" % lim[:60])
                    break
        if html.escape(m["formula_source"], quote=True) not in body:
            failures.append("formula source is not stated in full in the output")
        else:
            say("PASS  limitations and formula source stated in the file, word for word")

        # 5b. the page is honest in viewers that will not run it, prints in dark mode,
        # and does not scroll sideways when the check table opens
        if "<noscript>" not in text or "scripting" not in text:
            failures.append("no <noscript> block: in a scripting-disabled viewer "
                            "(Outlook preview, protected view, Drive preview) every "
                            "answer shows as a dash with nothing to explain it")
        printblock = re.search(r"@media print\{(.*?)\n\}", text, re.S)
        if not printblock or "--panel:#fff" not in printblock.group(1):
            failures.append("the print stylesheet does not reset --panel, so anyone "
                            "whose OS is in dark mode prints black text on a dark box")
        elif "#checktable[hidden]" not in printblock.group(1):
            failures.append("the printed page hides the self-check evidence")
        elif "#checktable{overflow-x:auto" not in text:
            failures.append("the self-check table can push the page sideways on a phone")
        else:
            say("PASS  readable with scripting off, readable when printed from dark "
                "mode, no sideways scroll at 320px")

        # 5c. the accent reads at 4.5:1 in both modes, measured, whatever hue it is
        for probe_hex in ("#ffff00", "#00ff00", "#0000ff", "#ff0000", "#8a4b2a"):
            lt, dk = _accent(probe_hex)
            for cand, bg, mode in ((lt, LIGHT_PANEL, "light"), (dk, DARK_PANEL, "dark")):
                c = _contrast(cand, bg)
                if c < ACCENT_MIN_CONTRAST - 0.01:
                    failures.append("accent %s becomes %s in %s mode, which measures "
                                    "%.2f:1 against %s and is below the %.1f:1 the "
                                    "13px formula text needs"
                                    % (probe_hex, cand, mode, c, bg, ACCENT_MIN_CONTRAST))
        say("PASS  accent re-lit to a measured 4.5:1 in both modes across the spectrum")

        # 6. embedded tests are arithmetically correct, recomputed in Python
        embedded = re.search(r"var TESTS = (\[.*?\]);\nfunction COMPUTE", text, re.S)
        if not embedded:
            failures.append("embedded test cases not found in the output")
        else:
            tests = json.loads(embedded.group(1))
            if len(tests) != len(EXAMPLE_SPEC["tests"]):
                failures.append("embedded test count does not match the spec")
            n = 0
            for t in tests:
                env = compute(m["order"], t["inputs"])
                for c in t["checks"]:
                    n += 1
                    if abs(env[c["output"]] - c["expect"]) > t["tolerance"]:
                        failures.append("embedded check '%s'/%s is not arithmetically "
                                        "correct" % (t["name"], c["output"]))
            say("PASS  %d embedded checks recomputed in Python and correct" % n)

        # 7. run the embedded JavaScript for real. Node is not optional here: every
        # assertion that proves the ARTIFACT works is downstream of it, and a
        # verifier that reports OK when it tested nothing is worse than none.
        node = shutil.which("node")
        if not node:
            failures.append(
                "node is not on PATH, so the built page could not be executed. "
                "--verify cannot certify a tool without it; run --verify in the "
                "Cowork VM, where node 22 is preinstalled.")
        if node:
            block = re.search(r"/\*BEGIN_COMPUTE\*/(.*?)/\*END_COMPUTE\*/", text, re.S)
            if not block:
                failures.append("compute block markers missing from output")
            else:
                runner = tmp / "runner.js"
                runner.write_text(block.group(1) + """
var rows = SELFCHECK();
var bad = rows.filter(function(r){ return !r.pass; });
var v = COMPUTE(DEFAULTS);
console.log(JSON.stringify({n: rows.length, bad: bad, defaults: v}));
""", encoding="utf-8")
                proc = subprocess.run([node, str(runner)], capture_output=True,
                                      text=True, timeout=30)
                if proc.returncode != 0:
                    failures.append("the embedded JavaScript does not run: "
                                    + proc.stderr.strip().splitlines()[-1:][0]
                                    if proc.stderr.strip() else "unknown error")
                else:
                    res = json.loads(proc.stdout)
                    if res["bad"]:
                        failures.append("the tool's own self-check fails in the browser "
                                        "engine: %s" % res["bad"][0])
                    else:
                        say("PASS  %d checks pass when the embedded JavaScript is "
                            "actually executed" % res["n"])
                    drift = []
                    for key, pyval in m["default_env"].items():
                        jsval = res["defaults"].get(key)
                        if jsval is None or abs(jsval - pyval) > 1e-9 * max(1.0, abs(pyval)):
                            drift.append("%s: python %r, javascript %r" % (key, pyval, jsval))
                    if drift:
                        failures.append("python and javascript disagree: " + "; ".join(drift))
                    else:
                        say("PASS  python and javascript agree on every value at defaults")
            # 8. run the whole page script against a DOM shim and read what it displays
            probe = _dom_probe(node, tmp, text, m, "example")
            whole = _whole_step_probe(node, tmp, text, m, "example")
            probe += whole
            if not whole:
                say("PASS  a fraction typed into a control declared whole is snapped to a "
                    "whole number and the page says it did")
            m2, out2 = build(json.loads(json.dumps(_FIXTURE_ALLTYPES)), tmp / "types.html")
            text2 = out2.read_text(encoding="utf-8")
            probe += _dom_probe(node, tmp, text2, m2, "all-input-types")
            for tag, want in (("select", "<select"), ("toggle", 'type="checkbox"'),
                              ("slider", 'type="range"'), ("number", 'type="number"')):
                if want not in text2:
                    probe.append("all-input-types: no %s control was rendered" % tag)
            # sub-cent option values, a rescaled percentage and a negative result,
            # driven through the real page script
            m3, out3 = build(json.loads(json.dumps(_FIXTURE_EDGES)), tmp / "edges.html")
            text3 = out3.read_text(encoding="utf-8")
            probe += _dom_probe(node, tmp, text3, m3, "small-numbers-and-negatives")
            failures += probe
            if not probe:
                say("PASS  the page script runs, displays the right number for every "
                    "output at its defaults, recalculates when an input is typed and "
                    "when a dropdown is re-picked, keeps sub-cent option values exact, "
                    "shows losses as -$x, and renders every input type")

            # 8b. the sentences the page prints about itself. A subtitle quoting a
            # live slider as a fixed term, and a compounding claim the arithmetic
            # was not honouring, are the two ways this builder shipped a file that
            # contradicted itself while every check passed.
            m4, out4 = build(json.loads(json.dumps(_FIXTURE_PROSE)), tmp / "prose.html")
            text4 = out4.read_text(encoding="utf-8")
            prose = _dom_probe(node, tmp, text4, m4, "sentences-that-quote-the-inputs")
            body4 = text4.split("<script>")[0]
            conv = m4["conventions"].get("grown", "")
            if "fractional exponent" not in conv:
                prose.append("the fractional exponent in the prose fixture did not "
                             "produce a compounding convention")
            if html.escape(conv, quote=True) not in body4:
                prose.append("the compounding convention is not printed beside the "
                             "formula it describes")
            if conv not in m4["limitations"]:
                prose.append("the compounding convention is not listed under what "
                             "the tool does not account for")
            failures += prose
            if not prose:
                say("PASS  every sentence quoting a live value is written into the "
                    "file at the defaults, agrees with the page once it renders, and "
                    "follows the control when it moves; a fractional exponent states "
                    "the compounding it actually does")

        # 9. every worked example printed in the skill's own documentation builds
        docs = [SKILL_ROOT / "SKILL.md",
                SKILL_ROOT / "references" / "spec-format.md",
                SKILL_ROOT / "references" / "worked-specs.md"]
        found = built = 0
        for doc in docs:
            if not doc.is_file():
                say("SKIP  %s not found beside this script, documented examples "
                    "not checked" % doc.name)
                continue
            for j, block in enumerate(re.findall(r"```json\n(.*?)```", doc.read_text(
                    encoding="utf-8"), re.S)):
                found += 1
                tagname = "%s block %d" % (doc.name, j + 1)
                try:
                    spec = json.loads(block)
                except json.JSONDecodeError as exc:
                    failures.append("%s is not valid JSON: %s" % (tagname, exc.msg))
                    continue
                if "tests" not in spec:
                    continue  # a fragment, not a whole spec
                built += 1
                try:
                    build(spec, tmp / ("doc%d.html" % found))
                except (SpecError, ExprError) as exc:
                    failures.append("%s does not build: %s" % (tagname, exc))
        if built:
            say("PASS  %d worked example(s) in the documentation build and self-check"
                % built)

        # 10. loud failures on bad specs
        for name, mutate, expect in _NEGATIVE_CASES:
            bad_spec = mutate(json.loads(json.dumps(EXAMPLE_SPEC)))
            try:
                validate(bad_spec)
            except (SpecError, ExprError) as exc:
                if expect not in str(exc):
                    failures.append("rejection message for '%s' did not mention %r: %s"
                                    % (name, expect, exc))
            else:
                failures.append("a bad spec was accepted: %s" % name)
        say("PASS  %d malformed specs each rejected with a specific reason"
            % len(_NEGATIVE_CASES))

        # 10b. the substituted calculation line must never misreport a number.
        # A rate of 0.0000025 printed as "0" makes the audit line read
        # "1,000,000,000 x 0 = 2,500", which is worse than showing nothing.
        if node:
            battery = [2.5e-07, 2.5e-06, 0.00025, 0.0012345, 0.075, 0.05,
                       1104.0002208000112, 280.14343434, -300000.0, 0.0,
                       1e-11, 123456789.123, 1200.0]
            sc = re.search(r"<script>(.*?)</scr" + "ipt>", text, re.S).group(1)
            head = sc.split("var BYID")[0]
            rl = tmp / "loose.js"
            rl.write_text(head + "\nconsole.log(JSON.stringify(%s.map(LOOSE)));\n"
                          % _jsonjs(battery), encoding="utf-8")
            pr = subprocess.run([node, str(rl)], capture_output=True, text=True, timeout=30)
            if pr.returncode != 0:
                failures.append("the number formatter could not be executed: %s"
                                % pr.stderr.strip().splitlines()[-1:])
            else:
                shown = json.loads(pr.stdout)
                for want, got in zip(battery, shown):
                    try:
                        back = float(str(got).replace(",", ""))
                    except ValueError:
                        failures.append("the calculation line renders %r as %r, which "
                                        "is not a number" % (want, got))
                        continue
                    if abs(back - want) > max(abs(want) * 1e-3, 1e-15):
                        failures.append(
                            "the calculation line renders %r as %r, which reads back "
                            "as %r. A substituted number that is wrong makes the audit "
                            "line a lie." % (want, got, back))
                say("PASS  every number in the substituted calculation line reads back "
                    "as the number it stands for, down to 1e-11")

        # 10b. the prose audit, on the sentences a user actually writes. The audit's
        # purpose is to stop a page describing a calculation it is no longer doing; its
        # earlier form also refused true statements about a signed document and told the
        # author to substitute a live value into them, which would have made a
        # distribution document misstate an executed LPA. A date is what separates the
        # two, and a date written the way people write it has to count.
        _dial = {8.0: ("pref_rate", "Preferred return")}
        prose_cases = [
            ("8 percent is the rate in the partnership agreement as of 2026-08-09.", True),
            ("Rates confirmed on 2026-08-09 and 8 August 2026.", True),
            ("Fixed at 8 percent by the agreement dated August 8, 2026.", True),
            ("The agreement fixes the preferred return at 8 percent.", False),
            ("Once the 8 percent preferred return is applied the split changes.", False),
        ]
        prose_bad = 0
        for sentence, should_pass in prose_cases:
            try:
                _audit_prose(sentence, "inputs[0] 'help'", {"pref_rate"}, _dial, set())
                accepted = True
            except SpecError:
                accepted = False
            if accepted != should_pass:
                prose_bad += 1
                failures.append(
                    "prose audit %s %r; it should have been %s"
                    % ("accepted" if accepted else "refused", sentence,
                       "accepted -- it is dated, so it describes a document rather than "
                       "the live calculation" if should_pass else
                       "refused -- undated, it claims to describe what the control holds"))
        if not prose_bad:
            say("PASS  a dated sentence may name a contractual figure; an undated one "
                "may not, and 8 August 2026 is read as a date rather than the number 8")

        # 10c. provenance, in both directions. The refusal exists because a bare job
        # title used to build; it earns its place only if the provenance people
        # actually write still passes, in every date format they write it in.
        prov_cases = [
            ("Stated by the events lead on 2026-08-06 and confirmed line by line.", True),
            ("Stated by Priya Raman, 14 Aug 2026, read back before this was built.", True),
            ("Proposed by the assistant on 2026-08-19 from the published rate card and "
             "confirmed by the account director in the same session.", True),
            ("Agreed with the client on 8/19/26.", True),
            ("From the lab SOP rev 4 dated 2026-03-02, read back to the lab manager.", True),
            ("Sam, 2026-08-14.", True),
            ("Given by the finance team in the 2026 budget review.", True),
            ("Dictee par la directrice le 6 aout 2026.", True),
            ("the account director", False),
            ("Confirmed line by line, the usual formula.", False),
            ("2026-08-19", False),
            ("on 14 August 2026", False),
        ]
        prov_bad = 0
        today = _dt.date.today().isoformat()
        for text, should_pass in prov_cases:
            why = ""
            try:
                _check_provenance(text)
                accepted = True
            except SpecError as exc:
                accepted, why = False, str(exc)
            if accepted and not should_pass:
                prov_bad += 1
                failures.append("formula_source %r was accepted; it is missing a who "
                                "or a when" % text)
            elif should_pass and not accepted:
                prov_bad += 1
                failures.append("formula_source %r was refused; it names a who and a "
                                "when and should have built: %s" % (text, why))
            elif not accepted:
                # A refusal that only says no leaves the author guessing, and the
                # next guess is another job title.
                if "Stated by" not in why or today not in why:
                    prov_bad += 1
                    failures.append("the formula_source refusal for %r does not show "
                                    "the line to write instead: %s" % (text, why))
        if not prov_bad:
            say("PASS  %d provenance lines: a role and a date in any format builds, a "
                "role alone and a date alone are refused with the sentence to write "
                "instead" % len(prov_cases))

        # 11. malformed spec FILES fail with a sentence, not a traceback
        file_cases = [
            ("a spec saved as UTF-16 rather than UTF-8",
             json.dumps(EXAMPLE_SPEC).encode("utf-16"), "not UTF-8"),
            ("a spec that is not JSON", b"{nope", "not valid JSON"),
            ("a spec that is a JSON list", b"[1, 2, 3]", "JSON object"),
        ]
        for label, payload, expect in file_cases:
            bad = tmp / "badspec.json"
            bad.write_bytes(payload)
            try:
                load_spec(bad)
            except SpecError as exc:
                if expect not in str(exc):
                    failures.append("%s: message did not mention %r: %s"
                                    % (label, expect, exc))
            except Exception as exc:                       # noqa: BLE001
                failures.append("%s raised %s instead of a one-line reason"
                                % (label, type(exc).__name__))
            else:
                failures.append("%s was accepted" % label)
            bad.unlink()
        try:
            load_spec(tmp / "does-not-exist.json")
        except SpecError:
            pass
        except Exception as exc:                           # noqa: BLE001
            failures.append("a missing spec file raised %s" % type(exc).__name__)
        else:
            failures.append("a missing spec file was accepted")
        say("PASS  %d malformed spec files each rejected with a sentence, not a "
            "traceback" % (len(file_cases) + 1))

        # 12. --out must never be aimed at a spec file. SKILL.md keeps the spec
        # beside the finished page with the same stem, so the two paths differ by
        # one word, and the slip costs the only editable form of the tool: no part
        # of this package can rebuild a spec from a built page.
        import contextlib as _ctx
        import io as _io
        keep = tmp / "keep.spec.json"
        keep.write_text(json.dumps(EXAMPLE_SPEC), encoding="utf-8")
        before = keep.read_text(encoding="utf-8")
        other = tmp / "someone-elses.spec.json"
        other.write_text("{}", encoding="utf-8")
        for label, out_arg in (("--out naming the spec being built from", str(keep)),
                               ("--out naming another .json file", str(other))):
            err = _io.StringIO()
            with _ctx.redirect_stderr(err):
                rc = main(["--spec", str(keep), "--out", out_arg])
            if rc == 0:
                failures.append("%s was accepted" % label)
            elif ".html" not in err.getvalue():
                failures.append("%s: the refusal does not name the path to use "
                                "instead: %s" % (label, err.getvalue().strip()))
        if keep.read_text(encoding="utf-8") != before:
            failures.append("the spec file was overwritten by an --out aimed at it")
        if other.read_text(encoding="utf-8") != "{}":
            failures.append("a second spec file was overwritten by --out")
        say("PASS  an --out aimed at a spec file is refused, with the html path to "
            "use instead, and both spec files are left byte for byte intact")

    except (SpecError, ExprError) as exc:
        failures.append(str(exc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        for f in failures:
            print("FAIL  " + f, file=sys.stderr)
        return False
    say("")
    say("VERIFY OK")
    return True


def _mut_undefined(s):
    s["outputs"][0]["formula"] = "target_take_home / hours_per_wek"
    return s


def _mut_wrong_test(s):
    s["tests"][0]["expect"]["required_rate"] = 275
    return s


def _mut_unsafe(s):
    s["outputs"][0]["formula"] = "target_take_home.__class__"
    return s


def _mut_call(s):
    s["outputs"][0]["formula"] = "open(target_take_home)"
    return s


def _mut_no_limits(s):
    s["limitations"] = []
    return s


def _mut_dup_id(s):
    s["inputs"][1]["id"] = s["inputs"][0]["id"]
    return s


def _mut_bad_default(s):
    s["inputs"][2]["default"] = 99
    return s


def _mut_no_source(s):
    del s["formula_source"]
    return s


def _mut_source_no_date(s):
    # What the run report actually shipped: a bare job title. The footer then read
    # "Formula source: the account director" - no date, no confirmation - on a file
    # that will still be in use long after the session that produced it.
    s["formula_source"] = "the account director"
    return s


def _mut_source_no_who(s):
    s["formula_source"] = "2026-08-19"
    return s


def _mut_bad_format(s):
    s["outputs"][0]["format"] = "dollars"
    return s


def _mut_no_plain(s):
    del s["outputs"][0]["plain"]
    return s


def _mut_div_zero(s):
    s["inputs"][2]["default"] = 30
    s["outputs"][0]["formula"] = "target_take_home / (weeks_worked - 30)"
    return s


def _mut_test_unknown_output(s):
    s["tests"][0]["expect"]["profit"] = 10
    return s


def _mut_test_expects_step(s):
    # The natural mistake: the quantity the check is about is computed as an
    # intermediate and never shown, so the check has nothing on screen to assert.
    s["tests"][0]["expect"]["billable_hours"] = 1000
    return s


def _mut_test_expects_input(s):
    s["tests"][0]["expect"]["weeks_worked"] = 46
    return s


def _mut_wrapped_formula(s):
    s["outputs"][0]["formula"] = ("(target_take_home + fixed_costs)\n"
                                  "/ (billable_hours * collection_rate / 100)")
    return s


def _mut_wide_tolerance(s):
    s["outputs"][0]["formula"] = "(target_take_home + fixed_costs) / billable_hours"
    s["tests"][0]["tolerance"] = 100000
    return s


def _mut_tolerance_beats_display(s):
    # The narrow tolerance that is still wider than the digits on screen. A flat
    # floor of 0.01 used to be allowed to lift the cap above the display, so an
    # output shown to eight places certified an expectation of 1.00000000 against a
    # formula giving 1.00400000 - two numbers the page prints differently, under
    # "all checks pass".
    s["outputs"][0]["decimals"] = 8
    s["tests"][0]["tolerance"] = 0.005
    return s


def _mut_no_invariant(s):
    for t in s["tests"]:
        t.pop("invariant", None)
    return s


def _mut_fake_invariant(s):
    # True at the numbers it names and nowhere else: the rate falls straight out of
    # the target and the costs, which this check leaves free.
    s["tests"].append(
        {"name": "A worked example wearing the word", "tolerance": 0.5,
         "invariant": "The rate you need is 300 an hour.",
         "inputs": {"weeks_worked": 50, "hours_per_week": 40, "billable_share": 50,
                    "collection_rate": 100},
         "expect": {"required_rate": 300}})
    return s


def _mut_invariant_cannot_fail(s):
    # The gap the sweep alone leaves open: leave inputs free, but only inputs the
    # asserted output never reads. Billable hours come from the weeks, the hours and
    # the billable share; pin those three and the sweep can move nothing but the
    # target, the costs and the collection rate, none of which billable hours can
    # hear. The check cannot fail whatever the formula says, and the page still
    # prints "Holds whatever the inputs are". A tool whose "margin" is really markup
    # ships verified this way.
    for t in s["tests"]:
        t.pop("invariant", None)
    s["tests"].append(
        {"name": "Hours are hours", "tolerance": 0.5,
         "invariant": "A fifty week year at forty hours, half of it billable, is a "
                      "thousand billable hours.",
         "inputs": {"weeks_worked": 50, "hours_per_week": 40, "billable_share": 50},
         "expect": {"billable_hours_out": 1000}})
    return s


def _mut_invariant_pins_everything(s):
    s["tests"][0]["invariant"] = "Round numbers give round numbers."
    return s


def _mut_dup_label(s):
    s["inputs"][1]["label"] = s["inputs"][0]["label"]
    return s


def _mut_typo_key(s):
    s["outputs"][0]["fromat"] = "currency"
    return s


def _mut_typo_top(s):
    s["limitation"] = ["I meant limitations"]
    return s


def _mut_infinite_literal(s):
    s["outputs"][0]["formula"] = "target_take_home * 1e400"
    return s


def _mut_denormal(s):
    s["inputs"][0]["default"] = 1e-20
    s["inputs"][0]["min"] = 0
    return s


def _mut_bad_accent(s):
    s["accent"] = "teal"
    return s


def _mut_subtitle_number(s):
    s["subtitle"] = ("What you have to charge at 60 percent billable to end the year "
                     "with the take-home you want.")
    return s


def _mut_stale_number_in_prose(s):
    s["limitations"][0] += " It assumes the 46 weeks you work now."
    return s


def _mut_unknown_placeholder(s):
    s["subtitle"] = "What you have to charge at {billable_shre} billable."
    return s


def _fractional_weeks(s):
    s["inputs"][2]["step"] = 0.25
    s["inputs"][2]["decimals"] = 2
    s["intermediates"][0]["formula"] = (
        "weeks_worked * hours_per_week * billable_share / 100 * 1.02 ** weeks_worked")
    return s


def _mut_undeclared_fraction(s):
    return _fractional_weeks(s)


def _mut_part_period_mismatch(s):
    s = _fractional_weeks(s)
    s["intermediates"][0]["part_period"] = "whole"
    return s


def _mut_part_period_backwards(s):
    s = _fractional_weeks(s)
    s["intermediates"][0]["formula"] = (
        "weeks_worked * hours_per_week * billable_share / 100 "
        "* 1.02 ** floor(weeks_worked)")
    s["intermediates"][0]["part_period"] = "fractional"
    return s


def _mut_part_period_pointless(s):
    s["outputs"][1]["part_period"] = "fractional"
    return s


_NEGATIVE_CASES = [
    ("formula refers to an undefined input", _mut_undefined, "not a declared input"),
    ("test expectation does not match the formula", _mut_wrong_test,
     "does not produce the expected answer"),
    ("attribute access in a formula", _mut_unsafe, "disallowed text"),
    ("call to a function outside the allowed set", _mut_call, "is not allowed"),
    ("no limitations listed", _mut_no_limits, "does not account for"),
    ("duplicate input id", _mut_dup_id, "used more than once"),
    ("default outside the stated range", _mut_bad_default, "outside the stated range"),
    ("no formula source recorded", _mut_no_source, "formula_source"),
    ("a formula source naming a role but no date", _mut_source_no_date,
     "says nothing about when"),
    ("a formula source that is a date and nothing else", _mut_source_no_who,
     "has to name who stated the calculation"),
    ("unknown output format", _mut_bad_format, "unknown format"),
    ("output with no plain-language restatement", _mut_no_plain, "'plain'"),
    ("division by zero at the defaults", _mut_div_zero, "does not compute"),
    ("test expects an output that does not exist", _mut_test_unknown_output,
     "not an output"),
    ("test expects a step the page never displays", _mut_test_expects_step,
     "computes as a step but never displays"),
    ("test expects an input rather than a computed answer", _mut_test_expects_input,
     "is an input rather than something the tool works out"),
    ("a formula wrapped across two lines", _mut_wrapped_formula, "single line"),
    ("a tolerance wide enough to certify a wrong formula", _mut_wide_tolerance,
     "wider than rounding slack"),
    ("a tolerance narrower than a cent but wider than the digits on screen",
     _mut_tolerance_beats_display, "wider than rounding slack"),
    # The checks that stop a file certifying itself: every check re-running the
    # formula it is checking, and a worked example relabelled as a property.
    ("checks that only re-run the user's own arithmetic", _mut_no_invariant,
     "none of the 4 check(s) is an invariant"),
    ("a worked example declared an invariant", _mut_fake_invariant,
     "does not hold as one"),
    ("an invariant that only leaves free the inputs its answer never reads",
     _mut_invariant_cannot_fail, "none of them can fail"),
    ("an invariant that fixes every input there is", _mut_invariant_pins_everything,
     "fixes every input"),
    ("two inputs sharing one label", _mut_dup_label, "already used by"),
    ("a misspelled field on an output", _mut_typo_key, "did you mean 'format'"),
    ("a misspelled field at the top level", _mut_typo_top,
     "did you mean 'limitations'"),
    ("an infinite numeric literal", _mut_infinite_literal, "infinite"),
    ("a default too small to survive a browser field", _mut_denormal, "1e-12"),
    ("an accent that is not a hex colour", _mut_bad_accent, "hex colour"),
    # The file that says something untrue about itself. Every one of these built
    # cleanly before, and the wrong sentence went out under a green self-check.
    ("a rate hardcoded into the subtitle above its own slider", _mut_subtitle_number,
     "goes into the PDF"),
    ("a sentence quoting a number the reader can change", _mut_stale_number_in_prose,
     "happens to hold right now"),
    ("a placeholder naming nothing the tool computes", _mut_unknown_placeholder,
     "is no input, step or output"),
    ("compounding over a period that can be a fraction, unstated",
     _mut_undeclared_fraction, "not annual compounding"),
    ("a step claiming whole periods while the exponent is not rounded",
     _mut_part_period_mismatch, "is not rounded"),
    ("a step claiming fractional periods while the exponent is floored",
     _mut_part_period_backwards, "earns nothing"),
    ("a compounding convention declared where nothing compounds",
     _mut_part_period_pointless, "no convention for it to describe"),
]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Build one self-contained, offline HTML calculator from a JSON spec.")
    ap.add_argument("--spec", help="path to the JSON spec file")
    ap.add_argument("--out", help="path of the HTML file to write "
                                  "(default: a slug of the title, in the current directory)")
    ap.add_argument("--verify", action="store_true",
                    help="build a fixture, parse it back and assert it is correct")
    ap.add_argument("--example", action="store_true",
                    help="print a complete worked example spec to stdout")
    args = ap.parse_args(argv)

    if args.verify:
        return 0 if verify() else 1

    if args.example:
        json.dump(EXAMPLE_SPEC, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0

    if not args.spec:
        print("error: give --spec SPEC.json, or --verify, or --example", file=sys.stderr)
        return 2

    try:
        spec = load_spec(args.spec)
        out_path = args.out or os.path.join(
            os.getcwd(), slugify(str(spec.get("title", "tool"))) + ".html")
        _check_out_path(args.spec, out_path)
        m, out = build(spec, out_path)
    except (SpecError, ExprError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    except RecursionError:
        print("error: a formula is nested too deeply to compile", file=sys.stderr)
        return 1

    checks = sum(len(t["checks"]) for t in m["tests"])
    # The absolute path, always. A relative --out lands somewhere the person who
    # asked for the file is not looking, and "./tool.html" tells them nothing.
    print("Wrote %s" % out.resolve())
    # One check is one expected VALUE, not one entry in "tests": three test cases
    # asserting two outputs each are six checks, and the page says "6 checks" too.
    # Reporting the number of test cases to the user contradicts the file they open.
    print("  %d inputs, %d outputs, %d built-in checks across %d test cases, all "
          "passing" % (len(m["inputs"]), len(m["outputs"]), checks, len(m["tests"])))
    print("  Self-contained: no network, no storage, opens by double-clicking")
    print("  Result at the default inputs:")
    for o in m["outputs"]:
        # The contract is one line on stderr naming the field at fault, never a
        # traceback - and this loop runs after the file is on disk, so a raise here
        # left the caller a written file and no result.
        try:
            shown = _fmt_out(o, m["default_env"][o["id"]])
        except Exception as exc:                           # noqa: BLE001
            print("error: output '%s' produced a number the formatter could not "
                  "print at the default inputs (%s). The file was written; check "
                  "the units on its formula." % (o["id"], exc), file=sys.stderr)
            return 1
        print("    %s: %s" % (o["label"], shown))
    return 0


if __name__ == "__main__":
    sys.exit(main())
