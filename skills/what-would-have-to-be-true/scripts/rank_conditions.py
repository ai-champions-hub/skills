#!/usr/bin/env python3
"""Rank a condition ledger by damage-if-false and cheapness-to-test, never by belief.

Reads a YAML ledger, validates it, orders the conditions deterministically, names the
single first test, states the residual bet, and writes a markdown Condition Ledger.

Ordering is lexicographic and fixed:
    1. consequence   fatal  -> costly -> minor
    2. knowability   now    -> later  -> never
    3. test cost     hours  -> days   -> weeks -> months
    4. order of appearance in the file (stable)

The `belief` field is recorded and deliberately excluded from the sort key. That is the
whole point of the tool: a condition you are 90 percent sure of that kills the proposal
if wrong outranks one you are 60 percent sure of that costs you a week.
"""

import argparse
import contextlib
import hashlib
import io
import re
import shlex
import sys
import tempfile
from datetime import date
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML is required and was not found. It is preinstalled in Cowork; "
                     "on another machine install it with: python3 -m pip install PyYAML\n")
    raise SystemExit(1)

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = SKILL_ROOT / "assets" / "examples"

CONSEQUENCE = {"fatal": 0, "costly": 1, "minor": 2}
KNOWABLE = {"now": 0, "later": 1, "never": 2}
COST = {"hours": 0, "days": 1, "weeks": 2, "months": 3}
# Elapsed calendar days a test of each size realistically needs, for the decision-date check.
ELAPSED_DAYS = {"hours": 1, "days": 3, "weeks": 21, "months": 60}
SOURCE = {"given", "assumed"}
BELIEF = {"likely", "unsure", "doubt"}

CONSEQUENCE_LABEL = {
    "fatal": "Fatal. If this is false the proposal does not work at any price.",
    "costly": "Costly. If this is false the proposal survives but gets materially worse.",
    "minor": "Minor. If this is false you absorb it.",
}
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in",
    "is", "it", "its", "of", "on", "or", "our", "that", "the", "to", "we", "will", "with",
    "this", "would", "can", "not", "us", "you", "your", "they", "their",
}


HEDGE = r"\b(?:chance|chances|odds|probability|likelihood|likely|confidence|confident|certain(?:ty)?|sure)"
NUMBER = r"(?:\d{1,3}\s?(?:%|percent)|0\.\d+|\d(?:\.\d+)?\s*(?:in|out\s+of)\s*\d+)"
PROBABILITY_PATTERNS = (
    # "a 70% chance", "80 percent confident", "0.7 probability". A published "95 percent
    # confidence interval" is a sourced measurement, not a laundered guess, so it is exempt.
    re.compile(NUMBER + r"\s*(?:\w+\s+){0,2}?" + HEDGE + r"(?!\s+intervals?\b)", re.I),
    # "chance of 70%", "confidence is 0.8", "odds are 2 in 3"
    re.compile(HEDGE + r"\s*(?:of|is|at|are|:)?\s*" + NUMBER, re.I),
    # "p = 0.7", "p(success) = 0.7"
    re.compile(r"\bp\s*(?:\([^)]{0,40}\))?\s*[=~]\s*0?\.\d+", re.I),
)


# Words that name the act of enquiring but never its object, and the abstractions those
# words reach for. A test built out of nothing else - "do more research", "assess the
# situation", "TBD" - leaves a row looking checkable that nobody can actually check.
GESTURE_WORDS = {
    "about", "alignment", "alternative", "alternatives", "analyse", "analysis", "analyze",
    "appetite", "around", "ask", "assess", "assessment", "back", "background", "best",
    "better", "broader", "carefully", "check", "clarify", "clarity", "consider",
    "consideration", "context", "data", "deeper", "dig", "diligence", "discuss",
    "discussion", "due", "ecosystem", "evaluate", "evaluation", "explore", "feasibility",
    "feedback", "figure", "find", "further", "gather", "general", "generally", "get",
    "implications", "info", "information", "input", "into", "investigate", "investigation",
    "landscape", "learn", "look", "market", "more", "none", "opinion", "opinions", "options",
    "out", "overall", "people", "perspective", "perspectives", "picture", "position",
    "properly", "readiness", "research", "review", "see", "sense", "sentiment", "situation",
    "some", "study", "tba", "tbd", "think", "thoroughly", "thoughts", "understand",
    "viability", "view", "views", "wider",
}

# What a real test names: an act you could watch someone perform, or a thing they could put
# on the table afterwards. One of these, a number, or a proper noun is enough to anchor a
# test that is otherwise mostly enquiry words. The list is deliberately generous - it exists
# to let ordinary tests through, not to define what a test may be.
OBSERVATION_WORDS = {
    "agreement", "accounts", "applicants", "attend", "audit", "batch", "calendar",
    "call", "candidates", "clause", "compare", "confirm", "contract", "count", "counted",
    "customers", "dashboard", "database", "document", "download", "draft", "drive",
    "email", "emails", "export", "fee", "fees", "figures", "file", "files", "form",
    "forms", "geocode", "headcount", "import", "inspect", "interview", "inventory",
    "invoice", "invoices", "lease", "letter", "licence", "license", "list", "log",
    "logged", "logs", "measure", "meet", "message", "messages", "minutes", "note",
    "notes", "number", "numbers", "obtain", "open", "patients", "phone", "pilot",
    "policy", "post", "price", "prices", "prototype", "pull", "quote", "quotes", "rate",
    "rates", "read", "receipt", "reconcile", "record", "records", "replay", "request",
    "rerun", "roster", "rota", "run", "sample", "schedule", "seat", "seats", "send",
    "shadow", "sheet", "sit", "spreadsheet", "statement", "stock", "survey", "terms",
    "test", "ticket", "tickets", "time", "timed", "timesheet", "total", "totals",
    "transcript", "trial", "upload", "users", "visit", "walk", "watch", "write",
}

# An owner that names a group, a rota or nobody in particular. "The team" is the canonical
# one: a test owned by everybody is run by nobody. A job title that resolves to one human
# being - "Practice manager", "Sales operations lead" - names a person and is accepted.
COLLECTIVE_OWNERS = {
    "all", "anybody", "anyone", "board", "business", "committee", "company", "crew",
    "department", "departments", "dept", "everybody", "everyone", "function", "group",
    "groups", "guild", "leadership", "management", "members", "nobody", "none", "organisation",
    "organization", "office", "pending", "people", "pod", "several", "somebody", "someone",
    "squad", "staff", "stakeholders", "tba", "tbd", "team", "teams", "unassigned",
    "unknown", "unowned", "various", "whoever",
}
# Owners that name a function rather than a human being. Only rejected when they stand
# alone: "Procurement" is a rota, "Procurement lead" is a person.
FUNCTION_ONLY_OWNERS = {
    "accounting", "accounts", "admin", "administration", "comms", "communications",
    "compliance", "design", "engineering", "facilities", "finance", "legal", "logistics",
    "marketing", "operations", "ops", "payroll", "procurement", "product", "purchasing",
    "quality", "recruitment", "sales", "security", "support", "training",
}
# Words that never narrow an owner down to one person, wherever they appear in the string.
NEVER_A_PERSON = {
    "anybody", "anyone", "everybody", "everyone", "nobody", "somebody", "someone",
    "tba", "tbd", "unassigned", "unknown", "unowned", "whoever",
}
OWNER_FILLER = {"the", "our", "of", "and", "my", "for", "in", "at"}


def probability_in(text: str):
    """Return the offending substring if `text` launders a guess into a number, else None."""
    for pat in PROBABILITY_PATTERNS:
        m = pat.search(text or "")
        if m:
            return m.group(0).strip()
    return None


def die(msg: str) -> None:
    sys.stderr.write(msg.rstrip() + "\n")
    raise SystemExit(2)


def tokens(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS and len(w) > 2}


def has_anchor(text: str) -> bool:
    """True if `text` names something that exists: a number, a proper noun, or an act or
    artefact from OBSERVATION_WORDS. A capitalised word is only evidence of a proper noun
    when it is not the word that opens a sentence."""
    if re.search(r"\d", text):
        return True
    if tokens(text) & OBSERVATION_WORDS:
        return True
    for sentence in re.split(r"[.!?]\s+", text.strip()):
        for word in sentence.split()[1:]:
            if re.match(r"^[A-Z][a-z]", word):
                return True
    return False


def names_no_observation(text: str) -> bool:
    """True if `text` points at nothing anyone can go and look at.

    Two ways that happens. Every word in it is one of the words we reach for when we mean
    'someone should look into it' - "do more research", "review the data". Or the sentence
    is mostly those words and it never anchors itself to anything real: no number, no
    proper noun, no artefact and no act. "Do more research on our contractual position and
    assess the situation" is the second kind, and it used to pass because two of its words
    happened not to be on the list.

    The second rule needs a clear majority before it fires, so a short ordinary test with
    one enquiry verb in it - "Check the lease", "Ask the supplier" - is never touched. It
    catches the sentence that gestures, not the sentence that is merely terse. Judging
    whether a specific test is specific enough is still yours; this only rejects the ones
    that name nothing at all.

    `tokens` only sees a-z, so a test written in another script tokenises to nothing. That
    is the tokeniser failing to read it, not the author failing to name anything, and a
    ledger written in Japanese must not be rejected for it. Judge only what we can parse.
    """
    if any(ch.isalpha() and not ("a" <= ch.lower() <= "z") for ch in text):
        return False
    words = tokens(text)
    if not words or words <= GESTURE_WORDS:
        return True
    return len(words & GESTURE_WORDS) / len(words) >= 0.6 and not has_anchor(text)


def owner_names_no_person(owner: str):
    """Return why `owner` names no person, or None if it names one.

    A group cannot run a test. "The team", "everyone", "TBD" and a bare function name all
    describe a rota rather than a human being, and the test does not get run. A job title
    one person holds - "Practice manager", "Operations lead", "Me" - does name a person and
    is accepted: insisting on a surname would reject most of the ledgers people write.
    """
    raw = (owner or "").strip()
    if not raw:
        return "it names nobody"
    if any(ch.isalpha() and not ("a" <= ch.lower() <= "z") for ch in raw):
        return None
    words = [w for w in re.findall(r"[a-z]+", raw.lower())
             if len(w) > 1 and w not in OWNER_FILLER]
    if not words:
        return "it names nobody"
    if set(words) & NEVER_A_PERSON:
        return f"'{raw}' names a group rather than a person"
    # In an X-of-Y title the head noun is X, and X is one human being: "Chief of staff" and
    # "Head of people" name a person, however collective the second half sounds.
    parts = re.findall(r"[a-z]+", raw.lower())
    head = words[-1]
    if "of" in parts:
        before = [w for w in parts[:parts.index("of")] if len(w) > 1 and w not in OWNER_FILLER]
        head = before[-1] if before else head
    if head in COLLECTIVE_OWNERS or all(w in COLLECTIVE_OWNERS for w in words):
        return f"'{raw}' names a group rather than a person"
    if len(words) == 1 and words[0] in FUNCTION_ONLY_OWNERS:
        return f"'{raw}' names a function rather than a person"
    return None


def overlap(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta)


def load(path: Path) -> dict:
    if not path.exists():
        die(f"Ledger file not found: {path}\n"
            f"  Paths are resolved against the folder you are in, not the skill folder. Check "
            f"the spelling, or run `ls` to see what is actually here.\n"
            f"  If you have not written a ledger yet, copy the template into this folder and "
            f"fill it in:\n"
            f"      cp {shlex.quote(str(EXAMPLES / 'ledger-template.yaml'))} "
            f"{shlex.quote(path.name or 'my-ledger.yaml')}\n"
            f"  Nothing was written.")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        line = getattr(getattr(exc, "problem_mark", None), "line", None)
        where = f" The parser gave up around line {line + 1}." if line is not None else ""
        die(f"{path} is not valid YAML, so nothing could be read from it.{where}\n"
            f"  Almost every time, it is one of three things:\n"
            f"    - indentation. Every field of a condition lines up under the one above it, "
            f"two spaces in from the `- id:` that starts the block. Tabs are not spaces here.\n"
            f"    - a colon or a `#` inside an unquoted sentence. Wrap the whole value in "
            f"double quotes, or start it with `>` and put the text on the next line, indented.\n"
            f"    - a quote opened and not closed.\n"
            f"  {EXAMPLES / 'ledger-template.yaml'} is a working file to compare against.\n"
            f"  The parser's own words: {exc}\n"
            f"  Fix that line and re-run the same command. Nothing was written.")
    if data is None:
        die(f"{path} is empty, so there is nothing to rank.\n"
            f"  To fix: copy the template into it and fill it in -\n"
            f"      cp {shlex.quote(str(EXAMPLES / 'ledger-template.yaml'))} {shlex.quote(str(path))}\n"
            f"  Then re-run the same command. Nothing was written.")
    if not isinstance(data, dict):
        die(f"{path} must be a YAML mapping at the top level, and it is a "
            f"{type(data).__name__}.\n"
            f"  To fix: the file starts with `proposal:`, `success_looks_like:` and "
            f"`conditions:` at the left margin, and the conditions are a list underneath "
            f"`conditions:`. The list cannot be the whole file.\n"
            f"  {EXAMPLES / 'ledger-template.yaml'} shows the shape. Nothing was written.")
    return data


REQUIRED_FIELD_FIX = {
    "proposal": 'proposal: "The thing someone is being asked to approve, in one sentence, '
                'with a date."',
    "success_looks_like": 'success_looks_like: "What has to be observably true afterwards for '
                          'this to have been the right call."',
    "conditions": "conditions:\n        - id: C1\n          condition: \"...\"\n"
                  "          consequence: fatal\n          knowable: now\n"
                  "          test: \"...\"\n          cost: hours",
}


def validate(data: dict, path: Path) -> list:
    for field in ("proposal", "success_looks_like", "conditions"):
        if field in data and not data.get(field):
            die(f"Ledger field '{field}' is present in {path} but empty.\n"
                f"  To fix: give it a value -\n"
                f"      {REQUIRED_FIELD_FIX[field]}\n"
                f"  Then re-run the same command. Nothing was written.")
        if not data.get(field):
            die(f"Ledger is missing required field '{field}': {path}\n"
                f"  To fix: add it at the left margin, alongside the other top-level fields -\n"
                f"      {REQUIRED_FIELD_FIX[field]}\n"
                f"  Then re-run the same command. Nothing was written.")
    if str(data["proposal"]).startswith("One sentence."):
        die(f"This is still the unedited template: {path}\n"
            f"  To fix: replace 'proposal' and 'success_looks_like' with the real proposal and "
            f"the real observable success sentence, and replace the example conditions with "
            f"yours. Then re-run. Nothing was written.")

    for field in ("proposal", "success_looks_like", "position_on_record", "objection"):
        hit = probability_in(str(data.get(field) or ""))
        if hit:
            die(f"Field '{field}' contains a probability ('{hit}'). This skill states the residual "
                f"bet as a count of things you cannot check, never as a percentage. Remove it, or "
                f"write it as a condition with a test, and re-run. Nothing was written.")

    conds = data["conditions"]
    if not isinstance(conds, list):
        die(f"Ledger field 'conditions' must be a list of condition blocks, and it is a "
            f"{type(conds).__name__}: {path}\n"
            f"  To fix: each condition is its own block under `conditions:`, starting with "
            f"`- id:` and indented two spaces.\n"
            f"      {REQUIRED_FIELD_FIX['conditions']}\n"
            f"  Then re-run the same command. Nothing was written.")

    seen_ids = set()
    cleaned = []
    for i, raw in enumerate(conds, start=1):
        if not isinstance(raw, dict):
            die(f"Condition {i} must be a block of fields, and it is a "
                f"{type(raw).__name__}: {path}\n"
                f"  To fix: give it `id`, `condition`, `consequence`, `knowable`, `test` and "
                f"`cost`, each on its own line, indented under the `- id:` that starts it. "
                f"{EXAMPLES / 'ledger-template.yaml'} shows the shape.\n"
                f"  Then re-run the same command. Nothing was written.")
        cid = str(raw.get("id") or f"C{i}")
        if cid in seen_ids:
            die(f"Two conditions in {path} both have id '{cid}'.\n"
                f"  To fix: ids are how the ranking, the first test and the regrade log refer "
                f"to a row, so they have to be unique. Renumber the later block - C1, C2, C3 "
                f"and so on - and re-run the same command. Nothing was written.")
        seen_ids.add(cid)

        text = str(raw.get("condition") or "").strip()
        if not text:
            die(f"Condition {cid} in {path} has no 'condition' text.\n"
                f"  To fix: write the one statement about the world that would have to hold - "
                f"not a restatement of the proposal, and written so a reasonable person could "
                f"call it true or false -\n"
                f"      condition: \"The current lease can be exited in March without a "
                f"penalty.\"\n"
                f"  Or delete the block. Then re-run the same command. Nothing was written.")
        if text.startswith("One statement about the world"):
            die(f"Condition {cid} is still the template's example text. Replace it with a real "
                f"condition - one statement about the world that a reasonable person could call "
                f"true or false - or delete the block. Then re-run. Nothing was written.")

        cons = str(raw.get("consequence") or "").strip().lower()
        if cons not in CONSEQUENCE:
            die(f"Condition {cid}: 'consequence' must be one of fatal, costly, minor. Got '{cons}'.")

        know = str(raw.get("knowable") or "").strip().lower()
        if know not in KNOWABLE:
            die(f"Condition {cid}: 'knowable' must be one of now, later, never. Got '{know}'.")

        test = str(raw.get("test") or "").strip()
        if know == "now" and not test:
            die(f"Condition {cid} is marked knowable now but has no 'test'. "
                f"If you cannot name the test, it is not knowable now.")
        if know == "never" and test:
            die(f"Condition {cid} is marked knowable never but carries a 'test'. "
                f"Mark it 'later' or remove the test.")
        if test and names_no_observation(test):
            die(f"Condition {cid}: '{test}' is a gesture at research, not a test.\n"
                f"  To fix: rewrite the test in {path} so it names the thing someone opens, "
                f"counts, reads, runs, visits or calls - 'Read clause 14 of the current "
                f"contract', 'Count the paid seats against the design roster'.\n"
                f"  If you cannot name one, the condition is not knowable now: set "
                f"knowable: later, or knowable: never and remove the test, and it moves into "
                f"the bet where it belongs.\n"
                f"  Then re-run the same command. Nothing was written.")

        cost = str(raw.get("cost") or "").strip().lower()
        if know == "never":
            cost = cost or "months"
        if cost not in COST:
            die(f"Condition {cid}: 'cost' must be one of hours, days, weeks, months. Got '{cost}'.")

        src = str(raw.get("source") or "assumed").strip().lower()
        if src not in SOURCE:
            die(f"Condition {cid}: 'source' must be 'given' or 'assumed'. Got '{src}'.")

        belief = raw.get("belief")
        if belief is not None:
            belief = str(belief).strip().lower()
            if belief not in BELIEF:
                if re.search(r"\d", belief):
                    die(f"Condition {cid}: numeric confidence is not accepted. A condition is true "
                        f"or false, not {belief}. Use likely, unsure or doubt.")
                die(f"Condition {cid}: 'belief' must be one of likely, unsure, doubt. Got '{belief}'.")

        proof_text = str(raw.get("proof") or "").strip()
        for label, blob in (("condition", text), ("test", test), ("proof", proof_text)):
            hit = probability_in(blob)
            if hit:
                die(f"Condition {cid}: the {label} contains a probability ('{hit}'). Conditions are "
                    f"true or false, not likely. Rewrite it as a threshold someone can check.")

        cleaned.append({
            "id": cid, "condition": text, "consequence": cons, "knowable": know,
            "test": test, "cost": cost, "proof": proof_text,
            "owner": str(raw.get("owner") or "").strip(), "belief": belief,
            "source": src, "_index": i,
        })
    return cleaned


def rank(conds: list) -> list:
    return sorted(conds, key=lambda c: (CONSEQUENCE[c["consequence"]], KNOWABLE[c["knowable"]],
                                        COST[c["cost"]], c["_index"]))


def first_test(ordered: list):
    for c in ordered:
        if c["consequence"] == "fatal" and c["knowable"] == "now":
            return c, (f"it is fatal and it can be settled before the decision, and it is the "
                       f"cheapest such condition on the ledger at {c['cost']}")
    # A `later` condition with no named early signal buys nothing before the decision, so it
    # cannot be the first test. It belongs in the residual bet, and is skipped here.
    for c in ordered:
        if c["consequence"] == "fatal" and c["knowable"] == "later" and c["test"]:
            return c, ("no fatal condition can be settled before the decision, so this buys the "
                       "earliest partial signal on the most damaging one")
    for c in ordered:
        if c["knowable"] == "now":
            return c, (f"no fatal condition is checkable at all, so this is the most damaging "
                       f"condition that is, and it is the cheapest such condition at {c['cost']}")
    return None, ""


def deadline_flag(data: dict, ordered: list, today: date) -> str:
    """Does the first test actually fit before the decision date? Nobody checks this in a room."""
    raw_date = data.get("decide_by_date")
    if not raw_date or str(raw_date).startswith("YYYY"):
        return ""
    lead, _ = first_test(ordered)
    if lead is None:
        return ""
    if isinstance(raw_date, date):
        deadline = raw_date
    else:
        try:
            deadline = date.fromisoformat(str(raw_date).strip())
        except ValueError:
            return (f"decide_by_date '{raw_date}' is not an ISO date (YYYY-MM-DD), so it was not "
                    f"possible to check whether the first test fits before the decision. Fix the "
                    f"date and re-run.")
    days_left = (deadline - today).days
    need = ELAPSED_DAYS[lead["cost"]]
    if days_left < 0:
        return (f"The decision date {deadline.isoformat()} has already passed. Either this ledger "
                f"is late or the date moved. Set a real date and re-run, or record in writing that "
                f"the decision was taken without the first test ({lead['id']}).")
    if days_left < need:
        return (f"The first test ({lead['id']}) costs {lead['cost']}, which needs about {need} days, "
                f"and the decision is {days_left} days away on {deadline.isoformat()}. It does not "
                f"fit. Either move the date, or tell the decider in writing that they are signing "
                f"without this answer.")
    return ""


def flags(data: dict, conds: list, ordered: list = None, today: date = None) -> list:
    out = []
    if ordered:
        stale = deadline_flag(data, ordered, today or date.today())
        if stale:
            out.append(stale)
    fatal = [c for c in conds if c["consequence"] == "fatal"]
    if not fatal:
        out.append("No condition is marked fatal. Either the proposal is riskless, which is rare, "
                   "or the fatal condition has not been found yet. Go back to the generators before "
                   "trusting this ledger.")
    if len(fatal) > 5:
        out.append(f"{len(fatal)} conditions are fatal and all of them must hold at once. Independently "
                   f"likely conditions stack badly in series. Say in the objection below which of "
                   f"three you are recommending: narrow the proposal so it needs fewer of them, build "
                   f"a plan that makes the cheapest one true rather than a test that checks it, or "
                   f"rebuild the proposal. \"Gather more data\" is not a fourth answer.")
    if not str(data.get("decided_by") or "").strip():
        out.append("No decider is named on this ledger. Add `decided_by` and name the one person "
                   "who signs. A ledger addressed to nobody is filed by nobody.")
    never = [c for c in conds if c["knowable"] == "never"]
    if len(never) > len(conds) / 2:
        out.append("More than half of these conditions can never be checked. That is not a decision "
                   "supported by conditions, it is a bet with paperwork. Say so to the decider.")
    assumed = [c for c in conds if c["source"] == "assumed"]
    if assumed:
        out.append(f"{len(assumed)} of {len(conds)} conditions are marked [assumed]: they were inferred, "
                   f"not stated by the person who owns the decision. Confirm them before anyone acts.")
    for c in conds:
        if overlap(c["condition"], data["proposal"]) >= 0.7:
            out.append(f"{c['id']} mostly restates the proposal rather than naming a condition under it. "
                       f"Rewrite it as something about the world that could be checked.")
    lead, _ = first_test(ordered) if ordered else (None, "")
    for c in conds:
        if c["consequence"] != "fatal" or c["knowable"] != "now":
            continue
        if lead is not None and c["id"] == lead["id"]:
            continue  # the first test is refused outright, not flagged
        why = owner_names_no_person(c["owner"])
        if why:
            out.append(f"{c['id']} is fatal and testable now, and {why}. Name one person against it "
                       f"before this is circulated - an unowned test does not get run.")
    return out


def cell(value) -> str:
    """One markdown cell or bullet. A `|` or a newline inside a condition, test or owner
    silently shifts every column after it, so both are neutralised before the row is built."""
    return re.sub(r"\s+", " ", str(value)).replace("|", "\\|").strip()


def paragraphs(value) -> list:
    """Prose a person wrote in the ledger, as markdown paragraphs. Blank lines separate;
    a wrapped line does not, so a YAML block scalar reads the way it was typed."""
    blocks = re.split(r"\n\s*\n", str(value).strip())
    return [re.sub(r"\s+", " ", b).strip() for b in blocks if b.strip()]


# The two sections the script cannot invent and must not fake. They come from the ledger
# so that re-rendering never destroys them: `position_on_record` is what the decider was
# hoping for, asked after the ranking existed; `objection` is the argument against the
# ledger itself. Until both are in the ledger the document is a draft, and says so.
CLOSERS = (("position_on_record", "position on record"), ("objection", "objection to this ledger"))


def missing_closers(data: dict) -> list:
    return [label for field, label in CLOSERS if not str(data.get(field) or "").strip()]


def spaced(blocks: list) -> list:
    """Paragraph blocks with one blank line between them and none after the last."""
    out = []
    for i, b in enumerate(blocks):
        out.append(b)
        if i != len(blocks) - 1:
            out.append("")
    return out


def and_list(items: list) -> str:
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def render(data: dict, ordered: list, warn: list) -> str:
    lead, why = first_test(ordered)
    residual = [c for c in ordered if c["consequence"] == "fatal" and c["knowable"] != "now"]
    beliefs = [c for c in ordered if c["belief"]]

    missing = missing_closers(data)

    L = []
    L.append("# What would have to be true")
    L.append("")
    if missing:
        L.append(f"> **Draft. Not ready to file.** This document has "
                 f"{and_list(['no ' + m for m in missing])}. Below, **TO WRITE** marks what is "
                 f"missing: the ranking cannot supply it. Put it in the ledger and re-run - until "
                 f"then the script exits 3 rather than 0.")
        L.append("")
    L.append(f"**Proposal.** {data['proposal']}")
    L.append("")
    L.append(f"**Success means.** {data['success_looks_like']}")
    L.append("")
    raw_due = str(data.get("decide_by_date") or "").strip()
    due = f" Decision due {raw_due}." if raw_due and not raw_due.startswith("YYYY") else ""
    if str(data.get("decided_by") or "").strip():
        who = str(data["decided_by"]).strip().rstrip(".").strip()
        L.append(f"**Decided by.** {who}.{due}")
    else:
        L.append(f"**Decided by.** Nobody is named in this ledger. Add `decided_by` and name the "
                 f"one person who signs.{due}")
    L.append("")
    L.append("This is not a verdict on the proposal. It is the list of things the world would have to "
             "look like for it to work, ordered by what it costs you to be wrong and how cheaply you "
             "can find out.")
    L.append("")

    L.append("## Go test this first")
    L.append("")
    if lead is None:
        L.append("Nothing on this ledger can be checked before the decision. Every condition is a bet. "
                 "Take that to the decider as the finding.")
    else:
        L.append(f"**{cell(lead['id'])} - {cell(lead['condition'])}**")
        L.append("")
        L.append(f"- Why this one: {why}.")
        L.append(f"- Test: {cell(lead['test'])}")
        if lead["proof"]:
            L.append(f"- Standard of proof: {cell(lead['proof'])}")
        L.append(f"- Owner: {cell(lead['owner']) or 'UNASSIGNED - this test will not be run until a person is named'}")
        L.append("")
        if lead["consequence"] == "fatal":
            L.append("If this comes back false, stop. Do not test the rest of the ledger.")
        else:
            L.append(f"If this comes back false the proposal survives: this condition is "
                     f"{lead['consequence']}, not fatal. Keep working down the ledger, and read "
                     f"what you are betting on below before anyone signs.")
    L.append("")

    L.append("## Conditions, ordered")
    L.append("")
    L.append("| # | Condition | If false | Knowable | Test | Cost | Owner |")
    L.append("|---|---|---|---|---|---|---|")
    for c in ordered:
        mark = " [assumed]" if c["source"] == "assumed" else ""
        test = c["test"] or "no test exists"
        L.append(f"| {cell(c['id'])} | {cell(c['condition'])}{mark} | {c['consequence']} | {c['knowable']} "
                 f"| {cell(test)} | {c['cost']} | {cell(c['owner']) or '-'} |")
    L.append("")

    L.append("## What you are betting on")
    L.append("")
    if residual:
        L.append("These conditions are fatal and cannot be settled before you commit. They are the bet.")
        L.append("")
        for c in residual:
            L.append(f"- **{cell(c['id'])}** {cell(c['condition'])} ({c['knowable']})"
                     + (f" Earliest signal: {cell(c['test'])}" if c["test"] else ""))
        L.append("")
        n = len(residual)
        noun = "one thing you cannot check" if n == 1 else f"{n} things you cannot check"
        L.append(f"Stated plainly: proceeding means betting that {noun} will go your way. That may be "
                 f"a fine bet. It is still a bet, and the person who signs is the person making it.")
    else:
        L.append("Every fatal condition on this ledger can be checked before you commit. There is no "
                 "residual bet at this level of analysis, which is unusual. Check that the ledger is "
                 "not missing a condition about the future.")
    L.append("")

    L.append("## Notes on this ledger")
    L.append("")
    L.append("- Ordering is by consequence if false, then by whether it can be known now, then by cost "
             "of the test. Belief is not in the sort key.")
    if beliefs:
        L.append(f"- Belief was recorded for {len(beliefs)} "
                 f"{'condition' if len(beliefs) == 1 else 'conditions'} and deliberately not used to "
                 f"order this table: "
                 + ", ".join(f"{c['id']} {c['belief']}" for c in beliefs) + ".")
    else:
        L.append("- No belief was recorded. Nothing was ranked by how sure anyone feels.")
    L.append("- Rows marked [assumed] were inferred rather than stated. They are not evidence.")
    L.append("")

    L.append("## Position on record")
    L.append("")
    if str(data.get("position_on_record") or "").strip():
        L.extend(spaced(paragraphs(data["position_on_record"]) +
                        ["Recorded after the ledger, so it could not steer it."]))
    else:
        L.append("**TO WRITE.** Ask the person who commissioned this what they were hoping the "
                 "answer would be - now, after the ranking exists, not before. Put their answer in "
                 "the ledger as `position_on_record:` and re-run, and it will survive every later "
                 "render.")
    L.append("")

    L.append("## Regrade log")
    L.append("")
    L.append("| id | old -> new | the evidence, dated | who asked |")
    L.append("|---|---|---|---|")
    L.append("")
    L.append("A grade changes on new evidence, never on new argument. If someone asks for a change "
             "and brings none, log the request with `no new evidence` and leave the grade alone.")
    L.append("")

    if warn:
        L.append("## Flags")
        L.append("")
        for w in warn:
            L.append(f"- {w}")
        L.append("")

    L.append("## Objection to this ledger")
    L.append("")
    if str(data.get("objection") or "").strip():
        L.extend(spaced(paragraphs(data["objection"])))
    else:
        L.append("**TO WRITE.** The strongest argument that this ledger asks the wrong question, or "
                 "that the condition ranked first is not the one that actually decides it. At least "
                 "one of: a fatal condition the author has already dismissed and why dismissing it "
                 "was premature; that the first test has been available for months and nobody ran "
                 "it; or that the proposal is the wrong shape and a narrower version needs fewer "
                 "fatal conditions. \"Consider the risks\" is not an objection. Put it in the ledger "
                 "as `objection:` and re-run.")
    L.append("")
    return "\n".join(L)


def build(path: Path, today: date = None) -> tuple:
    data = load(path)
    conds = validate(data, path)
    ordered = rank(conds)
    lead, _ = first_test(ordered)
    if lead is not None:
        why = owner_names_no_person(lead["owner"])
        if why:
            die(f"{lead['id']} is the first test on this ledger and {why}. A test owned by a "
                f"group is not run by anyone, and this document is not worth filing without an "
                f"owner.\n"
                f"  To fix: in {path}, set the owner on {lead['id']} to one person -\n"
                f"      owner: \"Priya Nair\"\n"
                f"  A job title one person holds is fine: \"Practice manager\", \"Operations "
                f"lead\", \"Me\". A department, a team or TBD is not.\n"
                f"  Then re-run the same command. Nothing was written.")
    return data, ordered, flags(data, conds, ordered, today)


STAMP_PREFIX = "<!-- rendered by rank_conditions.py"


def stamp(md: str, ledger: Path) -> str:
    """Sign the rendered file, so a later run can tell its own output from your edits."""
    sha = hashlib.sha256(md.encode("utf-8")).hexdigest()[:16]
    return (f"{md}{STAMP_PREFIX} from {ledger.name}. Anything changed in this file is noticed on "
            f"the next run and never silently overwritten. Text you want to keep belongs in the "
            f"ledger. body-sha256:{sha} -->\n")


def stamp_state(path: Path) -> str:
    """'clean' - this script wrote the file and nobody has touched it since.
    'edited'  - this script wrote it and something in it has changed.
    'foreign' - it came from somewhere else, or cannot be read.

    The signature covers the whole file, not just the part before the stamp. The stamp is an
    HTML comment, so it is invisible in every markdown reader: someone who scrolls to the
    bottom of the rendered document and types a closing note is typing *after* it in the
    source. Hashing only the text above the stamp would call that file clean and destroy the
    note on the next run, which is the exact failure this guard exists to prevent.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "foreign"
    idx = text.rfind(STAMP_PREFIX)
    if idx == -1:
        return "foreign"
    m = re.search(r"body-sha256:([0-9a-f]{16})", text[idx:])
    if not m:
        return "foreign"
    end = text.find("-->", idx)
    if end == -1 or text[end + 3:].strip():
        return "edited"  # something was added below the stamp
    recorded = hashlib.sha256(text[:idx].encode("utf-8")).hexdigest()[:16]
    return "clean" if recorded == m.group(1) else "edited"


def write_out(md: str, ledger: Path, out: Path, force: bool) -> int:
    """Write the document, and never destroy anything a person put in the file by hand."""
    state = stamp_state(out) if out.exists() else "new"
    if state in ("edited", "foreign") and not force:
        what = ("was edited after this script wrote it" if state == "edited"
                else "was not written by this script")
        beside = out.with_name(out.stem + "-new" + out.suffix)
        sys.stderr.write(
            f"Refusing to overwrite {out}: it {what}. Re-rendering would destroy what is in it, "
            f"so nothing was written.\n"
            f"  Keep it and render beside it:\n"
            f"      -o {shlex.quote(str(beside))}\n"
            f"  Better: move the text you wrote by hand into the ledger, where it survives every "
            f"re-run -\n"
            f"      position_on_record: \"...\"\n"
            f"      objection: \"...\"\n"
            f"  Or overwrite it anyway, keeping a copy at {out.name}.bak:\n"
            f"      --force\n")
        return 2
    backup = None
    try:
        if force and state in ("edited", "foreign"):
            backup = out.with_name(out.name + ".bak")
            backup.write_text(out.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(stamp(md, ledger), encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"Could not write output to {out}: {exc}\n")
        return 1
    if backup:
        print(f"The file that was there is saved at {backup}")
    return 0


ORDINALS = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth",
            7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth"}
# Pinned so the rendered blocks in references/worked-examples.md stay reproducible. The
# decision-date check is relative to the run date, so verification must fix a run date.
VERIFY_TODAY = date(2026, 8, 7)


def rejects(path: Path) -> bool:
    """True if the ledger at `path` is rejected with exit code 2 and a reason on stderr."""
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            build(path, today=VERIFY_TODAY)
    except SystemExit as exc:
        return exc.code == 2 and bool(err.getvalue().strip())
    return False


def section_headings(text: str) -> list:
    """The `## ` headings of a document, in the order they appear."""
    return [m.group(1).strip() for m in re.finditer(r"^## (.+)$", text, re.M)]


def prose_rank_claims(text: str, ordered: list) -> list:
    """Every 'C4 ... goes fourth' claim in the prose, checked against the real ranking.

    --verify used to assert only the script's own output, so a wrong ordinal in the
    paragraph that teaches the reader what the output means passed unnoticed. It does not
    any more.
    """
    pos = {c["id"]: i for i, c in enumerate(ordered, 1)}
    word_to_num = {w: n for n, w in ORDINALS.items()}
    out = []
    for m in re.finditer(r"goes\s+(\w+)", text):
        word = m.group(1).lower()
        if word not in word_to_num:
            continue
        before = text[max(0, m.start() - 400):m.start()]
        ids = re.findall(r"\b(C\d+)\b", before)
        if not ids or ids[-1] not in pos:
            continue
        cid, claimed, actual = ids[-1], word_to_num[word], pos[ids[-1]]
        out.append((f"prose says {cid} goes {word}", claimed == actual,
                    f"{cid} actually goes {ORDINALS.get(actual, actual)}"))
    return out


def guard_checks() -> list:
    """The two guards SKILL.md promises, asserted in both directions.

    A guard is only worth having if it fires on the thing it names and stays quiet on
    ordinary correct work. An earlier round of this library shipped a check that caught its
    fixture and refused five innocent sentences out of six; the second half of this list is
    there so that cannot happen here unnoticed.
    """
    out = []
    for owner, expected in (
        # Named nobody. These must be refused.
        ("the team", True), ("The team", True), ("Team", True), ("the design team", True),
        ("everyone", True), ("Someone", True), ("TBD", True), ("n/a", True), ("", True),
        ("Procurement", True), ("Marketing", True), ("the committee", True),
        # Named somebody. These must all stand.
        ("Priya Nair", False), ("Marcus", False), ("Me", False), ("Practice manager", False),
        ("Operations lead", False), ("Sales operations lead", False), ("Head of design", False),
        ("Procurement lead", False), ("Dr Okonjo", False), ("Owner-partner", False),
        ("Owner-partner, with the practice solicitor", False), ("the CFO", False),
        ("Jean-Luc Meyer", False), ("田中さん", False),
        # An X-of-Y title is one person however collective Y sounds. Both of these were
        # refused by a first draft of this check, which is the failure it exists to avoid.
        ("Chief of staff", False), ("Head of people", False), ("Director of operations", False),
    ):
        got = owner_names_no_person(owner) is not None
        out.append((f"owner {owner!r} is {'refused' if expected else 'accepted'}",
                    got == expected, f"{'refused' if got else 'accepted'} instead"))

    for test, expected in (
        # Gestures at research. These name nothing anyone can go and look at.
        ("Do more research on our contractual position and assess the situation.", True),
        ("Do more research on the vendor landscape and report back.", True),
        ("Assess the situation and get some input.", True),
        ("Investigate the competitor situation.", True),
        ("Ask around and see what people think.", True),
        ("Review the data.", True), ("TBD", True), ("Look into it further.", True),
        # Ordinary tests. Every one of these must stand, enquiry words and all.
        ("Read the termination clause and the notice schedule in the existing agreement.", False),
        ("Check the lease.", False), ("Ask the supplier.", False),
        ("Ask the three site managers what they order weekly.", False),
        ("Get the vendor's written answer on next-day coverage.", False),
        ("Review the first quarter's invoices and count the orders placed outside the contract.",
         False),
        ("Look at the last three invoices and check the discount.", False),
        ("Find out from HR whether the covenant applies to Northwind.", False),
        ("Geocode the existing patient roster against both addresses and count.", False),
        ("Visit at 9am and at 5pm on a weekday.", False),
        ("Sit with two designers for an afternoon and watch them rebuild one screen in Penpot.",
         False),
        ("Discuss the break clause with the landlord's agent, in writing.", False),
        ("契約書の解約条項を読む。", False),
    ):
        got = names_no_observation(test)
        out.append((f"test {test[:52]!r} is {'refused' if expected else 'accepted'}",
                    got == expected, f"{'refused' if got else 'accepted'} instead"))

    # Nothing a person put in the output file by hand is ever destroyed by a re-render.
    with tempfile.TemporaryDirectory() as tmp:
        ledger = EXAMPLES / "clinic-second-location.yaml"
        data, ordered, warn = build(ledger, today=VERIFY_TODAY)
        doc = render(data, ordered, warn)
        target = Path(tmp) / "condition-ledger.md"

        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            fresh = write_out(doc, ledger, target, force=False)
        out.append(("a first render writes the file", fresh == 0 and target.exists(), fresh))
        out.append(("the rendered file is signed so a later run can recognise it",
                    stamp_state(target) == "clean", stamp_state(target)))

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            again = write_out(doc, ledger, target, force=False)
        out.append(("re-rendering over its own untouched output is allowed", again == 0, again))

        target.write_text(target.read_text(encoding="utf-8").replace(
            "## Regrade log", "A note somebody typed in by hand.\n\n## Regrade log"), encoding="utf-8")
        out.append(("a hand edit is detected", stamp_state(target) == "edited", stamp_state(target)))
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            refused = write_out(doc, ledger, target, force=False)
        out.append(("re-rendering over a hand-edited file is refused", refused == 2, refused))
        out.append(("the hand-written text is still in the file", "typed in by hand" in
                    target.read_text(encoding="utf-8"), "it was overwritten"))
        out.append(("the refusal says how to recover",
                    "--force" in err.getvalue() and "-o " in err.getvalue(), err.getvalue()[:80]))

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            forced = write_out(doc, ledger, target, force=True)
        backup = target.with_name(target.name + ".bak")
        out.append(("--force overwrites and keeps a copy of what was there",
                    forced == 0 and backup.exists() and "typed in by hand" in
                    backup.read_text(encoding="utf-8"), "no usable backup"))

        foreign = Path(tmp) / "someone-elses.md"
        foreign.write_text("# A document this script did not write\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            blocked = write_out(doc, ledger, foreign, force=False)
        out.append(("a file this script did not write is never clobbered",
                    blocked == 2 and "did not write" in foreign.read_text(encoding="utf-8"), blocked))

        # The stamp is an HTML comment and so invisible in every markdown reader. A person
        # who scrolls to the end of the rendered document and types is typing below it in
        # the source, and that text has to be as safe as text typed anywhere else.
        tail = Path(tmp) / "note-at-the-end.md"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            write_out(doc, ledger, tail, force=False)
        with tail.open("a", encoding="utf-8") as fh:
            fh.write("\nA closing note typed below the stamp.\n")
        out.append(("text added below the stamp counts as a hand edit",
                    stamp_state(tail) == "edited", stamp_state(tail)))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            tail_blocked = write_out(doc, ledger, tail, force=False)
        out.append(("a note typed below the stamp survives a re-render",
                    tail_blocked == 2 and "typed below the stamp" in
                    tail.read_text(encoding="utf-8"), "it was overwritten"))

    # Every refusal has to leave the reader with a next move, not only a complaint. The
    # ledger these are broken out of is otherwise valid, so each one fails for exactly the
    # named reason.
    good = """proposal: "Move the clinic to the Fairview unit in March."
success_looks_like: "Fairview covers its own costs by month nine."
conditions:
  - id: C1
    condition: "The current lease can be exited in March without a penalty."
    consequence: fatal
    knowable: now
    test: "Read the break clause in the signed lease."
    cost: hours
    owner: "Priya Nair"
"""
    breakages = {
        "a file that is not there": None,
        "an indentation mistake": good.replace("    consequence: fatal", "   consequence: fatal"),
        "an empty file": "",
        "a top level that is a list": "- id: C1\n- id: C2\n",
        "a missing proposal": good.split("\n", 1)[1],
        "a repeated id": good + good.split("conditions:\n", 1)[1],
        "a condition with no text": good.replace(
            'condition: "The current lease can be exited in March without a penalty."',
            'condition: ""'),
        "a gesture instead of a test": good.replace(
            "Read the break clause in the signed lease.", "Do more research and assess it."),
        "a first test owned by a group": good.replace('"Priya Nair"', '"the team"'),
    }
    with tempfile.TemporaryDirectory() as tmp:
        for label, body in breakages.items():
            led = Path(tmp) / "led.yaml"
            if body is None:
                led = Path(tmp) / "not-here.yaml"
            else:
                led.write_text(body, encoding="utf-8")
            err = io.StringIO()
            code = None
            try:
                with contextlib.redirect_stderr(err):
                    build(led, today=VERIFY_TODAY)
            except SystemExit as exc:
                code = exc.code
            text = err.getvalue()
            recovers = any(k in text for k in ("To fix", "Then re-run", "To fix:", "cp ",
                                               "and re-run"))
            out.append((f"the refusal for {label} says how to recover",
                        code == 2 and recovers, text.strip()[:110] or f"exit {code}"))

    # A ledger that names no decider still says so in the document, not only in the flags.
    # Nothing else in --verify exercises that branch: both worked examples name one.
    anon = {k: v for k, v in load(EXAMPLES / "clinic-second-location.yaml").items()
            if k != "decided_by"}
    aconds = validate(anon, EXAMPLES / "clinic-second-location.yaml")
    aordered = rank(aconds)
    amd = render(anon, aordered, flags(anon, aconds, aordered, VERIFY_TODAY))
    out.append(("a ledger with no decider still renders a Decided by line",
                "**Decided by.** Nobody is named" in amd, "the line was omitted"))
    return out


def verify() -> int:
    """Assert the worked example in SKILL.md, the rendered blocks and the prose that
    explains them, then assert every deliberate failure case still fails loudly."""
    checks = []
    ex = EXAMPLES / "clinic-second-location.yaml"
    data, ordered, warn = build(ex, today=VERIFY_TODAY)
    ids = [c["id"] for c in ordered]
    checks.append(("order is C3, C1, C5, C2, C4, C6", ids == ["C3", "C1", "C5", "C2", "C4", "C6"], ids))

    lead, why = first_test(ordered)
    checks.append(("first test is C3", lead is not None and lead["id"] == "C3",
                   lead["id"] if lead else None))
    checks.append(("first test costs hours", lead is not None and lead["cost"] == "hours",
                   lead["cost"] if lead else None))

    residual = [c["id"] for c in ordered if c["consequence"] == "fatal" and c["knowable"] != "now"]
    checks.append(("residual bet is C5 alone", residual == ["C5"], residual))

    md = render(data, ordered, warn)
    checks.append(("belief is excluded from the sort key",
                   "deliberately not used to order this table" in md, None))
    checks.append(("assumed rows are marked", "[assumed]" in md, None))
    checks.append(("the deliverable carries a regrade log", "## Regrade log" in md, None))

    # The prose and the rendered blocks in references/worked-examples.md, pinned.
    wex_path = SKILL_ROOT / "references" / "worked-examples.md"
    if not wex_path.exists():
        sys.stderr.write(f"Cannot verify: {wex_path} is missing.\n")
        return 1
    wex = wex_path.read_text(encoding="utf-8")
    checks.append(("clinic rendered block is byte-identical to script output",
                   md.strip() in wex, "rendered block has drifted from the script"))

    job = EXAMPLES / "job-offer.yaml"
    jdata, jordered, jwarn = build(job, today=VERIFY_TODAY)
    jmd = render(jdata, jordered, jwarn)
    checks.append(("job-offer rendered block is byte-identical to script output",
                   jmd.strip() in wex, "rendered block has drifted from the script"))
    jlead, _ = first_test(jordered)
    checks.append(("job-offer first test is C2, the earliest signal on a fatal-later condition",
                   jlead is not None and jlead["id"] == "C2", jlead["id"] if jlead else None))
    checks.append(("job-offer residual bet is three conditions wide",
                   len([c for c in jordered
                        if c["consequence"] == "fatal" and c["knowable"] != "now"]) == 3, None))

    # Scope each prose claim to the section that owns it, so a claim about the clinic is
    # never accidentally validated against the job-offer ranking.
    sections = re.split(r"\n## (?=\d\. )", wex)
    clinic_prose = next((s for s in sections if "clinic-second-location.yaml" in s), "")
    job_prose = next((s for s in sections if "job-offer.yaml" in s), "")
    claims = prose_rank_claims(clinic_prose, ordered) + prose_rank_claims(job_prose, jordered)

    # SKILL.md teaches the same example and must not drift from it either.
    skill_path = SKILL_ROOT / "SKILL.md"
    if not skill_path.exists():
        sys.stderr.write(f"Cannot verify: {skill_path} is missing.\n")
        return 1
    skill_md = skill_path.read_text(encoding="utf-8")
    stated = re.search(r"order is\s+((?:C\d+,\s+)+C\d+)", skill_md)
    checks.append(("SKILL.md states the clinic order and it is correct",
                   stated is not None and re.split(r",\s+", stated.group(1)) == ids,
                   f"SKILL.md says {stated.group(1) if stated else 'nothing'}, actual {ids}"))
    claims += prose_rank_claims(skill_md, ordered)

    # The deliverable has a mandatory shape and it lands on the objection to itself, so the
    # reader puts it down holding the challenge rather than a conclusion. Assert that the
    # template in SKILL.md and the document the script actually renders are the same one.
    tmpl = re.search(r"```markdown\n(.*?)\n```", skill_md, re.S)
    checks.append(("SKILL.md carries the output template", tmpl is not None, None))
    tmpl_sections = section_headings(tmpl.group(1)) if tmpl else []
    checks.append(("the template in SKILL.md ends on the objection",
                   tmpl_sections[-1:] == ["Objection to this ledger"], tmpl_sections[-1:]))
    for label, doc in (("clinic", md), ("job-offer", jmd)):
        rendered = section_headings(doc)
        # Flags is rendered only when the script raises one. The template lists it either way.
        expected = [h for h in tmpl_sections if h != "Flags" or "Flags" in rendered]
        checks.append((f"{label} sections match the SKILL.md template, in order",
                       rendered == expected, f"rendered {rendered}, template {expected}"))
        checks.append((f"{label} ends on the objection, not on a verdict",
                       rendered[-1:] == ["Objection to this ledger"], rendered[-1:]))

    checks.append(("the prose makes checkable rank claims",
                   len(claims) >= 2, f"only {len(claims)} 'it goes Nth' claims found"))
    checks.extend(claims)

    # Both worked examples carry the two closing sections, so both render as finished
    # documents rather than as drafts with a TODO where the challenge should be.
    for label, doc in (("clinic", md), ("job-offer", jmd)):
        checks.append((f"{label} renders a real objection, not a prompt to write one",
                       "**TO WRITE.**" not in doc and "Draft. Not ready to file." not in doc,
                       "the rendered document still asks the reader to write a section"))

    for name in ("bad-no-test.yaml", "bad-probability.yaml", "bad-unowned-first-test.yaml",
                 "bad-gesture-test.yaml", "bad-collective-owner.yaml", "bad-vague-test.yaml"):
        checks.append((f"{name} is rejected with exit 2 and a reason on stderr",
                       rejects(EXAMPLES / name), None))

    # And a whole ledger of ordinary correct work, which must sail through.
    omd = ""
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            odata, oordered, owarn = build(EXAMPLES / "ordinary-accepted.yaml", today=VERIFY_TODAY)
            omd = render(odata, oordered, owarn)
    except SystemExit:
        pass
    checks.append(("ordinary-accepted.yaml is accepted rather than refused", bool(omd),
                   "an ordinary ledger was rejected"))
    checks.append(("ordinary-accepted.yaml renders a finished document",
                   bool(omd) and "**TO WRITE.**" not in omd, "it rendered as a draft"))

    checks.extend(guard_checks())

    ok = True
    for name, passed, got in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"   got: {got}" if not passed else ""))
        ok = ok and passed
    if not ok:
        sys.stderr.write("Verification failed: the script, the worked example in SKILL.md and the "
                         "rendered blocks and prose in references/worked-examples.md no longer "
                         "agree. Fix whichever one is wrong before shipping.\n")
        return 1
    print(f"\nAll {len(checks)} checks passed.")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(
        description="Rank a condition ledger by damage-if-false and cheapness-to-test.")
    p.add_argument("ledger", nargs="?", help="Path to the YAML condition ledger.")
    p.add_argument("-o", "--out", default=None,
                   help="Output markdown path. Defaults to ./condition-ledger.md in the current "
                        "directory. Use - for stdout.")
    p.add_argument("--force", action="store_true",
                   help="Overwrite an output file that was edited by hand. A copy of it is kept "
                        "alongside as <name>.bak first.")
    p.add_argument("--verify", action="store_true",
                   help="Check the bundled worked example and the deliberate failure case.")
    args = p.parse_args()

    if args.verify:
        return verify()
    here = Path(__file__).resolve()
    if not args.ledger:
        sys.stderr.write(
            "No ledger given. This script ranks a YAML ledger you write; it cannot start from "
            "nothing.\n"
            "  Copy the template into the folder you are working in:\n"
            f"      cp {shlex.quote(str(EXAMPLES / 'ledger-template.yaml'))} my-ledger.yaml\n"
            "  Fill it in, then rank it:\n"
            f"      python3 {shlex.quote(str(here))} my-ledger.yaml -o condition-ledger.md\n"
            "  Or check that this skill itself is intact:\n"
            f"      python3 {shlex.quote(str(here))} --verify\n")
        return 1

    ledger = Path(args.ledger).expanduser()
    data, ordered, warn = build(ledger)
    md = render(data, ordered, warn)
    missing = missing_closers(data)

    if args.out == "-":
        sys.stdout.write(md)
        if missing:
            sys.stderr.write(f"This document is a draft: it has "
                             f"{and_list(['no ' + m for m in missing])}. Add "
                             f"{'those fields' if len(missing) > 1 else 'that field'} to "
                             f"{ledger} and re-run. Exit code 3 means written but not "
                             f"finished.\n")
            return 3
        return 0
    out = Path(args.out).expanduser() if args.out else Path.cwd() / "condition-ledger.md"
    failed = write_out(md, ledger, out, args.force)
    if failed:
        return failed
    lead, _ = first_test(ordered)
    print(f"Wrote {out}")
    print(f"{len(ordered)} conditions ranked. First test: "
          f"{lead['id'] + ' - ' + lead['condition'] if lead else 'none - every condition is a bet'}")
    for w in warn:
        print(f"FLAG: {w}")
    if missing:
        print(f"\nDRAFT - do not circulate this yet: it has "
              f"{and_list(['no ' + m for m in missing])}.")
        print(f"  Add {'them' if len(missing) > 1 else 'it'} to {ledger}, at the top level next "
              f"to `proposal`:")
        if "position on record" in missing:
            print('      position_on_record: "What the person who commissioned this was hoping '
                  'the answer would be."')
        if "objection to this ledger" in missing:
            print('      objection: "The strongest argument against this ledger. One paragraph, '
                  'and it has to cost something."')
        print("  Then re-run the same command. Writing them there rather than into the markdown "
              "means the next render keeps them.")
        print("  Exit code 3 means written but not finished, not failed.")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
