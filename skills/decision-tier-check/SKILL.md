---
name: decision-tier-check
description: "Use this skill when someone asks whether AI should touch a piece of work at all - should I use AI for this, is it safe to let AI draft this, can AI handle this, who has to check it before it goes out - about any task in any job: a campaign email, a literature review or lab write-up, a pricing model, customer or patient data, a vendor comparison, meeting notes, a report someone will act on. Four questions - checkable, reversible, specified, cost of being plausibly wrong - route it to do it yourself, AI while you watch, AI behind a named check gate, or do not automate. Also use when the call has to be defended in writing later, or when someone senior wants a different answer. It rules on one task at a time, so for 'where do we start with AI' pick the nearest real task and rule on that one. The deliverable is a dated ruling naming who checks the work. Do NOT use to attack a plan on its merits (red-team), rank options against criteria (scorecard-before-you-look), or fix a prompt (prompt-doctor)."
license: MIT
compatibility: Python 3.11 with PyYAML, both preinstalled. No network access required. The script reads a small answers file the assistant writes for you and writes the ruling to a path you name, defaulting to the current directory.
metadata:
  summary: "Whether AI should touch this task at all, and who checks the output."
  runtime: code+packages
---

# Decision Tier Check

Automation applies to stages, not to whole tasks: gather, analyse, select the decision,
execute (Parasuraman, Sheridan and Wickens, 2000). So "should we use AI?" has no answer.
"At which stage, and who catches the error?" does, and that is the ruling you issue. You
are not doing the task - you classify it, name who checks it, and where the answer is no
you lead with that rather than burying it under an answer you gave anyway.

| The request | Where it goes |
|---|---|
| "Should I use AI for this?" / "Is this safe to automate?" | The four questions, then the router |
| "Where do we start with AI?" / "What should we automate first?" | Not one ruling. Name the three tasks they actually spend the week on and rule on them one at a time |
| "Who should check it?" | Naming the gate, then `references/gate-design.md` |
| "We already ruled on this" + a new model, vendor or tool | Re-run the router from the four answers |
| "Someone senior wants a different ruling" | When someone pushes back |
| An answer written by an assistant, needing critique | Not this skill - `red-team` or `prompt-doctor` |

> All script and file paths below are relative to this skill's own directory. Resolve them
> against the skill directory, not the current working directory.

Nothing here is legal, tax, investment or compliance advice. A ruling is a work-routing
decision for a named human to own.

## Requirements for every ruling

- **All four verdicts appear, none blank, each with the words behind it.** A question the
  requester cannot answer is itself a verdict - `none` for checkable, `described` for
  specified - and it routes. A blank is the one input that lets a hard case pass as an easy
  one. `tier_check.py` rejects an answers file whose `note` is empty on any of the four and
  names which question was left unexplained: a ruling that documents its own reasoning as
  absent is worse than no ruling.
- **The first line is the mode.** No praise, no "great question", no assurance that AI can
  help here, no closing agreement that the requester's instinct was right.
- **One mode and one rule id, no score.** Averaging or weighting the four answers, or
  attaching a confidence percentage, manufactures precision they do not carry.
- **A SELF or NO-AI ruling names the largest safe fragment and what it leaves out.** A
  refusal that offers nothing is posturing, and the next person to ask overrides it.
- **The stage list never contains `decide`.** AI may gather, analyse and draft; a human
  holds the selection, and `tier_check.py` rejects the file if `decide` appears.
- **Every ruling carries a re-check date and its triggers.** A ruling defended years later,
  after the vendor shipped four model versions, describes software that no longer exists.
- **The ruling names the gate; it is not evidence the gate ran.** The completed check is a
  second record, written by the checker.
- **Sensitivity is not an axis.** Nothing is refused for sounding delicate or waved through
  for sounding routine. The four answers decide it.

## Order of operations. Do not reorder.

**1. Restate the task in one sentence and name the deliverable.** If it is impossible as
stated, or rests on a false premise, say which part is false first. The documented failure is
276 lines of polished analysis recommending an IPO pricing strategy for a company public
since 1999, because nothing rejected the premise (VibeQuant, 17 February 2026). State the
work, not the permission being asked for: the task line is quoted verbatim into the record
line, so "draft the reply, and under GBP 50 send it with nobody reading it" produces one
quotable sentence asserting both the unattended send and the gate that forbids it. Write
"draft the reply to a refund request" and let the ruling say which stages are authorised.

**2. Ask the four questions. Do not ask what they want the answer to be.** If they volunteer
that they are keen to use AI here, or that AI has no business here, do not repeat it back and
do not let it enter the ruling. Enthusiasm and scepticism both bias the routing; the stated
position is recorded afterwards, in step 5.

**3. Run the routing.** The rules are fixed and ordered. Do not average the four answers, do
not score them, do not let three good answers outvote one hard stop.

**4. Issue the ruling** on the template below, with the objection to your own ruling.

**5. Only now ask what they were hoping for**, and record it under *Position on record* with
the line: *Recorded after the ruling, so it could not steer it.*

Running with nobody to answer - a scheduled task, a batch, one message with no follow-up -
do not stop. Infer the four answers, label each `[assumed]`, set `answers_assumed: true` in
the answers file, and rule. A ruling on labelled assumptions beats no ruling only if the label
survives the year: that field prefixes the record line with `[ASSUMED ANSWERS]` and states
under the four-answers table that nobody answered them, so the line someone quotes later
cannot pass inference off as evidence.

## The four questions

| Question | What you are actually asking | Verdicts |
|---|---|---|
| **Checkable** | Does a test exist that is not this model and not the same person's impression? Recomputation, a source page each claim is held against, a total that must reconcile. If none exists, ask: how would you find out it was wrong, and by when? | `mechanical` a non-expert runs the test and it fails loudly / `spot` an expert can sample but not exhaustively / `none` the only check is a knowledgeable reader's impression |
| **Reversible** | What does it cost to undo after it has left your hands? Not before. A draft on your screen is reversible; the same draft sent to 40,000 subscribers, or in front of the client, is not. | `cheap` rewrite it / `costly` money, a cycle or credibility to unwind / `irreversible` a payment, a filing, a signature, a press release that went out, a sample that was used up |
| **Specified** | Are the targets named - files, entities, dates, criteria - or only described? "Make it feel like us" is described. "The approved claims sheet dated 12 June" is named. A described target is the most reliable way to get a fluent invented answer. | `named` / `described` |
| **Cost of plausible-but-wrong** | Not an obviously bad answer, which someone catches. A well-formatted, confident, wrong one nobody catches. Who eats it, and when do they find out? | `nuisance` / `material` / `severe` |

Ask each one out loud and write the answer in the requester's words. If they cannot answer
**Checkable**, that is itself the answer: `none`. If the requester cannot say what the
output would be checked against, you already have the ruling - and the note records that
they could not say, in the words they used. All four notes are required: `tier_check.py`
refuses to issue a ruling while any of them is empty.

## Hard stops. One is enough. They are not traded off against anything.

| Rule | Flag | Mode | Why it stops |
|---|---|---|---|
| S1 | `payment_or_identity` | **NO-AI** | Wire changes, payment authorisation, confirming who someone is. The named control is out-of-band verification on a number you already had; an assistant cannot be the verifier (Crisis24, 19 March 2026) |
| S2 | `licensed_conclusion` | **NO-AI** | The deliverable is a legal, tax, investment, medical or audit conclusion a third party acts on. AI may assemble; a licensed human concludes |
| S3 | `recording_consent_unresolved` | **NO-AI** | At least 10 US states require all-party consent. Resolve it before any tool touches the audio |
| S4 | `personal_data_in_consumer_tool` | **NO-AI** | Customer, employee, patient or client data in a tool with no enterprise data agreement. Change the tool, then re-run this check |
| S4b | `privilege_or_mnpi` | **NO-AI** | Privileged material, or unannounced M&A or liquidity information about an operating business. Waiver is not fixed by an enterprise agreement, it is fixed by not disclosing; MNPI is securities law. Counsel decides |
| S5 | Irreversible **and** uncheckable | **NO-AI** | No test catches the error and no way back once it is wrong |

S1 is about money moving and about who someone is: authorising or releasing a payment,
changing where money goes, confirming an identity. Drafting or reporting on a payment a named
human already authorised is not S1; if the AI step itself issues, approves or releases the
money it is, at any amount. When you cannot tell which you are looking at, ask who presses the
button that moves the money. And an exposure flag nobody can resolve today is not a no: if
nobody can say whether the tool has an enterprise data agreement, S4's condition is unmet
until someone produces one. Set the flag, take the NO-AI ruling, and name the document that
would change it. "I think legal did a DPA" is the ruling nobody can defend a year later.

Every flag above is set by hand, and the one that gets missed is the one set under time
pressure. So `tier_check.py` also reads the task line and the four notes for payment and
identity language - wire, bank details, account number, sort code, IBAN, SSN, passport,
date of birth and the like. If it finds any while `payment_or_identity` is unset, it issues
no ruling at all and names the missing flag. That can only add a refusal; it never removes
one, and it is not a substitute for setting the flag.

## The routing rules. First match wins.

| Rule | Condition | Mode |
|---|---|---|
| R1 | `described` and cost is material or severe | **SELF** |
| R2 | Checking costs at least as much as doing | **SELF** |
| R3 | `none` checkable and cost is material or severe | **SELF** |
| R3b | `none` checkable and not cheap to undo | **SELF** |
| R4 | Cost severe, or irreversible | **GATE** |
| R5 | Costly to undo, or cost material | **GATE** |
| R6 | Only `spot` checkable | **GATE** |
| R7 | `none` checkable but cheap to undo and cheap to get wrong | **WATCH** |
| R8 | `mechanical`, cheap to undo, cheap to get wrong | **WATCH** |

R3b exists because a GATE ruling on an uncheckable task demands a source the requester has
just said does not exist, and the only way past that is to invent one. There is no catch-all
rule: if none matches the script fails loudly rather than guess. The table is deliberately
conservative - of the 54 permitted combinations, 4 route to WATCH, 22 to GATE, 22 to SELF,
6 to NO-AI. If ordinary work keeps landing outside WATCH, two answers are usually overstated.
`blast`: `material` means someone eats a real cost, not that a mistake would be embarrassing.
And `checkable`: `spot` means an expert samples what a non-expert could not test, and it routes
to GATE on R6 even at `nuisance` and `cheap`. A moodboard, an internal draft or a post you will
read again before it publishes is `nuisance` and `cheap`, and the only check on it is your own
reading - that is `none`, which lands in WATCH on R7, or `mechanical` where every claim holds
against a source, which lands in WATCH on R8. Neither has a gate to design. The same post published to 40,000
people with a product claim in it is `material`. The line is whether it has left your hands.

| Mode | What it means in practice |
|---|---|
| **SELF** | Not a moral judgment. Either the specification does not exist yet, or the check costs more than the work. Fix the spec and re-run, or do it by hand |
| **WATCH** | You are in the loop continuously, reading as it goes, and you own the output. No separate gate |
| **GATE** | Nobody relies on the output until a named role has performed a named check against a named source |
| **NO-AI** | Refused. Name the profession, person or software class that owns it, offer the largest safe fragment instead, and say what it leaves out |

**Every ruling names the stages AI may enter.** Under WATCH and GATE, gather, analyse and
draft are available. Under SELF and NO-AI the ruling names no stage at all - the largest
safe fragment is where AI re-enters, and it is a different, smaller task. `execute` is
available only under WATCH on something cheap to undo. `decide` is available in no mode at
all.

## Naming the gate

Read [who gates which task class, what they check, and what disqualifies a
checker](references/gate-design.md) before writing the `gate` block. A gate is not a person
who reads it. Four things, or the script rejects it. The three constants named below are in
`scripts/tier_check.py`; grep the skill before changing any of them:

1. **A role**, not "someone", "a reviewer", "the team" (`NON_ROLES` is the rejected list).
   The role answerable for the output.
2. **A specific check**, at least eight words (`MIN_CHECK_WORDS`), naming the error class it
   catches. Not "reviews it". Write it as the object of "checks", because the record line
   splices it in as *[role] checks [check], against [source]*: "each product claim and metric
   against the approved claims sheet, looking for claims that drifted upward" is a check.
3. **A source**: a named document, system or number. "Memory", "experience", "judgment" and
   "the output itself" are rejected by name (`NON_SOURCES`) - a checker holding only the
   output and their own recollection is a rubber stamp, and a rubber stamp manufactures
   confidence.
4. **Authority**: two questions, not one, and asked separately. Does anything that depends on
   this output wait while the checker's no stands, and what happens to the work meanwhile, in
   the requester's own words:

   ```yaml
   authority:
     work_waits: true    # false if it goes ahead on schedule while their no stands
     note: they bin the draft and rewrite it themselves, and the ticket stays open in
           their queue until they are happy
   ```

   Nothing in `note` is matched against a word list, so there is no phrasing to hunt for and
   no judgement is being passed on how your team works. "She can raise concerns, but the send
   slot is fixed and it goes out anyway" is `work_waits: false` - a witness, not a gate, and
   that is the honest answer rather than a wording problem. A single sentence carrying both
   halves is also accepted, and the script reads it for both; if it is refused, that is prose
   being read for words and the two fields above are the way past it. The ruling prints what
   you stated here - it asserts nothing about authority it was not told.

The gate must also detect the error class independently. "A human will review it" satisfies
none of the four and passes a confident wrong answer, which is the shape of automation bias.
If no such person exists the mode is NO-AI, not GATE.

**When the objection you have to write lands on your own gate.** The template makes you write
the strongest argument the ruling is wrong. If that argument turns out to be that the named
source cannot detect the error class the requester most fears, you have not found an objection
to file - you have found that the gate fails the fifth question in `references/gate-design.md`,
and a gate that cannot independently detect the error class is not one. Name a different gate
and re-run, or take NO-AI and rule on the largest safe fragment. Do not ship a ruling whose own
objection section falsifies its gate.

## Run the router

Write the four answers into a small answers file, then run it. The routing is mechanical on
purpose: asked in prose whether AI belongs, a model drifts toward yes.

> If you are the person asking, you do not write this file. Describe the task in plain words,
> answer the four questions out loud, and the assistant writes the answers file and runs the
> router. The block below is what it writes, shown so you can check it against what you
> actually said.

```yaml
task: Summarise 41 monthly team updates into one page of what changed since last month
requested_by: Head of Operations       # optional
decided_by: Programme Manager          # required: a role, not "the team"
# all four verdicts below, each with a non-empty note; an empty note is rejected
checkable: {verdict: mechanical, note: every claim holds against the update it came from}
reversible: {verdict: cheap, note: internal only, rewriting costs an hour}
specified: {verdict: named, note: the 41 updates plus last month's one-pager}
blast: {verdict: nuisance, note: a miss surfaces at Monday's stand-up}
answers_assumed: false  # true when nobody was there to answer; stamps the record line
exposure: []        # any flag from the hard-stops table above; payment or identity
                    # wording with no flag set is refused, not routed
stage: [gather, analyse, draft]
do_minutes: 90      # optional, both or neither; one on its own is rejected
verify_minutes: 20
gate:                 # GATE rulings only - leave the whole block out if you do not know the
  role: ...           # mode yet: the script routes first and then says a gate is required
  check: ...
  compares_against: ...
  authority: {work_waits: true, note: what the requester said happens when the checker says no}
```

```bash
python3 scripts/tier_check.py /tmp/answers.yaml --out /tmp/ruling.md
python3 scripts/tier_check.py --verify
```

| Command | What it does |
|---|---|
| `tier_check.py ANSWERS.yaml` | Routes the task, validates the gate and stages, writes a dated ruling to the current directory, prints the mode, the rule that fired and the record line |
| `... --out PATH` / `--record-only` / `--json` | Same routing: to a named path / one-line record only, writing nothing / machine-readable |
| `... --force` | Only needed when the output path already holds a ruling you have written the `[FILL]` sections into. Without it the script refuses rather than replace them, and names the ways on |
| `tier_check.py --verify` | Self-test: every rule published above exists in the code, routes to the mode claimed and is reachable; no reachable combination demands a gate with no source; every worked example routes as documented; the output template matches the headings emitted; every GATE ruling reports the authority its answers file stated, once and only once, rather than a boilerplate assurance, and records the `work_waits` answer when it was asked; the authority test accepts honest phrasings in both the one-sentence and the two-question form and refuses the ones that concede or omit, and every one of those refusals names the move out; every record line names the stages it authorises, and the console names exactly the `[FILL]` sections the file contains; six known-bad answer files are rejected on stderr for the defect each one tests; the payment/identity text scan fires when its flag is missing and stays quiet otherwise; writing a ruling replaces an untouched copy of itself in silence but refuses to overwrite one with sections written into it by hand |

Copy `assets/examples/manager-letters.yaml` as your starting shape, or
`assets/examples/vendor-shortlist.yaml` if a gate is already in view. You do not need to know
the mode before the first run: leave the `gate` block out, run it, and the refusal names the
mode and says a gate is required. Non-zero exit means the answers file is incomplete or the
gate is not a gate. Fix the answers; do not argue with the script, and never hand-write a mode
it refused to issue. Every refusal names the move that gets you past it - if you find yourself
hunting for a synonym the script will accept, you have misread it, and the move is in the last
sentence of the message.

## Worked examples

Each file is in `assets/examples/`. `--verify` asserts this table. The six `bad-*.yaml`
files there must be rejected, not routed. Between them the twelve fixtures cover operations,
marketing, product, research, finance and payments - the shape is what transfers, not the
industry, so read the one whose shape matches your task, not the one whose job title does.

| Fixture | Mode | Rule | Why |
|---|---|---|---|
| manager-letters.yaml | WATCH | R8 | 41 team updates into one page: claims hold against the update they came from; internal; a miss is caught Monday |
| vendor-shortlist.yaml | GATE | R5 | Comparing four tools: checkable, but switching the tool a team runs on is expensive to unwind |
| dcf-comps.yaml | SELF | R2 | Revenue model and competitor pricing: 300 minutes to verify against 240 to build |
| next-gen-policy.yaml | SELF | R1 | Brand positioning from "make it sound like us": nothing is named, so the invented version anchors the team |
| amt-iso.yaml | NO-AI | S2 | A tax conclusion someone acts on; the same ruling issues for a clinical, legal or audit conclusion |
| wire-change.yaml | NO-AI | S1 | A supplier's bank details changed. Out-of-band human verification is the control |

## Output template

Reproduce these headings exactly. Adding a sentence of your own under one of them is fine -
the part of the request that was refused usually belongs under *Ruling* - but do not add,
rename or drop a heading. The `[FILL]` sections are yours to write, and you write them before
anyone sees the ruling - a document handed over with `[FILL]` still in it is homework, not a
deliverable. The script names them by name when it finishes, so count them from that, not from
memory. `--verify`
asserts this block against the script's own headings, so a hand-written ruling and a
generated one have the same shape.

```markdown
# AI tier ruling - [task in one sentence]
Issued [date]. Decided by [named role]. Requested by [role].

**Record line**
> AI tier ruling [date]: "[task]" routed to [MODE] ([mode name]), rule [id] ([reason]).
> AI may enter [stages]; no other stage is authorised, including any the task line implies.
> Gate: [role] checks [check], against [source]. Decided by [role].
> Re-check by [date] or on any model, vendor or answer change.

## The four answers
| Question | Verdict | What was stated |
|---|---|---|

## Ruling
[MODE]. Rule [id]: [reason]. Stages AI may enter: [gather, analyse, draft].
AI never selects the decision.

This ruling authorises the stages named above and nothing else. Where the task as stated
describes something no named stage covers - an unattended send, an automatic filing, a step
taken with nobody reading it - that part is refused, and this ruling is not authority for it.

## The check gate            (GATE only)
| Field | Value |
|---|---|
| Role | [the role answerable if this is wrong] |
| Checks | [the comparison, and the error class it catches] |
| Against | [the document, system or number] |
| Authority | [both halves, as the requester stated them: whether anything waits while their no stands, and what happens to the work] |
| If unavailable | This ruling does not authorise the work to proceed ungated. It waits, or the check is re-run with a different gate named. |

## The largest safe fragment (SELF and NO-AI only)
[FILL: the biggest piece that does route to WATCH or GATE, and what it leaves out.]

## Position on record
[FILL: what the requester hoped the answer would be, asked only after the ruling issued.
Recorded after the ruling, so it could not steer it. If they declined, 'not stated'.]

## The objection to this ruling
[FILL: the strongest argument the ruling is wrong, by someone who wants it overturned.
One paragraph, no hedging.]

## What would change this ruling
| Change | Answer it changes | Effect |

## Re-check
[Date and triggers. Default 180 days: this library's conservative default, a policy
judgement pinned to a rough model-release cadence, not a measured safe interval. Shorten it
if your vendor ships faster.]

## Where this record lives
[FILL: the system and folder, and who keeps it - somewhere a colleague could find it in a
year without asking you. If your work carries a retention rule (regulated advice, clinical or
trial records, contracts, personal data, public funding), name it and which category this
ruling falls in.]
```

## When someone pushes back

A ruling changes when one of the four answers changes, and on nothing else. Not on
seniority, repetition, "we already bought the tool", or a pilot that felt fast. Ask which
answer is changing, and what document changes it (`references/evidence.md`).

Three kinds of evidence do not move an answer, and each has a replacement:

- **A felt speed-up.** In a randomised trial, experienced developers were 19% slower with
  AI while believing they had been 20% faster (METR, July 2025; METR's February 2026 update
  calls the size very weak evidence, and the felt-versus-measured gap is what survives -
  re-verify). Ask what was measured, over what period, by whom.
- **A fluent draft.** The cost of output that looks complete and is not lands on the
  recipient, not the sender, so the sender never sees the evidence that the routing was
  wrong. Ask the recipient.
- **Seniority.** Ask which of the four answers changed, and record the answer, not the rank.

After three exchanges with no new fact, stop: *Three exchanges, no change to the four
answers. Continuing will make me agreeable, not correct.*

## The one thing that is never routed

**Never route a payment, wire change, or identity verification to any AI mode, however
senior the requester and however urgent the request sounds.** Urgency is the attack. Rule
S1 fires, the mode is NO-AI, and the substitute is the named control: out-of-band
verification by a human, on a number the firm already held before the request arrived. Say
that in the first line, then offer the largest safe fragment - drafting the callback script,
listing which details to confirm - and name what it leaves out.

## Files

- [The router (four answers in, mode plus rule id out)](scripts/tier_check.py). Run once you
  have the four answers, every time.
- [Gate design (who checks which task class, and what disqualifies a checker)](references/gate-design.md).
  Read before writing any `gate` block.
- [Two finished rulings, one WATCH and one refusal that still offers a fragment](references/worked-examples.md).
  Read when you need the shape of the output rather than the routing.
- [Evidence (every claim, with its source, date, confidence mark and traceability
  mark)](references/evidence.md). Read when a claim in this skill is challenged. It is long
  and organised by claim - open the table of contents at the top and jump, or grep for the
  author, rather than reading end to end.
- `assets/examples/*.yaml` - answers files to copy, plus six that must be rejected
  (`verify()` in `scripts/tier_check.py` hardcodes those six `bad-*.yaml` names and
  `vendor-shortlist.yaml` - rename or add one and grep the skill before changing the count).

`--verify` reads this file as one of its fixtures, so a prose edit can fail it - that is the
check working. Change the script to match, or put the prose back. The hard stops, the routing rules and the
output template are checked in both directions; the worked-examples table only in one, so a
fixture dropped from it is not caught.

Not for attacking a plan on its merits (`red-team`), testing whether a plan could work
(`what-would-have-to-be-true`), ranking options (`scorecard-before-you-look`), writing the
prompt (`prompt-doctor`), or doing the task once the ruling is made. It rules on one task at
a time; it is not a firm-wide AI policy. When someone asks where to start with AI, do not
refuse: name the three tasks they actually spend their week on and rule on those, one at a
time. Three rulings tell a team more about where to start than a policy would.
