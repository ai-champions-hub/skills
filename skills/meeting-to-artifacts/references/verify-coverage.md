# What `--verify` asserts

`python3 "$SKILL_DIR/scripts/emit_artifacts.py" --verify` builds the bundled
fixture, emits every artifact into a temporary directory, and asserts the
**contents** of each one. It exits 3 on any mismatch and prints the assertion
that failed. It touches nothing outside its temp directory.

The fixture is a four-person operating review with one decision, one live
disagreement, four commitments (one with no owner, one with no date), one
deferred item, one open question and two calendar holds.

## Artifact correctness

- All four artifacts exist and are non-empty.
- Four tracker rows, every one carrying a non-empty quote and a `row_key`.
- The ownerless commitment reads `[NO OWNER NAMED]` and is flagged `NO-OWNER`;
  the dateless one reads `[NO DATE AGREED]` and is flagged `NO-DATE`. Neither
  was filled in and neither leaked into the assigned commitments list.
- The two exceptions land under two different headings: the commitment with a
  named owner and no date under `Owner named, no date agreed` with its owner
  still on it, the unowned one under `Agreed with nobody named`, and neither
  under the other. `## Commitments` prints either way.
- The follow-up is real CommonMark: an H1 title and exactly nine H2 headings in
  the documented order, each with a blank line before and after, and every
  continuation line nested under a list item. Where `markdown` is importable it
  is rendered and `Not agreed` is asserted to be an `h2`, not body text, with at
  least twelve `li` elements rather than one run-on paragraph.
- A line break inside a free-text field cannot become markdown block structure. A
  two-line verbatim quote and a commitment carrying a blank line and a `#` heading
  leave the follow-up's H1 and its nine H2s exactly as they were, emit no heading
  in the decisions record, and keep every word, rendered on one line.
- A meeting with no commitments still writes the tracker: the file is on disk with
  the header row and no data rows, and the run reports `0 added, 0 updated,
  0 unchanged`.
- A meeting with every date taken out of it writes **no `.ics` at all**, still
  writes the other three, reports `ics: None` and `0 events`, keeps the `Dates`
  section in the follow-up, and says in the message that there is no calendar
  file with it. A calendar file left in that directory by an earlier run of the
  same meeting is removed rather than left to be forwarded.
- The `Dates` block carries the time and zone of the timed hold, not just the
  day, and tells the reader the .ics carries no quotes.
- Both positions in the disagreement appear under `Not agreed` with their names,
  and the dissenting quote appears in the decisions record.
- Decided, discussed and deferred are three separate sections.

## Table shape, in both artifacts

Every markdown table row in the decisions record **and** in the follow-up has
exactly as many cells as its header, counted with a split that honours the `\|`
escape. This is the assertion whose absence let a live rendering defect through
every mechanical gate in this project: the `Flags` cell was the one column not
escaped, flags are pipe-joined, and `NO-OWNER|NO-DATE` produced a seven-cell row
under a six-column header. No renderer complains - GFM drops the overflow - so
the `Speaker` column silently vanished from exactly the unowned-and-undated rows
the record exists to surface.

- A pipe inside a quote does not break a decisions-record table row.
- A commitment that is both unowned and undated produces a six-cell row whose
  flags cell reads `NO-OWNER, NO-DATE` and whose speaker is still `A. Rowan`.
- The tracker's `flags` column is still pipe-joined `NO-OWNER|NO-DATE`; only the
  markdown rendering re-separates them, so the merge contract is untouched.

## The attribution line and a non-response

- The follow-up contains no `(decided by ...)` parenthetical. The attribution is
  its own labelled line, which reads as English whether `decided_by` holds a name
  or three sentences - it used to be inlined mid-sentence, and the case that
  broke it was the one that matters most.
- A decision carrying `not_answered_by` renders the script's fixed sentence in
  both artifacts, naming one person or two grammatically, and in the decisions
  record it prints below the `Recorded dissent` line rather than four lines away.
- `not_answered_by` given as a bare string is rejected, for the same reason
  `participants` is: a name would be exploded one character per person.
- An abstention with `stance: declined_to_state` renders as "Declined to state a
  position." with its quote intact; one held position plus one abstention is
  rejected as one-sided; an invented stance is rejected.

## The tracker loop

- A second run of the same meeting reports `0 added, 0 updated, 4 unchanged`
  and the file still has four rows.
- The prescribed correction loop: a `status` is hand-edited to `done`, the
  missing owner and the missing date are filled in, and the meeting is re-run.
  The result must be `0 added, 2 updated`, still four rows, `due_date` now
  `2026-08-20`, `owner` now the named person, the `NO-DATE` and `NO-OWNER` flags
  gone, and the hand-edited `status` still `done`.
- Formula injection: a title, commitment, owner, quote and speaker each starting
  with `=`, `+`, `-` or `@` are written with a leading apostrophe, and no cell in
  any text column begins with a formula character.

## The calendar file

- Parses, CRLF throughout, no bare LF, every physical line within 75 octets.
- Six events, four all-day dates, UIDs unique and stable across runs.
- The 14:00 America/New_York hold is emitted as `20260812T180000Z` for 45
  minutes.
- **No quote from the fixture appears anywhere in the default .ics**, and each
  description points at the decisions record instead. `--ics-quotes` puts the
  quote back.
- Both holds are `TRANSP:OPAQUE`, including the all-day one; every due date and
  deferred-item event is `TRANSP:TRANSPARENT`.
- `parse_ics` rejects a `BEGIN:VCALENDAR` / `END:VCALENDAR` pair with no
  components in it, naming the missing component. It used to check only the outer
  wrapper, return `[]` and call that file valid - which is how an empty calendar
  that no importer accepts passed the skill's own self-check.
- The repeated hour on the day the clocks go back is placed where the extraction
  says: `dst_occurrence: first` emits `20261101T053000Z` and `second` emits
  `20261101T063000Z`, an hour apart, from the same `01:30`.

## Owners, timezones, timeframes and paraphrase

These four are checked in **both** directions, because a validator that blocks
ordinary correct work is one people stop running, and its findings then protect
nobody.

- A hold carrying a `time` with no `meeting.timezone`, and with
  `"timezone": null`, is rejected, and the reason names both the field and the
  `"timezone": "UTC"` escape hatch. The same fixture with the times removed, and
  the same fixture with an explicit `UTC`, both still run - and the explicit-UTC
  one emits the 14:00 hold as `20260812T140000Z`.
- Four placeholder owners are rejected - `Someone`, `TBD`, `whoever picks it up`,
  and the script's own `[NO OWNER NAMED]` marker - each with a reason naming the
  recovery, "Leave 'owner' out". The spelled-out forms a model reaches for as
  readily as the abbreviation - `to be decided`, `to be confirmed`, `to be
  determined`, `to be assigned`, `to be named`, `to be agreed` - are asserted to
  classify as placeholders in any casing.
- A role owner is **accepted**, then said out loud everywhere it matters: the
  follow-up carries "Owner recorded as a role, not a person named in the
  meeting", the decisions record's exceptions block carries "owner given as a
  role, not a person: Support lead", the tracker row is flagged `ROLE-OWNER`, and
  the run reports it.
- 34 legitimate owners are asserted to read as people, unflagged. The trap is
  occupational surnames and role words that are also names - `Baker`, `Cook`,
  `Carpenter`, `Marshall`, `Chase`, `Grant`, `Bishop`, `Dean`, `Head`, `Chief`,
  `Lead`, `Chair`, `Partner` - alongside initials, non-Latin names, hyphenated
  names, `Dana Okafor (support lead)` and `the Steering Group`. Six role forms
  are asserted to read as roles.
- A spoken `timeframe` reaches the message as "no return date set; stated as Q4,
  which is not a date", reaches the decisions record as
  `[NO DATE AGREED] - stated as Q4`, never lands in the tracker's `due_date`
  column, and produces no calendar event. A `timeframe` holding `2026-09-18` or
  `08/11/2026` is rejected; one reading `August 2026, after the audit` is not.
  An item carrying both a date and a timeframe prints only the date.
- `consent_confirmed` set on a meeting with `recorded: false` still runs - it may
  be a truthful answer - but the run says on stderr that no consent line is
  printed, and the record is asserted to carry "Meeting was recorded: no / not
  stated" and no consent line at all.
- A quote marked `[paraphrase]` changes the decisions record's standing sentence
  so it names which lines are the note-taker's wording; the unqualified "traces
  to a sentence spoken in the meeting, quoted below it. Nothing has been
  inferred." is asserted absent there and present in a record with no paraphrase
  in it.

## Rejections - 43 cases, each exits non-zero with a specific reason

Every one of these also asserts that no artifact was left behind in the output
directory. The count is produced by the run itself rather than maintained by
hand, so it cannot drift from what is actually asserted. Eight further
rejections are asserted separately, outside that counter: a duplicated key, a
3000-deep document, a filename clash, an empty `VCALENDAR`, and a non-string key
at each of the four allowlist levels.

- A commitment with no quote.
- `03/04/2026` (ambiguous day-month order).
- Seven partial or non-ISO dates the script must never complete:
  `August 2026`, `Tuesday`, `2026`, `-1`, `March 4`, `4 August`,
  `next Tuesdayish`.
- `9999-12-31` (outside the 1900-2100 bound).
- `action_items` and `commitmnets` in place of `commitments`.
- A misspelled key one level down, in three different sections, because the
  allowlist is per-section and a fix for one of them is not a fix: `due_date` for
  `due` on a commitment, `duration` for `duration_minutes` on a hold, and `stanze`
  for `stance` inside a position.
- An extraction whose keys are not all strings, at all four levels that check an
  allowlist. YAML 1.1 resolves a bare `yes:` key to a bool and a bare `1:` to an
  int, and sorting that alongside a misspelled string key raised `TypeError` -
  reported as `internal failure ... this is a bug` at exit 2, over what is an
  ordinary misspelled key at exit 1.
- `participants` as an integer, as one comma-joined string, and as
  `["A. Rowan", 5, true]` - only dicts and lists used to be rejected as elements,
  so that last one printed `Present: A. Rowan, 5, True`.
- `duration_minutes: true`.
- A hold at 02:30 on 2026-03-08 in America/New_York (a time that does not exist),
  rejected as skipped by the clocks going forward.
- A hold at 01:30 on 2026-11-01 in America/New_York (a time that happens twice),
  rejected as ambiguous rather than nonexistent, with the message naming
  `dst_occurrence` as the way to say which occurrence was meant. A
  `dst_occurrence` that is neither `first` nor `second` is rejected too.
- A hold with a time and no timezone, and one with a null timezone.
- Four placeholder owners, and a `timeframe` holding either date form.
- An empty extraction, and a one-sided disagreement.
- `not_answered_by` as a bare string.
- A disagreement with one held position and one abstention.
- A `stance` that is not one of the three allowed values.
- A tracker whose columns do not match, asserted byte-for-byte unmodified.
- An unrecognised IANA timezone.
- A JSON key repeated in the same object.
- A 3000-deep JSON document, which must exit 1 or 2 and create no tracker.
- A second meeting with the same date and title in the same output directory,
  which must exit 2 and leave the first meeting's follow-up byte-identical;
  `--overwrite` is then asserted to allow the regeneration.

## Two more assertions that are not rejections

- Two different non-Latin titles produce two different filenames rather than
  collapsing onto one.
- An all-day hold carrying `duration_minutes` says so on stderr rather than
  discarding it in silence.

## The property test

200 randomised extractions, seeded so the run is reproducible, fuzzing
`participants`, `duration_minutes`, `due`, `until`, `timezone` (including
removing it under a timed hold), the title (including non-Latin and
formula-prefixed) and the top-level key names. Each is
run through `main()` and asserted to either:

- exit 0 with all four artifacts present; or
- exit 1 or 2, with a stderr line beginning `error: `, no `Traceback`, and a
  **byte-identical tracker**.

This is the check that does not run against the hand-built fixture, and it is
what catches a new failure path that writes to the tracker and then reports a
clean rejection.
