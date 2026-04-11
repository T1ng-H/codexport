# Codexport

Codexport is a Codex skill and migration tool for porting Claude Code skills and repository guides into Codex-compatible skills with compatibility notes, preserved resources, and migration reports.

## What It Does

- Convert a single Claude Code skill folder into a Codex-ready skill
- Convert multi-skill libraries in one pass
- Convert repository-level `CLAUDE.md` or `AGENTS.md` guides into Codex-ready wrapper skills
- Convert plugin-derived `agents/*.md` prompts into generated Codex skills
- Preserve the original instruction body while adding a Codex compatibility layer
- Emit per-skill migration diagnostics in `references/codexport-report.md`

## Project Layout

- `skill/codexport/`: the Codexport skill itself
- `skill/codexport/scripts/codexport.py`: the conversion engine
- `tests/`: regression tests for the migration logic
- `docs/plans/`: implementation notes for the first release

## Quick Start

```powershell
python skill/codexport/scripts/codexport.py --source <claude-source> --output <codex-output>
```

Examples:

```powershell
python skill/codexport/scripts/codexport.py --source C:\work\claude-skill --output C:\work\ported
python skill/codexport/scripts/codexport.py --source C:\work\claude-skills --output C:\work\ported
python skill/codexport/scripts/codexport.py --source C:\work\claude-repo-with-CLAUDE-md --output C:\work\ported
python skill/codexport/scripts/codexport.py --source C:\work\plugin-repo --output C:\work\ported
```

## Validation

Run the tests:

```powershell
python -m unittest discover -s tests -v
```

Validate the skill structure:

```powershell
python -X utf8 C:\Users\AW\.codex\skills\.system\skill-creator\scripts\quick_validate.py skill/codexport
```

## Current Status

The core migration engine now supports standard `SKILL.md` skills, sibling skill libraries, plugin agents, and repository-level `CLAUDE.md` guides. Some Claude-specific orchestration semantics still require manual review after conversion.
