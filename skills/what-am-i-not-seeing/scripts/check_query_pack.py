#!/usr/bin/env python3
"""Structural checker for a Disconfirming Search Pack.

Reads the queries, not just the labels. Tests per-row mirroring in B1, the
two-direction sentence in B0, vocabulary variants in B2, and whether every
named venue is a real, specific, catalogued outlet rather than a category
noun or a bare [VERIFY]. Python 3.11, standard library only.

Exit codes: 0 = clean, 1 = findings, 2 = usage, parse or I/O error.
Every non-zero exit prints a one-line reason on stderr.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
VENUE_FILE = SKILL_ROOT / "references" / "where-contrary-evidence-lives.md"
GOOD_FIXTURE = SKILL_ROOT / "assets" / "example_pack_good.md"
BAD_FIXTURE = SKILL_ROOT / "assets" / "example_pack_bad.md"
EVASIVE_FIXTURE = SKILL_ROOT / "assets" / "example_pack_evasive.md"
UNPAIRED_FIXTURE = SKILL_ROOT / "assets" / "example_pack_unpaired.md"
SHARED_MEASURE_FIXTURE = SKILL_ROOT / "assets" / "example_pack_shared_measure.md"

REQUIRED_BLOCKS = ["B0", "B1", "B2", "B3", "B4", "B5", "B6", "B7"]

# The heading each block must carry, so that a missing block is reported as the line to
# write rather than as a code to look up.
BLOCK_HEADINGS = {
    "B0": "## B0 Question",
    "B1": "## B1 Symmetry",
    "B2": "## B2 Opponent vocabulary",
    "B3": "## B3 Hostile sources",
    "B4": "## B4 Adjacent field",
    "B5": "## B5 Base rate",
    "B6": "## B6 Embarrassment",
    "B7": "## B7 Stop conditions",
}

# Minimum query-table data rows per block.
MIN_QUERY_ROWS = {"B1": 6, "B2": 3, "B3": 4, "B4": 3, "B5": 3, "B6": 3}
MIN_VOCAB_ROWS = 5
MIN_STOP_ROWS = 2
MIN_FIELD_LINES = 2
MIN_VARIANT_ROWS = 3
# Subject terms the two rows of a declared mirror must still have in common once the
# direction words, the OR alternatives and the -excluded terms are taken off.
MIN_SHARED_TERMS = 2

EMBARRASSMENT_Q = "who would be embarrassed if this were true, and what have they published"

LEADING_PATTERNS = [
    "benefits of", "advantages of", "why * works", "success of",
    "proof that", "how effective", "reasons to", "is great", "worth it",
    "case for", "evidence that * works", "upside of", "gains from",
]
MIRROR_PATTERNS = [
    "risks of", "drawbacks of", "why * fails", "criticism", "failure of",
    "no evidence", "does not work", "reasons not to", "downside", "not worth",
    "case against", "harms of", "costs of", "backlash", "did not work",
    "problems with", "objections to",
]

VALID_DIRS = {"A", "B", "BASE"}

# Words that carry no subject matter: search operators, domain endings and the filler
# nouns that sit in every research query. Stripped before the two rows of a declared
# mirror are compared, so that a shared "survey data" cannot stand in for a shared
# subject.
QUERY_NOISE = {
    "a", "an", "the", "and", "or", "not", "of", "for", "to", "in", "on", "at", "by",
    "with", "from", "into", "after", "before", "than", "that", "this", "it", "its",
    "is", "are", "was", "were", "be", "been", "as", "how", "what", "when", "where",
    "who", "why", "which", "no", "any", "all", "more", "most", "same", "other",
    "do", "does", "did", "has", "have", "had", "made",
    "site", "filetype", "intitle", "inurl", "allintitle", "www", "http", "https",
    "com", "org", "net", "gov", "edu", "uk", "eu", "io", "co", "pdf",
    "study", "studies", "research", "paper", "papers", "article", "articles",
    "data", "results", "result", "report", "reports", "review", "reviews",
    "survey", "surveys", "evidence", "analysis", "findings", "finding",
    "measured", "measure", "case", "cases", "example", "examples",
}

# The words that say which way a row's claim points. A mirror is the same question
# asked the other way round, so these are what the two rows of a pair are allowed to
# differ by - and, once they are stripped out, what is left has to be the same subject
# on both sides.
#
# Two kinds of word are deliberately absent. 'Higher' and 'lower' are not here because
# a lower cost is a win and a lower conversion rate is a loss, and a checker that
# guesses wrong invents a finding. Nor are the nouns that name a measure rather than a
# direction - churn, risk, complaints, adoption, delay, regression - because 'churn
# rose' against 'churn fell' is a mirror of the churn measure, and eating the measure
# leaves the two rows with nothing in common to be a mirror about. What stays is verbs,
# participles, and the nouns whose partner is routinely the other row's word: gain
# against loss, growth against decline, benefits against drawbacks.
DIRECTION_UP = {
    "increase", "increased", "increases", "increasing", "rise", "rises", "rose", "risen",
    "grew", "grow", "grows", "growth", "gain", "gains", "gained", "improve", "improved",
    "improves", "improvement", "improvements", "better", "benefit", "benefits",
    "beneficial", "advantage", "advantages", "upside", "successful", "succeeded",
    "works", "worked", "effective", "uplift", "boost", "boosted", "outperformed",
    "recover", "recovered", "recovery", "retained", "kept", "permanent", "adopted",
    "renewed", "sustained", "saved", "savings", "validated", "passed", "maintained",
    "upheld", "stayed",
    # Ordinary business and lab verbs for the same movement. They are here because a
    # direction word the checker does not know is left in the subject, and then the two
    # rows of an honest mirror each appear to name something the other never asks about.
    "climb", "climbs", "climbed", "climbing", "soar", "soared", "surge", "surged",
    "jump", "jumped", "rebound", "rebounded", "expand", "expanded",
    "realise", "realised", "realize", "realized", "materialise", "materialised",
    "materialize", "materialized", "replicate", "replicated", "reproduced",
    "outperform", "outperforms",
}
DIRECTION_DOWN = {
    "decrease", "decreased", "decreases", "decline", "declined", "declines", "declining",
    "drop", "dropped", "drops", "fell", "fall", "falls", "fallen", "lost", "lose",
    "loses", "loss", "losses", "worse", "worsened", "worsening", "worst", "fail",
    "failed", "fails", "failure", "failures", "drawback", "drawbacks", "downside",
    "downsides", "harmful", "abandon", "abandoned", "abandonment", "revert", "reverted",
    "reversal", "reversed", "rollback", "backlash", "criticism", "criticisms",
    "criticised", "criticized", "critique", "overrun", "overruns", "penalised",
    "penalized", "deindexed", "unsuccessful", "damaged", "cancelled", "canceled",
    "discontinued", "retracted", "withdrew", "withdrawn", "down", "delayed",
    "unchanged", "mistake", "mistakes",
    # The other half of the pairs added to DIRECTION_UP above.
    "slip", "slips", "slipped", "slipping", "plunge", "plunged", "plummet",
    "plummeted", "tumble", "tumbled", "shrink", "shrank", "shrunk", "shrinking",
    "dip", "dipped", "stagnate", "stagnated", "stagnation", "deteriorate",
    "deteriorated", "deteriorating", "erode", "eroded", "eroding",
    "underperform", "underperformed",
}
# Direction stated as a phrase rather than a word. Read before the single words, so
# that 'cost overrun' is one direction marker and not the subject term 'cost'.
DIRECTION_PHRASES = {
    "on budget": "up", "on time": "up", "made permanent": "up", "still in use": "up",
    "held up": "up", "no loss": "up", "no drop": "up", "no decline": "up",
    "cost overrun": "down", "cost overruns": "down", "still down": "down",
    "went back": "down", "rolled back": "down", "roll back": "down",
    "did not work": "down", "does not work": "down", "no change": "down",
    "fell short": "down", "write off": "down", "wrote off": "down",
    "failed to replicate": "down", "did not replicate": "down",
}
NEGATORS = {"no", "not", "never", "without", "nor"}

# Words that point a direction without saying which way it is good. A shorter recovery
# time is a win and a shorter warranty is a loss, so these never vote on the claim -
# guessing their polarity is how a checker invents findings. What they are not is
# subject matter: `"recovery time" shortened` against `"recovery time" lengthened` is
# one measure asked both ways, and reading the two participles as two different
# measures rejects a textbook mirror. So they are taken out of the subject and given no
# vote. Removing a word from both sides' subject can only stop a finding being invented
# about it - a pair that really names two measures still names them in the nouns.
DIRECTION_NEUTRAL = {
    "higher", "lower", "highest", "lowest", "more", "fewer", "less", "greater",
    "smaller", "shorter", "shortened", "longer", "lengthened", "faster", "slower",
    "quicker", "larger", "bigger", "above", "below", "beneath", "over", "under",
    "exceed", "exceeded", "exceeding", "met", "missed", "halted", "accelerated",
    "stalled", "continued", "up",
    "easier", "harder", "narrowed", "widened", "narrower", "wider",
    "strong", "stronger", "strongest", "strengthened", "weak", "weaker", "weakest",
    "weakened", "overstated", "understated", "exaggerated",
}
# The test for this set is whether the word has an inverse a mirror would reach for -
# strong against weak, overstated against understated - while which way it is good stays
# tied to the measure. Words that only scale a claim are not here on purpose: the partner
# of `"traffic loss" severe` is `"traffic loss" catastrophic`, which restates the claim
# rather than inverting it, and reading the adjective as direction would let that pass as
# a mirror. Neither list is a census. Where a pair is a mirror in words the checker does
# not read, PAIR_NOT_MIRROR says so and names the plainer words that are read.


# Words a venue cell may carry on top of a catalogued name without becoming a
# different, invented outlet. Anything else left in the cell means the name is not
# the catalogued one: "Bing Institute Review of Working Time" is not Bing.
#
# The second group is what you read once you are there - "Glassdoor reviews", "SEC EDGAR
# filings", "CourtListener dockets". Those name the material, not another outlet, and
# rejecting them told writers they had invented a venue they had named correctly. They
# are safe to allow because they cannot build an institution on their own: anything that
# could - Institute, Journal, Centre, Association, a topic word - is still residue, so
# "Bing Institute Review of Working Time" and "Glassdoor Salary Reports" both still fail.
VENUE_DECORATION = {
    "the", "a", "an", "and", "or", "of", "for", "on", "at", "in", "to", "via", "by",
    "from", "plus", "search", "searches", "advanced", "full", "text", "fulltext",
    "database", "databases", "site", "website", "web", "portal", "service", "online",
    "issues", "discussions", "page", "pages", "results",
    "com", "org", "gov", "net", "uk", "eu", "edu", "www", "http", "https",
    "review", "reviews", "filing", "filings", "docket", "dockets", "record", "records",
    "report", "reports", "ruling", "rulings", "decision", "decisions", "opinion",
    "opinions", "notice", "notices", "comment", "comments", "complaint", "complaints",
    "abstract", "abstracts", "listing", "listings", "entry", "entries", "thread",
    "threads", "post", "posts", "archive", "archives", "guidance", "index",
    "blog", "blogs",
    "preprint", "preprints", "paper", "papers", "article", "articles",
    "publication", "publications", "research", "statistics", "question", "questions",
    "answer", "answers", "forum", "forums", "newsletter", "newsletters",
    "account", "accounts", "snapshot", "snapshots", "dashboard", "alert", "alerts",
    "registration", "registrations", "submission", "submissions", "letter", "letters",
    "case", "cases", "proceeding", "proceedings", "action", "actions", "transcript",
    "transcripts", "release", "releases", "magazine", "section", "sections",
}

# Words that build a named body or a named publication on their own, so a cell carrying
# one alongside a catalogued name is describing a different institution rather than the
# material you read at the catalogued one. These are read whatever their capitalisation:
# "the PubMed journal of shift work" is as invented as "the PubMed Journal of Shift Work".
INSTITUTION_WORDS = {
    "institute", "institutes", "institution", "journal", "journals", "quarterly",
    "bulletin", "gazette", "digest", "annals", "centre", "center", "association",
    "society", "federation", "foundation", "academy", "consortium", "observatory",
}


class PackError(Exception):
    """Unrecoverable problem reading or parsing the pack."""


def read_text_or_fail(path: Path, what: str) -> str:
    """Read UTF-8 text, converting every failure mode into a PackError."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise PackError(f"{what} {path} is not UTF-8 text; save it as UTF-8 markdown")
    except IsADirectoryError:
        raise PackError(f"{what} {path} is a directory, not a markdown file")
    except OSError as exc:
        raise PackError(f"cannot read {what} {path}: {exc}")


def load_venue_lists(path: Path) -> tuple[list[str], list[str]]:
    """Return (allowlist, generic_categories) from the bundled catalogue."""
    if not path.is_file():
        raise PackError(f"bundled venue catalogue not found at {path}")
    lines = read_text_or_fail(path, "venue catalogue").splitlines()
    allow: list[str] = []
    generic: list[str] = []
    target: list[str] | None = None
    for line in lines:
        low = line.strip().lower()
        if low.startswith("## allowlist"):
            target = allow
            continue
        if low.startswith("## generic venue categories"):
            target = generic
            continue
        if line.startswith("## "):
            target = None
            continue
        if target is not None and line.strip().startswith("- "):
            target.append(norm(line.strip()[2:]))
    if not allow:
        raise PackError(f"no '## Allowlist' entries found in {path}")
    if not generic:
        raise PackError(f"no '## Generic venue categories' entries found in {path}")
    return allow, generic


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def norm_query(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def dupe_key(text: str) -> str:
    """Key for duplicate detection.

    Keeps the characters that change what a query returns - quotes, a leading '-'
    exclusion, the ':' of site: and filetype: - so that `-site:x` and `site:x`, or a
    quoted and an unquoted phrase, are not read as the same search.
    """
    low = text.replace("`", " ").lower()
    low = re.sub(r"[^a-z0-9\"\-:]+", " ", low)
    return re.sub(r"\s+", " ", low).strip()


def term_hit(needle: str, haystack: str) -> bool:
    """Whole-word match, so 'Bing' does not match 'Bingham Institute Review'."""
    if not needle:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", haystack) is not None


def pattern_hit(query: str, patterns: list[str]) -> bool:
    """True if the normalised query matches any pattern. '*' spans up to 40 chars."""
    low = norm_query(query)
    for pat in patterns:
        parts = [norm_query(p) for p in pat.split("*")]
        parts = [p for p in parts if p]
        if not parts:
            continue
        rx = r"\b" + r"\b.{1,40}\b".join(re.escape(p) for p in parts) + r"\b"
        if re.search(rx, low):
            return True
    return False


def frame_of(query: str) -> str | None:
    """'affirmative', 'negative', or None where the wording declares no side."""
    lead = pattern_hit(query, LEADING_PATTERNS)
    mirr = pattern_hit(query, MIRROR_PATTERNS)
    if lead and not mirr:
        return "affirmative"
    if mirr and not lead:
        return "negative"
    return None


def content_tokens(query: str) -> set[str]:
    """The subject-matter words of a query: no operators, no digits, no filler."""
    return {t for t in norm_query(query).split()
            if len(t) > 1 and not t.isdigit() and t not in QUERY_NOISE}


TERM_RX = re.compile(r'-?"[^"]*"|\S+')


def required_tokens(query: str) -> set[str]:
    """The subject-matter words every result of this query must carry.

    Two operators decide what 'must' means. Uppercase `OR` binds the term on each side
    of it - `a b OR c d` asks for a, for d, and for either b or c - so an alternative
    on its own is optional, and only what every alternative names survives it:
    `"32-hour week" OR "four-day week"` still requires a week. A leading `-` excludes
    a term outright, so it is not something the row asks about at all.
    """
    terms = TERM_RX.findall(query.replace("`", " ").strip())
    alt_groups: list[list[int]] = []
    k = 0
    while k < len(terms):
        if terms[k] == "OR":
            k += 1
            continue
        group = [k]
        while k + 2 < len(terms) and terms[k + 1] == "OR":
            group.append(k + 2)
            k += 2
        if len(group) > 1:
            alt_groups.append(group)
        k += 1
    in_alt = {i for group in alt_groups for i in group}

    required: set[str] = set()
    for k, term in enumerate(terms):
        if term == "OR" or k in in_alt or term.startswith("-"):
            continue
        required |= content_tokens(term)
    for group in alt_groups:
        alts = [content_tokens(terms[i]) for i in group if not terms[i].startswith("-")]
        if alts:
            required |= set.intersection(*alts)
    return required


def direction_markers(query: str, ignore: frozenset[str] = frozenset()) -> tuple[str | None, set[str]]:
    """Which way the row's claim points, and the words that say so.

    Phrases are read first ('cost overrun', 'made permanent'), then single words, then
    negation: a marker with 'no', 'not' or 'never' within two words in front of it
    points the other way, so `"no loss"` claims the thing held and `"never recovered"`
    claims it did not. A row using both senses returns None - a checker that guesses at
    a mixed row invents findings, so it declines to read one.

    `ignore` names tokens that are not carrying direction in this reading - the words
    of a measure both rows of a pair quote identically. See `shared_measure_tokens`.
    """
    toks = norm_query(query).split()
    covered = [t in ignore for t in toks]
    markers: set[str] = set()
    votes = {"up": 0, "down": 0}

    def record(sense: str, start: int, end: int) -> None:
        if any(w in NEGATORS for w in toks[max(0, start - 2):start]):
            sense = "down" if sense == "up" else "up"
        votes[sense] += 1
        for k in range(start, end):
            covered[k] = True
            markers.add(toks[k])

    for phrase, sense in DIRECTION_PHRASES.items():
        part = phrase.split()
        for k in range(len(toks) - len(part) + 1):
            if toks[k:k + len(part)] == part and not any(covered[k:k + len(part)]):
                record(sense, k, k + len(part))
    for k, tok in enumerate(toks):
        if covered[k]:
            continue
        if tok in DIRECTION_UP:
            record("up", k, k + 1)
        elif tok in DIRECTION_DOWN:
            record("down", k, k + 1)

    if votes["up"] and not votes["down"]:
        return "up", markers
    if votes["down"] and not votes["up"]:
        return "down", markers
    return None, markers


QUOTED_RX = re.compile(r'"([^"]+)"')


def shared_measure_tokens(query_a: str, query_b: str) -> frozenset[str]:
    """The words of a multi-word phrase both rows of a pair quote identically.

    Some measures are named with a direction word in them - `"failure rate"`,
    `"revenue growth"`, `"energy savings"`, `"recovery time"`. Read row by row, the
    noun looks like a claim, so `"failure rate" fell` against `"failure rate" climbed`
    reads as two rows both saying the thing failed, and an honest mirror is rejected.

    A phrase both rows quote the same way cannot be what tells the two rows apart: a
    mirror inverts the claim by changing a word, so a word present on both sides is
    naming the subject, not pointing a direction. Neutralising those words therefore
    cannot hide an opposition - it can only stop one being invented. The phrase has to
    be quoted and at least two words long, so that a bare shared verb (`dropped`
    against `dropped after redirects`) still counts as both rows claiming one thing.
    """
    def phrases(query: str) -> set[str]:
        out = set()
        for raw in QUOTED_RX.findall(query):
            phrase = norm_query(raw)
            if len(phrase.split()) > 1:
                out.add(phrase)
        return out

    common = phrases(query_a) & phrases(query_b)
    return frozenset(tok for phrase in common for tok in phrase.split())


def subject_tokens(query: str, ignore: frozenset[str] = frozenset()) -> set[str]:
    """What the row asks about, with the direction taken off the front of it.

    A mirror inverts the claim and changes nothing else, so the direction words come
    out of what the result must carry. What remains is the subject and the measure,
    and that is what the two rows of a declared pair have to hold in common. A word in
    `ignore` is part of a measure both rows name, so it stays in the subject.

    `DIRECTION_NEUTRAL` comes out too. Those words point a direction the checker will
    not read a polarity from, but they are still direction rather than subject, and
    leaving them in makes `shortened` and `lengthened` look like two measures.
    """
    _, markers = direction_markers(query, ignore)
    return required_tokens(query) - markers - NEGATORS - DIRECTION_NEUTRAL


def split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            parts = line[3:].strip().split()
            if not parts:
                continue  # bare '## ' heading: not a block, keep reading
            current = parts[0].upper().rstrip(":")
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)
    return sections


def parse_tables(lines: list[str]) -> list[list[list[str]]]:
    """Return every markdown pipe table as a list of rows of cells."""
    tables: list[list[list[str]]] = []
    buf: list[str] = []
    for line in lines + [""]:
        if line.strip().startswith("|"):
            buf.append(line)
            continue
        if buf:
            rows = []
            for raw in buf:
                cells = [c.strip() for c in raw.strip().strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells) and len(cells) > 1:
                    continue  # separator row
                rows.append(cells)
            if len(rows) >= 2:
                tables.append(rows)
            buf = []
    return tables


def find_table(tables: list[list[list[str]]], *header_terms: str) -> list[list[str]] | None:
    for rows in tables:
        header = norm(" ".join(rows[0]))
        if all(t in header for t in header_terms):
            return rows
    return None


def column_index(header: list[str], term: str) -> int | None:
    """Index of the first header cell containing this term.

    Columns are located by their heading, not by position, so a block that carries an
    extra column - B1's Pair - cannot shift the cells every other check reads.
    """
    return next((j for j, name in enumerate(header) if term in norm(name)), None)


def cell(row: list[str], col: int | None) -> str:
    return row[col] if col is not None and col < len(row) else ""


def schema_for(block: str) -> str:
    """The column list a writer has to match, quoted back to them in the finding."""
    if block == "B1":
        return "# / Pair / Dir / Query (paste as-is) / Where to run it / What a hit would mean"
    return "# / Dir / Query (paste as-is) / Where to run it / What a hit would mean"


def split_variants(cellText: str) -> list[str]:
    """Variant spellings as the writer separated them: comma, semicolon or slash.

    Only the comma was read before, so a term map written with slashes counted as one
    variant per row and MISSING_VARIANTS fired on a table that had spelled every
    variant out. A fragment of one character, or a written-out "none", is not a variant:
    splitting "n/a" must not count as two.
    """
    parts = [p.strip() for p in re.split(r"[,;/]", cellText)]
    return [p for p in parts if len(p) > 1 and p.lower() not in {"na", "none", "tbd", "n a"}]


def check_b0(lines: list[str], text: str, findings: list[tuple[str, str]]) -> None:
    body = " ".join(lines)
    # Stop the match at the full stop: reaching across it let a bare 'or' in the scope
    # line ("UK or US", "12 or more staff") stand in for a direction never named.
    if not re.search(r"\bwhether\b[^.\n]{0,200},\s*(?:or|versus|vs\.?)\b", body, re.I):
        findings.append((
            "NO_TWO_DIRECTION",
            "B0: no 'Whether to A, or to B' sentence naming both directions in one sentence. "
            "Write one, comma and all: \"Whether to adopt the supplier's assay for the primary "
            "readout, or to keep the in-house method and spend the same time on a validation run.\"",
        ))
    if "scope" not in body.lower() and "SCOPE UNSET" not in text:
        findings.append((
            "SCOPE_UNDECLARED",
            "B0: scope is neither stated nor marked SCOPE UNSET; add a 'Scope:' line giving the "
            "decision's time horizon, the setting (field, market or jurisdiction, organisation "
            "size) and what happens if it is wrong - or write SCOPE UNSET if the user did not say",
        ))


def check_banner(text: str, findings: list[tuple[str, str]]) -> str | None:
    """Return the contamination banner if it is correctly placed; flag it if it is buried."""
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    stripped_first = first.lstrip("#*> ").strip()
    if stripped_first.upper().startswith("CONTAMINATED"):
        return stripped_first
    if re.search(r"\bCONTAMINATED\b", text):
        findings.append((
            "BANNER_MISPLACED",
            "the word CONTAMINATED appears in the pack but not as its first line; move the banner "
            "line to the very top of the file, above the title and any preamble, so nobody reads "
            "the pack without it",
        ))
    return None


def venue_residue(nv: str, allowlist: list[str]) -> str | None:
    """Strip every catalogued name out of a normalised venue cell.

    Returns what is left over, or None if the cell names nothing in the catalogue.
    Longest entries go first so 'Google Scholar' is removed whole rather than leaving
    'scholar' behind for the caller to read as an invented outlet.
    """
    stripped = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", nv)
    stripped = re.sub(r"(?<![a-z0-9])r/[a-z0-9_]+", " ", stripped)  # a subreddit is not a new outlet
    stripped = re.sub(r"['’]s(?![a-z0-9])", "", stripped)  # "the FTC's cases" is the FTC's
    hit = False
    for entry in sorted(allowlist, key=len, reverse=True):
        rx = r"(?<![a-z0-9])" + re.escape(entry) + r"(?![a-z0-9])"
        if re.search(rx, stripped):
            hit = True
            stripped = re.sub(rx, " ", stripped)
    return stripped if hit else None


def names_another_outlet(word: str, venue: str) -> bool:
    """Does this leftover word build a different outlet, or just say what you read there?

    A hand-listed set of allowed leftovers cannot answer that: every ordinary noun a
    working professional types beside a venue - `preprints`, `statistics`, `assessment
    reports`, `value for money reports` - would have to be on it, and the ones that are
    not get the writer told they invented a venue they named correctly. So the question
    is asked about the word instead.

    An outlet is a proper name. Two things say a leftover is one: it is a word that
    builds a named body or publication by itself (`Institute`, `Journal`, `Quarterly`),
    or the writer capitalised it mid-cell, which is what nobody does to `preprints` and
    everybody does to `Salary Reports`. A capital on the cell's first word is sentence
    case and says nothing, so it is not read.
    """
    if word in INSTITUTION_WORDS:
        return True
    body = venue.strip()
    first = re.search(r"[A-Za-z0-9]", body)
    first_pos = first.start() if first else 0
    for m in re.finditer(r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])", body, re.I):
        if m.start() != first_pos and m.group()[0].isupper():
            return True
    return False


def check_venue(block: str, i: int, venue: str, allowlist: list[str], generic: list[str],
                findings: list[tuple[str, str]]) -> bool:
    """Return True if this row counted as an unconfirmed [VERIFY] venue."""
    vlow = venue.lower()
    if "[verify]" in vlow:
        if not re.search(r"\[verify\]\s*\S", venue, re.I) and not re.search(r"\S\s*\[verify\]", venue, re.I):
            findings.append((
                "BARE_VERIFY",
                f"{block} row {i}: [VERIFY] with no candidate venue name beside it; write the name "
                "you mean after it - '[VERIFY] Logistics UK' - so the user knows what to confirm. "
                "A bare [VERIFY] names no source at all",
            ))
        return True
    nv = norm(venue)
    if any(term_hit(g, nv) for g in generic):
        findings.append((
            "GENERIC_VENUE",
            f"{block} row {i}: '{venue.strip()}' is a category, not a venue; name the specific outlet, "
            "association, forum or docket, not the category",
        ))
        return False
    residue = venue_residue(nv, allowlist)
    if residue is None:
        findings.append((
            "UNVERIFIED_VENUE",
            f"{block} row {i}: venue '{venue.strip()}' is not in the catalogue and is not marked "
            "[VERIFY]. Either name a venue from references/where-contrary-evidence-lives.md, or - if "
            f"this really is the right outlet - write '[VERIFY] {venue.strip()}' so the user knows to "
            "confirm the name. Up to a third of a block may be [VERIFY] that way; do not retreat to a "
            "vaguer venue that happens to be listed",
        ))
        return False
    extra = [w for w in re.split(r"[^a-z0-9]+", residue)
             if len(w) > 1 and not w.isdigit() and w not in VENUE_DECORATION
             and names_another_outlet(w, venue)]
    if extra:
        findings.append((
            "UNVERIFIED_VENUE",
            f"{block} row {i}: venue '{venue.strip()}' reads as a different outlet built around a "
            f"catalogued name ({', '.join(extra)}); an invented outlet that happens to contain a real "
            "name is still invented. If you meant the catalogued venue, name it as the catalogue does "
            "and say what you will read there in lower case ('Glassdoor reviews'); if you mean a "
            f"separate body, mark it '[VERIFY] {venue.strip()}'",
        ))
    return False


def check_mirror_pair(label: str, i: int, j: int, dirs: list[str], queries: list[str],
                      rows: list[int], findings: list[tuple[str, str]]) -> None:
    """Test one declared pair, reporting the first way it is not a mirror.

    A mirror is one claim asked both ways: same subject, same measure, opposite
    direction. So the pair is read as that shape rather than scored for word overlap -
    the direction words are located and required to point opposite ways, and the
    subject left underneath them is required to be the same question on both sides.
    What the pair shares with the rest of the block is irrelevant to that: two pairs
    may both measure organic traffic, and each is still a mirror or not on its own.

    One finding per pair: the tests below are symptoms of the same condition, and
    repeating the same two row numbers four times tells the writer nothing more about
    what to do with them.
    """
    if {dirs[i], dirs[j]} != {"A", "B"}:
        findings.append((
            "PAIR_NOT_MIRROR",
            f"B1 rows {rows[i]} and {rows[j]} are paired as '{label}' but their Dir letters are "
            f"'{dirs[i]}' and '{dirs[j]}'; a mirror is one A row and one B row",
        ))
        return
    frames = (frame_of(queries[i]), frame_of(queries[j]))
    if frames[0] and frames[0] == frames[1]:
        findings.append((
            "PAIR_NOT_MIRROR",
            f"B1 rows {rows[i]} and {rows[j]} are paired as '{label}' but both queries are "
            f"{frames[0]}-framed; one result could satisfy both, so the pair mirrors nothing",
        ))
        return
    if bool(frames[0]) != bool(frames[1]):
        framed, flat = (i, j) if frames[0] else (j, i)
        findings.append((
            "PAIR_NOT_MIRROR",
            f"B1 row {rows[framed]} is {frame_of(queries[framed])}-framed and its mirror row "
            f"{rows[flat]} is not framed the other way; a leading query is not balanced by a "
            "neutral one, because the corpus decides which way a neutral query lands",
        ))
        return
    # The wording may declare no side and the row still point one way - 'organic traffic
    # increased' against 'organic traffic dropped'. Where both rows point the same way,
    # one result answers both, whatever the Dir letters say.
    # A measure both rows quote identically ("failure rate", "revenue growth") is named,
    # not claimed, so its words are read as subject on both sides rather than as two
    # rows pointing the same way. That only applies where the two rows differ somewhere
    # else: if everything one row asks for the other asks for too, the pair states no
    # opposition at all, and the shared phrase is the only claim either row makes.
    req_i, req_j = required_tokens(queries[i]), required_tokens(queries[j])
    named = (shared_measure_tokens(queries[i], queries[j])
             if (req_i - req_j) and (req_j - req_i) else frozenset())
    dir_i = direction_markers(queries[i], named)[0]
    dir_j = direction_markers(queries[j], named)[0]
    if dir_i is not None and dir_i == dir_j:
        way = "the thing worked" if dir_i == "up" else "the thing did not work"
        findings.append((
            "PAIR_NOT_MIRROR",
            f"B1 rows {rows[i]} and {rows[j]} are paired as '{label}' but both queries claim {way}; "
            "one result could satisfy both, so the pair mirrors nothing. Invert the claim on one "
            "side rather than restating it",
        ))
        return
    # What is left once the direction is stripped off is the subject and the measure.
    # A mirror inverts the direction and changes nothing else, so the two subjects have
    # to be the same question: enough in common to be about one thing, and neither row
    # naming something its partner never asks about. Two rows that each introduce their
    # own measure are two searches with opposite words on them, not a mirror - one
    # result can report a gain on the first and a loss on the second.
    subj_i, subj_j = subject_tokens(queries[i], named), subject_tokens(queries[j], named)
    if len(subj_i & subj_j) < MIN_SHARED_TERMS:
        findings.append((
            "PAIR_NOT_MIRROR",
            f"B1 rows {rows[i]} and {rows[j]} are paired as '{label}' but do not ask about the same "
            f"thing: once the direction words are taken off, a mirror still shares at least "
            f"{MIN_SHARED_TERMS} subject terms with its partner. Name the same subject and the same "
            "measure on both sides, so that one result cannot satisfy both rows",
        ))
        return
    only_i, only_j = sorted(subj_i - subj_j), sorted(subj_j - subj_i)
    if only_i and only_j:
        # One leftover word on each side is the shape of a direction word this checker
        # does not read, as well as the shape of two different measures. It cannot tell
        # them apart, so it names both repairs rather than only the one it guessed at.
        hint = ""
        if len(only_i) == 1 and len(only_j) == 1:
            hint = (f" If '{only_i[0]}' and '{only_j[0]}' are the direction rather than the measure, "
                    "this check does not read them as opposites: say it in words it does - "
                    "increased/declined, rose/fell, on budget/cost overrun, made permanent/abandoned.")
        findings.append((
            "PAIR_NOT_MIRROR",
            f"B1 rows {rows[i]} and {rows[j]} are paired as '{label}' but each asks about something "
            f"its partner never asks about (row {rows[i]}: {', '.join(only_i)}; row {rows[j]}: "
            f"{', '.join(only_j)}); with a different measure on each side one result can report a "
            "gain on the first and a loss on the second. A mirror inverts the direction and changes "
            "nothing else: same subject, same measure, opposite direction." + hint,
        ))


def check_b1_pairing(dirs: list[str], queries: list[str], rows: list[int],
                     pairs: list[str], has_pair_col: bool,
                     findings: list[tuple[str, str]]) -> None:
    """Enforce mirroring row by row, not block-wide.

    Counting affirmative queries against mirrored ones is arithmetic, not symmetry:
    three unrelated affirmative rows and three unrelated negative ones balance on
    count while nothing in the block is actually paired. So B1 declares its pairs in
    a Pair column, and a declared pair has to read as a mirror - opposite direction
    letters, opposite framing wherever the wording declares one, and the same subject
    and measure asked from both sides with only the direction reversed.
    """
    if not has_pair_col:
        findings.append((
            "UNMIRRORED",
            "B1: query table has no 'Pair' column; add one between # and Dir, and give the two "
            "rows of each mirror the same short label (P1, P2, P3). Without declared pairs the "
            "block balances on count while nothing in it is paired",
        ))
    else:
        groups: dict[str, list[int]] = {}
        for i, label in enumerate(pairs):
            key = norm(label)
            if not key:
                findings.append((
                    "UNMIRRORED",
                    f"B1 row {rows[i]}: Pair is empty; name the row this one mirrors",
                ))
                continue
            groups.setdefault(key, []).append(i)
        for key, idx in groups.items():
            label = pairs[idx[0]].strip() or key  # quote the label as the pack wrote it
            if len(idx) != 2:
                where = ", ".join(str(rows[i]) for i in idx)
                findings.append((
                    "UNMIRRORED",
                    f"B1: pair '{label}' is on {len(idx)} row(s) ({where}); a mirror is exactly two "
                    "rows, one for each direction",
                ))
                continue
            check_mirror_pair(label, idx[0], idx[1], dirs, queries, rows, findings)
    # A and B are positional - A is whichever direction B0 named first - so neither
    # letter can be tied to a frame. What cannot be true is one frame carrying both
    # letters: two rows worded the same way cannot point in opposite directions.
    for frame, patterns, other in (
        ("affirmative-framed", LEADING_PATTERNS, MIRROR_PATTERNS),
        ("negative-framed", MIRROR_PATTERNS, LEADING_PATTERNS),
    ):
        by_dir: dict[str, list[int]] = {}
        for i, d in enumerate(dirs):
            if d not in ("A", "B"):
                continue
            if pattern_hit(queries[i], patterns) and not pattern_hit(queries[i], other):
                by_dir.setdefault(d, []).append(rows[i])
        if len(by_dir) > 1:
            a_rows = ", ".join(str(r) for r in by_dir["A"])
            b_rows = ", ".join(str(r) for r in by_dir["B"])
            findings.append((
                "DIR_CONTENT_MISMATCH",
                f"B1: row(s) {a_rows} labelled A and row(s) {b_rows} labelled B are all "
                f"{frame}; rows framed the same way cannot support opposite directions, so "
                "one set of letters contradicts its query text. Reword one set to ask the "
                "other direction - 'benefits of' becomes 'drawbacks of', 'why X works' becomes "
                "'why X fails' - rather than changing the letter over a query that has not moved",
            ))


def check_b2_variants(tables: list[list[list[str]]], findings: list[tuple[str, str]]) -> None:
    vocab = find_table(tables, "your term", "their term", "variants")
    if vocab is None:
        findings.append((
            "MISSING_VARIANTS",
            "B2: vocabulary table has no 'Variants to spell out' column; truncation does not work in "
            "general web search, so plural, participle and US/UK spellings must be written out",
        ))
        return
    header = [norm(c) for c in vocab[0]]
    col = next((j for j, c in enumerate(header) if "variant" in c), None)
    if col is None:
        return
    filled = 0
    for row in vocab[1:]:
        if col < len(row) and len(split_variants(row[col])) >= 2:
            filled += 1
    if filled < MIN_VARIANT_ROWS:
        findings.append((
            "MISSING_VARIANTS",
            f"B2: {filled} vocabulary rows carry two or more spelled-out variants, needs "
            f"{MIN_VARIANT_ROWS}. Write them out separated by commas, slashes or semicolons - "
            "'optimise, optimize, optimisation, optimizing' - because the engine will not expand "
            "'optimis*' for you",
        ))


def check(pack_path: Path, allowlist: list[str], generic: list[str]) -> tuple[list[tuple[str, str]], str | None]:
    if pack_path.is_dir():
        raise PackError(f"pack file {pack_path} is a directory, not a markdown file")
    if not pack_path.is_file():
        raise PackError(f"pack file not found: {pack_path}")
    text = read_text_or_fail(pack_path, "pack file")
    if not text.strip():
        raise PackError(f"pack file is empty: {pack_path}")

    sections = split_sections(text)
    findings: list[tuple[str, str]] = []
    seen_queries: dict[str, str] = {}
    banner = check_banner(text, findings)

    if not any(b in sections for b in REQUIRED_BLOCKS):
        raise PackError(
            f"{pack_path} contains none of the required block headings (## B0 .. ## B7); "
            "this does not look like a Disconfirming Search Pack. Check the path, and check "
            "that each block is a level-2 heading beginning with its code - "
            "'## B0 Question' through '## B7 Stop conditions'. A bold label is not a heading"
        )

    for block in REQUIRED_BLOCKS:
        if block not in sections:
            findings.append((
                "MISSING_BLOCK",
                f"{block}: required block heading absent; add the level-2 heading "
                f"'{BLOCK_HEADINGS[block]}' and the block under it. A bold label is not a heading",
            ))

    for block in REQUIRED_BLOCKS:
        if block not in sections:
            continue
        lines = sections[block]
        tables = parse_tables(lines)
        qtable = find_table(tables, "dir", "query")

        if block == "B0":
            check_b0(lines, text, findings)

        if block in MIN_QUERY_ROWS:
            if qtable is None:
                findings.append((
                    "TOO_FEW_ROWS",
                    f"{block}: no query table found; add a markdown pipe table with the columns "
                    f"{schema_for(block)}, and {MIN_QUERY_ROWS[block]} or more rows under it",
                ))
                continue
            data = qtable[1:]
            need = MIN_QUERY_ROWS[block]
            if len(data) < need:
                findings.append((
                    "TOO_FEW_ROWS",
                    f"{block}: {len(data)} query rows, needs {need}; write {need - len(data)} more. "
                    "The minimum is what this block adds up to, not a target - below it the block "
                    "is a hole, not a saving",
                ))

            header = qtable[0]
            cols = {name: column_index(header, term) for name, term in
                    (("dir", "dir"), ("query", "query"), ("venue", "where"),
                     ("meaning", "mean"), ("pair", "pair"))}
            absent = [name for name in ("dir", "query", "venue", "meaning") if cols[name] is None]
            if absent:
                findings.append((
                    "EMPTY_CELL",
                    f"{block}: query table has no {', '.join(absent)} column; the columns of the "
                    f"{block} schema are {schema_for(block)}",
                ))
            need_cols = max([c for c in cols.values() if c is not None], default=0) + 1

            dirs: list[str] = []
            queries: list[str] = []
            rownums: list[int] = []
            pairs: list[str] = []
            verify_count = 0
            for i, row in enumerate(data, start=1):
                if len(row) < need_cols:
                    findings.append((
                        "EMPTY_CELL",
                        f"{block} row {i}: needs {need_cols} columns, found {len(row)}; the columns of "
                        f"the {block} schema are {schema_for(block)}. A pipe inside a query needs "
                        "escaping as \\| or the row loses a column",
                    ))
                    continue
                raw_dir = cell(row, cols["dir"])
                direction = raw_dir.strip().upper()
                query, venue = cell(row, cols["query"]), cell(row, cols["venue"])
                meaning = cell(row, cols["meaning"])
                dirs.append(direction)
                queries.append(query)
                rownums.append(i)
                pairs.append(cell(row, cols["pair"]))
                if direction not in VALID_DIRS:
                    findings.append((
                        "BAD_DIR",
                        f"{block} row {i}: Dir '{raw_dir}' not one of A, B, BASE. A is the first "
                        "direction B0 named and B the second; BASE is a direction-neutral base-rate row",
                    ))
                for label, value in (("Query", query), ("Where to run it", venue), ("What a hit would mean", meaning)):
                    if not value.strip():
                        findings.append(("EMPTY_CELL", f"{block} row {i}: {label} is empty"))
                nq = dupe_key(query)
                if nq and nq in seen_queries:
                    findings.append((
                        "DUPLICATE_QUERY",
                        f"{block} row {i}: query repeats {seen_queries[nq]}; the same search twice "
                        "returns the same corpus twice. Change the terms, the operators or the "
                        "venue so this row can return something the other cannot, or drop it",
                    ))
                elif nq:
                    seen_queries[nq] = f"{block} row {i}"
                if venue.strip():
                    if check_venue(block, i, venue, allowlist, generic, findings):
                        verify_count += 1

            if data and verify_count > max(1, len(data) // 3):
                findings.append((
                    "VERIFY_OVERUSE",
                    f"{block}: {verify_count} of {len(data)} venues are [VERIFY]; at most one third may be "
                    "unconfirmed, otherwise the pack names no findable source. Confirm the names you can, "
                    "or name a general engine in the venue cell and pin the outlet inside the query with "
                    "site: (site:legifrance.gouv.fr), which keeps the source named and findable",
                ))

            if block == "B1":
                a, b = dirs.count("A"), dirs.count("B")
                # Every row is paired with one row on the other side, so the two counts
                # come out equal; anything else leaves a row with nothing to mirror it.
                if a < 3 or b < 3 or a != b:
                    findings.append((
                        "IMBALANCE",
                        f"B1: {a} A-side and {b} B-side rows; needs at least 3 each, one A for every B. "
                        "Add the missing rows as mirrors of the rows already there - same subject, same "
                        "measure, opposite direction - rather than as new questions",
                    ))
                check_b1_pairing(dirs, queries, rownums, pairs, cols["pair"] is not None, findings)
            else:
                leading = [(rownums[j], q) for j, q in enumerate(queries)
                           if pattern_hit(q, LEADING_PATTERNS)]
                if leading and not any(pattern_hit(q, MIRROR_PATTERNS) for q in queries):
                    for rn, q in leading:
                        findings.append((
                            "LEADING_QUERY",
                            f"{block} row {rn}: leading query '{q.strip()}' has no mirrored query "
                            f"in the same block; add a row in {block} asking the same thing the other way "
                            "(risks of, drawbacks of, why it fails, criticism of), or reword this one so "
                            "it does not name the answer it wants",
                        ))

            if block == "B5":
                off = [d for d in dirs if d != "BASE"]
                if off:
                    bad_rows = ", ".join(str(rownums[j]) for j, d in enumerate(dirs) if d != "BASE")
                    findings.append((
                        "BASE_NOT_BASE",
                        f"B5: row(s) {bad_rows} are not Dir=BASE. B5 asks how often this works in "
                        "general, for people like us - not whether it can work. Set Dir to BASE and "
                        "reword the row as a denominator question, or move it to the block whose "
                        "direction it argues",
                    ))

        if block == "B2":
            vocab = find_table(tables, "your term", "their term")
            if vocab is None:
                findings.append((
                    "TOO_FEW_ROWS",
                    "B2: no vocabulary table found; add a term map with the columns Your term / "
                    f"Their term / Variants to spell out / Why the term differs, and {MIN_VOCAB_ROWS} "
                    "or more rows, above the B2 query table",
                ))
            elif len(vocab) - 1 < MIN_VOCAB_ROWS:
                findings.append((
                    "TOO_FEW_ROWS",
                    f"B2: {len(vocab) - 1} vocabulary rows, needs {MIN_VOCAB_ROWS}; add the term used by "
                    "critics, by whoever has to comply with it or pay for it, by the team or vendor it "
                    "displaces, and by the field that named the mechanism first",
                ))
            check_b2_variants(tables, findings)

        if block == "B4":
            fields = [ln for ln in lines if re.match(r"^\s*-\s*Field:\s*\S", ln)]
            if len(fields) < MIN_FIELD_LINES:
                findings.append((
                    "MISSING_FIELD_LINE",
                    f"B4: {len(fields)} '- Field:' lines, needs {MIN_FIELD_LINES}; write each on its "
                    "own line in the form '- Field: NAME - what it calls this and what it found', "
                    "naming a field that studies the same mechanism under a different name",
                ))

        if block == "B6":
            body = norm(" ".join(lines)).replace("**", "")
            if EMBARRASSMENT_Q not in body:
                findings.append((
                    "MISSING_EMBARRASSMENT_Q",
                    "B6: the literal embarrassment question is absent or reworded; write it in these "
                    "words, on its own line above the rows: \"Who would be embarrassed if this were "
                    "true, and what have they published?\" - 'might disagree' does not select parties "
                    "with a filed, dated record",
                ))

        if block == "B7":
            stop = find_table(tables, "what i would have to find")
            if stop is None:
                findings.append((
                    "TOO_FEW_ROWS",
                    "B7: no stop-condition table found; add a table with the columns What I would have "
                    f"to find / Where it would have to come from / What I would then do, and "
                    f"{MIN_STOP_ROWS} or more rows, written before any searching",
                ))
            elif len(stop) - 1 < MIN_STOP_ROWS:
                findings.append((
                    "TOO_FEW_ROWS",
                    f"B7: {len(stop) - 1} stop conditions, needs {MIN_STOP_ROWS}; name one finding that "
                    "would stop the change and one that would settle it, each with the venue it would "
                    "have to come from",
                ))

    return findings, banner


def render(pack_path: Path, findings: list[tuple[str, str]], banner: str | None) -> str:
    head = f"Disconfirming Search Pack check: {pack_path}"
    lines = [head]
    if banner:
        lines.append(f"[CONTAMINATED] {banner}")
        lines.append("This pack was written after a position was on screen. Ship the banner with it; "
                     "deleting the banner is not a fix.")
    if not findings:
        lines.append("PASS - 0 findings.")
        return "\n".join(lines) + "\n"
    lines.append(f"FAIL - {len(findings)} finding(s).")
    lines.append("")
    for code, msg in findings:
        lines.append(f"[{code}] {msg}")
    lines.append("")
    return "\n".join(lines)


EXPECTED_BAD_CODES = {
    "MISSING_BLOCK", "TOO_FEW_ROWS", "IMBALANCE", "DUPLICATE_QUERY",
    "LEADING_QUERY", "UNVERIFIED_VENUE", "MISSING_EMBARRASSMENT_Q",
    "UNMIRRORED", "DIR_CONTENT_MISMATCH", "GENERIC_VENUE",
    "NO_TWO_DIRECTION", "SCOPE_UNDECLARED", "MISSING_VARIANTS",
}

EXPECTED_EVASIVE_CODES = {
    "PAIR_NOT_MIRROR", "DIR_CONTENT_MISMATCH", "VERIFY_OVERUSE", "GENERIC_VENUE", "BARE_VERIFY",
}

# The pack that balances on every number and mirrors nothing: three affirmative rows,
# three negative ones, three A letters, three B letters, a Pair label on every row, and
# no pair whose two queries ask about the same thing. Counting cannot see this.
EXPECTED_UNPAIRED_CODES = {"PAIR_NOT_MIRROR"}

# Both directions of the mirror test, on the pair rather than on a whole pack, so that
# a change to it has to keep honest pairs passing and dishonest ones failing at once.
# The first group is the over-rejection this check was rebuilt to end: a mirror stays a
# mirror however many other pairs in the block name the same topic or the same measure,
# so nothing here depends on what the rest of the block says. The second group is what
# the check exists for, and every entry in it fails for its own reason.
PAIR_CASES: list[tuple[bool, str, str, str]] = [
    (False, "same measure both ways, named by another pair too",
     '"site migration" "organic traffic" increased',
     '"site migration" "organic traffic" dropped'),
    (False, "direction written as a phrase, not a word",
     '"ERP implementation" "on budget" public sector',
     '"ERP implementation" "cost overrun" public sector'),
    (False, "one side lists its failure phrasings under OR",
     'supplier assay "passed validation" interlaboratory',
     'supplier assay "failed validation" OR "lot-to-lot variability" interlaboratory'),
    (False, "the direction carried by a negation",
     '"site migration" "organic traffic" recovered',
     '"site migration" "organic traffic" "never recovered"'),
    (False, "a qualifier on one side only",
     '"design system" adoption "still in use" after two years',
     '"design system" adoption abandoned'),
    (False, "the measure is named with a direction word inside it",
     '"ERP rollout" "failure rate" fell public sector',
     '"ERP rollout" "failure rate" climbed public sector'),
    (False, "the direction carried by a comparative with no fixed polarity",
     '"supplier switch" "lead time" shorter',
     '"supplier switch" "lead time" longer'),
    (False, "a comparative that scales the measure rather than the verdict",
     '"student laptops" "attainment gap" narrowed',
     '"student laptops" "attainment gap" widened'),
    (False, "a measure noun that is not a direction word",
     '"price increase" churn unchanged',
     '"price increase" churn rose'),
    (True, "each side names its own measure",
     "benefits of a four-day week for graduate recruitment",
     "drawbacks of a four-day week for payroll configuration"),
    (True, "the shared measure excluded rather than asked about",
     '"site migration" "organic traffic" increased',
     '"site migration" checkout conversion -"organic traffic"'),
    (True, "both rows claim the same direction in quiet words",
     '"site migration" "organic traffic" increased',
     '"site migration" "organic traffic" rose'),
    (True, "two unrelated questions with opposite words on them",
     "reasons to shorten the week for client retention",
     "problems with shift handover under compressed hours"),
    (True, "the differing measure quoted together with its direction word",
     '"four-day week" "recruitment benefits"',
     '"four-day week" "payroll drawbacks"'),
    (True, "one direction word, two different measures quoted around it",
     '"four-day week" "productivity gains"',
     '"four-day week" "payroll gains"'),
    (True, "one comparative, two different measures under it",
     '"four-day week" adoption higher among small firms',
     '"four-day week" absence higher among small firms'),
    (True, "one row asks for everything the other does, and nothing else",
     '"revenue growth" strong "price increase"',
     '"revenue growth" strong "price increase" across segments'),
    (True, "a degree word scaling one claim rather than inverting it",
     '"traffic loss" severe "site migration"',
     '"traffic loss" catastrophic "site migration"'),
    (True, "both rows worded to name the answer they want",
     'benefits of "open plan office" for collaboration',
     'advantages of "open plan office" for collaboration'),
    (True, "a leading query with a neutral partner rather than an inverted one",
     'benefits of "warehouse automation" for throughput',
     '"warehouse automation" throughput 2025 vendor'),
    # Mirrors written in the ordinary words of a working professional rather than in the
    # checker's first vocabulary. Each of these was rejected as "two different measures"
    # because the direction word itself was the leftover the two rows did not share.
    (False, "the movement named by an everyday business verb",
     '"four-day week" revenue climbed',
     '"four-day week" revenue slipped'),
    (False, "the thing promised, and the thing not delivered",
     'outsourcing payroll "cost savings" realised',
     'outsourcing payroll "cost savings" "did not materialise"'),
    (False, "an antonym adjective whose good side depends on the measure",
     '"metered paywall" "subscriber growth" strong',
     '"metered paywall" "subscriber growth" weak'),
    (False, "a claim about the size of a claim",
     '"new reporting rule" compliance cost overstated',
     '"new reporting rule" compliance cost understated'),
    (False, "quality moving each way in words a lab would use",
     '"warehouse automation" "picking accuracy" improved',
     '"warehouse automation" "picking accuracy" deteriorated'),
    # The three exemplar pairs SKILL.md promises will pass first time. If one of them
    # stops passing, the instruction is wrong and the writer following it is stranded.
    (False, "SKILL.md exemplar: increased against declined",
     '"four-day week" productivity increased',
     '"four-day week" productivity declined'),
    (False, "SKILL.md exemplar: on budget against cost overrun",
     '"ERP rollout" "on budget"',
     '"ERP rollout" "cost overrun"'),
    (False, "SKILL.md exemplar: made permanent against returned to five days",
     '"four-day week" pilot "made permanent"',
     '"four-day week" pilot "returned to five days"'),
]

# Venue cells in both directions. The left column is what a writer types when they have
# named the right venue - the outlet plus the thing they will read there. The right
# column is what the check exists to stop: a category noun, or a name invented around a
# catalogued one. Every entry in the first list was rejected before the second group of
# VENUE_DECORATION existed, which is the failure this pairing is here to keep out.
VENUE_CASES: list[tuple[bool, str]] = [
    (False, "Glassdoor reviews"),
    (False, "SEC EDGAR filings"),
    (False, "Companies House filings"),
    (False, "CourtListener dockets"),
    (False, "PubMed abstracts"),
    (False, "Hacker News comments"),
    (False, "Advertising Standards Authority rulings"),
    (False, "Government Accountability Office reports"),
    (False, "Acas guidance"),
    (False, "the FTC's cases and proceedings"),
    (False, "Reddit r/logistics"),
    (False, "Google Scholar (advanced search)"),
    (False, "SEC EDGAR 10-K filings"),
    (False, "the Moz and Ahrefs blogs"),
    (False, "PubMed and Cochrane Library"),
    (False, "[VERIFY] Logistics UK"),
    (True, "trade press"),
    (True, "conference proceedings"),
    (True, "analyst reports"),
    (True, "design blogs"),
    (True, "Bing Institute Review of Working Time"),
    (True, "the Google Institute for Working Time Studies"),
    (True, "Glassdoor Salary Reports"),
    (True, "Journal of Warehouse Ergonomics"),
    (True, "[VERIFY]"),
    # A second corpus, written without looking at VENUE_DECORATION, because a list of
    # allowed leftover words passes any test built from the same list. Every cell on the
    # left was rejected as an invented outlet while naming its venue correctly; every
    # cell on the right builds a body or a publication that does not exist.
    (False, "arXiv preprints"),
    (False, "SSRN working papers"),
    (False, "Nielsen Norman Group articles"),
    (False, "SEC EDGAR risk factors"),
    (False, "Recruiter magazine"),
    (False, "Companies House accounts"),
    (False, "National Audit Office value for money reports"),
    (False, "Cochrane Library systematic reviews"),
    (False, "the Moz forum"),
    (False, "LinkedIn posts by former employees"),
    (False, "Health and Safety Executive statistics"),
    (False, "European Medicines Agency assessment reports"),
    (True, "the Reddit Institute of Logistics Studies"),
    (True, "Glassdoor Wage Transparency Index"),
    (True, "Google Centre for Retail Analytics"),
    (True, "Ahrefs Quarterly Migration Review"),
    (True, "the OSHA Bulletin of Warehouse Ergonomics"),
    # Lower case throughout, so only the institution word says this is another body.
    (True, "the PubMed journal of shift work"),
    (True, "the Glassdoor institute of pay research"),
]


def _verify_fixture(path: Path, expected: set[str], label: str, allowlist: list[str],
                    generic: list[str]) -> bool:
    found, _ = check(path, allowlist, generic)
    codes = {c for c, _ in found}
    if codes == expected:
        print(f"VERIFY: {label} fixture produced exactly the {len(expected)} documented codes - OK")
        return True
    print(
        f"VERIFY FAIL: {label} fixture code set mismatch.\n"
        f"  missing: {sorted(expected - codes) or 'none'}\n"
        f"  unexpected: {sorted(codes - expected) or 'none'}",
        file=sys.stderr,
    )
    for code, msg in found:
        print(f"  [{code}] {msg}", file=sys.stderr)
    return False


def _verify_pairs() -> bool:
    """Run PAIR_CASES through the mirror test in both directions."""
    ok = True
    for expect_finding, label, query_a, query_b in PAIR_CASES:
        found: list[tuple[str, str]] = []
        check_mirror_pair("P1", 0, 1, ["A", "B"], [query_a, query_b], [1, 2], found)
        if bool(found) == expect_finding:
            continue
        ok = False
        wanted = "PAIR_NOT_MIRROR" if expect_finding else "no finding"
        got = found[0][1] if found else "no finding"
        print(f"VERIFY FAIL: mirror pair '{label}' should have produced {wanted}.\n"
              f"  A: {query_a}\n  B: {query_b}\n  got: {got}", file=sys.stderr)
    if ok:
        passes = sum(1 for c in PAIR_CASES if not c[0])
        catches = len(PAIR_CASES) - passes
        print(f"VERIFY: mirror test passed {passes} honest pairs and caught {catches} "
              "broken ones - OK")
    return ok


# Variant cells in both directions: how a term map is punctuated must not decide whether
# its variants count, and a cell that spells nothing out must not be rescued by its
# punctuation.
VARIANT_CASES: list[tuple[bool, str]] = [
    (True, "optimise, optimize, optimisation, optimizing"),
    (True, "deindexed / de-indexed / deindexing"),
    (True, "four day week; 4-day week; four-day working week"),
    (True, "non-specific, nonspecific"),
    (False, "optimis*"),
    (False, "n/a"),
    (False, "none"),
    (False, "write-off"),
]


# The banner placement SKILL.md Step 1 shows worked, and the placements that are not it.
# No bundled fixture carries a banner, so this is what holds the documented three lines and
# the checker together.
BANNER_TEXT = "CONTAMINATED - a position was on screen before this pack was written. Balance is unreliable."
BANNER_CASES: list[tuple[bool, str, str]] = [
    (True, "line 1, above the title, exactly as Step 1 shows it",
     BANNER_TEXT + "\n\n# Disconfirming Search Pack - four-day week\n\n## B0 Question\n"),
    (True, "line 1 with the pack starting straight after",
     BANNER_TEXT + "\n## B0 Question\n"),
    (False, "under the title, where a reader meets the pack first",
     "# Disconfirming Search Pack\n\n" + BANNER_TEXT + "\n\n## B0 Question\n"),
    (False, "buried in the preamble",
     "# Pack\n\nSome preamble. " + BANNER_TEXT + "\n\n## B0 Question\n"),
]


def _verify_banner() -> bool:
    """The banner is accepted where Step 1 puts it, and flagged everywhere else."""
    ok = True
    for expect_accepted, label, text in BANNER_CASES:
        findings: list[tuple[str, str]] = []
        banner = check_banner(text, findings)
        accepted = banner is not None and not findings
        misplaced = any(c == "BANNER_MISPLACED" for c, _ in findings)
        if accepted == expect_accepted and (expect_accepted or misplaced):
            continue
        ok = False
        print(f"VERIFY FAIL: banner {label} should have been "
              f"{'accepted as the first line' if expect_accepted else 'flagged BANNER_MISPLACED'}",
              file=sys.stderr)
    if ok:
        good = sum(1 for c in BANNER_CASES if c[0])
        print(f"VERIFY: banner test accepted {good} packs banner-first and flagged "
              f"{len(BANNER_CASES) - good} that bury it - OK")
    return ok


def _verify_variants() -> bool:
    """A variants cell counts by what it spells out, not by how it is punctuated."""
    ok = True
    for expect_two, cellText in VARIANT_CASES:
        got_two = len(split_variants(cellText)) >= 2
        if got_two == expect_two:
            continue
        ok = False
        print(f"VERIFY FAIL: variants cell {cellText!r} should have counted as "
              f"{'two or more spelled-out variants' if expect_two else 'fewer than two'}",
              file=sys.stderr)
    if ok:
        counted = sum(1 for c in VARIANT_CASES if c[0])
        print(f"VERIFY: variant test counted {counted} spelled-out cells and rejected "
              f"{len(VARIANT_CASES) - counted} that spell nothing out - OK")
    return ok


def _verify_venues(allowlist: list[str], generic: list[str]) -> bool:
    """Run VENUE_CASES through the venue check in both directions."""
    ok = True
    for expect_finding, venue in VENUE_CASES:
        found: list[tuple[str, str]] = []
        check_venue("B3", 1, venue, allowlist, generic, found)
        if bool(found) == expect_finding:
            continue
        ok = False
        wanted = "a finding" if expect_finding else "no finding"
        got = found[0][1] if found else "no finding"
        print(f"VERIFY FAIL: venue cell '{venue}' should have produced {wanted}.\n  got: {got}",
              file=sys.stderr)
    if ok:
        passes = sum(1 for c in VENUE_CASES if not c[0])
        catches = len(VENUE_CASES) - passes
        print(f"VERIFY: venue test accepted {passes} correctly named venues and rejected "
              f"{catches} categories and invented outlets - OK")
    return ok


def run_verify(allowlist: list[str], generic: list[str]) -> int:
    ok = True
    for fixture, label in ((GOOD_FIXTURE, "good"), (SHARED_MEASURE_FIXTURE, "shared-measure")):
        clean, _ = check(fixture, allowlist, generic)
        if clean:
            ok = False
            print(f"VERIFY FAIL: {label} fixture returned {len(clean)} findings, expected 0",
                  file=sys.stderr)
            for code, msg in clean:
                print(f"  [{code}] {msg}", file=sys.stderr)
        else:
            print(f"VERIFY: {label} fixture clean (0 findings) - OK")

    ok = _verify_fixture(BAD_FIXTURE, EXPECTED_BAD_CODES, "bad", allowlist, generic) and ok
    ok = _verify_fixture(EVASIVE_FIXTURE, EXPECTED_EVASIVE_CODES, "evasive", allowlist, generic) and ok
    ok = _verify_fixture(UNPAIRED_FIXTURE, EXPECTED_UNPAIRED_CODES, "unpaired", allowlist, generic) and ok
    ok = _verify_pairs() and ok
    ok = _verify_venues(allowlist, generic) and ok
    ok = _verify_variants() and ok
    ok = _verify_banner() and ok

    # The unpaired fixture only proves the pairing check if it is caught row by row: it
    # balances on every count, so a check that compares totals returns nothing on it.
    unpaired, _ = check(UNPAIRED_FIXTURE, allowlist, generic)
    if len(unpaired) != 3:
        ok = False
        print(f"VERIFY FAIL: unpaired fixture returned {len(unpaired)} findings, expected one per "
              "declared pair (3)", file=sys.stderr)

    # The shared-measure fixture only proves the over-rejection is gone if it really does
    # reuse a measure across pairs; a pack of six unrelated pairs would pass either way.
    shared_b1 = split_sections(read_text_or_fail(SHARED_MEASURE_FIXTURE, "shared-measure fixture"))
    b1_rows = [r for t in parse_tables(shared_b1.get("B1", [])) for r in t[1:]]
    reused = {tok for tok in set().union(*[subject_tokens(r[3]) for r in b1_rows])
              if sum(tok in subject_tokens(r[3]) for r in b1_rows) * 2 > len(b1_rows)}
    if len(b1_rows) < 6 or not reused:
        ok = False
        print("VERIFY FAIL: shared-measure fixture no longer reuses a subject term across more "
              "than half its B1 rows, so it cannot show that a mirror survives it", file=sys.stderr)

    # The evasion fixtures only prove anything if the good fixture is not trivially similar.
    good_text = read_text_or_fail(GOOD_FIXTURE, "good fixture")
    if "[VERIFY]" in good_text.upper() and good_text.upper().count("[VERIFY]") > 4:
        ok = False
        print("VERIFY FAIL: good fixture leans on [VERIFY]; it must name real venues", file=sys.stderr)

    if not ok:
        print("VERIFY FAILED: SKILL.md and the checker disagree.", file=sys.stderr)
        return 1
    print("VERIFY PASSED.")
    return 0


REPORT_HEADER = "Disconfirming Search Pack check:"


def guard_report_path(out: Path, pack_path: Path) -> None:
    """Refuse a --report path that would destroy something that is not a report.

    The report is working output and re-running must be free, so overwriting a report
    this script wrote is allowed. Everything else is not: the pack itself is the one
    file in the room worth more than the report, `--report pack.md` reads it, checks it
    and then replaces 86 lines of work with a two-line PASS, and exits 0 saying so.
    Any other existing file is somebody's, so the writer is asked for a free path
    rather than being told afterwards what was lost.
    """
    try:
        same = out.resolve() == pack_path.resolve()
    except OSError:
        same = False
    if same:
        raise PackError(
            f"--report {out} is the pack file itself; writing the report there would replace the "
            "pack with the report and still exit 0. Give --report a different path - "
            "'--report ./pack-check.txt' beside the pack is what SKILL.md Step 4 uses"
        )
    if not out.exists():
        return
    if out.is_dir():
        raise PackError(f"--report {out} is a directory, not a file; give it a filename")
    try:
        head = out.read_text(encoding="utf-8", errors="replace").lstrip()[:len(REPORT_HEADER)]
    except OSError as exc:
        raise PackError(f"cannot read the existing --report file {out}: {exc}")
    if head != REPORT_HEADER:
        raise PackError(
            f"--report {out} already exists and is not a check report from this script, so writing "
            "there would overwrite it. Choose a path that is free, or delete that file first if it "
            "really is disposable - the report is working output and belongs beside the pack, "
            "'--report ./pack-check.txt'"
        )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Check a Disconfirming Search Pack for structural defects.")
    p.add_argument("pack", nargs="?", help="path to the pack markdown file")
    p.add_argument("--report", help="write the findings to this path (relative paths resolve against the current directory)")
    p.add_argument("--verify", action="store_true", help="assert the bundled fixtures behave as SKILL.md documents")
    args = p.parse_args(argv)

    try:
        allowlist, generic = load_venue_lists(VENUE_FILE)
        if args.verify:
            return run_verify(allowlist, generic)
        if not args.pack:
            print("error: give a pack file, or use --verify", file=sys.stderr)
            return 2
        pack_path = Path(args.pack).expanduser().resolve()
        findings, banner = check(pack_path, allowlist, generic)
        report = render(pack_path, findings, banner)
        print(report, end="")
        if args.report:
            out = Path(args.report).expanduser()
            guard_report_path(out, pack_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(report, encoding="utf-8")
            print(f"report written to {out}")
        return 1 if findings else 0
    except PackError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: cannot read or write file: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("error: interrupted before the check finished; no verdict was produced", file=sys.stderr)
        return 2
    except Exception as exc:  # never let a traceback masquerade as "the pack has findings"
        print(f"error: unexpected failure checking {args.pack or '--verify'}: "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
