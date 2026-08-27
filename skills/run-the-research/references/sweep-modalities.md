# The five modalities

Each one searches a *different way*, not the same way with different words. Run all five.
Where they overlap you get corroboration; where only one of them finds something, that is
usually the finding worth having.

The rule that makes this work: **each modality is blind to the others' findings while it
runs.** If the Opponent pass sees what the Claim pass found, it stops being an independent
search and becomes a reaction to one. Claim's terms-of-art list is the one thing that crosses
between passes, and it crosses without its findings. Where the host gives you parallel
agents, run the four that follow Claim concurrently with no shared context. Where it does
not, run them in sequence and write each one's results down before starting the next.

---

## 1. Claim

What the field asserts, in the field's own vocabulary.

This is the pass everyone runs, and on its own it is the least informative, because it
returns the consensus and the consensus is what the user already half-knows. Run it first
anyway — it gives you the vocabulary the other four passes need. The vocabulary is all it
gives them: the other four stay blind to what Claim actually found.

**Query patterns**
```
<topic> review
<topic> meta-analysis
<topic> systematic review
<topic> "state of the art"
<topic> mechanism OR "how it works"
```

**What to extract:** the field's terms of art. You will need them, and their opposites, for
the Opponent pass. Write the vocabulary down before moving on, and hand the other four passes
that list and nothing else.

---

## 2. Opponent

The same question in the vocabulary of people who disagree.

Every affirmative query gets a mirror. Not "is X good" and "is X bad" — that returns the same
SEO content twice. The mirror uses *the vocabulary the critics actually use*, which is
usually not the negation of the proponent's term.

| Proponents say | Critics say |
|---|---|
| engagement | addiction, dark patterns |
| efficiency, streamlining | layoffs, deskilling |
| synergies | integration failure, culture clash |
| innovative treatment | off-label, unapproved |
| flexible workforce | misclassification |
| AI-powered | automation bias, hallucination |

**Query patterns**
```
<topic> criticism OR debunked OR overhyped
<topic> "failed to replicate"
<topic> lawsuit OR complaint OR investigation
<topic> "we stopped using" OR "why we moved off"
<topic> retraction OR correction
```

**The test:** if this pass returns nothing, you probably searched the proponent vocabulary
with a negative word attached. Find someone who lost money, time or a job to this thing and
search their words.

---

## 3. Record

Primary documents. The thing itself, not commentary about the thing.

This is the pass that most distinguishes a real research run from a good summary, and it is
the one that gets skipped because it is slow.

**Where the record lives**
- Companies: registry filings, annual returns, court dockets, regulator registers, patent
  databases, procurement awards
- Science: the preprint and the published version *and the difference between them*, trial
  registrations, retraction databases, data availability statements
- Policy: the bill text, the impact assessment, the consultation responses, the register of
  interests
- Products: the changelog, the incident history, the terms of service and its diff, the
  security advisories
- Anything: archived versions of a page, which show what an organisation used to say

**The highest-value move in this modality** is comparing a document to its own earlier
version. What an organisation quietly removed from its website is a finding you will not get
any other way. If you have `document-contradiction-scan`, it does the comparison once you
have both versions; if you do not, set them side by side yourself and quote the removed
sentence in full, with both dates.

---

## 4. Time

What changed, and the base rate over a population rather than the case in front of you.

Two distinct jobs:

**What changed.** Anything you find is a snapshot. Search for the *transition*: when did this
become true, what was true before, is it still true. A claim that was accurate in 2023 and is
repeated everywhere in 2026 is the single most common source of stale research.

```
<topic> "no longer" OR discontinued OR sunset OR deprecated
<topic> before AND after <year>
<topic> timeline OR history
```

**Base rates.** The question is almost never *can this work* — someone can always produce a
case where it did. The question is *how often does this work, for a population like ours*.

```
<topic> "success rate" OR "failure rate" OR "base rate"
<topic> cohort OR longitudinal OR "over N years"
how many <X> <outcome> — denominator, not anecdote
```

If you report a rate, report its denominator in the same sentence. If the denominator is not
stated in the source, that is `[NOT FOUND]`, not an invitation to estimate one.

---

## 5. Practitioner

What people who actually do this know, which is often not what is published.

**Where it lives:** trade forums, professional subreddits, discipline-specific Discord and
Slack archives, conference talk Q&A, incident and postmortem write-ups, review sites with
verbatim complaints, job postings (which reveal what a company is actually building), and
the issue tracker of any open-source thing involved.

**Query patterns**
```
<topic> "in practice" OR "in the real world"
<topic> postmortem OR "lessons learned" OR "what went wrong"
<topic> site:<forum where the discipline actually talks>
<topic> "nobody tells you" OR "wish I had known"
```

**Weight it correctly, and say so.** Practitioner material is strong evidence about what
problems exist and weak evidence about how common they are — the people who post are the
people who had trouble. Use it to find the failure modes, then carry them into the next
round as Time-modality base-rate queries — that hand-off happens between rounds, not inside
the fan-out, where the two passes cannot see each other. In the dossier, mark it `secondary`
and say it is self-selected.

---

## Coverage accounting

At the end of each pass — not at the end of the whole sweep — write down for that
modality: ran or did not run, queries issued, distinct documents found, distinct documents
opened. Count *documents*, not addresses: one paper reached through PubMed, PMC and the
publisher's site is one. Two different documents about the same work — a preprint and the
published version, a registration and the paper that reports it — are two, and the difference
between them is often the finding. Reconstructing
those tallies afterwards out of your search history is slow enough that it is the step people
abandon and guess, and the guess goes straight into an auditable block. SKILL.md's *Coverage*
section defines both numbers.

A modality you skipped is recorded as skipped, with the reason, and the skip stays
*inside* the `Modalities run:` list where both the reader and the linter will find it:

`Modalities run: Claim, Opponent, Record (skipped: no public register), Time, Practitioner.`

Reason in the brackets, no full stop inside them. Explain the skip in a sentence after the
list instead and the linter reads it as a four-modality sweep — the opposite of what you
meant, and the reason honest runs end up padding the block. **Never present a
four-modality sweep as a five-modality sweep** — the *Coverage* block exists so a reader can
discount the dossier correctly, and inflating it is the one failure the linter cannot catch.
