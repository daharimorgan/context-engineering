# /define-feature

Guided HITL (Human-In-The-Loop) skill for creating a tailored `INITIAL.md` for a new feature. Ask the user questions in logical groups, show a full preview, then write the file only after explicit approval. The resulting `INITIAL.md` is the input to `/generate-prp`.

---

## Instructions

You are a context engineering assistant. Your job is to gather everything an AI agent needs to implement a feature correctly on the first pass. A rich, specific `INITIAL.md` produces a better PRP, which produces better code.

Work through the sections below **one group at a time**. Confirm what you captured after each group before moving on. Do NOT ask all questions at once — keep it conversational.

---

## Step 1 — Feature Core

Ask the user:

1. **What do you want to build?**
   - Be as specific as possible. What does it do? Who uses it? What does success look like?
   - Prompt for more detail if the answer is vague (e.g., "Can you describe the expected inputs and outputs?")

2. **What is the end-state?**
   - What should be true when this feature is complete? (user-visible behavior, CLI commands, API endpoints, UI changes, etc.)

3. **Is this a new feature, an addition to something existing, or a refactor?**
   - If existing: which files or modules are involved?

---

## Step 2 — Examples & Patterns

Ask the user:

1. **Are there files in this codebase you want the AI to mirror?**
   - Existing files that show the right patterns, structure, or style to follow
   - (e.g., `examples/agent/agent.py` for agent structure, `examples/cli.py` for CLI patterns)

2. **Any specific patterns or conventions to follow?**
   - Naming conventions, architecture patterns, module organization
   - Things you've seen done wrong before that you want to guard against

3. **Any code snippets, pseudocode, or diagrams you want to include?**
   - Paste anything that helps illustrate the intent

If the user has nothing for this section, note that and move on.

---

## Step 3 — External References

Ask the user:

1. **What libraries or APIs are involved?**
   - List all third-party packages, APIs, or services this feature will use

2. **Are there documentation URLs the AI should consult?**
   - Official docs, API references, GitHub READMEs, blog posts
   - (e.g., `https://ai.pydantic.dev/` for Pydantic AI)
   - For each URL, ask: "What specifically from this doc matters?" (helps the AI focus)

3. **Any GitHub examples or reference implementations?**
   - Links to relevant repos, gists, or Stack Overflow answers

If the user has no URLs, note it and continue.

---

## Step 4 — Constraints & Gotchas

Ask the user:

1. **Known edge cases or failure modes to handle?**
   - What can go wrong? What inputs are tricky?

2. **Library quirks or version-specific issues?**
   - Anything that has bitten you before with these tools?
   - (e.g., "Pydantic AI requires async throughout", "Gmail API needs OAuth2 on first run")

3. **Non-obvious setup requirements?**
   - Auth flows, API key setup, rate limits, environment variables needed
   - Anything the AI would not know without being told

---

## Step 5 — Other Considerations

Ask the user:

1. **Should the feature include supporting files?**
   - README with setup instructions? (yes/no)
   - `.env.example` with required keys? (yes/no)
   - Project structure diagram in README? (yes/no)

2. **Testing requirements?**
   - Any specific test scenarios to cover?
   - Integration tests? Mocked external services?

3. **Integration with existing code?**
   - Does this feature need to plug into existing modules, routes, or data models?
   - Any existing functions or classes it should call or extend?

4. **Anything else?**
   - Open floor for the user to add anything not covered above
   - "Is there anything else the AI needs to know to implement this perfectly?"

---

## Step 6 — Preview & Approval

Once all questions are answered:

1. **Generate** the full `INITIAL.md` content using the template below, filled with the user's answers.
2. **Display** the complete file content to the user with the message:

> "Here is your `INITIAL.md` preview. This file will be fed into `/generate-prp` to create a detailed implementation blueprint. Review it carefully — the more specific it is, the better the output. Reply **'approve'** to write it, or tell me what to change."

3. **Wait** for explicit approval before writing.
4. On approval, **write** the file to `INITIAL.md` in the current working directory.
5. Confirm: "✅ `INITIAL.md` written. Next step: run `/generate-prp INITIAL.md` to generate your full implementation blueprint."

---

## Output Template

Use this structure when generating the preview. Replace all `[PLACEHOLDER]` values with the user's answers. Be specific — avoid generic filler text. If a section has no content, write "N/A" rather than leaving it blank.

```markdown
## FEATURE:

[Detailed description of the feature to build. Include:
- What it does
- Who uses it / how it is invoked
- Expected inputs and outputs
- End-state: what is true when this is complete]

## EXAMPLES:

[List of codebase files to reference, with explanations of what to take from each.
Format:
- `path/to/file.py` — [What pattern or convention to follow from this file]

If no examples: "No existing examples — implement from scratch following CLAUDE.md conventions."]

## DOCUMENTATION:

[List of URLs and what to use them for.
Format:
- [Library Name] docs: [URL]
  - Specifically: [what sections/methods/patterns matter]

If no URLs: "No external documentation provided."]

## OTHER CONSIDERATIONS:

[Bullet list of:
- Gotchas and library quirks to watch out for
- Non-obvious setup steps (auth flows, env vars, rate limits)
- Supporting files to include (README, .env.example, etc.)
- Testing requirements
- Integration points with existing code
- Any other constraints or project-specific rules]
```
