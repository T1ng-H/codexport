# Codexport Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Codex skill that ports Claude Code skills, skill libraries, and plugin-derived agent prompts into Codex-compatible skills with migration reports and validation hooks.

**Architecture:** Keep development artifacts outside the final skill folder. Implement a Python conversion engine in `skill/codexport/scripts/codexport.py`, preserve original content wherever possible, prepend a Codex compatibility layer to converted `SKILL.md` files, and emit per-skill reports under `references/`.

**Tech Stack:** Python standard library with optional PyYAML fallback, Markdown skill files, unittest-based regression tests.

---

### Task 1: Lock conversion behaviors with failing tests

**Files:**
- Create: `C:\Users\AW\Desktop\codexport\tests\test_codexport.py`
- Create: `C:\Users\AW\Desktop\codexport\docs\plans\2026-04-04-codexport.md`

**Step 1: Write the failing tests**

- Single Claude skill conversion preserves files, rewrites known paths, and writes a compatibility report.
- Skill-library conversion ports multiple sibling skill folders.
- Plugin-agent conversion turns `agents/*.md` into Codex skill folders.

**Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s tests -v`
Expected: FAIL because `skill/codexport/scripts/codexport.py` does not exist yet.

### Task 2: Implement the conversion engine

**Files:**
- Create: `C:\Users\AW\Desktop\codexport\skill\codexport\scripts\codexport.py`

**Step 1: Add source discovery**

- Detect single-skill folders by `SKILL.md`
- Detect libraries by child folders containing `SKILL.md`
- Detect plugin repos by `skills/` and `agents/`

**Step 2: Add porting pipeline**

- Copy source trees
- Rewrite Claude-specific paths safely
- Build Codex compatibility preamble
- Emit `references/codexport-report.md`

**Step 3: Run tests**

Run: `python -m unittest discover -s tests -v`
Expected: PASS for conversion coverage.

### Task 3: Write the user-facing skill

**Files:**
- Modify: `C:\Users\AW\Desktop\codexport\skill\codexport\SKILL.md`
- Modify: `C:\Users\AW\Desktop\codexport\skill\codexport\agents\openai.yaml`
- Create: `C:\Users\AW\Desktop\codexport\skill\codexport\references\claude-to-codex-mapping.md`
- Create: `C:\Users\AW\Desktop\codexport\skill\codexport\references\conversion-checklist.md`

**Step 1: Describe triggers and workflow**

- Explain when to use Codexport
- Provide decision tree for single skill vs library vs plugin repo
- Reference bundled script and mapping docs

**Step 2: Validate the skill**

Run: `python C:\Users\AW\.codex\skills\.system\skill-creator\scripts\quick_validate.py C:\Users\AW\Desktop\codexport\skill\codexport`
Expected: PASS

### Task 4: Smoke-test the finished skill

**Files:**
- Use temporary fixture directories under `%TEMP%`

**Step 1: Run conversion script directly**

Run a representative command:
`python C:\Users\AW\Desktop\codexport\skill\codexport\scripts\codexport.py --source <fixture> --output <out>`

**Step 2: Verify outputs**

- Generated skills open with valid frontmatter
- Reports mention preserved fields and manual review items
- Known path rewrites and compatibility notes are present
