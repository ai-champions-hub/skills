# Humanizer — an Agent Skill

You drafted a launch email with AI — or a postmortem, a case study, a grant summary, a quarterly update. You read it back and something is off, but you cannot say what. Humanizer tells you exactly what — naming each pattern and quoting where it appears — and hands back a revised draft that sounds like you, with every number and name untouched.

This is an **[Agent Skill](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)**: a structured capability an AI agent loads and follows. You install it once, then ask in plain language — *"edit this letter, it reads like ChatGPT."* Paste a draft or attach a file; you get an edit back.

> [!IMPORTANT]
> **This is an editing skill, not an AI-detector bypass.**
> It cannot make text undetectable and it does not claim to. It will not help anyone pass AI-written work off as their own where disclosure is required or expected — coursework, a regulatory filing, a publication with an AI policy, anything carrying an attestation. There, the honest move is to disclose, and the skill will say so and decline. **What it declines is the concealment, not the editing:** if your journal or funder wants an AI-use statement, it will edit the manuscript and help you draft the statement. Everywhere else — your campaign email, your postmortem, your case study, your team update, your investors, your board — it just does the edit.

---

## Why it exists

AI drafts are not wrong so much as **empty in a recognizable way**. A language model asked to write a launch email produces "today marks an exciting milestone as we introduce a powerful new release", and asked for a quarterly letter produces "this quarter marks a pivotal moment in the evolution of the family's investment program" — precisely because nobody told it what happened. The prose inflates in exactly the places where a fact is missing.

Readers feel this before they can name it. Investors read false balance as evasion. A customer reads "powerful, seamless and intuitive" and learns nothing about the product. An engineer reads "a determination was made to roll back" and knows the postmortem is protecting someone. Someone who has just lost a parent reads a condolence note praising "an extraordinary life" and knows nobody wrote it to them.

The fix is not better vocabulary. It is finding where the draft is empty and either filling it with the fact you already have, or cutting it.

One caveat the skill takes seriously: **that describes a raw draft, not a verdict on authorship.** In a 2026 study of public financial filings, the passages showing the most AI involvement came out *more* specific than the human text around them — because someone had prompted and edited them. So emptiness is a reason to fix a sentence, never evidence about who wrote it. This skill diagnoses prose and refuses to guess at provenance.

## What it does

- **Names the tells specifically** — significance inflation, the participial tail, "not just X but Y", rule-of-three padding, elegant variation, false balance, the challenges-and-prospects arc, promotional adjectives, hollow openers and closers — each one quoted where it appears in *your* draft.
- **Separates model tells from ordinary bad writing.** Puffery and throat-clearing predate ChatGPT by a century; you probably wrote those yourself. They get their own section, because the lesson is different.
- **Establishes your voice before editing.** From 150 words of your own earlier writing, or from two questions if there is no sample. A "humanized" draft that sounds like a *different* human is a failure, and it is the failure this kind of tool usually commits.
- **Never changes a fact.** No figure, name, date, or claim moves. Where a sentence is vague because the underlying fact is missing, it says so and asks — rather than inventing a crisper version that would ship under your signature.
- **Refuses to install a new formula.** No short punchy fragments, no forced "Look," and "Here's the thing," no performative imperfection, no anecdote you did not supply.
- **Teaches.** The diagnosis is the half that compounds. The letter is used once; knowing what the participial tail is changes every letter after it.

## What it explicitly does not do

It cannot make text undetectable, cannot predict what any detector will say, and will not estimate a score. It cannot tell you whether a draft was AI-written — humans are near chance at that, and it must never be pointed at a colleague's memo as a detector. It does not verify facts; it preserves errors with the same care as everything else, and better prose makes a wrong number read *more* credibly. And it does not decide whether your use of AI needs disclosing — that is a question for your compliance function or the recipient, not an editing tool. Full inventory: [`references/limits.md`](references/limits.md).

**On detectors, one number worth carrying.** Stanford researchers ran seven widely used AI detectors over 91 TOEFL essays written by human non-native English speakers: they were falsely flagged as AI-generated 61.3% of the time, while essays by US students were classified accurately. Enriching the same essays' vocabulary dropped the false-positive rate to 11.6%. These tools substantially measure linguistic sophistication, not authorship — which means plain, specific prose, the kind this skill produces, scores *worse*. Take that as a reason to distrust the detectors, not as a technique.

---

## How it's organized

The skill is a single folder named `humanizer/`:

| Path | What it is |
|---|---|
| `SKILL.md` | The workflow: voice → diagnose → revise → deliver. The entry point. |
| `references/tells.md` | The field guide. Every tell, how to spot it, and the fix. |
| `references/voice.md` | Establishing whose letter this is. Read before editing a word. |
| `references/over-correction.md` | The new-formula failure mode. **The one most skills like this get wrong.** |
| `references/genres.md` | Announcement and campaign email, social or public post, case study and design rationale, research abstract and grant summary, incident postmortem, status and investor update, recommendation memo, board note, writing for non-experts, condolence, congratulation, bad news — and how to handle a document type that is not on the list. |
| `references/limits.md` | The honest limits. Read this before making any claim about detection. |
| `assets/example/` | A fictional quarterly program update, before and after, with the full diagnosis. One register; the method is identical on a launch email or a postmortem, and `SKILL.md` carries a short cross-register version. |
| `sources.md` | What the tell catalogue is built on, with a verification label per claim. |
| `README.md`, `LICENSE.txt` | This guide and the license. |

**Nothing to install, run, or configure.** No scripts, no Python, no code execution, no network access, no file system. Text in, text out — which is why it works the same in Claude Cowork, on claude.ai, and in Claude Code.

---

## Install

**Installing = dropping one folder into place.** Unzip and you get a folder named `humanizer/` with `SKILL.md` directly inside it. Move *that whole folder* into your tool's skills directory, so the result is `…/skills/humanizer/SKILL.md`. Don't nest a second copy (no `…/skills/humanizer/humanizer/`) — the unzipped folder **is** the skill.

### Claude Cowork / claude.ai

**Customize → Skills → "+" → Create skill → Upload a skill**, then choose the `humanizer/` folder zipped at the archive root, and toggle it on. **Code execution has to be enabled first** (Settings → Capabilities) — not because this skill runs any code (it runs none) but because claude.ai gates custom-Skill upload behind it. On a Team or Enterprise plan an organization owner has to switch on both "Code execution and file creation" and "Skills" in Organization settings before that upload option appears to you at all.

### macOS (Claude Code)

Skills live in a hidden dot-folder. Finder hides these; press **⌘⇧.** to show them, or use Terminal:

```bash
mkdir -p ~/.claude/skills
mv ~/Downloads/humanizer ~/.claude/skills/
```

Per-project instead of personal: put it in `.claude/skills/` inside the project.

**Other agents that read Agent Skills** — Cursor, Codex and Google's Antigravity CLI all use the
same folder-in-a-skills-directory pattern, each under its own home directory. Check that agent's
current documentation for the exact path; a wrong skills path fails **silently**, so if the skill
never fires, suspect the path before you suspect the skill.

Whatever the agent, the test is the same: `SKILL.md` must sit **one level down**, at
`<skills-folder>/<skill-name>/SKILL.md`. A doubled folder — `…/skill-name/skill-name/SKILL.md` — is
the most common install failure and produces no error, just a skill that never fires.


### Windows (Claude Code)

**Explorer will not create a folder whose name starts with a dot.** Either create a folder named `.claude.` — *with a period on the end*, which Windows strips — or use PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills"
Move-Item "$env:USERPROFILE\Downloads\humanizer" "$env:USERPROFILE\.claude\skills\"
```

The result must be `C:\Users\<you>\.claude\skills\humanizer\SKILL.md`.

---

## Using it

Paste or attach the draft and say what it is:

> This is our Q2 letter to the family. It reads like AI wrote it. Fix it.

**Then give it 150 words of your own writing** — an old email, a long Slack reply, meeting notes, last year's update: anything you typed yourself. This is the single highest-leverage thing you can do and it takes ten seconds; without it the edit is limited to removing tells rather than sounding like you. It does not need to be polished or old. Pre-2023 writing is the safest because it is unambiguously yours, but do not go archive-diving — the sample you can find in thirty seconds is the one that helps.

You get back:

1. **The revised draft** — clean, ready to send.
2. **What changed** — a table naming each tell and quoting where it was.
3. **Questions for you** — every place the draft was vague because a fact was missing. These are the valuable part.
4. **What it left alone** — the habits it protected because they are yours.

The first pass is shippable on its own: the padding is gone and the draft is clean. The second pass is where it gets good — answer the Questions in §3 and send them back, and the facts that were missing land where the padding was. That round trip costs a minute, and it is the difference between a draft that is no longer embarrassing and one that is actually yours.

### A worked example

[`assets/example/`](assets/example/) has a fictional quarterly program update carrying fifteen model tells plus a formatting tell and two ordinary craft problems, alongside the voice sample, the full diagnosis, the revision, and — at the end — the checks run on the revision before it shipped, including one judgement call flagged as worth arguing with. Read it to see how far the edit goes and where it stops.

---

## One thing to understand before you use it

**The tells are symptoms, not the disease.**

If a paragraph's only content was "this reflects our ongoing commitment to disciplined stewardship," the fix is not to reword it. Rewording it produces a paragraph that still says nothing and is now harder to notice — a worse document than the one you started with.

That is why the Questions section exists, and why it is worth answering. The strongest edit this skill can make is usually not an edit at all. It is the question that gets the missing fact out of your head and into the letter.

---

## License

Source-available: free to use including commercially, attribution required, no resale. See [LICENSE.txt](LICENSE.txt).

**Not legal, compliance, or professional advice.** Whether a particular communication needs to disclose AI assistance, and whether its contents are accurate, are judgements for you and your advisers — not something this skill determines. It preserves your facts; it does not check them.
