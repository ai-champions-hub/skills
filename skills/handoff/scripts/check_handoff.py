#!/usr/bin/env python3
"""Structural validator for a handoff block produced by the `handoff` skill.

Checks the things a reader skims past: a missing or misordered section, a
constraint that was paraphrased instead of quoted, a decision or a state claim
nobody tagged - prose paragraphs as much as bullets and table rows - a
VERIFIED tag whose only evidence is a previous handoff, a transcript pasted in,
a template placeholder left unresolved, a next step that is really a plan, an
empty OPEN AND CONTRADICTORY section, and a block over its token budget.

Standard library only. Python 3.11. Reads the file you name and writes nothing.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
ASSETS = SKILL_ROOT / "assets"
SKILL_MD = SKILL_ROOT / "SKILL.md"

REQUIRED_SECTIONS = [
    (1, "THE JOB"),
    (2, "CONSTRAINTS"),
    (3, "DECISIONS MADE"),
    (4, "CORRECTIONS ALREADY MADE"),
    (5, "TRIED AND REJECTED"),
    (6, "CURRENT STATE"),
    (7, "OPEN AND CONTRADICTORY"),
    (8, "NEXT STEP"),
    (9, "DELIBERATELY DROPPED"),
    (10, "RE-SUPPLY"),
]

TAGS = ("VERIFIED", "ASSUMED", "UNKNOWN")
# A tag counts only where it stands as its own field - its own table cell, or the
# tail of a bullet or a prose claim. "we assumed the budget file was current" is a
# basis in prose, not a provenance tag, and the entry it sits on is still untagged.
TAG_FIELD_RE = re.compile(
    r"(?:\(carried[^)]*\)[\s,]*)?(?:" + "|".join(TAGS) + r")"
    r"(?:[\s,]*\(carried[^)]*\))?[\s.]*"
)
NOT_LOCATED = "[NOT LOCATED]"
# Spans that are legitimate markup in a finished block, not leftover template.
ALLOWED_SPANS = {"[not located]", "[conflict]", "[unconfirmed]"}

# Two or more hashes: a block nested under a document heading is still the block.
HEADING_RE = re.compile(r"^\s{0,3}#{2,6}\s+(\d+)\.\s+(.+?)\s*$")
# A heading inside a section that is not one of the ten numbered ones. Structure
# a writer added, not a claim, so it carries no tag of its own.
SUBHEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+\S")
# A thematic break and a whole-line HTML comment are furniture the writer added
# to lay the section out. Without these they read as prose and get asked for a
# provenance tag, which is a FAIL on a rule nobody broke.
THEMATIC_BREAK_RE = re.compile(
    r"^\s{0,3}(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,})$"
)
HTML_COMMENT_RE = re.compile(r"^\s*<!--.*-->\s*$")
FENCE_RE = re.compile(r"^\s{0,3}(?:```|~~~)")
TABLE_SEP_CELL_RE = re.compile(r":?-{2,}:?")
SPEAKER_RE = re.compile(
    r"^\s*(user|assistant|me|you|human|claude|chatgpt|gemini|copilot|ai)\s*:",
    re.IGNORECASE,
)
# Straight, curly, and single quotes all count as quotation. A single quote flanked
# by letters is an apostrophe, not a quotation mark: without these guards the
# apostrophes in any two contractions ("can't ... shouldn't") read as an opening and
# closing quote, and a pure paraphrase passes as verbatim.
QUOTE_RE = re.compile(
    r"\"[^\"]{3,}\"|“[^”]{3,}”"
    r"|(?<![A-Za-z])'[^']{3,}'(?![A-Za-z])"
    r"|(?<![A-Za-z])‘[^’]{3,}’(?![A-Za-z])"
)
LEXICON = ("TODO", "TBD", "TBC", "FIXME", "XXX", "LOREM IPSUM")
BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
# Evidence that points at an earlier block rather than at this conversation.
LAUNDER_RE = re.compile(
    r"(previous|prior|earlier|last|the)\s+handoff"
    r"|(previous|prior|earlier)\s+(block|conversation|session|chat|thread)"
    r"|carried\s+(?:forward|over)\s+from\s+(?:the\s+)?"
    r"(?:previous\s+|prior\s+|earlier\s+|last\s+)?"
    r"(?:handoff|block|conversation|session|chat|thread)"
    r"|handoff\s*#?\s*\d",
    re.IGNORECASE,
)
HOP_RE = re.compile(r"\bhop\s*\d+", re.IGNORECASE)
# A full stop that closes one of these is not a sentence boundary, so "send it to
# Dr. Chen" and "go-live is July, i.e. after close" stay one action.
ABBREV_RE = re.compile(
    r"\b(?:dr|mr|mrs|ms|prof|inc|ltd|corp|co|no|vs|etc|approx|dept|est"
    r"|e\.g|i\.e|a\.m|p\.m)\.",
    re.IGNORECASE,
)
SENTENCE_END_RE = re.compile(
    r"[.!?][\"’”)\]]*\s+(?=[\"‘“(\[]*[A-Z0-9])"
)
# An explicit second action. Each alternative must be followed by a space or comma,
# so "the then-current fee schedule" is one word and not a sequencer; "next" needs
# its comma and must not be the "next" of "the next, final quote".
SEQUENCER_RE = re.compile(
    r"\b(?:then|after that|and then|followed by)[\s,]"
    r"|(?<!\bthe )(?<!\ba )\bnext,\s",
    re.IGNORECASE,
)
NONE_RE = re.compile(r"^\s*(?:[-*+]\s+)?none\b", re.IGNORECASE | re.MULTILINE)
# A parenthetical is one field, not several: the hop marker "(carried, hop 2)"
# carries a comma of its own and must not be split at it.
PAREN_RE = re.compile(r"\(([^()]*)\)")
PAREN_PUNCT_RE = re.compile(r"[:;,.!?]")


class CheckError(Exception):
    """Fatal problem that stops the run rather than producing a finding."""


def die(msg: str) -> None:
    sys.stderr.write(f"check_handoff: {msg}\n")
    raise SystemExit(2)


def load_template_placeholders() -> set[str]:
    """Read the output template out of SKILL.md and return its [placeholder] spans.

    Resolved from __file__, never from the working directory.
    """
    if not SKILL_MD.is_file():
        raise CheckError(
            f"cannot find SKILL.md at {SKILL_MD}. This script reads the output "
            "template out of SKILL.md, so keep the script in the skill's "
            "scripts/ directory rather than copying it elsewhere"
        )
    try:
        text = SKILL_MD.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise CheckError(
            f"SKILL.md is not valid UTF-8: {exc}. Re-save the skill's SKILL.md "
            "as UTF-8 plain text; the placeholder check reads its template"
        ) from exc
    blocks = re.findall(r"^````markdown\s*$(.*?)^````\s*$", text, re.M | re.S)
    if not blocks:
        raise CheckError(
            "no ````markdown template block found in SKILL.md, so the "
            "placeholder check cannot run. Restore the ````markdown fence "
            "around the output template in SKILL.md"
        )
    spans = set()
    for block in blocks:
        for span in re.findall(r"\[[^\[\]\n]{2,}\]", block):
            if span.lower() not in ALLOWED_SPANS:
                spans.add(span.lower())
    if not spans:
        raise CheckError(
            "the ````markdown template block in SKILL.md contains no "
            "[placeholder] spans, so the placeholder check cannot run. Restore "
            "the template's bracketed placeholders"
        )
    return spans


def split_sections(lines: list[str]) -> tuple[dict[int, dict], list[tuple[int, int]]]:
    """Return {number: {'title':.., 'start':.., 'lines':[(lineno, text)]}} and heading order."""
    found: dict[int, dict] = {}
    order: list[tuple[int, int]] = []
    current: int | None = None
    for i, raw in enumerate(lines, start=1):
        m = HEADING_RE.match(raw)
        if m:
            num = int(m.group(1))
            order.append((num, i))
            if num in found:
                current = None  # duplicate heading; ignore the second body
                continue
            found[num] = {"title": m.group(2).upper(), "start": i, "lines": []}
            current = num
            continue
        if current is not None:
            found[current]["lines"].append((i, raw))
    return found, order


def content_lines(section: dict) -> list[tuple[int, str]]:
    return [(n, t) for n, t in section["lines"] if t.strip()]


def entries(section: dict) -> list[tuple[int, str]]:
    """The claim-bearing entries in a section, as (first line number, joined text).

    An entry is a table data row, a bullet, or a prose paragraph - a prose
    sentence asserts as much as a bullet does and is checked the same way. A
    wrapped line belongs to the entry above it, so the tag may sit on either
    physical line. Blank lines, sub-headings, thematic breaks, HTML comments,
    fenced code, and a table's header and separator rows are structure rather
    than claims and carry no tag.

    A table's header is the row immediately preceding the |---| separator.
    Detected structurally, so a model is free to invent its own column names.
    """
    out: list[list] = []            # [first line number, [text parts]]
    open_entry: list | None = None  # the entry a wrapped line would continue
    prev_was_row = False
    in_fence = False
    for n, raw in section["lines"]:
        s = raw.strip()
        if FENCE_RE.match(raw):
            in_fence = not in_fence  # a fence illustrates an entry, never opens one
            continue
        if in_fence:
            continue
        if (
            not s
            or SUBHEADING_RE.match(raw)
            or THEMATIC_BREAK_RE.match(raw)
            or HTML_COMMENT_RE.match(raw)
        ):
            open_entry = None
            prev_was_row = False
            continue
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not any(cells):
                # A row of empty cells is layout left behind by an edit. It
                # claims nothing, and it is not a separator either: reading it
                # as one would pop the real row above it and take that row's
                # claim out of the check entirely.
                continue
            if all(TABLE_SEP_CELL_RE.fullmatch(c) for c in cells if c):
                if prev_was_row:
                    out.pop()  # the row before the separator was the header
                open_entry = None
                prev_was_row = False
                continue
            out.append([n, [s]])
            open_entry = None  # a table row does not wrap onto the next line
            prev_was_row = True
            continue
        prev_was_row = False
        if BULLET_RE.match(s) or open_entry is None:
            open_entry = [n, [s]]
            out.append(open_entry)
        else:
            open_entry[1].append(s)  # a wrapped line, tag included
    return [(n, " ".join(parts)) for n, parts in out]


def is_empty(section: dict) -> bool:
    """True when a section states nothing.

    A heading with a table header and separator under it and no data rows - what
    you get when you copy the template and delete the example rows - states
    nothing, and is as empty as a heading on its own. So is a section holding
    only a sub-heading, a rule, or an HTML comment. Anything that carries a
    claim - a data row, a bullet, a prose line - makes it non-empty, and so does
    a fenced block with something in it: entries() skips fences because a fence
    needs no provenance tag, but a fenced list of dropped filenames is still an
    answer to what was dropped.
    """
    if entries(section):
        return False
    in_fence = False
    for _, raw in section["lines"]:
        if FENCE_RE.match(raw):
            in_fence = not in_fence
            continue
        if in_fence and raw.strip():
            return False
    return True


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


def has_tag_field(text: str) -> bool:
    """True when a provenance tag occupies a field of its own in this entry.

    Fields are the cells of a table row, or the parts a bullet or a prose claim
    is punctuated into. A tag word buried in a basis sentence does not tag it.
    """
    s = text.strip()
    if (m := BULLET_RE.match(s)):
        s = m.group(1).strip()
    if s.startswith("|"):
        fields = [c.strip() for c in s.strip("|").split("|")]
    else:
        # A dash, a colon, a comma, or the full stop that ends the claim all set
        # the tag off as a field. Splitting wide is safe: the field still has to
        # be the tag word and nothing else, so "we assumed" never counts.
        # Punctuation inside a parenthetical is not a field boundary, or the
        # comma in the hop marker Step 3 asks for would cut "ASSUMED (carried,
        # hop 2)" in half and leave the entry reading as untagged.
        masked = PAREN_RE.sub(
            lambda mm: "(" + PAREN_PUNCT_RE.sub("․", mm.group(1)) + ")", s
        )
        fields = [
            c.strip() for c in re.split(r"\s[-–—]\s|[:;,]|[.!?](?:\s+|$)", masked)
        ]
    return any(TAG_FIELD_RE.fullmatch(f) for f in fields)


def count_actions(text: str) -> int:
    """How many actions a next step states.

    Sentences are counted with abbreviations masked, so "Dr." and "i.e." do not
    read as a full stop; an explicit sequencer makes it at least two either way.
    """
    stripped = text.strip()
    if not stripped:
        return 0
    masked = ABBREV_RE.sub(lambda m: m.group(0).replace(".", "․"), stripped)
    count = len(SENTENCE_END_RE.split(masked))
    if SEQUENCER_RE.search(masked):
        count = max(count, 2)
    return count


def check(block_text: str, budget: int, placeholders: set[str]) -> list[tuple[str, str]]:
    """Return a list of (level, message). level is FAIL or WARN."""
    findings: list[tuple[str, str]] = []
    lines = block_text.splitlines()
    found, order = split_sections(lines)

    # 1. required sections present
    for num, title in REQUIRED_SECTIONS:
        if num not in found:
            findings.append(
                (
                    "FAIL",
                    f"section {num} ({title}) is missing - add the heading in its "
                    "numbered place; if there is nothing to put under it, write "
                    "\"none\" rather than dropping the section",
                )
            )
        elif title.split()[0] not in found[num]["title"]:
            findings.append(
                (
                    "WARN",
                    f"section {num} heading reads '{found[num]['title']}', "
                    f"expected something containing '{title}' - rename it to match "
                    "the template heading",
                )
            )

    # 2. ordering of the sections that are present
    seen = [n for n, _ in order if n in found]
    if seen != sorted(seen):
        findings.append(
            (
                "FAIL",
                f"sections are out of order: {seen} - move the headings so 1 to 10 "
                "run in ascending order; the next session reads them in sequence",
            )
        )

    # 3. constraints must be quoted, not paraphrased
    if 2 in found:
        bullets = [
            (n, m.group(1))
            for n, t in content_lines(found[2])
            if (m := BULLET_RE.match(t))
        ]
        if not bullets:
            findings.append(
                (
                    "FAIL",
                    "section 2 (CONSTRAINTS) has no bulleted constraint lines - write "
                    "one bullet per constraint, each carrying the user's exact words "
                    f"in quotation marks, or {NOT_LOCATED} if you cannot find the turn",
                )
            )
        for n, body in bullets:
            if NOT_LOCATED in body:
                findings.append(
                    ("WARN", f"line {n}: constraint marked {NOT_LOCATED}; ask the user for it")
                )
            elif not QUOTE_RE.search(body):
                findings.append(
                    (
                        "FAIL",
                        f"line {n}: constraint is paraphrased, not quoted - "
                        f"wrap the user's exact words in quotes or mark {NOT_LOCATED}",
                    )
                )

    # 4. decisions and state must carry a provenance tag, prose included
    for num, label in ((3, "DECISIONS MADE"), (6, "CURRENT STATE")):
        if num not in found:
            continue
        items = entries(found[num])
        if not items:
            findings.append(
                (
                    "WARN",
                    f"section {num} ({label}) has no entries - write one row, bullet "
                    "or sentence per claim, each ending in a VERIFIED / ASSUMED / "
                    "UNKNOWN tag, or \"none\" if there genuinely are none",
                )
            )
        for n, t in items:
            if not has_tag_field(t):
                findings.append(
                    (
                        "FAIL",
                        f"line {n}: entry in section {num} ({label}) carries no "
                        "VERIFIED / ASSUMED / UNKNOWN tag - add one as a field of its "
                        "own: its own table cell, or after a dash at the end of the "
                        "line. Tag it ASSUMED if you cannot name where it came from",
                    )
                )

    # 5. tags do not upgrade across a chained handoff
    for i, raw in enumerate(lines, start=1):
        if "VERIFIED" not in raw.upper():
            continue
        if LAUNDER_RE.search(raw) and not HOP_RE.search(raw):
            findings.append(
                (
                    "FAIL",
                    f"line {i}: tagged VERIFIED on the evidence of an earlier block - "
                    "tags do not upgrade across a handoff; keep the carried tag and "
                    "add (carried, hop N), or verify it in this conversation",
                )
            )

    # 6. no transcript
    for i, raw in enumerate(lines, start=1):
        if SPEAKER_RE.match(raw):
            findings.append(
                (
                    "FAIL",
                    f"line {i}: looks like pasted transcript ({raw.strip()[:40]!r}) - "
                    "a handoff carries the compression, not the conversation. Replace "
                    "the turn with the constraint or correction inside it, in section "
                    "2 or section 4",
                )
            )

    # 7. unresolved placeholders
    low = block_text.lower()
    for span in sorted(placeholders):
        if span in low:
            findings.append(
                (
                    "FAIL",
                    f"unresolved template placeholder left in the block: {span} - "
                    "replace it with the real content, or delete the line if there is "
                    "nothing to put there",
                )
            )
    for word in LEXICON:
        if re.search(rf"\b{re.escape(word)}\b", block_text, re.IGNORECASE):
            findings.append(
                (
                    "FAIL",
                    f"placeholder text '{word}' left in the block - name the real "
                    f"value, or write {NOT_LOCATED} and ask the user for it",
                )
            )

    # 8. open and contradictory must be answered, even if the answer is none
    if 7 in found and is_empty(found[7]):
        findings.append(
            (
                "FAIL",
                "section 7 (OPEN AND CONTRADICTORY) is empty - a bare heading, or a "
                "table header with no rows under it, is not an answer. Write "
                "\"none - every question the user asked was answered\" as the one row "
                "or line under it; an empty section reads as nothing being open",
            )
        )

    # 9. exactly one next step
    if 8 in found:
        items = content_lines(found[8])
        bodies = [m.group(1) for _, t in items if (m := BULLET_RE.match(t))]
        if bodies:
            # one bullet per step, and a single bullet can still hide a plan
            count = max([len(bodies)] + [count_actions(b) for b in bodies])
        else:
            # a wrapped single sentence is one step, not one step per line
            count = count_actions(" ".join(t.strip() for _, t in items))
        if count == 0:
            findings.append(
                (
                    "FAIL",
                    "section 8 (NEXT STEP) is empty - write the one action the next "
                    "conversation should take first, as a single sentence",
                )
            )
        elif count > 1:
            findings.append(
                (
                    "FAIL",
                    f"section 8 (NEXT STEP) has {count} items - a list of next steps "
                    "is a plan; keep the first action only and let the next session "
                    "ask for what follows it",
                )
            )

    # 10. deliberately dropped must be stated
    if 9 in found and is_empty(found[9]):
        findings.append(
            (
                "FAIL",
                "section 9 (DELIBERATELY DROPPED) is empty - a bare heading, or a "
                "table header with no rows under it, states nothing. Name what you "
                "left out and where it can be found, or write \"none - nothing was "
                "dropped\"; silence here reads as nothing having been dropped",
            )
        )

    # 11. corrections and dead ends: absent is a judgement call, not a failure
    for num, label in ((4, "CORRECTIONS ALREADY MADE"), (5, "TRIED AND REJECTED")):
        if num in found and is_empty(found[num]):
            findings.append(
                (
                    "WARN",
                    f"section {num} ({label}) is empty - confirm there really were "
                    "none, then write \"none\" under the heading so the next session "
                    "can tell it was checked rather than skipped",
                )
            )

    # 12. size
    tokens = estimate_tokens(block_text)
    if tokens > budget:
        findings.append(
            (
                "FAIL",
                f"block is about {tokens} tokens against a budget of {budget} - "
                "cut to what the next conversation cannot proceed without",
            )
        )
    elif tokens > budget * 0.9:
        findings.append(("WARN", f"block is about {tokens} tokens, close to the {budget} budget"))

    return findings


def report(path: Path, findings: list[tuple[str, str]], tokens: int) -> int:
    fails = [f for f in findings if f[0] == "FAIL"]
    warns = [f for f in findings if f[0] == "WARN"]
    print(f"handoff check: {path}")
    print(f"  size: about {tokens} tokens")
    for level, msg in findings:
        print(f"  {level}: {msg}")
    if not findings:
        print("  no findings")
    print(f"  result: {len(fails)} FAIL, {len(warns)} WARN")
    return 1 if fails else 0


# What each bundled fixture must produce, by the identity of the finding and not
# by its count. Each string must match exactly one finding at that level, and the
# number of findings at that level must equal the number of strings. Between them
# these cases fire every check in check(), so deleting a check breaks --verify.
EXPECT: list[dict] = [
    {
        "fixture": "example-handoff.md",
        "budget": 900,
        "FAIL": [],
        "WARN": ["constraint marked [NOT LOCATED]"],
    },
    {
        "fixture": "example-handoff.md",
        "budget": 780,
        "label": "example-handoff.md at --budget 780",
        "FAIL": [],
        "WARN": [
            "constraint marked [NOT LOCATED]",
            "close to the 780 budget",
        ],
    },
    {
        "fixture": "example-handoff-bad.md",
        "budget": 900,
        "FAIL": [
            "section 5 (TRIED AND REJECTED) is missing",
            "constraint is paraphrased",
            "carries no VERIFIED / ASSUMED / UNKNOWN tag",
            "looks like pasted transcript",
            "unresolved template placeholder",
            "section 8 (NEXT STEP) has 3 items",
        ],
        "WARN": [],
    },
    {
        "fixture": "example-handoff-oversize.md",
        "budget": 900,
        "FAIL": ["against a budget of 900"],
        "WARN": [],
    },
    {
        "fixture": "example-handoff-misordered.md",
        "budget": 900,
        "FAIL": [
            "sections are out of order",
            "placeholder text 'TBD'",
            "section 8 (NEXT STEP) has 2 items",
        ],
        "WARN": [],
    },
    {
        "fixture": "example-handoff-prose.md",
        "budget": 900,
        "FAIL": [
            "section 3 (DECISIONS MADE) carries no",
            "section 6 (CURRENT STATE) carries no",
        ],
        "WARN": [],
    },
    {
        "fixture": "example-handoff-laundered.md",
        "budget": 900,
        "FAIL": [
            "tags do not upgrade across a handoff",
            "section 7 (OPEN AND CONTRADICTORY) is empty",
        ],
        "WARN": [],
    },
    {
        "fixture": "example-handoff-empty-tables.md",
        "budget": 900,
        "FAIL": [
            "section 7 (OPEN AND CONTRADICTORY) is empty",
            "section 9 (DELIBERATELY DROPPED) is empty",
        ],
        "WARN": [
            "section 4 (CORRECTIONS ALREADY MADE) is empty",
            "section 5 (TRIED AND REJECTED) is empty",
        ],
    },
    {
        "fixture": "example-handoff-hollow.md",
        "budget": 900,
        "FAIL": [
            "section 2 (CONSTRAINTS) has no bulleted constraint lines",
            "section 7 (OPEN AND CONTRADICTORY) is empty",
            "section 8 (NEXT STEP) is empty",
            "section 9 (DELIBERATELY DROPPED) is empty",
        ],
        "WARN": [
            "section 3 (DECISIONS MADE) has no entries",
            "section 4 (CORRECTIONS ALREADY MADE) is empty",
            "section 5 (TRIED AND REJECTED) is empty",
            "section 6 (CURRENT STATE) has no entries",
            "section 10 heading reads",
        ],
    },
]


def verify_fixture(case: dict, placeholders: set[str]) -> list[str]:
    """Return a list of human-readable problems. Empty list means the case holds."""
    expected = case
    path = ASSETS / case["fixture"]
    if not path.is_file():
        return [f"missing fixture {path}"]
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"could not read fixture {path}: {exc}"]
    findings = check(text, budget=case["budget"], placeholders=placeholders)
    problems: list[str] = []
    for level in ("FAIL", "WARN"):
        got = [msg for lvl, msg in findings if lvl == level]
        want = expected.get(level, [])
        if len(got) != len(want):
            problems.append(
                f"{level}: expected {len(want)}, got {len(got)}"
            )
        unmatched_expected = []
        matched_indices: set[int] = set()
        for needle in want:
            hits = [i for i, msg in enumerate(got) if needle in msg]
            if len(hits) != 1:
                unmatched_expected.append(f"{needle!r} matched {len(hits)} findings")
            else:
                matched_indices.add(hits[0])
        for item in unmatched_expected:
            problems.append(f"{level}: expected message {item}")
        for i, msg in enumerate(got):
            if i not in matched_indices:
                problems.append(f"{level}: unexpected finding {msg!r}")
    return problems


def run_verify() -> int:
    """Assert the fixtures produce the exact findings documented in SKILL.md."""
    placeholders = load_template_placeholders()
    ok = True
    for case in EXPECT:
        label = case.get("label", case["fixture"])
        problems = verify_fixture(case, placeholders)
        if problems:
            ok = False
            print(f"  MISMATCH {label}")
            for p in problems:
                print(f"    {p}")
        else:
            counts = ", ".join(
                f"{len(case.get(lvl, []))} {lvl}" for lvl in ("FAIL", "WARN")
            )
            print(f"  ok {label}: {counts}, each matched by identity")
    if not ok:
        sys.stderr.write(
            "check_handoff: --verify failed; SKILL.md and the checker have drifted. "
            "Every documented check must fire on its fixture by message, not by count.\n"
        )
        return 1
    names = {c["fixture"] for c in EXPECT}
    print(
        f"verify: {len(EXPECT)} cases over {len(names)} fixtures match SKILL.md "
        "by message identity"
    )
    return 0


def main() -> int:
    p = argparse.ArgumentParser(
        description="Validate a handoff block against the structure the handoff skill specifies."
    )
    p.add_argument("--block", help="path to the handoff markdown file to check")
    p.add_argument(
        "--budget", type=int, default=900, help="token budget for the block (default 900)"
    )
    p.add_argument(
        "--verify", action="store_true", help="assert the bundled worked examples still hold"
    )
    args = p.parse_args()

    try:
        if args.verify:
            return run_verify()
        if not args.block:
            die(
                "nothing to check. Pass --block PATH to check a saved handoff "
                "file, or --verify to re-run the bundled fixtures"
            )
        if args.budget < 50:
            die(
                f"--budget must be at least 50 tokens, got {args.budget}. The "
                "default is 900; drop --budget to use it, or pass a tighter "
                "figure such as --budget 600"
            )
        path = Path(args.block).expanduser()
        if path.is_dir():
            die(
                f"{path} is a directory, not a handoff file. Name the .md file "
                "inside it"
            )
        if not path.is_file():
            die(
                f"no such file: {path}. Save the block to a .md file first, then "
                "pass that path to --block"
            )
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            die(f"could not read {path}: {exc}. Save the block as UTF-8 plain text.")
        if not text.strip():
            die(f"{path} is empty. Write the handoff block into it, then run this again")
        placeholders = load_template_placeholders()
        findings = check(text, args.budget, placeholders)
        return report(path, findings, estimate_tokens(text))
    except CheckError as exc:
        die(str(exc))
    except OSError as exc:
        die(f"could not read a required file: {exc}. Save the block as UTF-8 plain text.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
