# Evidence behind this skill, with its limits

Compiled 7 August 2026. Every figure below is time-anchored. Re-verify before quoting any of
it in a document that leaves your office. Confidence is marked on anything contested.

## Contents

| Section | What it settles |
|---|---|
| 1. The origin, and the sentence almost everyone gets wrong | Mitchell/Russo/Pennington 1989; why "30% more reasons" and not "30% more correct reasons" |
| 2. Klein's procedure | The 2007 HBR steps as actually written |
| 3. Measured effects | Veinott 2010 (N=178, -25.0 vs -12.4), Gallop 2016, and what each does not show |
| 4. Why ranking by likelihood is worse than ranking by consequence | Cox 2008 on risk matrices; the "worse than useless" case |
| 5. The outside view | Flyvbjerg's 16,000+ projects; the 47.9 / 8.5 / 0.5 figures and the fat tail |
| 6. Why premortem output does not get acted on | incident.io's four causes of dead follow-up items |
| 7. Why the group variant is silent-first | Rabin 2024 brainwriting; anchoring in open rooms |
| Sources | Full citations, with [VERIFY] flags on anything read only in abstract |

## 1. The origin, and the sentence almost everyone gets wrong

**Mitchell, Russo and Pennington (1989), "Back to the future: temporal perspective in the
explanation of events," *Journal of Behavioral Decision Making*.** The finding: imagining that
an event has already occurred with certainty, rather than that it might occur, increased the
number of reasons participants generated for the outcome by approximately 30%.

**The study measured quantity of reasons. It did not measure whether the reasons were
correct.** Klein's later restatement rendered this as prospective hindsight increasing "the
ability to *correctly* identify reasons for future outcomes by 30%." The word "correctly" is an
addition. Almost every blog post, consultancy deck and public premortem prompt in circulation
repeats the amended version.

**Confidence: high that the amendment happened; the 30% quantity figure is the citable one.**
Say "about 30% more reasons." Do not say "30% more correct reasons."

## 2. Klein's procedure

**Gary Klein, "Performing a Project Premortem," *Harvard Business Review*, September 2007.**
The procedure as written:

1. The team is briefed on the plan. The leader states that the project has failed spectacularly.
2. Everyone in the room **independently writes down** every reason they can think of for the
   failure, "especially the kinds of things they ordinarily wouldn't mention as potential
   problems."
3. The leader goes round the room, **one reason each**, starting with the project manager,
   until all reasons are recorded.
4. The project manager reviews the list afterwards, looking for ways to strengthen the plan.

Klein prescribes no group size and no duration. Step 4 is where the technique most often dies:
it hands a list to one person with no owners, no dates and no follow-up cadence. This skill
replaces step 4 with the owned-and-dated action table and the Monday list.

## 3. Measured effects

**Veinott, Klein and Wiggins (2010), "Evaluating the Effectiveness of the PreMortem Technique
on Plan Confidence," *ISCRAM*.** 178 college students in groups of 5 to 6; mean age 19; 62% female.
One PRO-CON group's confidence data was excluded because participants did not give individual
initial estimates. Five conditions, two minutes each, on the same ready-made plan. The figure
173 appears throughout the paper as degrees of freedom - F(4,173), t(173) - not as a sample
size; with five conditions, df_within = 178 - 5 = 173. Verified against the ISCRAM PDF,
7 August 2026.

| Condition | Change in stated plan confidence |
|---|---|
| PreMortem (assume it already failed) | **-25.0** (p < .0001) |
| Pro/Cons | -14.0 (p < .01) |
| Cons only | -12.4 (p < .01) |
| Critique | minimal |
| Baseline | minimal |

Confidence then recovered most in the premortem condition once participants generated
solutions. This is the direct empirical basis for refusing the "what could go wrong" framing:
listing cons is a real intervention, but roughly half the size.

**Caveats the authors state, and you should repeat if challenged:** participants were students,
not experienced planners; they evaluated a plan someone else had written; they had no
responsibility for implementing it; and review time was artificially equalised across
conditions. **Confidence: moderate. One study, a student sample, a proxy outcome (stated
confidence, not decision quality).**

**Gallop, D., Willy, C. and Bischoff, J. (2016), "How to catch a black swan: Measuring the
benefits of the premortem technique for risk identification," *Journal of Enterprise
Transformation* 6(2).** 101 experienced program managers and engineers, randomly assigned to
teams of 4-6. Premortem teams identified significantly more "quality risks" — risks judged both
creative and plausible — than brainstorming teams.

**[VERIFY] Abstract only; the full text is paywalled and the publisher page returned 403 on
7 August 2026, so this was never read against the source.** The participant details above come
from Jason Collins' course notes, not from the paper. Collins' page also drops the middle
author. Treat the "notably better at low-frequency, high-consequence risks" claim as
second-hand until someone reads the paper. **Confidence: low on the details, moderate that the
headline finding is as described.**

**Honest summary of the state of the evidence: three studies of consequence, none large, none
replicated at scale.** The technique is well-motivated and cheap. It is not a settled
experimental result. Anyone who tells you the premortem is proven has not read the literature.

## 4. Why ranking by likelihood is worse than ranking by consequence

**Cox (2008), "What's Wrong with Risk Matrices?" *Risk Analysis* 28(2), 497-512.** Findings
relevant here:

- Typical risk matrices "can correctly and unambiguously compare only a small fraction (e.g.,
  less than 10%) of randomly selected pairs of hazards."
- They "can mistakenly assign higher qualitative ratings to quantitatively smaller risks."
- Effective resource allocation "cannot be based on the categories provided by risk matrices."
- Inputs and outputs both require subjective interpretation, and "different users may obtain
  opposite ratings."
- Where frequency and severity are negatively correlated, matrices can be "worse than useless."

**Confidence: high.** This is a peer-reviewed analytical result, not an opinion piece, and it
has stood since 2008. Its practical consequence for a premortem: the likelihood axis adds
noise and false precision without adding discrimination. Ranking on consequence-if-wrong alone,
in three coarse bands, discards less than it looks like it does.

## 5. The outside view

**Flyvbjerg's project database — more than 16,000 projects across rail, road, tunnels, dams,
energy, IT, defence and the Olympic Games**, published in *How Big Things Get Done* (Flyvbjerg
and Gardner, 2023) and associated papers:

- **47.9%** land on budget or better.
- **8.5%** land on budget and on time.
- **0.5%** land on budget, on time, and with the promised benefits.
- Overruns are fat-tailed. In IT the mean overrun is **+73%**, but the **18%** of IT projects in
  the tail average **+447%**.
- Cost overrun is measured in real terms against the budget approved at the decision-to-build
  stage, not against later re-baselined figures. That definition matters; re-baselining is how
  overruns disappear from internal reporting.

**Confidence: good for the aggregate figures, which are widely reported. The project-level
database itself is proprietary and not downloadable, so the numbers cannot be independently
recomputed. Figures as reported August 2026 — re-verify.**

The reason a premortem needs this: the inside view generates causes from the specifics of your
plan. The outside view tells you what share of plans like this one fail regardless of their
specifics. Reference-class forecasting (Kahneman and Tversky's "outside view," operationalised
by Flyvbjerg for UK Department for Transport and other guidance) is the correction for the
planning fallacy. It is also contested in the academic literature on grounds of reference-class
selection — choosing the class is a judgement call that can be gamed. **Confidence in RCF as a
method: moderate. Confidence that the inside view alone is insufficient: high.**

## 6. Why premortem output does not get acted on

The dominant failure is not generation. It is the handoff. This is one practitioner writeup,
not a literature: incident.io, "Why do post-mortem action items fail?",
published 16 April 2026 and verified 7 August 2026. It names four causes of dead follow-up
items:

1. **No named owner.** "When ownership belongs to a team, it belongs to nobody."
2. **Wrong home.** Items recorded in the premortem document itself, rather than wherever the
   owner's real work lives, are never seen again.
3. **Activity verbs.** "Review", "explore", "investigate", "monitor" describe activity, not an
   outcome. They cannot be marked done, so they never are.
4. **No follow-up cadence.** Without a recurring check, items expire silently.

The recommended shape of a good item: named individual, verifiable verb, specific outcome, a
home in the real tracker, a date. That is exactly what the script enforces.

Burns and Winthrop, Brookings, "Imagining failure to attain success: the art and science of
pre-mortems," 6 February 2025 (verified 7 August 2026), state the same gap more bluntly in a
policy context: engaging in a pre-mortem "does not guarantee progress," and even when armed
with the findings, organisations "may choose to do nothing."

## 7. Why the group variant is silent-first

**Rabin et al. (2024), "Adaptation of the brainwriting premortem technique to inform the
co-creation of COVID-19 testing strategies in underserved communities in South San Diego,"
*BMC Health Services Research* 24:12.** Authors verified against the publisher page,
7 August 2026: Rabin BA, Cain KL, Ayers LO, Lomeli A, Escoto A, Burola ML, Aguilar M, Tinoco
Calvillo S, Reyes B, Salgin L, Tukey R, Laurent LC, Stadnick NA. The brainwriting premortem
pairs independent written generation with group exchange. The three costs of open discussion
below are established in the general group-ideation literature; this study applies them:

- **Production blocking** — in open discussion only one person can speak at a time, and the
  others stop generating while they wait.
- **Hierarchy effects** — quieter and more junior participants are overshadowed.
- **Anchoring** — the first idea voiced constrains everything that follows.

19 participants (11 patients, 8 providers) across two phases; the technique proved feasible
and produced changes in response to 18 suggestions. **Confidence: the mechanism claims are
well-established in the group-ideation literature; this particular study is small, is a
feasibility study rather than a controlled comparison, and is the only published
brainwriting-premortem adaptation found. Do not describe it as "the literature".**


## Sources

- Mitchell, Russo and Pennington (1989), *Journal of Behavioral Decision Making* 2(1), 25-38.
- Klein, G. (2007). "Performing a Project Premortem." *Harvard Business Review*, September 2007.
- Veinott, Klein and Wiggins (2010). ISCRAM. https://idl.iscram.org/files/veinott/2010/1049_Veinott_etal2010.pdf — N=178 and the -25.0 / -14.0 / -12.4 figures verified against the PDF 7 Aug 2026.
- Gallop, D., Willy, C. and Bischoff, J. (2016). *Journal of Enterprise Transformation* 6(2). https://www.tandfonline.com/doi/abs/10.1080/19488289.2016.1240118 — [VERIFY] abstract only; full text paywalled and not read; publisher page returns 403. Participant details via Collins' course notes, not the paper.
- Cox, L.A. Jr. (2008). "What's wrong with risk matrices?" *Risk Analysis* 28(2), 497-512. https://pubmed.ncbi.nlm.nih.gov/18419665/ — the "less than 10% of randomly selected pairs of hazards" wording verified against the abstract 7 Aug 2026.
- Flyvbjerg, B. and Gardner, D. (2023). *How Big Things Get Done*. Figures via https://budgetoverrun.com/studies/flyvbjerg-megaproject-database
- Flyvbjerg, B. (2008). "Curbing Optimism Bias and Strategic Misrepresentation in Planning." *European Planning Studies* 16(1). https://ora.ox.ac.uk/objects/uuid:82761425-46df-4200-9ef1-b611d73433af
- Rabin, B.A. et al. (2024). *BMC Health Services Research* 24:12. https://link.springer.com/article/10.1186/s12913-023-10341-w — author list, year and volume verified against the publisher page 7 Aug 2026.
- Jason Collins, course notes on the premortem (the clearest public account of the 1989
  misquote). https://corporate.jcx.au/premortem — checked 8 Aug 2026; the older
  corporate.jasoncollins.blog address now redirects here.
- incident.io (16 April 2026), "Why do post-mortem action items fail?" https://incident.io/blog/why-do-post-mortem-action-items-fail-how-to-make-incident-follow-ups-actually-get-done — one vendor writeup, verified 7 Aug 2026. Not peer-reviewed and not a literature.
- Burns, M. and Winthrop, R. (6 Feb 2025), "Imagining failure to attain success: The art and science of pre-mortems," Brookings. https://www.brookings.edu/articles/the-art-and-science-of-pre-mortems/ — verified 7 Aug 2026.
- Cantarelli, C.C., Davis, K., Pinto, J.K. and Turner, N. (2025). "Reference class forecasting:
  promises, problems, and a research agenda moving forward," *Production Planning and Control*.
  https://doi.org/10.1080/09537287.2025.2578708 — publisher copy is gated; open full text at
  https://dspace.lib.cranfield.ac.uk/server/api/core/bitstreams/076d9c29-659d-4bfd-9b1b-e0019ea9ad20/content
  Read 8 Aug 2026. Supports the claim that reference-class selection is the method's central
  unresolved problem.
