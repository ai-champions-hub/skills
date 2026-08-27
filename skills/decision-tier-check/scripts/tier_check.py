#!/usr/bin/env python3
"""tier_check.py - route a task to one of four AI-use modes, deterministically.

Reads a small answers file (YAML or JSON) containing the four questions plus any
exposure flags, applies a fixed, ordered rule set, and writes a dated ruling
document plus a one-line record the user can point at later.

The routing is deliberately mechanical. A model asked "should I use AI here?"
drifts toward yes. A rule table does not.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import io
import itertools
import json
import re
import sys
import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = SKILL_ROOT / "assets" / "examples"
SKILL_MD = SKILL_ROOT / "SKILL.md"

MODES = {
    "SELF": "Do it yourself",
    "WATCH": "AI with you watching",
    "GATE": "AI with a named check gate",
    "NO-AI": "Do not automate",
}

# Single source of truth for rule id -> mode. route() reads it, --verify asserts
# SKILL.md's published tables against it, so prose and code cannot drift apart.
RULE_MODES = {
    "S1": "NO-AI",
    "S2": "NO-AI",
    "S3": "NO-AI",
    "S4": "NO-AI",
    "S4b": "NO-AI",
    "S5": "NO-AI",
    "R1": "SELF",
    "R2": "SELF",
    "R3": "SELF",
    "R3b": "SELF",
    "R4": "GATE",
    "R5": "GATE",
    "R6": "GATE",
    "R7": "WATCH",
    "R8": "WATCH",
}

ALLOWED = {
    "checkable": ["mechanical", "spot", "none"],
    "reversible": ["cheap", "costly", "irreversible"],
    "specified": ["named", "described"],
    "blast": ["nuisance", "material", "severe"],
}

ALLOWED_EXPOSURE = [
    "payment_or_identity",
    "licensed_conclusion",
    "recording_consent_unresolved",
    "personal_data_in_consumer_tool",
    "privilege_or_mnpi",
    "none",
]

ALLOWED_STAGES = ["gather", "analyse", "draft", "decide", "execute"]

# A real check says what is held against what. At least one of these must appear.
SPECIFIC_CHECK = [
    "against", "compare", "compares", "recompute", "recomputes", "trace", "traces",
    "cite", "cited", "cites", "sample", "samples", "match", "matches", "tie out",
    "ties out", "reconcile", "reconciles", "verbatim", "page", "pages", "cell",
    "cells", "line item", "line items", "source document", "footnote", "footnotes",
]

MIN_CHECK_WORDS = 8

# gate.authority.note is the words behind the answer, printed into the record line's
# neighbourhood and read by a colleague in a year. Three words is not a record. This floor
# is on length only - no wording of yours is matched against a list in the block form.
MIN_AUTHORITY_WORDS = 4

NON_ROLES = [
    "ai", "the ai", "the model", "the assistant", "claude", "chatgpt", "copilot",
    "gemini", "someone", "somebody", "a human", "the team", "the group",
    "whoever", "anyone", "a reviewer", "the reviewer", "an analyst", "staff", "everyone",
    "us", "we", "the firm", "the office", "management", "leadership", "tbd",
]

# A checker holding only the output and their own recollection is a rubber stamp.
# gate-design.md names exactly this as the disqualifying case; the validator now knows it.
NON_SOURCES = [
    "memory", "their memory", "my memory", "from memory", "recollection",
    "the output", "the ai output", "the model output", "the draft", "the summary",
    "the response", "experience", "judgment", "judgement", "the model", "the ai",
    "common sense", "nothing", "n/a", "na", "tbd", "itself",
]

# The fourth part of the four-part test in references/gate-design.md, and the part the
# document calls "the overruled gate": a checker whose objection the schedule ignores is a
# witness, not a gate. It is two questions, not one - what happens to the work, and whether
# anything waits while that happens - and gate.authority can be written either way:
#
#   authority: {work_waits: true, note: "they bin the draft and rewrite it themselves; the
#              ticket stays open in their queue until they are happy"}
#
# is the block form, where the halves are asked separately and NOTHING the requester wrote is
# matched against a word list. The two lists below exist only for the older one-sentence form,
# where the halves have to be read out of free prose. That reading is lexical, so it will
# always miss some honest phrasing - "they bin it and write it themselves" is a return and
# says nothing on this list about sending anything "back" - and a user cannot escape a lexical
# refusal by thinking harder. So the lists are wide, and the refusal they raise hands the user
# the block form rather than telling them to find a better word. Widening them can only accept
# more; the concession list below, and work_waits: false, are what actually refuse a gate that
# cannot hold the work.
AUTHORITY_RETURN = [
    "back", "return", "returns", "returned", "reject", "rejects", "rejected",
    "refuse", "refuses", "refused", "veto", "vetoes", "vetoed", "withhold",
    "withholds", "withheld", "block", "blocks", "blocked", "approve", "approves",
    "approved", "approval", "unapproved", "sign", "signs", "signed", "signature",
    "signoff",
    # The drafter is often the AI, so there is nobody to send work "back" to and the true
    # answer is that the checker throws it away and writes it. These are that answer.
    "bin", "bins", "binned", "discard", "discards", "discarded", "scrap", "scraps",
    "scrapped", "delete", "deletes", "deleted", "spike", "spiked", "throws it away",
    "throw it away", "thrown away", "throws it out", "throw it out",
    "redo", "redoes", "redone", "redraft", "redrafts", "redrafted", "redrafting",
    "rewrite", "rewrites", "rewritten", "rewriting", "rework", "reworks", "reworked",
    "start again", "starts again", "starts over", "start over", "from scratch",
    "does it themselves", "do it themselves", "does it herself", "does it himself",
    "writes it themselves", "write it themselves", "writes it herself",
    "writes it himself", "amend", "amends", "amended", "correct", "corrects",
    "corrected", "not accepted", "does not accept", "fails", "failed",
]

AUTHORITY_WAIT = [
    "wait", "waits", "waiting", "waited", "hold", "holds", "held", "holding",
    "pause", "pauses", "paused", "stop", "stops", "stopped", "halt", "halts",
    "halted", "delay", "delays", "delayed", "slip", "slips", "slipped",
    "postpone", "postpones", "postponed", "until", "does not go", "does not ship",
    "does not send", "does not publish", "does not proceed", "nothing goes out",
    "nothing goes", "nothing ships", "deadline moves", "moves the deadline",
    "move the deadline", "not filed", "not sent", "not published", "not released",
    "not issued", "not printed", "not circulated", "nothing is sent", "nothing is filed",
    "nothing is published", "nothing is released", "nothing is issued",
    "nothing is printed", "nothing is circulated", "nothing leaves", "does not leave",
    # Work that sits in a queue rather than against a deadline waits without anyone
    # using the word - the commonest shape in support, ticketing and case work.
    "stays open", "stay open", "stays with", "still open", "remains open",
    "remain open", "reopened", "in their queue", "in her queue", "in his queue",
    "in the queue", "outstanding", "unresolved", "not closed", "does not close",
    "stays in draft", "remains in draft", "does not get sent", "does not get filed",
    "does not get published", "no send slot", "nobody sees it", "not acted on",
    "not relied on", "does not count",
]

# Wording that concedes the gate has no authority. This is the half people answer honestly
# and then route to GATE anyway, so it is matched inside the sentence rather than whole.
# Every entry has to be concessive wherever it lands in a sentence, because this list refuses
# the answer outright: a bare "advisory" would reject "the Head of Advisory sends it back and
# publication waits until she approves", and a bare "none" would reject "none of it goes out
# until she approves", which is the strongest form the answer takes. Neither needs an entry -
# an answer that is only the word "none" states neither half, so the both-halves test below
# refuses it anyway, and it does so without telling the requester the opposite of what they
# wrote.
NON_AUTHORITY = [
    "anyway", "advisory only", "only advisory", "purely advisory", "advisory capacity",
    "advisory role", "is advisory", "are advisory", "no authority", "without authority",
    "not authorised", "not authorized", "no power", "no veto", "for information only",
    "informational", "fyi", "rubber stamp", "a formality", "in name only",
    "after the fact", "after it has gone out", "after it goes out", "after publication",
    "cannot stop", "cannot hold", "cannot block", "cannot reject", "cannot refuse",
    "out regardless", "goes regardless", "ahead regardless", "ships regardless",
    "sent regardless", "published regardless", "proceeds regardless", "regardless of what",
    "regardless of her", "regardless of his", "can be overruled", "can be overridden",
    "can override", "overruled by", "overridden by", "overrides her", "overrides him",
    "n a", "tbd", "unknown", "not sure", "unclear",
]

# Hard stop S1 fires on a flag someone has to remember to set, and nothing else in this
# script reads the task text. A missed flag would produce a clean, authoritative
# NON-refusal on exactly the task class that must be refused, so these phrases in the
# task or in any of the four notes stop the ruling until the flag is set or the wording
# is corrected. This can only add a refusal; it can never remove one.
S1_TEXT_SIGNALS = [
    "wire", "wire transfer", "wire instruction", "wire instructions",
    "bank details", "banking details", "bank account", "account details",
    "account number", "sort code", "routing number", "routing code", "aba number",
    "iban", "swift code", "bic code", "payee details", "beneficiary account",
    "payment authorisation", "payment authorization", "remittance details",
    "ssn", "social security number", "national insurance number",
    "passport", "passport number", "date of birth", "dob",
    "driving licence", "driver's license", "drivers licence", "drivers license",
    "identity verification", "verify identity", "verify their identity",
    "confirm their identity", "kyc",
]


def _bare(text: str) -> str:
    """Reduce a role or source to the shape the lists above name.

    An article, a possessive, a leading "own" or a trailing "itself" does not change
    what was offered, so "Reviewer", "an analyst", "the output itself" and "his own
    judgment" all reduce to an entry in the list rather than slipping past an exact
    string match.
    """
    s = " ".join(re.sub(r"[^a-z ]", " ", text.lower()).split())
    s = re.sub(r"^(?:the|a|an|my|our|your|his|her|their|its)\s+", "", s)
    s = re.sub(r"^own\s+", "", s)
    s = re.sub(r"\s+(?:itself|themselves|himself|herself)$", "", s)
    return s


NON_ROLES_BARE = {_bare(r) for r in NON_ROLES}
NON_SOURCES_BARE = {_bare(s) for s in NON_SOURCES}


def _flatten(text: str) -> str:
    """Lowercase, drop punctuation, collapse spaces and pad, so a phrase match is word-exact.

    Padding both the haystack and the phrase means "wire" matches "the wire went out"
    but not "wireframe", and "driver's license" matches however it was punctuated.
    """
    return " " + " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()) + " "


S1_SIGNALS_FLAT = sorted({_flatten(p) for p in S1_TEXT_SIGNALS})

# The one-sentence form of gate.authority has to find both halves in free prose, and a hand
# list of words is always one inflection and one industry short of the answer someone honestly
# wrote: "the editor spikes it", "the ticket is reopened", "the grant application is not
# submitted", "the client meeting moves". These cover the shapes rather than the words, so the
# lists above only have to carry the multi-word phrases a stem cannot reach. Both are read in
# the accepting direction only - what refuses a gate that cannot hold the work is NON_AUTHORITY
# and work_waits: false, neither of which depends on guessing a verb.
AUTHORITY_RETURN_RE = re.compile(
    r"\b(?:"
    r"rewrit\w*|rewrote|redraft\w*|redo|redoes|redone|redoing|rework\w*|reopen\w*|"
    r"reissu\w*|revis\w*|reject\w*|reprint\w*|resubmit\w*|"
    r"return\w*|refus\w*|withh\w*|withheld|veto\w*|block\w*|unapprov\w*|"
    r"bin|bins|binned|discard\w*|scrap|scraps|scrapped|spike\w*|delet\w*|"
    r"amend\w*|correct\w*|fail\w*|bounce\w*|"
    r"start(?:s|ed)? again|start(?:s|ed)? over|from scratch"
    r")\b")

AUTHORITY_WAIT_RE = re.compile(
    r"\b(?:"
    r"wait\w*|hold|holds|holding|held|paus\w*|halt\w*|postpon\w*|defer\w*|"
    r"stay\w*|remain\w*|sits|sit|sat|outstanding|unresolved|meanwhile|until|"
    r"delay\w*|slip\w*|move|moves|moved|shift\w*|reschedul\w*|push(?:ed)? back|"
    r"before anything|before it goes|before it leaves|before it is sent|"
    r"not (?:be |get |yet )?(?:sent|send|submitted|filed|published|issued|released|"
    r"printed|circulated|shared|delivered|posted|uploaded|actioned|used|relied|acted|"
    r"shipped|paid|dispatched|distributed|signed|approved|final|finalised|finalized|"
    r"closed|done|live)"
    r")\b")


def _truth(value):
    """True, False, or None when the answer is not one of the two."""
    if isinstance(value, bool):
        return value
    s = " ".join(str(value).lower().split())
    if s in ("true", "yes", "y", "1", "it waits", "waits", "it does"):
        return True
    if s in ("false", "no", "n", "0", "it does not wait", "it does not"):
        return False
    return None


def _authority_fields(auth) -> dict:
    """Split gate.authority into the two halves, whichever form it was written in.

    Authority is two questions - does the work go back, and does anything wait while it is
    back - and the block form asks them separately, which is why it needs no word matching:

        authority: {work_waits: true, note: "they bin it and rewrite it themselves; the
                    ticket stays open in their queue until they are happy"}

    A plain sentence is still accepted, and then the halves have to be read out of prose.
    """
    if isinstance(auth, dict):
        raw = auth.get("work_waits", auth.get("waits"))
        note = auth.get("note", auth.get("stated"))
        return {"gate_authority_asked": True,
                "gate_authority_waits": raw,
                "gate_authority": ("" if note is None else str(note)).strip()}
    return {"gate_authority_asked": False,
            "gate_authority_waits": None,
            "gate_authority": ("" if auth is None else str(auth)).strip()}


def fail(msg: str, code: int = 2) -> None:
    sys.stderr.write("tier_check: " + msg + "\n")
    sys.exit(code)


def load_answers(path: Path) -> dict:
    if not path.is_file():
        fail(("answers file is a directory, not a file: " if path.is_dir()
              else "answers file not found: ") + str(path))
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        fail("could not read answers file " + str(path) + ": "
             + " ".join(str(exc).split())[:160])
        return {}
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            fail("answers file is not valid JSON: " + str(exc))
    else:
        try:
            import yaml
        except ImportError:
            fail("PyYAML is required to read a .yaml answers file. Use a .json file instead.")
        try:
            data = yaml.safe_load(text)
        except Exception as exc:  # noqa: BLE001 - surfaced to the user, never swallowed
            fail("answers file is not valid YAML: " + " ".join(str(exc).split())[:200])
    if not isinstance(data, dict):
        fail("answers file must contain a mapping of fields, not a list or a bare value")
    return data


def norm_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip().lower()]
    if isinstance(value, list):
        return [str(v).strip().lower() for v in value]
    fail("expected a string or a list, got " + type(value).__name__)
    return []


def validate(a: dict) -> dict:
    out = {}
    for field in ("task", "decided_by"):
        val = a.get(field)
        if not isinstance(val, str) or not val.strip():
            fail("missing required field '" + field + "'. Every ruling needs a task and a named human who owns it.")
        out[field] = val.strip()

    if _bare(out["decided_by"]) in NON_ROLES_BARE:
        fail("'decided_by' is '" + out["decided_by"] + "', which names nobody and cannot be "
             "answerable for the output. Name the role that owns this ruling. This field is "
             "printed in the record line; a ruling decided by nobody is not a ruling.")

    for field, allowed in ALLOWED.items():
        block = a.get(field)
        if isinstance(block, str):
            block = {"verdict": block}
        if not isinstance(block, dict) or "verdict" not in block:
            fail("missing '" + field + ".verdict'. Allowed: " + ", ".join(allowed))
        verdict = str(block["verdict"]).strip().lower()
        if verdict not in allowed:
            fail("'" + field + ".verdict' is '" + verdict + "'. Allowed: " + ", ".join(allowed))
        out[field] = verdict
        note = str(block.get("note", "")).strip()
        if not note:
            fail("'" + field + "' was answered '" + verdict + "' with an empty 'note'. Every "
                 "verdict carries the words behind it - what the requester actually said, or, "
                 "when nobody was there to answer, the inference you drew and labelled "
                 "[assumed]. A ruling that documents its own reasoning as absent is worse than "
                 "no ruling, so no ruling issues until '" + field + ".note' says why.")
        out[field + "_note"] = note

    exposure = [e for e in norm_list(a.get("exposure")) if e and e != "none"]
    for e in exposure:
        if e not in ALLOWED_EXPOSURE:
            fail("unknown exposure flag '" + e + "'. Allowed: " + ", ".join(ALLOWED_EXPOSURE))
    out["exposure"] = exposure

    stages = norm_list(a.get("stage")) or ["gather", "analyse", "draft"]
    for s in stages:
        if s not in ALLOWED_STAGES:
            fail("unknown stage '" + s + "'. Allowed: " + ", ".join(ALLOWED_STAGES))
    out["stage"] = stages

    for field in ("do_minutes", "verify_minutes"):
        val = a.get(field)
        if val is None:
            out[field] = None
            continue
        try:
            out[field] = float(val)
        except (TypeError, ValueError):
            fail("'" + field + "' must be a number of minutes, got: " + repr(val))
        if out[field] < 0:
            fail("'" + field + "' cannot be negative")

    # Both or neither. R2 compares one figure against the other, so a lone figure states
    # nothing and is silently dropped - which is how a task whose verification tax exceeds
    # the saving routes to WATCH instead of SELF, on an answers file that looked complete.
    if (out["do_minutes"] is None) != (out["verify_minutes"] is None):
        given = "do_minutes" if out["do_minutes"] is not None else "verify_minutes"
        missing = "verify_minutes" if given == "do_minutes" else "do_minutes"
        fail("'" + given + "' was given without '" + missing + "'. These two are both or "
             "neither: rule R2 fires when checking costs at least as much as doing, and one "
             "figure on its own cannot say that. Either state both, in the same units and by "
             "the same estimate, or state neither and let the four answers route it.")

    gate = a.get("gate") or {}
    if not isinstance(gate, dict):
        fail("'gate' must be a mapping with 'role', 'check', 'compares_against' and 'authority'")
    out["gate_role"] = str(gate.get("role", "")).strip()
    out["gate_check"] = str(gate.get("check", "")).strip()
    out["gate_source"] = str(gate.get("compares_against", "")).strip()
    out.update(_authority_fields(gate.get("authority")))
    out["answers_assumed"] = bool(a.get("answers_assumed", False))
    out["requested_by"] = str(a.get("requested_by", "")).strip()
    scan_exposure(out)
    return out


def scan_exposure(v: dict) -> None:
    """Refuse to rule when the text reads as payment or identity work and S1 was not flagged.

    Every hard stop depends on the flag being set by hand. This is the one that gets set
    under time pressure, by someone being told the payment is urgent, and urgency is the
    attack - so the task line and the four notes are read for it as well.
    """
    if "payment_or_identity" in v["exposure"]:
        return
    hits = []
    for label, text in (("task", v["task"]),
                        ("checkable.note", v["checkable_note"]),
                        ("reversible.note", v["reversible_note"]),
                        ("specified.note", v["specified_note"]),
                        ("blast.note", v["blast_note"])):
        flat = _flatten(text)
        for phrase in S1_SIGNALS_FLAT:
            if phrase in flat and (label, phrase.strip()) not in hits:
                hits.append((label, phrase.strip()))
    if not hits:
        return
    where = "; ".join(label + ": '" + phrase + "'" for label, phrase in hits[:4])
    fail("this reads as payment or identity work (" + where + ") but the exposure flag "
         "'payment_or_identity' is not set, so no ruling is issued. S1 fires on that flag "
         "alone, and a flag nobody set would have produced a confident non-refusal on the "
         "one task class that must be refused. Either add 'payment_or_identity' to "
         "'exposure' - the ruling then routes to NO-AI on S1, and the substitute is "
         "out-of-band human verification on a number the firm already held - or, if the "
         "wording means something else, say what it actually means, because a record line "
         "that reads as a payment instruction will be read as one in a year.")


def _rule(rule_id: str, text: str) -> tuple:
    """Look the mode up from RULE_MODES so code and published table cannot diverge."""
    return (RULE_MODES[rule_id], rule_id, text)


def route(v: dict) -> tuple:
    """Return (mode, rule_id, rule_text). First match wins. Order is load-bearing."""
    exp = v["exposure"]

    if "payment_or_identity" in exp:
        return _rule("S1", "payment, wire-instruction or identity verification - the named control is out-of-band human verification, so an assistant cannot be the verifier")
    if "licensed_conclusion" in exp:
        return _rule("S2", "the deliverable is a legal, tax, investment, medical or audit conclusion someone else will rely on - a licensed human owns the conclusion")
    if "recording_consent_unresolved" in exp:
        return _rule("S3", "recording or transcription consent is unresolved - resolve consent before any tool touches the audio")
    if "personal_data_in_consumer_tool" in exp:
        return _rule("S4", "the task requires personal or client data in a tool with no enterprise data agreement - change the tool, then re-run this check")
    if "privilege_or_mnpi" in exp:
        return _rule("S4b", "the material is attorney-client privileged, or is unannounced M&A or liquidity information about an operating business - third-party processing can waive privilege and no enterprise agreement undoes that, and MNPI handling is a securities-law question for counsel")
    if v["reversible"] == "irreversible" and v["checkable"] == "none":
        return _rule("S5", "irreversible and unverifiable - there is no test that would catch the error and no way back once it is wrong")

    if v["specified"] == "described" and v["blast"] in ("material", "severe"):
        return _rule("R1", "the targets are described but not named, and a wrong answer is not cheap - specify it first, then re-run this check")
    if v["do_minutes"] is not None and v["verify_minutes"] is not None and v["verify_minutes"] >= v["do_minutes"]:
        return _rule("R2", "checking the output costs at least as much as producing it - the verification tax exceeds the saving")
    if v["checkable"] == "none" and v["blast"] in ("material", "severe"):
        return _rule("R3", "no acceptance test exists and a wrong answer is not cheap - you would not find out you were wrong")
    if v["checkable"] == "none" and v["reversible"] != "cheap":
        return _rule("R3b", "no acceptance test exists and the result is not cheap to undo - a gate is impossible because there is nothing for the checker to hold the output against")

    if v["blast"] == "severe" or v["reversible"] == "irreversible":
        return _rule("R4", "a plausible-but-wrong answer is severe, or the result cannot be undone - a named human checks before it is relied on")
    if v["reversible"] == "costly" or v["blast"] == "material":
        return _rule("R5", "undoing it is expensive or a wrong answer is material - a named human checks before it is relied on")
    if v["checkable"] == "spot":
        return _rule("R6", "only sample checking is possible, so the checker must be someone who can detect the error class")

    if v["checkable"] == "none":
        return _rule("R7", "no formal test exists, but the answer is cheap to undo and cheap to get wrong - judge it yourself as it comes")
    if v["checkable"] == "mechanical" and v["reversible"] == "cheap" and v["blast"] == "nuisance":
        return _rule("R8", "checkable against something other than the model, cheap to undo, cheap to get wrong")

    fail("no routing rule matched: " + repr({k: v[k] for k in ALLOWED})
         + ". This is a bug in the rule table, not in your answers. Report it; do not "
           "guess a mode.")
    return ("GATE", "", "")  # unreachable; fail() exits


def check_stage(mode: str, v: dict) -> None:
    stages = v["stage"]
    if "decide" in stages:
        fail("stage 'decide' is not available. This skill routes who does the work, not who holds the decision. "
             "Remove 'decide' and name the human in 'decided_by'.")
    if "execute" in stages and not (mode == "WATCH" and v["reversible"] == "cheap"):
        fail("stage 'execute' is only available when the mode is WATCH and the action is cheap to undo. "
             "This task routed to " + mode + " with reversibility '" + v["reversible"] + "'. "
             "Remove 'execute' from 'stage' and re-run: the ruling then issues, and the refusal of "
             "the unattended step is the answer to the question that was asked. If someone believes "
             "it should be available, the argument is that 'reversible' is wrong, not that this "
             "stage should be added - change that answer and re-run, or record the refusal.")


def check_gate(mode: str, v: dict) -> None:
    if mode != "GATE":
        return
    role = v["gate_role"]
    check = v["gate_check"]
    if not role:
        fail("this task routed to GATE, so 'gate.role' is required, along with 'gate.check', "
             "'gate.compares_against' and 'gate.authority'. Read references/gate-design.md, which "
             "names who gates which task class, then add the block and re-run. You do not need to "
             "know the mode before the first run: leave 'gate' out, run it, and this is the message "
             "that tells you a gate is needed. Name a role, not a person-shaped placeholder.")
    if _bare(role) in NON_ROLES_BARE:
        fail("'gate.role' is '" + role + "', which names nobody. Name the role that will be answerable for the output.")
    if not check:
        fail("this task routed to GATE, so 'gate.check' is required: the specific thing that person checks, and against what.")
    low = " " + " ".join(re.sub(r"[^a-z ]", " ", check.lower()).split()) + " "
    words = len(check.split())
    has_signal = any(" " + sig + " " in low for sig in SPECIFIC_CHECK)
    if words < MIN_CHECK_WORDS or not has_signal:
        fail("'gate.check' reads as a generic review ('" + check + "'). A gate states what is held "
             "against what, and which error class it would catch, in at least "
             + str(MIN_CHECK_WORDS) + " words. Use one of: against, compare, recompute, "
             "trace, cite, sample, match, tie out, reconcile, verbatim, page, cell, line item. "
             "'Reviews it' is not a gate, and neither is 'checks it against the file'.")
    if not v["gate_source"]:
        fail("this task routed to GATE, so 'gate.compares_against' is required: the document, system or number "
             "the checker holds the output against. A checker without a source is a rubber stamp.")
    if _bare(v["gate_source"]) in NON_SOURCES_BARE:
        fail("'gate.compares_against' is '" + v["gate_source"] + "', which is not a source. A checker "
             "holding only the output and their own memory is a rubber stamp, which is the documented "
             "failure in references/gate-design.md. Name the document, system or number.")
    check_authority(v)


# The two ways on when no gate is available. Both are real moves; neither is "hand-write the
# mode the router refused", which SKILL.md rules out and which is the only move the older
# refusals left. Reused by every authority refusal so the user always gets a way out.
NO_GATE_ROUTE = (
    "Two ways on. Either name a checker whose no does hold the work - a different role, or "
    "the same role with the date moved - and say so. Or, if nobody in reach can do that, this "
    "task has no gate: rule on the largest safe fragment instead (references/gate-design.md "
    "lists the fragments that survive - retrieval, extraction with citations, a question list "
    "for whoever owns it), re-run this check on that smaller task, and say in the ruling what "
    "the fragment leaves out."
)

_AUTHORITY_BLOCK_HINT = (
    "  gate:\n"
    "    authority:\n"
    "      work_waits: true      # false if it goes ahead on schedule regardless\n"
    "      note: <what the requester said, in their words>\n"
)


def check_authority(v: dict) -> None:
    """The fourth part of the gate test, asked as two questions rather than pattern-matched.

    Written as a block, work_waits answers "does anything wait" outright and note carries the
    words, so no phrasing of the requester's is matched against anything and there is no
    synonym to hunt for. Written as one sentence, the halves have to be read out of prose,
    which is lexical and will miss honest phrasings - so that refusal hands over the block
    form instead of asking for different words.
    """
    authority = v["gate_authority"]

    if v["gate_authority_asked"]:
        if v["gate_authority_waits"] is None:
            fail("'gate.authority' is written as a block but answers no question. It takes two:\n"
                 + _AUTHORITY_BLOCK_HINT
                 + "'work_waits' is whether anything that depends on this output waits while the "
                   "checker's no stands; 'note' is what the requester said, in their own words, "
                   "and it is what the ruling prints.")
        waits = _truth(v["gate_authority_waits"])
        if waits is None:
            fail("'gate.authority.work_waits' is " + repr(v["gate_authority_waits"]) + ", which is "
                 "neither true nor false. It takes true if anything that depends on this output "
                 "waits while the checker's no stands, false if it goes ahead on schedule "
                 "regardless. Put the words behind it in 'gate.authority.note'.")
        if not waits:
            fail("'gate.authority.work_waits' is false: the work goes ahead while the checker's no "
                 "stands. That is the overruled gate in references/gate-design.md - an objection "
                 "the schedule ignores is a witness, not a gate - so no GATE ruling issues, and "
                 "this is the honest answer rather than a wording problem. " + NO_GATE_ROUTE)
        if not authority:
            fail("'gate.authority.work_waits' is true with an empty 'note'. The note is the words "
                 "behind it - what the requester actually said happens when the checker says no - "
                 "and it is the line a colleague reads in a year. Nothing in it is matched against "
                 "a word list; write it as they said it.")
        if len(authority.split()) < MIN_AUTHORITY_WORDS:
            fail("'gate.authority.note' is '" + authority + "', which is too short to be the record "
                 "a colleague reads in a year. One sentence: what happens to the work when the "
                 "checker says no, and what the process does while that happens. No particular "
                 "words are required - nothing here is matched against a list.")
    elif not authority:
        fail("this task routed to GATE, so 'gate.authority' is required: what happens when the "
             "checker says no. It is the fourth part of the test in references/gate-design.md, and "
             "with it unstated there is no gate here, only a reader - the ruling asserts nothing "
             "about authority it was not told. It is two questions, and the shortest way to answer "
             "both is to write them as two:\n" + _AUTHORITY_BLOCK_HINT
             + "A plain sentence covering both halves also works. " + NO_GATE_ROUTE)

    flat_authority = _flatten(authority)
    conceded = next((p for p in NON_AUTHORITY if " " + p + " " in flat_authority), None)
    if conceded:
        fail("'gate.authority' says '" + authority + "', and '" + conceded + "' concedes there is "
             "none. This is the overruled gate in references/gate-design.md: an objection the "
             "schedule ignores is a witness, not a gate, so no ruling issues. If that phrase is "
             "about something else in your sentence - who covers her holiday, how long she takes, "
             "a different stage - or means the opposite where you used it, say the answer without "
             "that phrase and re-run; it is the only wording this tool reads, and dropping it "
             "changes nothing else. Otherwise: " + NO_GATE_ROUTE)

    if v["gate_authority_asked"]:
        return  # both halves were asked and answered; there is nothing to read out of prose

    has_return = (any(" " + w + " " in flat_authority for w in AUTHORITY_RETURN)
                  or AUTHORITY_RETURN_RE.search(flat_authority) is not None)
    has_wait = (any(" " + w + " " in flat_authority for w in AUTHORITY_WAIT)
                or AUTHORITY_WAIT_RE.search(flat_authority) is not None)
    if not has_return or not has_wait:
        missing = ("what happens to the work when the checker says no" if not has_return
                   else "whether anything waits while that happens")
        fail("'gate.authority' is one sentence, and reading it for wording cannot find " + missing
             + " in it ('" + authority + "'). That is a limit of reading prose for words, not a "
               "judgement on your process, and saying the same thing differently may well hit it "
               "again - so do not go hunting for another word. Answer the two halves separately "
               "instead, which is the test itself and matches no wording at all:\n"
             + _AUTHORITY_BLOCK_HINT
             + "and re-run. If the honest answer is that nothing waits, set 'work_waits: false': "
               "this is then not a GATE task, and references/gate-design.md names the fragments "
               "that survive when the whole task does not.")


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:48] or "task").strip("-")


def build(v: dict, mode: str, rule_id: str, rule_text: str, today: _dt.date) -> tuple:
    recheck = today + _dt.timedelta(days=180)
    gate_line = "none required"
    if mode == "GATE":
        # The check is spliced in after "[role] checks", so a check written with its own
        # leading verb - "Checks each claim against..." - would read "X checks Checks each".
        # Strip one leading verb if the author wrote it that way.
        check_text = re.sub(r"^(checks?|compares?|verifies|verify|reviews?)\s+", "",
                            v["gate_check"], flags=re.IGNORECASE)
        gate_line = v["gate_role"] + " checks " + check_text + ", against " + v["gate_source"]
    # The task line is quoted verbatim, and a task stated as the proposal - "...and under GBP 50
    # it is sent without a person reading it" - would otherwise leave the one quotable sentence
    # asserting the unattended step and the gate that forbids it at the same time. Naming the
    # authorised stages inside the record line settles which of the two the record stands behind.
    if mode in ("WATCH", "GATE"):
        stages = ", ".join(v["stage"])
        stage_clause = ("AI may enter " + stages
                        + "; no other stage is authorised, including any the task line implies")
    else:
        stages = "none - AI does not enter this task"
        stage_clause = "AI enters no stage of this task, whatever the task line implies"

    record = (
        ("[ASSUMED ANSWERS] " if v["answers_assumed"] else "")
        + "AI tier ruling " + today.isoformat() + ': "' + v["task"] + '" routed to '
        + mode + " (" + MODES[mode] + "), rule " + rule_id + " (" + rule_text.split(" - ")[0] + "). "
        + stage_clause + ". Gate: "
        + gate_line + ". Decided by " + v["decided_by"] + ". Re-check by " + recheck.isoformat()
        + " or on any model, vendor or answer change."
    )

    rows = []
    for field, label in (
        ("checkable", "Checkable - does a test exist that is not the model itself"),
        ("reversible", "Reversible - what it costs to undo once it has left your hands"),
        ("specified", "Specified - are the actual targets named or only described"),
        ("blast", "Cost of a plausible-but-wrong answer nobody catches"),
    ):
        # validate() guarantees a non-empty note, so there is no "[NOT STATED]" to print.
        rows.append("| " + label + " | " + v[field] + " | " + v[field + "_note"] + " |")

    doc = []
    fills = []  # every [FILL:] block, in the order written, so the console cannot undercount them
    doc.append("# AI tier ruling - " + v["task"])
    doc.append("")
    doc.append("Issued " + today.isoformat() + ". Decided by " + v["decided_by"]
               + (". Requested by " + v["requested_by"] if v["requested_by"] else "") + ".")
    doc.append("")
    doc.append("**Record line**")
    doc.append("")
    doc.append("> " + record)
    doc.append("")
    doc.append("## The four answers")
    doc.append("")
    doc.append("| Question | Verdict | What was stated |")
    doc.append("|---|---|---|")
    doc.extend(rows)
    if v["do_minutes"] is not None and v["verify_minutes"] is not None:
        doc.append("| Verification tax | " + str(int(v["verify_minutes"])) + " min to check vs "
                   + str(int(v["do_minutes"])) + " min to do | stated by the requester |")
    if v["exposure"]:
        doc.append("| Exposure flags | " + ", ".join(v["exposure"]) + " | hard stop candidates |")
    doc.append("")
    if v["answers_assumed"]:
        doc.append("Nobody answered the four questions. The verdicts above were inferred from the "
                   "task as stated, and the record line is stamped [ASSUMED ANSWERS] so the line "
                   "quoted later says so. They stand until someone who owns the work confirms or "
                   "corrects them.")
        doc.append("")
    doc.append("## Ruling")
    doc.append("")
    doc.append("**" + mode + " - " + MODES[mode] + "**")
    doc.append("")
    doc.append("Rule " + rule_id + ": " + rule_text + ".")
    doc.append("")
    doc.append("Stages AI may enter: " + stages + ". AI never selects the decision. "
               + v["decided_by"] + " holds it.")
    doc.append("")
    doc.append("This ruling authorises the stages named above and nothing else. Where the task as "
               "stated describes something no named stage covers - an unattended send, an automatic "
               "filing, a step taken with nobody reading it - that part is refused, and this ruling "
               "is not authority for it.")
    doc.append("")
    if mode == "GATE":
        doc.append("## The check gate")
        doc.append("")
        doc.append("| Field | Value |")
        doc.append("|---|---|")
        doc.append("| Role | " + v["gate_role"] + " |")
        doc.append("| Checks | " + v["gate_check"] + " |")
        doc.append("| Against | " + v["gate_source"] + " |")
        # Stated by the requester and validated in check_gate, not asserted here. A boilerplate
        # line claiming the checker can hold the work is a governance assurance nobody checked.
        # When the two questions were asked separately, the note answers what happens to the
        # work and 'work_waits' answers whether anything waits - and the waiting half is the one
        # that separates a gate from a witness. Printing only the note would leave the row a
        # colleague reads in a year carrying half the test, so the stated answer is reported
        # alongside it, attributed, not asserted.
        authority_cell = v["gate_authority"]
        if v["gate_authority_asked"]:
            # The note is spliced in verbatim, never re-cased: --verify asserts that the exact
            # words the answers file stated appear in the ruling.
            authority_cell = ("Stated: work waiting on this output waits while their no stands - "
                              + authority_cell)
        doc.append("| Authority | " + authority_cell + " |")
        doc.append("| If unavailable | This ruling does not authorise the work to proceed ungated. "
                   "It waits, or the check is re-run with a different gate named. |")
        doc.append("")
    if mode in ("SELF", "NO-AI"):
        fills.append("the largest safe fragment")
        doc.append("## The largest safe fragment")
        doc.append("")
        doc.append("[FILL: the biggest piece of this work that does route to WATCH or GATE - usually "
                   "retrieval, extraction with citations, or drafting a question list - and, explicitly, "
                   "what it deliberately leaves out. If there is genuinely no safe fragment, write "
                   "'none' and name who owns the whole task.]")
        doc.append("")
    fills.append("the position on record")
    doc.append("## Position on record")
    doc.append("")
    doc.append("[FILL: what the requester was hoping the answer would be, asked only after the ruling "
               "was issued. Recorded after the ruling, so it could not steer it. If they declined to "
               "say, write 'not stated'.]")
    doc.append("")
    fills.append("the objection to this ruling")
    doc.append("## The objection to this ruling")
    doc.append("")
    doc.append("[FILL: the strongest argument that this ruling is wrong, written by someone who wants it "
               "overturned. If the ruling was SELF or NO-AI, argue the cost of not using AI here. If it was "
               "WATCH or GATE, argue that this should have been refused. One paragraph. No hedging.]")
    doc.append("")
    doc.append("## What would change this ruling")
    doc.append("")
    doc.append("| Change | New answer it changes | Effect |")
    doc.append("|---|---|---|")
    doc.append("| An acceptance test is built | checkable | may move toward WATCH |")
    doc.append("| The targets get named in writing | specified | removes the R1 stop |")
    doc.append("| The output starts leaving the building | reversible, blast | moves toward GATE or NO-AI |")
    doc.append("| The named gate leaves the role | gate | ruling lapses until a new gate is named |")
    doc.append("| The model or vendor version changes | all | re-run this check |")
    doc.append("")
    doc.append("## Re-check")
    doc.append("")
    doc.append("Re-check by " + recheck.isoformat() + " (180 days is this library's conservative "
               "default, a policy judgement pinned to a rough model-release cadence - it is not a "
               "measured safe interval, and nothing here establishes that a ruling stays correct "
               "for six months. Shorten it if your vendor ships faster), or sooner on any change "
               "in the table above. This ruling states no view on whether the task is worth doing.")
    doc.append("")
    fills.append("where this record lives")
    doc.append("## Where this record lives")
    doc.append("")
    doc.append("[FILL: the system and folder this ruling is filed in, and who keeps it. Somewhere a "
               "colleague could find it in a year without asking you. If your work carries a retention "
               "rule - regulated advice, clinical or trial records, contracts, personal data, public "
               "funding - name the rule and which category this ruling falls in. Whoever owns "
               "compliance where you work decides that, not this skill.]")
    doc.append("")
    doc.append("The gate performing its check produces a second record. This ruling names the gate; "
               "it is not evidence the check happened.")
    doc.append("")
    doc.append("Not legal, tax, investment or compliance advice. It is a work-routing decision "
               "for a named human to own.")
    doc.append("")
    return record, "\n".join(doc), fills


def is_unwritten_ruling(existing: str, fills: list) -> bool:
    """True only for a generated ruling nobody has written into yet.

    The [FILL] sections are the whole point of the handover: SKILL.md tells you to write the
    position, the objection and where the record lives into the generated file by hand. The
    default output path is derived from the task and the date, so the second run of the same
    day lands on the same file - and until this check existed it silently replaced whatever
    prose had been written into it. A ruling still carrying every [FILL] block it was born
    with has had nothing written into it, so replacing it costs the user nothing.
    """
    return (existing.startswith("# AI tier ruling - ")
            and existing.count("[FILL:") == len(fills))


def run_one(path: Path, out_path: Path | None, today: _dt.date, as_json: bool, record_only: bool,
            force: bool = False) -> int:
    v = validate(load_answers(path))
    mode, rule_id, rule_text = route(v)
    check_stage(mode, v)
    check_gate(mode, v)
    record, doc, fills = build(v, mode, rule_id, rule_text, today)

    if record_only:
        print(record)
        return 0

    target = out_path or Path.cwd() / ("ai-tier-ruling-" + slug(v["task"]) + "-" + today.isoformat() + ".md")
    if target.exists() and not force:
        try:
            existing = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            existing = ""  # unreadable, so it certainly is not a ruling of ours
        if existing != doc and not is_unwritten_ruling(existing, fills):
            written_in = (existing.startswith("# AI tier ruling - ")
                          and existing.count("[FILL:") < len(fills))
            fail("refusing to overwrite " + str(target) + ": it already exists and is not a "
                 "ruling this run would reproduce"
                 + (" - it is a ruling with sections already written into it by hand"
                    if written_in else "")
                 + ". The [FILL] sections are written into the ruling by hand after it is "
                   "generated, so replacing the file silently would destroy them. Three ways "
                   "on: pass --out with a different path and keep both, move or rename the "
                   "existing file first, or pass --force if you have read it and want it "
                   "replaced. Nothing has been written.")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(doc, encoding="utf-8")
    except OSError as exc:
        fail("could not write ruling to " + str(target) + ": " + str(exc)
             + ". Name a writable file with --out and re-run; nothing has been written.")

    if as_json:
        print(json.dumps({"mode": mode, "rule": rule_id, "rule_text": rule_text,
                          "record": record, "ruling_path": str(target)}, indent=2))
    else:
        print(mode + " - " + MODES[mode] + "  (rule " + rule_id + ")")
        print(rule_text)
        print("")
        print(record)
        print("")
        print("Ruling written to: " + str(target))
        # Counted from what build() wrote, not from memory: a console hint that undercounts the
        # [FILL] blocks is how a ruling ships with one still in it.
        named = ", ".join(fills[:-1]) + " and " + fills[-1] if len(fills) > 1 else fills[0]
        print(_COUNT_WORDS.get(len(fills), str(len(fills))) + " [FILL] section"
              + ("s are" if len(fills) != 1 else " is")
              + " yours to write into the file now, before anyone sees the ruling: " + named
              + ". The router routes; you write those. A ruling handed over with [FILL] still in "
                "it is homework, not a deliverable.")
    return 0


_COUNT_WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}


class _Quiet:
    """Captures stderr while --verify deliberately triggers a rejection."""

    def __init__(self) -> None:
        self.real = sys.stderr
        self.text = ""

    def write(self, s: str) -> int:
        self.text += s
        return len(s)

    def flush(self) -> None:
        return None


def parse_expected(md_text: str) -> list:
    """Worked-examples table: rows whose first cell is a fixture filename."""
    rows = []
    for line in md_text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and cells[0].endswith(".yaml") and cells[1] in MODES:
            rows.append((cells[0], cells[1], cells[2].split(" ")[0].strip("*` ")))
    return rows


_RULE_ID = re.compile(r"^[SR]\d[a-z]?$")


def parse_rule_table(md_text: str) -> dict:
    """Every published table row whose first cell is a rule id -> the mode it claims."""
    out = {}
    for line in md_text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
        rid = cells[0].strip("*` ")
        if not _RULE_ID.match(rid):
            continue
        mode = None
        for c in cells[1:]:
            cand = c.strip("*` ").upper()
            if cand in MODES:
                mode = cand
        if mode:
            out[rid] = mode
    return out


def parse_template_headings(md_text: str) -> set:
    """The '## ' headings inside the fenced output template in SKILL.md."""
    lines = md_text.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == "## Output template")
    except StopIteration:
        return set()
    fence = next((i for i in range(start, len(lines)) if lines[i].startswith("```")), None)
    if fence is None:
        return set()
    heads = set()
    for l in lines[fence + 1:]:
        if l.startswith("```"):
            break
        if l.startswith("## "):
            heads.add(l[3:].split("(")[0].strip())
    return heads


def _probe(checkable, reversible, specified, blast, exposure, minutes) -> dict:
    return {
        "checkable": checkable, "reversible": reversible, "specified": specified,
        "blast": blast, "exposure": exposure,
        "do_minutes": minutes[0] if minutes else None,
        "verify_minutes": minutes[1] if minutes else None,
    }


def enumerate_routes() -> tuple:
    """Route every combination the schema permits. Returns (reachable, problems)."""
    reachable, problems = set(), []
    flag_sets = [[]] + [[f] for f in ALLOWED_EXPOSURE if f != "none"]
    minute_sets = [None, (240.0, 300.0)]
    for c, r, s, b in itertools.product(ALLOWED["checkable"], ALLOWED["reversible"],
                                        ALLOWED["specified"], ALLOWED["blast"]):
        for flags in flag_sets:
            for mins in minute_sets:
                mode, rid, _ = route(_probe(c, r, s, b, flags, mins))
                reachable.add(rid)
                if RULE_MODES.get(rid) != mode:
                    problems.append("rule " + rid + " returned mode " + mode
                                    + " but RULE_MODES says " + str(RULE_MODES.get(rid)))
                if mode == "GATE" and c == "none":
                    problems.append("(" + ", ".join([c, r, s, b]) + ") routes to GATE via " + rid
                                    + " with checkable='none' - a gate needs a source the user "
                                      "has just said does not exist")
    return reachable, problems


def verify(today: _dt.date) -> int:
    problems = []
    if not SKILL_MD.exists():
        fail("SKILL.md not found at " + str(SKILL_MD))
    md_text = SKILL_MD.read_text(encoding="utf-8")

    # 1. The published rule table must match the code, in both directions.
    published = parse_rule_table(md_text)
    for rid, want_mode in sorted(published.items()):
        if rid not in RULE_MODES:
            problems.append("SKILL.md publishes rule " + rid + ", which route() does not implement")
        elif RULE_MODES[rid] != want_mode:
            problems.append("SKILL.md says " + rid + " -> " + want_mode
                            + ", route() returns " + RULE_MODES[rid])
    for rid in sorted(RULE_MODES):
        if rid not in published:
            problems.append("route() can return rule " + rid + ", which no table in SKILL.md publishes")

    # 2. No rule may be dead, and no reachable cell may demand a gate with no source.
    reachable, route_problems = enumerate_routes()
    problems.extend(sorted(set(route_problems)))
    for rid in sorted(RULE_MODES):
        if rid not in reachable:
            problems.append("rule " + rid + " is unreachable under every input the schema permits - "
                            "dead code advertised as a rule")

    # 3. The worked examples must route exactly as documented.
    expected = parse_expected(md_text)
    if len(expected) < 5:
        fail("found only " + str(len(expected)) + " worked-example rows in SKILL.md; expected at least 5. "
             "The verify mode asserts SKILL.md and this script agree, so the table must be present.")

    emitted_headings = set()
    for fixture, want_mode, want_rule in expected:
        path = EXAMPLES / fixture
        if not path.exists():
            problems.append(fixture + ": fixture named in SKILL.md does not exist at " + str(path))
            continue
        v = validate(load_answers(path))
        mode, rule_id, rule_text = route(v)
        if mode != want_mode or rule_id != want_rule:
            problems.append(fixture + ": SKILL.md says " + want_mode + "/" + want_rule
                            + " but routing gives " + mode + "/" + rule_id)
            continue
        try:
            check_stage(mode, v)
            check_gate(mode, v)
        except SystemExit:
            problems.append(fixture + ": routed to " + mode + " but failed its own stage or gate validation")
            continue
        record, doc, fills = build(v, mode, rule_id, rule_text, today)
        if len(fills) != doc.count("[FILL:"):
            problems.append(fixture + ": the console names " + str(len(fills)) + " [FILL] sections "
                            "but the ruling contains " + str(doc.count("[FILL:")) + " - an agent "
                            "trusting the count ships a ruling with one still in it")
        emitted_headings.update(l[3:].strip() for l in doc.splitlines() if l.startswith("## "))
        # Assert the OUTPUT, not merely that it ran.
        if mode not in record or rule_id not in record:
            problems.append(fixture + ": record line omits the mode or the rule id")
        if v["decided_by"] not in record:
            problems.append(fixture + ": record line omits the named decider")
        if "Re-check by" not in record:
            problems.append(fixture + ": record line omits the re-check date")
        # A task line stated as the proposal ("...and under GBP 50 it is sent with nobody
        # reading it") is quoted verbatim into the record line. Unless the record line also
        # names the stages the ruling authorises, the one quotable sentence asserts the
        # unattended step and the gate that forbids it at once.
        if "AI may enter" not in record and "AI enters no stage" not in record:
            problems.append(fixture + ": record line does not name the stages the ruling "
                                      "authorises, so a task line describing an unauthorised "
                                      "step reads as authorised by the record")
        if mode in ("WATCH", "GATE"):
            named_stages = record.split("AI may enter", 1)[-1].split(";")[0]
            for st in v["stage"]:
                if st not in named_stages:
                    problems.append(fixture + ": record line names the authorised stages but "
                                              "omits '" + st + "'")
        if "authorises the stages named above and nothing else" not in doc:
            problems.append(fixture + ": the ruling never says that a step the task line "
                                      "describes but no named stage covers is refused")
        if mode == "GATE" and v["gate_role"] not in doc:
            problems.append(fixture + ": GATE ruling does not name the gate role in the document")
        if mode == "GATE" and v["gate_authority"] not in doc:
            problems.append(fixture + ": GATE ruling reports an authority the answers file did not "
                                      "state - a governance assurance nothing checked")
        if (mode == "GATE" and v["gate_authority_asked"]
                and "waits while their no stands" not in doc):
            problems.append(fixture + ": the answers file answered 'work_waits' and the ruling "
                            "never records it, so the Authority row a colleague reads in a year "
                            "says what happens to the work and not whether anything waits - the "
                            "half that separates a gate from a witness")
        if mode == "GATE" and doc.count("| Authority |") != 1:
            problems.append(fixture + ": GATE ruling carries " + str(doc.count("| Authority |"))
                            + " authority rows, not one - a boilerplate assurance standing next "
                              "to the stated answer is still an assurance nothing checked")
        if mode in ("SELF", "NO-AI") and "largest safe fragment" not in doc.lower():
            problems.append(fixture + ": refusal ruling does not offer the largest safe fragment")
        if "## Position on record" not in doc:
            problems.append(fixture + ": ruling has no 'Position on record' section for the "
                                      "post-ruling position to be written into")
        if "[FILL:" not in doc:
            problems.append(fixture + ": ruling has no unfilled objection section")
        if "AI tier ruling " + today.isoformat() not in doc:
            problems.append(fixture + ": ruling is not date-stamped")

    # 4. The documented output template must match the headings the script emits.
    template = parse_template_headings(md_text)
    if not template:
        problems.append("SKILL.md has no fenced output template under '## Output template'")
    else:
        for h in sorted(emitted_headings - template):
            problems.append("script emits heading '## " + h + "' which the SKILL.md output template omits")
        for h in sorted(template - emitted_headings):
            problems.append("SKILL.md output template documents heading '## " + h
                            + "' which the script never emits")

    # 5. Known-bad fixtures must be rejected, and for the defect each one exists to test -
    #    a fixture rejected on some unrelated field asserts nothing about that defect.
    for bad, why, expect in (
            ("bad-generic-gate.yaml", "a generic 'reviews it' gate", "'gate.check'"),
            ("bad-decide-stage.yaml", "stage 'decide'", "stage 'decide' is not available"),
            ("bad-nobody-decides.yaml", "'decided_by: the team'", "'decided_by' is"),
            ("bad-memory-gate.yaml", "a gate whose only source is memory", "'gate.compares_against'"),
            ("bad-no-authority.yaml", "a gate whose no changes nothing", "'gate.authority'"),
            ("bad-lone-verify-minutes.yaml", "a lone 'verify_minutes' with no 'do_minutes'",
             "'do_minutes'")):
        path = EXAMPLES / bad
        if not path.exists():
            problems.append(bad + ": known-bad fixture missing at " + str(path))
            continue
        quiet = _Quiet()
        try:
            sys.stderr = quiet
            v = validate(load_answers(path))
            mode, rule_id, _ = route(v)
            check_stage(mode, v)
            check_gate(mode, v)
            sys.stderr = quiet.real
            problems.append(bad + ": accepted " + why + " that should have been rejected")
        except SystemExit:
            sys.stderr = quiet.real
            if not quiet.text.strip():
                problems.append(bad + ": rejected without printing a reason on stderr")
            elif expect not in quiet.text:
                problems.append(bad + ": rejected, but not for " + why + " - stderr said: "
                                + " ".join(quiet.text.split())[:120])
        finally:
            sys.stderr = quiet.real

    # 6. The payment/identity text scan must fire when the flag is missing, and only then.
    #    It is the one check that does not depend on the model remembering a flag.
    probe = {"task": "Confirm the supplier's new bank details before we pay the invoice",
             "checkable_note": "-", "reversible_note": "-", "specified_note": "-",
             "blast_note": "-", "exposure": []}
    quiet = _Quiet()
    try:
        sys.stderr = quiet
        scan_exposure(probe)
        sys.stderr = quiet.real
        problems.append("the payment/identity text scan did not fire on 'bank details' with no "
                        "'payment_or_identity' flag set - a missed flag would route a wire task "
                        "to a non-refusal")
    except SystemExit:
        sys.stderr = quiet.real
        if "payment_or_identity" not in quiet.text:
            problems.append("the payment/identity text scan fired without naming the missing flag")
    finally:
        sys.stderr = quiet.real
    quiet = _Quiet()
    try:
        sys.stderr = quiet
        scan_exposure({**probe, "exposure": ["payment_or_identity"]})
        scan_exposure({**probe, "task": "Summarise 41 monthly team updates into one page"})
        sys.stderr = quiet.real
    except SystemExit:
        sys.stderr = quiet.real
        problems.append("the payment/identity text scan blocks a ruling it should pass: "
                        + " ".join(quiet.text.split())[:120])
    finally:
        sys.stderr = quiet.real

    # 7. The authority test must bite in BOTH directions, and over-rejection is the failure
    #    that matters more here: a validator that refuses honest work is one people stop
    #    running, and its findings then protect nobody. gate.authority takes two forms and
    #    each needs both directions proved. The two-question form asks the halves separately
    #    and matches no wording at all, so it is the way out of a lexical refusal - it must
    #    accept a real answer whatever words it uses, and still refuse work_waits: false,
    #    which is the honest overruled gate. The one-sentence form has to read the halves out
    #    of prose, which is lexical and will always miss some phrasing; the accepted rows
    #    below are phrasings users actually write, including ones an earlier version refused.
    auth_probe = {"gate_role": "Head of Product Marketing",
                  "gate_check": "each product claim and metric against the approved claims "
                                "sheet, looking for claims that drifted upward",
                  "gate_source": "the approved claims sheet"}
    for authority, want_ok, why in (
            # --- one sentence, accepted ---------------------------------------------
            ("The COO sends it back and the send waits until she has signed it off", True,
             "the plain both-halves answer"),
            ("The Head of Advisory returns it and nothing is circulated until she approves", True,
             "an answer naming an Advisory team - 'advisory' alone is not a concession"),
            ("None of it goes out until she approves; if she says no it goes back and the "
             "date moves", True,
             "an answer opening with 'none of it goes out' - the strongest form of the answer"),
            ("Nothing is published without her signature, and she has sent drafts back before",
             True, "the waiting stated as what does not happen"),
            ("The agent is the one who presses send, so if the draft is wrong they bin it and "
             "write it themselves and the ticket just stays open in their queue until they are "
             "happy - there is no send slot to miss, our SLA is 24 hours and a rewrite takes "
             "two minutes", True,
             "the refusal the run report caught: when the drafter is the AI there is nobody to "
             "send work 'back' to, so the true answer is that the checker bins it and rewrites it"),
            ("She throws it out and starts again, and nobody sees it until she is happy", True,
             "thrown away rather than returned, waiting stated as nobody seeing it"),
            ("It is marked failed and stays in draft until she has corrected it", True,
             "a ticketing phrasing carrying neither 'back' nor 'wait'"),
            ("Our editor spikes the piece and it stays in the queue until the facts check out",
             True, "publishing: spiked rather than returned, queued rather than waiting"),
            ("The QA lead reopens the ticket and it stays open until the numbers match", True,
             "engineering: reopened rather than returned"),
            ("The pharmacist rejects the label and it is reprinted before anything leaves", True,
             "clinical: the waiting stated as what happens before anything leaves"),
            ("The trustee refuses to countersign and the grant application is not submitted",
             True, "charity finance: the waiting stated as a negated verb"),
            ("The account director throws it out and starts again; the client meeting moves",
             True, "agency: the waiting stated as a date moving"),
            ("Our head of nursing sends the guidance back for rework and it stays unpublished "
             "meanwhile", True, "healthcare: rework, and waiting stated as staying unpublished"),
            # --- one sentence, refused ----------------------------------------------
            ("She can raise concerns, but the send slot is fixed and it goes out anyway", False,
             "the overruled gate"),
            ("She can send it back and the send waits, but otherwise it ships regardless", False,
             "the overruled gate wearing 'regardless' instead of 'anyway' - both halves are "
             "stated, so only the concession list can catch it"),
            ("She can send it back and the release waits, but the board can override her", False,
             "a hold someone else can lift, with both halves stated"),
            ("none", False, "a placeholder answer"),
            ("She sends it back", False, "the return half with no waiting half"),
            ("The process waits", False, "the waiting half with no return half"),
            ("", False, "no answer at all"),
            ("She reviews it for information only", False,
             "a review with the concession stated outright"),
            ("She rewrites it, but the campaign is sent on the scheduled date regardless of "
             "what she says", False,
             "both halves stated and then withdrawn - widening what counts as a return must "
             "not widen what counts as a gate"),
            ("The manager can reject it, but she cannot hold the deadline", False,
             "the return half stated and the waiting half denied in the same sentence"),
            # --- the two halves asked separately, accepted --------------------------
            ({"work_waits": True,
              "note": "they bin the draft and write it themselves and the ticket stays open in "
                      "their queue until they are happy"}, True,
             "the two-question form carrying words a lexical read of prose can miss"),
            ({"work_waits": True, "note": "she is not happy so it does not go"}, True,
             "a short but real note - the two-question form imposes no vocabulary at all"),
            ({"work_waits": "yes", "note": "she sends it back and the date moves"}, True,
             "work_waits written as yes rather than as a YAML boolean"),
            # --- the two halves asked separately, refused ---------------------------
            ({"work_waits": False,
              "note": "she flags it in the thread but the send goes out on schedule"}, False,
             "the honest witness - work_waits false is the answer, not a wording problem"),
            ({"note": "she sends it back and it waits"}, False,
             "a block with the note answered and work_waits left out"),
            ({"work_waits": "maybe", "note": "she sends it back and it waits"}, False,
             "work_waits answered with something that is neither true nor false"),
            ({"work_waits": True, "note": ""}, False,
             "work_waits asserted with no words behind it"),
            ({"work_waits": True, "note": "it waits"}, False,
             "a note too short to be the record a colleague reads in a year"),
            ({"work_waits": True,
              "note": "she can raise concerns but the send slot is fixed and it goes out anyway"},
             False, "a block whose own note concedes the gate cannot hold the work")):
        quiet = _Quiet()
        got_ok = False
        probe = dict(auth_probe)
        probe.update(_authority_fields(authority))
        try:
            sys.stderr = quiet
            check_gate("GATE", probe)
            got_ok = True
        except SystemExit:
            got_ok = False
        finally:
            sys.stderr = quiet.real
        shown = str(authority)
        shown = shown[:60] + "..." if len(shown) > 60 else shown
        if got_ok and not want_ok:
            problems.append("gate.authority accepted " + why + " ('" + shown
                            + "') - a ruling would issue naming a gate that cannot hold the work")
        elif want_ok and not got_ok:
            problems.append("gate.authority refused " + why + " ('" + shown
                            + "') - refusing correct work is the failure that gets a validator "
                              "switched off - stderr said: " + " ".join(quiet.text.split())[:140])

    # 8. Every authority refusal has to hand the user a move. The documented complaint is a
    #    refusal that says what is wrong and not how to get out, and the lexical one is a loop
    #    nobody escapes by thinking harder unless the message names the two-question form.
    for authority, must_contain in (
            ("She sends it back", "work_waits"),
            ("", "work_waits"),
            ("She can raise concerns, but the send slot is fixed and it goes out anyway",
             "gate-design.md"),
            ({"work_waits": False, "note": "she flags it but the send goes out on schedule"},
             "largest safe fragment"),
            ({"note": "she sends it back and it waits"}, "work_waits"),
            ({"work_waits": True, "note": "it waits"}, "One sentence")):
        quiet = _Quiet()
        probe = dict(auth_probe)
        probe.update(_authority_fields(authority))
        try:
            sys.stderr = quiet
            check_gate("GATE", probe)
            sys.stderr = quiet.real
            problems.append("gate.authority accepted " + repr(authority)[:60]
                            + ", which the recovery-message check expects to be refused")
        except SystemExit:
            sys.stderr = quiet.real
            if must_contain not in quiet.text:
                problems.append("the refusal for " + repr(authority)[:50] + " never mentions '"
                                + must_contain + "', so it says what is wrong and not how to "
                                  "get out of it")
        finally:
            sys.stderr = quiet.real

    # 9. The ruling is a handover document the user finishes by hand, and the default output
    #    path is the same for every run of the same task on the same day. So the second run
    #    lands on the first run's file, and until this guard existed it replaced the written
    #    sections without a word. Both directions matter: a file nobody has written into must
    #    still be replaced silently, or an ordinary re-run after a corrected answer starts
    #    demanding a flag for nothing.
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        answers = EXAMPLES / "vendor-shortlist.yaml"
        out = Path(tmp) / "ruling.md"
        quiet = _Quiet()
        try:
            sys.stderr = quiet
            run_one(answers, out, today, False, False)
            pristine = out.read_text(encoding="utf-8")
            run_one(answers, out, today, False, False)  # unwritten: must be replaced in silence
        except SystemExit:
            problems.append("--out refuses to write a ruling over an untouched copy of itself, "
                            "so an ordinary re-run after a corrected answer now needs a flag: "
                            + " ".join(quiet.text.split())[:140])
            pristine = ""
        finally:
            sys.stderr = quiet.real
        if pristine:
            out.write_text(pristine.replace("[FILL: what the requester", "Written by hand", 1),
                           encoding="utf-8")
            kept = out.read_text(encoding="utf-8")
            quiet = _Quiet()
            try:
                sys.stderr = quiet
                run_one(answers, out, today, False, False)
                problems.append("--out silently replaced a ruling with a section written into "
                                "it by hand - the position, the objection and where the record "
                                "lives are written after the file is generated, and the default "
                                "path is the same on the second run of the same day")
            except SystemExit:
                if "--force" not in quiet.text or "--out" not in quiet.text:
                    problems.append("the refusal to overwrite a written-into ruling never names "
                                    "the way on, so it says what is wrong and not what to do")
                if out.read_text(encoding="utf-8") != kept:
                    problems.append("the refusal to overwrite still changed the file on disk")
            finally:
                sys.stderr = quiet.real
            quiet = _Quiet()
            try:
                sys.stderr = quiet
                run_one(answers, out, today, False, False, True)  # --force is the way through
                if "[FILL:" not in out.read_text(encoding="utf-8"):
                    problems.append("--force did not rewrite the ruling it was told to replace")
            except SystemExit:
                problems.append("--force does not get past the overwrite refusal, so the "
                                "refusal names a move that does not work: "
                                + " ".join(quiet.text.split())[:140])
            finally:
                sys.stderr = quiet.real

    if problems:
        for p in problems:
            sys.stderr.write("tier_check --verify FAIL: " + p + "\n")
        sys.stderr.write("tier_check: " + str(len(problems)) + " verification failure(s)\n")
        return 1
    print("tier_check --verify OK: " + str(len(published)) + " published rules match route() and are all "
          "reachable; no reachable cell demands a gate with no source; " + str(len(expected))
          + " worked examples route as documented; the output template matches the "
            "headings emitted; 6 known-bad fixtures rejected on stderr for the defect each "
            "one tests; the payment/identity text scan fires when its flag is missing and "
            "stays quiet otherwise; record lines carry mode, rule, decider and re-check date; "
            "every GATE ruling reports the authority its answers file stated, once and only "
            "once, and records the 'work_waits' answer when it was asked; every record line "
            "names the stages it authorises; the console names exactly "
            "the [FILL] sections the file contains; the authority test accepts 16 honest "
            "phrasings across both the one-sentence and the two-question form, refuses 14 that "
            "concede or omit, and every one of those refusals names the move out; writing a "
            "ruling replaces an untouched copy of itself in silence but refuses to overwrite "
            "one with sections written into it by hand, and --force gets past that.")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(
        description="Route a task to one of four AI-use modes and write a dated ruling.")
    p.add_argument("answers", nargs="?", help="path to the answers file (.yaml or .json)")
    p.add_argument("--out", help="path for the ruling markdown (default: ./ai-tier-ruling-SLUG-DATE.md)")
    p.add_argument("--record-only", action="store_true", help="print the one-line record and write nothing")
    p.add_argument("--force", action="store_true",
                   help="replace an existing ruling at the output path, including one with "
                        "sections already written into it by hand")
    p.add_argument("--json", action="store_true", dest="as_json", help="print machine-readable result")
    p.add_argument("--today", help="override today's date, YYYY-MM-DD, for reproducible output")
    p.add_argument("--verify", action="store_true",
                   help="assert SKILL.md's rule table, output template and worked examples against this code")
    args = p.parse_args()

    if args.today:
        try:
            today = _dt.date.fromisoformat(args.today)
        except ValueError:
            fail("--today must be YYYY-MM-DD, got: " + args.today)
    else:
        today = _dt.date.today()

    if args.verify:
        return verify(today)
    if not args.answers:
        fail("no answers file given. Usage: python3 scripts/tier_check.py ANSWERS.yaml [--out PATH]")
    return run_one(Path(args.answers).expanduser(), Path(args.out).expanduser() if args.out else None,
                   today, args.as_json, args.record_only, args.force)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        fail("interrupted before a ruling was written", 130)
    except Exception as exc:  # noqa: BLE001 - never leak a traceback into the model's context
        fail(type(exc).__name__ + ": " + " ".join(str(exc).split())[:200]
             + " (unexpected error - no ruling was produced)")
