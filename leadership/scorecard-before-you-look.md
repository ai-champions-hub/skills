# Scorecard Before You Look

> Several options to compare → criteria locked and hashed before any option is scored, then a result that shows how fragile the win is.

## Install

```bash
npx skills add ai-champions-hub/skills --skill scorecard-before-you-look
```

That is the same installer the Marketing bundle on this repo uses, and it asks which agents to
install to — Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp and the rest.
Add `-g` to install for your user rather than just this project.

To do it by hand, copy the whole [`skills/scorecard-before-you-look/`](../skills/scorecard-before-you-look) directory — `SKILL.md`, `references/`, `scripts/` and `assets/`.
Copying `SKILL.md` on its own leaves the skill pointing at files that are not there.

- **Claude Cowork and claude.ai** take a `.zip` rather than a folder. Zip the directory, then
  upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

The bundled script runs on Python 3.11 with the standard library. Nothing to install.

## Context

People do not choose badly for lack of criteria. They choose badly because they write the criteria after they have seen the options, and then remember them as having come first. Once you have sat through option B's demo, "ease of use" quietly gains weight. The evidence is direct: Uhlmann and Cohen (2005) had evaluators pick a police chief, and evaluators inflated the importance of whichever credential the man in the pair happened to hold — when a separate group was made to state criteria importance before seeing the applicant, the gap between male and female applicants closed to nothing detectable. Norton, Vandello and Darley (2004) found the same reweighting in hiring, and almost nobody reported that the candidate's category had influenced them: 0 to 14 percent across conditions.

Writing the criteria down first is not enough on its own, which is why this skill hashes them. In the same research, people who chose against their own stated criteria did not find the choice any harder — precommitment only works when deviation is visible. So the sheet is stamped with a UTC time and a SHA-256 hash before any option is named, scoring refuses to run against a lock whose hash no longer matches its contents, and every later change is a dated change-log entry rather than an edit over the top of the original. Without that, a rigorous-looking process is exactly what launders a decision already made — and the person running it is the last to know.

## Instructions

Three checks come first: are the options already visible, does this select among people, and is it a comparison at all (one option with a go/no-go is diligence, not a scorecard). If you can already name the candidates, it says so plainly and records it inside the hash — the scorecard is then discipline, not defensibility, and both documents carry that line.

Then, in turns that name no option, it asks what the decision is *for* rather than what the options happen to differ on. At most seven criteria, each carrying a defined evidence standard and a minimum that excludes an option outright. Weights come from swing questions, not from splitting a hundred points, so a criterion every option matches on cannot collect weight it has no way to use. Lock, and stop — the lock document is a deliverable on its own, and scoring is a separate sitting.

Only then do the options come out, one criterion across all options at a time, with the evidence recorded in the same breath as the score. The result names every excluded option and the minimum it failed, every criterion nobody assessed, and which single score cell would reverse the ranking. It never scores people: for hiring, promotion or admissions it builds the scorecard, checks the criteria for proxies, and does the arithmetic on numbers a human entered.

The package is the source of truth. `SKILL.md`, `references/`, `scripts/scorecard.py` and the worked-example `assets/` carry the full instructions, the refusal rules and the citations; this page is a summary and does not track it line by line.

## Example

### Input

```
We're replacing the tool the team runs on — three-year commitment, my budget
sign-off. Three vendors already shortlisted: A, B and C. Honestly I think it's
C, their support is the best we've seen by a distance. Quotes are in and I've
done reference calls on all three. I want to take a proper comparison to the
team on Friday rather than just telling them what I think. Can you help me
score them?
```

### Output

It records that the vendors were already visible, sets them aside, and elicits four criteria with evidence standards and minimums before any of them is named again. Swing weighting gives implementation risk 40.0%, cost 24.0%, integration 20.0%, support 16.0%. The sheet is locked and hashed; scoring happens afterwards. You get `scorecard-lock-v1.md`, `scorecard-result.md`, and a covering message that opens with the objection rather than the ranking:

> The options were already visible when these criteria were written, so this is discipline, not proof the criteria came first.
>
> The strongest case against Vendor C is integration: it scores 2 — connector to your second system in beta, one named customer — against Vendor B's 4 on documented native connectors for both, confirmed on a reference call.
>
> The margin between C and B is 4.0 points. Remove either cost or support and B wins instead. A one-point upward revision of B on implementation risk — one cell, one scorer's judgment — reverses the result, and so would a single-cell revision on three of the four criteria.
>
> Vendor A is excluded for scoring 1 against your minimum of 2 on implementation risk. The high cost score does not buy that back.
>
> You named C before scoring and C won. The condition you recorded for it to lose was the switch-over needing more than two weeks of the team's own time, or the renewal increase not being in the quote. The increase is on p.2 of C's quote; nobody has tested the two-week question.
>
> The ranking, last: Vendor C 74.0, Vendor B 70.0, Vendor A excluded at 61.0.

---

## Source

Written by Sam Clarvit. Part of a 24-skill judgement library contributed to this repo.
