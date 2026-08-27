#!/usr/bin/env python3
"""Audit a finished Crux Brief.

A blocklist, not a judge. It catches a fixed list of known lean idioms, numeric
and worded confidence scores, unlocated quotations, and missing or empty required
fields. A PASS means no known idiom was found. It does not mean the brief has no
lean.

Python 3.11 standard library only. No network, no third-party packages.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def die(message: str) -> None:
    """Exit 2 for usage and I/O errors, keeping exit 1 for 'the brief has findings'."""
    print(message, file=sys.stderr)
    raise SystemExit(2)


SKILL_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_CLEAN = SKILL_ROOT / "assets" / "fixture_clean.md"
FIXTURE_DIRTY = SKILL_ROOT / "assets" / "fixture_dirty.md"
FIXTURE_EMPTY = SKILL_ROOT / "assets" / "fixture_empty_fields.md"
FIXTURE_WORKED = SKILL_ROOT / "assets" / "fixture_worked_example.md"

# ---------------------------------------------------------------- rule tables

# A rule is (pattern, why), or (pattern, why, exempt_when_line_has_locator).
Rule = tuple[str, str] | tuple[str, str, bool]

# Phrases that state, imply or hedge toward a preference between the sides.
LEAN_PATTERNS: list[Rule] = [
    (r"both\s+(sides|parties|positions|views)\s+have\s+merit", "states that both sides have merit"),
    (r"(valid|fair|good)\s+points?\s+on\s+both\s+sides", "declares both sides valid"),
    (r"both\s+(sides|parties)\s+(raise|make)\s+(valid|fair|good)", "declares both sides valid"),
    (r"reasonable\s+people\s+(can|could|may|might|will)?\s*disagree", "closes with reasonable-people-disagree"),
    (r"truth\s+(is|lies)\s+(probably\s+)?somewhere\s+in\s+the\s+middle", "splits the difference"),
    (r"\bon\s+balance\b", "on balance signals a lean"),
    (r"\bi\s+(would\s+|'d\s+)?lean\s+(toward|towards)", "states a lean"),
    (r"\bmy\s+(view|read|sense|take)\s+is\b", "states the author's own view"),
    (r"\bin\s+my\s+(view|opinion|judgment|judgement)\b", "states the author's own view"),
    (r"the\s+(stronger|weaker|better|worse)\s+(case|argument|position|side)", "ranks the sides"),
    (r"the\s+more\s+(compelling|persuasive|defensible)\s+(case|argument|position|side)", "ranks the sides"),
    (r"\b(far|much|considerably|substantially)\s+more\s+(robust|compelling|persuasive|defensible|credible|rigorous)\b",
     "ranks the sides"),
    (r"has\s+the\s+better\s+of\s+(the\s+)?(this\s+)?argument", "ranks the sides"),
    (r"\bside\s+[ab]\s+is\s+(right|correct|wrong)", "declares a side right or wrong"),
    (r"weight\s+of\s+the\s+evidence\s+(favou?rs|supports|points)", "declares a winner"),
    (r"\bthe\s+right\s+(answer|call|decision)\s+(is|here\s+is)", "supplies the answer"),
    (r"\b(only|just)\s+one\s+(defensible|sensible|responsible|serious|real)\s+(course|option|answer|choice)\b",
     "supplies the answer"),
    (r"\bi\s+(would\s+|'d\s+)?side\s+with\b", "picks a side"),
    (r"ultimately[, ].{0,40}\bis\s+(right|correct)", "picks a side"),
    (r"\bit\s+depends\s*[.!]?\s*$", "ends with it depends"),
    (r"\bclearly\s+(correct|right|the\s+stronger)", "declares a winner"),
    (r"\bshould\s+(follow|trust|go\s+with)\s+the\s+numbers\b", "supplies the answer"),
    (r"\b(delay|waiting|further\s+study)\s+serves\s+(nobody|no\s+one|no-one)\b", "supplies the answer"),
    (r"\bemotional\s+rather\s+than\s+(analytical|rational|factual|evidence[- ]based)\b",
     "competence verdict on a party"),
    (r"\b(is|are|was|were)\s+(being\s+)?(irrational|unserious|hysterical|obstructive)\b",
     "competence verdict on a party"),
]

# Openings and reassurances the brief is forbidden to use.
PRAISE_PATTERNS: list[Rule] = [
    (r"(great|excellent|good|fair|interesting)\s+question", "opens with praise"),
    (r"you(\s+are|'re)\s+right\s+to\b", "opens with praise"),
    (r"(healthy|productive|constructive)\s+(disagreement|debate|tension|conflict)", "calls the disagreement healthy"),
    (r"both\s+(sides|parties)\s+(clearly\s+)?care\b", "reassures that both sides care"),
    (r"\bi\s+appreciate\b", "opens with praise"),
    (r"\bkudos\b", "opens with praise"),
]

NUMBER_WORD = r"(?:one|two|three|four|five|six|seven|eight|nine|ten)"
JUDGMENT_WORDS = r"(?:confiden\w*|likel\w*|probab\w*|chance|odds|certain\w*|unlikely)"
PERCENT_PATTERNS: list[Rule] = [
    (rf"\d{{1,3}}(?:\.\d+)?\s*%[^.\n]{{0,40}}\b{JUDGMENT_WORDS}\b", "percentage attached to a judgment"),
    (rf"\b{JUDGMENT_WORDS}\b[^.\n]{{0,40}}\d{{1,3}}(?:\.\d+)?\s*%", "percentage attached to a judgment"),
    (r"\bconfidence\s*[:=]\s*\d", "numeric confidence score"),
    (r"\b\d{1,2}\s*/\s*10\s+(?:confiden|certain|sure)", "numeric confidence score"),
    (r"\bp\s*\(\s*[a-z][^)]{0,20}\)\s*[:=]\s*0?\.\d", "numeric probability estimate"),
    (rf"\bodds\s+(?:of|are|at|on)\b[^.\n]{{0,40}}\b{NUMBER_WORD}\b", "worded odds are a judgment probability"),
    # The one shape a counted rate can produce -- "three out of ten [source: log]" -- so this
    # is the one pattern a locator on the line excuses. Every other pattern here names a
    # confidence, a hedge or an odds word, which is a judgment however well sourced the line is.
    (rf"\b{NUMBER_WORD}\s+(?:in|out\s+of)\s+ten\b", "worded odds are a judgment probability", True),
    (rf"\b(?:roughly|about|around|call\s+it)\s+{NUMBER_WORD}\s+in\s+{NUMBER_WORD}\b",
     "worded odds are a judgment probability"),
    (rf"\b(?:a\s+)?{NUMBER_WORD}[- ]in[- ]{NUMBER_WORD}\s+(?:chance|shot|likelihood)\b",
     "worded odds are a judgment probability"),
]

# A quotation is only allowed to stand if a line it sits on carries something a reader
# could go and check. These are the accepted locator forms, and they are the list in
# SKILL.md under "Locator forms". [NEEDS SOURCE] is deliberately not among them: it records
# that a source is missing, which is the opposite of somewhere a reader could go.
LOCATOR = re.compile(
    r"\[source:"
    r"|\[user summary\]"
    r"|\bmsgs?\.?\s*\d+"
    r"|\bmessage\s+\d+"
    r"|\bpp?\.\s*\d+"
    r"|\bpage\s+\d+"
    r"|\bline\s+\d+"
    r"|\b\d{1,2}:\d{2}\b"
    r"|\b\d{4}-\d{2}-\d{2}\b",
    re.IGNORECASE,
)

# The number check has one exemption the quotation check does not: a counted rate whose
# source has not been supplied is tagged [NEEDS SOURCE], which declares the gap rather than
# hiding it. A quotation may never use it — an unlocated quotation is the one hard stop.
NUMBER_EXEMPT = re.compile(rf"\[NEEDS SOURCE\]|{LOCATOR.pattern}", re.IGNORECASE)

# Every prose file in this skill soft-wraps at about 95 characters, so a long quotation
# routinely straddles a line break. The span therefore allows one newline inside the
# quotation: without it the wrapped quote is invisible to QUOTE_NO_LOCATOR and, worse, is
# left unmasked so the party's own words get reported as the author's lean. One pattern
# finds every quoted span and is_quotation decides which of them the locator rule governs,
# so the masker and the quotation check cannot drift apart.
#
# A straight mark sitting directly after a digit is a unit mark, not an opening quotation
# mark: 24" by 36", a 19" shelf, 6'2". It cannot open a span, so the run of text between
# two inch marks is never offered to the quotation check at all. That is the whole of the
# dimension exemption now, and it holds for every form -- "by", "and", "x", a bare list --
# because it is about what the mark is, not about what happens to sit between two of them.
# An earlier version tested the text instead and only ever recognised the one form its
# author had written down.
QUOTED_SPAN = re.compile(
    r'(?<![0-9])"[^"\n]{0,400}(?:\n[^"\n]{0,400})?"|“[^”\n]{0,400}(?:\n[^”\n]{0,400})?”'
)
BLOCKQUOTE = re.compile(r"^>.*$", re.MULTILINE)

# ------------------------------------------------ what makes a span a quotation
#
# The locator rule exists to stop a paraphrase being presented as somebody's verbatim
# words. That is a claim about attributed speech or text, and neither length nor word
# count is what makes it. Two things do, and either alone is enough:
#
#   1. The sentence hands the words to a speaker or a document -- a reporting verb or
#      noun, "per", "according to". `She said "I object"` claims she used those words.
#   2. The span is itself an utterance: a clause with a finite verb in it. `"I object"`,
#      `"we agreed"`, `"it's fine"` read as somebody's sentence with no verb of saying
#      anywhere near them, because a clause in quotation marks is a sentence somebody said.
#
# What is left over is a label: a short noun phrase in scare quotes or a term of art --
# "tech debt", "quick win", "the ask", "single source of truth". It attributes nothing to
# anyone and asserts nothing, so there is no verbatim claim inside it to source. Demanding
# a locator for one is how a checker gets switched off, and a checker nobody runs protects
# nobody. Note that this cuts *across* length: "I object" is two words and is caught,
# "tech debt" is two words and is not.

# Verbs and nouns that hand a span of text to a speaker or a document. Deliberately absent:
# call, name, label, term, dub, brand, the word, the phrase. Those introduce a name for
# something rather than a report of what somebody said, which is exactly the construction
# a scare quote lives in -- and they are strong enough that they also *block* a cue behind
# them, which is what NAMING_VERBS below is for.
#
# Verbs of saying are a closed class in English, so enumerating them is the right shape of
# solution -- but a short list is not the same as a closed one. Whatever is missing here is
# a quotation the checker waves through, so this list is the first place to look when a
# fabricated quote gets past it. The verbs that are missing on purpose are the ones that
# take a topic as readily as they take words -- explain, mention, observe, suggest, urge,
# emphasise, stress, repeat, echo -- because `explained "tech debt" to the board` and
# `explained "a staffing gap" as the cause` are the same shape and only the second is a
# quotation. Adding them would trade a missed quotation for a blocked scare quote, and the
# probe list below pins both directions so the trade has to be made deliberately.
REPORTING = (
    r"said|says|say|saying|told|tells|telling|tell|"
    r"wrote|writes|writing|written|write|"
    r"stated|states|stating|argued|argues|arguing|claimed|claims|claiming|"
    r"asked|asks|asking|answered|answers|answering|answer|"
    r"replied|replies|replying|reply|responded|responds|response|"
    r"quoted|quotes|quoting|quote|quotation|"
    r"testified|insisted|insists|added|adds|noted|notes|remarked|remarks|remark|"
    r"commented|comments|comment|described|describes|describing|"
    r"warned|warns|complained|complains|objected|objects|"
    r"announced|announces|declared|declares|emailed|texted|messaged|"
    r"reported|reports|recalled|recalls|read|reads|phrased|worded|"
    r"statement|testimony|memo|email|e-mail|transcript|minutes|wording|words|"
    r"put\s+it|puts\s+it|recorded\s+as\s+saying|"
    r"admit|admits|admitted|admitting|concede|concedes|conceded|conceding|"
    r"confirm|confirms|confirmed|confirming|"
    r"acknowledge|acknowledges|acknowledged|acknowledging|"
    r"deny|denies|denied|denying|protest|protests|protested|protesting|"
    r"shout|shouts|shouted|mutter|mutters|muttered|whisper|whispers|whispered|"
    r"yell|yells|yelled|exclaim|exclaims|exclaimed|utter|utters|uttered|"
    r"characterise|characterises|characterised|characterize|characterizes|characterized|"
    r"summarise|summarises|summarised|summarize|summarizes|summarized|"
    r"paraphrase|paraphrases|paraphrased|"
    r"verdict|assessment|feedback|message|messages|summary"
)
PREP_REPORTING = r"per|according\s+to|as\s+reported|as\s+quoted|verbatim"
CUE = re.compile(rf"\b(?:{REPORTING}|{PREP_REPORTING})\b", re.IGNORECASE)

# A cue only attributes the quote if it governs the quote. Everything before the last
# clause boundary belongs to a different clause and is not talking about this span:
# in "the CFO said the budget is frozen and the team calls it X", "said" governs the
# budget, not X.
CLAUSE_BREAK = re.compile(
    r"[.!?;]|\b(?:and|but|so|yet|or|nor|because|although|though|however|while|whereas|"
    r"which|then)\b",
    re.IGNORECASE,
)

# Finite auxiliaries, modals and copulas. A curated closed class, not a morphological
# guess: "shared services" ends in -ed and -s and is a label, so suffix tests are useless
# here. Contractions are normalised to a straight apostrophe before the lookup.
COPULAS = {"is", "are", "was", "were", "am", "be"}
FINITE_AUX = COPULAS | {
    "do", "does", "did", "have", "has", "had",
    "will", "would", "shall", "should", "can", "could", "may", "might", "must",
    "ought", "cannot", "ain't",
    "isn't", "aren't", "wasn't", "weren't", "don't", "doesn't", "didn't",
    "haven't", "hasn't", "hadn't", "won't", "wouldn't", "shan't", "shouldn't",
    "can't", "couldn't", "mightn't", "mustn't", "needn't", "oughtn't",
}

# A span opening with a subject pronoun and carrying anything after it is a clause, even
# when its verb is one this file makes no attempt to recognise: "we agreed", "they lied".
# that/this/these/those are deliberately out -- they head noun phrases at least as often
# as they head clauses ("this quarter"), and the ones that head clauses reach FINITE_AUX
# through their verb anyway ("that is wrong").
SUBJECT_PRONOUNS = {
    "i", "we", "you", "he", "she", "it", "they", "there", "who",
    "nobody", "no-one", "everyone", "everybody", "someone", "somebody",
    "anyone", "anybody", "nothing", "none",
}
CONTRACTED_SUBJECT = re.compile(
    r"^(?:i|we|you|he|she|it|they|there|that|this|who|what|let|nobody|everyone|somebody)"
    r"'(?:s|re|m|ve|ll|d)$"
)

# The outer bound of the label exemption, not the test. A term is at most a few words; a
# quoted span longer than that carries no verb only because it is a fragment of somebody's
# sentence, and the checker treats it as one. Nothing this fix turns on depends on the
# number: "I object" is caught by its verb and "tech debt" is exempt by its absence, at
# two words each.
LABEL_MAX_WORDS = 5
# Tokens between a cue and the quote it is supposed to govern. More than a short noun
# phrase and the cue has stopped pointing at the quote.
CUE_REACH_WORDS = 3
TRAILING_REACH_WORDS = 4
# A reporting verb whose object arrives through one of these is naming what the speech was
# about, not what it said: "arguing about X", "the memo on X", "a question over X". The
# quote is the topic, so there is no verbatim claim in it and nothing for a locator to
# point at. The whole gap is searched, not just the token straight after the cue: the
# preposition is routinely not adjacent -- "arguing at length about X", "the memo is about
# X", "says plenty about X" -- and a guard that only looked at the first token exempted
# `arguing about X` while still flagging every one of those.
TOPIC_PREPOSITIONS = {"about", "over", "regarding", "concerning", "around", "on", "re", "of"}
# A wh-word in the gap has started a clause of its own, so whatever cue sits on the far
# side of it is reporting that clause and not the quote: "X is what they are arguing
# about". "that" is deliberately absent -- `said that "..."` is direct attribution.
CLAUSE_STARTERS = {
    "what", "who", "whom", "whose", "how", "where", "when", "why", "whether", "if",
}
# An article or quantifier sitting immediately before the opening mark puts the quote
# INSIDE a noun phrase headed by something else, so the marks are naming a term rather than
# reporting words: `confirmed the "go-live" date`, `wants a "quick win"`, `said a "hard no"`.
# Reported speech is a constituent of its own and brings its own determiner inside the
# marks, which is exactly the contrast between `mentioned a "hard deadline"` and
# `mentioned "a hard deadline"`. "that" and "this" are absent -- `said that "..."` and
# `said this: "..."` are direct attribution -- and so are the possessives that double as
# object pronouns, or `told her "no chance"` would stop being attributed.
OUTER_DETERMINERS = {"a", "an", "the", "no", "any", "some", "every", "each", "another", "such"}
# A naming verb between a cue and the quote has taken the quote as a NAME rather than as
# reported words, so whatever cue sits behind it is no longer reporting this span: "the
# feedback loop is called X", "her assessment framework calls this X". These are the same
# verbs REPORTING deliberately omits, and they have to block a cue as well as fail to be
# one, or every cue noun in a naming sentence attributes the term it introduces.
NAMING_VERBS = {
    "call", "calls", "called", "calling", "name", "names", "named", "naming",
    "label", "labels", "labelled", "labeled", "term", "terms", "termed",
    "dub", "dubs", "dubbed", "brand", "brands", "branded", "known", "nicknamed",
    "title", "titled", "titles", "entitled", "spell", "spelled", "spelt",
}

# ------------------------------------------------------- section 7 bookkeeping
#
# Two rules in SKILL.md live in section 7 and had no check behind them, so a brief could
# state them and break them in the same breath.
#
# "Every option carries the line: who has to accept losing." A row whose loser cell is
# blank is not a neutral row -- it is the row a reader takes as the recommendation, which
# is the one thing the brief is forbidden to make. Only the option that defers the decision
# has no loser yet, and the fixtures say so in the cell ("Nobody yet"), which is why the
# non-answers below are placeholders and dashes and never "nobody" or "none": those are
# answers, and blocking them would fight the skill's own worked example.
#
# "Section 7 names a decision owner, or reads NO OWNER NAMED." A role that identifies one
# person -- "the department head both leads report to" -- is a name for this purpose, and
# both bundled fixtures use one. What is not a name is a placeholder: it looks like an
# answer in the template and hands the brief to nobody.
TABLE_ROW = re.compile(r"^\s*\|")
TABLE_SEPARATOR = re.compile(r"^\s*\|[\s:|+-]+\|?\s*$")
# The loser column is found by its heading, and briefs do not all copy the template's
# wording for it. "Who bears the loss", "Who gives something up" and "Who pays for it" all
# name the same column, and a brief that fills every one of those cells is correct: failing
# it teaches the author to delete the column, which is the opposite of the rule.
LOSER_HEADER = re.compile(
    r"\b(?:accepts?|absorbs?|loses?|losing|loser|concedes?|forfeits?|sacrifices?)\b",
    re.IGNORECASE,
)
# The looser reading, used only when no column matches the wording above. Kept second so
# that "| Who pays the vendor | ... | Who accepts losing |" still checks the right column.
LOSER_HEADER_LOOSE = re.compile(
    r"\b(?:bears?|carries|eats?|pays?|gives?\s+(?:up|something\s+up)|worse\s+off)\b",
    re.IGNORECASE,
)
# What makes a table THE options table when it has no loser column at all. Both halves are
# required: a lone "Option" heading also sits on top of a per-option cost table, and section
# 7 is allowed to carry one of those beside the real thing.
OPTIONS_HEADER = re.compile(r"\b(?:options?|choices?)\b", re.IGNORECASE)
OPTIONS_HEADER_2 = re.compile(r"\b(?:settles?|resolves?|crux)\b", re.IGNORECASE)
# Exact matches only, after stripping punctuation and markdown emphasis. A substring test
# would catch names, and a name is the thing this check exists to ask for. Note "n.a"
# without the trailing dot: _is_non_answer strips a trailing period, so "N.A." arrives here
# in that shape and the dotted spelling on its own would never match.
NON_ANSWERS = {
    "", "-", "--", "–", "—", "?", "??", "???", "n/a", "n.a", "n.a.", "na", "tbd", "tba", "tbc",
    "to be decided", "to be determined", "to be confirmed", "unknown", "unclear",
    "not sure", "not decided", "not yet decided", "pending", "someone", "somebody",
    "not applicable", "unassigned", "not yet assigned", "not assigned",
}
# Extra non-answers for the owner line only. "none" and "nobody" are answers in a loser
# cell -- the deferral option genuinely has no loser yet -- but on the owner line they mean
# the brief has nobody to hand to, which is what NO OWNER NAMED is for.
OWNER_NON_ANSWERS = NON_ANSWERS | {
    "none", "nobody", "no one", "no-one", "anyone", "tbh", "vacant", "nobody yet",
}

REQUIRED_SECTIONS: list[tuple[str, str]] = [
    (r"^#\s*CRUX\s+BRIEF\b", "title line '# CRUX BRIEF: ...'"),
    (r"^Source\s+mode[ \t]*:", "'Source mode:' line"),
    (r"^Version[ \t]*:", "'Version:' line"),
    (r"^##\s*1\.", "section 1 (neutral question)"),
    (r"^##\s*2\.", "section 2 (size check)"),
    (r"^##\s*3\.", "section 3 (positions and interests)"),
    (r"^##\s*4\.", "section 4 (the split)"),
    (r"^##\s*5\.", "section 5 (why it survived)"),
    (r"^##\s*6\.", "section 6 (what would move each side)"),
    (r"^##\s*7\.", "section 7 (options)"),
    (r"^##\s*8\.", "section 8 (marked items)"),
]

ALL_CODES = {
    "BAD_SOURCE_MODE",
    "BAD_VERSION",
    "CLOSING_MALFORMED",
    "JUDGMENT_NUMBER",
    "LEAN_PHRASE",
    "MERGED_CRUX",
    "MISSING_CAUSE",
    "MISSING_FACTUAL_CRUX",
    "MISSING_SECTION",
    "MISSING_VALUES_CRUX",
    "NO_OWNER",
    "OPTION_NO_LOSER",
    "PRAISE_PHRASE",
    "QUOTE_NO_LOCATOR",
    "TOO_FEW_QUESTIONS",
    "UNMARKED_INFERENCE",
}

# One line per code saying what to write instead. A finding that names only the defect
# strands whoever has to fix it, and the three pattern scans below cannot carry the
# instruction on the finding itself: they report a matched idiom, not a field. Printed once
# per code that actually fired, and attached to every finding in --json.
REMEDY: dict[str, str] = {
    "BAD_SOURCE_MODE": "write exactly SOURCED or UNSOURCED. If any fact in the brief is not "
                       "in a document the user supplied, the whole brief is UNSOURCED.",
    "BAD_VERSION": "write exactly ONE-SIDED or BOTH-SIDED. BOTH-SIDED needs each party's own "
                   "words plus each party's own answer to 'what would change your mind'.",
    "CLOSING_MALFORMED": "end the file with 'CRUX: ... FACTUAL: ... VALUES: ... This brief "
                         "states no lean. Decision owner: ...' and put nothing after it.",
    "JUDGMENT_NUMBER": "delete the estimate, or replace it with a counted rate that has a "
                       "named class and a locator: '3 of the last 10 [source: ...]'.",
    "LEAN_PHRASE": "cut the phrase. Say what each side would have to accept instead of which "
                   "side reads better; the ranking belongs to the decision owner.",
    "MERGED_CRUX": "split them. FACTUAL CRUX takes the question an observation could settle; "
                   "VALUES CRUX takes the trade-off no observation settles.",
    "MISSING_CAUSE": "write 'Cause:' followed by one of the five in step 5, or CAUSE NOT "
                     "ESTABLISHED, and name the observation behind it on the next line.",
    "MISSING_FACTUAL_CRUX": "write one interrogative sentence after 'FACTUAL CRUX:', or "
                            "NO FACTUAL CRUX IDENTIFIED if neither side named an observation.",
    "MISSING_SECTION": "copy the heading from the output template in SKILL.md; the checker "
                       "matches the numbered headings exactly.",
    "MISSING_VALUES_CRUX": "write what is weighed against what after 'VALUES CRUX:', or "
                           "NONE IDENTIFIED.",
    "NO_OWNER": "name the person or the role the brief is handed to — a role that identifies "
                "one person counts — or write NO OWNER NAMED and the line that the brief "
                "cannot close until someone is named.",
    "OPTION_NO_LOSER": "give the section 7 table a column naming who accepts losing if it "
                       "has none, then fill every row of it with a person or a seat — or "
                       "'Nobody yet' where the option only defers the decision. A blank cell "
                       "reads as the free option, which is a recommendation.",
    "PRAISE_PHRASE": "delete it. The first line of prose is the neutral question, and the "
                     "brief carries no reassurance about the disagreement.",
    "QUOTE_NO_LOCATOR": "add a locator on the same line — msg 4, p. 2, line 12, 14:05, a "
                        "date, [source: ...], or [user summary]. In a Markdown table the row "
                        "is the line, so the locator goes in a cell of that same row. If no "
                        "record was supplied, drop the quotation marks and paraphrase, or "
                        "write NO RECORD SUPPLIED.",
    "TOO_FEW_QUESTIONS": "add numbered questions to section 3, each ending in a question "
                         "mark. Every [INFERRED] interest becomes one of them.",
    "UNMARKED_INFERENCE": "tag each reconstructed interest [INFERRED] and ask it as a "
                          "verbatim question in section 3, or write [UNKNOWN] if there is "
                          "nothing to go on.",
}

# --------------------------------------------------------------------- audit


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _line_text(text: str, index: int) -> str:
    start = text.rfind("\n", 0, index) + 1
    end = text.find("\n", index)
    return text[start:] if end == -1 else text[start:end]


def _lines_spanned(text: str, start: int, end: int) -> str:
    """Return the full text of every line the span [start, end) touches.

    A quotation soft-wrapped across a line break is still one quotation, so a locator on
    either of the lines it spans locates it.
    """
    begin = text.rfind("\n", 0, start) + 1
    finish = text.find("\n", end)
    return text[begin:] if finish == -1 else text[begin:finish]


def _side_context(text: str, start: int, end: int) -> tuple[str, str]:
    """Return the rest of the line before the span and the rest of the line after it.

    A soft-wrapped quotation takes its lead-in from the line it opens on and its trailing
    attribution from the line it closes on, which is where each of them is written.
    """
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    after = text[end:] if line_end == -1 else text[end:line_end]
    return text[line_start:start], after


def _blank_keeping_newlines(match: re.Match) -> str:
    """Replace a span with spaces so every later offset, and so every line number, is unchanged."""
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def mask_quotations(text: str) -> str:
    """Blank out quoted spans and blockquotes.

    Quoting a party accurately is mandated by the skill (step 2 preserves the minority
    side's strongest sentence verbatim). Scanning inside a quotation would flag the
    skill's own required behaviour, so lean/praise/number scans run on the masked copy.
    Quotations are policed separately by the QUOTE_NO_LOCATOR rule.
    """
    masked = QUOTED_SPAN.sub(_blank_keeping_newlines, text)
    return BLOCKQUOTE.sub(_blank_keeping_newlines, masked)


def _words(text: str) -> list[str]:
    """Lower-cased whitespace tokens with edge punctuation removed.

    Splitting on whitespace and trimming only the edges keeps a hyphenated compound whole,
    so "must-have" and "can-do" stay single tokens and never match the bare modal.
    """
    out: list[str] = []
    for raw in text.replace("’", "'").replace("‘", "'").split():
        token = raw.strip("\"'“”.,;:!?()[]{}<>|—–…").lower()
        if token:
            out.append(token)
    return out


def has_finite_verb(tokens: list[str]) -> bool:
    """True when the quoted span is a clause rather than a noun phrase."""
    if len(tokens) >= 2 and (tokens[0] in SUBJECT_PRONOUNS or CONTRACTED_SUBJECT.match(tokens[0])):
        return True
    # A modal or copula heading a span of no more than two words is a nominalised idiom --
    # "must have", "can do", "will call", "do more" -- not a clause. A clause puts a subject
    # in front of its verb, or runs longer than two words.
    if tokens and tokens[0] in FINITE_AUX and len(tokens) <= 2:
        return False
    # "to" in front of it makes it an infinitive, which is not finite and heads no clause:
    # "nice to have", "able to do", "supposed to be".
    return any(
        token in FINITE_AUX and (position == 0 or tokens[position - 1] != "to")
        for position, token in enumerate(tokens)
    )


def _cue_governs(context: str, trailing: bool) -> bool:
    """True when a reporting cue in `context` is close enough to govern the quote.

    `context` is the clause on one side of the quote, already cut at the nearest clause
    boundary, and `gap` is whatever sits between the cue and the quote itself. A cue
    governs the quote only when it is still pointing at it:

    * "keeps saying we should handle X" -- the reporting verb has taken a clause of its own
      as its object, and X is a phrase inside that clause, not the words being reported.
    * "arguing about X", "the memo on X" -- a topic preposition makes X the subject matter
      of the speech, not a transcript of it. Nobody is being quoted.
    * "the reply was X", "X was the reply" -- a copula is how an attributing noun reaches
      its quote, so it is the one finite verb allowed to sit in the gap. Any other one
      belongs to a clause that has started since.
    * "X is what they are arguing about" -- a wh-word has started a clause of its own, and
      the cue on the far side of it is reporting that clause rather than the span.
    * "the feedback loop is called X", "her assessment framework calls this X" -- a naming
      verb has taken the quote as a name, so the cue behind it is not reporting the span.
    * "confirmed the X date", "wants a X", "said a X" -- an article or quantifier
      immediately before the mark puts the quote inside a noun phrase headed by something
      else, so the marks are naming a term. Reported speech brings its own determiner
      inside the marks: `mentioned "a hard deadline"` is attributed, `mentioned a "hard
      deadline"` is not.
    """
    for match in CUE.finditer(context):
        gap = _words(context[: match.start()] if trailing else context[match.end():])
        if len(gap) > (TRAILING_REACH_WORDS if trailing else CUE_REACH_WORDS):
            continue
        if not trailing and any(word in TOPIC_PREPOSITIONS for word in gap):
            continue
        if any(word in NAMING_VERBS for word in gap):
            continue
        if any(word in CLAUSE_STARTERS for word in gap):
            continue
        if any(word in FINITE_AUX and word not in COPULAS for word in gap):
            continue
        if not trailing and gap and gap[-1] in OUTER_DETERMINERS:
            continue
        return True
    return False


def is_attributed(before: str, after: str) -> bool:
    """True when the text around the span hands the words to a speaker or a document."""
    breaks = list(CLAUSE_BREAK.finditer(before))
    lead = before[breaks[-1].end():] if breaks else before
    if _cue_governs(lead, trailing=False):
        return True
    # Trailing attribution -- `"I object," she said`, `| "obviously cheaper" | per msg 4` --
    # reaches no further than the end of the same clause.
    stop = CLAUSE_BREAK.search(after)
    tail = after[: stop.start()] if stop else after
    return _cue_governs(tail, trailing=True)


def is_label_shaped(stripped: str, tokens: list[str]) -> bool:
    """True when the span could be a term or a scare quote rather than a fragment."""
    if len(tokens) > LABEL_MAX_WORDS:
        return False
    # Nobody scare-quotes a figure. A run of numerals in quotation marks was copied from
    # somewhere -- "1,250,000.00 / 12" -- and the place it was copied from is the locator.
    # A single numeric token is left alone: "24/7" and "80/20" are labels.
    if len(tokens) >= 2 and not re.search(r"[A-Za-z]", stripped):
        return False
    return True


def is_quotation(span: str, before: str = "", after: str = "") -> bool:
    """True when a matched quoted span makes a verbatim claim the locator rule governs.

    `before` and `after` are the rest of the line on either side of the span. The three
    tests are in order of how much they know: the span's own grammar first, then the
    sentence around it, then the fallback that a span too long or too numeric to be a term
    is a fragment of somebody's sentence.

    Length is not among them. An earlier version exempted anything under fifteen characters
    and let every short fabrication through; the fix for that flagged every scare quote in
    the brief instead. Both are the same mistake, which is measuring the wrong thing: what
    separates `"I object"` from `"tech debt"` is that one is a clause somebody uttered and
    the other is a name for a thing, and they are the same length.
    """
    stripped = span[1:-1].strip()
    if not stripped:
        return False
    tokens = _words(stripped)
    if has_finite_verb(tokens):
        return True
    if is_attributed(before, after):
        return True
    return not is_label_shaped(stripped, tokens)


def _scan(text: str, patterns: list[Rule], code: str, findings: list[dict],
          source: str | None = None) -> None:
    """Scan `text` for patterns. Report offsets against `source` (defaults to `text`)."""
    origin = source if source is not None else text
    claimed: list[tuple[int, int]] = []   # spans already reported under this code
    for rule in patterns:
        pattern, why = rule[0], rule[1]
        # The exemption attaches to the counted rate, not to the line. A line carrying a
        # locator does not license a judgment probability written somewhere else on it.
        exempt_with_locator = len(rule) > 2 and rule[2]
        for match in re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE):
            if exempt_with_locator and NUMBER_EXEMPT.search(_line_text(origin, match.start())):
                continue
            # Several patterns deliberately overlap (worded odds, ranking phrases). Report
            # the span once, under the first pattern that caught it, so the model gets one
            # instruction per defect instead of three for the same clause.
            if any(match.start() < end and start < match.end() for start, end in claimed):
                continue
            claimed.append((match.start(), match.end()))
            findings.append(
                {
                    "code": code,
                    "line": _line_of(text, match.start()),
                    "detail": why,
                    # Masking preserves offsets, so slice the ORIGINAL text to show the real words.
                    "text": origin[match.start():match.end()].strip()[:80],
                }
            )


def section_slice(text: str, number: int) -> str:
    """Return the text of '## N. ...' up to the next '## ' heading, or '' if absent."""
    match = re.search(
        rf"^##\s*{number}\..*?(?=^##\s|\Z)", text, re.MULTILINE | re.DOTALL
    )
    return match.group(0) if match else ""


def _cells(line: str) -> list[str]:
    """Split a Markdown table row into its cells, dropping the edge pipes."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [cell.strip() for cell in body.split("|")]


def _is_non_answer(cell: str, vocabulary: set[str]) -> bool:
    """True when a filled-in cell says nothing: a dash, a question mark, TBD, N/A."""
    return cell.strip(" *`_.…").lower() in vocabulary


def _section_7_tables(text: str) -> list[list[tuple[int, str]]]:
    """Every Markdown table inside section 7, as lists of (line number, line).

    A blank line always ends a Markdown table, so section 7 may hold several: the options
    table and, beside it, a per-option cost table or a reference table in either order.
    Treating them as one table read the second table's rows as option rows.
    """
    tables: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    in_section_7 = False
    for number, line in enumerate(text.splitlines(), start=1):
        if re.match(r"^##\s", line):
            if current:
                tables.append(current)
                current = []
            in_section_7 = bool(re.match(r"^##\s*7\.", line))
            continue
        if not in_section_7:
            continue
        if TABLE_ROW.match(line):
            current.append((number, line))
        elif current:
            tables.append(current)      # a blank line or prose ends this table
            current = []
    if current:
        tables.append(current)
    return tables


def check_option_rows(text: str, findings: list[dict]) -> None:
    """Every option row in section 7 names who accepts losing.

    Section 7's tables are examined in order and the first one that is recognisably the
    options table is checked; the rest are left alone. A table is recognised either by
    carrying a loser column, whatever it is headed, or -- for the case this check exists to
    catch, the column dropped altogether -- by a header that reads like the template's
    options table on both counts: an option or choice column and a settles/crux column.

    A brief that lays its options out as prose escapes the check entirely. That is the
    deliberate cost of a blocklist: SKILL.md already says a PASS is not absolution, and a
    checker that argues with legitimate formatting is one nobody runs.
    """
    for table in _section_7_tables(text):
        rows = [(n, ln) for n, ln in table if not TABLE_SEPARATOR.match(ln)]
        if not rows:
            continue
        header_line, header = rows[0][1], _cells(rows[0][1])
        if len(header) < 2:
            continue
        loser = next((i for i, cell in enumerate(header) if LOSER_HEADER.search(cell)), None)
        if loser is None:
            loser = next(
                (i for i, cell in enumerate(header) if LOSER_HEADER_LOOSE.search(cell)), None
            )
        if loser is None:
            if any(OPTIONS_HEADER.search(c) for c in header) and any(
                OPTIONS_HEADER_2.search(c) for c in header
            ):
                findings.append(
                    {
                        "code": "OPTION_NO_LOSER",
                        "line": rows[0][0],
                        "detail": "the options table has no column naming who accepts losing",
                        "text": header_line.strip()[:80],
                    }
                )
                return
            continue                    # not the options table; try the next one
        for number, line in rows[1:]:
            cells = _cells(line)
            if len(cells) < 2:
                continue
            value = cells[loser] if loser < len(cells) else ""
            if _is_non_answer(value, NON_ANSWERS):
                findings.append(
                    {
                        "code": "OPTION_NO_LOSER",
                        "line": number,
                        "detail": "option row does not name who accepts losing",
                        "text": (cells[0] or line.strip())[:80],
                    }
                )
        return


def count_questions(text: str) -> int:
    """Count numbered list items that end in a question mark, allowing wrapped lines."""
    count = 0
    buffer: list[str] = []

    def flush() -> None:
        nonlocal count
        if buffer and " ".join(buffer).rstrip().endswith("?"):
            count += 1
        buffer.clear()

    for line in text.splitlines():
        if re.match(r"^\s*\d+\.\s+\S", line):
            flush()
            buffer.append(line.strip())
        # An indented line continues the item; an unindented one continues it only while the
        # item is still unfinished, so prose after a completed question is not swallowed.
        elif buffer and line.strip() and (
            line[:1].isspace() or not " ".join(buffer).rstrip().endswith("?")
        ):
            buffer.append(line.strip())
        else:
            flush()
    flush()
    return count


def audit(text: str) -> list[dict]:
    """Return a list of findings. Empty list means no known idiom or missing field was found."""
    findings: list[dict] = []

    for pattern, label in REQUIRED_SECTIONS:
        if not re.search(pattern, text, re.IGNORECASE | re.MULTILINE):
            findings.append({"code": "MISSING_SECTION", "line": 0, "detail": f"missing {label}", "text": ""})

    # Every field regex below is same-line-only: [ \t] never matches a newline, so an
    # empty field cannot silently capture the next line and satisfy the check.
    mode = re.search(r"^Source\s+mode[ \t]*:[ \t]*(.*)$", text, re.IGNORECASE | re.MULTILINE)
    if mode:
        value = mode.group(1).strip().upper()
        if value not in {"SOURCED", "UNSOURCED"}:
            findings.append(
                {
                    "code": "BAD_SOURCE_MODE",
                    "line": _line_of(text, mode.start()),
                    "detail": "source mode must be exactly SOURCED or UNSOURCED; there is no mixed mode",
                    "text": value[:80] or "(empty)",
                }
            )

    version = re.search(r"^Version[ \t]*:[ \t]*(.*)$", text, re.IGNORECASE | re.MULTILINE)
    version_value = version.group(1).strip().upper() if version else ""
    if version and version_value not in {"ONE-SIDED", "BOTH-SIDED"}:
        findings.append(
            {
                "code": "BAD_VERSION",
                "line": _line_of(text, version.start()),
                "detail": "version must be exactly ONE-SIDED or BOTH-SIDED",
                "text": version_value[:80] or "(empty)",
            }
        )

    factual = re.search(r"^FACTUAL\s+CRUX[ \t]*:[ \t]*(.*)$", text, re.IGNORECASE | re.MULTILINE)
    values = re.search(r"^VALUES\s+CRUX[ \t]*:[ \t]*(.*)$", text, re.IGNORECASE | re.MULTILINE)
    if not factual or not factual.group(1).strip():
        findings.append(
            {
                "code": "MISSING_FACTUAL_CRUX",
                "line": 0,
                "detail": "no non-empty 'FACTUAL CRUX:' line; write the question or NO FACTUAL CRUX IDENTIFIED",
                "text": "",
            }
        )
    if not values or not values.group(1).strip():
        findings.append(
            {
                "code": "MISSING_VALUES_CRUX",
                "line": 0,
                "detail": "no non-empty 'VALUES CRUX:' line; write what is traded against what, or NONE IDENTIFIED",
                "text": "",
            }
        )
    if factual and re.search(r"values\s+crux", factual.group(1), re.IGNORECASE):
        findings.append(
            {
                "code": "MERGED_CRUX",
                "line": _line_of(text, factual.start()),
                "detail": "factual and values crux collapsed into one line; give each box its own sentence",
                "text": factual.group(1).strip()[:80],
            }
        )

    cause = re.search(r"^Cause[ \t]*:[ \t]*(.*)$", text, re.IGNORECASE | re.MULTILINE)
    if not cause or not cause.group(1).strip():
        findings.append(
            {"code": "MISSING_CAUSE", "line": 0, "detail": "section 5 has no non-empty 'Cause:' line naming 1-5 or CAUSE NOT ESTABLISHED", "text": ""}
        )

    owner = re.search(r"^Decision\s+owner[ \t]*:[ \t]*(.*)$", text, re.IGNORECASE | re.MULTILINE)
    owner_value = owner.group(1).strip() if owner else ""
    if not owner_value:
        findings.append({"code": "NO_OWNER", "line": 0, "detail": "no non-empty 'Decision owner:' line", "text": ""})
    elif _is_non_answer(owner_value, OWNER_NON_ANSWERS):
        # A placeholder passes the non-empty test and still hands the brief to nobody, which
        # is the state SKILL.md reserves NO OWNER NAMED for -- and NO OWNER NAMED carries the
        # line that the brief cannot close, which a placeholder quietly does not.
        findings.append(
            {
                "code": "NO_OWNER",
                "line": _line_of(text, owner.start()),
                "detail": "'Decision owner:' is a placeholder, not an owner",
                "text": owner_value[:80],
            }
        )

    check_option_rows(text, findings)

    section3 = section_slice(text, 3)
    questions = count_questions(section3)
    if questions < 2:
        findings.append(
            {
                "code": "TOO_FEW_QUESTIONS",
                "line": 0,
                "detail": f"section 3 needs at least 2 numbered questions to go ask, each ending in '?'; found {questions}",
                "text": "",
            }
        )

    if version_value == "ONE-SIDED" and "[INFERRED]" not in text:
        findings.append(
            {
                "code": "UNMARKED_INFERENCE",
                "line": 0,
                "detail": "ONE-SIDED brief with no [INFERRED] tag anywhere; tag each reconstructed interest and ask it in section 3",
                "text": "",
            }
        )

    # A quotation is the highest-risk artifact the brief can carry: it gets read aloud to the
    # person it is attributed to. It carries a locator in either source mode. Gating this on
    # UNSOURCED let a brief switch off the check that guards the skill's one hard stop by
    # declaring itself SOURCED, and a fifteen-character floor let it switch the check off by
    # keeping the fabrication short, which is the shape a fabrication usually has.
    for match in QUOTED_SPAN.finditer(text):
        before, after = _side_context(text, match.start(), match.end())
        if not is_quotation(match.group(0), before, after):
            continue
        if LOCATOR.search(_lines_spanned(text, match.start(), match.end())):
            continue
        findings.append(
            {
                "code": "QUOTE_NO_LOCATOR",
                "line": _line_of(text, match.start()),
                "detail": "quotation with no locator on any line it spans; write NO RECORD SUPPLIED or add a locator",
                "text": match.group(0).strip()[:80],
            }
        )

    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    closing = lines[-1] if lines else ""
    if "this brief states no lean" not in closing.lower() or "decision owner" not in closing.lower():
        findings.append(
            {
                "code": "CLOSING_MALFORMED",
                "line": len(text.splitlines()),
                "detail": "last line must read 'CRUX: ... This brief states no lean. Decision owner: ...'",
                "text": closing[:80],
            }
        )
    else:
        # The owner appears twice: on section 7's own line and again here. This is the line
        # the brief hands itself over on, and the section 7 check cannot see it -- that
        # regex is anchored to the start of a line and this occurrence sits mid-sentence.
        # A placeholder here passes the shape test and still names nobody.
        tail = re.search(r"Decision\s+owner[ \t]*:[ \t]*(.*)$", closing, re.IGNORECASE)
        value = tail.group(1).strip() if tail else ""
        if _is_non_answer(value, OWNER_NON_ANSWERS):
            findings.append(
                {
                    "code": "NO_OWNER",
                    "line": len(text.splitlines()),
                    "detail": "the closing line hands the brief to a placeholder, not an owner",
                    "text": value[:80] or closing[:80],
                }
            )

    prose = mask_quotations(text)
    _scan(prose, LEAN_PATTERNS, "LEAN_PHRASE", findings, source=text)
    _scan(prose, PRAISE_PATTERNS, "PRAISE_PHRASE", findings, source=text)
    _scan(prose, PERCENT_PATTERNS, "JUDGMENT_NUMBER", findings, source=text)

    findings.sort(key=lambda f: (f["line"], f["code"]))
    return findings


# ------------------------------------------------------------------- runners


def read_brief(path: Path) -> str:
    if not path.exists():
        die(f"check_brief: no such file: {path}\n"
            "Write the brief to a markdown file first (crux-brief.md unless the user named "
            "somewhere else), then pass that path.")
    if path.is_dir():
        die(f"check_brief: expected a file, got a directory: {path}\n"
            "Pass the brief file itself, for example {path}/crux-brief.md.".replace("{path}", str(path)))
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        die(f"check_brief: {path} is not UTF-8 text; expected a markdown Crux Brief\n"
            "Save the brief as UTF-8 markdown and re-run.")
    except OSError as exc:
        die(f"check_brief: cannot read {path}: {exc}")
    if not text.strip():
        die(f"check_brief: {path} is empty\n"
            "Write the brief into it using the output template in SKILL.md, then re-run.")
    return text


def report(path: Path, findings: list[dict], as_json: bool) -> int:
    for finding in findings:
        finding["remedy"] = REMEDY.get(finding["code"], "")
    if as_json:
        print(json.dumps({"file": str(path), "findings": findings, "count": len(findings)}, indent=2))
    elif not findings:
        print(f"PASS  {path}  0 known idioms found")
        print("PASS is not absolution. This tool is a blocklist. Re-read section 7 yourself:")
        print("could a reader tell which option you would pick?")
    else:
        print(f"FAIL  {path}  {len(findings)} finding(s)")
        for f in findings:
            where = f"line {f['line']}" if f["line"] else "document"
            snippet = f"  ->  {f['text']}" if f["text"] else ""
            print(f"  [{f['code']}] {where}: {f['detail']}{snippet}")
        # Every finding names what to write instead, once per code rather than once per hit.
        seen: list[str] = []
        for f in findings:
            if f["code"] not in seen and REMEDY.get(f["code"]):
                seen.append(f["code"])
        if seen:
            print("\nWhat to write instead:")
            for code in seen:
                print(f"  [{code}] {REMEDY[code]}")
        print("\nFix the brief and re-run. Do not explain the findings away.")
    return 1 if findings else 0


# Exact expected results per fixture. Counts as well as code sets: a set-only
# assertion passes while a rule is half-broken.
EXPECTED_DIRTY: dict[str, int] = {
    "CLOSING_MALFORMED": 1,
    "JUDGMENT_NUMBER": 2,
    "LEAN_PHRASE": 6,
    "MERGED_CRUX": 1,
    "MISSING_SECTION": 1,
    "MISSING_VALUES_CRUX": 1,
    "OPTION_NO_LOSER": 1,
    "PRAISE_PHRASE": 2,
    "QUOTE_NO_LOCATOR": 2,
    "TOO_FEW_QUESTIONS": 1,
    "UNMARKED_INFERENCE": 1,
}

# Short quotations are the ones most likely to be paraphrase wearing quotation marks, and
# the most damaging when read aloud to the person they are attributed to. Before August 2026
# the quotation check examined only spans of fifteen characters or more, so every fabricated
# short quote passed it clean. Removing that floor caught them, and caught every scare quote
# in the brief with them, which is the other way to make this check useless: a checker that
# blocks ordinary correct writing is one nobody runs, and its findings then protect nobody.
#
# Each probe is spliced into the clean fixture on a line with no locator; True means the span
# must raise QUOTE_NO_LOCATOR and nothing else, False means it must raise nothing at all.
# Both directions are pinned, and they are pinned on the same word counts on purpose --
# `"I object"` and `"tech debt"` are two words each, and one is a clause somebody uttered
# while the other is a name for a thing. Any rewrite that reaches for length or word count
# fails one half of this list.
#
# The hardest group to keep honest is attributed speech whose quoted span is a bare noun
# phrase -- `admitted "our fault"`, `the verdict was "unshippable"`. Nothing inside the
# marks is a clause, so the whole judgement rests on REPORTING recognising the verb, and a
# probe list drawn only from the verbs already in REPORTING would confirm itself and see
# nothing. The must-flag probes below are deliberately written around verbs that were once
# missing from it. The known remaining gap is the verbs left out on purpose -- explain,
# mention, observe, suggest, urge, emphasise, stress, repeat, echo -- which take a topic as
# readily as they take words; `He explained "a staffing gap" as the cause` is still waved
# through, and the hard stop in SKILL.md is what covers it.
SHORT_QUOTE_PROBES: list[tuple[str, bool]] = [
    # Attributed speech, at any length: the defect the August 2026 fix closed, still closed.
    ('The operations lead answered "I object" and left the room.', True),
    ('Her reply was "we agreed" and nothing after it.', True),
    ("""The budget owner wrote "it's fine" under the estimate.""", True),
    ('He answered "Not my call" when the question was put to him.', True),
    ('The reply was "Absolutely not" with no reason given.', True),
    ('"I object," she said before the vote was taken.', True),
    ('"Ship it" was the reply, twelve minutes later.', True),
    ('He described the caution as "precious" to the whole room.', True),
    ('| Recorded as saying | "the vendor never sent it" | NO RECORD SUPPLIED |', True),
    ('| "obviously cheaper" | Budget owner, as reported | Inevitability marker |', True),
    # A clause is somebody's sentence whether or not a verb of saying sits next to it.
    ('The one line that mattered was "you cannot undo a launch".', True),
    ('"Legal will not sign off" ended the thread.', True),
    # Too long, or too numeric, to be a term: a fragment of somebody's sentence.
    ('The framing is "no more delays on this project, ever" in the deck.', True),
    ('The vendor quoted "1,250,000.00 / 12" per the model with no source.', True),
    ('The target she named was "10,000 / 20,000 / 30,000" over three years.', True),
    # Scare quotes and terms of art. Nothing is attributed to anyone, so there is no
    # verbatim claim in them for a locator to point at.
    ('The word "precious" was used about the caution.', False),
    ('Both teams reach for "synergy" whenever the question comes up.', False),
    ('The contested term is "headcount" and nothing else.', False),
    ('The team calls it "go-live" and works backwards from there.', False),
    ('The team calls it "tech debt" and moves on.', False),
    ('They want a "quick win" before the review.', False),
    ('The phrase "single source of truth" appears in both decks.', False),
    ('It is a "must have" for procurement and a "nice to have" for us.', False),
    ('Coverage has to be "24/7" or the contract lapses.', False),
    # A reporting verb that is not reporting this span: it governs a clause of its own, or
    # names the topic of the speech, or belongs to a different clause entirely.
    ('Everyone in the room keeps saying we should handle "the ask" first.', False),
    ('The whole fight is over "ownership" and nobody will say so.', False),
    ('Marketing keeps writing about "brand safety" in every brief.', False),
    ('The CFO said the budget is frozen and the team calls it "tech debt".', False),
    ('Per the memo, the team wants a "quick win" this quarter.', False),
    # Inch marks are not quotation marks. Every form, not just the one with an x in it.
    ('The floor plan is drawn at 24" x 36" and has not changed since.', False),
    ('The panel is 24" by 36" in the drawing.', False),
    ('Stock is 3" and 4" pipes, nothing between.', False),
    ('The rack takes a 19" shelf and a 24" shelf.', False),
    ('A 42" monitor and a 27" monitor sit on the same desk.', False),
    ('He is 6\'2" and the doorway is 80" high.', False),
    # Attributed speech whose quoted span is a bare noun phrase, so nothing inside the marks
    # is a clause and the whole weight falls on REPORTING recognising the verb. This is the
    # class a checker loses quietly: every probe here passed clean when REPORTING held only
    # the verbs its author had happened to write down, and each one is a fabricated quote
    # read aloud to the person it is pinned on.
    ('The vendor admitted "our fault" in the postmortem.', True),
    ('She conceded "a fair point" and moved on.', True),
    ('He confirmed "next Tuesday" over the phone.', True),
    ('The lead acknowledged "some slippage" in the update.', True),
    ('She protested "no warning at all" at the time.', True),
    ('She shouted "enough" across the table.', True),
    ('He characterised the plan as "reckless" to the board.', True),
    ('She wrote "too expensive" beside the line item.', True),
    ('The sponsor answered "hard no" in the room.', True),
    ('She told the room "nobody checked" before anyone answered.', True),
    ('Per the transcript, "the numbers were wrong".', True),
    # An attributing noun reaching its quote through a copula, the same shape as
    # `Her reply was "we agreed"` but with no verb inside the marks to fall back on.
    ('The reviewer\'s verdict was "unshippable" and nothing more.', True),
    ('The customer feedback was "too slow" and nothing else.', True),
    ('The Slack message was "hard pass" at 4pm.', True),
    # The other half of that trade. Every one of these carries a cue from the list above and
    # is still not a quotation, so the cue list cannot be widened by simply adding words:
    # a topic preposition anywhere in the gap, a naming verb in the gap, or an article
    # immediately before the mark each mean the cue has stopped pointing at the span.
    ('The memo is about "ownership" and nothing else.', False),
    ('They were arguing at length about "ownership" again.', False),
    ('The report comments at length on "quick wins" generally.', False),
    ('His assessment of "brand safety" was thin.', False),
    ('The feedback loop is called "the flywheel" internally.', False),
    ('The summary slide is titled "one big bet" this quarter.', False),
    ('Nobody has confirmed the "go-live" date yet.', False),
    ('He admitted a "knowledge gap" in the team.', False),
    ('She wrote the "no budget" note herself.', False),
    ('He maintained the "single source of truth" spreadsheet.', False),
    ('Everyone acknowledged the "elephant in the room" eventually.', False),
    ('It is the classic "build versus buy" question.', False),
    # Blocking a digit-preceded mark from OPENING a span changes which marks pair with
    # which, so the pairing is pinned: an inch mark must not swallow a real quotation
    # further along the line, and must not lend its exemption to a term beside it.
    ('The 24" panel, she said "I object" right after.', True),
    ('The rack is 19" wide and the vendor wrote "too expensive" on it.', True),
    ('A 19" shelf next to the "quick win" everyone wants.', False),
    # Curly marks take the same two paths. They are never inch marks, so they skip the
    # lookbehind entirely and must still sort into quotation and label the same way.
    ('She said “I object” and left the room.', True),
    ('The team calls it “tech debt” and moves on.', False),
]

# "Section 7 names a decision owner, or reads NO OWNER NAMED." Before August 2026 the check
# was non-emptiness alone, so `Decision owner: TBD` satisfied it: the brief looked answered
# and was handed to nobody. Each probe replaces the owner line in the clean fixture; True
# means exactly one NO_OWNER finding, False means the brief must still audit clean.
#
# The must-not-flag half is the load-bearing half. Both bundled fixtures name a ROLE rather
# than a person, and so does most real work -- the decision owner is usually identified by
# the seat, not the surname. Anything here that starts rejecting roles has made the check
# unrunnable on the skill's own worked example.
OWNER_PROBES: list[tuple[str, bool]] = [
    ("TBD", True),
    ("tbd.", True),
    ("TBC", True),
    ("N/A", True),
    ("?", True),
    ("to be decided", True),
    ("Unknown", True),
    ("unclear", True),
    ("none", True),
    ("nobody", True),
    ("someone", True),
    ("*TBD*", True),
    # "N.A." arrives at the vocabulary as "n.a", because a trailing period is stripped
    # before the lookup; the dotted spelling alone never matched anything.
    ("N.A.", True),
    ("not applicable", True),
    ("unassigned", True),
    ("Not yet assigned", True),
    ("vacant", True),
    # Roles, names and the sanctioned absence marker. None of these is a placeholder.
    ("the department head both teams report to", False),
    ("NO OWNER NAMED", False),
    ("Priya Raman", False),
    ("Lab manager (the requester)", False),
    ("VP Operations", False),
    ("whoever chairs the Thursday review", False),
    ("the two directors jointly", False),
    ("Head of Ops, currently unfilled — the interim is the COO", False),
    ("Sam N/A Okafor", False),
    # Placeholder words inside a real answer. The lookup is an exact match on the whole
    # stripped line for exactly this reason: a substring test rejects people and seats.
    ("Marcus Webb (interim; the seat is vacant until October)", False),
    ("Noone, R. (Regional Director)", False),
    ("Unknown Mbeki, VP Engineering", False),
    ("Anyone on the steering group may call it; Priya Raman convenes", False),
    ("**the department head both teams report to**", False),
]

# "Every option carries the line: who has to accept losing." A row with that cell blank is
# the row a reader takes as the recommendation, which is the one thing the brief may not
# make. Each probe replaces the options table in the clean fixture and names how many
# OPTION_NO_LOSER findings it must produce.
#
# The false half pins the two ways this check could start blocking correct briefs: a
# deferral option genuinely has no loser yet and says so in the cell, and a table with an
# extra column on the end must not have every row read as blank.
OPTION_TABLE_PROBES: list[tuple[str, int]] = [
    # The clean fixture's own table, unchanged.
    (
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Request the service schedule, decide next month | Yes | No | Nobody yet |\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | The operations lead |",
        0,
    ),
    # A blank loser cell, a dash, a placeholder, and a row that stops short of the column.
    (
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | |\n"
        "| Keep it in house | No | Yes, toward control | The budget owner |",
        1,
    ),
    (
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes | — |\n"
        "| Keep it in house | No | Yes | TBD |",
        2,
    ),
    (
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes |\n"
        "| Keep it in house | No | Yes | The budget owner |",
        1,
    ),
    # An options table with the column dropped altogether.
    (
        "| Option | Settles factual crux? | Settles values crux? |\n"
        "|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes |\n"
        "| Keep it in house | No | Yes |",
        1,
    ),
    # Legitimate tables. A deferral names no loser yet and says so; the loser column is not
    # always last; cells carry emphasis, punctuation and full sentences.
    (
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Request the service schedule, decide next month | Yes | No | Nobody yet; defers the values choice by four weeks |\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | The operations lead, publicly, in front of the team |",
        0,
    ),
    (
        "| Option | Who accepts losing | Settles factual crux? | Notes |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | The operations lead | No | |\n"
        "| Keep it in house | The budget owner | No | |",
        0,
    ),
    (
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | **The operations lead** |\n"
        "| Keep it in house, fix the failing step | No | Yes, toward control | The budget owner, who misses a stated cost target |",
        0,
    ),
    # Not the options table. A brief may put another table in section 7, and this check is a
    # blocklist: it checks the first table it recognises as the options table, and this is
    # not one -- an "Option" heading alone also sits on top of a per-option cost table.
    (
        "| Line item | Annual cost |\n"
        "|---|---|\n"
        "| Vendor fee | 84,000 |\n"
        "| In-house run rate | |",
        0,
    ),
    # Two tables in section 7, separated only by a blank line, in both orders. A blank line
    # ends a Markdown table; reading the second table's rows as option rows failed correct
    # briefs, and the empty cost cell below is what it failed them on.
    (
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | The operations lead |\n"
        "| Keep it in house | No | Yes, toward control | The budget owner |\n"
        "\n"
        "| Line item | Annual cost |\n"
        "|---|---|\n"
        "| Vendor fee | 84,000 |\n"
        "| In-house run rate | |",
        0,
    ),
    (
        "| Option | Annual cost |\n"
        "|---|---|\n"
        "| Sign now on the quoted terms | 84,000 |\n"
        "\n"
        "| Option | Settles factual crux? | Settles values crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | The operations lead |\n"
        "| Keep it in house | No | Yes, toward control | The budget owner |",
        0,
    ),
    # The loser column under a heading the template does not use. Every row names a loser,
    # so the brief is correct; failing it teaches the author to delete the column.
    (
        "| Option | Settles factual crux? | Settles values crux? | Who bears the loss |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | The operations lead |\n"
        "| Keep it in house | No | Yes, toward control | The budget owner |",
        0,
    ),
    (
        "| Option | Settles factual crux? | Settles values crux? | Who gives something up |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | The operations lead |\n"
        "| Keep it in house | No | Yes, toward control | The budget owner |",
        0,
    ),
    # ...and the same heading with the cell left blank is still caught.
    (
        "| Option | Settles factual crux? | Settles values crux? | Who bears the loss |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | No | Yes, toward cost | |\n"
        "| Keep it in house | No | Yes, toward control | The budget owner |",
        1,
    ),
    # A money column reading "pays" beside the real loser column. The template's own wording
    # wins, so the blank cell on the end is the one that gets reported, not the fee.
    (
        "| Option | Who pays the vendor | Settles factual crux? | Who accepts losing |\n"
        "|---|---|---|---|\n"
        "| Sign now on the quoted terms | Operations | No | |\n"
        "| Keep it in house | Nobody | No | The budget owner |",
        1,
    ),
]

EXPECTED_EMPTY: dict[str, int] = {
    "BAD_SOURCE_MODE": 1,
    "BAD_VERSION": 1,
    "MISSING_CAUSE": 1,
    "MISSING_FACTUAL_CRUX": 1,
    "MISSING_VALUES_CRUX": 1,
    "NO_OWNER": 1,
}


def _counts(findings: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for f in findings:
        out[f["code"]] = out.get(f["code"], 0) + 1
    return out


def _compare(label: str, actual: dict[str, int], expected: dict[str, int], problems: list[str]) -> None:
    for code in sorted(set(actual) | set(expected)):
        got, want = actual.get(code, 0), expected.get(code, 0)
        if got != want:
            problems.append(f"{label}: expected {want} x {code}, got {got}")


def _replace_options_table(brief: str, table: str) -> str | None:
    """Swap the options table in a brief for `table`. None if there is no table to swap."""
    lines = brief.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("| Option")), None)
    if start is None:
        return None
    end = start
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    return "\n".join(lines[:start] + table.splitlines() + lines[end:]) + "\n"


def verify() -> int:
    """Assert the auditor's output on four bundled fixtures, one of which is the
    worked example the SKILL.md tells the model to imitate."""
    problems: list[str] = []

    for fixture in (FIXTURE_CLEAN, FIXTURE_DIRTY, FIXTURE_EMPTY, FIXTURE_WORKED):
        if not fixture.exists():
            die(f"check_brief: bundled fixture missing: {fixture}")

    clean = audit(read_brief(FIXTURE_CLEAN))
    if clean:
        problems.append(
            f"fixture_clean.md must audit clean, produced {len(clean)}: {sorted({f['code'] for f in clean})}"
        )

    # --verify asserts the skill's own worked example, so the exemplar the model imitates
    # stays the exemplar the tool accepts.
    worked = audit(read_brief(FIXTURE_WORKED))
    if worked:
        problems.append(
            "the worked example in assets/fixture_worked_example.md must audit clean, produced "
            f"{len(worked)}: {sorted({f['code'] for f in worked})}"
        )

    dirty = audit(read_brief(FIXTURE_DIRTY))
    _compare("fixture_dirty.md", _counts(dirty), EXPECTED_DIRTY, problems)

    empty = audit(read_brief(FIXTURE_EMPTY))
    _compare("fixture_empty_fields.md", _counts(empty), EXPECTED_EMPTY, problems)

    # Coverage: no rule code may sit in the table with no fixture exercising it.
    exercised = {f["code"] for f in dirty} | {f["code"] for f in empty}
    unexercised = ALL_CODES - exercised
    if unexercised:
        problems.append(f"rule codes never exercised by any fixture: {sorted(unexercised)}")
    unknown = exercised - ALL_CODES
    if unknown:
        problems.append(f"fixtures produced codes missing from ALL_CODES: {sorted(unknown)}")

    # Drift guard: references/worked-example.md must point at the fixture, not carry its own
    # copy of the brief. Two copies drift, and the copy the model imitates stops being the
    # copy the checker asserts.
    commentary = SKILL_ROOT / "references" / "worked-example.md"
    if not commentary.exists():
        die(f"check_brief: bundled reference missing: {commentary}")
    commentary_text = commentary.read_text(encoding="utf-8")
    if re.search(r"^#\s*CRUX\s+BRIEF\b", commentary_text, re.IGNORECASE | re.MULTILINE):
        problems.append(
            "references/worked-example.md contains its own '# CRUX BRIEF' copy; it must point to "
            "assets/fixture_worked_example.md instead, or the two will drift"
        )
    if "assets/fixture_worked_example.md" not in commentary_text:
        problems.append(
            "references/worked-example.md no longer names assets/fixture_worked_example.md, so the "
            "model has no path to the brief it is told to imitate"
        )

    # Regression guard for the empty-field bypass: a blank field must be caught.
    probe = read_brief(FIXTURE_CLEAN)
    for field, code in (
        ("Decision owner", "NO_OWNER"),
        ("FACTUAL CRUX", "MISSING_FACTUAL_CRUX"),
        ("VALUES CRUX", "MISSING_VALUES_CRUX"),
        ("Cause", "MISSING_CAUSE"),
    ):
        blanked = re.sub(rf"^{field}[ \t]*:.*$", f"{field}:", probe, count=1, flags=re.MULTILINE)
        if blanked == probe:
            problems.append(f"regression probe could not blank the '{field}:' line in fixture_clean.md")
            continue
        if code not in {f["code"] for f in audit(blanked)}:
            problems.append(f"blanking '{field}:' did not raise {code} — the empty-field bypass is back")

    # Regression guard for the short-quotation bypass: speech is a quotation at any length,
    # and a quoted term still is not one.
    heading7 = re.compile(r"^##\s*7\.", re.MULTILINE)
    for line, must_flag in SHORT_QUOTE_PROBES:
        if not heading7.search(probe):
            problems.append("short-quote probe could not find the '## 7.' heading in fixture_clean.md")
            break
        spiked = heading7.sub(lambda m: f"{line}\n\n{m.group(0)}", probe, count=1)
        got = _counts(audit(spiked))
        want = {"QUOTE_NO_LOCATOR": 1} if must_flag else {}
        if got != want:
            problems.append(
                f"short-quote probe {line!r}: expected {want or 'no findings'}, got {got or 'no findings'}"
            )

    # Regression guard for the placeholder owner: a filled-in non-answer is not an owner,
    # and a role still is one.
    for value, must_flag in OWNER_PROBES:
        swapped = re.sub(r"^Decision owner:.*$", f"Decision owner: {value}", probe, count=1, flags=re.MULTILINE)
        if swapped == probe:
            problems.append("owner probe could not replace the 'Decision owner:' line in fixture_clean.md")
            break
        got = _counts(audit(swapped))
        want = {"NO_OWNER": 1} if must_flag else {}
        if got != want:
            problems.append(
                f"owner probe {value!r}: expected {want or 'no findings'}, got {got or 'no findings'}"
            )

        # The same vocabulary on the closing line, which is where the brief actually hands
        # itself over. Section 7's check cannot reach it: that regex is anchored to the
        # start of a line and this occurrence sits mid-sentence.
        head, sep, _ = probe.rstrip().rpartition("Decision owner: ")
        if not sep:
            problems.append("closing-owner probe could not find the closing line in fixture_clean.md")
            break
        swapped = f"{head}Decision owner: {value}\n"
        got = _counts(audit(swapped))
        if got != want:
            problems.append(
                f"closing-owner probe {value!r}: expected {want or 'no findings'}, "
                f"got {got or 'no findings'}"
            )

    # Regression guard for the unnamed loser: every option row says who absorbs the loss,
    # and a deferral, an extra column and a non-options table are all still legitimate.
    for table, expected in OPTION_TABLE_PROBES:
        swapped = _replace_options_table(probe, table)
        if swapped is None:
            problems.append("options-table probe could not find the options table in fixture_clean.md")
            break
        got = _counts(audit(swapped))
        want = {"OPTION_NO_LOSER": expected} if expected else {}
        if got != want:
            problems.append(
                f"options-table probe {table.splitlines()[0]!r}: expected {want or 'no findings'}, "
                f"got {got or 'no findings'}"
            )

    # Every finding has to say what to write instead. A finding that names only the defect
    # strands whoever has to fix it, which was the most common complaint against this
    # checker; without this assertion the remedy table can be emptied and nothing notices.
    missing = sorted(code for code in ALL_CODES if not REMEDY.get(code, "").strip())
    if missing:
        problems.append(f"rule codes with no 'what to write instead' line: {missing}")

    if problems:
        for p in problems:
            print(f"VERIFY FAIL: {p}", file=sys.stderr)
        return 1

    print(
        f"VERIFY PASS  clean: 0  worked example: 0  "
        f"dirty: {sum(EXPECTED_DIRTY.values())} findings / {len(EXPECTED_DIRTY)} codes  "
        f"empty-fields: {sum(EXPECTED_EMPTY.values())} findings / {len(EXPECTED_EMPTY)} codes  "
        f"all {len(ALL_CODES)} rule codes exercised  empty-field probes: 4/4  "
        f"short-quote probes: {len(SHORT_QUOTE_PROBES)}/{len(SHORT_QUOTE_PROBES)}  "
        f"owner probes: {2 * len(OWNER_PROBES)}/{2 * len(OWNER_PROBES)}  "
        f"options-table probes: {len(OPTION_TABLE_PROBES)}/{len(OPTION_TABLE_PROBES)}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="check_brief.py",
        description="Audit a finished Crux Brief for lean phrasing, judgment numbers, unlocated quotes and missing fields.",
    )
    parser.add_argument("brief", nargs="?", help="path to the Crux Brief markdown file")
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    parser.add_argument("--verify", action="store_true", help="run the bundled fixtures and assert the exact expected findings")
    args = parser.parse_args()

    if args.verify:
        if args.brief:
            die("check_brief: --verify takes no file argument")
        return verify()

    if not args.brief:
        die("check_brief: give a path to a Crux Brief, or use --verify")

    path = Path(args.brief).expanduser()
    return report(path, audit(read_brief(path)), args.json)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        die("check_brief: interrupted")
