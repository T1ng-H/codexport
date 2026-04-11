# Conversion Checklist

Use this checklist after running `python scripts/codexport.py ...`.

## Per Skill

- Confirm the generated folder has `SKILL.md`
- Confirm `references/codexport-report.md` exists
- Confirm bundled source resources were copied when the source was a normal skill folder
- Confirm companion docs were copied when the source was a `CLAUDE.md`-style repo
- Confirm `SKILL.md` starts with valid Codex frontmatter
- Confirm the compatibility layer appears before the preserved instruction body

## Report Review

- Read every manual review item
- Inspect preserved frontmatter keys and decide whether any need to become explicit Codex instructions
- Check detected tool mappings for behavior-sensitive constructs such as planning, delegation, or approvals
- For repository-guide conversions, check the report's primary instruction file and preserved companion docs
- For plugin-derived skills, verify the generated prompt still makes sense as a Codex skill

## Validation

- Run `python -X utf8 ...quick_validate.py` on each generated skill, especially on Windows where locale-default decoding can break on non-ASCII skill content
- Open at least one generated `SKILL.md` and confirm known path rewrites were applied
- Open at least one preserved non-Python text asset such as `.ps1`, `.sh`, or config text when the source includes scripts
- If the output came from a library or plugin repo, spot-check more than one generated skill

## Final Standard

Call the migration complete only when:

- the skill validates,
- the report has been reviewed,
- any manual fixes have been applied,
- and the generated Codex skill reads like a real Codex-native instruction set rather than a raw dump.
