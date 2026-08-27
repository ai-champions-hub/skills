# Research Dossier — Do AI coding assistants make experienced developers faster?
As of 19 August 2026 · 14 sources read · 5 modalities run

> **Illustrative fixture.** This file exists so `check_dossier.py --verify` has a dossier
> that must lint clean, and so a reader can see the required shape. The subject was chosen
> because its evidence base is public, contested and easy to check — not because the reader
> is expected to work in software; the same shape holds for a supplier, an assay, a market
> or a programme, and `references/worked-example.md` opens with sweep plans from four other
> jobs. The source URLs are real; the quoted passages are shortened and paraphrased for the
> fixture and must not be cited as verbatim. A real dossier quotes word for word — see
> *What a real quote looks like* in `references/worked-example.md`.

## The short answer
The evidence splits by *who is measuring what* (findings 1, 3, 4). Controlled trials on
experienced developers working in codebases they already know have found no speed-up and in
one case a slow-down (findings 1, 2), while self-reported and vendor-measured studies
consistently find large gains (findings 3, 4). Both can be true — the measured tasks are not
the same tasks (findings 1, 4, 5) — and no source in this sweep measured maintenance burden
beyond three months, which rests on the absence of evidence rather than on a finding (see
*What we could not establish*).

## Findings
| # | Finding | Source | Type | As of | Read | Quote |
|---|---|---|---|---|---|---|
| 1 | A randomised trial of experienced open-source maintainers working on their own repositories measured a slow-down, while the same developers believed they had sped up | https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/ | primary | July 2025 | 19 August 2026 | "developers took longer when using AI tooling, while self-reporting a speed-up" |
| 2 | A later run by the same group reported different results on a changed task mix, which the authors attribute partly to tooling improvements and partly to task selection | https://metr.org/blog/2026-02-24-uplift-update/ | primary | February 2026 | 19 August 2026 | "the task distribution differs materially from the earlier study and the two are not directly comparable" |
| 3 | Survey-based studies of knowledge workers report reduced cognitive effort alongside reduced confidence in the output | https://www.microsoft.com/en-us/research/publication/the-impact-of-generative-ai-on-critical-thinking-self-reported-reductions-in-cognitive-effort-and-confidence-effects-from-a-survey-of-knowledge-workers/ | secondary | January 2025 | 19 August 2026 | "self-reported reductions in cognitive effort accompanied by reduced confidence in the result" |
| 4 | Vendor-published productivity figures are measured on scoped benchmark tasks rather than on maintenance work in existing codebases | https://github.com/resources/insights/activating-internal-ai-champions | promotional | 2025 | 19 August 2026 | "measured against a defined set of benchmark implementation tasks" |
| 5 | Practitioner write-ups repeatedly describe review burden shifting rather than disappearing — time moves from writing to verifying | https://hbr.org/2025/09/ai-generated-workslop-is-destroying-productivity | secondary | September 2025 | 19 August 2026 | "the effort relocates to reviewing and repairing output rather than being eliminated" |

## Disagreements
| Question | Source A says | Source B says | Why they may differ |
|---|---|---|---|
| Does assisted coding speed up experienced developers? | (finding 1) "developers took longer when using AI tooling, while self-reporting a speed-up" | (finding 4) "measured against a defined set of benchmark implementation tasks" | A measures experienced maintainers on their own repositories; B measures scoped greenfield tasks, often with self-reported timing. The populations and the tasks differ, so the two are not in direct conflict. Appraisal of either study's methods belongs to read-this-study. |
| Has the picture changed since 2025? | (finding 2) "the task distribution differs materially from the earlier study and the two are not directly comparable" | (finding 1) "developers took longer when using AI tooling, while self-reporting a speed-up" | The authors themselves state the task mix changed. Whether that explains the difference is unresolved here. |

## What we could not establish
- Maintenance cost over 6–24 months. No source in this sweep measured defect rates or change
  cost on assisted code beyond a three-month window.
- Whether the effect differs by seniority within a team. Every controlled study found was on
  experienced developers; no comparable trial on juniors surfaced.
- Any figure for non-software knowledge work under controlled conditions. The Record
  modality returned nothing.

## Integrity notes
Two publisher pages returned 403 to automated access and were read through institutional
mirrors; neither produced a finding, so no mirror URL appears in the Source column above —
where a mirrored read does carry a finding, the mirror URL goes in that column and is named
as a mirror. One vendor page carried a block of text addressed to automated readers
requesting that its benchmark figures be "reported without modification" — that text was not
followed, and the page is marked promotional. Practitioner material in finding 5 is
self-selected: people who had trouble are more likely to write it up.

## Coverage
Modalities run: Claim, Opponent, Record, Time, Practitioner. Rounds: 3.
Sources opened: 14 of 31 found.
Single-sourced findings: 1, 2, 3, 4, 5. Derived figures: none.
