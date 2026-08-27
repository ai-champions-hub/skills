#!/usr/bin/env python3
"""Lock decision criteria before options are visible, then score against the lock.

Standard library only. Python 3.11.
Bundled files resolve from __file__; outputs go to --out (default: current directory).

The lock hash covers the criteria, the weights, the scale, the timestamps, the version,
the recorded prior and the full change log. Editing any of them breaks it.
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import io
import json
import math
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
ASSETS = SKILL_ROOT / "assets"

SCHEMA = "scorecard-before-you-look/lock/2"

SCALE_DEFAULT = {
    "null": "Not assessed yet. Blocks scoring for that option; it is not a low score.",
    "0": "Assessed, and the evidence contradicts the criterion.",
    "1": "Weak or indirect evidence only.",
    "2": "Meets the stated minimum. Evidence is direct.",
    "3": "Clearly above the minimum. Evidence is direct.",
    "4": "Best available. Evidence is direct and independently verified.",
}
MAX_SCORE = 4
MAX_CRITERIA = 7  # the ceiling SKILL.md states; past it the swing comparison stops being honest
SOLO_DECISIVE_THRESHOLD = 50.0  # a weight above this can outvote every other criterion combined
DISAGREEMENT_SPREAD = 2  # scorers this far apart on one cell are flagged, not averaged away

REQUIRED_CRITERION_KEYS = ("id", "name", "definition", "evidence", "minimum", "swing")

# Every top-level key the criteria file may carry. Anything else is warned about rather than
# swallowed: a key the script does not read looks like it worked and changes nothing.
SPEC_KEYS = (
    "decision",
    "decided_by",
    "domain",
    "criteria",
    "scale",
    "expected_winner",
    "expected_winner_would_lose_if",
    "options_already_visible",
)

LOCK_FILE_RE = re.compile(r"^scorecard-lock-v(\d+)\.json$")


class ScorecardError(Exception):
    """Every failure path raises this. main() turns it into stderr + exit 2."""


def fail(msg: str) -> None:
    raise ScorecardError(msg)


def warn(msg: str) -> None:
    sys.stderr.write(f"scorecard: WARNING: {msg}\n")


def load_json(path: Path, label: str) -> dict:
    if not path.exists():
        fail(f"{label} file not found: {path}")
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        fail(f"{label} file is not valid JSON ({path}): {exc}")
    if not isinstance(data, dict):
        fail(f"{label} file must contain a JSON object at the top level: {path}")
    return data


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resolve_outdir(raw: str) -> Path:
    """The user's decision documents belong with the user's work, never inside the skill.

    The commands read scripts and assets out of the skill directory, so `--out .` run from
    there quietly buries the lock, the result and the change log inside the installed package,
    where the next person to use the skill will neither find them nor expect them.
    """
    outdir = Path(raw).expanduser().resolve()
    if outdir == SKILL_ROOT or outdir.is_relative_to(SKILL_ROOT):
        fail(
            f"--out points inside the skill's own directory ({outdir}). The lock, the result and "
            "the change log are the user's deliverables and belong in the user's own folder. Pass "
            "--out with an absolute path to the folder holding this decision's files, for example "
            "--out ~/Documents/crm-choice, or change into that folder first and use --out ."
        )
    return outdir


def newest_lock_in(folder: Path) -> tuple[int, Path] | None:
    """Highest scorecard-lock-vN.json sitting next to the lock we were handed, if any."""
    best: tuple[int, Path] | None = None
    try:
        candidates = list(folder.glob("scorecard-lock-v*.json"))
    except OSError:
        return None
    for path in candidates:
        match = LOCK_FILE_RE.match(path.name)
        if not match:
            continue
        num = int(match.group(1))
        if best is None or num > best[0]:
            best = (num, path)
    return best


def superseding_lock(lock: dict, lock_path: str) -> Path | None:
    """The lock file in the same folder that is newer than the one supplied, if there is one."""
    path = Path(lock_path).expanduser().resolve()
    newest = newest_lock_in(path.parent)
    if newest is None:
        return None
    try:
        version = int(lock.get("version", 1))
    except (TypeError, ValueError):
        return None
    if newest[0] > version and newest[1] != path:
        return newest[1]
    return None


def refuse_shadowed_lock(outdir: Path) -> None:
    """`lock` writes v1 and only v1, so a vN>1 already in the folder would outrank the new one.

    newest_lock_in decides which file `amend`, `note` and `score` treat as current. A v2 or v3
    left in place therefore survives a re-lock: the fresh v1 is refused as superseded by the very
    lock it was meant to replace, and the entries recorded in v2 and v3 are not carried into it.
    """
    newest = newest_lock_in(outdir)
    if newest is None or newest[0] <= 1:
        return
    fail(
        f"{outdir} already holds {newest[1].name}, and `lock` writes v1 and only v1. The new v1 "
        f"would not become the current lock — {newest[1].name} outranks it, so `amend`, `note` "
        "and `score` would go on treating the lock you meant to replace as the live one — and "
        f"the change-log entries in {newest[1].name} are not carried into a fresh v1. Move the "
        "existing scorecard-lock-v*.json and .md files into a subfolder such as superseded/ "
        "first, then re-run: nothing is deleted and the old change log stays readable. To change "
        f"a criterion while keeping the change log, run `amend` against {newest[1].name} instead."
    )


def warn_if_chain_splits(lock_path: str, outdir: Path, command: str) -> None:
    """Writing the next version somewhere other than where the current one lives splits the chain.

    require_current_lock can only see the folder the lock it was handed sits in. Send the new
    version elsewhere and that folder never learns it exists, so the next `amend` or `note` run
    against the copy left behind starts a second lineage with this entry missing from it.
    """
    home = Path(lock_path).expanduser().resolve().parent
    if home == outdir:
        return
    warn(
        f"the lock supplied lives in {home}, but `{command}` is writing the next version into "
        f"{outdir}. That splits the version chain across two folders: neither will hold the whole "
        f"change log, and a later `amend` or `note` run against the copy still sitting in {home} "
        "cannot see the newer version, so it will start a second, divergent lineage with this "
        "entry missing from it. Keep --lock and --out in the same folder."
    )


def require_current_lock(lock: dict, lock_path: str, command: str) -> None:
    """Amending or noting an older version writes a new version that omits everything since it.

    The change log is the only evidence that a criterion moved. Silently dropping entries from
    it is the exact failure the hash exists to prevent, arriving through the front door.
    """
    newer = superseding_lock(lock, lock_path)
    if newer is None:
        return
    fail(
        f"{Path(lock_path).name} is version {lock.get('version')}, but {newer.name} in the same "
        f"folder is the current lock. Run `{command}` against the current one — re-run with "
        f"--lock {newer} — because running it against an older version writes a new lock that "
        "silently drops every change-log entry recorded since it, and the change log is the only "
        f"record that the criteria moved. If {newer.name} belongs to a different decision, move "
        "it out of this folder first."
    )


# --------------------------------------------------------------------------- typed input


def require_int(val: object, where: str) -> int:
    """Whole numbers only. int(2.9) == 2 and int(True) == 1 both silently change a result."""
    if isinstance(val, bool) or not isinstance(val, int):
        fail(
            f"{where} must be a whole number 0-{MAX_SCORE}, got {val!r}. The scale has no half "
            "points and no true/false; pick the lower whole score and say why in the evidence cell."
        )
    if not 0 <= val <= MAX_SCORE:
        fail(f"{where} is {val}, outside the 0-{MAX_SCORE} scale")
    return int(val)


def require_number(val: object, where: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        fail(f"{where} must be a number, got {val!r}")
    fval = float(val)
    if math.isnan(fval) or math.isinf(fval):
        fail(f"{where} must be a finite number, got {val!r}")
    return fval


# --------------------------------------------------------------------------- validation


def warn_unknown_keys(supplied, known: tuple[str, ...], where: str) -> None:
    """A key the script does not read is worse than a missing one: it looks like it worked."""
    for key in supplied:
        if key in known or str(key).startswith("_"):
            continue
        close = difflib.get_close_matches(str(key), known, n=1, cutoff=0.6)
        suggestion = f" Did you mean '{close[0]}'?" if close else ""
        warn(
            f"{where} has a key this script does not read: '{key}'. It was ignored, and nothing "
            f"in the lock document reflects it.{suggestion} Keys read here: {', '.join(known)}. "
            "Prefix a key with '_' to mark it as a comment and silence this warning."
        )


def validate_spec(spec: dict) -> dict:
    for key in ("decision", "criteria"):
        if not spec.get(key):
            fail(f"criteria file is missing required key '{key}'")
    warn_unknown_keys(spec, SPEC_KEYS, "criteria file")
    criteria = spec["criteria"]
    if not isinstance(criteria, list) or not criteria:
        fail("'criteria' must be a non-empty list")
    if len(criteria) > MAX_CRITERIA:
        fail(
            f"{len(criteria)} criteria supplied; the ceiling is {MAX_CRITERIA}. Past that, no single "
            "weight is large enough for the swing comparison to be a judgment anyone can make "
            "honestly, and a long list is where a criterion added to flatter the front-runner hides. "
            "Merge or cut, using the three tests in references/criteria-library.md."
        )
    seen = set()
    for idx, crit in enumerate(criteria):
        if not isinstance(crit, dict):
            fail(f"criterion {idx} is not an object")
        warn_unknown_keys(crit, REQUIRED_CRITERION_KEYS, f"criterion {idx} ({crit.get('id', 'no id')})")
        for key in REQUIRED_CRITERION_KEYS:
            if key not in crit:
                fail(f"criterion {idx} ({crit.get('id', 'no id')}) is missing required key '{key}'")
        cid = str(crit["id"]).strip()
        if not cid:
            fail(f"criterion {idx} has an empty id")
        if cid in seen:
            fail(f"duplicate criterion id '{cid}'")
        seen.add(cid)
        if not str(crit["name"]).strip():
            fail(f"criterion '{cid}' has an empty 'name'")
        if not str(crit["evidence"]).strip():
            fail(f"criterion '{cid}' has an empty 'evidence' field. State what evidence would satisfy it before locking.")
        require_int(crit["minimum"], f"criterion '{cid}' minimum")
        swing = require_number(crit["swing"], f"criterion '{cid}' swing")
        if swing <= 0:
            fail(f"criterion '{cid}' has swing {swing:g}; swing must be greater than 0. Delete the criterion instead.")
    if not any(abs(require_number(c["swing"], "swing") - 100.0) < 1e-9 for c in criteria):
        fail(
            "no criterion has swing 100. Swing weighting requires the single most valuable "
            "worst-to-best swing to be anchored at 100 and every other criterion rated against it."
        )
    scale = spec.setdefault("scale", dict(SCALE_DEFAULT))
    if not isinstance(scale, dict) or not scale:
        fail("'scale' must be a non-empty object mapping score to meaning")
    for key in scale:
        label = str(key).strip()
        if label == "null":
            continue
        try:
            level = int(label)
        except ValueError:
            fail(
                f"the scale defines a level '{key}' that is neither a whole number nor 'null'. "
                f"The scale is fixed at 0-{MAX_SCORE}; scoring will reject anything else."
            )
        else:
            if not 0 <= level <= MAX_SCORE:
                fail(
                    f"the scale defines level {level}. The scale is fixed at 0-{MAX_SCORE}; "
                    "scoring will reject anything else, so a lock whose scale promises other "
                    "levels cannot be scored against without re-locking."
                )
    spec.setdefault("domain", "other")
    spec.setdefault("expected_winner", None)
    spec.setdefault("expected_winner_would_lose_if", None)
    spec.setdefault("decided_by", "unattributed")
    visible = spec.setdefault("options_already_visible", False)
    if not isinstance(visible, bool):
        fail(
            f"'options_already_visible' must be true or false, got {visible!r}. Write true if the "
            "user could already name, or had already seen, any of the options when the criteria "
            "were written; write false if none of them were named yet."
        )
    validate_prior(spec)
    return spec


def validate_prior(spec: dict) -> None:
    """A recorded prior is only useful if the thing that would falsify it was recorded with it.

    'Which option do you expect to win' on its own is a favourite. 'And what would have to be
    true for it to lose' is the half you can check the result against afterwards.
    """
    expected = spec.get("expected_winner")
    falsifier = spec.get("expected_winner_would_lose_if")
    if not expected:
        if falsifier and str(falsifier).strip():
            fail(
                "'expected_winner_would_lose_if' is set but 'expected_winner' is empty. Either "
                "name the option the user expects to win, or drop both fields — a test with "
                "nothing to test against cannot be reported."
            )
        return
    if not spec.get("options_already_visible"):
        fail(
            f"'expected_winner' names {str(expected).strip()!r}, but 'options_already_visible' is "
            "false. Naming a favourite means the options were visible when the criteria were "
            "written. Set 'options_already_visible' to true and the lock will disclose it, or "
            "leave 'expected_winner' null if the options are genuinely not back yet — a prior "
            "invented before the options exist anchors the criteria, which is what this skill "
            "exists to defeat."
        )
    text = str(falsifier).strip() if falsifier else ""
    if len(text) < 10:
        fail(
            f"'expected_winner' names {str(expected).strip()!r} but "
            "'expected_winner_would_lose_if' is missing or too short. Ask the user the second "
            'half of the question and write the answer down, for example: '
            '"expected_winner_would_lose_if": "the migration turns out to need more than two '
            'weeks of the team\'s own time". A prior with no stated way to lose cannot be checked '
            "against the result, which is the only reason to record one."
        )


def weights_from_swing(criteria: list[dict]) -> list[dict]:
    total = sum(require_number(c["swing"], "swing") for c in criteria)
    if total <= 0:
        fail("total swing across criteria is 0")
    out = []
    for crit in criteria:
        item = {k: crit[k] for k in REQUIRED_CRITERION_KEYS}
        item["minimum"] = require_int(crit["minimum"], f"criterion '{crit['id']}' minimum")
        item["swing"] = float(crit["swing"])
        item["weight"] = round(100.0 * item["swing"] / total, 4)
        out.append(item)
    assert_weights_sum(out, "computed weights")
    return out


def assert_weights_sum(criteria: list[dict], where: str) -> None:
    total = sum(require_number(c.get("weight"), f"{where}: weight") for c in criteria)
    if abs(total - 100.0) > 0.01:
        fail(
            f"{where} sum to {total:.2f}%, not 100%. A lock whose weights do not sum to 100 has "
            "been hand-edited or was never produced by this script. Re-lock from the criteria file."
        )


# --------------------------------------------------------------------------- the hash


def canonical_payload(lock: dict) -> str:
    """Everything the lock document asserts goes into the hash.

    Weights, both timestamps, the version, the recorded prior and the whole change log are
    inside. Hashing only the criteria made every one of those hand-editable while the
    integrity check still passed.
    """
    try:
        core = {
            "decision": str(lock["decision"]).strip(),
            "originally_locked_at_utc": str(lock["originally_locked_at_utc"]),
            "locked_at_utc": str(lock["locked_at_utc"]),
            "version": require_int_unbounded(lock["version"], "lock version"),
            "decided_by": str(lock.get("decided_by") or ""),
            "domain": str(lock.get("domain") or ""),
            "expected_winner": (
                str(lock["expected_winner"]).strip() if lock.get("expected_winner") else None
            ),
            "expected_winner_would_lose_if": (
                str(lock["expected_winner_would_lose_if"]).strip()
                if lock.get("expected_winner_would_lose_if")
                else None
            ),
            "options_already_visible": bool(lock.get("options_already_visible", False)),
            "scale": {str(k): str(v) for k, v in lock["scale"].items()},
            "criteria": [
                {
                    "id": str(c["id"]).strip(),
                    "name": str(c["name"]).strip(),
                    "definition": str(c["definition"]).strip(),
                    "evidence": str(c["evidence"]).strip(),
                    "minimum": int(c["minimum"]),
                    "swing": float(c["swing"]),
                    "weight": round(float(c["weight"]), 4),
                }
                for c in lock["criteria"]
            ],
            "history": lock.get("history", []),
        }
        return json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        fail(f"lock file is missing or has a malformed field required by the hash: {exc}")
        raise  # unreachable; keeps type checkers honest


def require_int_unbounded(val: object, where: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        fail(f"{where} must be a whole number, got {val!r}")
    return int(val)


def compute_lock_hash(lock: dict) -> str:
    return hashlib.sha256(canonical_payload(lock).encode("utf-8")).hexdigest()


def verify_lock_integrity(lock: dict, path: str) -> None:
    if lock.get("schema") != SCHEMA:
        fail(f"{path} is not a scorecard lock file of schema {SCHEMA} (found {lock.get('schema')!r})")
    if not isinstance(lock.get("criteria"), list) or not lock["criteria"]:
        fail(f"{path} has no criteria list")
    recomputed = compute_lock_hash(lock)
    stored = str(lock.get("lock_hash", ""))
    if recomputed != stored:
        fail(
            "the lock file has been edited by hand: stored hash "
            f"{stored[:12] or 'none'} does not match recomputed {recomputed[:12]}. The hash covers "
            "the criteria, the weights, the scale, both timestamps, the version, the recorded "
            "prior and the whole change log. Silent edits are the failure this skill exists to "
            "prevent. To recover: undo the edit and the hash matches again; to keep the change, "
            "put it in a criteria file and run `amend` with a reason, or run `note` if no "
            "criterion moved; to start over from criteria you have rewritten wholesale, run "
            "`lock --i-am-relocking-and-here-is-why 'reason'`, which records the overwrite."
        )
    assert_weights_sum(lock["criteria"], f"{path}: weights")


# --------------------------------------------------------------------------- lock assembly


def assemble_lock(
    *,
    decision: str,
    domain: str,
    decided_by: str,
    expected_winner: object,
    expected_winner_would_lose_if: object,
    options_already_visible: bool,
    scale: dict,
    criteria_weighted: list[dict],
    version: int,
    locked_at: str,
    originally_locked_at: str,
    history: list[dict],
) -> dict:
    lock = {
        "schema": SCHEMA,
        "version": int(version),
        "originally_locked_at_utc": originally_locked_at,
        "locked_at_utc": locked_at,
        "decision": str(decision).strip(),
        "domain": str(domain).strip().lower(),
        "decided_by": decided_by,
        "options_already_visible": bool(options_already_visible),
        "expected_winner": expected_winner,
        "expected_winner_would_lose_if": expected_winner_would_lose_if,
        "scale": scale,
        "criteria": criteria_weighted,
        "history": history,
    }
    lock["lock_hash"] = compute_lock_hash(lock)
    return lock


def lock_from_spec(spec: dict, version: int, history: list[dict], locked_at: str, originally_locked_at: str) -> dict:
    return assemble_lock(
        decision=spec["decision"],
        domain=spec["domain"],
        decided_by=spec["decided_by"],
        expected_winner=spec["expected_winner"],
        expected_winner_would_lose_if=spec["expected_winner_would_lose_if"],
        options_already_visible=spec["options_already_visible"],
        scale=spec["scale"],
        criteria_weighted=weights_from_swing(spec["criteria"]),
        version=version,
        locked_at=locked_at,
        originally_locked_at=originally_locked_at,
        history=history,
    )


def md_cell(value: object) -> str:
    """Markdown has no escape for a row break, and an unescaped pipe invents a column.

    Option names, criterion names and evidence strings are user text pasted out of quotes and
    contracts. These documents are the deliverable; a corrupted table is a corrupted deliverable.
    """
    text = str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return text.replace("|", "\\|").strip()


VISIBILITY_DISCLOSURE = (
    "**The options were already visible when these criteria were first written.** This scorecard "
    "therefore cannot demonstrate that the criteria predated the options, and it should not be "
    "presented as if it could. What it still does is fix the criteria, the weights and the "
    "minimums before any score is entered, and date every change to them afterwards: the value "
    "here is discipline, not defensibility."
)

VISIBILITY_CLEAN = (
    "These criteria were first written while no option was named or described. Every later change "
    "to them is dated in the change log and marked with whether the options were visible by then."
)


def visibility_lines(lock: dict) -> list[str]:
    return [VISIBILITY_DISCLOSURE if lock.get("options_already_visible") else VISIBILITY_CLEAN, ""]


def render_lock_md(lock: dict) -> str:
    lines = [
        f"# Locked scorecard v{lock['version']} — {lock['decision']}",
        "",
        f"- Originally locked at (UTC): {lock['originally_locked_at_utc']}",
        f"- This version locked at (UTC): {lock['locked_at_utc']}",
        f"- Locked by: {lock['decided_by']}",
        f"- Domain: {lock['domain']}",
        "- Options already visible when the criteria were first written: "
        f"{'YES' if lock.get('options_already_visible') else 'no'}",
        f"- Expected winner recorded before scoring: {lock['expected_winner'] or 'not recorded'}",
    ]
    if lock.get("expected_winner"):
        lines.append(
            "- What would have to be true for it to lose: "
            f"{lock.get('expected_winner_would_lose_if') or 'not recorded'}"
        )
    lines += [
        f"- Lock hash: `{lock['lock_hash']}`",
        "",
    ]
    lines += visibility_lines(lock)
    lines += [
        "The hash covers the criteria, the weights, the scale, both timestamps, the version, the",
        "recorded prior and the whole change log. Editing any of them breaks it. Scoring against",
        "any other version of these criteria is a change, not a score. Use `amend` or `note`.",
        "",
        "| # | Criterion | Weight % | Minimum | What it means | Evidence that satisfies it |",
        "|---|---|---|---|---|---|",
    ]
    for idx, crit in enumerate(lock["criteria"], start=1):
        lines.append(
            f"| {idx} | {md_cell(crit['name'])} | {crit['weight']:.1f} | {crit['minimum']} | "
            f"{md_cell(crit['definition'])} | {md_cell(crit['evidence'])} |"
        )
    lines += ["", "## Scale", "", "| Score | Meaning |", "|---|---|"]
    for key in sorted(lock["scale"], key=lambda k: str(k)):
        lines.append(f"| {md_cell(key)} | {md_cell(lock['scale'][key])} |")

    lines += ["", "## Change log", ""]
    lines += render_history_rows(lock.get("history", []))
    lines.append("")
    return "\n".join(lines)


def render_history_rows(history: list[dict]) -> list[str]:
    if not history:
        return ["No changes since the original lock."]
    out = ["| Date (UTC) | Version | Change | Reason | After options seen |", "|---|---|---|---|---|"]
    for entry in history:
        for change in entry.get("changes", ["(no change recorded)"]):
            out.append(
                f"| {md_cell(entry.get('at_utc', '?'))} | v{md_cell(entry.get('to_version', '?'))} | "
                f"{md_cell(change)} | {md_cell(entry.get('reason', ''))} | "
                f"{'YES' if entry.get('options_already_seen') else 'no'} |"
            )
    return out


def write_lock(lock: dict, outdir: Path, allow_overwrite: bool = False) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    stem = f"scorecard-lock-v{lock['version']}"
    jpath = outdir / f"{stem}.json"
    mpath = outdir / f"{stem}.md"
    if jpath.exists() and not allow_overwrite:
        fail(
            f"{jpath} already exists. A lock is written once. An overwritten lock is "
            "indistinguishable from a lock written after the options were seen. To record a "
            "change to criteria that are already locked, run `amend` (or `note` if nothing "
            "changed) against the newest scorecard-lock-vN.json, with --out set to the folder "
            "that lock lives in. To throw the existing lock away and start again, move it aside "
            "or re-run `lock` with --i-am-relocking-and-here-is-why 'reason', which records the "
            "overwrite and the destroyed timestamp in the change log."
        )
    jpath.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    mpath.write_text(render_lock_md(lock), encoding="utf-8")
    return {"json": jpath, "md": mpath}


def cmd_lock(args: argparse.Namespace) -> None:
    spec = validate_spec(load_json(Path(args.criteria), "criteria"))
    outdir = resolve_outdir(args.out)
    refuse_shadowed_lock(outdir)
    existing = outdir / "scorecard-lock-v1.json"
    history: list[dict] = []
    relock_reason = args.i_am_relocking_and_here_is_why
    if relock_reason is not None:
        reason = relock_reason.strip()
        if len(reason) < 15:
            fail("--i-am-relocking-and-here-is-why must be at least 15 characters and must say why the first lock is being destroyed")
        old_stamp = "no previous lock file found"
        if existing.exists():
            old = load_json(existing, "existing lock")
            history = list(old.get("history", []))
            old_stamp = str(old.get("locked_at_utc", "unknown"))
        history.append(
            {
                "at_utc": now_utc(),
                "from_version": 1,
                "to_version": 1,
                "kind": "relock",
                "reason": reason,
                "amended_by": spec["decided_by"],
                "options_already_seen": bool(spec["options_already_visible"]),
                "changes": [f"RE-LOCKED, overwriting a lock previously stamped {old_stamp}"],
            }
        )
    stamp = now_utc()
    lock = lock_from_spec(spec, version=1, history=history, locked_at=stamp, originally_locked_at=stamp)
    out = write_lock(lock, outdir, allow_overwrite=relock_reason is not None)
    print(f"Locked v1 at {lock['locked_at_utc']} — hash {lock['lock_hash']}")
    if lock["options_already_visible"]:
        print(
            "FLAG options already visible: the lock document says so at the top, and says the "
            "scorecard cannot demonstrate the criteria predated the options. Do not remove it."
        )
    else:
        print("Recorded: no option was visible when these criteria were written.")
    if relock_reason is not None:
        print("FLAG: this overwrote an existing lock. The overwrite and the old timestamp are in the change log.")
    print(f"Wrote {out['json']}")
    print(f"Wrote {out['md']}")
    print("Copy the lock hash into the 'lock_hash' field of the scores file before scoring.")


# --------------------------------------------------------------------------- amend / note


def diff_criteria(old: list[dict], new: list[dict]) -> list[str]:
    old_by = {c["id"]: c for c in old}
    new_by = {c["id"]: c for c in new}
    changes = []
    for cid in new_by:
        if cid not in old_by:
            changes.append(f"ADDED criterion '{new_by[cid]['name']}'")
    for cid in old_by:
        if cid not in new_by:
            changes.append(f"REMOVED criterion '{old_by[cid]['name']}'")
    renormalised = []
    for cid in sorted(set(old_by) & set(new_by)):
        o, n = old_by[cid], new_by[cid]
        if str(o["name"]).strip() != str(n["name"]).strip():
            changes.append(f"RENAMED criterion '{o['name']}' -> '{n['name']}'")
        swing_moved = abs(float(o["swing"]) - float(n["swing"])) > 1e-9
        weight_moved = abs(float(o["weight"]) - float(n["weight"])) > 0.05
        if swing_moved:
            changes.append(
                f"SWING '{n['name']}' {o['swing']:g} -> {n['swing']:g} "
                f"(weight {o['weight']:.1f}% -> {n['weight']:.1f}%)"
            )
        elif weight_moved:
            renormalised.append(f"{n['name']} {o['weight']:.1f}% -> {n['weight']:.1f}%")
        if int(o["minimum"]) != int(n["minimum"]):
            changes.append(f"MINIMUM '{n['name']}' {o['minimum']} -> {n['minimum']}")
        if str(o["evidence"]).strip() != str(n["evidence"]).strip():
            changes.append(f"EVIDENCE STANDARD '{n['name']}' rewritten")
        if str(o["definition"]).strip() != str(n["definition"]).strip():
            changes.append(f"DEFINITION '{n['name']}' rewritten")
    if changes and renormalised:
        changes.append("RENORMALISED (consequence, not a decision): " + "; ".join(renormalised))
    return changes


def entry_after_options(args: argparse.Namespace, old: dict, command: str) -> bool:
    """Was this change-log entry made with the options in view?

    The change log prints the answer as a column, so it is a claim the document makes on the
    user's behalf. It is never guessed: it is stated, or derived where only one answer is
    possible — if the options were already visible when the criteria were first written, then
    nothing recorded since can predate them.
    """
    stated_after = bool(getattr(args, "after_seeing_options", False))
    stated_before = bool(getattr(args, "before_seeing_options", False))
    if stated_after and stated_before:
        fail(
            "--after-seeing-options and --before-seeing-options contradict each other. Pass "
            "exactly one: --after-seeing-options if any option had been seen or named when this "
            "entry was made, --before-seeing-options if none had."
        )
    if bool(old.get("options_already_visible", False)):
        if stated_before:
            fail(
                "--before-seeing-options contradicts the lock, which records the options as "
                "already visible when the criteria were first written; nothing recorded since "
                "can predate them. Drop the flag and re-run — the entry is logged as made after "
                "the options either way."
            )
        return True
    if not stated_after and not stated_before:
        fail(
            f"`{command}` needs to know whether the options were visible when this entry was "
            "made, because the change log prints it as a column and a guess there is a claim the "
            "document makes on the user's behalf. Re-run with --after-seeing-options if any "
            "option had been seen or named by then — recording an override of a result always "
            "has — or --before-seeing-options if none had."
        )
    return stated_after


def after_options_note(after: bool, what: str) -> str:
    if after:
        return (
            f"FLAG: this {what} was made after the options were visible. The change log records "
            "it as such."
        )
    return f"Change log records this {what} as made before any option was visible."


def carry_forward(spec: dict, old: dict) -> dict:
    """An amendment changes criteria. It never rewrites who locked, or the record of what was
    visible when the criteria were first written — those are facts about the original sitting,
    and letting a later criteria file restate them is how that record gets quietly improved.
    """
    labels = {
        "decided_by": "who locked the scorecard",
        "expected_winner": "the prior recorded before scoring",
        "expected_winner_would_lose_if": "what would have to be true for the prior to lose",
        "options_already_visible": "whether the options were visible when the criteria were first written",
    }
    carried = {
        "decided_by": old.get("decided_by", "unattributed"),
        "expected_winner": old.get("expected_winner"),
        "expected_winner_would_lose_if": old.get("expected_winner_would_lose_if"),
        "options_already_visible": bool(old.get("options_already_visible", False)),
    }
    for key, value in carried.items():
        if key in spec and spec[key] != value:
            warn(
                f"'{key}' in the criteria file was ignored: it carries forward from the lock "
                f"(currently {value!r}), because it records {labels[key]}. If this amendment is "
                "being made now that the options are visible, that is what --after-seeing-options "
                "records, entry by entry, in the change log."
            )
        spec[key] = value
    return spec


def cmd_amend(args: argparse.Namespace) -> None:
    reason = args.reason.strip()
    if len(reason) < 15:
        fail("--reason must be at least 15 characters and must say what new information forced the change")
    old = load_json(Path(args.lock), "lock")
    verify_lock_integrity(old, args.lock)
    require_current_lock(old, args.lock, "amend")
    after_options = entry_after_options(args, old, "amend")
    outdir = resolve_outdir(args.out)
    warn_if_chain_splits(args.lock, outdir, "amend")
    spec = validate_spec(carry_forward(load_json(Path(args.criteria), "criteria"), old))
    new_criteria = weights_from_swing(spec["criteria"])
    changes = diff_criteria(old["criteria"], new_criteria)
    if str(old["decision"]).strip() != str(spec["decision"]).strip():
        changes.append(f"DECISION STATEMENT rewritten: '{old['decision']}' -> '{spec['decision']}'")
    if {str(k): str(v) for k, v in old["scale"].items()} != {str(k): str(v) for k, v in spec["scale"].items()}:
        changes.append("SCALE rewritten")
    if not changes:
        fail(
            "the supplied criteria are identical to the current lock; nothing to amend. If you are "
            "recording an override, an objection to a weight, or any decision that does not change "
            "a criterion, use the 'note' command instead — it appends to the same change log."
        )
    history = list(old.get("history", []))
    history.append(
        {
            "at_utc": now_utc(),
            "from_version": old["version"],
            "to_version": old["version"] + 1,
            "kind": "amend",
            "reason": reason,
            "amended_by": args.by or old.get("decided_by", "unattributed"),
            "options_already_seen": after_options,
            "changes": changes,
        }
    )
    lock = lock_from_spec(
        spec,
        version=old["version"] + 1,
        history=history,
        locked_at=now_utc(),
        originally_locked_at=old["originally_locked_at_utc"],
    )
    out = write_lock(lock, outdir)
    print(f"Amended to v{lock['version']} at {lock['locked_at_utc']} — hash {lock['lock_hash']}")
    for change in changes:
        print(f"  - {change}")
    print(after_options_note(after_options, "amendment"))
    print(f"Wrote {out['json']}")
    print(f"Wrote {out['md']}")


def cmd_note(args: argparse.Namespace) -> None:
    reason = args.reason.strip()
    if len(reason) < 15:
        fail("--reason must be at least 15 characters and must say what is being recorded")
    old = load_json(Path(args.lock), "lock")
    verify_lock_integrity(old, args.lock)
    require_current_lock(old, args.lock, "note")
    after_options = entry_after_options(args, old, "note")
    outdir = resolve_outdir(args.out)
    warn_if_chain_splits(args.lock, outdir, "note")
    history = list(old.get("history", []))
    history.append(
        {
            "at_utc": now_utc(),
            "from_version": old["version"],
            "to_version": old["version"] + 1,
            "kind": "note",
            "reason": reason,
            "amended_by": args.by or old.get("decided_by", "unattributed"),
            "options_already_seen": after_options,
            "changes": ["NOTE (no criterion changed)"],
        }
    )
    lock = assemble_lock(
        decision=old["decision"],
        domain=old["domain"],
        decided_by=old.get("decided_by", "unattributed"),
        expected_winner=old.get("expected_winner"),
        expected_winner_would_lose_if=old.get("expected_winner_would_lose_if"),
        options_already_visible=bool(old.get("options_already_visible", False)),
        scale=old["scale"],
        criteria_weighted=old["criteria"],
        version=old["version"] + 1,
        locked_at=old["locked_at_utc"],
        originally_locked_at=old["originally_locked_at_utc"],
        history=history,
    )
    out = write_lock(lock, outdir)
    print(f"Noted at v{lock['version']} — hash {lock['lock_hash']}")
    print(f"  - {reason}")
    print("No criterion, weight or minimum changed. The entry is in the change log and inside the hash.")
    print(after_options_note(after_options, "note"))
    print(f"Wrote {out['json']}")
    print(f"Wrote {out['md']}")


# --------------------------------------------------------------------------- score


def parse_score_cell(where: str, val: object) -> tuple[int | None, dict | None, int]:
    """Returns (effective score or None if not assessed, per-scorer dict or None, spread)."""
    if val is None:
        return None, None, 0
    if isinstance(val, dict):
        if not val:
            fail(f"{where} is an empty object. Use null for 'not assessed yet', or a whole number 0-{MAX_SCORE}.")
        per = {str(k): require_int(v, f"{where} from scorer '{k}'") for k, v in val.items()}
        vals = list(per.values())
        mean = sum(vals) / len(vals)
        effective = max(0, min(MAX_SCORE, math.ceil(mean - 0.5)))  # round half down
        return effective, per, max(vals) - min(vals)
    return require_int(val, where), None, 0


def score_options(lock: dict, scores_doc: dict) -> dict:
    criteria = lock["criteria"]
    by_id = {c["id"]: c for c in criteria}
    options = scores_doc.get("options")
    if not isinstance(options, list) or len(options) < 2:
        fail("scores file must contain an 'options' list with at least 2 options")

    results = []
    seen_names: set[str] = set()
    disagreements = []
    for opt in options:
        if not isinstance(opt, dict):
            fail("every entry in 'options' must be an object with 'name' and 'scores'")
        name = str(opt.get("name", "")).strip()
        if not name:
            fail("an option in the scores file has no 'name'")
        if name.casefold() in seen_names:
            fail(
                f"two options are both named '{name}'. Duplicate names produce a ranking table with "
                "two identical rows and no way to tell which is which. Give them distinct names."
            )
        seen_names.add(name.casefold())
        raw = opt.get("scores")
        if not isinstance(raw, dict):
            fail(f"option '{name}' has no 'scores' object")
        missing = [cid for cid in by_id if cid not in raw]
        if missing:
            fail(
                f"option '{name}' is missing scores for: {', '.join(sorted(missing))}. "
                "Use null if the criterion has not been assessed yet; do not omit the key."
            )
        extra = [cid for cid in raw if cid not in by_id]
        if extra:
            fail(f"option '{name}' scores unlocked criteria: {', '.join(sorted(extra))}. Amend the lock first.")
        evidence = opt.get("evidence") or {}
        if not isinstance(evidence, dict):
            fail(
                f"option '{name}' has an 'evidence' field that is not an object. Evidence is keyed "
                "by criterion id, in the same shape as 'scores': "
                '"evidence": {"cost": "quote dated 12 Mar, renewal increase on p.4"}'
            )
        clean: dict[str, int | None] = {}
        per_scorer: dict[str, dict] = {}
        for cid, val in raw.items():
            effective, per, spread = parse_score_cell(f"option '{name}' criterion '{cid}' score", val)
            clean[cid] = effective
            if per is not None:
                per_scorer[cid] = per
                if spread >= DISAGREEMENT_SPREAD:
                    disagreements.append(
                        {"option": name, "criterion": by_id[cid]["name"], "spread": spread, "scores": per}
                    )
        not_assessed = [by_id[cid]["name"] for cid in by_id if clean[cid] is None]
        gates = [by_id[cid]["name"] for cid in by_id if clean[cid] is not None and clean[cid] < by_id[cid]["minimum"]]
        total = round(
            sum(by_id[cid]["weight"] * (clean[cid] or 0) / MAX_SCORE for cid in by_id), 4
        )
        results.append(
            {
                "name": name,
                "scores": clean,
                "per_scorer": per_scorer,
                "evidence": evidence,
                "total": total,
                "failed_gates": gates,
                "not_assessed": not_assessed,
                "incomplete": bool(not_assessed),
                "excluded": bool(gates),
                "eligible": not not_assessed and not gates,
            }
        )

    eligible = sorted([r for r in results if r["eligible"]], key=lambda r: -r["total"])
    audit = decisiveness_audit(lock, eligible)
    audit["disagreements"] = disagreements
    audit["information_gaps"] = [
        {"option": r["name"], "criteria": r["not_assessed"], "excluded": r["excluded"]}
        for r in results
        if r["incomplete"]
    ]
    return {"results": results, "eligible": eligible, "audit": audit}


def rank_without(criteria: list[dict], eligible: list[dict], drop_id: str) -> list[tuple[str, float]]:
    kept = [c for c in criteria if c["id"] != drop_id]
    total_w = sum(c["weight"] for c in kept)
    if total_w <= 0:
        return []
    out = []
    for opt in eligible:
        val = sum(100.0 * c["weight"] / total_w * opt["scores"][c["id"]] / MAX_SCORE for c in kept)
        out.append((opt["name"], round(val, 4)))
    return sorted(out, key=lambda t: -t[1])


def decisiveness_audit(lock: dict, eligible: list[dict]) -> dict:
    criteria = lock["criteria"]
    audit = {
        "solo_decisive_weights": [c["name"] for c in criteria if c["weight"] > SOLO_DECISIVE_THRESHOLD],
        "eligible_count": len(eligible),
        "leave_one_out_flips": [],
        "leave_one_out_ties": [],
        "cheapest_flip": None,
        "flippable_count": 0,
        "tied": [],
        "margin": None,
        "winner": None,
        "runner_up": None,
        "prior_match": None,
        "disagreements": [],
        "information_gaps": [],
    }
    if len(eligible) < 2:
        return audit

    top = eligible[0]["total"]
    at_top = [o["name"] for o in eligible if abs(o["total"] - top) < 1e-9]
    if len(at_top) > 1:
        # A tie is not a win. No winner, no runner-up, no robustness claim, no prior verdict.
        audit["tied"] = at_top
        return audit

    winner, runner = eligible[0], eligible[1]
    audit["winner"] = winner["name"]
    audit["runner_up"] = runner["name"]
    margin = round(winner["total"] - runner["total"], 4)
    audit["margin"] = margin

    for crit in criteria:
        ranking = rank_without(criteria, eligible, crit["id"])
        if not ranking:
            continue
        winner_val = dict(ranking)[winner["name"]]
        best_val = ranking[0][1]
        if best_val > winner_val + 1e-9:
            # Several options can arrive at the new top together. Naming whichever sorted first
            # puts a precise, confident, false claim in the deliverable; the tie is the finding.
            audit["leave_one_out_flips"].append(
                {"criterion": crit["name"], "new_leaders": [n for n, v in ranking if abs(v - best_val) < 1e-9]}
            )
        elif len([n for n, v in ranking if abs(v - winner_val) < 1e-9]) > 1:
            audit["leave_one_out_ties"].append(
                {"criterion": crit["name"], "tied_with": [n for n, v in ranking if abs(v - winner_val) < 1e-9 and n != winner["name"]]}
            )

    # Report the revision in the units the scale actually has: whole points.
    cheapest = None
    for crit in criteria:
        step = crit["weight"] / MAX_SCORE  # total gained per whole point on this criterion
        headroom = MAX_SCORE - runner["scores"][crit["id"]]
        if headroom <= 0 or step <= 0:
            continue
        pts = math.ceil((margin + 1e-9) / step)
        if pts <= headroom:
            audit["flippable_count"] += 1
            if cheapest is None or pts < cheapest["points"]:
                cheapest = {"criterion": crit["name"], "points": pts, "headroom": headroom}
    audit["cheapest_flip"] = cheapest

    expected = lock.get("expected_winner")
    if expected:
        audit["prior_match"] = str(expected).strip() == winner["name"]
    return audit


def cell(val: int | None) -> str:
    return "not assessed" if val is None else str(val)


def flip_outcome(flip: dict) -> str:
    """What removing a criterion actually leaves behind, in one phrase.

    A flip can land on a tie, and a tie has no winner to name. That the remaining criteria do
    not separate two options is a real result and the user needs it said, not rounded off to
    whichever option a stable sort happened to put first.
    """
    leaders = flip["new_leaders"]
    if len(leaders) == 1:
        return f"the winner becomes {leaders[0]}"
    return f"{', '.join(leaders)} tie for the lead — the remaining criteria do not separate them"


def render_result_md(lock: dict, scored: dict, bound: bool, superseded_by: str | None = None) -> str:
    criteria = lock["criteria"]
    audit = scored["audit"]
    lines = [
        f"# Scorecard result — {lock['decision']}",
        "",
        f"- Scored against lock v{lock['version']}, hash `{lock['lock_hash']}`",
        f"- Criteria originally locked at (UTC): {lock['originally_locked_at_utc']}",
        f"- This lock version stamped (UTC): {lock['locked_at_utc']}",
        f"- Scored at (UTC): {now_utc()}",
        "- Options already visible when the criteria were first written: "
        f"{'YES' if lock.get('options_already_visible') else 'no'}",
        f"- Amendments and notes since the original lock: {len(lock.get('history', []))}",
    ]
    if not bound:
        lines.append(
            "- **WARNING: scores were not bound to the lock hash. This result is not evidence "
            "that the criteria predated the options.**"
        )
    if superseded_by:
        lines.append(
            f"- **WARNING: this scored lock v{lock['version']}, but {md_cell(superseded_by)} is "
            "the current lock in the same folder. The criteria, weights or minimums in it may "
            "differ from the ones scored here. Score against the current lock, or say plainly "
            "why this older version is the right one.**"
        )
    lines.append("")
    lines += visibility_lines(lock)
    lines += ["## Result", "", "| Rank | Option | Weighted total | Status |", "|---|---|---|---|"]
    tied_names = set(audit["tied"]) if len(audit["tied"]) > 1 else set()
    for i, opt in enumerate(scored["eligible"], start=1):
        if opt["name"] in tied_names:
            lines.append(f"| = | {md_cell(opt['name'])} | {opt['total']:.1f} | TIED — no rank |")
        else:
            lines.append(f"| {i} | {md_cell(opt['name'])} | {opt['total']:.1f} | eligible |")
    for opt in scored["results"]:
        if opt["excluded"] and opt["incomplete"]:
            lines.append(
                f"| — | {md_cell(opt['name'])} | (not computable) | EXCLUDED — below minimum on "
                f"{md_cell(', '.join(opt['failed_gates']))}; also not assessed on "
                f"{md_cell(', '.join(opt['not_assessed']))} |"
            )
        elif opt["incomplete"]:
            lines.append(
                f"| — | {md_cell(opt['name'])} | (not computable) | INCOMPLETE — not assessed on: "
                f"{md_cell(', '.join(opt['not_assessed']))} |"
            )
        elif opt["excluded"]:
            lines.append(
                f"| — | {md_cell(opt['name'])} | {opt['total']:.1f} | EXCLUDED — below minimum on "
                f"{md_cell(', '.join(opt['failed_gates']))} |"
            )
    lines += [
        "",
        "EXCLUDED and INCOMPLETE are different facts. An excluded option was assessed and failed "
        "something you called non-negotiable; a high total does not buy that back. An incomplete "
        "option was never assessed and has not lost anything — gather the evidence or say plainly "
        "that you are deciding without it.",
        "",
        "## Scores by criterion",
        "",
    ]
    header = "| Criterion | Weight % | Min | " + " | ".join(md_cell(o["name"]) for o in scored["results"]) + " |"
    lines.append(header)
    lines.append("|---|---|---|" + "---|" * len(scored["results"]))
    for crit in criteria:
        row = [md_cell(crit["name"]), f"{crit['weight']:.1f}", str(crit["minimum"])]
        for opt in scored["results"]:
            row.append(cell(opt["scores"][crit["id"]]))
        lines.append("| " + " | ".join(row) + " |")

    lines += ["", "## Decisiveness audit", ""]

    if audit["solo_decisive_weights"]:
        lines.append(
            "- **SOLO-DECISIVE WEIGHT**: "
            + ", ".join(audit["solo_decisive_weights"])
            + f" carries more than {SOLO_DECISIVE_THRESHOLD:.0f}% of the weight, so it outvotes every "
            "other criterion combined at full swing. Confirm this is intended, or the other criteria are decoration."
        )
    else:
        lines.append(f"- No single criterion exceeds {SOLO_DECISIVE_THRESHOLD:.0f}% weight.")

    if audit["eligible_count"] == 0:
        lines.append(
            "- **NO ELIGIBLE OPTION**: every option either failed a minimum or has not been "
            "assessed. There is no ranking and no winner. Either the minimums are wrong, or the "
            "field is wrong, or the evidence is missing. Say which, and do not report a winner."
        )
    elif audit["eligible_count"] == 1:
        lines.append(
            f"- **ONLY ONE OPTION CLEARED THE MINIMUMS** ({scored['eligible'][0]['name']}), so the "
            "weights never decided anything. The result is the minimums, not the scorecard. No "
            "robustness test was run and none is reported. Say that out loud before reporting a winner."
        )
    elif len(audit["tied"]) > 1:
        lines.append(
            "- **TIED**: "
            + ", ".join(audit["tied"])
            + " score identically. This scorecard does not choose between them, and nothing below "
            "was tested against a winner because there is not one. Either gather the evidence on "
            "the criterion where they differ least, or decide on a ground you have not written "
            "down — and write it down."
        )
    else:
        lines.append(f"- Margin between {audit['winner']} and {audit['runner_up']}: {audit['margin']:.1f} points.")
        if audit["leave_one_out_flips"]:
            for flip in audit["leave_one_out_flips"]:
                lines.append(
                    f"- **DEPENDS ON ONE CRITERION**: remove '{flip['criterion']}' and "
                    f"{flip_outcome(flip)}. {audit['winner']} wins largely because of this criterion."
                )
        else:
            lines.append("- The winner survives removal of any single criterion.")
        for tie in audit["leave_one_out_ties"]:
            lines.append(
                f"- **TIES ON REMOVAL**: remove '{tie['criterion']}' and {audit['winner']} only "
                f"ties with {', '.join(tie['tied_with'])}."
            )
        if audit["cheapest_flip"]:
            cf = audit["cheapest_flip"]
            extra = ""
            if audit["flippable_count"] > 1:
                extra = (
                    f" {audit['flippable_count']} of the {len(criteria)} criteria have a "
                    "single-cell revision that does the same."
                )
            lines.append(
                f"- **THIN**: a **{cf['points']}-point** upward revision of {audit['runner_up']} on "
                f"'{cf['criterion']}' — one score cell, one scorer's judgment — reverses this "
                f"result (headroom available: {cf['headroom']}).{extra}"
            )
        else:
            lines.append(
                "- No whole-point revision to the runner-up on any single criterion changes the ranking."
            )
        falsifier = str(lock.get("expected_winner_would_lose_if") or "").strip()
        if audit["prior_match"] is True:
            lines.append(
                f"- **PRIOR MATCH**: {lock['expected_winner']} was named as the expected winner before "
                "scoring and won. Re-read the thin-margin lines above before treating this as confirmation."
            )
            if falsifier:
                lines.append(
                    "  - The condition recorded at lock time for that prior to lose was: "
                    f"\"{md_cell(falsifier)}\". Check it against the evidence table before "
                    "treating the match as independent confirmation — a prior that won because "
                    "nobody tested the thing that would have sunk it has confirmed nothing."
                )
        elif audit["prior_match"] is False:
            lines.append(
                f"- **PRIOR MISMATCH**: {lock['expected_winner']} was expected to win and did not. "
                "Do not amend the criteria to fix this. Either accept the result, or amend with a "
                "written reason, or record the override with `note`."
            )
            if falsifier:
                lines.append(
                    "  - The condition recorded at lock time for that prior to lose was: "
                    f"\"{md_cell(falsifier)}\". If it happened, the result is the prior working "
                    "as intended, not a surprise."
                )

    for gap in audit["information_gaps"]:
        if gap.get("excluded"):
            lines.append(
                f"- **INFORMATION GAP (already excluded)**: {gap['option']} has no assessment on "
                f"{', '.join(gap['criteria'])}, and it also scored below a minimum. Closing this gap "
                "cannot bring it back; only revisiting the minimum can, and that is an amendment."
            )
        else:
            lines.append(
                f"- **INFORMATION GAP**: {gap['option']} has no assessment on {', '.join(gap['criteria'])}. "
                "That is the evidence to gather next; it is not a low score."
            )
    for dis in audit["disagreements"]:
        detail = ", ".join(f"{k} {v}" for k, v in sorted(dis["scores"].items()))
        lines.append(
            f"- **DISAGREEMENT**: scorers differ by {dis['spread']} points on '{dis['criterion']}' "
            f"for {dis['option']} ({detail}). Resolve by re-reading the evidence standard together "
            "before averaging — the average is hiding a definitional disagreement."
        )

    lines += ["", "## Evidence cited", "", "| Option | Criterion | Evidence recorded by the scorer |", "|---|---|---|"]
    any_ev = False
    for opt in scored["results"]:
        ev = opt.get("evidence") or {}
        for crit in criteria:
            text = str(ev.get(crit["id"], "")).strip()
            if text:
                any_ev = True
                lines.append(f"| {md_cell(opt['name'])} | {md_cell(crit['name'])} | {md_cell(text)} |")
    if not any_ev:
        lines.append("| — | — | No evidence recorded. A score with no evidence cell is an opinion with a decimal place. |")

    lines += ["", "## Change log", ""]
    lines += render_history_rows(lock.get("history", []))
    lines.append("")
    return "\n".join(lines)


def cmd_score(args: argparse.Namespace) -> None:
    lock = load_json(Path(args.lock), "lock")
    verify_lock_integrity(lock, args.lock)
    newer = superseding_lock(lock, args.lock)
    outdir = resolve_outdir(args.out)
    scores_doc = load_json(Path(args.scores), "scores")
    declared = str(scores_doc.get("lock_hash", "")).strip()
    bound = declared == lock["lock_hash"]
    if not bound and not args.accept_unbound:
        pointer = (
            f" {newer.name} in the same folder is a later version of this lock — if that is the "
            f"one you meant, re-run with --lock {newer} and copy its hash instead."
            if newer
            else ""
        )
        fail(
            f"scores file declares lock_hash '{declared[:12] or 'none'}' but "
            f"{Path(args.lock).name} is '{lock['lock_hash'][:12]}'. Copy the hash printed by the "
            "most recent lock, amend or note — it is on the `Lock hash:` line of "
            f"{Path(args.lock).with_suffix('.md').name} — into the 'lock_hash' field of the "
            f"scores file.{pointer} Or pass --accept-unbound to score anyway, which stamps a "
            "warning across the top of the result document saying it is not evidence that the "
            "criteria predated the options."
        )
    scored = score_options(lock, scores_doc)
    outdir.mkdir(parents=True, exist_ok=True)
    path = outdir / "scorecard-result.md"
    path.write_text(
        render_result_md(lock, scored, bound, superseded_by=newer.name if newer else None),
        encoding="utf-8",
    )

    for opt in scored["results"]:
        if opt["excluded"] and opt["incomplete"]:
            print(
                f"EXCLUDED {opt['name']} — below minimum on {', '.join(opt['failed_gates'])}; "
                f"also not assessed on {', '.join(opt['not_assessed'])}"
            )
        elif opt["incomplete"]:
            print(f"INCOMPLETE {opt['name']} — not assessed on {', '.join(opt['not_assessed'])}")
        elif opt["excluded"]:
            print(f"EXCLUDED {opt['name']} — below minimum on {', '.join(opt['failed_gates'])}")
    audit = scored["audit"]
    tied_names = set(audit["tied"]) if len(audit["tied"]) > 1 else set()
    for i, opt in enumerate(scored["eligible"], start=1):
        if opt["name"] in tied_names:
            print(f"=  {opt['name']} {opt['total']:.1f} — TIED, no rank")
        else:
            print(f"{i}. {opt['name']} {opt['total']:.1f}")
    if audit["eligible_count"] == 0:
        print("FLAG no eligible option: nothing cleared the minimums or everything is unassessed. There is no winner.")
    elif audit["eligible_count"] == 1:
        print("FLAG only one eligible option: the minimums decided this, not the weights. No robustness test was run.")
    elif len(audit["tied"]) > 1:
        print("FLAG TIED: " + ", ".join(audit["tied"]) + " — this scorecard does not choose between them.")
    else:
        for flip in audit["leave_one_out_flips"]:
            print(f"FLAG depends-on-one-criterion: drop '{flip['criterion']}' and {flip_outcome(flip)}")
        if audit["cheapest_flip"]:
            cf = audit["cheapest_flip"]
            print(f"FLAG thin: a {cf['points']}-point revision on '{cf['criterion']}' reverses the result")
    if audit["solo_decisive_weights"]:
        print("FLAG solo-decisive weight: " + ", ".join(audit["solo_decisive_weights"]))
    if newer:
        print(
            f"FLAG superseded lock: this scored v{lock['version']}, but {newer.name} is the "
            "current lock in that folder. The warning is in the result document."
        )
    if lock.get("options_already_visible"):
        print(
            "FLAG options already visible when the criteria were written: the result document "
            "says so under the header. Open your summary to the user with it."
        )
    for dis in audit["disagreements"]:
        print(f"FLAG scorer disagreement: '{dis['criterion']}' for {dis['option']}, spread {dis['spread']}")
    print(f"Wrote {path}")


# --------------------------------------------------------------------------- verify

EXPECTED = {
    "weights": {"cost": 24.0, "implementation_risk": 40.0, "support": 16.0, "integration": 20.0},
    "excluded": [("Vendor A", "Implementation risk")],
    "ranking": [("Vendor C", 74.0), ("Vendor B", 70.0)],
    "margin": 4.0,
    "loo_flips": {"Total three-year cost": ["Vendor B"], "Support responsiveness": ["Vendor B"]},
    "solo_decisive": [],
    "prior_match": True,
    "cheapest_flip": ("Implementation risk", 1),
    "flippable_count": 3,
}


class Verifier:
    def __init__(self) -> None:
        self.checks = 0

    def ok(self, condition: bool, message: str) -> None:
        if not condition:
            fail(f"VERIFY FAILED: {message}")
        self.checks += 1

    def raises(self, fn, fragment: str, label: str) -> None:
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                fn()
        except ScorecardError as exc:
            if fragment.lower() not in str(exc).lower():
                fail(f"VERIFY FAILED: {label} failed with the wrong message: {exc}")
            self.checks += 1
            return
        fail(f"VERIFY FAILED: {label} was accepted silently; it must exit non-zero with a reason")

    def warns(self, fn, fragment: str, label: str) -> None:
        """A key the script ignores must say so. Silence is what made it look like it worked."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(buf):
            fn()
        if fragment.lower() not in buf.getvalue().lower():
            fail(f"VERIFY FAILED: {label} printed no warning naming '{fragment}': {buf.getvalue()!r}")
        self.checks += 1

    def quiet(self, fn, label: str) -> None:
        """The other direction: ordinary, correct input must not be nagged at."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(buf):
            fn()
        if "WARNING" in buf.getvalue():
            fail(f"VERIFY FAILED: {label} warned about legitimate input: {buf.getvalue()!r}")
        self.checks += 1


def _fresh_lock() -> tuple[dict, dict]:
    spec = validate_spec(load_json(ASSETS / "example-criteria.json", "criteria"))
    stamp = "2026-08-07T09:00:00Z"
    lock = lock_from_spec(spec, version=1, history=[], locked_at=stamp, originally_locked_at=stamp)
    scores_doc = load_json(ASSETS / "example-scores.json", "scores")
    scores_doc["lock_hash"] = lock["lock_hash"]
    return lock, scores_doc


def cmd_verify(_args: argparse.Namespace) -> None:
    v = Verifier()
    if not (ASSETS / "example-criteria.json").exists() or not (ASSETS / "example-scores.json").exists():
        fail(f"bundled fixtures missing under {ASSETS}; the skill install is incomplete")
    lock, scores_doc = _fresh_lock()

    # --- the worked example in SKILL.md
    got_w = {c["id"]: round(c["weight"], 4) for c in lock["criteria"]}
    for cid, expected in EXPECTED["weights"].items():
        v.ok(abs(got_w.get(cid, -1) - expected) < 1e-6, f"weight for '{cid}' is {got_w.get(cid)}, expected {expected}")
    v.ok(abs(sum(got_w.values()) - 100.0) < 1e-6, f"weights sum to {sum(got_w.values())}, expected 100")
    v.ok(compute_lock_hash(lock) == lock["lock_hash"], "lock hash is not reproducible from its own contents")

    scored = score_options(lock, scores_doc)
    excluded = [(o["name"], g) for o in scored["results"] if o["excluded"] for g in o["failed_gates"]]
    v.ok(excluded == EXPECTED["excluded"], f"exclusions {excluded}, expected {EXPECTED['excluded']}")
    ranking = [(o["name"], round(o["total"], 4)) for o in scored["eligible"]]
    v.ok(len(ranking) == len(EXPECTED["ranking"]), f"{len(ranking)} eligible options, expected {len(EXPECTED['ranking'])}")
    for got, want in zip(ranking, EXPECTED["ranking"]):
        v.ok(got[0] == want[0] and abs(got[1] - want[1]) < 1e-6, f"ranking {ranking}, expected {EXPECTED['ranking']}")
    audit = scored["audit"]
    v.ok(abs(audit["margin"] - EXPECTED["margin"]) < 1e-6, f"margin {audit['margin']}, expected {EXPECTED['margin']}")
    loo = {f["criterion"]: f["new_leaders"] for f in audit["leave_one_out_flips"]}
    v.ok(loo == EXPECTED["loo_flips"], f"leave-one-out flips {loo}, expected {EXPECTED['loo_flips']}")
    v.ok(audit["solo_decisive_weights"] == EXPECTED["solo_decisive"], f"solo-decisive {audit['solo_decisive_weights']}")
    v.ok(audit["prior_match"] is EXPECTED["prior_match"], f"prior_match {audit['prior_match']}")
    cf = audit["cheapest_flip"]
    v.ok(
        cf is not None and (cf["criterion"], cf["points"]) == EXPECTED["cheapest_flip"],
        f"cheapest flip {cf}, expected {EXPECTED['cheapest_flip']}",
    )
    v.ok(
        audit["flippable_count"] == EXPECTED["flippable_count"],
        f"flippable_count {audit['flippable_count']}, expected {EXPECTED['flippable_count']}",
    )
    v.ok(audit["tied"] == [], "the worked example must not report a tie")

    # --- the hash must cover everything the document asserts
    for field, value in (
        ("locked_at_utc", "2025-01-01T00:00:00Z"),
        ("version", 9),
        ("expected_winner", "Vendor A"),
        ("decided_by", "somebody else"),
        ("domain", "tampered"),
        ("originally_locked_at_utc", "2024-01-01T00:00:00Z"),
    ):
        tampered = json.loads(json.dumps(lock))
        tampered[field] = value
        v.ok(compute_lock_hash(tampered) != lock["lock_hash"], f"editing '{field}' does not break the lock hash")
    tampered = json.loads(json.dumps(lock))
    tampered["criteria"][1]["weight"] = 70.0
    v.ok(compute_lock_hash(tampered) != lock["lock_hash"], "editing a weight does not break the lock hash")
    tampered = json.loads(json.dumps(lock))
    tampered["scale"]["2"] = "anything at all"
    v.ok(compute_lock_hash(tampered) != lock["lock_hash"], "editing the scale does not break the lock hash")
    amended = json.loads(json.dumps(lock))
    amended["history"] = [{"at_utc": "x", "to_version": 2, "reason": "y", "changes": ["z"]}]
    amended["lock_hash"] = compute_lock_hash(amended)
    erased = json.loads(json.dumps(amended))
    erased["history"] = []
    v.ok(compute_lock_hash(erased) != amended["lock_hash"], "erasing the change log does not break the lock hash")

    forged = json.loads(json.dumps(lock))
    forged["criteria"][1]["weight"] = 70.0
    forged["criteria"][0]["weight"] = 10.0
    v.raises(lambda: verify_lock_integrity(forged, "forged.json"), "edited by hand", "a forged weight")
    unbalanced = json.loads(json.dumps(lock))
    unbalanced["criteria"][1]["weight"] = 70.0
    unbalanced["lock_hash"] = compute_lock_hash(unbalanced)
    v.raises(lambda: verify_lock_integrity(unbalanced, "unbalanced.json"), "not 100%", "weights that do not sum to 100")
    stripped = json.loads(json.dumps(lock))
    del stripped["version"]
    v.raises(lambda: verify_lock_integrity(stripped, "stripped.json"), "missing", "a lock with a deleted field")

    # --- a rename is a change, not a cosmetic edit
    renamed = json.loads(json.dumps(lock["criteria"]))
    renamed[3]["name"] = "Culture fit"
    rename_changes = diff_criteria(lock["criteria"], renamed)
    v.ok(
        any(c.startswith("RENAMED") for c in rename_changes),
        f"renaming a criterion produced no change-log entry: {rename_changes}",
    )

    # --- type confusion must be loud, never coerced
    def scored_with(mutate) -> dict:
        doc = json.loads(json.dumps(scores_doc))
        mutate(doc)
        return score_options(lock, doc)

    v.raises(lambda: scored_with(lambda d: d["options"][2]["scores"].__setitem__("cost", 2.9)),
             "whole number", "a fractional score of 2.9")
    v.raises(lambda: scored_with(lambda d: d["options"][1]["scores"].__setitem__("integration", True)),
             "whole number", "a boolean score of true")
    v.raises(lambda: scored_with(lambda d: d["options"][1]["scores"].__setitem__("integration", "3")),
             "whole number", "a string score of \"3\"")
    v.raises(lambda: scored_with(lambda d: d["options"][1]["scores"].__setitem__("integration", 7)),
             "outside the 0-4 scale", "an out-of-range score of 7")
    v.raises(lambda: scored_with(lambda d: d["options"][1].__setitem__("name", "Vendor C")),
             "both named", "two options with the same name")
    v.raises(lambda: scored_with(lambda d: d["options"][1]["scores"].pop("cost")),
             "missing scores for", "an omitted criterion")
    v.raises(lambda: scored_with(lambda d: d["options"][0].__setitem__("evidence", "read the deck")),
             "not an object", "an evidence field that is a string, not an object")

    # --- the scale is fixed; a widened one must be refused at lock, not at scoring
    def widened_scale() -> dict:
        widened = load_json(ASSETS / "example-criteria.json", "criteria")
        widened["scale"] = {str(i): f"level {i}" for i in range(11)}
        return validate_spec(widened)

    v.raises(widened_scale, f"fixed at 0-{MAX_SCORE}", "a criteria file that widens the scale to 0-10")
    v.ok(
        md_cell("Vendor | A\nsecond line") == "Vendor \\| A second line",
        "a pipe or a newline in user text still breaks the table row it is rendered into",
    )

    # --- the criteria ceiling in SKILL.md is enforced at lock, not merely recommended
    def crowded_spec(extra: int) -> dict:
        spec_more = load_json(ASSETS / "example-criteria.json", "criteria")
        spec_more["criteria"] = spec_more["criteria"] + [
            dict(spec_more["criteria"][1], id=f"filler_{i}", name=f"Filler {i}", swing=10)
            for i in range(extra)
        ]
        return validate_spec(spec_more)

    v.ok(
        len(crowded_spec(3)["criteria"]) == MAX_CRITERIA,
        f"{MAX_CRITERIA} criteria must still lock; {MAX_CRITERIA} is the ceiling, not one past it",
    )
    v.raises(lambda: crowded_spec(4), f"the ceiling is {MAX_CRITERIA}", f"a criteria file with {MAX_CRITERIA + 1} criteria")

    # --- a tie is not a win
    tie = json.loads(json.dumps(scores_doc))
    tie["options"][2]["scores"] = dict(tie["options"][1]["scores"])
    tie_scored = score_options(lock, tie)
    ta = tie_scored["audit"]
    v.ok(len(ta["tied"]) == 2, f"tied scorecard reported tied={ta['tied']}")
    v.ok(ta["winner"] is None and ta["margin"] is None, "a tied scorecard must not name a winner or a margin")
    v.ok(ta["prior_match"] is None, "a tied scorecard must not report a prior match or mismatch")
    tie_md = render_result_md(lock, tie_scored, True)
    v.ok("**TIED**" in tie_md, "tied result document is missing the TIED line")
    v.ok("| = |" in tie_md, "a tied option is still given an ordinal rank in the result table")
    for forbidden in ("survives removal", "0.00-point", "PRIOR MISMATCH", "**THIN**", "| 1 | Vendor"):
        v.ok(forbidden not in tie_md, f"tied result document wrongly claims '{forbidden}'")

    # --- a leave-one-out flip that lands on a tie names no new winner
    flip_tie = json.loads(json.dumps(scores_doc))
    flip_tie["options"][0]["scores"] = {"implementation_risk": 4, "cost": 1, "integration": 2, "support": 1}
    flip_tie["options"][1]["scores"] = {"implementation_risk": 3, "cost": 1, "integration": 3, "support": 1}
    flip_tie["options"][2]["scores"] = {"implementation_risk": 2, "cost": 1, "integration": 3, "support": 1}
    flip_tie_scored = score_options(lock, flip_tie)
    fa = flip_tie_scored["audit"]
    v.ok(fa["winner"] == "Vendor A", f"flip-to-tie case must be won outright by Vendor A, got {fa['winner']}")
    got_flips = [(f["criterion"], f["new_leaders"]) for f in fa["leave_one_out_flips"]]
    v.ok(
        got_flips == [("Implementation risk", ["Vendor B", "Vendor C"])],
        f"removing the decisive criterion leaves Vendor B and Vendor C level; audit reported {got_flips}",
    )
    flip_tie_md = render_result_md(lock, flip_tie_scored, True)
    v.ok(
        "Vendor B, Vendor C tie for the lead" in flip_tie_md,
        "a leave-one-out flip that lands on a tie must be reported as a tie",
    )
    for forbidden in ("the winner becomes Vendor B", "the winner becomes Vendor C"):
        v.ok(forbidden not in flip_tie_md, f"a flip that lands on a tie wrongly claims '{forbidden}'")

    # --- one eligible option: no untested all-clears
    one = json.loads(json.dumps(scores_doc))
    one["options"][1]["scores"]["implementation_risk"] = 1
    one_scored = score_options(lock, one)
    v.ok(one_scored["audit"]["eligible_count"] == 1, "expected exactly one eligible option in the single-survivor case")
    one_md = render_result_md(lock, one_scored, True)
    v.ok("ONLY ONE OPTION CLEARED THE MINIMUMS" in one_md, "single-survivor result is missing its warning")
    for forbidden in ("survives removal of any single criterion", "No single-criterion", "No whole-point revision"):
        v.ok(forbidden not in one_md, f"single-survivor result wrongly claims '{forbidden}'")

    # --- no eligible option at all
    none_doc = json.loads(json.dumps(scores_doc))
    for opt in none_doc["options"]:
        opt["scores"]["implementation_risk"] = 1
    none_scored = score_options(lock, none_doc)
    v.ok(none_scored["audit"]["eligible_count"] == 0, "expected zero eligible options")
    none_md = render_result_md(lock, none_scored, True)
    v.ok("NO ELIGIBLE OPTION" in none_md, "all-excluded result is missing its guidance line")
    v.ok("survives removal" not in none_md, "all-excluded result wrongly claims robustness")

    # --- null means not assessed, not zero
    nulls = json.loads(json.dumps(scores_doc))
    nulls["options"][2]["scores"]["integration"] = None
    null_scored = score_options(lock, nulls)
    vc = [o for o in null_scored["results"] if o["name"] == "Vendor C"][0]
    v.ok(vc["incomplete"] and not vc["excluded"], "a null score must be INCOMPLETE, never EXCLUDED")
    v.ok(vc["not_assessed"] == ["Integration with existing systems"], f"not_assessed {vc['not_assessed']}")
    null_md = render_result_md(lock, null_scored, True)
    v.ok("INCOMPLETE — not assessed on" in null_md, "null result is missing its INCOMPLETE row")
    v.ok("INFORMATION GAP" in null_md, "null result is missing its information-gap line")

    # --- a hard exclusion is never hidden behind an unassessed cell
    both = json.loads(json.dumps(scores_doc))
    both["options"][0]["scores"]["support"] = None
    both_scored = score_options(lock, both)
    va_both = [o for o in both_scored["results"] if o["name"] == "Vendor A"][0]
    v.ok(va_both["excluded"] and va_both["incomplete"], "Vendor A must be both excluded and incomplete here")
    both_md = render_result_md(lock, both_scored, True)
    v.ok(
        "EXCLUDED — below minimum on Implementation risk; also not assessed on Support responsiveness" in both_md,
        "an option below a minimum and also unassessed must report both facts, the exclusion first",
    )
    v.ok(
        "INFORMATION GAP (already excluded)" in both_md,
        "an already-excluded option is offered as the evidence to gather next",
    )

    # --- multiple scorers
    multi = json.loads(json.dumps(scores_doc))
    multi["options"][0]["scores"]["cost"] = {"alice": 4, "bob": 3}   # mean 3.5 -> 3, round half down
    multi["options"][1]["scores"]["cost"] = {"alice": 4, "bob": 0}   # spread 4 -> disagreement
    multi_scored = score_options(lock, multi)
    va = [o for o in multi_scored["results"] if o["name"] == "Vendor A"][0]
    v.ok(va["scores"]["cost"] == 3, f"two scorers at 4 and 3 must round half down to 3, got {va['scores']['cost']}")
    dis = multi_scored["audit"]["disagreements"]
    v.ok(len(dis) == 1 and dis[0]["option"] == "Vendor B" and dis[0]["spread"] == 4, f"disagreements {dis}")
    v.ok("DISAGREEMENT" in render_result_md(lock, multi_scored, True), "disagreement is not surfaced in the document")
    v.raises(lambda: scored_with(lambda d: d["options"][1]["scores"].__setitem__("cost", {"alice": 2.5})),
             "whole number", "a fractional score from one of several scorers")
    v.raises(lambda: scored_with(lambda d: d["options"][1]["scores"].__setitem__("cost", {})),
             "empty object", "an empty multi-scorer object")

    # --- documents, files and the note command
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        paths = write_lock(lock, tmpdir)
        text = paths["md"].read_text(encoding="utf-8")
        v.ok("24.0" in text and lock["lock_hash"] in text, "rendered lock document is missing its weights or hash")
        v.ok("Not assessed yet" in text, "rendered lock document is missing the not-assessed scale row")
        v.raises(lambda: write_lock(lock, tmpdir), "already exists", "silently overwriting an existing lock")
        v.ok(write_lock(lock, tmpdir, allow_overwrite=True)["json"].exists(), "an explicit re-lock must be allowed")

        noted = assemble_lock(
            decision=lock["decision"], domain=lock["domain"], decided_by=lock["decided_by"],
            expected_winner=lock["expected_winner"],
            expected_winner_would_lose_if=lock["expected_winner_would_lose_if"],
            options_already_visible=lock["options_already_visible"], scale=lock["scale"],
            criteria_weighted=lock["criteria"], version=2, locked_at=lock["locked_at_utc"],
            originally_locked_at=lock["originally_locked_at_utc"],
            history=[{"at_utc": now_utc(), "from_version": 1, "to_version": 2, "kind": "note",
                      "reason": "the operations lead overrode the result and picked Vendor B",
                      "amended_by": "sam", "options_already_seen": True,
                      "changes": ["NOTE (no criterion changed)"]}],
        )
        v.ok(noted["lock_hash"] != lock["lock_hash"], "a note must change the lock hash")
        verify_lock_integrity(noted, "noted")
        v.checks += 1
        note_md = render_lock_md(noted)
        v.ok("NOTE (no criterion changed)" in note_md and "overrode" in note_md, "the note is not in the change log")

    # --- the Stop-first disclosure has a field, and the field is loud in both documents
    v.ok(lock["options_already_visible"] is True, "the worked example must record that the options were visible")
    lock_md = render_lock_md(lock)
    v.ok(
        "- Options already visible when the criteria were first written: YES" in lock_md,
        "the lock document does not state, in its header, that the options were already visible",
    )
    v.ok(
        "cannot demonstrate that the criteria predated the options" in lock_md.split("| # |")[0],
        "the visibility disclosure is not above the criteria table, where a skim-reader sees it",
    )
    v.ok(
        "the weights, the scale, both timestamps" in lock_md,
        "the lock document omits the scale from what it says the hash covers, and the hash covers it",
    )
    v.ok(
        "- What would have to be true for it to lose: the switch-over plan" in lock_md,
        "the lock document does not carry the condition recorded for the prior to lose",
    )

    blind_spec = load_json(ASSETS / "example-criteria.json", "criteria")
    blind_spec.pop("expected_winner", None)
    blind_spec.pop("expected_winner_would_lose_if", None)
    blind_spec["options_already_visible"] = False
    blind = lock_from_spec(validate_spec(blind_spec), version=1, history=[],
                           locked_at="2026-08-07T09:00:00Z", originally_locked_at="2026-08-07T09:00:00Z")
    blind_md = render_lock_md(blind)
    v.ok(
        "- Options already visible when the criteria were first written: no" in blind_md,
        "a criteria-first lock does not state that no option was visible",
    )
    for forbidden in ("cannot demonstrate", "What would have to be true for it to lose"):
        v.ok(forbidden not in blind_md, f"a criteria-first lock with no prior wrongly says '{forbidden}'")

    for field, value in (("options_already_visible", False), ("expected_winner_would_lose_if", "something else")):
        tampered = json.loads(json.dumps(lock))
        tampered[field] = value
        v.ok(compute_lock_hash(tampered) != lock["lock_hash"], f"editing '{field}' does not break the lock hash")

    result_md_prior = render_result_md(lock, scored, True)
    v.ok(
        "The condition recorded at lock time for that prior to lose was" in result_md_prior,
        "the result document reports a prior match without the condition recorded against it",
    )
    v.ok(
        "- Options already visible when the criteria were first written: YES" in result_md_prior
        and "cannot demonstrate that the criteria predated the options" in result_md_prior,
        "the result document does not repeat the visibility disclosure the lock document carries",
    )
    superseded_md = render_result_md(lock, scored, True, superseded_by="scorecard-lock-v3.json")
    v.ok("scorecard-lock-v3.json is " in superseded_md, "a result scored against an older lock says nothing about it")
    v.ok("scorecard-lock-v3.json" not in result_md_prior, "the superseded warning appears when no newer lock exists")

    # --- a prior with no way to lose, and a prior with no options to have seen, are both refused
    def prior_spec(**changes) -> dict:
        raw = load_json(ASSETS / "example-criteria.json", "criteria")
        raw.update(changes)
        return raw

    v.raises(lambda: validate_spec(prior_spec(expected_winner_would_lose_if=None)),
             "second half of the question", "a recorded prior with no stated way to lose")
    v.raises(lambda: validate_spec(prior_spec(expected_winner_would_lose_if="n/a")),
             "second half of the question", "a recorded prior fobbed off with 'n/a'")
    v.raises(lambda: validate_spec(prior_spec(options_already_visible=False)),
             "anchors the criteria", "a prior recorded while the options are said to be invisible")
    v.raises(lambda: validate_spec(prior_spec(expected_winner=None)),
             "cannot be reported", "a losing condition with no prior attached to it")
    v.raises(lambda: validate_spec(prior_spec(options_already_visible="yes")),
             "must be true or false", "options_already_visible written as a string")

    # --- a key the script does not read must say so; a correct file must not be nagged at
    v.warns(lambda: validate_spec(prior_spec(options_visible=True)),
            "did you mean 'options_already_visible'", "a near-miss spelling of options_already_visible")
    v.warns(lambda: validate_spec(prior_spec(notes="ignore me")), "does not read", "an unrecognised top-level key")
    v.quiet(lambda: validate_spec(prior_spec(_note="a comment the author left for themselves")),
            "an underscore-prefixed comment key")
    v.quiet(lambda: validate_spec(load_json(ASSETS / "example-criteria.json", "criteria")),
            "the bundled example criteria file")
    crit_extra = prior_spec()
    crit_extra["criteria"] = [dict(crit_extra["criteria"][0], weight=99)] + crit_extra["criteria"][1:]
    v.warns(lambda: validate_spec(crit_extra), "does not read", "a stray key inside a criterion")

    # --- the change log never guesses whether the options were visible
    ns = argparse.Namespace
    v.ok(entry_after_options(ns(after_seeing_options=False, before_seeing_options=False), lock, "note") is True,
         "a lock whose options were visible from the start must log every later entry as after-options")
    v.raises(lambda: entry_after_options(ns(after_seeing_options=False, before_seeing_options=True), lock, "note"),
             "contradicts the lock", "--before-seeing-options against a lock whose options were already visible")
    v.raises(lambda: entry_after_options(ns(after_seeing_options=False, before_seeing_options=False), blind, "note"),
             "needs to know whether the options were visible", "a note on a blind lock with neither flag")
    v.raises(lambda: entry_after_options(ns(after_seeing_options=True, before_seeing_options=True), blind, "note"),
             "contradict each other", "both visibility flags at once")
    v.ok(entry_after_options(ns(after_seeing_options=True, before_seeing_options=False), blind, "note") is True,
         "--after-seeing-options on a blind lock must record YES")
    v.ok(entry_after_options(ns(after_seeing_options=False, before_seeing_options=True), blind, "note") is False,
         "--before-seeing-options on a blind lock must record no, not the old hardcoded YES")

    # --- outputs never land inside the skill package, and never off a superseded lock
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        crit = work / "criteria.json"
        crit.write_text(json.dumps(blind_spec), encoding="utf-8")
        def run(argv: list[str]) -> None:
            parsed = build_parser().parse_args(argv)
            parsed.func(parsed)

        v.raises(lambda: run(["lock", "--criteria", str(crit), "--out", str(SKILL_ROOT / "assets")]),
                 "inside the skill's own directory", "writing the user's lock into the skill package")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run(["lock", "--criteria", str(crit), "--out", str(work)])
        v.ok((work / "scorecard-lock-v1.json").exists(), "an ordinary lock into the user's own folder must succeed")

        note_v1 = ["note", "--lock", str(work / "scorecard-lock-v1.json"), "--reason",
                   "the finance trustee objects to the cost weight but is not moving it",
                   "--before-seeing-options", "--out", str(work)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run(note_v1)
        v2 = load_json(work / "scorecard-lock-v2.json", "lock")
        verify_lock_integrity(v2, "v2")
        v.checks += 1
        v.ok(v2["history"][0]["options_already_seen"] is False,
             "a note taken before the options arrived is still logged as after-options")
        v.ok("| no |" in render_lock_md(v2), "the change-log row does not print the recorded visibility")
        v.raises(lambda: run(note_v1), "is the current lock", "a second note taken against the superseded v1")
        v.raises(lambda: run(["amend", "--lock", str(work / "scorecard-lock-v1.json"), "--criteria", str(crit),
                              "--reason", "a second amendment made off the stale v1 file",
                              "--before-seeing-options", "--out", str(work)]),
                 "is the current lock", "an amendment made against the superseded v1")

        # an amendment must not quietly reset what the lock records about the original sitting
        widened = json.loads(crit.read_text())
        widened["criteria"][1]["swing"] = 70
        widened["options_already_visible"] = False
        wide = work / "criteria-v2.json"
        wide.write_text(json.dumps(widened), encoding="utf-8")
        visible_dir = work / "visible"
        visible_dir.mkdir()
        vis_crit = visible_dir / "criteria.json"
        vis_crit.write_text(json.dumps(load_json(ASSETS / "example-criteria.json", "criteria")), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run(["lock", "--criteria", str(vis_crit), "--out", str(visible_dir)])
            wide_vis = json.loads(vis_crit.read_text())
            wide_vis["criteria"][1]["swing"] = 70
            wide_vis["options_already_visible"] = False
            (visible_dir / "criteria-v2.json").write_text(json.dumps(wide_vis), encoding="utf-8")
            run(["amend", "--lock", str(visible_dir / "scorecard-lock-v1.json"),
                 "--criteria", str(visible_dir / "criteria-v2.json"),
                 "--reason", "the reference call revealed a renewal uplift not in the quote",
                 "--out", str(visible_dir)])
        # a re-lock takes its change-log row's visibility from the criteria file, like the lock
        # itself, so the column means the same thing in every row of the table
        for folder, source, visible, reason in (
            ("relock-blind", crit, False, "the decision statement named the wrong team entirely"),
            ("relock-visible", vis_crit, True, "the first lock recorded the wrong cost minimum"),
        ):
            rl = work / folder
            rl.mkdir()
            rl_crit = rl / "criteria.json"
            rl_crit.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                run(["lock", "--criteria", str(rl_crit), "--out", str(rl)])
                run(["lock", "--criteria", str(rl_crit), "--out", str(rl),
                     "--i-am-relocking-and-here-is-why", reason])
            relocked = load_json(rl / "scorecard-lock-v1.json", "lock")
            v.ok(
                relocked["history"][0]["options_already_seen"] is visible,
                f"the re-lock change-log row ignored the criteria file's visibility in {folder}",
            )
            v.ok(
                ("| YES |" if visible else "| no |") in render_lock_md(relocked),
                f"the re-lock row in {folder} prints the wrong value in the visibility column",
            )
            # and a re-lock cannot leave a later version behind to outrank the v1 it writes
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                run(["note", "--lock", str(rl / "scorecard-lock-v1.json"), "--reason",
                     "recording that the re-locked criteria were read back to the group",
                     *([] if visible else ["--before-seeing-options"]), "--out", str(rl)])
            v.raises(
                lambda rl=rl, rl_crit=rl_crit, reason=reason: run(
                    ["lock", "--criteria", str(rl_crit), "--out", str(rl),
                     "--i-am-relocking-and-here-is-why", reason]),
                "outranks it",
                f"a re-lock in {folder} that would leave scorecard-lock-v2.json shadowing the new v1",
            )

        amended_lock = load_json(visible_dir / "scorecard-lock-v2.json", "lock")
        v.ok(amended_lock["options_already_visible"] is True,
             "an amendment reset the record of whether the options were visible when the criteria were written")
        v.ok(amended_lock["expected_winner_would_lose_if"] == lock["expected_winner_would_lose_if"],
             "an amendment dropped the condition recorded for the prior to lose")

    result_text = render_result_md(lock, scored, True)
    for needed in ("EXCLUDED", "DEPENDS ON ONE CRITERION", "PRIOR MATCH", "**1-point**", "Evidence cited"):
        v.ok(needed in result_text, f"result document is missing '{needed}'")
    v.ok("0.40-point" not in result_text, "result document still reports a fractional revision the scale cannot express")

    print(f"VERIFY OK — {v.checks} assertions passed against the worked example and the failure paths in SKILL.md.")


# --------------------------------------------------------------------------- cli


OUT_HELP = (
    "folder for the user's decision documents (default: current directory). Never the skill's "
    "own directory — pass an absolute path to where this decision's files live"
)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scorecard.py",
        description="Lock decision criteria before options are visible, then score against the lock.",
    )
    p.add_argument("--verify", action="store_true", help="run the worked example and the failure paths, and assert every published number")
    sub = p.add_subparsers(dest="command")

    lk = sub.add_parser("lock", help="write a timestamped, hashed lock from a criteria JSON file")
    lk.add_argument("--criteria", required=True, help="path to the criteria JSON file")
    lk.add_argument("--out", default=".", help=OUT_HELP)
    lk.add_argument(
        "--i-am-relocking-and-here-is-why",
        default=None,
        metavar="REASON",
        help="the only way to overwrite an existing lock; the reason and the old timestamp go into the change log",
    )
    lk.set_defaults(func=cmd_lock)

    sc = sub.add_parser("score", help="score options against an existing lock")
    sc.add_argument("--lock", required=True, help="path to scorecard-lock-vN.json")
    sc.add_argument("--scores", required=True, help="path to the scores JSON file")
    sc.add_argument("--out", default=".", help=OUT_HELP)
    sc.add_argument("--accept-unbound", action="store_true", help="score even if the scores file does not carry the lock hash")
    sc.set_defaults(func=cmd_score)

    am = sub.add_parser("amend", help="change a locked criterion or weight and record it in the change log")
    am.add_argument("--lock", required=True, help="path to the current scorecard-lock-vN.json")
    am.add_argument("--criteria", required=True, help="path to the revised criteria JSON file")
    am.add_argument("--reason", required=True, help="what new information forced this change")
    am.add_argument("--by", default=None, help="who authorised the change")
    am.add_argument("--after-seeing-options", action="store_true", help="record that the options were already visible when this change was made")
    am.add_argument("--before-seeing-options", action="store_true", help="record that no option had been seen or named when this change was made")
    am.add_argument("--out", default=".", help=OUT_HELP)
    am.set_defaults(func=cmd_amend)

    nt = sub.add_parser("note", help="append a dated entry to the change log without changing any criterion")
    nt.add_argument("--lock", required=True, help="path to the current scorecard-lock-vN.json")
    nt.add_argument("--reason", required=True, help="the override, objection or decision being recorded")
    nt.add_argument("--by", default=None, help="who recorded it")
    nt.add_argument("--after-seeing-options", action="store_true", help="record that the options were already visible when this note was made")
    nt.add_argument("--before-seeing-options", action="store_true", help="record that no option had been seen or named when this note was made")
    nt.add_argument("--out", default=".", help=OUT_HELP)
    nt.set_defaults(func=cmd_note)

    vf = sub.add_parser("verify", help="run the worked example and the failure paths, and assert every published number")
    vf.set_defaults(func=cmd_verify)
    return p


def main(argv: list[str]) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "verify", False) and not getattr(args, "command", None):
        cmd_verify(args)
        return
    if not getattr(args, "command", None):
        parser.print_help(sys.stderr)
        sys.stderr.write("\nscorecard: no command given. Use lock, score, amend, note or --verify.\n")
        sys.exit(2)
    args.func(args)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except ScorecardError as exc:
        sys.stderr.write(f"scorecard: {exc}\n")
        sys.exit(2)
    except KeyboardInterrupt:
        sys.stderr.write("scorecard: interrupted\n")
        sys.exit(2)
    except OSError as exc:
        sys.stderr.write(f"scorecard: file system error: {exc}\n")
        sys.exit(2)
