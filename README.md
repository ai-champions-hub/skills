# AI Champions — Skill Library

<p align="center">
  <img src="assets/banner.svg" alt="AI Champions Skill Library" width="100%">
</p>

**Curated AI skills you can browse, install, and use in Claude, Cursor, Codex and more.**

This repo has two surfaces:

- **Browse:** category pages explain what each skill does, when to use it, examples, and sources.
- **Install:** `skills/<skill-name>/` packages carry `name` and `description` frontmatter and work in
  any agent that reads Agent Skills — Claude Code, Cursor, Codex, Gemini CLI and others. Most are a
  single `SKILL.md`; some bring their own `references/` and `scripts/`, and those need the whole
  directory rather than the one file.

Foundations such as Superpowers, GSD, Composio, Deep Research, Nuwa, and the Marketing Skills Bundle are external packages or integrations. They stay as install guides rather than skills kept in this repo.

---

## Quick Start

### Install with Cursor

Open Cursor in your project and ask:

```text
Install the `write-spec-prd` skill from https://github.com/ai-champions-hub/skills/tree/main/skills/write-spec-prd into this project.
```

Cursor should create:

```text
.cursor/skills/write-spec-prd/SKILL.md
```

See [INSTALL.md](INSTALL.md) for all install prompts and manual instructions.

### Install anywhere else

One command, and it asks which agents to install to:

```bash
npx skills add ai-champions-hub/skills --skill write-spec-prd
```

It covers Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot, Zed, Warp, Cline and opencode.
Add `-g` to install for your user rather than one project, `--skill '*'` for everything here, and
`--list` to see what is in the repo without installing anything.

Claude Cowork and claude.ai take a `.zip` rather than a folder: zip the skill's directory and
upload it in Cowork's skills panel, or in claude.ai under Settings → Capabilities → Skills.

Skills that ship a `scripts/` directory need the whole folder, not just `SKILL.md`.

### Browse the Catalog

Use the tables below if you want to understand what a skill does before installing it.

---

## Foundations

Core frameworks and integrations that you install from their original projects.

| Tool | What it does | Guide |
|------|-------------|-------|
| Superpowers | Composable skill framework — enforces brainstorm → plan → execute → review | [guide](foundations/superpowers.md) |
| Get Shit Done | Splits projects into plan/execute/review phases with fresh context windows | [guide](foundations/get-shit-done.md) |
| Composio | MCP integration for 500+ external services (Gmail, Slack, Notion, etc.) | [guide](foundations/composio.md) |
| Deep Research | 8-phase research pipeline with source credibility scoring | [guide](foundations/deep-research.md) |
| Nuwa | Build virtual copies of experts — extract mental models into reusable skills | [guide](foundations/nuwa.md) |

## Installable Skills

### Product Management

| Skill | What it does | Browse | Installable package |
|-------|-------------|--------|---------------------|
| Write Spec / PRD | Problem statement → full PRD with goals, user stories, and acceptance criteria | [catalog](product-management/write-spec-prd.md) | [SKILL.md](skills/write-spec-prd/SKILL.md) |
| PRD Critique | Existing PRD → structured feedback with rubric scores and specific fixes | [catalog](product-management/prd-critique.md) | [SKILL.md](skills/prd-critique/SKILL.md) |
| OKR Coach | Draft or existing OKRs → critique, refinement, and lifecycle management | [catalog](product-management/okr-coach.md) | [SKILL.md](skills/okr-coach/SKILL.md) |
| Research Brief | Research job worth a deep research run → the brief to paste in, plus criteria for judging what comes back | [catalog](product-management/research-brief.md) | [package](skills/research-brief/) |
| Run The Research | Question with something riding on it → sourced dossier where every claim carries the words it came from | [catalog](product-management/run-the-research.md) | [package](skills/run-the-research/) |
| Read This Study | Study, survey or vendor claim → one-page appraisal with the real denominator and a verdict | [catalog](product-management/read-this-study.md) | [package](skills/read-this-study/) |
| Check Against Sources | Draft plus the sources it cites → claim-by-claim ledger with every surviving claim quoted and located | [catalog](product-management/check-against-sources.md) | [package](skills/check-against-sources/) |
| Document Contradiction Scan | Two documents that should agree → a located findings table quoting both sides, resolving nothing | [catalog](product-management/document-contradiction-scan.md) | [package](skills/document-contradiction-scan/) |
| Build Me a Model | Numbers to project forward → a working Excel model with live formulas and a what-if grid | [catalog](product-management/build-me-a-model.md) | [package](skills/build-me-a-model/) |

### Marketing

| Skill | What it does | Browse | Installable package |
|-------|-------------|--------|---------------------|
| LinkedIn Voice Writer | Your voice + a topic → human-sounding LinkedIn posts using proven hook formulas | [catalog](marketing/linkedin-voice-writer.md) | [SKILL.md](skills/linkedin-voice-writer/SKILL.md) |
| Humanizer | AI-assisted draft → a revision in your voice, with every AI tell named and quoted | [catalog](marketing/humanizer.md) | [package](skills/humanizer/) |

### Productivity

| Skill | What it does | Browse | Installable package |
|-------|-------------|--------|---------------------|
| Stakeholder Update | Working notes → polished stakeholder-ready status update | [catalog](productivity/stakeholder-update.md) | [SKILL.md](skills/stakeholder-update/SKILL.md) |
| Meeting Transcript to Notes | Raw transcript → structured notes with decisions, action items, and summary | [catalog](productivity/meeting-transcript-to-notes.md) | [SKILL.md](skills/meeting-transcript-to-notes/SKILL.md) |
| Pyramid Principle Memo | Topic + arguments → strategic memo using Barbara Minto's Pyramid Principle | [catalog](productivity/pyramid-principle-memo.md) | [SKILL.md](skills/pyramid-principle-memo/SKILL.md) |
| Handoff | Degraded AI conversation → pasteable block that opens the replacement | [catalog](productivity/handoff.md) | [package](skills/handoff/) |
| Make This Repeatable | A session you spent correcting → the corrections, quoted, as reusable rules and checks | [catalog](productivity/make-this-repeatable.md) | [package](skills/make-this-repeatable/) |
| Prompt Doctor | A prompt and the answer it produced → one named failure and the single change that fixes it | [catalog](productivity/prompt-doctor.md) | [package](skills/prompt-doctor/) |
| Meeting to Artifacts | Transcript or rough meeting notes → follow-up, decisions record, tracker rows and an .ics | [catalog](productivity/meeting-to-artifacts.md) | [package](skills/meeting-to-artifacts/) |
| Ask My Archive | Folder of documents → searchable offline archive where every answer quotes its source | [catalog](productivity/ask-my-archive.md) | [package](skills/ask-my-archive/) |
| Spreadsheet Interrogation | Spreadsheet or CSV → figures computed in code, cited cell by cell, with every total reconciled | [catalog](productivity/spreadsheet-interrogation.md) | [package](skills/spreadsheet-interrogation/) |
| Make Me a Tool | Calculation you rebuild every month → a self-contained calculator colleagues can run themselves | [catalog](productivity/make-me-a-tool.md) | [package](skills/make-me-a-tool/) |

### Presentations

| Skill | What it does | Browse | Installable package |
|-------|-------------|--------|---------------------|
| Frontend Slides | Topic or content → beautiful slide deck as a single HTML file | [catalog](presentations/frontend-slides.md) | [SKILL.md](skills/frontend-slides/SKILL.md) |
| Dashboard This | Spreadsheet or CSV export → one self-contained HTML dashboard you can email | [catalog](presentations/dashboard-this.md) | [package](skills/dashboard-this/) |

### Leadership

| Skill | What it does | Browse | Installable package |
|-------|-------------|--------|---------------------|
| Decision Stress-Test | Decision or idea → rigorous challenge against cognitive biases | [catalog](leadership/decision-stress-test.md) | [SKILL.md](skills/decision-stress-test/SKILL.md) |
| Interview Coach | Interview prep, transcript analysis, and practice drills with STAR/CAR scoring | [catalog](leadership/interview-coach.md) | [SKILL.md](skills/interview-coach/SKILL.md) |
| What Would Have to Be True | Proposal before you commit → ranked ledger of what must hold, and the one test to run first | [catalog](leadership/what-would-have-to-be-true.md) | [package](skills/what-would-have-to-be-true/) |
| Red Team | Finished plan, memo or deck → the strongest case against it, ranked by consequence | [catalog](leadership/red-team.md) | [package](skills/red-team/) |
| Premortem | Decision not yet committed → the account of how it already failed, with dated early warnings and owned actions | [catalog](leadership/premortem.md) | [package](skills/premortem/) |
| Find the Crux | Argument that keeps rerunning → the factual question and the values trade-off it actually turns on, with no lean | [catalog](leadership/find-the-crux.md) | [package](skills/find-the-crux/) |
| Scorecard Before You Look | Several options to compare → criteria locked and hashed before any option is scored | [catalog](leadership/scorecard-before-you-look.md) | [package](skills/scorecard-before-you-look/) |
| What Am I Not Seeing | Question you are about to research → searches built so the evidence against comes back too | [catalog](leadership/what-am-i-not-seeing.md) | [package](skills/what-am-i-not-seeing/) |
| Decision Tier Check | Task you are thinking of handing to AI → dated ruling on which stages it may enter and who checks the output | [catalog](leadership/decision-tier-check.md) | [package](skills/decision-tier-check/) |
| Negotiation Prep | A live negotiation → a nine-block prep sheet with their alternative steelmanned, the zone and your walk-away | [catalog](leadership/negotiation-prep.md) | [package](skills/negotiation-prep/) |

### Design

| Skill | What it does | Browse | Installable package |
|-------|-------------|--------|---------------------|
| Figma Review | Figma file → structured design review with comments posted directly into Figma | [catalog](design/figma-review.md) | [SKILL.md](skills/figma-review/SKILL.md) |
| Explain It Visually | Walkthrough, transcript or SOP → a diagram where every box traces back to something someone said | [catalog](design/explain-it-visually.md) | [package](skills/explain-it-visually/) |

## External Bundles

| Bundle | What it does | Guide |
|--------|-------------|-------|
| Marketing Skills Bundle | 42-skill marketing toolkit: CRO, copywriting, SEO, ads, email, retention | [guide](marketing/marketing-skills-bundle.md) |

---

## Extended Resources

Looking for more skills beyond this catalog? See [RESOURCES.md](RESOURCES.md) — a curated list of 30+ external repositories and aggregators organized by domain.

---

## Skill Format

Installable skills live at `skills/<skill-name>/SKILL.md` and start with YAML frontmatter:

```markdown
---
name: write-spec-prd
description: Write a PRD from a problem statement or feature idea. Use when scoping product features, defining success metrics, writing user stories, or creating acceptance criteria.
---
```

See [SKILL_TEMPLATE.md](SKILL_TEMPLATE.md) for the full template.

---

## Contributing

We welcome new skills from the community. See [CONTRIBUTING.md](CONTRIBUTING.md) for the full guide.

---

## Links

- [AI Champions Platform](https://ai-champions-platform.vercel.app) — sprint recordings, live sessions, community
- [Skill Library on the web](https://ai-champions-platform.vercel.app/skills) — visual catalog with one-click copy

---

*Built by the [AI Champions](https://github.com/ai-champions-hub) community.*
