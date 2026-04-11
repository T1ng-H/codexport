---
name: codexport
description: "Lossless-style migration and compatibility conversion for Claude Code skills into Codex skills. Use when Codex needs to import, adapt, validate, or forward-port a Claude Code skill, repository-level CLAUDE.md guide, skill library, or plugin-derived agent prompt into a Codex-compatible skill while preserving original structure, behavior intent, bundled resources, and migration diagnostics."
---

# Codexport

## Overview

Convert Claude Code skill folders, repository-level guides, multi-skill libraries, and plugin-derived agent prompts into Codex-ready skills. Preserve the original instructions as closely as possible, add a Codex compatibility layer to each generated `SKILL.md`, and emit a per-skill migration report that calls out what still needs human review.

## Classify The Input

Start by identifying which source shape you have:

- Single skill: a folder containing `SKILL.md`
- Repository guide: a folder containing `CLAUDE.md` or `AGENTS.md`
- Skill library: a folder whose direct children each contain `SKILL.md`
- Repository library: a folder whose direct children each contain `CLAUDE.md` or `AGENTS.md`
- Plugin repo: a repo containing `skills/` and/or `agents/`

If the source is a plugin repo, expect `skills/*/SKILL.md` to be ported like normal skills and `agents/*.md` to become generated Codex skills.

If the source is a repository guide, Codexport will:

- copy the whole repository tree into the generated skill folder
- use `CLAUDE.md` or `AGENTS.md` as the primary instruction body
- preserve companion docs such as `README.md` in place
- note in the report that repo-level guidance may still need manual decomposition

## Run The Converter

Use the bundled script:

```powershell
python scripts/codexport.py --source <claude-source> --output <codex-output>
```

Examples:

```powershell
python scripts/codexport.py --source C:\work\claude-skill --output C:\work\ported
python scripts/codexport.py --source C:\work\claude-skills --output C:\work\ported
python scripts/codexport.py --source C:\work\claude-repo-with-CLAUDE-md --output C:\work\ported
python scripts/codexport.py --source C:\work\plugin-repo --output C:\work\ported
```

The script writes:

- One Codex skill folder per discovered source skill or plugin agent
- One Codex skill folder per discovered source skill, repository guide, or plugin agent
- `references/codexport-report.md` inside each generated skill
- `codexport-manifest.json` at the output root

## Review The Migration Report

After conversion, open each generated `references/codexport-report.md`.

Treat these sections as the decision surface:

- Detected Claude constructs: Claude-specific tools and sub-agents found in the source
- Preserved frontmatter keys: source metadata that was not copied directly into Codex frontmatter
- Manual review items: places where semantic drift is still possible

Read [references/claude-to-codex-mapping.md](references/claude-to-codex-mapping.md) when the report mentions tool or orchestration differences.

## Validate The Output

Run the standard skill validator on every generated skill before declaring the migration complete:

```powershell
python -X utf8 C:\Users\AW\.codex\skills\.system\skill-creator\scripts\quick_validate.py <ported-skill-path>
```

Then use [references/conversion-checklist.md](references/conversion-checklist.md) to do a final smoke check.

## Guarantees And Limits

Codexport aims for structure preservation plus Codex runnability, not blind textual substitution.

What it does safely:

- Preserve regular skill folder trees and bundled resources
- Preserve repository trees and companion docs for `CLAUDE.md`-style repos
- Rewrite known Claude-specific paths such as `~/.claude/skills` and `CLAUDE.md`
- Rewrite UTF-8 text assets across languages and script types, not just Python files
- Preserve the original instruction body under a generated compatibility layer
- Keep non-portable frontmatter visible in the migration report

What still needs judgment:

- Hooks and approval-policy logic
- Claude-only planning or orchestration semantics
- Tool names that imply behavior rather than just naming
- Plugin-specific runtime assumptions

When the report flags one of those, inspect the source and patch the generated skill deliberately instead of claiming full parity.

## Bundled Resources

- `scripts/codexport.py`: conversion engine for single skills, repository guides, libraries, and plugin-derived agent prompts
- [references/claude-to-codex-mapping.md](references/claude-to-codex-mapping.md): compatibility mappings and review notes
- [references/conversion-checklist.md](references/conversion-checklist.md): final verification checklist after conversion
