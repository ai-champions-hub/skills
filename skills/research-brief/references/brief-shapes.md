# Four brief shapes

Pick the shape that matches the question, not the subject. The same subject
takes a different shape depending on the decision. "Survey tools" is a market
question when you are deciding whether the category deserves a budget line, an
entity question when you are checking out one vendor, and an options question
when you are choosing between two.

The shape name goes in the intake as `"shape"`. `build_brief.py` injects the
shape-specific lines below into the OUTPUT CONTRACT of the rendered brief. The
extra questions here are for the interview: ask them, then put the answers in
the intake fields each section names. Every section ends with **Where the
answers go**; an answer with no field named there did not need one.

Read only the section for the shape you picked. Each is self-contained.

| Shape | Use when | Section |
|---|---|---|
| market | The decision needs the size, direction, structure or economics of a market, category or population, and no single named entity is the subject | [market](#market) |
| entity | The subject is one named company, fund, manager, person, counterparty or vendor | [entity](#entity) |
| technical | The answer turns on the text of a rule, regulation, standard, contract form, specification or published methodology | [technical](#technical) |
| options | You are choosing between named alternatives, including the option of doing nothing | [options](#options) |

Every section carries the same four parts: **Use when**, **Interview
additions** (questions to ask), **Where the answers go** (the intake field each
answer belongs in), and **Injected into the output contract** (lines
`build_brief.py` adds to the rendered brief).

---

## market
**Use when:** the decision needs the size, direction, structure, or economics of
a market, a category, or a population, and no single named entity is the
subject.

**Interview additions**
- What is the unit being counted? Firms, dollars, users, transactions, seats?
  Most surprising market figures are ordinary numbers over an unusual
  denominator.
- What would a market of the wrong size mean for the decision? If the answer is
  nothing, this is the wrong shape.
- Which participants have an interest in the number being large? Their figures
  are still usable, with the interest named in the same line.

**Where the answers go.** The unit being counted goes in
`constraints.units`. Participants with an interest go in `sources_distrusted`,
with the interest itself as the `reason`, which is what keeps their figures
usable. Named surveys or datasets the run must open go in `must_check`.

**Injected into the output contract**
- Name the denominator behind every market-size or adoption figure. Write the
  fraction out.
- Separate vendor-published and trade-association figures from independent
  ones, in the same line as the figure.
- Where two credible sources disagree on the size of the same thing, show both
  and say what each one counted.

**Worked framing.** Every category has a fashionable adoption number - percent
of marketers using AI, percent of labs running automation, percent of teams on
the new tool - and they all fracture the same way. One unusually well
documented case: family-office AI adoption figures of
86 percent, 34 percent, 22 percent and 12 percent were all in circulation in
2026, from four named sources, all defensible. Nothing was wrong with any of
them. The definitions differed - and so did the fielding windows, which ran from
2023 to 2026 behind publication dates that all looked current. A market brief
that does not ask for the denominator and the fielding window gets whichever
number the research mode met first.
(Ocorian 2026, Simple, Citi May 2026, Deloitte - by publication; fielding dates
and full attribution as compiled 6 Aug 2026. Re-verify before citing; adoption
figures move annually.)
A *separate* 86 percent circulates from Deloitte's family **business** survey,
which is a different population from a family office. The full attribution table
is in `references/source-quality.md`; do not quote either 86 without it.

---

## entity
**Use when:** the subject is one named company, fund, manager, person,
counterparty, or vendor.

**Interview additions**
- What would make you walk away? Get it before anything else.
- Which registers, filings, dockets and regulators would carry a record if
  there were one? Name them. A research mode that is told which registers to
  check reports the empty ones, which is itself a finding.
- Who has an incentive to speak well of this entity, and who has one to speak
  badly?
- Are there people, prior firms, or predecessor entities that share the risk
  but not the name?

**Where the answers go.** The walk-away answer goes in `disconfirming`. The
named registers, filings, dockets and regulators go in `must_check`, which
prints them in the brief and tells the run to report the empty ones by name.
Predecessor entities and prior firms go in `already_known` if the user
supplied them, or in the question itself if they are part of what is being
asked.

**Injected into the output contract**
- Separate what the entity says about itself from what independent parties say
  about it, with locators for both.
- List every filing, registration, register or docket you checked by name,
  including the ones that returned nothing.
- State plainly which claims could only be sourced to the entity's own
  materials.

**Cautions.** Absence of a public record is not evidence of anything; it is an
absence of a public record, and the brief should say so in those words. Do not
put confidential deal material, unredacted documents, or the names of living
individuals into a consumer research tool. Pseudonymise: "Manager A", "the
target". The interview asks the question; the brief carries the pseudonym.

---

## technical
**Use when:** the answer turns on the text of a rule, a regulation, a standard,
a contract form, a specification, or a published methodology.

**Interview additions**
- Do you need what the rule says, or what people do in practice? They are
  different research runs and mixing them produces a report that is wrong in
  both directions.
- Which jurisdiction, which entity type, and as of what date?
- Is there a version, an amendment, or a compliance date in flight?

**Where the answers go.** Jurisdiction goes in `constraints.geography`, entity
type in `constraints.entity_types`, and the as-of date in
`constraints.date_range`. The rule, standard or specification itself - by name
and section - goes in `must_check`. Whether they need the text or the practice
belongs in the question, not in a constraint.

**Injected into the output contract**
- Quote the operative text of any rule, standard or specification verbatim with
  its section number, rather than paraphrasing it.
- Give the effective date and the version, and say whether an amendment is in
  flight.
- Distinguish the text of the rule from commentary about the rule, including
  law-firm and vendor commentary.

**Cautions.** Law-firm client alerts are secondary sources with a marketing
function. They are usually accurate and they are not the rule. Every date in a
regulatory answer needs to be checked against the primary text: compliance
dates get extended, and a brief that does not demand the effective date gets an
answer that was true last year. Nothing produced from this shape is legal
advice; counsel reviews it.

---

## options
**Use when:** you are choosing between named alternatives, including the option
of doing nothing.

**Interview additions**
- Name every option, including "do nothing" and "wait one quarter". If the
  status quo is not on the list, the research will produce a case for change.
- What are the fields you would compare them on? Fix the fields before the
  research runs, or each option gets described in the terms its own materials
  use.
- Which option do you currently expect to win, and what would flip it? Ask what
  would flip it first, then ask which one they expect to win.

**Where the answers go.** The option names go in `options`, one per entry, and
the comparison fields in `comparison_fields`. Both are required when the shape
is `options` - the gate returns `E-NO-OPTIONS` or `E-NO-COMPARISON-FIELDS`
otherwise. `build_brief.py` prints the options under DECISION, writes both
lists into the output contract, and adds one acceptance criterion for the
comparison. What would flip the ranking goes in `disconfirming`; the expected
winner goes in `current_lean`.

**Injected into the output contract**
- Use one comparison table with identical fields for every named option. A
  field that is unavailable for one option is [NOT FOUND], not blank.
- State the single fact that would flip the ranking, for each pair.
- Report what is knowable about each option's failure cases, not only its
  published strengths.
- State, per option, how much independent material you found - how many
  sources, and how many of them were independent of that option's vendor - so
  that a thin row reads as thin rather than as unfavourable.

**Cautions.** Uneven evidence is the standing failure of this shape. The option
with the best-resourced marketing department gets the fullest row, and a fuller
row reads as a better option. The fourth injected line is what makes a thin row
visible as thin; it travels with the brief, and `--verify` fails if this list
and the renderer drift apart.
