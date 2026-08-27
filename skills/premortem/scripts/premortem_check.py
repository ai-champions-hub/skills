#!/usr/bin/env python3
"""Validate a premortem YAML file and emit the ranked premortem plus the dated check calendar.

Checks the things a model gets wrong by eye: causes with no early-warning indicator,
indicators that arrive after the point of no return, actions that land after the point of
no return, actions owned by a team or by a job title rather than a person, actions with no
home outside this document, actions whose verb cannot be marked done, a fatal irreversible
cause with no early warning left as a note rather than a decision, and probability or
confidence fields that crept in.

Blocking problems exit 1 with one line each on stderr. Non-blocking warnings print to
stderr, above the findings, and do not change the exit code. Malformed input exits 2 with a
one-line reason. --init writes the blank schema so nobody has to type it from memory.

Python 3.11 + PyYAML. Preinstalled in Cowork; elsewhere: python3 -m pip install PyYAML.
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_GOOD = SKILL_ROOT / "assets" / "example-premortem.yaml"
EXAMPLE_BAD = SKILL_ROOT / "assets" / "example-bad.yaml"
SKILL_MD = SKILL_ROOT / "SKILL.md"

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML ships with Cowork
    sys.stderr.write(
        "premortem_check: PyYAML is not available. Install with: python3 -m pip install PyYAML\n"
    )
    raise SystemExit(2)

BANDS = ("fatal", "major", "recoverable")
BAND_RANK = {b: i for i, b in enumerate(BANDS)}

# How many days after "today" still counts as the start of the next working week.
MONDAY_WINDOW_DAYS = 10
MONDAY_MAX_ITEMS = 3

# Verbs that describe activity rather than a completed outcome. An action starting with
# one of these cannot be marked done, which is the documented reason follow-up items die.
PROCESS_VERBS = {
    "review", "monitor", "explore", "investigate", "consider", "discuss", "track",
    "assess", "evaluate", "examine", "ensure", "improve", "optimise", "optimize",
    "manage", "oversee", "watch", "revisit", "align", "socialise", "socialize",
    "understand", "analyse", "analyze", "look", "keep", "think", "reflect", "study",
    "gauge", "follow",
}

# Owners that are not a person.
NON_OWNERS = {
    "", "tbd", "tba", "n/a", "na", "none", "unassigned", "we", "us", "everyone",
    "someone", "anyone", "all", "team", "the team", "ops", "operations", "it",
    "engineering", "legal", "finance", "compliance", "management", "leadership",
    "the board", "board", "staff", "everybody", "me", "i", "him", "her", "them",
    "myself", "you",
}
NON_OWNER_PATTERN = re.compile(r"\b(team|dept|department|committee|group|function)\b", re.I)

# A job title is a function wearing a person's clothes. "CFO", "Head of Finance" and "Ops
# Manager" all read like an owner and none of them names one: the title outlives whoever
# holds it today, so the work moves to nobody the week they change. Role nouns and C-suite
# initialisms are what make a string a title.
TITLE_WORDS = {
    "officer", "head", "director", "manager", "mgr", "lead", "leader", "chief", "president",
    "vice", "analyst", "controller", "comptroller", "counsel", "coordinator", "supervisor",
    "administrator", "admin", "executive", "exec", "principal", "partner", "specialist",
    "engineer", "developer", "designer", "architect", "consultant", "advisor", "adviser",
    "secretary", "treasurer", "chair", "chairman", "chairwoman", "chairperson", "founder",
    "cofounder", "owner", "representative", "rep", "liaison", "steward", "sponsor",
    "stakeholder", "point", "contact", "poc",
    "ceo", "cfo", "coo", "cto", "cio", "cmo", "chro", "cro", "cso", "ciso", "cco", "cpo",
    "clo", "cdo", "cxo", "evp", "svp", "avp", "vp", "gm", "md", "hr", "pm", "pmo", "sre",
    "qa", "pa", "ea",
}

# The words a title is padded out with: the department it sits over, the seniority in front
# of it, and the connectives between. None of these names a person either, so an owner built
# only from these plus TITLE_WORDS names a chair rather than whoever is sitting in it.
# Deliberately excludes words that are also ordinary surnames - field, dean, ward, baker.
FUNCTION_WORDS = {
    "finance", "legal", "ops", "operations", "marketing", "sales", "human", "resources",
    "engineering", "it", "technology", "tech", "product", "data", "design", "comms",
    "communications", "people", "facilities", "procurement", "purchasing", "security",
    "risk", "compliance", "tax", "audit", "payroll", "brand", "growth", "revenue",
    "customer", "client", "account", "accounts", "accounting", "project", "programme",
    "program", "delivery", "quality", "assurance", "research", "clinical", "laboratory",
    "lab", "financial", "operational", "technical", "regulatory", "medical", "scientific",
    "administrative", "strategic", "relations", "affairs", "governance", "engagement",
    "experience", "enablement", "success", "acquisition", "insurance", "claims", "treasury",
    "reporting", "practice", "site", "health", "safety",
    "commercial", "creative", "editorial", "content", "media", "studio", "retail",
    "support", "service", "services", "logistics", "supply", "warehouse", "manufacturing",
    "production", "digital", "platform", "infrastructure", "systems", "analytics",
    "insights", "strategy", "planning", "business", "office", "campaign", "publishing",
    "events", "training", "learning", "development", "talent", "recruitment", "recruiting",
    "hiring", "board", "council", "leadership", "management", "staff", "division", "unit",
    "squad", "pod", "crew", "workstream",
    "the", "a", "an", "of", "for", "and", "or", "to", "in", "at", "on", "from", "our",
    "their", "his", "her", "its", "my", "your", "co", "senior", "junior", "snr", "jnr",
    "sr", "jr", "deputy", "assistant", "associate", "interim", "acting", "global",
    "regional", "national", "local", "corporate", "general", "managing", "central",
    "joint", "incoming", "outgoing", "current", "designated", "nominated", "responsible",
    "relevant", "appropriate", "respective", "role", "position", "holder", "owns", "is",
    "are", "was", "time", "whoever",
    "whomever", "tbd", "tba", "tbc", "na", "none", "unassigned", "we", "us", "everyone",
    "someone", "anyone", "everybody", "nobody", "all", "me", "i", "him", "them", "myself",
    "you",
}
NON_PERSON_WORDS = TITLE_WORDS | FUNCTION_WORDS

# The department in front of a role noun is an open set — store, ward, shift, release,
# safety, sprint — and no list of departments keeps up with it, so the second rule anchors on
# the role noun instead: whatever sits in front of "Manager", the string still names a chair.
# These are the role words that are not also ordinary surnames, which is why "head", "dean",
# "chair", "marshall", "steward" and "ward" are kept out of it — "Edith Head" is a person.
ROLE_NOUNS = {
    "manager", "mgr", "director", "officer", "supervisor", "coordinator", "administrator",
    "controller", "comptroller", "analyst", "executive", "consultant", "specialist",
    "architect", "engineer", "developer", "designer", "investigator", "president",
    "treasurer", "chairman", "chairwoman", "chairperson", "secretary", "counsel",
    "liaison", "sponsor", "representative", "lead", "leader", "principal", "owner",
    "auditor", "accountant",
}
# Roles that only read as a title with something hanging off them: "Head of School" is a
# title where "Edith Head" is a person, "Dean of Students" where "Dean Baker" is not.
OF_ROLES = ROLE_NOUNS | {"head", "chief", "chair", "dean"}
KNOWN_NON_NAME_WORDS = NON_PERSON_WORDS | OF_ROLES

# The head noun a job title ends on, used only on the free sentence in 'where_actions_live'.
# "moved by the HR Systems Lead" and "moved by the Director of Payroll" both name a chair.
TITLE_HEADS = ROLE_NOUNS | {"head", "chief", "chair", "dean"} | {
    "ceo", "cfo", "coo", "cto", "cio", "cmo", "chro", "cro", "cso", "ciso", "cco", "cpo",
    "clo", "cdo", "cxo", "evp", "svp", "avp", "vp", "gm", "md", "hr", "pm", "pmo", "sre",
    "qa",
}
# Heads that name a body of people rather than one of them.
GROUP_HEADS = {
    "team", "teams", "group", "committee", "board", "council", "department", "dept",
    "function", "staff", "leadership", "management", "division", "unit", "squad", "pod",
    "crew", "workstream",
}
# What follows "by" in "by Friday" or "by September" is a deadline, not a mover. Without
# this list a date would read as a name and silence the mover check in the same sentence.
DATE_WORDS = {
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "today",
    "tomorrow", "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december", "noon", "midday", "midnight", "then",
    "close", "cob", "eod", "week", "month", "quarter", "year", "day", "kickoff", "signature",
    "circulation", "signing",
}
# The mover in 'where_actions_live' is whoever follows "by": "copied into the tracker by
# Priya Raman by 4 September". Six words is enough for the longest title anyone writes. The
# second, optional group is the apposition a person is introduced with - "by the CFO, Priya
# Raman" names the same individual "by Priya Raman, CFO" does, and neither is a finding.
# A second "by" ends the phrase: in "by Friday by the Ops Manager" the deadline must not
# swallow the mover, or the one phrase that names nobody is never read.
HOME_MOVER_PATTERN = re.compile(
    r"\b[Bb]y\s+([^\W\d_][\w'’-]*(?:\s+(?![Bb]y\b)[^\W\d_][\w'’-]*){0,5})"
    r"(?:\s*[,(–—-]\s*((?![Bb]y\b)[^\W\d_][\w'’-]*"
    r"(?:\s+(?![Bb]y\b)[^\W\d_][\w'’-]*){0,3}))?"
)
# Words that can sit inside a job title or a group name without naming anybody, and the head
# nouns such a phrase ends on. Used only to pick the mover out of a free sentence.
MOVER_FILLER = KNOWN_NON_NAME_WORDS | GROUP_HEADS
MOVER_HEADS = TITLE_HEADS | GROUP_HEADS
# A mover is one noun phrase - "the Release Manager". These words say the phrase after "by"
# is a clause or a deadline instead: a second determiner ("by the end of the leadership
# offsite"), or a word that puts the phrase on a calendar ("by the Monday board meeting").
# Either way nobody is being named, and flagging it would be noise on a sentence that names
# the mover somewhere else.
DETERMINERS = {
    "the", "a", "an", "this", "that", "these", "those", "our", "their", "its", "his", "her",
    "my", "your",
}
SEQUENCE_WORDS = {
    "first", "second", "third", "fourth", "fifth", "last", "next", "final", "previous",
    "following", "upcoming", "same", "whole", "entire", "every", "each", "any",
}

# The four things a fatal, irreversible cause with no early warning can end in. "Note it and
# move on" is not one of them, which is why the field is required rather than optional.
CHOICES = {
    "design_out": "Choice recorded: design it out.",
    "insure": "Choice recorded: insure against it — a clause, a reserve, or a second supplier.",
    "accept_in_writing": "Choice recorded: accepted in writing by {who}.",
    "do_not_proceed": "Choice recorded: do not proceed.",
}

# A person written with their title carries a separator between the two — "Priya Raman, CFO",
# "Dana Whitfield (Head of Finance)", "Marcus Bell — Ops Manager". Splitting on it lets each
# side be judged alone, so one side naming a person is enough to clear the owner.
TITLE_SEPARATORS = re.compile(r"[,;/|()\[\]{}]|\s[-–—]+\s")
# "C.F.O." is the same non-owner as "CFO": collapse a dotted run of single letters first.
DOTTED_INITIALISM = re.compile(r"\b(?:[^\W\d_]\.){2,}")

GROUP_NOT_PERSON = (
    "Work owned by a group, or by nobody in particular, gets done by nobody. Name one person."
)
TITLE_NOT_PERSON = (
    "That is a job title, not a person: the title outlives whoever holds it today, and the "
    "work moves to nobody the week they change. Name the individual — \"Priya Raman\", or "
    "\"Priya Raman, CFO\" if the title matters."
)

# "TBD" answers "where do these live" the way "TBD" answers "who owns this": it does not. A
# field holding nothing but a placeholder or punctuation names no tracker, so it fails the
# same check an unset one does.
NO_HOME_ANSWERS = {
    "", "tbd", "tba", "tbc", "na", "none", "nil", "nothing", "unknown", "unassigned",
    "pending", "later", "somewhere", "everywhere",
}

# The output template in SKILL.md hands the user a line with square-bracket blanks in it.
# Pasted in unfilled it reads as a home and names none, so it has to fail the same check as
# an empty field. A markdown link - [the tracker](https://...) - is a filled-in answer, not
# a blank, so a bracket followed by '(' does not count.
HOME_PLACEHOLDER_PATTERN = re.compile(
    r"\[[^\]]*\b(?:name|tracker|calendar|agenda|date|owner|who|insert|tbd|todo)[^\]]*\](?!\()",
    re.I,
)

# Keys anywhere in the document that reintroduce false precision.
FORBIDDEN_KEYS = {
    "likelihood", "probability", "prob", "confidence", "odds", "chance", "p",
    "risk_score", "score", "percent", "percentage", "certainty",
}

# The same false precision written into a free-text value instead of a key. The rendered
# document tells the reader that no probabilities appear in it, so a percentage or a stated
# likelihood inside a cell makes the deliverable false about itself.
FORBIDDEN_VALUE_PATTERN = re.compile(
    r"%|\bp\s*=|\b(?:probabilit(?:y|ies)|likelihoods?|confidence|odds|percent|percentage)\b",
    re.I,
)

# First names that are also ordinary English words. Matching one of these as a bare token
# fires NAMED_IN_OBITUARY on any document whose action owner is called Will or Mark, so a
# first name on this list counts only when the owner's full name appears.
COMMON_WORD_NAMES = {
    "will", "mark", "grant", "rose", "may", "bill", "art", "drew", "jack", "bob", "don",
    "frank", "rich", "chase", "hunter", "miles", "reed", "wade", "victor", "faith", "hope",
    "grace", "joy", "june", "april", "dawn", "summer", "pearl", "ruby", "jade", "olive",
    "penny", "sky", "star", "the", "a", "an",
}

REQUIRED_TOP = ("decision", "commit_date", "point_of_no_return", "failure_date",
                "outside_view", "causes")
MIN_CAUSES = 5

RECORD_NOTICE = (
    "> The \"What happened\" section is a constructed scenario, not a prediction and not a "
    "record of\n> events. The Causes, Early warning and Actions tables are the working "
    "document. This file is a\n> written record: assume it can be produced in litigation, a "
    "regulatory exam, or a board pack."
)


class PremortemError(Exception):
    """Raised with a human-readable reason. Always fatal, always exit 2."""


def _cell(value) -> str:
    """Make a value safe for a markdown table cell.

    A pipe or a newline inside a field silently splits or breaks the row, producing a
    mangled deliverable with a zero exit code. Escape and flatten instead.
    """
    s = "" if value is None else str(value)
    return s.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _prose(value) -> str:
    """Make a multi-line free-text value safe to drop into the document body.

    The obituary and the scope-limits note are the only fields rendered as prose rather
    than through _cell(). A line starting with '#' opens a section, so an obituary carrying
    '## Recommendation' adds a section the output template does not have and ends the
    document on reassurance. Escape headings and setext underlines, and keep the line
    breaks, which is why this is not _cell().
    """
    out = []
    for line in ("" if value is None else str(value)).splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            line = line.replace("#", "\\#", 1)
        elif stripped and set(stripped) <= {"-", "="}:
            line = "\\" + stripped
        out.append(line)
    return "\n".join(out).strip()


def _line(value) -> str:
    """Flatten a free-text field that is dropped into a sentence of the script's own.

    The outside-view line reads "Reference class: X. Base rate: Y (Z)." A newline inside X
    would split that paragraph, and a '#' starting the new line would open a section, so the
    field is folded to one line first. Trailing punctuation is dropped because the sentence
    supplies its own: a reference class already ending in a full stop otherwise renders "..2024.."
    """
    s = " ".join(("" if value is None else str(value)).split())
    return s.rstrip(" .;,:")


def _forbidden_value(text: str) -> str | None:
    """The first percentage or probability word in a free-text field, or None."""
    match = FORBIDDEN_VALUE_PATTERN.search(text or "")
    return match.group(0).strip() if match else None


def _owner_words(text: str) -> list[str]:
    """The letter runs of an owner string, dotted initialisms and possessives folded in."""
    text = DOTTED_INITIALISM.sub(lambda m: m.group(0).replace(".", ""), text)
    # "the CFO's office" is three role words, not two and a stray "s".
    return re.findall(r"[^\W\d_]+", re.sub(r"['’]s\b", " ", text.lower()))


def _names_nobody(words: list[str]) -> bool:
    """True if this run of words is a role rather than the person holding it.

    Two ways to be a role. Every word is one of the known non-name words — "Head of Finance",
    "Interim CFO" — or it ends in a role noun with a department in front of it that no list
    would ever contain: "Store Manager", "Safety Officer", "Head of School". The second is
    held back from swallowing names by counting the unfamiliar words: one of them is a
    department, two of them is "Sarah Lin", so "Sarah Lin MD" still names somebody.
    """
    if not words:
        return False
    if all(w in NON_PERSON_WORDS for w in words):
        return True
    if len([w for w in words if w not in KNOWN_NON_NAME_WORDS]) > 1:
        return False
    if words[-1] in ROLE_NOUNS:
        return True
    return any(w in OF_ROLES and nxt in ("of", "for") for w, nxt in zip(words, words[1:]))


def _owner_problem(owner: str) -> str | None:
    """Why this owner is not one named individual, or None if it is.

    Three ways to name nobody: a placeholder, a group, and a job title. The first two are
    exact-match and pattern work. The third is the one that reads like a person, so it is
    decided on the words — a run built only from role nouns, C-suite initialisms, department
    names and the words that join them names a role, and so does a role noun with anything at
    all in front of it. A person written with their title carries a separator, so each side
    of one is judged alone and either side naming somebody clears the owner: "Priya Raman,
    CFO" passes where "CFO" does not, because rejecting a real person is the worse failure.
    """
    text = owner.strip()
    if len(text) < 2 or text.lower() in NON_OWNERS or NON_OWNER_PATTERN.search(text):
        return GROUP_NOT_PERSON
    words = _owner_words(text)
    if all(w in NON_PERSON_WORDS for w in words):
        return TITLE_NOT_PERSON if any(w in TITLE_WORDS for w in words) else GROUP_NOT_PERSON
    sides = [ws for ws in (_owner_words(part) for part in TITLE_SEPARATORS.split(text)) if ws]
    if sides and all(_names_nobody(ws) for ws in sides):
        return TITLE_NOT_PERSON
    return None


def _home_problem(text: str) -> str | None:
    """Why the actions have no home outside this document, or None if they have one.

    Requirement, not a nicety: no home outside the document is the second of the four
    documented causes of dead follow-up items, so an unset field, a field holding nothing
    but "TBD", and an unfilled template line all block rather than warn.
    """
    stripped = text.strip()
    if not stripped or re.sub(r"[\W_]+", "", stripped).lower() in NO_HOME_ANSWERS:
        return (
            "'where_actions_live' names no home — every action in this document lives only "
            "in this document, which is where follow-up items go to die. Supply one "
            "sentence: the tracker, calendar or agenda each action is copied into, the one "
            "person who copies it there, and by when."
        )
    blank = HOME_PLACEHOLDER_PATTERN.search(text)
    if blank:
        return (
            f"'where_actions_live' still carries the template blank '{blank.group(0)}'. "
            "Replace the brackets with the tracker, calendar or agenda each action is "
            "copied into, the one person who copies it there, and by when."
        )
    return None


def _mover_phrase(text: str) -> tuple[list[str], list[str]]:
    """The words after "by" that could be one mover, as (as written, lowered).

    A free sentence runs on past the mover - "by the Ops Manager before Friday" - so the run
    is cut at the second word the role vocabulary does not recognise: one unfamiliar word is
    the department in a title ("Release Manager"), two in a row are a person ("Sarah Lin").
    What survives is trimmed back to the last role or group noun, so the words the sentence
    carries on with are not read as part of the title.
    """
    tokens = re.findall(r"[^\W\d_][\w'’-]*", text)
    low = [re.sub(r"['’]s$", "", t.lower()) for t in tokens]
    kept, unfamiliar = 0, 0
    for word in low:
        if word not in MOVER_FILLER:
            unfamiliar += 1
            if unfamiliar > 1:
                break
        kept += 1
    heads = [i for i, w in enumerate(low[:kept]) if w in MOVER_HEADS]
    if heads:
        kept = heads[-1] + 1
    return tokens[:kept], low[:kept]


def _mover_is_person(tokens: list[str], low: list[str]) -> bool:
    """True if this "by" phrase names somebody, so the check has to stay quiet.

    The test is the first word the role vocabulary does not recognise. Capitalised, and not a
    weekday or a month, it is a name - "Lead Engineer Sarah Lin", "Dr Rajesh Patel". Two
    things override it: a role noun immediately after makes it the department in a title
    ("the Release Manager", "the Steering Committee"), and "Head of"/"Director for" in front
    makes it the function a title is over ("the Head of School").
    """
    for i, word in enumerate(low):
        if word in MOVER_FILLER:
            continue
        if i + 1 < len(low) and low[i + 1] in MOVER_HEADS:
            return False
        if i > 1 and low[i - 1] in ("of", "for") and low[i - 2] in OF_ROLES:
            return False
        return tokens[i][:1].isupper() and word not in DATE_WORDS
    return False


def _home_mover_problem(text: str) -> str | None:
    """Why the person who moves the actions is not a person, or None.

    "Who moves it" is under the same rule as an action owner: "the HR Systems Lead" names the
    chair, not whoever is sitting in it, and the work moves to nobody the week they change.
    So the phrase after "by" is judged by _names_nobody(), the same function the owner check
    uses, once the sentence around it has been trimmed away.

    Two things differ from the owner check, both because this field is a free sentence rather
    than a name field. It warns rather than blocks - a false positive that stopped the render
    would cost the user more than the miss. And it goes quiet for the whole sentence the
    moment any "by" phrase names somebody, so "by Lead Engineer Sarah Lin", "by Priya Raman,
    CFO" and "by the CFO, Priya Raman" all pass, while "by Friday" is read as the deadline it
    is rather than as a name.
    """
    problem = None
    for match in HOME_MOVER_PATTERN.finditer(text):
        whole = re.findall(r"[^\W\d_][\w'’-]*", match.group(1))
        whole_low = [re.sub(r"['’]s$", "", w.lower()) for w in whole]
        if _mover_is_person(whole, whole_low):
            return None
        tokens, low = _mover_phrase(match.group(1))
        if not low:
            continue
        # One noun phrase or nothing. A determiner after the first word, a date word or a
        # sequence word means "by" introduced when rather than who - "by the end of the
        # leadership offsite", "by the Monday board meeting" - and the sentence usually
        # names its mover somewhere else.
        if (any(w in DETERMINERS for w in low[1:])
                or any(w in DATE_WORDS or w in SEQUENCE_WORDS for w in low)):
            continue
        # "by the CFO, Priya Raman" is the same person as "by Priya Raman, CFO". Only a
        # capitalised phrase that names somebody counts, so a sentence carrying on past the
        # title - "by the Ops Manager, and then filed" - is still a finding.
        appositive = match.group(2)
        if appositive:
            atokens, alow = _mover_phrase(appositive)
            if (atokens and atokens[0][:1].isupper() and not _names_nobody(alow)
                    and not any(w in GROUP_HEADS for w in alow)):
                return None
        phrase = " ".join(tokens)
        recover = (
            " Name the individual who copies them across: \"...copied into the Payroll "
            "Transition board by Priya Raman by 2026-09-04\". This one warns rather than "
            "blocks, because the field is a sentence and the check can be wrong — ignore it "
            "if the sentence already names a person."
        )
        if _names_nobody(low):
            problem = problem or (
                f"the actions are moved by '{phrase}', which is a job title rather than a "
                "person: the title outlives whoever holds it today." + recover
            )
        elif any(w in GROUP_HEADS for w in low) or NON_OWNER_PATTERN.search(phrase):
            problem = problem or (
                f"the actions are moved by '{phrase}', which is a group rather than a "
                "person, and work owned by a group gets done by nobody." + recover
            )
    return problem


def _as_date(value, where: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        try:
            return datetime.strptime(value.strip(), "%Y-%m-%d").date()
        except ValueError:
            pass
    # A scaffold written by --init reaches here with its blanks still in, and "expected a
    # date" alone does not tell that user which of the two problems they have.
    blank = isinstance(value, str) and value.strip().startswith("[") and value.strip().endswith("]")
    raise PremortemError(
        f"{where}: expected a date as YYYY-MM-DD, got {value!r}"
        + (". That is still the scaffold's blank: replace it with the real date, "
           "e.g. 2026-11-20." if blank
           else ". Write it the way a calendar sorts - year, month, day: 20 November 2026 "
                "is 2026-11-20.")
    )


def _walk_keys(node, path="root"):
    if isinstance(node, dict):
        for key, val in node.items():
            here = f"{path}.{key}"
            if isinstance(key, str) and key.strip().lower() in FORBIDDEN_KEYS:
                yield here, key
            yield from _walk_keys(val, here)
    elif isinstance(node, list):
        for i, val in enumerate(node):
            yield from _walk_keys(val, f"{path}[{i}]")


def _req(mapping, key, where):
    if not isinstance(mapping, dict) or key not in mapping:
        raise PremortemError(f"{where}: missing required field '{key}'")
    val = mapping[key]
    if val is None or (isinstance(val, str) and not val.strip()):
        raise PremortemError(f"{where}: field '{key}' is empty")
    return val


def load(path: Path) -> dict:
    if path.is_dir():
        raise PremortemError(f"input is a directory, not a YAML file: {path}")
    if not path.is_file():
        raise PremortemError(f"input file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise PremortemError(
            f"{path.name}: not valid YAML: {exc}\nIndentation carries the meaning in this "
            "file: two spaces per level, spaces only, never a tab. If the line the error "
            "names looks right, the one above it is usually the problem. The reliable fix is "
            "to start again from a scaffold - --init FILE.yaml - and paste your text into it."
        ) from exc
    if not isinstance(data, dict):
        raise PremortemError(
            f"{path.name}: this is not a premortem - the file has to be a block of "
            "'field: value' lines starting with decision, commit_date, point_of_no_return, "
            f"failure_date, outside_view and causes, and this one reads as {type(data).__name__}. "
            "Run --init FILE.yaml for the shape.")
    return data


def validate(data: dict, today: date) -> tuple[dict, list[str], list[str]]:
    """Return (normalised document, findings, warnings).

    Findings non-empty means invalid and nothing is written. Warnings are facts about the
    world (a stale calendar, a missing tracker name) and never block.
    """
    findings: list[str] = []
    warnings: list[str] = []

    for path_str, key in _walk_keys(data):
        findings.append(
            f"FORBIDDEN_FIELD: '{key}' at {path_str}. This premortem ranks by consequence, "
            "not by likelihood or confidence. Remove the field."
        )

    for key in REQUIRED_TOP:
        if key not in data:
            findings.append(f"MISSING_FIELD: top level is missing '{key}'")
    if any(f.startswith("MISSING_FIELD") for f in findings):
        return {}, findings, warnings

    doc: dict = {"decision": str(_req(data, "decision", "root")).strip()}
    doc["commit_date"] = _as_date(data["commit_date"], "commit_date")
    ponr = _as_date(data["point_of_no_return"], "point_of_no_return")
    doc["point_of_no_return"] = ponr
    doc["failure_date"] = _as_date(data["failure_date"], "failure_date")

    if doc["failure_date"] <= doc["commit_date"]:
        findings.append("BAD_DATES: failure_date must be after commit_date")
    if ponr < doc["commit_date"]:
        findings.append(
            f"BAD_DATES: point_of_no_return {ponr} is before commit_date {doc['commit_date']}. "
            "The point of no return is the date after which unwinding costs more than "
            "proceeding; it cannot precede the commitment."
        )

    ov = data.get("outside_view")
    if not isinstance(ov, dict):
        findings.append("OUTSIDE_VIEW: must be a mapping with reference_class, base_rate, source")
        doc["outside_view"] = {}
    else:
        missing = [k for k in ("reference_class", "base_rate", "source") if not str(ov.get(k, "")).strip()]
        if missing:
            findings.append(
                "OUTSIDE_VIEW: missing " + ", ".join(missing)
                + ". If no reference class exists, set reference_class to 'none found' "
                  "and base_rate and source to 'not available'."
            )
        doc["outside_view"] = {k: str(ov.get(k, "")).strip() for k in ("reference_class", "base_rate", "source")}

    doc["obituary"] = str(data.get("obituary", "")).strip()
    doc["not_covered"] = str(data.get("not_covered", "")).strip()
    doc["where_actions_live"] = str(data.get("where_actions_live", "")).strip()
    home_problem = _home_problem(doc["where_actions_live"])
    if home_problem:
        findings.append(f"NO_HOME: {home_problem}")
    else:
        mover_problem = _home_mover_problem(doc["where_actions_live"])
        if mover_problem:
            warnings.append(f"UNOWNED_HOME: {mover_problem}")
    if not doc["not_covered"]:
        warnings.append(
            "NO_SCOPE_LIMITS: 'not_covered' is not set, so the document ships with a "
            "placeholder. It is the section that carries a cause held at role level and any "
            "unresolved objection. Name what this premortem did not look at."
        )

    causes_raw = data.get("causes")
    if not isinstance(causes_raw, list) or not causes_raw:
        findings.append("CAUSES: 'causes' must be a non-empty list")
        return doc, findings, warnings
    if len(causes_raw) < MIN_CAUSES:
        findings.append(
            f"TOO_FEW_CAUSES: {len(causes_raw)} given, at least {MIN_CAUSES} required. "
            "The measured benefit of the premortem is volume of distinct causes."
        )

    seen_ids: set[str] = set()
    causes = []
    for i, raw in enumerate(causes_raw):
        where = f"causes[{i}]"
        if not isinstance(raw, dict):
            findings.append(f"{where}: each cause must be a mapping")
            continue
        cid = str(raw.get("id", "") or f"C{i + 1}").strip()
        if cid in seen_ids:
            findings.append(f"{where}: duplicate cause id '{cid}'")
        seen_ids.add(cid)

        cause = {"id": cid, "cause": str(raw.get("cause", "")).strip()}
        if not cause["cause"]:
            findings.append(f"{cid}: 'cause' is empty")
        cause["consequence"] = str(raw.get("consequence_if_wrong", "")).strip()
        if not cause["consequence"]:
            findings.append(f"{cid}: 'consequence_if_wrong' is empty. It is the ranking key.")

        band = str(raw.get("severity", "")).strip().lower()
        if band not in BAND_RANK:
            findings.append(f"{cid}: severity must be one of {', '.join(BANDS)}, got {band or 'empty'}")
            band = "recoverable"
        cause["band"] = band

        rev = raw.get("reversible")
        if not isinstance(rev, bool):
            findings.append(f"{cid}: 'reversible' must be true or false")
            rev = True
        cause["reversible"] = rev

        # --- indicator -------------------------------------------------
        ind = raw.get("indicator")
        cause["no_warning"] = False
        if ind in (None, "none", "None"):
            findings.append(
                f"{cid}: no 'indicator'. Every cause needs an early-warning signal, or "
                "set indicator: {no_early_warning: true} with a reason."
            )
            cause["indicator"] = None
        elif isinstance(ind, dict) and ind.get("no_early_warning") is True:
            reason = str(ind.get("reason", "")).strip()
            if not reason:
                findings.append(f"{cid}: no_early_warning requires a 'reason'")
            # A fatal, irreversible cause you cannot see coming ends in one of four choices
            # the user makes. Without a field to hold it the choice is made in conversation,
            # recorded nowhere, and the document ships as a note — which is the one option
            # the requirement excludes.
            choice = re.sub(r"[\s-]+", "_", str(ind.get("choice", "")).strip().lower())
            accepted_by = str(ind.get("accepted_by", "")).strip()
            if choice and choice not in CHOICES:
                findings.append(
                    f"BAD_CHOICE: {cid} indicator.choice is '{choice}'. Use one of "
                    "design_out, insure, accept_in_writing, do_not_proceed."
                )
                choice = ""
            elif not choice and band == "fatal" and rev is False:
                findings.append(
                    f"NO_CHOICE: {cid} is fatal, irreversible and has no early warning, so it "
                    "cannot be left as a note: nothing in flight will catch it. Set "
                    "indicator.choice to one of design_out, insure (a clause, a reserve, a "
                    "second supplier), accept_in_writing (which also needs "
                    "indicator.accepted_by: one named person) or do_not_proceed."
                )
            if choice == "accept_in_writing":
                if not accepted_by:
                    who_problem = ("set indicator.accepted_by to the one person accepting it, "
                                   "named (\"Priya Raman, CFO\").")
                else:
                    who_problem = _owner_problem(accepted_by)
                    if who_problem:
                        who_problem += " Put that name in indicator.accepted_by."
                if who_problem:
                    findings.append(
                        f"BAD_CHOICE: {cid} accepts a fatal cause in writing, but "
                        f"'accepted_by' does not name one person: {who_problem}"
                    )
            cause["no_warning"] = True
            cause["indicator"] = {"reason": reason, "choice": choice, "accepted_by": accepted_by}
        elif isinstance(ind, dict):
            signal = str(ind.get("signal", "")).strip()
            where_look = str(ind.get("where_to_look", "")).strip()
            if not signal:
                findings.append(f"{cid}: indicator.signal is empty")
            if not where_look:
                findings.append(f"{cid}: indicator.where_to_look is empty. Name a system, report or person.")
            obs = ind.get("observable_by")
            obs_date = None
            if obs is None:
                findings.append(f"{cid}: indicator.observable_by is missing")
            else:
                obs_date = _as_date(obs, f"{cid}.indicator.observable_by")
                if obs_date >= ponr:
                    findings.append(
                        f"NO_LEAD_TIME: {cid} indicator is observable by {obs_date}, on or after "
                        f"the point of no return {ponr}. Find an earlier signal or record the "
                        "cause as having no early warning."
                    )
            cause["indicator"] = {
                "signal": signal, "where_to_look": where_look, "observable_by": obs_date,
                "checked_by": str(ind.get("checked_by", "")).strip(),
            }
        else:
            findings.append(f"{cid}: 'indicator' must be a mapping")
            cause["indicator"] = None

        # --- action ----------------------------------------------------
        act = raw.get("action")
        if not isinstance(act, dict):
            findings.append(f"{cid}: 'action' must be a mapping with what, owner, due")
            cause["action"] = None
        else:
            what = str(act.get("what", "")).strip()
            owner = str(act.get("owner", "")).strip()
            if not what:
                findings.append(f"{cid}: action.what is empty")
            else:
                first = re.split(r"[^A-Za-z]+", what.lower(), maxsplit=1)[0]
                if first in PROCESS_VERBS:
                    findings.append(
                        f"PROCESS_VERB: {cid} action starts with '{first}'. That describes "
                        "activity, not an outcome, and cannot be marked done. Use a verb whose "
                        "completion is checkable (add, cancel, renegotiate, get in writing, cap)."
                    )
            problem = _owner_problem(owner)
            if problem:
                findings.append(
                    f"UNOWNED: {cid} action owner is '{owner or 'empty'}'. {problem}"
                )
            due = act.get("due")
            due_date = None
            if due is None:
                findings.append(f"{cid}: action.due is missing")
            else:
                due_date = _as_date(due, f"{cid}.action.due")
                if due_date < today:
                    warnings.append(
                        f"PAST_DUE: {cid} action due {due_date} is before today {today}. "
                        "Re-date it or mark it done."
                    )
                if due_date >= ponr:
                    findings.append(
                        f"ACTION_TOO_LATE: {cid} action is due {due_date}, on or after the "
                        f"point of no return {ponr}. The requirement is a date that falls "
                        "before the point of no return; an action that lands on the day the "
                        "door locks is not a mitigation. Re-date it or move the cause to 'no "
                        "early warning'."
                    )
            cause["action"] = {"what": what, "owner": owner, "due": due_date}

        # The rule is about cells, not just keys. A percentage or a stated likelihood in a
        # free-text field lands in a table directly under the rendered line that says no
        # probabilities appear in this document.
        ind_fields = cause.get("indicator") or {}
        act_fields = cause.get("action") or {}
        for label, text in (
            ("cause", cause["cause"]),
            ("consequence_if_wrong", cause["consequence"]),
            ("indicator.signal", ind_fields.get("signal", "")),
            ("indicator.where_to_look", ind_fields.get("where_to_look", "")),
            ("indicator.reason", ind_fields.get("reason", "")),
            ("action.what", act_fields.get("what", "")),
        ):
            hit = _forbidden_value(text)
            if hit:
                findings.append(
                    f"FORBIDDEN_VALUE: {cid} {label} contains '{hit}'. This premortem ranks "
                    "by consequence, and the document it renders states that no "
                    "probabilities appear in it. Delete the number and say what it costs if "
                    "this is the one. Base rates belong in outside_view."
                )

        causes.append(cause)

    doc["causes"] = causes

    # The Monday section is rendered from the actions, not written by hand: it is the actions
    # falling inside the next ten days. Nothing in that window and the finished document ends
    # on "nothing is due", which is a true sentence and a wasted section - and the writer only
    # discovers it after a clean run. Say it while the dates can still be changed.
    monday_cut = today + timedelta(days=MONDAY_WINDOW_DAYS)
    due_dates = [c["action"]["due"] for c in causes if (c.get("action") or {}).get("due")]
    if due_dates and not any(today <= d <= monday_cut for d in due_dates):
        warnings.append(
            f"NO_MONDAY: no action is due between today ({today}) and {monday_cut}, so the "
            "Monday section will report that nothing is. Monday is what one person does at "
            "the start of the next working week: pull at least one action back to a date on "
            f"or before {monday_cut}, or leave the dates alone and let the document say that "
            "nothing changes this month."
        )

    # A dated, past-tense sentence naming a real colleague is an HR incident wearing a
    # planning exercise. The obituary is invented; the action owners are real people.
    if doc["obituary"]:
        lowered = doc["obituary"].lower()
        # Word-boundary tokens, not lowered.split(): "Dana," and "Priya's" are how a first
        # name actually appears in a sentence, and split() keeps the punctuation attached,
        # so both slipped past. Bare-token matching costs false positives on names that are
        # also ordinary words, which is what COMMON_WORD_NAMES is for.
        words = set(re.findall(r"[a-z]+", lowered))
        named = set()
        for c in causes:
            owner = (c.get("action") or {}).get("owner", "").strip()
            if not owner or _owner_problem(owner):
                continue
            first = owner.lower().split()[0]
            if owner.lower() in lowered or (first not in COMMON_WORD_NAMES and first in words):
                named.add(owner)
        if named:
            warnings.append(
                "NAMED_IN_OBITUARY: the obituary appears to name " + ", ".join(sorted(named))
                + ". Use roles and functions only - 'the controller', 'the implementation "
                  "lead'. The obituary is a constructed scenario; naming a real colleague in "
                  "it puts an invented failure against that person in a discoverable record."
            )

    return doc, findings, warnings


def rank(causes: list[dict]) -> list[dict]:
    """Consequence band first, irreversible before reversible, then earliest signal."""
    far = date(9999, 12, 31)

    def key(c):
        obs = (c.get("indicator") or {}).get("observable_by") or far
        return (BAND_RANK.get(c["band"], 9), 0 if not c["reversible"] else 1, obs, c["id"])

    return sorted(causes, key=key)


def render(doc: dict, today: date) -> tuple[str, str]:
    ponr = doc["point_of_no_return"]
    ranked = rank(doc["causes"])
    ov = doc["outside_view"]

    L = [
        f"# Premortem: {_cell(doc['decision'])}",
        "",
        f"Written {today} · Commit date {doc['commit_date']} · Point of no return {ponr} "
        f"· Failure dated {doc['failure_date']}",
        "",
        RECORD_NOTICE,
        "",
        "Ranked by cost of being wrong, not by likelihood. No probabilities appear in this "
        "document by design.",
        "",
        "## The outside view",
        "",
        f"Reference class: {_line(ov.get('reference_class')) or 'none found'}. "
        f"Base rate: {_line(ov.get('base_rate')) or 'not available'} "
        f"({_line(ov.get('source')) or 'not available'}).",
        "",
        "## What happened",
        "",
        _prose(doc["obituary"]) or "_Obituary not supplied. The causes below are weaker for it._",
        "",
        "## Causes, ranked by cost of being wrong",
        "",
        "| # | Cause | Band | Reversible | Consequence if this is the one |",
        "|---|---|---|---|---|",
    ]
    for c in ranked:
        L.append(
            f"| {_cell(c['id'])} | {_cell(c['cause'])} | {_cell(c['band'])} | "
            f"{'no' if not c['reversible'] else 'yes'} | {_cell(c['consequence'])} |"
        )

    L += ["", "## Early warning", "",
          "| # | Signal you would see first | Where you would see it | Observable by "
          "| Lead time vs point of no return |",
          "|---|---|---|---|---|"]
    no_warn = []
    for c in ranked:
        ind = c.get("indicator")
        if c["no_warning"] or not ind or not ind.get("observable_by"):
            no_warn.append(c)
            continue
        lead = (ponr - ind["observable_by"]).days
        L.append(
            f"| {_cell(c['id'])} | {_cell(ind['signal'])} | {_cell(ind['where_to_look'])} | "
            f"{ind['observable_by']} | {lead} days before the point of no return |"
        )

    L += ["", "## Actions", "", "| # | Action | Owner | Due |", "|---|---|---|---|"]
    for c in ranked:
        a = c.get("action") or {}
        L.append(
            f"| {_cell(c['id'])} | {_cell(a.get('what', ''))} | {_cell(a.get('owner', ''))} "
            f"| {a.get('due', '')} |"
        )

    L += ["", "## Causes with no early warning", ""]
    if no_warn:
        for c in no_warn:
            ind = c.get("indicator") or {}
            reason = ind.get("reason", "no indicator recorded")
            row = (f"- **{_cell(c['id'])}** ({_cell(c['band'])}): {_cell(c['cause'])} "
                   f"— {_cell(reason)}")
            # The choice the user made, recorded where the cause is, so the document says
            # which of the four was taken and who accepted it rather than leaving it in the
            # room it was decided in.
            chosen = CHOICES.get(ind.get("choice", ""))
            if chosen:
                row += " **" + _cell(chosen.format(who=_cell(ind.get("accepted_by", "")))) + "**"
            L.append(row)
        L.append("")
        L.append("These cannot be caught in flight. Each has to be designed out, insured "
                 "against, or accepted in writing by a named person before the point of no "
                 "return — or the decision does not proceed. \"Note it and move on\" is not "
                 "one of the four.")
    else:
        L.append("None. Every cause has a signal with lead time.")

    # --- Monday: what one person does at the start of the next working week ------
    monday_cut = today + timedelta(days=MONDAY_WINDOW_DAYS)
    dated = [c for c in ranked if (c.get("action") or {}).get("due")]
    overdue = [c for c in dated if c["action"]["due"] < today]
    ahead = [c for c in dated if c["action"]["due"] >= today]
    soon = [c for c in ahead if c["action"]["due"] <= monday_cut][:MONDAY_MAX_ITEMS]
    L += ["", "## Monday", ""]
    if soon:
        for n, c in enumerate(soon, start=1):
            a = c["action"]
            L.append(f"{n}. {_cell(a['owner'])} — {_cell(a['what'])} — by {a['due']} "
                     f"({_cell(c['id'])})")
    elif ahead:
        earliest = min(c["action"]["due"] for c in ahead)
        L.append(
            f"Nothing is due in the next ten days. The earliest item is {earliest}. That is "
            "itself a finding: no action has been dated soon enough to change anything this "
            "month.")
    elif dated:
        L.append("Every dated action is already overdue. That is itself a finding: this "
                 "document has outlived its own dates.")
    else:
        L.append("No action carries a date. That is the finding.")
    if overdue:
        L.append("")
        L.append("**Overdue, not Monday work:** " + ", ".join(
            f"{_cell(c['id'])} ({_cell(c['action']['owner'])}, was due {c['action']['due']})"
            for c in overdue) + ". Re-date each one or mark it done before this document is "
            "circulated again.")

    L += ["", "## Where these live and who checks", ""]
    if doc.get("where_actions_live"):
        L.append(_cell(doc["where_actions_live"]))
    else:
        # NO_HOME blocks before this, so the blanks below only ever reach a caller that
        # rendered an unvalidated document. Kept so that caller gets the template, not a gap.
        L.append("Each action above is copied into [named tracker / calendar / weekly agenda] "
                 "by [name], by [date].")
    L.append(f"Review cadence: 15 minutes, fortnightly, until {ponr}. Standing question: has "
             "any indicator fired? Anything still open the week before the point of no return "
             "escalates.")

    # Always emitted, placeholder and all: the rendered sections have to match the output
    # template in SKILL.md, and this is where a role-level cause and an unresolved objection
    # are disclosed.
    L += ["", "## What this premortem did not cover", "",
          _prose(doc["not_covered"]) or "_Not stated. A premortem that does not name its own "
          "scope limits invites them to be assumed away._"]

    L += ["", "---", "",
          "Not legal, tax, investment or compliance advice. This document ranks what would kill "
          "the decision and what you would see first. The go or no-go call is made elsewhere."]

    # Full dated calendar: every action, plus every indicator check, sorted by date.
    rows = []
    borrowed_owner = False
    for c in ranked:
        a = c.get("action") or {}
        if a.get("due") and a.get("owner"):
            rows.append((a["due"], a["owner"], c["id"], f"DO: {a['what']}"))
        ind = c.get("indicator") or {}
        if ind.get("observable_by"):
            checker = ind.get("checked_by") or a.get("owner") or "unassigned"
            # Only say a check owner was inferred when one actually was. Otherwise the
            # calendar hands the reader homework that does not exist.
            borrowed_owner = borrowed_owner or not ind.get("checked_by")
            rows.append((ind["observable_by"], checker, c["id"],
                         f"CHECK {ind['where_to_look']} — looking for: {ind['signal']}"))
    rows.sort(key=lambda r: (r[0], r[2], r[3]))

    # The Monday claim has to match what premortem.md actually rendered: on a document with
    # nothing due inside the window, the Monday section is a finding, not a list.
    if soon:
        which = "the one action" if len(soon) == 1 else f"the first {len(soon)} actions"
        monday_note = (f"the Monday list in premortem.md is {which} due on or before "
                       f"{monday_cut}.")
    else:
        monday_note = ("premortem.md has no Monday list — nothing is due on or before "
                       f"{monday_cut}, which the document reports as a finding.")
    checker_note = (
        " A CHECK row is owned by that indicator's checked_by where one is named, and "
        "otherwise falls to the cause's action owner: confirm those with them before "
        "circulating." if borrowed_owner else ""
    )

    M = [f"# Dated checks and actions: {_cell(doc['decision'])}", "",
         f"Generated {today}. Point of no return {ponr}. "
         f"{len(rows)} dated items across {len({r[1] for r in rows})} owners. "
         f"This is the full calendar, not the Monday list; {monday_note}{checker_note}", "",
         "| Date | Owner | # | What |", "|---|---|---|---|"]
    for d, owner, cid, what in rows:
        M.append(f"| {d} | {_cell(owner)} | {_cell(cid)} | {_cell(what)} |")
    M += ["", "Anything still open the week before the point of no return is an escalation, "
              "not a task."]

    return "\n".join(L) + "\n", "\n".join(M) + "\n"


# --------------------------------------------------------------------------- scaffold

# Hand-writing 150 lines of YAML with no starting point is the most tedious part of the
# skill and the likeliest place a non-technical user gives up. Every blank is bracketed and
# quoted: an unedited scaffold fails loudly rather than rendering a document of placeholders.
SCAFFOLD = '''# Premortem input. Replace every [bracketed] value, then run:
#   python3 scripts/premortem_check.py THIS_FILE.yaml --lint
# and when it passes:
#   python3 scripts/premortem_check.py THIS_FILE.yaml --out ./premortem-out
# Five causes is the floor. assets/example-premortem.yaml is the same schema, filled in.

decision: "[the decision in one sentence, as it would be minuted]"

commit_date: "[YYYY-MM-DD]"          # the day it becomes hard to undo
point_of_no_return: "[YYYY-MM-DD]"   # after this, unwinding costs more than proceeding
failure_date: "[YYYY-MM-DD]"         # where you stand when you write the obituary

outside_view:
  # The last five things of this shape your own organisation ran beats any published figure.
  # If there is no class, say so here rather than borrowing a generic rate.
  reference_class: "[comparable past attempts, or: none found]"
  base_rate: "[the figure, or: not available]"
  source: "[who published it and when, or: not available]"

# Past tense, dated, six to ten sentences. Roles only - never a real colleague by name.
obituary: >
  [It failed. Name the quarter it turned, what was visible then, and what it cost.]

# Where each action is copied to, who moves it there, and by when. One named person.
where_actions_live: "Each action below is copied into [the named tracker, calendar or agenda] by [name] within two working days of this document being circulated."

# Named, not "other risks may exist".
not_covered: "[what this premortem did not look at, and why]"

causes:
  - id: C1
    cause: "[one sentence: the thing that turned out to be true]"
    consequence_if_wrong: "[what it costs if this is the one - this is the ranking key]"
    severity: "[fatal, major or recoverable]"
    reversible: "[true or false]"    # unquote it: true or false, no brackets
    indicator:
      signal: "[the first countable thing you would see]"
      where_to_look: "[the system, report or person]"
      observable_by: "[YYYY-MM-DD]"  # must fall before point_of_no_return
      checked_by: "[optional: who looks on that date; defaults to the action owner]"
    action:
      what: "[a verb with a checkable completion: add, cancel, renegotiate, get in writing]"
      owner: "[one named person - a job title names nobody]"
      due: "[YYYY-MM-DD]"            # before point_of_no_return; date one inside ten days

  - id: C2
    # The shape for a cause you cannot see coming. On a fatal, irreversible one, 'choice' is
    # required: design_out, insure, accept_in_writing (with accepted_by) or do_not_proceed.
    cause: "[one sentence]"
    consequence_if_wrong: "[what it costs if this is the one]"
    severity: "[fatal, major or recoverable]"
    reversible: "[true or false]"
    indicator:
      no_early_warning: true
      reason: "[why nothing would be visible in time]"
      choice: "[design_out, insure, accept_in_writing or do_not_proceed]"
      accepted_by: "[only for accept_in_writing: the named person accepting it]"
    action:
      what: "[what is done about it anyway]"
      owner: "[one named person]"
      due: "[YYYY-MM-DD]"

  - id: C3
    cause: "[one sentence]"
    consequence_if_wrong: "[what it costs if this is the one]"
    severity: "[fatal, major or recoverable]"
    reversible: "[true or false]"
    indicator:
      signal: "[the first countable thing you would see]"
      where_to_look: "[the system, report or person]"
      observable_by: "[YYYY-MM-DD]"
    action:
      what: "[checkable verb + object]"
      owner: "[one named person]"
      due: "[YYYY-MM-DD]"

  - id: C4
    cause: "[one sentence]"
    consequence_if_wrong: "[what it costs if this is the one]"
    severity: "[fatal, major or recoverable]"
    reversible: "[true or false]"
    indicator:
      signal: "[the first countable thing you would see]"
      where_to_look: "[the system, report or person]"
      observable_by: "[YYYY-MM-DD]"
    action:
      what: "[checkable verb + object]"
      owner: "[one named person]"
      due: "[YYYY-MM-DD]"

  - id: C5
    cause: "[one sentence]"
    consequence_if_wrong: "[what it costs if this is the one]"
    severity: "[fatal, major or recoverable]"
    reversible: "[true or false]"
    indicator:
      signal: "[the first countable thing you would see]"
      where_to_look: "[the system, report or person]"
      observable_by: "[YYYY-MM-DD]"
    action:
      what: "[checkable verb + object]"
      owner: "[one named person]"
      due: "[YYYY-MM-DD]"
'''


def init(path: Path, quiet: bool = False) -> int:
    """Write the fill-in-the-blanks YAML, refusing to overwrite or to litter the skill."""
    if path.exists():
        if not quiet:
            sys.stderr.write(
                f"premortem_check --init: {path} already exists and was not touched. Pass a "
                "different path (--init /tmp/premortem-2.yaml) or delete that file first.\n")
        return 2
    if SKILL_ROOT in path.resolve().parents:
        if not quiet:
            sys.stderr.write(
                f"premortem_check --init: {path} is inside the skill directory. Write your "
                "own premortem somewhere else - --init /tmp/premortem.yaml, or a path in the "
                "folder you are working in.\n")
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SCAFFOLD, encoding="utf-8")
    if not quiet:
        sys.stdout.write(
            f"Wrote {path}. Fill in every [bracketed] value - five causes is the floor - then "
            f"check it with: python3 {Path(__file__).parent.name}/{Path(__file__).name} "
            f"{path} --lint\n")
    return 0


def run(in_path: Path, out_dir: Path | None, today: date, lint: bool,
        quiet: bool = False) -> int:
    doc = load(in_path)
    norm, findings, warnings = validate(doc, today)
    if warnings and not quiet:
        for w in warnings:
            sys.stderr.write(f"  ! {w}\n")
    if findings:
        # quiet also silences the findings: --verify puts deliberately broken input through
        # run() to prove it exits non-zero, and their diagnostics would read as failures.
        if not quiet:
            sys.stderr.write(
                f"premortem_check: {len(findings)} problem(s) in {in_path.name}; nothing "
                "written.\n"
            )
            for f in findings:
                sys.stderr.write(f"  - {f}\n")
        return 1
    if lint:
        sys.stdout.write(f"OK: {in_path.name} passes all checks ({len(norm['causes'])} causes).\n")
        return 0
    body, monday = render(norm, today)
    out_dir = out_dir or Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "premortem.md").write_text(body, encoding="utf-8")
    (out_dir / "check-calendar.md").write_text(monday, encoding="utf-8")
    if not quiet:
        sys.stdout.write(
            f"Wrote {out_dir / 'premortem.md'} and {out_dir / 'check-calendar.md'} "
            f"({len(norm['causes'])} causes).\n"
        )
    return 0


# --------------------------------------------------------------------------- verify

VERIFY_TODAY = date(2026, 8, 7)
# Pinned to the bundled good fixture. This is the one expectation --verify cannot derive:
# if you edit assets/example-premortem.yaml, update it to the order the causes now rank in.
EXPECTED_ORDER = ["C4", "C1", "C6", "C2", "C5", "C3"]
EXPECTED_BAD_CODES = sorted([
    "ACTION_TOO_LATE", "FORBIDDEN_FIELD", "NO_HOME", "NO_LEAD_TIME", "PROCESS_VERB",
    "UNOWNED", "TOO_FEW_CAUSES",
])


def _template_headings() -> list[str]:
    """The '## ' headings of the output template inside SKILL.md, in order.

    verify() asserts the rendered document against this, not against a copy kept in the
    script. If the prose template and the renderer drift apart, --verify fails.
    """
    text = SKILL_MD.read_text(encoding="utf-8")
    blocks = re.findall(r"```markdown\n(.*?)```", text, flags=re.S)
    # Chosen by content, not by position: blocks[0] silently retargets this assertion at the
    # wrong block the moment anyone adds a markdown example above the output specification.
    template = next((b for b in blocks if "## Causes, ranked" in b), None)
    if template is None:
        raise PremortemError(
            "SKILL.md contains no ```markdown output template with a '## Causes, ranked' "
            "section to verify against")
    return [ln.strip() for ln in template.splitlines() if ln.startswith("## ")]


def _pipes(line: str) -> int:
    """Count cell separators, ignoring escaped pipes inside a cell."""
    return len(re.findall(r"(?<!\\)\|", line))


def _fail(msg: str) -> int:
    sys.stderr.write(f"premortem_check --verify FAILED: {msg}\n")
    return 1


def verify() -> int:
    checks = 0
    for fixture in (EXAMPLE_GOOD, EXAMPLE_BAD, SKILL_MD):
        if not fixture.is_file():
            sys.stderr.write(f"premortem_check --verify: missing file {fixture}\n")
            return 2

    good, findings, _ = validate(load(EXAMPLE_GOOD), VERIFY_TODAY)
    if findings:
        sys.stderr.write("premortem_check --verify FAILED: the good fixture did not validate:\n")
        for f in findings:
            sys.stderr.write(f"  - {f}\n")
        return 1
    checks += 1

    order = [c["id"] for c in rank(good["causes"])]
    if order != EXPECTED_ORDER:
        return _fail(
            f"ranking is {order}, expected {EXPECTED_ORDER}. Consequence band, then "
            "irreversible first, then earliest signal. If you edited "
            "assets/example-premortem.yaml, update EXPECTED_ORDER in this script to match.")
    checks += 1

    with tempfile.TemporaryDirectory() as tmp:
        rc = run(EXAMPLE_GOOD, Path(tmp), VERIFY_TODAY, lint=False, quiet=True)
        if rc != 0:
            return _fail("good fixture did not render")
        body = (Path(tmp) / "premortem.md").read_text(encoding="utf-8")
        calendar = (Path(tmp) / "check-calendar.md").read_text(encoding="utf-8")

    # 1. Rendered sections must be exactly the SKILL.md template's sections, in order.
    want = _template_headings()
    got = [ln.strip() for ln in body.splitlines() if ln.startswith("## ")]
    if got != want:
        return _fail(
            "the rendered document's sections do not match the output template in SKILL.md.\n"
            f"  SKILL.md template: {want}\n"
            f"  script emitted:    {got}\n"
            "  The prose and the renderer have drifted. Fix whichever is wrong.")
    checks += 1

    # 2. The record notice is present.
    if "constructed scenario" not in body or "produced in litigation" not in body:
        return _fail("the rendered document is missing the constructed-scenario / written-record "
                     "notice under the header")
    checks += 1

    ranked_block = body.split("## Causes, ranked")[1].split("## Early warning")[0]
    if "| C4 |" not in ranked_block:
        return _fail("C4 is not in the ranked cause table")
    checks += 1

    no_warn_block = body.split("## Causes with no early warning")[1].split("## Monday")[0]
    if "C3" not in no_warn_block:
        return _fail("C3 should appear under 'no early warning'")
    checks += 1

    # 3. Monday: present, at most three numbered lines, each an action from the table.
    monday_block = body.split("## Monday")[1].split("## Where these live")[0]
    numbered = [ln for ln in monday_block.splitlines() if re.match(r"^\d+\. ", ln)]
    if len(numbered) > MONDAY_MAX_ITEMS:
        return _fail(f"Monday section has {len(numbered)} items, maximum is {MONDAY_MAX_ITEMS}")
    if not numbered and "itself a finding" not in monday_block:
        return _fail("Monday section is empty and does not state the no-near-term-action finding")
    if numbered and not all(" — by " in ln for ln in numbered):
        return _fail("a Monday item has no owner-action-date shape")
    checks += 1

    # 4. Where these live: names a home and a cadence.
    home_block = body.split("## Where these live and who checks")[1]
    if "Review cadence" not in home_block or "fortnightly" not in home_block:
        return _fail("'Where these live and who checks' is missing the review cadence")
    checks += 1

    # 5. No probability leaked into any table.
    table_lines = [ln for ln in body.split("## Causes, ranked")[1].splitlines()
                   if ln.startswith("| ")]
    if any("%" in ln for ln in table_lines):
        return _fail(
            "a percentage reached the cause, warning or action tables. Base rates belong in "
            "the outside view; causes carry no probabilities.")
    checks += 1

    # 6. Every table row has the same column count as its header.
    for block in body.split("\n## "):
        lines = [ln for ln in block.splitlines() if ln.startswith("| ")]
        if len(lines) < 2:
            continue
        width = _pipes(lines[0])
        bad = [ln for ln in lines if _pipes(ln) != width]
        if bad:
            return _fail(
                f"a table row has {_pipes(bad[0])} cell separators where the header has "
                f"{width}: {bad[0][:70]!r}. A raw '|' or newline in a field broke the table.")
    checks += 1

    # 7. Calendar file: one row per dated action and one per dated indicator check, in date
    #    order. Derived from the fixture rather than pinned to it, so editing the fixture
    #    does not fail --verify with what reads as a script bug.
    expected_dates = []
    for c in good["causes"]:
        a = c.get("action") or {}
        if a.get("due") and a.get("owner"):
            expected_dates.append(a["due"])
        ind = c.get("indicator") or {}
        if ind.get("observable_by"):
            expected_dates.append(ind["observable_by"])
    rows = [ln for ln in calendar.splitlines() if ln.startswith("| 20")]
    if len(rows) != len(expected_dates):
        return _fail(f"check calendar has {len(rows)} dated rows, expected "
                     f"{len(expected_dates)}: one per dated action and one per dated "
                     "indicator check in the fixture")
    if not rows[0].startswith(f"| {min(expected_dates)} |"):
        return _fail(f"first calendar row is {rows[0][:24]!r}, expected the earliest dated "
                     f"item {min(expected_dates)}")
    dates = [ln.split("|")[1].strip() for ln in rows]
    if dates != sorted(dates):
        return _fail("check calendar is not sorted by date")
    checks += 3

    # 8. Markdown-injection guard: a pipe and a newline in a table field must not break a
    #    table, and a heading in the obituary or the scope-limits note - the two fields
    #    rendered as prose rather than through _cell() - must not add a section.
    dirty = load(EXAMPLE_GOOD)
    dirty["causes"][0]["cause"] = "Fee | rate | breaks the table"
    dirty["causes"][1]["cause"] = "line one\nline two"
    dirty["obituary"] = "It failed.\n\n## Recommendation\n\nOn balance the plan is sound."
    dirty["not_covered"] = "## Appendix\n\nAnd a setext heading\n---"
    dnorm, dfindings, _ = validate(dirty, VERIFY_TODAY)
    if dfindings:
        return _fail("the injection fixture unexpectedly failed validation")
    dbody, _ = render(dnorm, VERIFY_TODAY)
    inj_rows = [ln for ln in dbody.split("## Causes, ranked")[1]
                .split("## Early warning")[0].splitlines() if ln.startswith("| ")]
    if any(_pipes(ln) != _pipes(inj_rows[0]) for ln in inj_rows):
        return _fail("a pipe or newline in a cause field still breaks the causes table")
    if [ln.strip() for ln in dbody.splitlines() if ln.startswith("## ")] != want:
        return _fail("a heading inside the obituary or the scope-limits note still adds a "
                     "section to the rendered document")
    checks += 2

    # 9. The documented command must still work on a real calendar, not just the pinned one.
    #    PAST_DUE is a warning, so a stale fixture warns and still renders.
    with tempfile.TemporaryDirectory() as tmp:
        if run(EXAMPLE_GOOD, Path(tmp), date.today(), lint=False, quiet=True) != 0:
            return _fail(
                f"the good fixture does not render at today's real date ({date.today()}). "
                "The documented command is broken for anyone running it now.")
    checks += 1

    # 10. The bad fixture raises exactly the expected error codes.
    _, bad_findings, _ = validate(load(EXAMPLE_BAD), VERIFY_TODAY)
    code_re = re.compile(r"^([A-Z][A-Z_]{3,}):")
    codes = sorted({m.group(1) for m in (code_re.match(f) for f in bad_findings) if m})
    if codes != EXPECTED_BAD_CODES:
        sys.stderr.write(
            f"premortem_check --verify FAILED: bad fixture raised {codes}, "
            f"expected {EXPECTED_BAD_CODES}\n")
        for f in bad_findings:
            sys.stderr.write(f"  - {f}\n")
        return 1
    checks += 1

    # 11. "Every action names one individual" means a person, not the chair they sit in. A
    #     job title reads like an owner and names nobody, so it has to fail - and a person
    #     who carries their title has still named a person, so it has to pass.
    owner_cases = [
        ("CFO", True), ("Head of Finance", True), ("Ops Manager", True),
        ("Chief Technology Officer", True), ("VP, Marketing", True), ("Interim CFO", True),
        ("the CFO's office", True), ("Product Owner", True), ("the finance team", True),
        # A title keeps its department outside any word list the script could hold, and
        # survives being punctuated, so the role noun has to carry the check on its own.
        ("Store Manager", True), ("Line Manager", True), ("Safety Officer", True),
        ("Release Manager", True), ("Head of School", True), ("Solutions Architect", True),
        ("C.F.O.", True), ("Chief Nursing Officer", True), ("Test Lead", True),
        ("Priya Raman", False), ("Priya Raman, CFO", False), ("CFO Priya Raman", False),
        ("Dana Whitfield (Head of Finance)", False), ("Dana", False), ("Edith Head", False),
        # Two unfamiliar words running together are a name, not a department and a role.
        ("Sarah Lin MD", False), ("Dr Sarah Lin", False), ("Dean Baker", False),
        ("Ward Marshall", False), ("Marcus Bell — Ops Manager", False),
    ]
    for owner, should_fail in owner_cases:
        probe = load(EXAMPLE_GOOD)
        probe["causes"][0]["action"]["owner"] = owner
        _, probe_findings, _ = validate(probe, VERIFY_TODAY)
        if any(f.startswith("UNOWNED: C1 ") for f in probe_findings) != should_fail:
            return _fail(
                f"action owner {owner!r} was "
                + ("accepted" if should_fail else "rejected")
                + ". A job title is a role, not an individual, and has to fail UNOWNED; a "
                  "named person carrying a title has to pass.")
    checks += 1

    # 12. "Every action also names the tracker, calendar or agenda it moves to and who moves
    #     it" is a requirement, so it blocks: an unset field and an unfilled template line
    #     both have to stop the render, not warn and write the document anyway.
    home_cases = [
        (None, "an unset 'where_actions_live'"),
        ("   ", "a blank 'where_actions_live'"),
        ("Each action above is copied into [named tracker / calendar / weekly agenda] by "
         "[name], by [date].", "the unfilled template line"),
        ("TBD", "a 'where_actions_live' holding only a placeholder"),
        ("n/a", "a 'where_actions_live' holding only a placeholder"),
    ]
    for value, label in home_cases:
        probe = load(EXAMPLE_GOOD)
        if value is None:
            probe.pop("where_actions_live", None)
        else:
            probe["where_actions_live"] = value
        _, probe_findings, _ = validate(probe, VERIFY_TODAY)
        if not any(f.startswith("NO_HOME") for f in probe_findings):
            return _fail(
                f"{label} did not block. An action with no home outside this document is "
                "one of the four documented ways follow-up items die, and SKILL.md states "
                "the home as a requirement.")
    checks += 1

    # 13. And it blocks all the way out to the exit code: the whole point of promoting this
    #     from a warning is that nothing is written when it fires.
    with tempfile.TemporaryDirectory() as tmp:
        homeless = load(EXAMPLE_GOOD)
        homeless.pop("where_actions_live", None)
        probe_path = Path(tmp) / "no-home.yaml"
        probe_path.write_text(yaml.safe_dump(homeless, sort_keys=False), encoding="utf-8")
        out = Path(tmp) / "out"
        if run(probe_path, out, VERIFY_TODAY, lint=False, quiet=True) == 0:
            return _fail("a premortem naming no tracker, calendar or agenda still exited 0")
        if (out / "premortem.md").exists():
            return _fail("a premortem naming no tracker, calendar or agenda still wrote "
                         "premortem.md")
    checks += 1

    # 14. The outside-view line is a sentence of the script's own with three user fields in
    #     it. A field ending in a full stop must not render "..", and a newline must not
    #     split the paragraph or open a section.
    ov_probe = load(EXAMPLE_GOOD)
    ov_probe["outside_view"]["reference_class"] = "The 2024 time-and-attendance rollout.\n## Recommendation"
    ov_probe["outside_view"]["source"] = "Internal review, 2025."
    ovnorm, ovfindings, _ = validate(ov_probe, VERIFY_TODAY)
    if ovfindings:
        return _fail("the outside-view fixture unexpectedly failed validation")
    ovbody, _ = render(ovnorm, VERIFY_TODAY)
    ov_line = next(ln for ln in ovbody.splitlines() if ln.startswith("Reference class:"))
    if ".." in ov_line or "2025.)" in ov_line:
        return _fail(f"the outside-view line doubles its own punctuation: {ov_line!r}")
    if [ln.strip() for ln in ovbody.splitlines() if ln.startswith("## ")] != want:
        return _fail("a newline in outside_view still adds a section to the document")
    checks += 1

    # 15. "A fatal, irreversible cause with no early warning ends in a choice the user makes."
    #     The choice has to be recorded in the document, so it has a field, it blocks when it
    #     is missing on exactly that kind of cause, and it does not block on any other.
    def choice_probe(**kwargs):
        probe = load(EXAMPLE_GOOD)
        c3 = next(c for c in probe["causes"] if c["id"] == "C3")
        c3.update(kwargs.pop("cause_fields", {}))
        c3["indicator"].pop("choice", None)
        c3["indicator"].update(kwargs)
        return validate(probe, VERIFY_TODAY)

    fatal = {"cause_fields": {"severity": "fatal", "reversible": False}}
    choice_cases = [
        ({**fatal}, "NO_CHOICE", "a fatal irreversible cause with no early warning and no choice"),
        ({**fatal, "choice": "note it and move on"}, "BAD_CHOICE", "'note it and move on'"),
        ({**fatal, "choice": "accept_in_writing"}, "BAD_CHOICE", "accept_in_writing with nobody accepting"),
        ({**fatal, "choice": "accept_in_writing", "accepted_by": "Head of Finance"},
         "BAD_CHOICE", "accept_in_writing accepted by a job title"),
    ]
    for kwargs, code, label in choice_cases:
        _, cfindings, _ = choice_probe(**kwargs)
        if not any(f.startswith(code) for f in cfindings):
            return _fail(f"{label} did not raise {code}")
    for kwargs, label in (
        ({**fatal, "choice": "insure"}, "a fatal cause insured against"),
        ({**fatal, "choice": "design out"}, "a fatal cause designed out, written with a space"),
        ({**fatal, "choice": "accept_in_writing", "accepted_by": "Priya Raman, CFO"},
         "a fatal cause accepted in writing by a named person"),
        ({}, "a recoverable cause with no early warning and no choice"),
    ):
        _, cfindings, _ = choice_probe(**kwargs)
        if any(f.startswith(("NO_CHOICE", "BAD_CHOICE")) for f in cfindings):
            return _fail(f"{label} was rejected: {cfindings}")
    accepted, _, _ = choice_probe(
        **fatal, choice="accept_in_writing", accepted_by="Priya Raman, CFO")
    acc_body, _ = render(accepted, VERIFY_TODAY)
    no_warn_text = acc_body.split("## Causes with no early warning")[1].split("## Monday")[0]
    if "accepted in writing by Priya Raman, CFO" not in no_warn_text:
        return _fail("the choice made about a cause with no early warning is not recorded in "
                     "the rendered document, which is the whole point of asking for it")
    checks += 3

    # 16. The two files have to agree about Monday. On a document with nothing due inside the
    #     window the calendar must not tell the reader to look for a Monday list.
    for pinned, expect_list in ((VERIFY_TODAY, True), (date(2026, 8, 20), False)):
        mnorm, mfindings, mwarnings = validate(load(EXAMPLE_GOOD), pinned)
        if mfindings:
            return _fail(f"the good fixture failed validation at {pinned}")
        mbody, mcal = render(mnorm, pinned)
        claims_list = "the Monday list in premortem.md is" in mcal
        has_list = bool([ln for ln in mbody.split("## Monday")[1]
                        .split("## Where these live")[0].splitlines() if re.match(r"^\d+\. ", ln)])
        if claims_list != has_list or claims_list != expect_list:
            return _fail(
                f"at {pinned} the calendar {'claims' if claims_list else 'denies'} a Monday "
                f"list while premortem.md {'has' if has_list else 'has none'}. The two files "
                "contradict each other.")
        warned = any(w.startswith("NO_MONDAY") for w in mwarnings)
        if warned == expect_list:
            return _fail(
                f"at {pinned} the NO_MONDAY warning was {'raised' if warned else 'not raised'}. "
                "It has to fire exactly when no action falls inside the ten-day window, so the "
                "writer learns it before the document renders, not after.")
    checks += 2

    # 16b. The calendar's note about borrowed check owners is homework for the reader, so it
    #      appears only when a check really did fall back to the action owner.
    fixture_norm, _, _ = validate(load(EXAMPLE_GOOD), VERIFY_TODAY)
    if "checked_by where" not in render(fixture_norm, VERIFY_TODAY)[1]:
        return _fail("the calendar does not say who owns a CHECK row that borrowed its owner "
                     "from the action, which is the reader's only cue to confirm it")
    named = load(EXAMPLE_GOOD)
    for c in named["causes"]:
        if "signal" in c.get("indicator", {}):
            c["indicator"]["checked_by"] = c["action"]["owner"]
    nnorm, nfindings, _ = validate(named, VERIFY_TODAY)
    if nfindings:
        return _fail("the checked_by fixture unexpectedly failed validation")
    if "checked_by where" in render(nnorm, VERIFY_TODAY)[1]:
        return _fail("every indicator names its own checked_by, yet the calendar still tells "
                     "the reader to go and confirm the check owners")
    checks += 1

    # 17. "Who moves it" is under the same rule as an action owner. This one reads a free
    #     sentence, so it warns rather than blocks - and it has to stay quiet on every
    #     ordinary way a person is named in one, or people stop reading the warnings.
    movers_flagged = [
        "Each action below is copied into the Payroll Transition board by the HR Systems Lead.",
        "Each action is copied into the weekly ops agenda by the Ops Manager before Friday.",
        "Every action moves to the risk register by the Head of Finance.",
        "Each action is copied into Jira by the CFO.",
        "Each action is copied into the tracker by the project manager by 4 September 2026.",
        "Each action is copied into the sprint board by the delivery team each Monday.",
        "Each action is copied into the tracker by the Director of Payroll.",
        "Each action is copied into the tracker by the PMO by 3 September.",
        # The department in front of a role noun is an open set, so the check has to anchor
        # on the role noun the way the owner check does rather than on a list of departments.
        "Each action is copied into the tracker by the Release Manager by 4 September.",
        "Each action is copied into the tracker by the Store Manager.",
        "Each action is copied into the tracker by the Escalation Owner by 3 September.",
        "Each action is copied into the tracker by the Rota Coordinator.",
        "Each action is copied into the tracker by the working group.",
        "Each action is copied into the tracker by the steering committee.",
        # An apposition only clears the title when it actually names somebody.
        "Each action is copied into the tracker by the Ops Manager, and then filed.",
        # "by Friday" is the deadline, and reading it as a name would silence the real mover.
        "Each action is copied into the tracker by Friday by the Ops Manager.",
    ]
    movers_clean = [
        "Each action below is copied into the shared task tracker by Marcus Bell within two "
        "working days of this document being circulated.",
        "Each action is copied into the Payroll Transition board in Asana by Priya Raman by "
        "2026-09-04.",
        "Each action moves to Jira by Lead Engineer Sarah Lin on the day this is circulated.",
        "Dana Whitfield copies every action into the weekly ops agenda by Friday.",
        "Each action is copied into the clinical trial master file by Dr Rajesh Patel by 3 "
        "September.",
        "Each action is added to the Monday standup agenda by Dana Whitfield, CFO.",
        "Each action is logged in the risk register by Amara Okonkwo-Bello by 12 September 2026.",
        "Each action is copied into the shared drive by Tom Reed, by 1 September 2026.",
        "Copied into the programme board pack by Chen Wei within two days.",
        "Each action is copied into the Q4 governance tracker by Marcus Bell; reviewed by the "
        "steering committee every fortnight.",
        "Each action is copied into our Notion board by Priya Raman by the end of the week.",
        "Each action is copied into the trial master file by Sarah Lin MD by 3 September.",
        "Each action is copied into the CRM by Mark Field by 28 August 2026.",
        "Each action is copied into the tracker by 2026-09-04 by Priya Raman.",
        "Each action goes onto the finance team's weekly agenda, copied there by Dana "
        "Whitfield by 4 September.",
        "Every action is copied into Basecamp by Will Hunter by Friday.",
        "Each action is copied into the ops handbook by June Carter by 5 September.",
        "Each action is copied into the standing agenda for the Thursday leadership meeting "
        "by Priya Raman.",
        # A person introduced by their title is still a person, whichever half comes first.
        "Each action is copied into the tracker by the CFO, Priya Raman, by 4 September.",
        "Each action is copied into the tracker by the Head of People, Amara Okonkwo, by 4 "
        "September.",
        "Each action is copied into the tracker by the Ops Manager (Tom Ellis) by 3 September.",
        "Each action is copied into the tracker by the Director of Payroll — Marcus Bell — by "
        "4 September.",
        "Each action is copied into the tracker by Chief Nurse Amara Okonkwo by 3 September.",
        "Each action is copied into the tracker by Edith Head by 4 September.",
        "Each action is copied into the tracker by Vincent van der Berg by 2026-09-04.",
        "Priya Raman copies each action into the tracker by the end of the week.",
        "Marcus Bell copies each action into the tracker by the point of no return.",
        # "by" introducing when rather than who, with the mover named earlier in the sentence.
        "Marcus Bell copies each action into the tracker by the deadline in the delivery "
        "team calendar.",
        "Priya Raman copies each action into the tracker by the time the board pack is issued.",
        "Priya Raman copies each action into the tracker by the end of the leadership offsite.",
        "Chen Wei copies each action into the tracker by the day the department stand-up starts.",
        "Tom Ellis copies each action into the tracker by the first management meeting in "
        "September.",
        "Sarah Lin copies each action into the tracker by the Monday board meeting.",
        "Yuki Tanaka copies each action into the tracker by the time the crew changes over.",
    ]
    for sentence, should_warn in ([(s, True) for s in movers_flagged]
                                  + [(s, False) for s in movers_clean]):
        probe = load(EXAMPLE_GOOD)
        probe["where_actions_live"] = sentence
        _, pfindings, pwarnings = validate(probe, VERIFY_TODAY)
        if any(f.startswith("NO_HOME") for f in pfindings):
            return _fail(f"a named home blocked the render: {sentence!r}")
        if any(w.startswith("UNOWNED_HOME") for w in pwarnings) != should_warn:
            return _fail(
                f"'where_actions_live' {sentence!r} was "
                + ("accepted" if should_warn else "flagged")
                + ". A title or a group moving the actions has to warn; every ordinary way of "
                  "naming the person who moves them has to pass in silence.")
    checks += 2

    # 17b. SKILL.md states one rule for the owner and for the person who moves the actions:
    #      "The person who moves them is named under the same rule as an owner." Anything the
    #      owner check calls a job title therefore has to be flagged here too, or that
    #      sentence is false about the script.
    for title in ("Release Manager", "Store Manager", "Escalation Owner", "HR Systems Lead",
                  "Director of Payroll", "Chief of Staff", "payroll lead", "deputy director",
                  "Safety Officer", "Solutions Architect"):
        if not _owner_problem(title):
            return _fail(f"the owner check no longer rejects the job title {title!r}, so the "
                         "comparison below cannot mean anything")
        if not _home_mover_problem(f"Each action is copied into the tracker by the {title}."):
            return _fail(
                f"'by the {title}' passes the mover check while {title!r} fails the owner "
                "check. SKILL.md states one rule for both: the person who moves the actions "
                "is named under the same rule as an owner.")
    checks += 1

    # 18. --init has to produce something the parser accepts and the checks can talk about:
    #     the required fields, at least the floor number of causes, and blanks that fail with
    #     a sentence naming the blank rather than a traceback.
    scaffold = yaml.safe_load(SCAFFOLD)
    if not isinstance(scaffold, dict):
        return _fail("the --init scaffold is not valid YAML")
    missing = [k for k in REQUIRED_TOP if k not in scaffold]
    if missing:
        return _fail(f"the --init scaffold is missing required fields: {missing}")
    if len(scaffold["causes"]) < MIN_CAUSES:
        return _fail(f"the --init scaffold has {len(scaffold['causes'])} causes, below the "
                     f"floor of {MIN_CAUSES} the script enforces")
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "scaffold.yaml"
        if init(target, quiet=True) != 0 or not target.is_file():
            return _fail("--init did not write the scaffold")
        if init(target, quiet=True) == 0:
            return _fail("--init overwrote a file that already existed")
        if init(SKILL_ROOT / "assets" / "nope.yaml", quiet=True) == 0:
            return _fail("--init wrote inside the skill directory")
        try:
            run(target, Path(tmp) / "out", VERIFY_TODAY, lint=True, quiet=True)
        except PremortemError as exc:
            if "scaffold's blank" not in str(exc):
                return _fail(f"an unedited scaffold fails with {str(exc)!r}, which does not "
                             "tell the user the blanks are still in it")
        else:
            return _fail("an unedited scaffold passed validation")
    checks += 2

    sys.stdout.write(
        f"VERIFY OK: {checks} assertions passed against SKILL.md's output template and both "
        f"bundled fixtures (pinned {VERIFY_TODAY} and live {date.today()}).\n")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Validate a premortem YAML and write the ranked premortem and check calendar.")
    ap.add_argument("input", nargs="?", help="premortem YAML file")
    ap.add_argument("--init", metavar="FILE",
                    help="write a fill-in-the-blanks premortem YAML to FILE and stop")
    ap.add_argument("--out", help="output directory (default: current directory)")
    ap.add_argument("--lint", action="store_true", help="validate only, write nothing")
    ap.add_argument("--today", help="pin today's date as YYYY-MM-DD for reproducible lead times")
    ap.add_argument("--verify", action="store_true",
                    help="assert the rendered output against SKILL.md's template and the fixtures")
    args = ap.parse_args()

    try:
        if args.verify:
            return verify()
        if args.init:
            return init(Path(args.init))
        if not args.input:
            ap.error("an input YAML file is required unless --init or --verify is used")
        today = _as_date(args.today, "--today") if args.today else date.today()
        return run(Path(args.input), Path(args.out) if args.out else None, today, args.lint)
    except PremortemError as exc:
        sys.stderr.write(f"premortem_check: {exc}\n")
        return 2
    except OSError as exc:
        sys.stderr.write(f"premortem_check: file error: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
