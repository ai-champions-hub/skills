# Mirror pairs: what counts, and what the checker reads

Read this when a B1 pair is harder than an antonym - when the checker returned
`PAIR_NOT_MIRROR` on a pair you believe is honest, when a row's direction is carried by a
comparative or by a phrase rather than a verb, or when two pairs in the same block measure
the same number. Most packs never need it: write plain antonym pairs (`increased` against
`declined`, `on budget` against `cost overrun`, `made permanent` against `abandoned`) and
they pass first time.

## The shape

A mirror is **one claim asked both ways: same subject, same measure, opposite direction.**
Everything below is a consequence of that sentence.

The test is not whether the words look opposite. It is whether **one case could satisfy both
rows.** Where a case answers yes to one row, it has to answer no to the other.

- `"four-day week" pilot "made permanent"` against `"four-day week" pilot "returned to five days"` is a mirror. No single pilot did both.
- `benefits of a four-day week for recruitment` against `drawbacks of a four-day week for payroll` is not. One article can report a recruitment gain and a payroll cost, and both rows come back full without contradicting each other.

A survey that reports *both* outcomes - "38% made it permanent, 12% went back" - is the pair
working, not the pair failing. That is the document a mirror is built to find. What a mirror
rules out is the single *case* that satisfies both rows at once.

## What the checker reads as direction

It locates the words carrying the direction, requires them to point opposite ways, and
requires what is left underneath to be the same question on both sides.

- **Verbs, participles and the nouns whose partner is the other row's word.** `increased` against `dropped`, `growth` against `decline`, `benefits` against `drawbacks`, `validated` against `retracted`.
- **Direction written as a phrase.** `on budget` against `cost overrun`, `made permanent` against `rolled back`, `no loss` against `never recovered`. Phrases are read before single words, so `cost overrun` is one direction marker and not the subject term `cost`.
- **Negation.** `no`, `not`, `never` or `without` within two words in front of a direction word flips it, which is why `"no loss"` claims the thing held.
- **A row using both senses at once is not read at all.** A checker that guesses at a mixed row invents findings, so it declines to read one and moves on to the subject test.

## Three things it deliberately does not read as a claim

**A phrase both rows quote identically.** Some measures are named with a direction word
inside them - `"failure rate"`, `"revenue growth"`, `"energy savings"`, `"recovery time"`.
Read row by row, the noun looks like a claim. A phrase both rows quote the same way cannot
be what tells the two rows apart, so its words are read as subject on both sides:
`"failure rate" fell` against `"failure rate" climbed` is one measure asked both ways. The
phrase has to be quoted and at least two words long - a bare shared verb still counts as
both rows claiming one thing.

**A comparative with no fixed polarity.** `shorter`, `higher`, `fewer`, `wider`. These are
direction rather than subject, but the checker will not guess which way is good: a shorter
recovery time is a win and a shorter warranty is a loss. So `"lead time" shorter` against
`"lead time" longer` passes as a mirror without either row being read as a claim. The same
goes for antonym adjectives whose good side depends on the measure - `strong`/`weak`,
`overstated`/`understated`.

**A degree word that scales one claim rather than inverting it.** `severe`, `limited`,
`widespread`, `catastrophic`. `"traffic loss" severe` beside `"traffic loss" catastrophic`
is one claim said twice, and reading the adjective as direction would let it pass.

## What a result must actually contain

The subject comparison counts what every result of the row must carry, so two operators
change what the row is asking about:

- **Uppercase `OR` binds the term on each side of it.** An alternative on its own is optional, and only what every alternative names survives: `"32-hour week" OR "four-day week"` still requires a week. So one row may list its failure phrasings under `OR` without that becoming a measure its partner never asks about.
- **A leading `-` excludes a term outright**, so the row is not asking about it at all. `checkout conversion -"organic traffic"` does not name organic traffic as its measure; it rules it out.

## Two pairs may measure the same thing

Nothing in the test looks at the rest of the block. When a decision turns on one number, an
honest pack measures it from more than one angle, and each pair is still judged a mirror or
not on its own. What separates one pair from the next is the population, the window or the
outcome - a reason to write them, not something the checker demands.
`assets/example_pack_shared_measure.md` is a passing pack whose B1 measures organic traffic
in two separate pairs.

## When the checker says PAIR_NOT_MIRROR

Each wording points at a different repair.

| What it says | What to do |
|---|---|
| their Dir letters are 'A' and 'A' | One row of a mirror is A and one is B. Change the letter, or change the query so it really does ask the other direction. |
| both queries are affirmative-framed | Both rows lead the same way. Invert one: `benefits of` becomes `drawbacks of`, `why X works` becomes `why X fails`. |
| its mirror row is not framed the other way | A leading query is not balanced by a neutral one - the corpus decides which way a neutral query lands. Frame the partner the opposite way. |
| both queries claim the thing worked / did not work | The direction words point the same way in quiet wording (`increased` beside `rose`). Invert the claim on one side rather than restating it. |
| do not ask about the same thing | Fewer than two subject terms survive on both sides. Name the same subject and the same measure on both rows. |
| each asks about something its partner never asks about | Each row introduced its own measure. Put one measure on both rows. If the leftover words are the *direction* rather than the measure - `climbed` against `slipped` - the checker may not read them as opposites; say it in words it does. |

## What the checker cannot see

A clean run proves the pack is balanced and its venues are nameable. It does not prove the
queries are good ones. Three failures survive it, and they are yours to catch by eye:

1. **A row carrying no direction word at all.** `rebrand ROI 2025 agency case studies` is one-sided - agencies publish the wins - and reads as neutral. The checker will not fault a neutral partner it cannot detect.
2. **Two rows that share a subject, point opposite ways, and can still both be answered by one finding.** Apply the same-result test yourself.
3. **A pair that is a mirror of the wrong question.** Both rows can be well-formed and still miss the measure the decision actually turns on.
