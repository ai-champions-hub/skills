# Benchmark and eval reports

A benchmark report is a survey of a machine rather than of people, and it fails in its own
specific ways. The survey checklist does not catch any of them. This file contains no
adopted statistics, only the checks; nothing here needs a citation because nothing here is
a claim about the world.

Checked 7 August 2026.

---

## 1. The four questions, in order

**1. Who ran the eval?**
Self-reported by the vendor whose system is being scored, run by a customer, or run by an
independent party with a published harness and released artefacts? Self-reported is not
disqualifying — it is the norm — but it must be stated in the citation, exactly as sponsor
is stated for a survey. If you cannot tell who ran it, that is `[NOT IN SOURCE]`.

**2. Could the test set have been in the training data?**
A public benchmark that predates the system's training cutoff measures memorisation as well
as ability, and there is usually no way to separate the two from the outside. Ask:

- Is the test set public, and since when?
- Is there a held-out or private split, and was the reported number scored on it?
- Was a contamination check run, and is its method described?
- Is there a fresh, post-cutoff variant of the benchmark, and how much does the score drop
  on it? A large drop between a public set and a fresh set of the same difficulty is the
  single most informative number in a benchmark report, and it is rarely reported.

**3. Who chose the baselines, and what settings did they get?**
The comparator is a choice, and in a vendor report it is a marketing choice. Ask which
competing systems were run, which were omitted, at what version, at what settings, and
whether the comparator was tuned with the same effort as the headline system. An untuned
baseline against a tuned system is not a comparison; it is a demonstration.

**4. Was the scaffold the same on both sides?**
Prompt, system prompt, tool access, retrieval, number of attempts, self-consistency voting,
and pass@k versus pass@1 (pass@1 scores one attempt; pass@10 counts it correct if any of ten
attempts worked) all move headline scores, often more than the underlying system
does. A pass@10 figure placed next to someone else's pass@1 figure is not a comparison and
should be reported as two different measurements. If the prompt and scaffold are not
published, the result is not reproducible and should be cited as "reported by," never as
"scored."

---

## 2. The rest of the checklist

| Check | Why |
|---|---|
| Number of items in the test set | Small benchmarks move several points on a handful of items. Ask for the count, then apply Step 2 of the skill: how many items is one percentage point? |
| Variance across runs | A single run of a stochastic system is one draw. Ask for the number of runs and the spread. A difference smaller than the run-to-run spread is not a difference |
| Scoring method | Exact match, model-graded, human-graded, unit tests? Model-graded evals inherit the grader's biases, and a grader from the same family as the system under test is a conflict |
| Metric definition | "Accuracy," "success rate" and "solve rate" are defined per benchmark, not universally. Two reports using the same word may not be measuring the same thing — this is the Definition Sweep applied to machines |
| Version pinning | Which exact model, dated build, or product version? Scores go stale within weeks and reports rarely say what was tested |
| Cost and latency | A score achieved at fifty times the cost or a hundred times the latency is a different product. Reports that omit these are reporting half of the result |
| Task realism | Does the benchmark resemble the work the reader wants done? Most do not, and the gap is the reader's problem, not the benchmark's |
| Errors and refusals | How were failures, refusals and malformed outputs scored? Counting a refusal as a wrong answer and counting it as an abstention give different numbers |

---

## 3. How to report a benchmark

Never "X is better than Y." Instead:

> [System, exact version] scored [figure] on [benchmark, version, number of items], run by
> [who], using [scaffold: prompt published or not, tool access, pass@k], scored by [method],
> over [n runs, spread]. The comparison systems were [list] at [settings], chosen by [who].
> The test set has been public since [date]; [a contamination check was / was not] reported.

If more than two of those fields are `[NOT IN SOURCE]`, the correct verdict label is
**Cannot be assessed**, and the missing fields are the answer.

---

## 4. The one that catches people

A benchmark result is a cross-sectional measurement of a system under specified conditions.
It supports the verbs *scored*, *was measured at*, *performed at*. It does not support
*is better than*, *outperforms in practice*, *will save you*, or *is production-ready*.
This is the same design-to-verb test as Step 4 of the skill, applied to a machine, and it
fails in the same direction: the headline verb is almost always one rung above what the
measurement licenses.
