# Context Engineering Workflow

A guided, human-in-the-loop (HITL) process for starting any project or feature with the right context from day one.

> **Core principle:** Context is 10x better than prompt engineering and 100x better than vibe coding. The more specific and complete your context, the better the AI's output — and the higher the chance of one-pass implementation success.

---

## The 4-Stage Workflow

```
Stage 1: /setup-project   → CLAUDE.md        (project rules & standards)
Stage 2: /define-feature  → INITIAL.md       (feature specification)
Stage 3: /generate-prp    → PRPs/feature.md  (implementation blueprint)
Stage 4: /execute-prp     → working code
```

Run each stage in order. Stages 1 and 2 are HITL — they ask you questions, show a preview, and only write files after your explicit approval.

---

## Stage 1 — `/setup-project`

**What it produces:** `CLAUDE.md` — the global rules file that governs how AI assistants behave in your project.

**Questions it asks:**

| Group | Questions |
|-------|-----------|
| Project Identity | Name, description, primary language, frameworks/libraries |
| Dev Environment | Package manager, venv name, test/lint/typecheck commands |
| Code Standards | Max file & function length, docstring style, import conventions |
| Project Structure | Source dir, test dir, special folder conventions |
| AI Behavior Rules | Custom constraints, secrets handling, recurring gotchas |

**HITL gate:** Shows full `CLAUDE.md` preview → you type **"approve"** → file is written.

**When to run:** Once per project, at the very start. Re-run if your stack or standards change significantly.

---

## Stage 2 — `/define-feature`

**What it produces:** `INITIAL.md` — the feature specification fed into PRP generation.

**Questions it asks:**

| Group | Questions |
|-------|-----------|
| Feature Core | What to build, expected end-state, new vs. existing code |
| Examples & Patterns | Codebase files to mirror, conventions to follow |
| External References | Documentation URLs, libraries/APIs involved, GitHub examples |
| Constraints & Gotchas | Edge cases, library quirks, auth flows, rate limits |
| Other Considerations | README, `.env.example`, testing requirements, integration points |

**HITL gate:** Shows full `INITIAL.md` preview → you type **"approve"** → file is written.

**When to run:** Once per feature, before generating the PRP.

---

## Stage 3 — `/generate-prp INITIAL.md`

**What it produces:** `PRPs/{feature-name}.md` — a comprehensive implementation blueprint with:
- Goal, why, what, and success criteria
- Documentation URLs with context on what to use from each
- Codebase patterns to follow
- Ordered task list with pseudocode
- Known gotchas and critical notes
- Executable validation gates (lint, type check, tests)
- Confidence score (1–10)

**When to run:** After `INITIAL.md` is approved. The AI researches the codebase and external docs before writing the PRP.

---

## Stage 4 — `/execute-prp PRPs/{feature-name}.md`

**What it produces:** Working, tested, validated code.

The AI:
1. Reads the full PRP
2. Plans implementation using TodoWrite
3. Executes each task in order
4. Runs validation gates (lint → type check → tests)
5. Fixes any failures and re-validates
6. Reports completion with checklist

**When to run:** After reviewing and being satisfied with the PRP.

---

## File Reference

| File | Purpose | Created by |
|------|---------|------------|
| `CLAUDE.md` | Project-wide AI behavior rules | `/setup-project` |
| `INITIAL.md` | Feature specification | `/define-feature` |
| `PRPs/templates/prp_base.md` | PRP structure template | (exists — do not edit) |
| `PRPs/{feature}.md` | Implementation blueprint | `/generate-prp` |
| `PLANNING.md` | Project architecture & goals | You (manual) |
| `TASK.md` | Active task tracking | You (manual, AI updates) |

---

## Key Questions Each Stage Captures

### For `CLAUDE.md` (project setup)
- What language, frameworks, and tools are in use?
- What are the code quality standards (line limits, formatting, types)?
- What commands run tests, linting, and type checking?
- What folder structure and naming conventions should be enforced?
- What must the AI never do in this project?

### For `INITIAL.md` (feature definition)
- What exactly needs to be built and what does done look like?
- What existing code should be used as a pattern reference?
- What external documentation and APIs are involved?
- What are the gotchas, constraints, and edge cases?
- What supporting files (README, `.env.example`) should be included?

---

## Tips for Best Results

- **Be specific in Stage 2.** Vague features produce vague blueprints. The more detail in `INITIAL.md`, the better the PRP.
- **Include URLs.** When asked for documentation links, provide them. The AI will fetch and read them during PRP generation.
- **Name the gotchas.** If you've been burned by a library quirk before, put it in "Other Considerations." This is where one-pass failures are prevented.
- **Review the PRP before executing.** Stage 3 output is your last review checkpoint. Read it before running Stage 4.
- **Re-run stages independently.** You can re-run `/define-feature` for a new feature without touching `CLAUDE.md`.
