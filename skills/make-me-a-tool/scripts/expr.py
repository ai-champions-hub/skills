"""Restricted arithmetic expression engine.

Parses a small arithmetic language, refuses anything that is not arithmetic,
and emits three things from one parse:

  py_eval(node, env)        -> the value, computed in Python
  to_js(node)               -> equivalent JavaScript source (arithmetic only)
  pretty_tokens(node)       -> [{"t": literal} | {"n": name}] for display

No eval(), no exec(), no compile() of user text. Names must be declared.
Calls are limited to the whitelist below. Attribute access, subscripting,
lambdas, comprehensions, imports, assignment and f-strings are rejected.
"""

import ast
import math

__all__ = ["ExprError", "parse_expr", "py_eval", "to_js", "pretty_tokens",
           "names_used", "power_exponents", "rounds_to_whole",
           "ALLOWED_FUNCS", "JS_HELPERS"]


class ExprError(Exception):
    pass


# name -> (min_args, max_args)
ALLOWED_FUNCS = {
    "min": (1, 8), "max": (1, 8), "abs": (1, 1), "round": (1, 2),
    "sqrt": (1, 1), "floor": (1, 1), "ceil": (1, 1),
    "log": (1, 1), "log10": (1, 1), "exp": (1, 1), "pow": (2, 2),
}

RESERVED = {
    "if", "else", "for", "while", "return", "function", "var", "let", "const",
    "class", "new", "this", "window", "document", "eval", "true", "false",
    "null", "undefined", "import", "export", "delete", "typeof", "void",
    "in", "is", "not", "and", "or", "lambda", "def", "async", "await",
    "v", "Math", "NaN", "Infinity",
}

# Textual pre-screen. The AST walk below is the real gate; this only catches
# shapes that should never appear at all. Kept deliberately narrow so that
# ordinary input names (opening_balance, attribution_rate) are not rejected.
_BANNED_SUBSTRINGS = ("__", "\\", "\x00", "`", "$")


def _rnd(x, nd=0):
    """Half-away-from-zero rounding. Matches the JS helper exactly."""
    if not math.isfinite(x):
        raise ExprError("rounding a non-finite number")
    f = 10.0 ** int(nd)
    y = math.floor(abs(x) * f + 0.5) / f
    return -y if x < 0 else y


def _pymod(a, b):
    if b == 0:
        raise ExprError("modulo by zero")
    return a - math.floor(a / b) * b


_PY_FUNCS = {
    "min": min, "max": max, "abs": abs, "round": _rnd,
    "sqrt": math.sqrt, "floor": lambda x: float(math.floor(x)),
    "ceil": lambda x: float(math.ceil(x)),
    "log": math.log, "log10": math.log10, "exp": math.exp,
    "pow": lambda a, b: a ** b,
}

JS_HELPERS = """
function RND(x, nd){ nd = (nd === undefined ? 0 : nd);
  if(!isFinite(x)) return NaN;
  var f = Math.pow(10, nd), y = Math.floor(Math.abs(x)*f + 0.5)/f;
  return x < 0 ? -y : y; }
function PYMOD(a, b){ if(b === 0) return NaN; return a - Math.floor(a/b)*b; }
function FDIV(a, b){ if(b === 0) return NaN; return Math.floor(a/b); }
function DIV(a, b){ if(b === 0) return NaN; return a/b; }
"""

_JS_FUNCS = {
    "min": "Math.min", "max": "Math.max", "abs": "Math.abs", "round": "RND",
    "sqrt": "Math.sqrt", "floor": "Math.floor", "ceil": "Math.ceil",
    "log": "Math.log", "log10": "Math.log10", "exp": "Math.exp",
    "pow": "Math.pow",
}

# precedence: higher binds tighter
_P_OR, _P_AND, _P_NOT, _P_CMP, _P_ADD, _P_MUL, _P_UN, _P_POW, _P_ATOM = (
    1, 2, 3, 4, 5, 6, 7, 8, 9)

_BINOPS = {
    ast.Add: ("+", "+", _P_ADD),
    ast.Sub: ("-", "-", _P_ADD),
    ast.Mult: ("*", "×", _P_MUL),
    ast.Div: ("/", "÷", _P_MUL),
    ast.FloorDiv: ("//", "//", _P_MUL),
    ast.Mod: ("%", "mod", _P_MUL),
    ast.Pow: ("**", "^", _P_POW),
}

_CMPOPS = {
    ast.Lt: ("<", "<"), ast.LtE: ("<=", "≤"),
    ast.Gt: (">", ">"), ast.GtE: (">=", "≥"),
    ast.Eq: ("==", "="), ast.NotEq: ("!=", "≠"),
}


def parse_expr(text, allowed_names, where):
    """Parse and hard-validate. Returns the AST node. Raises ExprError."""
    if not isinstance(text, str) or not text.strip():
        raise ExprError("%s: formula is empty" % where)
    # A wrapped formula parses fine in Python and then breaks the generated page,
    # so it is refused here rather than shipped. Split it into intermediates.
    if "\n" in text or "\r" in text:
        raise ExprError("%s: a formula must be a single line. Split the long one "
                        "into named 'intermediates' instead of wrapping it." % where)
    low = text.lower()
    for bad in _BANNED_SUBSTRINGS:
        if bad in low:
            raise ExprError("%s: formula contains disallowed text %r" % (where, bad))
    if len(text) > 600:
        raise ExprError("%s: formula longer than 600 characters" % where)
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise ExprError("%s: formula is not a valid expression (%s)" % (where, exc.msg))
    for c in ast.walk(tree):
        if (isinstance(c, ast.Constant) and not isinstance(c.value, bool)
                and isinstance(c.value, (int, float))):
            try:
                fin = math.isfinite(float(c.value))
            except (OverflowError, ValueError):
                fin = False
            if not fin:
                raise ExprError("%s: the literal %r is infinite or too large to be a "
                                "number. Write a finite value." % (where, c.value))
    _check(tree.body, allowed_names, where)
    return tree.body


def _check(node, names, where):
    if isinstance(node, ast.BinOp):
        if type(node.op) not in _BINOPS:
            raise ExprError("%s: operator %s is not allowed" % (where, type(node.op).__name__))
        _check(node.left, names, where)
        _check(node.right, names, where)
    elif isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, (ast.UAdd, ast.USub, ast.Not)):
            raise ExprError("%s: unary operator %s is not allowed" % (where, type(node.op).__name__))
        _check(node.operand, names, where)
    elif isinstance(node, ast.BoolOp):
        for v in node.values:
            _check(v, names, where)
    elif isinstance(node, ast.Compare):
        for op in node.ops:
            if type(op) not in _CMPOPS:
                raise ExprError("%s: comparison %s is not allowed" % (where, type(op).__name__))
        _check(node.left, names, where)
        for c in node.comparators:
            _check(c, names, where)
    elif isinstance(node, ast.IfExp):
        _check(node.test, names, where)
        _check(node.body, names, where)
        _check(node.orelse, names, where)
    elif isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ExprError("%s: only plain function calls are allowed" % where)
        fn = node.func.id
        if fn not in ALLOWED_FUNCS:
            raise ExprError("%s: function %s() is not allowed (allowed: %s)"
                            % (where, fn, ", ".join(sorted(ALLOWED_FUNCS))))
        if node.keywords:
            raise ExprError("%s: keyword arguments are not allowed" % where)
        lo, hi = ALLOWED_FUNCS[fn]
        if not (lo <= len(node.args) <= hi):
            raise ExprError("%s: %s() takes %d to %d arguments, got %d"
                            % (where, fn, lo, hi, len(node.args)))
        for a in node.args:
            _check(a, names, where)
    elif isinstance(node, ast.Constant):
        if not isinstance(node.value, (int, float, bool)):
            raise ExprError("%s: only numbers and true/false are allowed as literals" % where)
    elif isinstance(node, ast.Name):
        if node.id in ALLOWED_FUNCS:
            raise ExprError("%s: %s is a function and cannot be used as a value" % (where, node.id))
        if node.id not in names:
            raise ExprError("%s: formula refers to '%s', which is not a declared input, "
                            "intermediate or earlier output" % (where, node.id))
    else:
        raise ExprError("%s: %s is not allowed in a formula"
                        % (where, type(node).__name__))


def names_used(node):
    """Every declared id this expression reads. Function names are not values."""
    return {n.id for n in ast.walk(node)
            if isinstance(n, ast.Name) and n.id not in ALLOWED_FUNCS}


def power_exponents(node):
    """Every exponent expression in this formula, from ** and from pow().

    The caller needs these because raising to the power of a quantity that can be
    a fraction is a compounding convention, not just arithmetic, and the page has
    to say which convention it is doing.
    """
    out = []
    for n in ast.walk(node):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
            out.append(n.right)
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and n.func.id == "pow" and len(n.args) == 2):
            out.append(n.args[1])
    return out


def rounds_to_whole(node):
    """True when this expression is floored, ceilinged or rounded at the top."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in ("floor", "ceil", "round"))


def py_eval(node, env, where="formula"):
    if isinstance(node, ast.Constant):
        return float(node.value) if not isinstance(node.value, bool) else (1.0 if node.value else 0.0)
    if isinstance(node, ast.Name):
        return float(env[node.id])
    if isinstance(node, ast.UnaryOp):
        v = py_eval(node.operand, env, where)
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return v
        return 0.0 if v else 1.0
    if isinstance(node, ast.BinOp):
        a = py_eval(node.left, env, where)
        b = py_eval(node.right, env, where)
        op = type(node.op)
        if op is ast.Add:
            return a + b
        if op is ast.Sub:
            return a - b
        if op is ast.Mult:
            return a * b
        if op is ast.Div:
            if b == 0:
                raise ExprError("%s: division by zero" % where)
            return a / b
        if op is ast.FloorDiv:
            if b == 0:
                raise ExprError("%s: division by zero" % where)
            return float(math.floor(a / b))
        if op is ast.Mod:
            return _pymod(a, b)
        if op is ast.Pow:
            try:
                r = a ** b
            except (OverflowError, ValueError, ZeroDivisionError):
                raise ExprError("%s: power expression is undefined for these inputs" % where)
            if isinstance(r, complex):
                raise ExprError("%s: power expression produced a complex number" % where)
            return float(r)
    if isinstance(node, ast.BoolOp):
        vals = [py_eval(v, env, where) for v in node.values]
        if isinstance(node.op, ast.And):
            out = 1.0
            for v in vals:
                if not v:
                    return 0.0
                out = v
            return out
        for v in vals:
            if v:
                return v
        return 0.0
    if isinstance(node, ast.Compare):
        left = py_eval(node.left, env, where)
        for op, comp in zip(node.ops, node.comparators):
            right = py_eval(comp, env, where)
            sym = _CMPOPS[type(op)][0]
            ok = {"<": left < right, "<=": left <= right, ">": left > right,
                  ">=": left >= right, "==": left == right, "!=": left != right}[sym]
            if not ok:
                return 0.0
            left = right
        return 1.0
    if isinstance(node, ast.IfExp):
        return py_eval(node.body, env, where) if py_eval(node.test, env, where) \
            else py_eval(node.orelse, env, where)
    if isinstance(node, ast.Call):
        fn = node.func.id
        args = [py_eval(a, env, where) for a in node.args]
        try:
            return float(_PY_FUNCS[fn](*args))
        except ExprError:
            raise
        except (ValueError, OverflowError, ZeroDivisionError) as exc:
            raise ExprError("%s: %s() failed (%s)" % (where, fn, exc))
    raise ExprError("%s: unsupported expression node" % where)


def to_js(node, parent=0):
    """Emit JavaScript. Inputs are read from the object `v`."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            return "1" if node.value else "0"
        return repr(float(node.value))
    if isinstance(node, ast.Name):
        return "v." + node.id
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.Not):
            return _wrap("(!(" + to_js(node.operand, 0) + "))", _P_ATOM, parent)
        sym = "-" if isinstance(node.op, ast.USub) else "+"
        return _wrap(sym + to_js(node.operand, _P_UN), _P_UN, parent)
    if isinstance(node, ast.BinOp):
        op = type(node.op)
        jsop, _, prec = _BINOPS[op]
        if op is ast.Pow:
            return "Math.pow(" + to_js(node.left, 0) + ", " + to_js(node.right, 0) + ")"
        if op is ast.FloorDiv:
            return "FDIV(" + to_js(node.left, 0) + ", " + to_js(node.right, 0) + ")"
        if op is ast.Mod:
            return "PYMOD(" + to_js(node.left, 0) + ", " + to_js(node.right, 0) + ")"
        if op is ast.Div:
            return "DIV(" + to_js(node.left, 0) + ", " + to_js(node.right, 0) + ")"
        return _wrap(to_js(node.left, prec) + " " + jsop + " " + to_js(node.right, prec + 1),
                     prec, parent)
    if isinstance(node, ast.BoolOp):
        jsop = "&&" if isinstance(node.op, ast.And) else "||"
        prec = _P_AND if isinstance(node.op, ast.And) else _P_OR
        parts = [to_js(v, prec + 1) for v in node.values]
        return _wrap((" " + jsop + " ").join(parts), prec, parent)
    if isinstance(node, ast.Compare):
        parts = []
        left = to_js(node.left, _P_CMP + 1)
        for op, comp in zip(node.ops, node.comparators):
            right = to_js(comp, _P_CMP + 1)
            parts.append("(" + left + " " + _CMPOPS[type(op)][0] + " " + right + ")")
            left = right
        joined = " && ".join(parts)
        return "((" + joined + ") ? 1 : 0)"
    if isinstance(node, ast.IfExp):
        return "((" + to_js(node.test, 0) + ") ? (" + to_js(node.body, 0) + \
               ") : (" + to_js(node.orelse, 0) + "))"
    if isinstance(node, ast.Call):
        args = ", ".join(to_js(a, 0) for a in node.args)
        return _JS_FUNCS[node.func.id] + "(" + args + ")"
    raise ExprError("unsupported expression node in JavaScript emitter")


def _wrap(text, prec, parent):
    return "(" + text + ")" if prec < parent else text


def pretty_tokens(node, parent=0):
    """Display form. Returns a list of {'t': literal} / {'n': name} tokens."""
    out = []
    _pretty(node, parent, out)
    return _merge(out)


def _lit(out, s):
    out.append({"t": s})


def _pretty(node, parent, out):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            _lit(out, "1" if node.value else "0")
        else:
            v = float(node.value)
            _lit(out, str(int(v)) if v == int(v) and abs(v) < 1e15 else repr(v))
        return
    if isinstance(node, ast.Name):
        out.append({"n": node.id})
        return
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.Not):
            _lit(out, "not (")
            _pretty(node.operand, 0, out)
            _lit(out, ")")
            return
        _lit(out, "-" if isinstance(node.op, ast.USub) else "+")
        _pretty(node.operand, _P_UN, out)
        return
    if isinstance(node, ast.BinOp):
        op = type(node.op)
        _, sym, prec = _BINOPS[op]
        need = prec < parent
        if need:
            _lit(out, "(")
        _pretty(node.left, prec, out)
        _lit(out, " " + sym + " ")
        _pretty(node.right, prec + 1, out)
        if need:
            _lit(out, ")")
        return
    if isinstance(node, ast.BoolOp):
        sym = " and " if isinstance(node.op, ast.And) else " or "
        prec = _P_AND if isinstance(node.op, ast.And) else _P_OR
        need = prec < parent
        if need:
            _lit(out, "(")
        for i, v in enumerate(node.values):
            if i:
                _lit(out, sym)
            _pretty(v, prec + 1, out)
        if need:
            _lit(out, ")")
        return
    if isinstance(node, ast.Compare):
        need = _P_CMP < parent
        if need:
            _lit(out, "(")
        _pretty(node.left, _P_CMP + 1, out)
        for op, comp in zip(node.ops, node.comparators):
            _lit(out, " " + _CMPOPS[type(op)][1] + " ")
            _pretty(comp, _P_CMP + 1, out)
        if need:
            _lit(out, ")")
        return
    if isinstance(node, ast.IfExp):
        _lit(out, "if ")
        _pretty(node.test, 0, out)
        _lit(out, " then ")
        _pretty(node.body, 0, out)
        _lit(out, " otherwise ")
        _pretty(node.orelse, 0, out)
        return
    if isinstance(node, ast.Call):
        _lit(out, node.func.id + "(")
        for i, a in enumerate(node.args):
            if i:
                _lit(out, ", ")
            _pretty(a, 0, out)
        _lit(out, ")")
        return
    raise ExprError("unsupported expression node in display renderer")


def _merge(tokens):
    merged = []
    for t in tokens:
        if "t" in t and merged and "t" in merged[-1]:
            merged[-1] = {"t": merged[-1]["t"] + t["t"]}
        else:
            merged.append(t)
    return merged
