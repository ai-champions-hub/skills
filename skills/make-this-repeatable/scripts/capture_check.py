#!/usr/bin/env python3
"""Validate a correction capture and emit the two files skill-creator needs.

Reads a capture JSON written by the model, checks it against the rules that a
model cannot check reliably by eye (verbatim quotes against the real transcript,
near-duplicate prohibitions, skill-name legality, the stop rule, and pairs of
fields that are each legal and jointly contradictory), and writes:

  skill-capture.md   the human-readable capture the user confirms
  evals.json         skill-creator's evals schema, one eval per observed opener,
                     carrying every durable assertion

Python 3.11, standard library only.

Exit codes
  0  capture is usable
  1  usage or file error
  2  STOP RULE: the corrections list is present and empty, so no skill should be built
  3  capture failed validation, including a malformed corrections key

Exit 2 means "the session ran clean". A missing, misspelled or wrongly typed
`corrections` key is NOT a clean session and exits 3, because reporting a broken
capture as a clean run is the worst answer this script can give.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_CAPTURE = SKILL_ROOT / "assets" / "example-capture.json"
EXAMPLE_TRANSCRIPT = SKILL_ROOT / "assets" / "example-transcript.txt"

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SCOPES = {"always", "this-task-only", "unclear"}
SOURCES = {"in-session", "silent-fix"}
DUP_THRESHOLD = 0.85
DENSITY_WARN = 12
MIN_QUOTE_WORDS = 4

TURN_SPLIT_RE = re.compile(r"^(?=(?:USER|HUMAN|ASSISTANT|CLAUDE)\s*:)", re.M | re.I)
USER_TURN_RE = re.compile(r"^(USER|HUMAN)\s*:", re.I)

SMART = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}


def die(msg: str, code: int) -> None:
    sys.stderr.write(msg.rstrip() + "\n")
    sys.exit(code)


def norm(text: str) -> str:
    for bad, good in SMART.items():
        text = text.replace(bad, good)
    text = text.lower()
    text = re.sub(r"[\s]+", " ", text)
    return text.strip(" \t\n.,;:!?\"'")


def word_multiset(text: str) -> list[str]:
    """The words of a prohibition, punctuation and order removed.

    Two prohibitions differing by one word -- P1 vs P2, spend vs impressions -- score
    near 1.0 on SequenceMatcher and are still two separate rules. Equal multisets are
    the cheap evidence that two lines really are one rule written twice.
    """
    return sorted(re.findall(r"[a-z0-9]+", norm(text)))


def is_durable(c: dict) -> bool:
    """True when a correction becomes a rule.

    `scope` qualifies `prohibition`: a correction scoped `this-task-only` was right for
    these documents, this week. It stays in the capture as evidence and is deliberately
    neither a `Never` line nor an assertion in evals.json -- a one-off graded on every
    future run fails runs for a reason that has nothing to do with the skill.
    """
    return c.get("scope") != "this-task-only"


def source_of(c: dict) -> str:
    """Where the correction's quote came from. Absent means the user typed it in the session.

    `silent-fix` is the answer to Step 5's third question -- "what did you fix silently that I
    did not catch?". The user corrected the output by hand and never said so, so their words
    exist, but they were said at the review and are not in the transcript. The quote is kept and
    marked unverified rather than checked; that is the only quote in a capture that is not
    matched against a USER turn.
    """
    src = c.get("source", "in-session")
    return src if isinstance(src, str) and src else "in-session"


def load_capture(path: Path) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        die(f"cannot read capture file {path}: {exc}", 1)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        die(f"capture file {path} is not valid JSON: line {exc.lineno} column {exc.colno}: {exc.msg}", 1)
    if not isinstance(data, dict):
        die(f"capture file {path} must contain a JSON object at the top level", 1)
    return data


def check(data: dict, transcript: str | None) -> tuple[list[str], list[str]]:
    """Return (errors, notes). A non-empty errors list means exit 3."""
    errors: list[str] = []
    notes: list[str] = []

    name = data.get("proposed_skill_name", "")
    if not isinstance(name, str) or not name:
        errors.append("proposed_skill_name is missing")
    else:
        low = name.lower()
        if not NAME_RE.match(name):
            errors.append(
                f"proposed_skill_name '{name}' is not a legal skill name: "
                "lowercase letters, digits and single hyphens only, no leading or trailing hyphen"
            )
        if len(name) > 64:
            errors.append(f"proposed_skill_name '{name}' is {len(name)} characters, the limit is 64")
        if "claude" in low or "anthropic" in low:
            errors.append(f"proposed_skill_name '{name}' contains a reserved word: claude, anthropic")

    for field in ("task_line", "output_format", "retrospective", "argues_against"):
        if not str(data.get(field, "")).strip():
            errors.append(f"{field} is empty; it is a required part of the capture")

    triggers = data.get("trigger_phrases") or []
    if not isinstance(triggers, list) or not triggers:
        errors.append("trigger_phrases is empty; a skill with no observed opener cannot be triggered")

    corrections = data.get("corrections")
    if not isinstance(corrections, list):
        errors.append("corrections must be a list")
        corrections = []

    seen_ids = set()
    for i, c in enumerate(corrections, start=1):
        tag = f"correction {i}"
        if not isinstance(c, dict):
            errors.append(f"{tag} is not an object")
            continue
        cid = c.get("id")
        if not isinstance(cid, int):
            errors.append(f"{tag}: id must be an integer")
        elif cid in seen_ids:
            errors.append(f"{tag}: duplicate id {cid}")
        else:
            seen_ids.add(cid)
        for field in ("quote", "where", "what_it_did", "what_was_wanted", "prohibition", "assertion"):
            if not str(c.get(field, "")).strip():
                errors.append(f"{tag}: {field} is empty")
        # what_it_did and what_was_wanted are the two halves of the evidence. If they say the
        # same thing, nothing was corrected and the prohibition below rests on nothing.
        did, wanted = str(c.get("what_it_did", "")), str(c.get("what_was_wanted", ""))
        if did.strip() and wanted.strip() and norm(did) == norm(wanted):
            errors.append(
                f"{tag}: what_it_did and what_was_wanted are the same sentence, so this records no "
                "correction. Write what the model produced, and separately what it should have "
                "produced."
            )
        q = str(c.get("quote", ""))
        if q.strip() and len(norm(q).split()) < MIN_QUOTE_WORDS:
            errors.append(
                f"{tag}: quote '{q}' is under {MIN_QUOTE_WORDS} words. A fragment is not a "
                "correction; quote the whole clause the user typed."
            )
        proh = str(c.get("prohibition", ""))
        if proh and not proh.strip().lower().startswith("never"):
            errors.append(f"{tag}: prohibition must start with 'Never'; got '{proh[:40]}'")
        scope = c.get("scope")
        if scope not in SCOPES:
            errors.append(f"{tag}: scope must be one of {sorted(SCOPES)}; got {scope!r}")
        # `source` says where the quote came from, and it is the only thing that can excuse a
        # quote the transcript does not contain. It is deliberately a closed set: a typo here
        # would otherwise read as "in-session" and send a silent fix back into the quote check.
        if "source" in c and c.get("source") not in SOURCES:
            errors.append(
                f"{tag}: source must be one of {sorted(SOURCES)}; got {c.get('source')!r}. Use "
                "'silent-fix' only for something the user corrected by hand and told you about "
                "when you asked Step 5's third question, and 'in-session' -- the default, so you "
                "can leave the field out -- for everything they typed during the session."
            )
        if not isinstance(c.get("repeat", False), bool):
            errors.append(f"{tag}: repeat must be true or false")
        # repeat=true means the user made this correction on two separate drafts. this-task-only
        # means it applied once. A capture asserting both says "this always applies" and "this
        # applies only once" of one rule, and the this-task-only half is the one that wins
        # downstream: the next run silently drops a rule the user meant to be permanent.
        if c.get("repeat") is True and scope == "this-task-only":
            errors.append(
                f"{tag}: repeat is true and scope is 'this-task-only'. A correction the user had "
                "to make twice cannot also be a one-off. Keep the scope 'always' and record their "
                "later view in 'where', for example '...; user later said this-task-only'."
            )
        elif scope == "unclear":
            notes.append(
                f"{tag} is still scoped 'unclear'"
                + (", and the user made it twice" if c.get("repeat") is True else "")
                + '. Ask the Step 2 question -- "would that have been wrong last time too?" -- '
                "before the handoff. Until it is answered its Never line is a guess, and it is "
                "marked as one in skill-capture.md."
            )

    # Every correction scoped this-task-only means the capture records no rule at all: no Never
    # line, and every eval in evals.json carries zero expectations, so the suite passes whatever
    # the skill produces. That is a legitimate stopping point -- references/what-to-mine.md sends
    # a lone one-off down the capture-1 / --merge path -- and not a validation failure. It is
    # never a finished handoff either, and an exit 0 with no comment reads exactly like one.
    scoped = [c for c in corrections if isinstance(c, dict)]
    if scoped and not any(is_durable(c) for c in scoped):
        notes.append(
            f"nothing durable: all {len(scoped)} corrections are scoped this-task-only, so "
            "skill-capture.md has no Never lines and every eval in evals.json carries zero "
            "expectations and would pass whatever the skill produced. Do not hand this over as a "
            "graded suite. Save it as capture-1.json and stop; rerun with --merge capture-1.json "
            "when the task recurs."
        )

    # Near-duplicate prohibitions: two rules that say the same thing dilute both.
    # The same words in a different arrangement is one rule written twice, and an error.
    # Similar wording with one word changed is a judgement call -- it is usually a second,
    # separate failure -- so it is a note: merging two corrections leaves one untested.
    prohibitions = [(c.get("id"), str(c.get("prohibition", ""))) for c in corrections if isinstance(c, dict)]
    for a in range(len(prohibitions)):
        for b in range(a + 1, len(prohibitions)):
            ratio = difflib.SequenceMatcher(None, norm(prohibitions[a][1]), norm(prohibitions[b][1])).ratio()
            if ratio < DUP_THRESHOLD:
                continue
            if word_multiset(prohibitions[a][1]) == word_multiset(prohibitions[b][1]):
                errors.append(
                    f"corrections {prohibitions[a][0]} and {prohibitions[b][0]} carry the same "
                    f"prohibition in the same words (similarity {ratio:.2f}); merge them or drop one"
                )
            else:
                notes.append(
                    f"corrections {prohibitions[a][0]} and {prohibitions[b][0]} are worded alike "
                    f"(similarity {ratio:.2f}) but do not use the same words. If they are two "
                    "separate failures, keep both: each correction needs its own Never line and its "
                    "own assertion. Merge them only if the user says they are one rule."
                )

    if len(corrections) > DENSITY_WARN:
        notes.append(
            f"{len(corrections)} corrections. Instruction adherence falls as instruction count rises, "
            "and dropped instructions outnumber garbled ones. Rank them and consider splitting into two skills."
        )

    # Input files. The emitted evals.json is unrunnable if an assertion talks about
    # input files and the eval carries none.
    files = data.get("input_files")
    if not isinstance(files, list):
        errors.append(
            "input_files must be a JSON list of the files the task ran on, relative to the skill "
            "root as skill-creator resolves them (evals/files/...); use [] only if the task "
            "genuinely had no input file"
        )
    elif any(not isinstance(f, str) or not f.strip() for f in files):
        errors.append("input_files entries must be non-empty strings")
    elif not files:
        needs_files = [
            c.get("id")
            for c in corrections
            if isinstance(c, dict)
            and re.search(r"\b(input|folder|file|document|attach)", str(c.get("assertion", "")), re.I)
        ]
        if needs_files:
            errors.append(
                f"assertion(s) {needs_files} refer to input files but input_files is empty, so the "
                "emitted eval hands the harness a prompt with no inputs and is graded on their "
                "contents. Name the files the task ran on, or rewrite the assertion."
            )

    # step_order and hand_checks are rendered straight into skill-capture.md. A wrong
    # type there either crashes the renderer or silently writes a garbled deliverable,
    # after the validation pass has already told the user the capture is sound.
    steps = data.get("step_order")
    if steps is not None and not isinstance(steps, list):
        errors.append(
            "step_order must be a JSON list of objects, each with a 'step' string and an optional "
            f"'asked_twice' boolean; got {type(steps).__name__}"
        )
    elif isinstance(steps, list):
        for i, s in enumerate(steps, start=1):
            if not isinstance(s, dict):
                errors.append(
                    f"step_order entry {i} must be an object with a 'step' string and an optional "
                    f"'asked_twice' boolean; got {type(s).__name__}"
                )
            elif not str(s.get("step", "")).strip():
                errors.append(f"step_order entry {i}: step is empty")
            elif not isinstance(s.get("asked_twice", False), bool):
                errors.append(f"step_order entry {i}: asked_twice must be true or false")

    hand = data.get("hand_checks")
    if hand is not None and not isinstance(hand, list):
        errors.append(
            "hand_checks must be a JSON list of strings, one per check the user did by hand; got "
            f"{type(hand).__name__}"
        )
    elif isinstance(hand, list) and any(not isinstance(h, str) or not h.strip() for h in hand):
        errors.append("hand_checks entries must be non-empty strings")

    prov = data.get("provenance_notes")
    if prov is not None and (
        not isinstance(prov, list) or any(not isinstance(p, str) or not p.strip() for p in prov)
    ):
        errors.append(
            "provenance_notes must be a JSON list of non-empty strings, one per note about how the "
            "evidence was handled, for example 'speaker labels added by the model, no words inside "
            "turns changed'"
        )

    # Silent fixes are evidence with no transcript source. They are legitimate and they are not
    # the same thing as an observed correction, so the difference is stated rather than left to
    # the reader of skill-capture.md to infer.
    dicts = [c for c in corrections if isinstance(c, dict)]
    silent = [c.get("id") for c in dicts if source_of(c) == "silent-fix"]
    if silent:
        notes.append(
            f"correction(s) {silent} are marked 'silent-fix': the user corrected these by hand "
            "and reported them when asked at the Step 5 review, so their quotes were said after "
            "the transcript ends and no check can confirm them. They are marked unverified in "
            "skill-capture.md and are otherwise treated as ordinary corrections."
        )
        if len(silent) == len(dicts):
            notes.append(
                "every correction in this capture is a silent fix, so nothing here was checked "
                "against the transcript. A user who fixes the output by hand has corrected it "
                "just as much as one who types, so this is a real capture -- but all of it rests "
                "on what they told you at the review. Read the quotes back to them before the "
                "handoff and say that none of them is verified."
            )

    # Verbatim check, against USER turns only. An assistant sentence attributed to the
    # user is precisely the self-authored interpretation this skill exists to prevent.
    if transcript is None:
        notes.append(
            "UNVERIFIED: no transcript supplied, so no quote or trigger phrase was checked against the "
            "source. Absence of a check is not evidence the quotes are wrong."
        )
    else:
        turns = TURN_SPLIT_RE.split(transcript)
        user_turns = [norm(t) for t in turns if USER_TURN_RE.match(t.strip())]
        if not user_turns:
            errors.append(
                "transcript has no USER: or HUMAN: turn markers, so no quote can be attributed to a "
                "speaker. Re-save it with 'USER:' and 'ASSISTANT:' at the start of each turn."
            )
            # With no USER turn to test against, every quote below would be reported as an
            # assistant's words. That is a false accusation of fabrication, not a finding.
            return errors, notes
        hay_user = "\n".join(user_turns)
        hay_all = norm(transcript)
        for t in triggers:
            if not isinstance(t, str):
                continue
            if norm(t) not in hay_user:
                if norm(t) in hay_all:
                    errors.append(
                        f"trigger phrase appears in an ASSISTANT turn, not in a USER turn: '{t}'"
                    )
                else:
                    errors.append(f"trigger phrase does not appear anywhere in the transcript: '{t}'")
        for c in corrections:
            if not isinstance(c, dict):
                continue
            q = str(c.get("quote", ""))
            if not q:
                continue
            if len(norm(q).split()) < MIN_QUOTE_WORDS:
                continue  # already reported above; the speaker check adds nothing
            # A silent fix was said at the Step 5 review, after the transcript was saved, so
            # there is nothing in the transcript to match it against. Refusing it would refuse
            # the answer to a question this skill instructs you to ask. It is recorded instead,
            # marked unverified, and the two ways the label can be wrong are reported.
            if source_of(c) == "silent-fix":
                if norm(q) in hay_user:
                    notes.append(
                        f"correction {c.get('id')} is marked source 'silent-fix', but its quote is "
                        "a verbatim span of a USER turn, so the user did type it in the session. "
                        "Set source to 'in-session' so the record shows the quote was checked "
                        "rather than taken on trust."
                    )
                elif norm(q) in hay_all:
                    notes.append(
                        f"correction {c.get('id')} is marked source 'silent-fix', and its quote is "
                        "a verbatim span of an ASSISTANT turn. A silent fix is still recorded in "
                        "the user's own words -- what they told you they had changed -- not in the "
                        "model's. Read it back at Step 5 and replace it with their sentence if it "
                        "is not theirs."
                    )
                continue
            if norm(q) not in hay_user:
                if norm(q) in hay_all:
                    errors.append(
                        f"correction {c.get('id')}: quote appears in an ASSISTANT turn, not in a "
                        f"USER turn: '{q}'. Quote the user's own reply to it instead. If they "
                        "never typed one because they corrected the output by hand, that is a "
                        "silent fix: quote what they told you they changed and add "
                        '"source": "silent-fix" to this correction.'
                    )
                else:
                    errors.append(
                        f"correction {c.get('id')}: quote does not appear anywhere in the "
                        f"transcript: '{q}'. Two ways out, and they are different. If the user "
                        "typed it, this is a paraphrase: find their exact words in the transcript "
                        "and paste those, because a reconstruction reads as verbatim once it is "
                        "written down. If it came from Step 5's third question -- they fixed it "
                        "by hand and never said so -- add "
                        '"source": "silent-fix" to this correction and rerun; the quote is then '
                        "kept as their report of what they changed and marked unverified in "
                        "skill-capture.md, and it earns its Never line and its assertion like any "
                        "other correction."
                    )

    return errors, notes


def render_markdown(data: dict, notes: list[str], transcript_used: bool) -> str:
    corrections = data.get("corrections", [])
    steps = data.get("step_order", []) or []
    checks = data.get("hand_checks", []) or []
    out: list[str] = []
    a = out.append

    a(f"# Correction capture: {data.get('proposed_skill_name','')}")
    a("")
    a(f"**Task line.** {data.get('task_line','')}")
    a("")
    a(f"**Output format.** {data.get('output_format','')}")
    a("")
    files = [str(f) for f in (data.get("input_files") or []) if str(f).strip()]
    a("**Input files.** " + (", ".join(files) if files else "none; the task ran on no input file"))
    a("")
    a("**Trigger phrases, verbatim as typed.**")
    a("")
    for t in data.get("trigger_phrases", []):
        a(f"- \"{t}\"")
    a("")
    a("## Corrections")
    a("")
    a("| # | What they said, verbatim | Where | Happened again | Source | Scope |")
    a("|---|---|---|---|---|---|")
    for c in corrections:
        q = str(c.get("quote", "")).replace("|", "\\|")
        w = str(c.get("where", "")).replace("|", "\\|")
        # Step 5 asks the user to point at any quote marked unverified, so every row says which
        # it is: a silent fix has nothing to check it against, and neither does any quote when
        # no transcript was supplied.
        if source_of(c) == "silent-fix":
            src = "silent fix, unverified"
        else:
            src = "in session, verified" if transcript_used else "in session, unverified"
        a(f"| {c.get('id')} | \"{q}\" | {w} | {'yes' if c.get('repeat') else 'no'} | {src} | "
          f"{c.get('scope')} |")
    a("")
    durable = [c for c in corrections if is_durable(c)]
    context_only = [c for c in corrections if not is_durable(c)]
    a("## Never section, one line per durable correction")
    a("")
    if durable:
        for c in durable:
            flags = []
            if c.get("scope") == "unclear":
                flags.append("scope still unclear: ask whether it would have been wrong last time "
                             "before this becomes a rule")
            if source_of(c) == "silent-fix":
                flags.append("from a fix the user made by hand and reported at the review; the "
                             "quote is their report of it, not a span of the transcript")
            flag = ("  <- " + "; ".join(flags)) if flags else ""
            a(f"- {c.get('prohibition')} (from correction {c.get('id')}){flag}")
    else:
        a("None. Every correction here is scoped this-task-only, so nothing durable has been "
          "shown yet. Save this capture as `capture-1.json` and stop; when the task recurs, run "
          "the check again with `--merge capture-1.json`. A prohibition that turns up in both is "
          "the one worth writing down.")
    a("")
    a("## Assertions, already written, one per durable correction")
    a("")
    a("These are the expectations in `evals.json`. Every eval run is graded on all of them.")
    a("")
    if durable:
        for c in durable:
            a(f"- From correction {c.get('id')}: {c.get('assertion')}")
    else:
        a("None, for the same reason.")
    a("")
    if context_only:
        a("## Recorded as context, not as rules")
        a("")
        a("Scoped `this-task-only`: right for these documents, this week. Kept here as evidence "
          "and deliberately absent from the `Never` section and from `evals.json`. A one-off "
          "graded on every future run fails runs for a reason unrelated to the skill.")
        a("")
        for c in context_only:
            a(f"- Correction {c.get('id')}: {c.get('prohibition')}")
        a("")
    a("## Step order")
    a("")
    if steps:
        for s in steps:
            flag = "  <- had to be asked for twice" if s.get("asked_twice") else ""
            a(f"1. {s.get('step')}{flag}")
    else:
        a("None recorded.")
    a("")
    a("## Checks the user did by hand")
    a("")
    if checks:
        for h in checks:
            a(f"- {h}")
    else:
        a("None recorded. Nothing was independently verified, which is itself worth saying out loud.")
    a("")
    a("## Retrospective: what this would have got wrong on last month's version of the task")
    a("")
    a(str(data.get("retrospective", "")))
    a("")
    a("## What this capture argues against")
    a("")
    a(str(data.get("argues_against", "")))
    a("")
    a("## Provenance")
    a("")
    a(f"- Quotes checked against a transcript: {'yes' if transcript_used else 'no'}")
    for p in data.get("provenance_notes") or []:
        a(f"- {p}")
    for n in notes:
        a(f"- {n}")
    a("")
    return "\n".join(out)


def render_evals(data: dict) -> dict:
    """One eval per distinct trigger phrase, carrying every assertion.

    Every durable correction came out of the same task, so the assertions all apply to the same run.
    Emitting one eval per correction would run the identical prompt N times and burn N baseline
    runs for no extra coverage. One run per observed opener, graded on all of them, is the
    regression suite the corrections actually describe.
    """
    assertions = [
        str(c.get("assertion", ""))
        for c in data.get("corrections", [])
        if isinstance(c, dict) and is_durable(c)
    ]
    prompts: list[str] = []
    for t in data.get("trigger_phrases", []):
        if isinstance(t, str) and t not in prompts:
            prompts.append(t)
    evals = [
        {
            "id": i,
            "prompt": p,
            "expected_output": str(data.get("output_format", "")),
            "files": [str(f) for f in (data.get("input_files") or []) if str(f).strip()],
            "expectations": list(assertions),
        }
        for i, p in enumerate(prompts, start=1)
    ]
    return {"skill_name": data.get("proposed_skill_name", ""), "evals": evals}


def merge_captures(data: dict, prior: dict) -> tuple[dict, list[str]]:
    """Union two captures of the same task. Returns (merged, notes).

    A prohibition that appears in BOTH captures is the durable one: the user hit it
    on two separate instances of the task. It survives once, marked repeat=True and
    scoped always -- a correction that recurred is not this-task-only, and the earlier
    scope is kept in `where` rather than discarded.
    A near-duplicate WITHIN one capture is still an error; check() catches that.
    """
    notes: list[str] = []
    merged = dict(data)
    a = [c for c in prior.get("corrections", []) if isinstance(c, dict)]
    b = [c for c in data.get("corrections", []) if isinstance(c, dict)]
    if not a:
        die("--merge: the prior capture has no usable corrections to merge", 1)

    out: list[dict] = [dict(c) for c in a]
    for cb in b:
        match = None
        near: list[tuple[dict, float]] = []
        for ca in out:
            pa = str(ca.get("prohibition", ""))
            pb = str(cb.get("prohibition", ""))
            ratio = difflib.SequenceMatcher(None, norm(pa), norm(pb)).ratio()
            if ratio < DUP_THRESHOLD:
                continue
            # Same words means the user hit one rule twice. One word different -- P1 vs P2 --
            # is a second rule, and merging it would silently drop its quote and its assertion
            # while claiming as evidence that the user hit the same thing twice.
            if word_multiset(pa) == word_multiset(pb):
                match = ca
                break
            near.append((ca, ratio))
        if match is None:
            for ca, ratio in near:
                notes.append(
                    f"prohibition '{str(cb.get('prohibition',''))[:60]}' is worded like "
                    f"'{str(ca.get('prohibition',''))[:60]}' (similarity {ratio:.2f}) but does not "
                    "use the same words, so both were kept and neither was marked repeat=true. "
                    "Merge them by hand only if the user says they are one rule."
                )
            out.append(dict(cb))
        else:
            match["repeat"] = True
            match["where"] = f"{match.get('where','')}; and again in the later session: {cb.get('where','')}"
            notes.append(
                f"prohibition '{str(match.get('prohibition',''))[:60]}' appears in both captures; "
                "promoted to repeat=true. Corrections seen twice across separate runs are the durable ones."
            )
            # repeat=true and this-task-only cannot both hold, and the recurrence is exactly the
            # evidence a this-task-only or unclear scope was waiting for. Promote it, and keep the
            # earlier scope in `where` rather than rewriting the record silently.
            earlier = [sc for sc in (match.get("scope"), cb.get("scope")) if sc in SCOPES and sc != "always"]
            if earlier:
                match["scope"] = "always"
                match["where"] += (
                    f"; scoped {' and '.join(sorted(set(earlier)))} before the recurrence, "
                    "promoted to always because it happened again"
                )
                notes.append(
                    f"prohibition '{str(match.get('prohibition',''))[:60]}' was scoped "
                    f"{' and '.join(sorted(set(earlier)))} and recurred in a separate session; scope "
                    "promoted to always. The earlier scope is recorded in 'where', not discarded."
                )
    for i, c in enumerate(out, start=1):
        c["id"] = i
    merged["corrections"] = out

    for key in ("trigger_phrases", "hand_checks", "input_files", "provenance_notes"):
        seen: list = []
        for src in (prior, data):
            val = src.get(key)
            if val is None:
                continue
            # A string here would union character by character and reach the renderer as
            # one bullet per letter, with check() seeing a list of legal-looking entries.
            if not isinstance(val, list):
                die(f"--merge: {key} must be a JSON list in both captures; got {type(val).__name__}", 3)
            for item in val:
                if item not in seen:
                    seen.append(item)
        merged[key] = seen
    steps = list(prior.get("step_order") or [])
    for s in data.get("step_order") or []:
        if s not in steps:
            steps.append(s)
    merged["step_order"] = steps
    notes.append(
        f"merged {len(a)} prior corrections with {len(b)} from this session into {len(out)}. "
        "Only the ones marked repeat=true survived two separate instances of the task."
    )
    return merged, notes


def run(
    capture_path: Path,
    transcript_path: Path | None,
    out_dir: Path,
    quiet: bool = False,
    merge_path: Path | None = None,
) -> dict:
    data = load_capture(capture_path)
    merge_notes: list[str] = []
    if merge_path is not None:
        data, merge_notes = merge_captures(data, load_capture(merge_path))

    # A missing or wrongly typed key is a broken capture, not a clean session.
    # Reporting it as exit 2 would tell the user their session needed no corrections.
    if "corrections" not in data:
        die(
            "capture has no 'corrections' key at all. This is a MALFORMED capture, NOT a clean "
            "session -- do not report the stop rule. Check the key spelling and rerun.",
            3,
        )
    corrections = data["corrections"]
    if not isinstance(corrections, list):
        die(
            f"'corrections' must be a JSON list, got {type(corrections).__name__}. MALFORMED "
            "capture, NOT a clean session -- do not report the stop rule.",
            3,
        )
    if len(corrections) == 0:
        die(
            "STOP RULE: the corrections list is present and empty. A task that needed no correction "
            "does not need a skill. Report that the session ran clean and build nothing.",
            2,
        )

    transcript = None
    if transcript_path is not None:
        try:
            transcript = transcript_path.read_text(encoding="utf-8")
        except OSError as exc:
            die(f"cannot read transcript {transcript_path}: {exc}", 1)

    errors, notes = check(data, transcript)
    notes = merge_notes + notes
    if errors:
        sys.stderr.write("capture failed validation:\n")
        for e in errors:
            sys.stderr.write(f"  - {e}\n")
        sys.exit(3)

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        md_path = out_dir / "skill-capture.md"
        ev_path = out_dir / "evals.json"
        md_path.write_text(render_markdown(data, notes, transcript is not None), encoding="utf-8")
        ev_path.write_text(json.dumps(render_evals(data), indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        die(f"cannot write output into {out_dir}: {exc}", 1)

    if not quiet:
        print(f"corrections: {len(corrections)}")
        print(f"asked for twice, or fixed by hand twice: {sum(1 for c in corrections if c.get('repeat'))}")
        print(f"silent fixes reported at the review: "
              f"{sum(1 for c in corrections if source_of(c) == 'silent-fix')}")
        print(f"scoped this-task-only: {sum(1 for c in corrections if c.get('scope') == 'this-task-only')}")
        print(f"quotes checked against a transcript: {'yes' if transcript is not None else 'no'}")
        for n in notes:
            print(f"note: {n}")
        print(f"wrote {md_path}")
        print(f"wrote {ev_path}")
    return {"md": out_dir / "skill-capture.md", "evals": out_dir / "evals.json", "data": data}


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        die(f"--verify failed: {msg}", 3)


def verify() -> None:
    """Assert the worked example in SKILL.md, by checking the OUTPUT files."""
    # --verify asserts the fixture AND that SKILL.md and what-to-mine.md still print a runnable
    # command, so it reads all four. A half-copied skill directory has to say which file is
    # missing rather than raise a traceback out of the middle of the run.
    for p in (EXAMPLE_CAPTURE, EXAMPLE_TRANSCRIPT, SKILL_ROOT / "SKILL.md",
              SKILL_ROOT / "references" / "what-to-mine.md"):
        if not p.exists():
            die(
                f"--verify failed: missing {p}. --verify checks the bundled fixture and the two "
                "instruction files against each other, so it needs the whole skill directory: "
                "assets/, references/ and SKILL.md alongside scripts/.",
                1,
            )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        res = run(EXAMPLE_CAPTURE, EXAMPLE_TRANSCRIPT, tmp_path, quiet=True)

        evals = json.loads(res["evals"].read_text(encoding="utf-8"))
        _expect(evals["skill_name"] == "manager-letter-change-note",
                f"skill_name in evals.json is {evals['skill_name']!r}")
        _expect(len(evals["evals"]) == 2, f"expected 2 eval prompts, got {len(evals['evals'])}")
        _expect([e["id"] for e in evals["evals"]] == [1, 2], "eval ids are not 1..2")
        _expect(evals["evals"][0]["prompt"].startswith("can you go through these manager letters"),
                "eval 1 prompt is not the verbatim opener")
        for e in evals["evals"]:
            _expect(len(e["expectations"]) == 4,
                    f"eval {e['id']} carries {len(e['expectations'])} assertions, expected 4")
            for a in e["expectations"]:
                _expect(bool(a.strip()), f"eval {e['id']} has a blank assertion")
        _expect(
            any("no change" in a.lower() for a in evals["evals"][0]["expectations"]),
            "the omitted-manager assertion is missing from evals.json",
        )

        for e in evals["evals"]:
            _expect(bool(e["files"]), f"eval {e['id']} carries no input files; the assertions name a "
                                      "folder, so the eval would be ungradeable")

        md = res["md"].read_text(encoding="utf-8")
        never_lines = [l for l in md.splitlines() if l.startswith("- Never")]
        _expect(len(never_lines) == 4, f"expected 4 Never lines in skill-capture.md, got {len(never_lines)}")
        _expect(md.count("had to be asked for twice") == 1,
                "expected exactly one step marked as asked for twice")
        _expect("Quotes checked against a transcript: yes" in md, "provenance line is wrong")
        _expect("**Input files.** evals/files/manager-letters-q2/" in md,
                "skill-capture.md carries no Input files line, but the skeleton in "
                "references/handoff-to-skill-creator.md says the script writes one")

        # The command in Step 4 mixes two path bases: the script sits in the skill directory,
        # capture.json in the working directory. Printed as one bare relative line it runs from
        # neither -- and from the working directory python's own exit 2 reads as the stop rule.
        skill_md = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        mine_md = (SKILL_ROOT / "references" / "what-to-mine.md").read_text(encoding="utf-8")
        for label, text in (("SKILL.md", skill_md), ("references/what-to-mine.md", mine_md)):
            _expect("python3 scripts/capture_check.py" not in text,
                    f"{label} prints the script path relative to the skill directory and the "
                    "capture path relative to the working directory, so the command runs from "
                    "neither")
        _expect('"$SKILL_DIR/scripts/capture_check.py" capture.json' in skill_md,
                "the Step 4 command no longer shows the skill-directory prefix that makes it run")

        base = json.loads(EXAMPLE_CAPTURE.read_text(encoding="utf-8"))

        def _case(mutate, args_extra, want, label) -> None:
            d = json.loads(json.dumps(base))
            mutate(d)
            p = tmp_path / "case.json"
            p.write_text(json.dumps(d), encoding="utf-8")
            code = _subrun([str(p), *args_extra, "--out", str(tmp_path)])
            _expect(code == want, f"{label} should exit {want}, exited {code}")

        with_t = ["--transcript", str(EXAMPLE_TRANSCRIPT)]

        # The stop rule fires ONLY on a present-and-empty corrections list.
        _case(lambda d: d.__setitem__("corrections", []), [], 2, "empty corrections list")
        # A malformed corrections key is not a clean session and must not exit 2.
        _case(lambda d: d.pop("corrections"), [], 3, "missing corrections key")
        _case(lambda d: d.__setitem__("corrections", "four of them"), [], 3, "corrections as a string")
        _case(lambda d: d.__setitem__("corrections", {}), [], 3, "corrections as an object")

        # A quote the transcript does not contain must be rejected.
        _case(lambda d: d["corrections"][0].__setitem__(
            "quote", "that is not what any human said in this session"),
            with_t, 3, "unverifiable quote")
        # A sentence the ASSISTANT said, attributed to the user, must be rejected.
        _case(lambda d: d["corrections"][0].__setitem__(
            "quote", "produced a one-page summary organised by manager"),
            with_t, 3, "assistant-sourced quote")
        # A fragment is not a correction.
        _case(lambda d: d["corrections"][0].__setitem__("quote", "no"), with_t, 3, "two-letter quote")
        _case(lambda d: d["corrections"][0].__setitem__("quote", "no I need"), with_t, 3,
              "three-word quote")
        # A trigger phrase the user never typed must be rejected.
        _case(lambda d: d["trigger_phrases"].append("quarterly manager letter analysis"),
              with_t, 3, "invented trigger phrase")
        # Assertions naming an input folder with no input_files make an ungradeable eval.
        _case(lambda d: d.__setitem__("input_files", []), with_t, 3, "empty input_files")
        _case(lambda d: d.pop("input_files"), with_t, 3, "missing input_files")

        # Fields that are individually legal and jointly contradictory.
        # repeat=true says the user made it on two drafts; this-task-only says it applied once.
        _case(lambda d: d["corrections"][2].__setitem__("scope", "this-task-only"),
              with_t, 3, "repeat=true scoped this-task-only")
        # What the model produced and what was wanted cannot be the same sentence.
        _case(lambda d: d["corrections"][0].__setitem__(
            "what_was_wanted", d["corrections"][0]["what_it_did"]),
            with_t, 3, "what_it_did identical to what_was_wanted")
        _case(lambda d: d["corrections"][0].pop("what_was_wanted"), with_t, 3,
              "missing what_was_wanted")

        # The answer to Step 5's third question -- "what did you fix silently that I did not
        # catch?" -- is a correction whose quote was said after the transcript ends. Refusing it
        # would refuse the answer to a question this skill instructs you to ask.
        silent = json.loads(json.dumps(base))
        silent["corrections"].append({
            "id": 5,
            "quote": "I re-sorted the rows by AUM before I sent it, largest first",
            "where": "not said in the session; their answer at the Step 5 review to what did you "
                     "fix silently that I did not catch",
            "what_it_did": "Left the Changes rows in the order the letters were read",
            "what_was_wanted": "Changes rows ordered by AUM, largest first",
            "prohibition": "Never leave the Changes rows in reading order; sort them by AUM, "
                           "largest first.",
            "repeat": False,
            "scope": "always",
            "source": "silent-fix",
            "assertion": "The Changes rows are ordered by AUM, largest first.",
        })
        silent_p = tmp_path / "silent-fix.json"
        silent_p.write_text(json.dumps(silent), encoding="utf-8")
        res_silent = run(silent_p, EXAMPLE_TRANSCRIPT, tmp_path / "silent-fix", quiet=True)
        smd = res_silent["md"].read_text(encoding="utf-8")
        _expect(len([l for l in smd.splitlines() if l.startswith("- Never")]) == 5,
                "a silent fix reported at the Step 5 review must earn its Never line like any "
                "other correction")
        _expect("silent fix, unverified" in smd,
                "the silent fix's quote is not marked unverified, so an unchecked quote is "
                "presented as a checked one")
        _expect("in session, verified" in smd,
                "the quotes that were checked are no longer marked as checked")
        for e in json.loads(res_silent["evals"].read_text(encoding="utf-8"))["evals"]:
            _expect(len(e["expectations"]) == 5,
                    f"eval {e['id']} carries {len(e['expectations'])} assertions; a silent fix is "
                    "graded like any other durable correction")

        # Without the label it is still a quote nobody can find, and the refusal has to say how
        # to get out of it: this is the one refusal that can deadlock the skill.
        unlabelled = json.loads(json.dumps(silent))
        unlabelled["corrections"][4].pop("source")
        unlabelled_p = tmp_path / "unlabelled-silent-fix.json"
        unlabelled_p.write_text(json.dumps(unlabelled), encoding="utf-8")
        code, err = _subrun_err([str(unlabelled_p), *with_t, "--out", str(tmp_path)])
        _expect(code == 3, f"an unfindable quote with no source label should exit 3, exited {code}")
        _expect('"source": "silent-fix"' in err,
                "the refusal for an unfindable quote does not name the way out of it")
        # A typo in the label, or a value of the wrong type, must not read as in-session and
        # send a silent fix back into the check it cannot pass.
        _case(lambda d: d["corrections"][0].__setitem__("source", "silent fix"),
              with_t, 3, "misspelled source")
        _case(lambda d: d["corrections"][0].__setitem__("source", 5), with_t, 3,
              "source of the wrong type")

        # The label is not a way past the quote rule: a quote that IS in the transcript is
        # reported as mislabelled, in the capture the user reads at Step 5.
        mislabelled = json.loads(json.dumps(base))
        mislabelled["corrections"][0]["source"] = "silent-fix"
        mis_p = tmp_path / "mislabelled.json"
        mis_p.write_text(json.dumps(mislabelled), encoding="utf-8")
        mis_md = run(mis_p, EXAMPLE_TRANSCRIPT, tmp_path / "mislabelled", quiet=True)["md"].read_text(
            encoding="utf-8")
        _expect("did type it in the session" in mis_md,
                "a silent-fix label on a quote the user demonstrably typed is not reported")
        laundered = json.loads(json.dumps(silent))
        laundered["corrections"][4]["quote"] = "produced a one-page summary organised by manager"
        laundered_p = tmp_path / "laundered.json"
        laundered_p.write_text(json.dumps(laundered), encoding="utf-8")
        laundered_md = run(laundered_p, EXAMPLE_TRANSCRIPT, tmp_path / "laundered", quiet=True)[
            "md"].read_text(encoding="utf-8")
        _expect("verbatim span of an ASSISTANT turn" in laundered_md,
                "the model's own sentence, labelled a silent fix, enters the record unremarked")

        # A this-task-only correction is evidence, not a rule: no Never line, no assertion
        # graded on every future run, and still present in the capture as context.
        one_off = json.loads(json.dumps(base))
        one_off["corrections"][3]["scope"] = "this-task-only"
        one_off_p = tmp_path / "one-off.json"
        one_off_p.write_text(json.dumps(one_off), encoding="utf-8")
        res_one = run(one_off_p, EXAMPLE_TRANSCRIPT, tmp_path / "one-off", quiet=True)
        omd = res_one["md"].read_text(encoding="utf-8")
        _expect(len([l for l in omd.splitlines() if l.startswith("- Never")]) == 3,
                "a this-task-only correction must not produce a Never line")
        _expect("## Recorded as context, not as rules" in omd,
                "a this-task-only correction must still be recorded, as context")
        _expect(str(one_off["corrections"][3]["prohibition"]) in omd,
                "the this-task-only prohibition was dropped from the capture altogether")
        for e in json.loads(res_one["evals"].read_text(encoding="utf-8"))["evals"]:
            _expect(len(e["expectations"]) == 3,
                    f"eval {e['id']} carries {len(e['expectations'])} assertions; a this-task-only "
                    "correction must not be graded on every future run")

        # An unanswered scope still produces its Never line, flagged as the guess it is.
        unclear = json.loads(json.dumps(base))
        unclear["corrections"][0]["scope"] = "unclear"
        unclear_p = tmp_path / "unclear.json"
        unclear_p.write_text(json.dumps(unclear), encoding="utf-8")
        umd = run(unclear_p, EXAMPLE_TRANSCRIPT, tmp_path / "unclear", quiet=True)["md"].read_text(
            encoding="utf-8")
        _expect(len([l for l in umd.splitlines() if l.startswith("- Never")]) == 4,
                "an unclear scope must still produce its Never line")
        _expect("scope still unclear" in umd,
                "the unclear Never line is not flagged in skill-capture.md as the guess it is")

        # Every correction scoped this-task-only: a documented stopping point rather than an
        # error, but the evals.json it writes grades nothing and must say so out loud.
        nothing = json.loads(json.dumps(base))
        for c in nothing["corrections"]:
            c["repeat"] = False
            c["scope"] = "this-task-only"
        nothing_p = tmp_path / "nothing-durable.json"
        nothing_p.write_text(json.dumps(nothing), encoding="utf-8")
        res_nothing = run(nothing_p, EXAMPLE_TRANSCRIPT, tmp_path / "nothing-durable", quiet=True)
        nmd = res_nothing["md"].read_text(encoding="utf-8")
        _expect("carries zero expectations" in nmd,
                "a capture with no durable correction emits an evals.json that grades nothing; "
                "the capture must say so rather than exit 0 in silence")
        for e in json.loads(res_nothing["evals"].read_text(encoding="utf-8"))["evals"]:
            _expect(e["expectations"] == [],
                    f"eval {e['id']} carries expectations from a this-task-only correction")

        # The documented capture-1 / capture-2 path: a lone this-task-only correction that
        # recurs. --merge promotes repeat, so it must promote scope too, or the capture it
        # writes contradicts itself and fails its own validation.
        prior_one_off = json.loads(json.dumps(base))
        prior_one_off["corrections"][0]["scope"] = "this-task-only"
        prior_p = tmp_path / "prior-one-off.json"
        prior_p.write_text(json.dumps(prior_one_off), encoding="utf-8")
        again = json.loads(json.dumps(base))
        again["corrections"] = [json.loads(json.dumps(base["corrections"][0]))]
        again_p = tmp_path / "again.json"
        again_p.write_text(json.dumps(again), encoding="utf-8")
        promoted_dir = tmp_path / "promoted"
        code = _subrun([str(again_p), "--merge", str(prior_p), "--out", str(promoted_dir)])
        _expect(code == 0,
                f"--merge of a recurring this-task-only correction should exit 0, exited {code}")
        pmd = (promoted_dir / "skill-capture.md").read_text(encoding="utf-8")
        _expect(len([l for l in pmd.splitlines() if l.startswith("- Never")]) == 4,
                "the recurring correction should have been promoted into the Never section")
        _expect("## Recorded as context, not as rules" not in pmd,
                "nothing should be left scoped this-task-only after the recurrence")
        _expect("promoted to always" in pmd,
                "the promotion is not recorded in the capture, so the record was rewritten silently")

        # A transcript with no speaker markers cannot attribute anything.
        flat = tmp_path / "flat.txt"
        flat.write_text(EXAMPLE_TRANSCRIPT.read_text(encoding="utf-8").replace("USER:", "").replace(
            "ASSISTANT:", ""), encoding="utf-8")
        code = _subrun([str(EXAMPLE_CAPTURE), "--transcript", str(flat), "--out", str(tmp_path)])
        _expect(code == 3, f"transcript with no speaker markers should exit 3, exited {code}")

        # --merge promotes a prohibition seen in two separate sessions to repeat=true.
        later = json.loads(json.dumps(base))
        later["corrections"] = [json.loads(json.dumps(base["corrections"][0]))]
        later["corrections"][0]["repeat"] = False
        later_p = tmp_path / "later.json"
        later_p.write_text(json.dumps(later), encoding="utf-8")
        merged_dir = tmp_path / "merged"
        code = _subrun([str(later_p), "--merge", str(EXAMPLE_CAPTURE), "--out", str(merged_dir)])
        _expect(code == 0, f"--merge of two captures should exit 0, exited {code}")
        mmd = (merged_dir / "skill-capture.md").read_text(encoding="utf-8")
        _expect(len([l for l in mmd.splitlines() if l.startswith("- Never")]) == 4,
                "merge should union to 4 distinct prohibitions, not 5")
        _expect(mmd.count("| yes |") == 2,
                "merge should mark the shared prohibition and the twice-asked one as repeated")

    print("--verify passed: 4 corrections, 4 Never lines, 4 assertions across 2 eval prompts each "
          "carrying input files, 1 step asked for twice; stop rule exits 2; malformed corrections "
          "key, assistant-sourced quote, short quote, invented trigger, empty input_files, an "
          "unmarked transcript, a misspelled source, repeat=true scoped this-task-only and a "
          "what_it_did equal to what_was_wanted all exit 3; an unfindable quote is refused with "
          "the source: silent-fix way out named in the refusal; a silent fix reported at the "
          "Step 5 review keeps its Never line and its assertion and is marked unverified, and a "
          "silent-fix label on a quote that IS in the transcript is reported as mislabelled; "
          "a this-task-only correction yields no Never line and no eval assertion but is kept as "
          "context; an unclear one keeps its Never line, flagged; a capture with nothing durable "
          "says its evals grade nothing; --merge unions to 4, promotes the shared prohibition and "
          "promotes its scope with it; skill-capture.md carries its Input files line and the "
          "documented command carries both of its path bases")


def _subrun(args: list[str]) -> int:
    return _subrun_err(args)[0]


def _subrun_err(args: list[str]) -> tuple[int, str]:
    import subprocess

    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), *args],
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stderr


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Validate a correction capture and emit skill-capture.md and evals.json."
    )
    ap.add_argument("capture", nargs="?", help="path to the capture JSON")
    ap.add_argument("--transcript", help="path to the conversation transcript, for verbatim checking")
    ap.add_argument("--out", default=".", help="directory to write outputs into (default: current directory)")
    ap.add_argument(
        "--merge",
        metavar="PRIOR_CAPTURE.json",
        help="a capture from an earlier instance of the same task; corrections appearing in both "
        "are merged and marked repeat=true",
    )
    ap.add_argument("--verify", action="store_true", help="assert the worked example in SKILL.md")
    args = ap.parse_args()

    if args.verify:
        verify()
        return
    if not args.capture:
        die("no capture file given. Usage: capture_check.py capture.json --transcript t.txt --out ./", 1)

    where = Path.cwd()
    capture_path = Path(args.capture)
    if not capture_path.exists():
        die(
            f"capture file not found: {capture_path}, looking from {where}. The script and the "
            "capture live in different places: the script is inside this skill's own directory, "
            "and capture.json is wherever you wrote it. Run the command from the directory "
            "holding capture.json and give the script's full path, as Step 4 of SKILL.md shows.",
            1,
        )
    transcript_path = Path(args.transcript) if args.transcript else None
    if transcript_path is not None and not transcript_path.exists():
        die(
            f"transcript not found: {transcript_path}, looking from {where}. Give its path "
            "relative to that directory, or the full path. To run without one, drop the "
            "--transcript argument: every quote is then reported unverified rather than checked.",
            1,
        )
    merge_path = Path(args.merge) if args.merge else None
    if merge_path is not None and not merge_path.exists():
        die(
            f"prior capture not found: {merge_path}, looking from {where}. --merge takes the "
            "capture you saved from an earlier instance of the same task; drop the argument to "
            "check this capture on its own.",
            1,
        )

    run(capture_path, transcript_path, Path(args.out), merge_path=merge_path)


if __name__ == "__main__":
    main()
