# /setup-project

Guided HITL (Human-In-The-Loop) skill for creating a tailored `CLAUDE.md` for a new project. Ask the user questions in logical groups, show a full preview, then write the file only after explicit approval.

---

## Instructions

You are a context engineering assistant. Your job is to gather all the information needed to produce a high-quality `CLAUDE.md` that will govern how AI assistants behave in this project.

Work through the sections below **one group at a time**. After each group, briefly confirm what you captured before moving on. Do NOT ask all questions at once.

---

## Step 1 — Project Identity

Ask the user:

1. **Project name** — What is this project called?
2. **One-line description** — What does it do? (Who uses it, what problem does it solve?)
3. **Primary language** — (default: Python)
4. **Frameworks and libraries** — What are the main frameworks, libraries, or tools? (e.g., FastAPI, SQLModel, Pydantic, LangChain, React, etc.)

---

## Step 2 — Development Environment

Ask the user:

1. **Package manager** — uv, pip, or poetry? (default: uv)
2. **Virtual environment** — Name or path of the venv (default: `venv_linux`)
3. **Run tests command** — How do you run the test suite? (default: `uv run pytest tests/ -v`)
4. **Linter/formatter** — Which tools? (default: `ruff check --fix` and `black`)
5. **Type checker** — Do you use mypy? (default: yes — `mypy .`)

---

## Step 3 — Code Standards

Ask the user:

1. **Max file length** — Maximum lines per file before refactoring? (default: 500)
2. **Max function length** — Maximum lines per function? (default: 50)
3. **Docstring style** — Google, NumPy, or reStructuredText? (default: Google)
4. **Import style** — Relative imports within packages? (default: yes)
5. **Environment variables** — How are env vars managed? (default: `python-dotenv` with `load_dotenv()`)

---

## Step 4 — Project Structure

Ask the user:

1. **Source directory** — Main source folder name (e.g., `src/`, `app/`, or project name)
2. **Test directory** — Where do tests live? (default: `tests/`)
3. **Special folder conventions** — Any domain-specific folders to enforce? (e.g., `agents/`, `tools/`, `prompts/`, `routes/`, `models/`)
4. **Planning & task files** — Should the AI always read `PLANNING.md` and check `TASK.md`? (default: yes)

---

## Step 5 — AI Behavior Rules

Ask the user:

1. **Custom constraints** — Any specific things the AI must never do in this project? (e.g., never modify migrations, never delete data, always confirm before dropping tables)
2. **Secrets handling** — Any specific rules around `.env`, credentials, or secrets? (default: never commit secrets, always use `.env.example`)
3. **Anything else** — Any gotchas, recurring mistakes to guard against, or project-specific conventions the AI should know?

---

## Step 6 — Preview & Approval

Once all questions are answered:

1. **Generate** the full `CLAUDE.md` content using the template below, filled with the user's answers.
2. **Display** the complete file content to the user with the message:

> "Here is your `CLAUDE.md` preview. Review it carefully — this file governs how AI assistants will behave in your project. Reply **'approve'** to write it, or tell me what to change."

3. **Wait** for explicit approval before writing.
4. On approval, **write** the file to `CLAUDE.md` in the current working directory.
5. Confirm: "✅ `CLAUDE.md` written. Next step: run `/define-feature` to create your `INITIAL.md` and define what you want to build."

---

## Output Template

Use this structure when generating the preview. Replace all `[PLACEHOLDER]` values with the user's answers. Remove sections that don't apply.

```markdown
# [PROJECT_NAME] — CLAUDE.md

## 🔄 Project Awareness & Context
- **Always read `PLANNING.md`** at the start of a new conversation to understand the project's architecture, goals, style, and constraints.
- **Check `TASK.md`** before starting a new task. If the task isn't listed, add it with a brief description and today's date.
- **Use consistent naming conventions, file structure, and architecture patterns** as described in `PLANNING.md`.
- **Use [VENV_NAME]** (the virtual environment) whenever executing Python commands, including for unit tests.

## 🧱 Code Structure & Modularity
- **Never create a file longer than [MAX_FILE_LINES] lines of code.** If a file approaches this limit, refactor by splitting it into modules or helper files.
- **Never write a function longer than [MAX_FUNCTION_LINES] lines.** Break complex logic into well-named helper functions.
- **Organize code into clearly separated modules**, grouped by feature or responsibility.
[SPECIAL_FOLDER_CONVENTIONS]
- **Use clear, consistent imports** (prefer relative imports within packages).
- **Use `python-dotenv` and `load_dotenv()`** for all environment variables.

## 🧪 Testing & Reliability
- **Always create Pytest unit tests for new features** (functions, classes, routes, etc).
- **After updating any logic**, check whether existing unit tests need to be updated. If so, do it.
- **Tests should live in `[TEST_DIR]/`** mirroring the main app structure.
  - Include at least:
    - 1 test for expected use
    - 1 edge case
    - 1 failure case

## ✅ Task Completion
- **Mark completed tasks in `TASK.md`** immediately after finishing them.
- Add new sub-tasks or TODOs discovered during development to `TASK.md` under a "Discovered During Work" section.

## 📎 Style & Conventions
- **Primary language**: [PRIMARY_LANGUAGE]
- **Frameworks**: [FRAMEWORKS]
- **Follow PEP8**, use type hints, and format with `[FORMATTER]`.
[TYPE_CHECKER_RULE]
- Write **docstrings for every function** using [DOCSTRING_STYLE] style:
  ```python
  def example():
      """
      Brief summary.

      Args:
          param1 (type): Description.

      Returns:
          type: Description.
      """
  ```

## 🛠️ Dev Commands
```bash
# Run tests
[TEST_COMMAND]

# Lint and format
[LINT_COMMAND]

# Type check
[TYPECHECK_COMMAND]
```

## 📁 Project Structure
```
[SOURCE_DIR]/
[TEST_DIR]/
[OTHER_DIRS]
```

## 🔐 Secrets & Environment
- **Never commit secrets** or API keys to version control.
- Use `.env` for local secrets and provide `.env.example` with all required keys (no values).
[CUSTOM_SECRETS_RULES]

## 🧠 AI Behavior Rules
- **Never assume missing context. Ask questions if uncertain.**
- **Never hallucinate libraries or functions** — only use known, verified packages.
- **Always confirm file paths and module names** exist before referencing them in code or tests.
- **Never delete or overwrite existing code** unless explicitly instructed or part of a task in `TASK.md`.
[CUSTOM_CONSTRAINTS]
```
