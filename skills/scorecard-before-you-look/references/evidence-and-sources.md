# Evidence and sources

All figures checked 7 August 2026. Confidence is marked on anything contested. Nothing in this
file is legal advice.

## Contents

| Section | Read it when |
|---|---|
| [1. Criteria constructed after the fact](#1-criteria-constructed-after-the-fact--the-core-finding) | Quoting Uhlmann and Cohen (2005) or Norton, Vandello and Darley (2004); has the exact means, t values and sample sizes |
| [2. Structured evaluation actually predicts something](#2-structured-evaluation-actually-predicts-something) | Citing Sackett et al. (2022), including the ρ = .07 years-of-experience figure |
| [3. Weight elicitation](#3-weight-elicitation) | Justifying swing weighting over a split-100-points ask |
| [4. The same rule, written into procurement law](#4-the-same-rule-written-into-procurement-law) | A sceptical user needs the FAR 15.304 / 15.305 framing |
| [5. What already exists, and what this adds](#5-what-already-exists-and-what-this-adds) | Asked how this differs from a plain weighted table or another decision skill |
| [6. Contested, and deliberately not used](#6-contested-and-deliberately-not-used) | Tempted to cite a vendor statistic on interview cheating |

Every figure carries a confidence marking and a source link. Re-verify against the linked source
before repeating a number outside this skill.

## 1. Criteria constructed after the fact — the core finding

**Uhlmann, E. L., and Cohen, G. L. (2005). "Constructed Criteria: Redefining Merit to Justify
Discrimination." *Psychological Science*, 16(6), 474–480.**
https://doi.org/10.1111/j.0956-7976.2005.01559.x — full text: https://web.archive.org/web/2023/https://ed.stanford.edu/sites/default/files/uhlmann_et_2005.pdf
(The Stanford-hosted PDF that was cited here now redirects to a site-search page. Checked August 2026.)

- Experiment 1, 73 undergraduates, police chief selection. Two candidate profiles: "streetwise"
  (tough, street experience, weak education and administration) and "educated" (schooling, strong
  administration, limited street experience).
- Evaluators rated how important each attribute was to job success. Ratings tracked whichever
  attribute the male candidate happened to have. Educated attributes rated M = 8.27 in importance
  when a man held them versus M = 7.07 when he did not. For a woman holding the same educated
  attributes, importance went *down*: M = 7.51 versus M = 8.01.
- Experiment 3 is the one that matters here. Half the participants rated criterion importance
  **before** learning the applicant's gender. In the standard order, male evaluators rated male
  applicants M = 6.06 and female applicants M = 4.53, t = 2.81, p = .009, d = 1.00. In the
  commit-first condition the gap vanished: M = 5.07 and M = 5.31, both t < 1.
- **Confidence: high** for the direction and the mechanism. Single-lab undergraduate samples of
  this era; treat the exact effect size as indicative, not as a planning number.

**Norton, M. I., Vandello, J. A., and Darley, J. M. (2004). "Casuistry and Social Category Bias."
*Journal of Personality and Social Psychology*, 87(6), 817–831.**
https://www.hbs.edu/ris/Publication%20Files/norton%20vandello%20darley%20casuistry_115b1688-4ccd-435d-abc8-78fe39295b2b.pdf

- Study 1, construction-manager hiring. When the male candidate was the more educated one, 75
  percent picked him and 50 percent ranked education as the more important qualification. When
  the female candidate was the more educated one, 43 percent picked her and only 22 percent
  ranked education as more important; the rest switched to valuing experience.
- Self-report: essentially nobody saw it happening. Gender named as a factor by 0 percent in the
  control condition, 8 percent (3 of 36) in the male-educated condition, 14 percent (4 of 29) in
  the female-educated condition.
- Study 2: when participants had to equate the candidates' qualifications themselves before
  choosing, the bias largely disappeared — 94 percent and 79 percent chose the more educated
  candidate regardless of gender.
- Study 6 is the reason this skill has a change log rather than just an ordering rule.
  Participants ranked qualifications before seeing any resumes, and 86 percent ranked GPA as more
  important. Selections still deviated from the precommitment, and participants who chose
  inconsistently with their own stated ranking did **not** report finding the choice more
  difficult.
- **Implication taken into the design:** an unenforced precommitment is a weak control. Locking
  needs a timestamp, a hash, and a visible record of deviation.
- **Confidence: high** for the reweighting effect; **moderate** for reading Study 6 as evidence
  that logging deviation improves outcomes. That step is an inference, not a tested intervention.

## 2. Structured evaluation actually predicts something

**Sackett, P. R., Zhang, C., Berry, C. M., and Lievens, F. (2022). "Revisiting Meta-Analytic
Estimates of Validity in Personnel Selection: Addressing Systematic Overcorrection for Restriction
of Range." *Journal of Applied Psychology*.** https://pubmed.ncbi.nlm.nih.gov/34968080/
Follow-up: Sackett et al. (2023), "Revisiting the design of selection systems in light of new
findings regarding the validity of widely used predictors," *Industrial and Organizational
Psychology*. https://www.cambridge.org/core/journals/industrial-and-organizational-psychology/article/revisiting-the-design-of-selection-systems-in-light-of-new-findings-regarding-the-validity-of-widely-used-predictors/A20984B138319E3D432E643978BF026D

Mean operational validity against job performance, corrected estimates:

| Predictor | ρ |
|---|---|
| Structured interviews | .42 |
| Job knowledge tests | .40 |
| Empirically keyed biodata | .38 |
| Work sample tests | .33 |
| General mental ability tests | .31 |
| Integrity tests | .31 |
| Assessment centres | .29 |
| Conscientiousness | .21 |
| **Unstructured interviews** | **.19** |
| **Years of job experience** | **.07** |

Two things this changes. First, the 1998 Schmidt and Hunter hierarchy that put cognitive ability
at the top is superseded; the correction was for systematic overcorrection for range restriction,
and structured evaluation now ranks first. Second, years of experience is close to noise, which
is awkward because it is the criterion most often given heavy weight on a real scorecard.

Structured interviews carry an 80 percent credibility interval of roughly .18 to .66. The spread
is the point: "structured" covers everything from a fixed question list to a fully anchored
behavioural rubric, and the variance sits inside that definition.
**Confidence: high** on the estimates; **high** on the ordering; **moderate** on generalising
from personnel selection to vendor and procurement decisions, which have no comparable
literature.

## 3. Weight elicitation

Direct percentage splitting ("give me 100 points across these five criteria") is known to be
insensitive to the range each attribute actually spans among the options. A criterion on which
every option is identical cannot change the answer regardless of its stated importance. Swing
weighting fixes this by asking the respondent to value a defined worst-to-best swing rather than
an abstract "importance."

Range insensitivity in multi-criteria weighting is a documented and actively studied bias — for
example Aubert et al. (2023), "Gamified environmental multi-criteria decision analysis:
information on objectives and range insensitivity bias," *International Transactions in
Operational Research*, https://onlinelibrary.wiley.com/doi/10.1111/itor.13206 — and anchoring
effects differ measurably across SMART, swing and best-worst elicitation methods (Rezaei, 2024,
*ITOR*, https://onlinelibrary.wiley.com/doi/10.1111/itor.13171).

**Confidence: high** that direct rating is range-insensitive. **Moderate** that swing weighting
produces better real-world decisions rather than better-calibrated weights; the comparative
evidence is mostly simulation and lab work, not field outcomes.

## 4. The same rule, written into procurement law

US federal source selection encodes exactly this discipline. FAR 15.304 requires that evaluation
factors and significant subfactors be stated in the solicitation, and FAR 15.305 requires that
proposals be evaluated solely against the factors stated.
https://www.acquisition.gov/far/15.304 · https://www.acquisition.gov/far/15.305

GAO sustains bid protests on unstated evaluation criteria: an agency that scores against a factor
it did not publish loses. Useful framing for a sceptical user — the requirement to publish your
criteria before you see the bids is not a productivity idea, it is the settled rule wherever the
decision has to survive review.
**Confidence: high** on the rule. This skill is not a FAR compliance tool and does not make a
private procurement FAR-compliant.

## 5. What already exists, and what this adds

Public agent skills covering this ground, reviewed 7 August 2026:

- **`NickCrew/Claude-Cortex` `decision-maker`**
  (https://github.com/nickcrew/claude-cortex/blob/main/skills/decision-maker/SKILL.md) — five
  frameworks in one skill: pros/cons, weighted scoring, RICE, Eisenhower, pre-mortem. It has a
  genuine "when not to use" section and advises scoring blind and warns against weighting after
  scoring. Good, and better than most.
- **"Decision Matrix"** (listed at https://mcpmarket.com/tools/skills/decision-matrix) — frame,
  weight, score, sensitivity, validate. Separates weighting from scoring. Includes a sensitivity
  step, which most do not.

What both do well: they get the *ordering* right and say so.

What neither does, and what this skill adds:

1. **Enforcement rather than advice.** They tell the user to weight before scoring. Norton Study
   6 says an unenforced precommitment is weak. This one hashes the criteria, the weights, the
   scale, both timestamps, the version, the recorded prior and the whole change log, and refuses
   to score, amend or note against a lock whose hash does not match its contents or whose weights
   no longer sum to 100. A hash that covered only the criteria would leave the weights, the
   timestamp and the change log hand-editable while the integrity check still passed.
   What the hash is not: the timestamp is the local machine's clock, `lock` can be re-run with
   `--i-am-relocking-and-here-is-why`, and the whole chain sits in a directory the user controls.
   This is tamper-evidence against your own later self, and against a quiet edit by someone else
   in the room. It is not proof to a regulator, an auditor or a losing bidder that the criteria
   predated the options.
2. **An evidence standard per criterion.** Neither asks what would count as satisfying a
   criterion before the options are visible, which is where unfalsifiable criteria enter.
3. **Minimum acceptable levels as hard exclusions.** Both are purely compensatory; a candidate
   failing something the user called non-negotiable can still win on total.
4. **A dated change log with a flag for amendments made after the options were seen.** Neither
   has one.
5. **A decisiveness audit**: solo-decisive weights above 50 percent, leave-one-out winner flips,
   and the cheapest whole-point revision that would reverse the ranking — reported in whole
   points, because the scale has no fractional cell for a "0.40-point revision" to live in. It
   also refuses to report a tie as a win, refuses to claim robustness when only one option
   cleared the minimums, and separates "not assessed" from "assessed and bad".
6. **A recorded prior**, taken before scoring and only where the options were already visible,
   and reported against the result.
7. **A refusal boundary for people-selection** with current US jurisdictional detail. Neither
   addresses it.
8. **Independent multi-scorer entry.** Scores may be entered per scorer; the script scores on the
   mean rounded half down and flags cells where scorers are two or more points apart rather than
   averaging a definitional disagreement out of sight.

If all you need is a weighted table, the existing skills are adequate and lighter. Use this one
when the decision will be questioned later, when more than one person has to live with the
result, or when someone in the room already has a favourite. That is most decisions that get
argued about, not only the large ones.

## 6. Contested, and deliberately not used

Vendor blogs published 2025–2026 report large figures for AI-assisted cheating in remote
interviews. They are vendor-published, self-selected, and sold alongside a detection product.
Not relied on here, and not quotable: none of the ones reviewed published a method, a sampling
frame, or a definition of "cheating".
**Confidence: low.** If interviews are part of the decision, the relevant instruction is
unchanged regardless: score against a fixed rubric with recorded evidence.
