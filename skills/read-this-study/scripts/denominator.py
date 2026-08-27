#!/usr/bin/env python3
"""Denominator arithmetic for study and survey appraisal.

Three deterministic calculations that language models get wrong by hand:
  count    - chase a percentage-of-a-percentage back to the headcounts it
             can stand for, read at the precision the source reported
  risk     - convert relative change to absolute change and number needed to treat
  interval - Wilson score interval for a proportion, and the Newcombe interval
             for the difference between two proportions. Probability samples only.

Every mode requires --basis, because "34% of respondents" and "34% faster" both
reach this script as the number 34 and only the first has a headcount behind it,
percentage points inside it or a number needed to treat after it.

Standard library only. No network. Writes only to the path given by --out.

Exit codes: 0 ok · 1 --verify mismatch · 2 bad input · 3 method does not apply
to the sample type or the outcome type supplied.
"""

import argparse
import io
import math
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent  # scripts/ -> skill root

Z95 = 1.959963984540054

# Headcount bounds are integers arrived at by floating-point division, so a
# bound that lands exactly on a whole number must not be pushed off it.
ROUND_TOL = 1e-9


def die(msg: str, code: int = 2) -> None:
    print(f"denominator.py: {msg}", file=sys.stderr)
    raise SystemExit(code)


def check_pct(value: float, label: str) -> float:
    if value is None:
        die(f"{label} is required")
    if not (0.0 <= value <= 100.0):
        die(f"{label} must be between 0 and 100, got {value}")
    return value


def check_n(value: int, label: str) -> int:
    if value is None:
        die(f"{label} is required")
    if value < 1:
        die(f"{label} must be at least 1, got {value}")
    return value


def check_amount(value: float, label: str, unit: str, is_comparator: bool = True) -> float:
    """A measured amount: days, minutes, money, points on a scale. Not a percent.

    The comparator an amount is divided by must be above zero, because both the
    ratio and the relative change are undefined against zero. The amount on the
    other side of the comparison may legitimately be zero -- defects per release
    falling from 5 to 0, downtime to none -- so only a negative one is refused
    there, and that refusal is about signed scales, not about division."""
    if value is None:
        die(f"{label} is required")
    if not math.isfinite(value):
        die(f"{label} must be a number, got {value}")
    if value < 0:
        die(f"{label} must not be negative, got {value}. A negative amount means the "
            f"scale is signed -- an NPS score, a temperature, a net margin -- and a "
            f"percentage of a signed scale is not interpretable. Report the two values "
            f"in {unit} and the difference between them directly, and drop the relative "
            f"figure rather than converting it.")
    if is_comparator and value == 0:
        die(f"{label} must be greater than 0, got {value}. Both the ratio and the "
            f"relative change are undefined against a comparator of zero. Report the "
            f"two values in {unit} and the difference between them directly -- "
            f'"0 {unit} against 5 {unit}" is the honest form and needs no percentage.')
    return value


BASIS_CHOICES = ("proportion", "measure")

BASIS_EXPLAINER = (
    '  --basis proportion : the figure is a share of a counted group --\n'
    '                       "62% of the 200 firms", "34% of respondents",\n'
    '                       "a 2% churn rate".\n'
    '  --basis measure    : the figure is a measured amount, or a change in one --\n'
    '                       "34% faster", "25% shorter cycle time", "a 30% lift in\n'
    '                       revenue per order", a baseline of 62 days.\n'
)


def require_basis(args, mode: str) -> str:
    """Force the operator to say what the figure is a percentage OF.

    "34% of respondents" and "34% faster" both arrive here as the number 34, and
    nothing in the number says which. Only the first has a headcount behind it,
    percentage points inside it or an NNT after it. Asking is the only honest
    option, so the declaration gate that guards the sample type in interval mode
    guards the outcome type in all three."""
    basis = getattr(args, "basis", None)
    if basis is None:
        die(f"{mode} mode requires --basis proportion or --basis measure.\n"
            + BASIS_EXPLAINER
            + "Only the first kind has a headcount behind it, percentage points inside\n"
              "it or a number needed to treat after it, so the arithmetic is not the same\n"
              "and the figure alone cannot say which you have. Add the flag and rerun.")
    if basis not in BASIS_CHOICES:
        die(f"--basis must be proportion or measure, got {basis!r}.\n" + BASIS_EXPLAINER)
    return basis


class ReportedPct(float):
    """A percentage that remembers the literal the source printed.

    "62" and "62.0" are the same number but not the same claim: the first is
    rounded to the nearest whole point, the second to the nearest tenth, and
    they stand for different bands of possible headcounts."""

    literal = ""

    def __new__(cls, text):
        try:
            self = super().__new__(cls, text)
        except (TypeError, ValueError):
            raise argparse.ArgumentTypeError(f"{text!r} is not a number")
        self.literal = str(text).strip()
        return self


def written(pct) -> str:
    """The percentage as the source wrote it: 62.0 stays 62.0, not 62.

    Argparse keeps the literal the user typed; anything else falls back to the
    shortest decimal form of the float, which is all a bare 62.0 claims."""
    return getattr(pct, "literal", "") or f"{float(pct):g}"


def places_of(pct) -> int:
    """Decimal places the percentage was reported to. 62 -> 0, 62.5 -> 1."""
    text = written(pct)
    if "e" in text.lower():  # 6.2e1 -- write it out before counting places
        text = f"{float(text):.10f}".rstrip("0")
    return len(text.partition(".")[2])


def reported_band(pct: float, places: int):
    """The band a rounded percentage stands for: 62 to 0 places is 61.5 to 62.5."""
    half = 0.5 * (10.0 ** -places)
    return max(0.0, pct - half), min(100.0, pct + half)


def count_range(lo_base: int, hi_base: int, pct: float, places: int):
    """Whole-number headcounts consistent with a rounded pct of a base range.

    Returns (lo, hi). lo > hi means no whole number of people fits, which is a
    finding about the source rather than an error in the input."""
    band_lo, band_hi = reported_band(pct, places)
    lo = math.ceil(lo_base * band_lo / 100.0 - ROUND_TOL)
    hi = math.floor(hi_base * band_hi / 100.0 + ROUND_TOL)
    return max(0, lo), min(hi_base, hi)


def show_range(lo: int, hi: int, unit: str = "") -> str:
    """'124', '22 or 23', '123 to 125', with an optional unit appended."""
    if lo == hi:
        body = f"{lo}"
    elif hi - lo == 1:
        body = f"{lo} or {hi}"
    else:
        body = f"{lo} to {hi}"
    if hi == 1 and unit == "people":  # "1 person", not "1 people"
        unit = "person"
    return f"{body} {unit}".rstrip()


def compact_range(lo: int, hi: int) -> str:
    """The same range as a label inside a longer line: '124' or '123-125'."""
    return f"{lo}" if lo == hi else f"{lo}-{hi}"


def wilson(p: float, n: int, z: float = Z95):
    """Wilson score interval for a proportion. p is a fraction, not a percent."""
    denom = 1.0 + (z * z) / n
    centre = (p + (z * z) / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + (z * z) / (4 * n * n))
    return max(0.0, centre - half), min(1.0, centre + half)


def newcombe_diff(p1: float, n1: int, p2: float, n2: int, z: float = Z95):
    """Newcombe hybrid score interval for p1 - p2. Fractions in, fractions out."""
    l1, u1 = wilson(p1, n1, z)
    l2, u2 = wilson(p2, n2, z)
    d = p1 - p2
    lower = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    upper = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return max(-1.0, lower), min(1.0, upper)


# --------------------------------------------------------------------------- #
# modes
# --------------------------------------------------------------------------- #

def do_count(args):
    """A reported percentage is already rounded, so it names a band of possible
    headcounts, not one. Carry the band through every step and print it."""
    if require_basis(args, "count") == "measure":
        die("count does not apply to a measured amount.\n"
            '"34% faster", "25% shorter" and "a 30% lift" are ratios of two\n'
            "measurements, not shares of a counted group. No headcount lies behind\n"
            "such a figure, and printing one would invent respondents the source\n"
            "never counted -- the error this script exists to stop.\n"
            "\n"
            "What to do instead:\n"
            "  1. Report the two measured amounts and the difference between them in\n"
            '     their own units -- "62 days against 41 days, a difference of 21 days"\n'
            "     -- with the n behind each group beside them. That is the honest form\n"
            "     of the headline, and the sentence to put in The Read.\n"
            "  2. To convert the relative figure for you, run risk in measure mode:\n"
            "     denominator.py risk --basis measure --unit days --baseline 62 --relative -34\n"
            '  3. Where the percentage really is a share of a counted group -- "62% of\n'
            '     firms", "34% of respondents" -- rerun this command with\n'
            "     --basis proportion.\n"
            "  4. Where the source does not state the n behind each group, record it as\n"
            "     [NOT IN SOURCE]. Never derive one from the percentage.", code=3)
    n = check_n(args.n, "--n")
    lines = []
    lines.append(f"Stated denominator            : {n}")

    lo = hi = n
    step = None
    fits = True
    for i, raw in enumerate([args.pct] + list(args.then or [])):
        step = check_pct(raw, "--pct" if i == 0 else f"--then value {i}")
        places = places_of(step)
        band_lo, band_hi = reported_band(step, places)
        head = (f"{written(step)}% of {n}" if i == 0
                else f"  then {written(step)}% of {compact_range(lo, hi)}")
        new_lo, new_hi = count_range(lo, hi, step, places)
        if new_lo > new_hi:
            lines.append(head.ljust(30) + ": no whole number of people fits")
            fits = False
            break
        lo, hi = new_lo, new_hi
        lines.append(
            head.ljust(30) + ": " + show_range(lo, hi, "people").ljust(20)
            + f"({written(step)}% rounded = {band_lo:g}-{band_hi:g}%)"
        )

    lines.append("")
    if not fits:
        lines.append("REAL DENOMINATOR              : not recoverable from these figures")
        lines.append(f"NOTE: no whole number of people out of {compact_range(lo, hi)} comes to "
                     f"{written(step)}% as reported.")
        lines.append("The percentage and the base do not belong to each other: the figure is "
                     "weighted, or it was")
        lines.append("taken from a base the source has not given you. Ask which people it "
                     "counted.")
        return "\n".join(lines), {"final_lo": None, "final_hi": None, "fits": False}

    lines.append(f"REAL DENOMINATOR              : {show_range(lo, hi)} of {n}")
    share_lo = f"{lo / n * 100:.1f}%"
    share_hi = f"{hi / n * 100:.1f}%"
    share = share_lo if share_lo == share_hi else f"{share_lo} to {share_hi}"
    lines.append(
        f"Honest phrasing               : {show_range(lo, hi)} of {n} "
        f"{'respondent' if n == 1 else 'respondents'} ({share} of the whole sample)"
    )
    if lo == hi:
        lines.append(f"NOTE: {lo} is the only whole number of people the percentages can come "
                     "to as they were reported;")
        lines.append("a coarser percentage would not have pinned it down. It is still a count "
                     "the arithmetic implies,")
        lines.append("not one the source published: if the figure was weighted, no headcount "
                     "follows from it at all.")
        lines.append("Write it as the count these percentages imply, or ask the source what "
                     "it counted.")
    else:
        lines.append("NOTE: a rounded percentage cannot name an exact headcount, so the count is "
                     "a range. Quote the")
        lines.append("range, or ask the source for the number it actually counted. Picking one "
                     "figure out of this")
        lines.append("range and reporting it as if it had been counted is the false precision "
                     "this step exists to stop.")
    if lo < 30:
        if hi < 30:
            lines.append("WARNING: fewer than 30 people underlie this figure. "
                         "Do not report it as a percentage alone.")
        else:
            lines.append(f"WARNING: as few as {lo} people may underlie this figure. "
                         "Do not report it as a percentage alone.")
    return "\n".join(lines), {"final_lo": lo, "final_hi": hi, "fits": True}


def do_risk(args):
    """Convert a relative change into the change the reader can act on.

    Under --basis proportion that is percentage points and an NNT. Under
    --basis measure it is the two amounts and their difference in the source's
    own unit: a duration, a score or a sum of money has no events to count, so
    percentage points and NNT do not exist for it and are not printed."""
    measure = require_basis(args, "risk") == "measure"
    unit = (getattr(args, "unit", None) or "").strip()
    if measure and not unit:
        die("--basis measure needs --unit: the unit the source measured in.\n"
            '  --unit days   --unit minutes   --unit "dollars per order"\n'
            '  --unit "points on the scale"\n'
            "Naming the unit is what stops the answer being one more unlabelled number,\n"
            "and it is the measured variable Step 1 question 1 asks for. Add it and rerun.\n"
            "Where the source never says what it measured, record the outcome as\n"
            "[NOT IN SOURCE] and do not convert the figure at all.")
    if not measure and unit:
        die("--unit belongs to --basis measure.\n"
            "Under --basis proportion the figures are already percentages of a counted\n"
            "group, so the unit is fixed: percentage points.\n"
            "\n"
            "What to do instead:\n"
            f"  1. If {unit!r} names the group being counted -- sessions, firms,\n"
            "     respondents -- the figures really are proportions. Drop --unit and\n"
            "     rerun; name the group in The Read's denominator line instead, where it\n"
            "     belongs.\n"
            f"  2. If the figures are measured amounts in {unit!r} -- days, minutes,\n"
            "     money, points on a scale -- rerun with\n"
            f"     --basis measure --unit {unit!r}.")

    if args.treated is not None or args.control is not None:
        if args.treated is None or args.control is None:
            die("risk mode with observed rates needs both --treated and --control")
        if measure:
            treated = check_amount(args.treated, "--treated", unit, is_comparator=False)
            control = check_amount(args.control, "--control", unit)
        else:
            treated = check_pct(args.treated, "--treated") / 100.0
            control = check_pct(args.control, "--control") / 100.0
    elif args.baseline is not None and args.relative is not None:
        control = (check_amount(args.baseline, "--baseline", unit) if measure
                   else check_pct(args.baseline, "--baseline") / 100.0)
        if not (-100.0 <= args.relative <= 1000.0):
            die(f"--relative must be between -100 and 1000 percent, got {args.relative}")
        treated = control * (1.0 + args.relative / 100.0)
        if treated < 0:
            die("implied treated figure is negative; check --baseline and --relative")
        if not measure and treated > 1.0:
            die(f"implied treated rate is {treated * 100:.1f}%, above 100%. "
                "A relative change this large is incompatible with this baseline; "
                "check whether the source's baseline is a rate or a count. If the "
                "baseline is a measured amount -- days, minutes, money, scale points "
                "-- rerun with --basis measure --unit <unit>.")
    else:
        die("risk mode needs either --treated and --control, or --baseline and --relative")

    absolute = treated - control
    if control == 0:
        die("control rate is zero; relative risk is undefined. Report absolute change only.")
    rel = (treated - control) / control

    lines = []
    if measure:
        lines.append(f"Comparator (baseline) amount  : {control:.3f} {unit}")
        lines.append(f"Exposed / treated amount      : {treated:.3f} {unit}")
        lines.append(f"ABSOLUTE change               : {absolute:+.3f} {unit}")
        lines.append(f"RELATIVE change               : {rel * 100:+.1f}%")
        lines.append(f"Ratio of the two amounts      : {treated / control:.3f}")
        lines.append("Number needed to treat/expose : not applicable. A measured amount "
                     "has no events")
        lines.append("                                to count, so NNT is undefined here.")
        lines.append("")
        lines.append(f"Lead with the {abs(absolute):.3g} {unit}, not the "
                     f"{abs(rel * 100):.0f}%: \"{control:.3g} {unit} against "
                     f"{treated:.3g} {unit}\" is the same")
        lines.append("fact and cannot be misread as a share of people. There are no "
                     "percentage points")
        lines.append(f"in this figure and no headcount behind it -- it is a ratio of two "
                     f"amounts in {unit}.")
        lines.append("A difference between two averages also does not say how many people "
                     "moved, by how")
        lines.append("much, or whether the two spreads overlap. Ask for the SD or IQR and "
                     "the n behind")
        lines.append("each group, and record either as [NOT IN SOURCE] where the source "
                     "does not give it.")
        return "\n".join(lines), {
            "absolute": absolute,
            "relative_pct": rel * 100,
            "nnt": None,
            "unit": unit,
            "basis": "measure",
        }

    lines.append(f"Comparator (baseline) rate    : {control * 100:.3f}%")
    lines.append(f"Exposed / treated rate        : {treated * 100:.3f}%")
    lines.append(f"ABSOLUTE change               : {absolute * 100:+.3f} percentage points")
    lines.append(f"RELATIVE change               : {rel * 100:+.1f}%")
    lines.append(f"Risk ratio                    : {treated / control:.3f}")
    if abs(absolute) < 1e-12:
        # No difference is a finding, and often the finding -- Step 1 question 7
        # sends you looking for exactly this. Refusing to print it threw away the
        # answer along with the NNT that genuinely does not exist.
        lines.append("Number needed to treat/expose : not applicable. The two rates are "
                     "the same, so there")
        lines.append("                                is no extra outcome to count.")
        lines.append("")
        lines.append("ABSOLUTE CHANGE IS ZERO. The two rates are identical, which is a "
                     "finding and not")
        lines.append("an error: write it as \"no difference\" and give both rates and both "
                     "denominators.")
        lines.append("A null result stated plainly is the line Step 1 question 7 asks you "
                     "to find, and it")
        lines.append("is the one most often left out of the headline.")
        return "\n".join(lines), {
            "absolute_pp": 0.0,
            "relative_pct": 0.0,
            "nnt": None,
            "nnt_word": None,
            "basis": "proportion",
        }
    nnt = 1.0 / abs(absolute)
    good = absolute > 0 if getattr(args, "outcome", "adverse") == "favourable" else absolute < 0
    word = "benefit" if good else "harm"
    lines.append(f"Number needed to treat/expose : {math.ceil(nnt)}  "
                 f"(one extra {word} per {math.ceil(nnt)} people)")
    lines.append("")
    if control < 0.10:
        lines.append(
            f"The relative figure reads {abs(rel * 100):.0f}% because the baseline is only "
            f"{control * 100:.3g}%. On a small baseline any relative change looks large. "
            f"Lead with the {abs(absolute * 100):.3g} percentage point figure.")
    else:
        lines.append(
            f"The relative figure reads {abs(rel * 100):.0f}% against a baseline of "
            f"{control * 100:.3g}%. Lead with the {abs(absolute * 100):.3g} percentage "
            "point figure; the relative one is the same fact divided by the baseline.")
    return "\n".join(lines), {
        "absolute_pp": absolute * 100,
        "relative_pct": rel * 100,
        "nnt": math.ceil(nnt),
        "nnt_word": word,
        "basis": "proportion",
    }


def headcount(pct, n: int) -> str:
    """The people a reported percentage of n can stand for, as printable text."""
    lo, hi = count_range(n, n, pct, places_of(pct))
    if lo > hi:
        return f"no whole number of people out of {n} comes to {written(pct)}%"
    return show_range(lo, hi, "people")


def do_interval(args):
    if require_basis(args, "interval") == "measure":
        die("interval does not apply to a measured amount.\n"
            "A Wilson or Newcombe interval is defined for a proportion of a counted\n"
            "group; the precision of a difference between two averages depends on the\n"
            "spread inside each group, which this script is not given and cannot\n"
            "compute.\n"
            "\n"
            "What to do instead:\n"
            "  1. Where the source publishes its own confidence interval, SD or SE for the\n"
            "     difference, quote the published one and say which document it came from.\n"
            "  2. Where it does not, record [NOT IN SOURCE] and say in The Read that the\n"
            "     precision of the difference cannot be assessed. Do not compute one from\n"
            "     the two averages alone -- that interval would be invented.\n"
            "  3. Use --basis proportion only for a share of a counted group.", code=3)
    sample = getattr(args, "sample", None)
    if sample is None:
        die("interval mode requires --sample probability or --sample nonprobability.\n"
            "  --sample probability    : a named sampling frame with known selection\n"
            "                            probabilities -- an address-based or RDD-recruited\n"
            "                            panel, a full membership list.\n"
            "  --sample nonprobability : whoever turned up -- an opt-in panel, a customer\n"
            "                            list, a webinar list, a river sample, your own\n"
            "                            users. Almost every vendor survey.\n"
            "Only the first kind has a margin of error to compute, so the script cannot\n"
            "assume. If the source does not say which it is, that is [NOT IN SOURCE] and\n"
            "the answer is nonprobability until it says otherwise.")
    if sample == "nonprobability":
        die("non-probability sample. No interval computed.\n"
            "AAPOR permits no measure of precision without a specified and validated\n"
            "model, and an opt-in panel, customer list, webinar list or river sample\n"
            "has none.\n"
            "\n"
            "What to do instead:\n"
            "  1. Stop at the definition comparison. Report each source's figure with its\n"
            "     own question wording, population and field dates attached, as a range,\n"
            "     and never as one reconciled number.\n"
            "  2. Say in The Read that no margin of error exists for this sample, rather\n"
            "     than leaving the precision line blank. That absence is a finding.\n"
            "  3. Where the source publishes a margin of error anyway, quote it as the\n"
            "     source's claim and note that AAPOR does not support one without a\n"
            "     specified and validated model.\n"
            "  4. If this really is a probability sample -- a named frame with known\n"
            "     selection probabilities -- rerun with --sample probability and name the\n"
            "     frame in The Read.", code=3)

    n1 = check_n(args.n, "--n")
    p1 = check_pct(args.pct, "--pct") / 100.0
    lo1, hi1 = wilson(p1, n1)
    lines = []
    lines.append(f"Sample A: {written(args.pct)}% of n={n1}  ->  {headcount(args.pct, n1)}")
    lines.append(f"  95% Wilson interval         : {lo1 * 100:.1f}% to {hi1 * 100:.1f}%  "
                 f"(width {(hi1 - lo1) * 100:.1f} pts)")
    out = {"a_lo": lo1 * 100, "a_hi": hi1 * 100}

    if args.n2 is not None or args.pct2 is not None:
        if args.n2 is None or args.pct2 is None:
            die("comparing two samples needs both --n2 and --pct2")
        n2 = check_n(args.n2, "--n2")
        p2 = check_pct(args.pct2, "--pct2") / 100.0
        lo2, hi2 = wilson(p2, n2)
        dlo, dhi = newcombe_diff(p1, n1, p2, n2)
        lines.append(f"Sample B: {written(args.pct2)}% of n={n2}  ->  "
                     f"{headcount(args.pct2, n2)}")
        lines.append(f"  95% Wilson interval         : {lo2 * 100:.1f}% to {hi2 * 100:.1f}%  "
                     f"(width {(hi2 - lo2) * 100:.1f} pts)")
        lines.append("")
        lines.append(f"Difference A minus B          : {(p1 - p2) * 100:+.1f} percentage points")
        lines.append(f"  95% Newcombe interval       : {dlo * 100:+.1f} to {dhi * 100:+.1f} "
                     "percentage points")
        if dlo <= 0.0 <= dhi:
            lines.append("  VERDICT: the interval includes zero. This gap is inside sampling noise.")
            lines.append("  Do not write that one is higher than the other.")
        else:
            lines.append("  VERDICT: the interval excludes zero on sampling error alone.")
        lines.append("  Newcombe assumes two independent probability samples drawn from the SAME")
        lines.append("  population. Across two different reports with different frames it does not")
        lines.append("  apply. Sampling error is also the smallest of the differences between two")
        lines.append("  surveys: question wording, population and field dates are usually larger.")
        out.update({"diff_lo": dlo * 100, "diff_hi": dhi * 100})
    lines.append("")
    lines.append("These intervals assume simple random sampling. A weighted panel has a")
    lines.append("design effect they do not model, which widens the true one: Gallup")
    lines.append("publishes a margin of error of +/-1.0 points where this script computes")
    lines.append("about +/-0.6 on the same n and percentage. Where the source publishes its")
    lines.append("own margin of error and it is wider, use the published one.")
    return "\n".join(lines), out


# --------------------------------------------------------------------------- #
# verify
# --------------------------------------------------------------------------- #

def approx(got, want, tol, label, failures):
    if abs(got - want) > tol:
        failures.append(f"{label}: expected {want}, got {got:.4f}")


class _Args:
    """Bare namespace for calling the mode functions directly under --verify."""

    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getattr__(self, name):  # any option not set is simply absent
        return None


def _expect_exit(fn, args, code, label, failures, contains=()):
    """Assert a guard fires, and that its message says how to recover.

    The guard's own stderr line is captured so that the only stderr --verify
    produces is a real failure, and so that `contains` can be checked against it:
    a refusal that says what is wrong but not what to do instead is the complaint
    this script keeps earning, and it is a regression worth failing on."""
    real_stderr, sys.stderr = sys.stderr, io.StringIO()
    try:
        fn(args)
    except SystemExit as exc:
        said = sys.stderr.getvalue()
        if exc.code != code:
            failures.append(f"{label}: expected exit {code}, got exit {exc.code}")
        for needle in contains:
            if needle not in said:
                failures.append(f"{label}: the refusal no longer tells the user "
                                f"how to recover; {needle!r} is missing from it")
        return
    finally:
        sys.stderr = real_stderr
    failures.append(f"{label}: expected exit {code}, but the call succeeded")


def do_verify():
    """Assert the worked examples printed in SKILL.md. Exit non-zero on mismatch."""
    failures = []

    # 1. count -------------------------------------------------------------
    text, r = do_count(_Args(n=200, pct=62.0, then=[18.0], basis="proportion"))
    if (r["final_lo"], r["final_hi"]) != (22, 23):
        failures.append("count example: expected 22 or 23 people, got "
                        f"{r['final_lo']} to {r['final_hi']}")
    if "WARNING: fewer than 30 people" not in text:
        failures.append("count example: the under-30 warning no longer fires for 22 or 23")

    # 1b. a percentage is already rounded, so it names a band of headcounts and
    #     never one counted number. 62% of 200 is any of 123, 124 or 125.
    text, r = do_count(_Args(n=200, pct=62.0, then=[], basis="proportion"))
    if (r["final_lo"], r["final_hi"]) != (123, 125):
        failures.append("62% of 200 should be 123 to 125 people, got "
                        f"{r['final_lo']} to {r['final_hi']}")
    if "124 of 200 respondents" in text:
        failures.append("62% of 200 is printed as an exact count of 124 respondents; "
                        "a rounded percentage cannot name one")

    # 1c. reported precision is what narrows the band: 62.0% pins it to 124.
    text, r = do_count(_Args(n=200, pct=ReportedPct("62.0"), then=[], basis="proportion"))
    if (r["final_lo"], r["final_hi"]) != (124, 124):
        failures.append("62.0% of 200 should pin the count to 124, got "
                        f"{r['final_lo']} to {r['final_hi']}")
    if "62.0% of 200" not in text:
        failures.append("62.0% is echoed as 62%, losing the precision the source reported")

    # 1d. some percentages fit no whole number of people at the stated n
    text, r = do_count(_Args(n=7, pct=50.0, then=[], basis="proportion"))
    if r["fits"] or r["final_lo"] is not None:
        failures.append("50% of n=7 fits no whole number of people; the script reported one")
    if "not recoverable" not in text:
        failures.append("50% of n=7 should say the denominator is not recoverable")

    # 2. risk from baseline + relative -------------------------------------
    _, r = do_risk(_Args(baseline=2.0, relative=-30.0, outcome="adverse", basis="proportion"))
    approx(r["absolute_pp"], -0.60, 0.005, "risk example absolute change (pp)", failures)
    approx(r["relative_pct"], -30.0, 0.01, "risk example relative change (%)", failures)
    if r["nnt"] != 167:
        failures.append(f"risk example NNT: expected 167, got {r['nnt']}")
    if r["nnt_word"] != "benefit":
        failures.append(f"risk example NNT label: expected 'benefit', got {r['nnt_word']}")

    # 3. Wilson, one proportion --------------------------------------------
    text, r = do_interval(_Args(n=200, pct=62.0, sample="probability", basis="proportion"))
    approx(r["a_lo"], 55.1, 0.1, "Wilson lower bound (%)", failures)
    approx(r["a_hi"], 68.4, 0.1, "Wilson upper bound (%)", failures)
    if "123 to 125 people" not in text:
        failures.append("interval mode still turns a rounded 62% of 200 into an exact headcount")

    # 4. Newcombe, two proportions -----------------------------------------
    _, r = do_interval(_Args(n=200, pct=62.0, n2=180, pct2=57.0, sample="probability",
                          basis="proportion"))
    approx(r["diff_lo"], -4.8, 0.15, "Newcombe difference lower bound (pp)", failures)
    approx(r["diff_hi"], 14.7, 0.15, "Newcombe difference upper bound (pp)", failures)
    if not (r["diff_lo"] <= 0.0 <= r["diff_hi"]):
        failures.append("Newcombe difference interval should include zero for the 62/57 example")

    # 5. a measured amount is not a proportion, and the script must say so ---
    #    "34% faster" and "34% of respondents" arrive here as the same number 34.
    #    Following SKILL.md on a duration once produced "21 of 61 respondents" and
    #    "-21.080 percentage points, NNT 5" from a trial that counted neither.
    _expect_exit(do_count, _Args(n=61, pct=34.0, then=[], basis="measure"), 3,
                 "count refuses a measured amount", failures,
                 contains=("--basis measure --unit days", "--basis proportion",
                           "[NOT IN SOURCE]"))
    _expect_exit(do_interval, _Args(n=61, pct=34.0, sample="probability",
                                    basis="measure"), 3,
                 "interval refuses a measured amount", failures,
                 contains=("[NOT IN SOURCE]", "--basis proportion"))
    _expect_exit(do_count, _Args(n=61, pct=34.0, then=[]), 2,
                 "count requires --basis", failures,
                 contains=("--basis proportion", "--basis measure"))
    _expect_exit(do_risk, _Args(baseline=62.0, relative=-34.0), 2,
                 "risk requires --basis", failures,
                 contains=("--basis proportion", "--basis measure"))
    _expect_exit(do_interval, _Args(n=61, pct=34.0, sample="probability"), 2,
                 "interval requires --basis", failures,
                 contains=("--basis proportion", "--basis measure"))
    _expect_exit(do_risk, _Args(baseline=62.0, relative=-34.0, basis="measure"), 2,
                 "measure basis requires --unit", failures,
                 contains=("--unit days", "[NOT IN SOURCE]"))
    _expect_exit(do_risk, _Args(baseline=2.0, relative=-30.0, basis="proportion",
                                unit="days"), 2,
                 "--unit is refused under --basis proportion", failures,
                 contains=("--basis measure", "Drop --unit"))
    # 5a. a comparator of zero is undefined; the other side of the comparison is
    #     not. "Defects per release fell from 5 to 0" is ordinary correct work,
    #     and refusing it would be over-rejection dressed up as rigour.
    _expect_exit(do_risk, _Args(treated=1.0, control=0.0, basis="measure",
                                unit="defects per release"), 2,
                 "a comparator of zero is refused in measure mode", failures,
                 contains=("difference between them directly",))
    _expect_exit(do_risk, _Args(treated=-3.0, control=5.0, basis="measure",
                                unit="NPS points"), 2,
                 "a negative amount is refused in measure mode", failures,
                 contains=("scale is signed", "drop the relative"))
    _, r = do_risk(_Args(treated=0.0, control=5.0, basis="measure",
                         unit="defects per release"))
    approx(r["absolute"], -5.0, 1e-9, "a measured outcome falling to zero", failures)
    approx(r["relative_pct"], -100.0, 1e-9,
           "relative change for an outcome falling to zero", failures)

    # 5b. measure mode converts in the source's own unit, and prints no
    #     percentage points, no headcount and no NNT.
    text, r = do_risk(_Args(baseline=62.0, relative=-34.0, basis="measure", unit="days"))
    approx(r["absolute"], -21.08, 0.005, "measure-mode absolute change (days)", failures)
    approx(r["relative_pct"], -34.0, 0.01, "measure-mode relative change (%)", failures)
    if r["nnt"] is not None:
        failures.append(f"measure mode returned an NNT of {r['nnt']}; a duration has no "
                        "events to count")
    if any("percentage point" in ln for ln in text.splitlines()
           if ln.startswith(("Comparator", "Exposed", "ABSOLUTE", "Number needed"))):
        failures.append("measure mode still labels a difference in days as percentage points")
    for needle in ("62.000 days", "40.920 days", "-21.080 days", "not applicable"):
        if needle not in text:
            failures.append(f"measure mode output no longer contains {needle!r}")

    # 6. the guards must actually fire --------------------------------------
    _expect_exit(do_interval, _Args(n=200, pct=62.0, sample="nonprobability",
                                    basis="proportion"), 3,
                 "non-probability sample gate", failures,
                 contains=("--sample probability", "definition comparison"))
    _expect_exit(do_interval, _Args(n=200, pct=62.0, basis="proportion"), 2,
                 "missing-sample gate", failures,
                 contains=("known selection", "[NOT IN SOURCE]"))
    _expect_exit(do_risk, _Args(baseline=50.0, relative=300.0, basis="proportion"), 2,
                 "implied-rate-above-100% guard", failures,
                 contains=("--basis measure",))
    _expect_exit(do_risk, _Args(treated=2.0, control=0.0, basis="proportion"), 2,
                 "zero-control guard", failures)
    _expect_exit(do_count, _Args(n=0, pct=50.0, then=[], basis="proportion"), 2,
                 "n-below-1 guard", failures)

    # 6b. and they must not fire on ordinary correct work. Every command
    #     SKILL.md prints must still run clean under --basis proportion.
    text, r = do_count(_Args(n=61, pct=34.0, then=[], basis="proportion"))
    if (r["final_lo"], r["final_hi"]) != (21, 21) or "21 of 61" not in text:
        failures.append("a real share of a counted group no longer resolves to a "
                        "headcount: 34% of 61 respondents should still be 21 of 61")
    _, r = do_risk(_Args(baseline=62.0, relative=-34.0, basis="proportion"))
    approx(r["absolute_pp"], -21.08, 0.005, "a real 62% rate cut by 34% (pp)", failures)
    if r["nnt"] != 5:
        failures.append(f"a real 62% event rate cut by 34% should still give NNT 5, "
                        f"got {r['nnt']}")
    _, r = do_risk(_Args(treated=1.4, control=2.0, outcome="favourable",
                         basis="proportion"))
    if r["nnt_word"] != "harm":
        failures.append("fewer favourable events should still read as harm, got "
                        f"{r['nnt_word']}")
    # A null result is a finding, not bad input. Refusing it threw away the two
    # rates along with the NNT that genuinely does not exist.
    text, r = do_risk(_Args(treated=2.0, control=2.0, basis="proportion"))
    if r["nnt"] is not None or r["absolute_pp"] != 0.0:
        failures.append("two identical rates should report a zero difference and no NNT, "
                        f"got absolute {r['absolute_pp']} and NNT {r['nnt']}")
    for needle in ("ABSOLUTE CHANGE IS ZERO", "no difference", "not applicable"):
        if needle not in text:
            failures.append(f"the zero-difference result no longer says {needle!r}; a "
                            "null finding must still be printed, not refused")

    # 7. the prose in SKILL.md must still say what the script computes ------
    skill_md = SKILL_ROOT / "SKILL.md"
    if not skill_md.is_file():
        failures.append(f"SKILL.md not found at {skill_md}")
    else:
        md = skill_md.read_text(encoding="utf-8")
        for needle in (
            "123 to 125 people, then 22 or 23 of those",
            "22 or 23 of 200",
            "0.6 percentage point",
            "NNT 167",
            "-4.8 to +14.7",
            "--sample probability",
            "50% of conclusions and 18% of titles",
            "--basis proportion",
            "--basis measure --unit days",
            "21 days, not 21 percentage points",
            "do not stop there",
        ):
            if needle not in md:
                failures.append(
                    f"SKILL.md no longer contains the worked-example text {needle!r}")
        # Every runnable command SKILL.md prints must carry the declarations the
        # script requires. A copy-pasteable line missing one hands the reader an
        # error where they expected an answer, which is how the flag gets quietly
        # dropped from the instructions again.
        for line in md.splitlines():
            if "scripts/denominator.py " not in line:
                continue
            shown = line.strip().strip("|` ")[:72]
            for mode in ("count", "risk", "interval"):
                if f"denominator.py {mode} " in line and "--basis " not in line:
                    failures.append(f"SKILL.md prints a {mode} command with no "
                                    f"--basis: {shown}")
            if "denominator.py interval " in line and "--sample " not in line:
                failures.append(f"SKILL.md prints an interval command with no "
                                f"--sample: {shown}")

    if failures:
        for f in failures:
            print(f"VERIFY FAIL: {f}", file=sys.stderr)
        print(f"denominator.py --verify: {len(failures)} check(s) failed", file=sys.stderr)
        raise SystemExit(1)
    print("VERIFY OK: 7 worked examples, 6 rounding checks, 14 input guards, "
          "5 over-rejection checks, 11 SKILL.md strings and every command line "
          "SKILL.md prints all match.")
    return 0


# --------------------------------------------------------------------------- #

def build_parser():
    p = argparse.ArgumentParser(
        prog="denominator.py",
        description="Denominator arithmetic for study and survey appraisal.",
    )
    p.add_argument("--verify", action="store_true",
                   help="reproduce the worked examples in SKILL.md; exit 1 on mismatch")
    sub = p.add_subparsers(dest="mode")

    def add_out(sp):
        sp.add_argument("--out", metavar="PATH",
                        help="also write the result as markdown to PATH (relative to the "
                             "current working directory). Omit to print to stdout only.")

    def add_basis(sp, subject):
        sp.add_argument("--basis", choices=BASIS_CHOICES,
                        help=f"REQUIRED. {subject} proportion = a share of a "
                             "counted group (\"62%% of the 200 firms\", \"34%% of "
                             "respondents\", \"a 2%% churn rate\"). measure = a measured "
                             "amount or a change in one (\"34%% faster\", \"25%% shorter "
                             "cycle time\", a baseline of 62 days). Only a proportion has a "
                             "headcount behind it or percentage points inside it")

    c = sub.add_parser("count", help="chase a percentage of a percentage back to a headcount")
    c.add_argument("--n", type=int, required=True, help="stated sample size")
    c.add_argument("--pct", type=ReportedPct, required=True,
                   help="first percentage, 0-100. Write it exactly as the source printed "
                        "it: 62 is read as 61.5-62.5%%, 62.0 as 61.95-62.05%%")
    c.add_argument("--then", type=ReportedPct, nargs="*", default=[],
                   help="further percentages applied to the previous subset")
    add_basis(c, "What is --pct a percentage OF?")

    r = sub.add_parser("risk", help="absolute change, relative change and number needed to treat")
    r.add_argument("--baseline", type=float, help="comparator event rate in percent")
    r.add_argument("--relative", type=float,
                   help="reported relative change in percent, e.g. -30 for a 30 percent reduction")
    r.add_argument("--treated", type=float, help="observed exposed/treated rate in percent")
    r.add_argument("--control", type=float, help="observed comparator rate in percent")
    r.add_argument("--outcome", choices=("adverse", "favourable"), default="adverse",
                   help="is the counted event bad (death, error, churn) or good (response, "
                        "survival, adoption)? Controls the benefit/harm label on the NNT. "
                        "Applies under --basis proportion")
    r.add_argument("--unit", metavar="UNIT",
                   help="REQUIRED with --basis measure: the unit the source measured in, "
                        "e.g. days, minutes, \"dollars per order\", \"points on the "
                        "scale\". Not used under --basis proportion")
    add_basis(r, "What are --baseline, --treated and --control figures OF?")

    i = sub.add_parser("interval", help="Wilson interval, and the difference between two surveys")
    i.add_argument("--n", type=int, required=True, help="sample size A")
    i.add_argument("--pct", type=ReportedPct, required=True, help="percentage A, 0-100")
    i.add_argument("--n2", type=int, help="sample size B")
    i.add_argument("--pct2", type=ReportedPct, help="percentage B, 0-100")
    i.add_argument("--sample", choices=("probability", "nonprobability"),
                   help="REQUIRED. probability = a stated sampling frame with known selection "
                        "probabilities. nonprobability = opt-in panel, customer list, webinar "
                        "list, river sample, most vendor surveys. Exits 3 on nonprobability")
    add_basis(i, "What is --pct a percentage OF?")

    for sp in (c, r, i):
        add_out(sp)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.verify:
        return do_verify()
    if not args.mode:
        die("no mode given. Use one of: count, risk, interval. Or --verify.")
    if args.mode == "count":
        text, _ = do_count(args)
    elif args.mode == "risk":
        text, _ = do_risk(args)
    else:
        text, _ = do_interval(args)
    print(text)
    if getattr(args, "out", None):
        dest = Path(args.out)
        if not dest.is_absolute():
            dest = Path.cwd() / dest
        if SKILL_ROOT in dest.resolve().parents or dest.resolve() == SKILL_ROOT:
            die(f"refusing to write inside the skill directory: {dest}")
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("```\n" + text + "\n```\n", encoding="utf-8")
        except OSError as exc:
            die(f"could not write {dest}: {exc}")
        print(f"\nWrote {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
