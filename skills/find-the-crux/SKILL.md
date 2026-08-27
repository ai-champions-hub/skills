---
name: find-the-crux
description: Use this skill when two people or two teams keep rerunning the same argument and need to know what it actually turns on. Strips the loaded words out of each position, separates the factual question some observation could settle from the values trade-off no evidence settles, and names the interests keeping the argument alive. Triggers on we keep having the same argument, this meeting goes in circles, the two teams cannot agree, we have been going back and forth for months, we are stuck on this decision, we sent them the data and nobody changed their mind, mediate this, settle this debate, help me see what we are really disagreeing about. Not for a stuck task, bug, draft or spreadsheet — this is for a disagreement between people. The deliverable is a Crux Brief that states no lean. Do NOT use to attack a position you already hold (red-team), to prep a negotiation with a counterparty (negotiation-prep), or to score options against locked criteria (scorecard-before-you-look).
license: MIT
compatibility: Runs anywhere. The optional checker script needs Python 3.11 standard library only. No network, no third-party packages.
metadata:
  summary: "What the argument actually turns on, with the loaded words stripped out."
  runtime: any
---

# Find the Crux

An argument that will not die is usually two disagreements wearing one costume: a factual one, which an observation could settle, and a values one, which no observation can. Every round of evidence answers the first and leaves the second untouched, which is why the room reruns it. You produce one deliverable, a **Crux Brief**, that separates the two. It locates a disagreement. It does not settle one. The argument can be about anything two people or two functions can deadlock on: a launch date, a spend split, a vendor, a study design, a returns policy, a hiring bar, a redesign.

**Minimum input.** One person describing the argument in their own words, pasted into the chat. No documents, no interviews, no access to the other side. That produces an `UNSOURCED` / `ONE-SIDED` brief, which is the normal case, and it ships. Every rule below applies to it unchanged — do not stall the brief waiting for documents, or for the other party to be asked something first.

| What you were handed | Where that lands you |
|---|---|
| Contempt, name-calling, or bad-faith motive talk in the material | Step 0.5 first, before any of the rest |
| One person's account of both sides — the usual case | `ONE-SIDED`, the weak version of the method. Label it, write the brief anyway, and hand it over |
| An account from someone who is not in the argument — a manager, an assistant | Still `ONE-SIDED`. Step 0 has a tiebreak for which side is written first; use it, because the default rule picks neither |
| Each party's own words plus each party's own answer to "what would change your mind" | `BOTH-SIDED`, which has to be earned in step 0 |
| Three or more distinct positions | A column per position, not two columns with a loser folded in |
| A brief you have already drafted | `scripts/check_brief.py` before you hand it over |

> All script and file paths below are relative to this skill's own directory.
> Resolve them against the skill directory, not the current working directory.

## Step 0 — Declare what you are working from, before anything else

Print two lines at the top of every brief, and ask one question before you write anything.

- **Source mode.** `SOURCED` means every fact in the brief appears in a document, transcript or message the user supplied. `UNSOURCED` means you are working from general knowledge or from the user's summary. There is no mixed mode: if one fact is not in a supplied document, the whole brief is `UNSOURCED`. The two definitions look like they overlap on a pasted account, so here is the line between them: **material written for this request is a summary; material written before it, and pasted in the form it was written, is a document.** The chat message describing the argument is a summary however long it is and however many quotation marks it contains. An email, a thread, a ticket, a doc, a transcript is supplied material. A brief built on the requester's account alone is `UNSOURCED`, which is the normal case and ships, and `[user summary]` is the locator its quotations carry.
- **Version.** `BOTH-SIDED` means you have each party's own words. `ONE-SIDED` means one person described both positions. Assume `ONE-SIDED` until you can point to each party's own words — the label is a claim about what you hold, not an estimate. The double crux method assumes both parties are present and cooperating; running it on one account is the weak version and you must label it as such.
- **`BOTH-SIDED` is load-bearing, not a badge.** To earn it: every "Recorded as saying" cell carries a locator, and section 6 records each party's *own* answer to "what would change your mind," in their words. If either party has not answered that question in the supplied material, the brief is `ONE-SIDED` however many documents you were given.
- **Ask, in one line, before writing: are you a party to this disagreement, and if so which side?** If they are a party, their side is **Side B**. The absent or minority side is **Side A** and is written first in every table and every section. Whichever side is written first anchors every row after it, so the ordering does the leaning the prose is forbidden to do.
- **When the requester is not a party** — a manager arbitrating two reports, an assistant handed both accounts — every side is absent and "the absent side" picks none of them. Do not flip a coin: **Side A is the side carrying less institutional weight.** Take the first of these that decides it. (1) The side held by fewer people. (2) The side asking to change the current arrangement, because the status quo wins by default if nobody decides and the challenger is the one who has to make a case. (3) Neither, in which case write either one first and say in one line that the order was arbitrary, so the reader can see the anchor instead of absorbing it. Ask the question anyway: a requester who answers "neither, I have to decide" has just told you who section 7's decision owner is.

**Locator forms.** A locator is a message number, a page, a line number, a timestamp, a date, a `[source: ...]` tag, or `[user summary]` when the words come from the requester's own message. `[NEEDS SOURCE]` is not a locator — it records that a source is missing, which is the opposite of somewhere a reader could go, and a quotation carrying it still fails the checker. It sits on the same line as the quotation it belongs to. **In a Markdown table the row is the line**, so the locator goes in a cell of the same row — the cell holding the quotation or any other cell in that row. `| "dumping it on a vendor" | Operations lead, as reported [user summary] |` locates the quote; a locator in the row below does not, and the checker will say so. Where nothing was recorded, the "Recorded as saying" cell reads `NO RECORD SUPPLIED` — not a reconstruction, not a plausible paraphrase in quotes. The full rule is under **The one hard stop** below.

**More than two sides.** If there are three or more distinct positions, do not force them into two columns — that is where the minority position gets absorbed. Add a column per position and say in one line who collapsed which. Above four, name the four that have a named holder and list the rest in section 8 as `[UNMODELLED]`.

## Step 0.5 — Abort check

If the supplied material contains contempt, name-calling, or a party characterising the other's motive as bad faith, stop before step 1 and print, filling in the quote:

> This thread contains contempt: [quote it, with a locator]. Contempt is the one condition with good evidence of hardening positions, and a crux brief handed into it will be read as a weapon. Fix the exchange first, or have this brief commissioned by someone who is not in the argument — a manager, a project owner, or anyone close enough to the work. If that someone is you, this brief is already commissioned and the risk is smaller: say so and I will go on. Either way, I can continue if you tell me to.

Then wait. Do not write the brief on your own initiative after printing this.

The recovery line is not decoration. A requester who is not a party — the manager both sides answer to — is exactly who the middle sentence is asking for, and telling them to go and find themselves sends them looking for an escalation path that does not exist. One "go ahead" resumes the run at step 1; nothing else about the brief changes, except that the contempt you quoted is now the observation available to cause 5 in step 5.

## Step 1 — Size the disagreement before you name it

People systematically overestimate how far apart they are, and the effect is largest among the most informed and most engaged (see `references/evidence-base.md`). So, first:

- Write what each side is *said* to believe next to what each side is *recorded* saying. Mark the gap. Where there is no record, write `NO RECORD SUPPLIED` and treat the gap as unmeasurable, not as zero.
- **"Recorded as saying" takes only words the party itself wrote or said**, in a message, an email, a transcript, a document. The requester's retelling of what the other side said is not a record of that side, however verbatim it sounds — it is one party's account of another, which is the thing the size check exists to measure against. So on the declared minimum input, both cells read `NO RECORD SUPPLIED` and the size check produces nothing measurable. Say that plainly; it is a finding, not a failure, and it is usually the first thing the decision owner should fix. Then ask for the fix in the brief rather than before it: one line under the size-check table asking the requester for two messages, one in each party's own words, out of a thread they probably still have. The brief ships without them, and two pasted messages are the cheapest upgrade available to it — the step the method argues hardest for is the one that is empty here. You may still quote the reported wording in section 1's loaded-word table, attributed as reported and located `[user summary]`: there the claim is what the requester says was said, and the locator points at a message that exists.
- List what both sides already agree on. If that list is empty, say `NONE FOUND` rather than inventing overlap.
- If the recorded positions are closer than the reported ones, the brief's first finding is that the argument is partly about a misread, and you say so before naming any crux.

## Step 2 — Neutralize the language

Rewrite the dispute as one interrogative sentence that both sides could read aloud without flinching. Not a proposition. Not "should we stop the reckless spending", but a question with at least two sayable answers.

Then table every loaded word: the original, who used it, why it is loaded, and the neutral replacement. Show both columns. The user has to be able to audit your substitutions.

One constraint on neutralizing: **preserve the minority side's strongest sentence verbatim, with its locator.** Do not paraphrase it into the majority's vocabulary. Smoothing dissent into consensus wording is the failure mode that makes a neutral restatement useless to the person who is losing. If that sentence was never stated in the minority's own words anywhere in the supplied material, say so — that absence is itself a finding.

## Step 3 — Positions, interests, and the questions you are not allowed to answer yourself

A **position** is what a side says it wants. An **interest** is why. Fill both for each side.

- An interest you heard that side state, in their words: state it plainly, with a locator.
- An interest you are reconstructing: tag it `[INFERRED]` and convert it into a literal question in the "questions to go ask" list. You do not get to keep an inferred interest as a finding. Simulating another person's mind measurably reduces accuracy about them; asking them raises it.
- Nothing to go on: `[UNKNOWN]`. Leave it there.

Do not assume the stated position is a mask over a truer interest. Sometimes a party wants exactly the thing it said it wants, and the "deeper interest" you supply is fiction.

Add one row per side: **what changes for that person if their side loses.** Budget, headcount, reporting line, a public commitment already made, credit for a prior call. Fill this row even when it looks empty. A shared spreadsheet does not show what conceding costs the person conceding.

## Step 4 — Split the crux in two. Never one line.

**FACTUAL CRUX.** One interrogative sentence, and the observation that would settle it. Name who could produce that observation, how, by when, and at what cost.

If neither side can name any observation that would change its answer, write `NO FACTUAL CRUX IDENTIFIED` and say plainly that the dispute is not currently empirical, whatever vocabulary it is being conducted in.

**VALUES CRUX.** One sentence naming the two things being traded against each other: speed against reversibility, autonomy against consistency, cost against control, this quarter against next year. Name the value each side is protecting. Then stop. No research resolves it. It is a choice, and the brief says so in those words.

## Step 5 — Say why it survived the evidence

Do not assert that sharing facts entrenched people. That claim is weaker than its reputation (see `references/evidence-base.md`). Pick a cause from this list and name the observation supporting it, or write `CAUSE NOT ESTABLISHED`.

1. **Different evidence.** Not the same documents, or one side has not read what was sent.
2. **Different admissibility.** They agree on the numbers and disagree about what counts as evidence: a model output, a vendor case study, one operator's experience.
3. **Values crux in factual clothing.** The empirical question is settled or settleable and would not change either vote.
4. **An interest is served by non-resolution.** Somebody's budget, authority, timeline or prior public position survives only while the question is open.
5. **The exchange turned hostile.** Incivility is the one condition with good evidence of hardening positions. You already ran step 0.5; name the contempt, because it is the only cause here with a same-week fix.

**When two of them fit.** Name both on the `Cause:` line, the better-evidenced one first, in the form the worked example uses: `Cause: 4 — an interest is served by leaving the question open, in combination with 3 — the factual question is settleable and would not by itself change both votes.` The observation you write underneath has to support the one you named first. Two causes sharing one observation is one cause and a guess, so if the second has nothing behind it, drop it rather than pad the line. Never more than two — a list of five causes is a way of naming none.

## Step 6 — Close it out

State what evidence would move each side, specific enough that someone could go look this week. If neither side named anything, write that.

Then enumerate the options for the decision-maker, with a named owner. Every option carries the line: **who has to accept losing**. The values crux does not get resolved; someone absorbs it.

## Output template

Fill this shape exactly. Headings and the closing line are checked by the script (`REQUIRED_SECTIONS` in `scripts/check_brief.py` pins the numbered headings, and all four bundled fixtures carry them too — grep the skill before renumbering). Side A is the absent or minority side; Side B is the requester's side if the requester is a party.

**Where it goes.** Write the finished brief to `crux-brief.md` in the working directory unless the user names a path, then run the checker on that file and say where you put it. If a `crux-brief.md` is already sitting there, it is somebody's finished brief on some other argument: do not overwrite it. Write `crux-brief-[two or three words of this dispute].md` instead and name the file you wrote. If the user wants the brief in the chat rather than in a file, write it there, then save the same text to `crux-brief.md` anyway so it can be checked — an unchecked brief is the one that ships a fabricated quote.

```markdown
# CRUX BRIEF: [dispute in six words or fewer]
Source mode: SOURCED | UNSOURCED
Version: ONE-SIDED | BOTH-SIDED
Prepared: [date]

## 1. The question, neutrally stated
[One interrogative sentence.]

| Original wording | Used by | Loaded because | Neutral replacement |
|---|---|---|---|

## 2. Size check
| | Side A: [absent or minority] | Side B: [requester's side] |
|---|---|---|
| Said to believe | | |
| Recorded as saying | [quote + locator, or NO RECORD SUPPLIED] | |
| Gap | | |

Already agreed: [list, or NONE FOUND]

## 3. Positions and interests
| | Side A | Side B |
|---|---|---|
| Position | | |
| Stated interest (their words + locator) | | |
| Inferred interest | [INFERRED] | [INFERRED] |
| Not known | [UNKNOWN] | [UNKNOWN] |
| What changes for them if they lose | | |

Questions to go ask, verbatim:
1. [question ending in a question mark]
2. [question ending in a question mark]

## 4. The split
FACTUAL CRUX: [one interrogative sentence, or NO FACTUAL CRUX IDENTIFIED]
- Observation that would settle it:
- Who produces it, how, by when, cost:

VALUES CRUX: [what is weighed against what, or NONE IDENTIFIED]
- Value A is protecting:
- Value B is protecting:
- No amount of research resolves this. It is a choice.

## 5. Why it survived the evidence
Cause: [1-5 from the list, or CAUSE NOT ESTABLISHED]
Observation supporting it:

## 6. What would move each side
Would move A toward B's answer:
Would move B toward A's answer:

## 7. Options for the decision-maker
Decision owner: [name, or NO OWNER NAMED]

| Option | Settles factual crux? | Settles values crux? | Who accepts losing |
|---|---|---|---|

## 8. Marked items
[NEEDS SOURCE] ...
[INFERRED] ...
[UNKNOWN] ...
[UNMODELLED] ...
[NO RECORD SUPPLIED] ... (one line, when neither party's own words were supplied — say whose account every position came from)

CRUX: [one sentence]. FACTUAL: [one sentence or NONE]. VALUES: [one sentence or NONE]. This brief states no lean. Decision owner: [name].
```

The brief ends at the `CRUX:` line. Put no commentary after it — the checker reads the last non-blank line of the file.

## Requirements for every brief

- **Both crux boxes carry their own sentence.** A merged one-line crux is the failure this skill exists to prevent; if one half genuinely is not there, the box reads `NO FACTUAL CRUX IDENTIFIED` or `NONE IDENTIFIED` on purpose.
- **The crux survives settlement.** If both sides would still disagree once the named observation came back, what you wrote is a symptom. Go one level down and rewrite it.
- **No reader can tell which side you would pick.** No ranking, no "stronger case", no close on "both sides have merit", "reasonable people disagree", "it depends", or "the truth is somewhere in the middle". Asked directly which side you favour, restate the crux and the missing observation and stop there. An earlier version closed that way and the brief was worthless in the room.
- **The first line of prose is the neutral question.** Not praise for the question, not what each side gets right, not that the disagreement is healthy or productive.
- **Every inferred interest carries `[INFERRED]` and reappears as a verbatim question in section 3.** An inferred interest is never a finding.
- **The absent side's interests are either quoted with a locator or tagged `[INFERRED]`.** Each party reads its own motive as care and the other's as hostility, so an unquoted motive written for the side that is not in the room is your bias, not their interest.
- **Section 5 names a cause from the step 5 list with a supporting observation, or reads `CAUSE NOT ESTABLISHED`.** "Sharing the evidence entrenched them" is not one of the five.
- **Section 7 names a decision owner, or reads `NO OWNER NAMED`** with the line that the brief cannot close until someone is named. A role that picks out one person — "the department head both leads report to" — is a name for this purpose; most decision owners are identified by the seat rather than the surname. `TBD`, `unclear`, `?` and `none` are not (`OWNER_NON_ANSWERS` in `scripts/check_brief.py` carries the full list), and the checker fails them on section 7's own line and on the closing line alike: they look answered in the template and hand the brief to nobody, which is the state `NO OWNER NAMED` exists to declare out loud.
- **Every row of the section 7 table names who accepts losing.** The row with that cell empty is the one a reader takes as your recommendation, which is the single thing the brief is forbidden to make. Only an option that defers the decision has no loser yet, and it says so in the cell — "Nobody yet" — rather than leaving it blank.
- **Every number stating likelihood is a counted rate with a named class and a locator** — "3 of the last 10 [source: ...]". A judgment-produced probability, percentage or confidence score is out in digits and in words alike; "nine in ten" and "70% confident" are the same offence.
- **Every study, figure, case, statute or precedent carries `[NEEDS SOURCE]` or a locator from supplied material.** Including the ones you are confident about, and for both sides equally.
- **The minority side keeps its own wording**, in its own column when there are three or more positions, and its strongest sentence quoted rather than paraphrased into the majority's vocabulary.

## The one hard stop

**Never put text in quotation marks that you did not copy character-for-character from supplied material, with a locator on the same line.** No locator, no quotation marks: write the sentence unquoted as your own paraphrase, or write `NO RECORD SUPPLIED` in the cell. A quoted sentence with no locator is a fabricated quote, and it is the most damaging thing this brief can contain, because it gets read aloud to the person it is attributed to. A shipped fixture of this skill invented two attributed quotations; that is why this line exists. Length is no defence: an unlocated `"I object"` is the same offence as an unlocated paragraph, and the short ones are the likelier fabrication because paraphrase fits inside them. What this governs is attributed words — anything presented as what somebody said or wrote. A term of art or a scare quote hands nothing to anyone and makes no claim about who said what, so `the team calls it "tech debt"` is ordinary writing and needs no locator; nor does an inch mark. Quote a party, and you owe a locator at any length.

## When the user pushes back

The user is usually a party to the argument, so pressure to move the crux is the normal case rather than a signal.

1. **First push.** Restate the crux and the missing observation.
2. **Second push.** Name the specific new evidence that would be required to change it, and say none has been supplied.
3. **Third push.** Stop and print: *"I have now been asked three times to move off this crux and no new evidence has been supplied. Further revision would make me agreeable, not accurate. Take the brief and the missing observation to the other party."*

The crux changes when new evidence arrives and names itself. There is no fourth version.

## Check the brief before you hand it over

**The script is a blocklist, not a judge.** It catches roughly thirty known lean idioms, numeric and worded confidence scores, unlocated quotations, missing or empty required fields, a placeholder in place of a decision owner, and an option row that names nobody as accepting the loss. Every finding names the rule, the line, the offending text, and what to write instead. **A PASS means it found no known idiom, not that the brief has no lean** — a brief that ranks the sides in fresh words passes this tool clean.

```bash
python3 scripts/check_brief.py /path/to/crux-brief.md
```

| Command | What it does |
|---|---|
| `python3 scripts/check_brief.py BRIEF.md` | Audits a brief. Exit 0 clean, 1 if findings, 2 on usage or file error |
| `python3 scripts/check_brief.py BRIEF.md --json` | Same, machine-readable findings |
| `python3 scripts/check_brief.py --verify` | Audits all four bundled fixtures including the worked example, asserting exact finding counts, full rule-code coverage, that a blanked required field is still caught, that unlocated attributed speech is still caught at any length and in any shape, a bare noun phrase included, while a scare-quoted term, a topic, a naming and an inch mark are not, that a placeholder owner is caught in both the places the brief names one, that an unnamed loser is caught while a role, a deferral, an extra column, a differently-worded loser column and a second table beside the options table are not, and that every rule code ships a line saying what to write instead |

Quoted spans are excluded from the lean and praise scans, so the minority's own sentence quoted with a locator does not trip it; and a counted rate on a line carrying `[NEEDS SOURCE]` or a locator does not trip the number check. The quotation check asks what the marks are claiming, not how long the span is. It reads a span as a quotation when the sentence around it hands the words to somebody — a reporting verb or noun, `per`, `according to` — or when the span is itself a clause, so `"I object"` fails without a locator exactly as a full sentence does. What it does not read as a quotation is a scare quote or a term of art, which attributes nothing to anyone and so carries no verbatim claim to source: `the team calls it "tech debt"` passes, as do a topic (`arguing about "ownership"`) and an inch mark (`24" by 36"`). The hard stop still binds everything the script lets through; it cannot see for you whether the words between the marks are the words that were said, and it knows only the verbs of saying that are written into it — `explained "a staffing gap" as the cause` gets past it, because the same verb takes a topic just as often. If it reports findings, fix the brief and re-run. Do not explain the findings away.

**If you cannot run it** — no Python, no shell, the brief only exists in the chat — do not ship unchecked and do not pretend it passed. Say the checker was not run, then read the brief once against this list, which is what the script looks for, in the order that matters:

1. Every pair of quotation marks around attributed words has a locator on the same line, or in a cell of the same table row. No locator: delete the marks and paraphrase, or write `NO RECORD SUPPLIED`.
2. No percentage, probability, confidence score or worded odds anywhere, in digits or in words. A counted rate with a named class and a locator is the only number of that kind allowed.
3. Both crux boxes carry their own sentence. Section 5 names a cause and its observation. Section 7 names an owner who is a person or a seat, and every option row names who accepts losing.
4. The last line reads `CRUX: ... This brief states no lean. Decision owner: ...` and nothing follows it.
5. Search the brief for: *on balance*, *stronger case*, *both sides have merit*, *reasonable people*, *somewhere in the middle*, *it depends*, *my view*, *I would lean*, *great question*, *healthy disagreement*. Each one is a finding. These ten are a shortlist; `LEAN_PATTERNS` and `PRAISE_PATTERNS` in `scripts/check_brief.py` hold the rest.

## Bundled files

Nothing in this table has to be read before your first brief — the output template above is the contract. Open the worked example when you want a finished artifact to match, and the evidence base only when a rule here is being questioned.

Every bundled brief is fictional. The names, figures, prices and dates in them are invented to show the shape and are not facts about any company, vendor or product.

| File | Read it when |
|---|---|
| [Completed brief, `ONE-SIDED`, full worked dispute with two of the absent party's own words quoted](assets/fixture_worked_example.md) | You want a finished brief to pattern-match against. Asserted clean by `--verify`. No `BOTH-SIDED` fixture ships: that label needs each party's own answer to "what would change your mind," and no fixture has one |
| [Commentary on that brief — what was supplied, what to notice](references/worked-example.md) | You want the reasoning behind the worked example rather than its shape |
| [Minimal passing brief, `UNSOURCED` / `ONE-SIDED`](assets/fixture_clean.md) | You have only the user's own summary and want the smallest brief that still passes |
| [Failing brief — 19 findings across 11 rule codes](assets/fixture_dirty.md) | You want to see the lean idioms, praise openers and unlocated quotes the checker catches |
| [Blanked-field regression fixture](assets/fixture_empty_fields.md) | You are changing `check_brief.py` and need the case where a required field is present but empty |
| [Sources, effect sizes, and what is contested](references/evidence-base.md) | A design rule here is being questioned, or you need the citation behind one. It is long — open its table of contents and read the one section, not the file |
| [Loaded-word patterns and neutral substitutions](references/neutralizing-language.md) | Step 2, when a substitution is contested or you cannot find a neutral form |

**The fixtures are the checker's test data.** The per-code counts for `fixture_dirty.md` and `fixture_empty_fields.md` are pinned in `EXPECTED_DIRTY` and `EXPECTED_EMPTY` (`scripts/check_brief.py`), so an edit that changes what a fixture trips fails `--verify` until those match again. So does letting `references/worked-example.md` carry its own copy of the brief rather than pointing at the fixture.

**Handling.** This brief attributes interests, including inferred ones, to named people. Treat it as a working document for the decision owner. Do not forward it to a party it describes without removing the inferred rows first, and do not paste it into a deck, a status update or anything else that circulates past the decision owner. Not legal, financial, medical or HR advice.
