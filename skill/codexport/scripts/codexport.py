#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    yaml = None


PATH_REWRITES = (
    ("~/.claude/CLAUDE.md", "~/.codex/AGENTS.md"),
    ("~/.claude/AGENTS.md", "~/.codex/AGENTS.md"),
    (".claude/CLAUDE.md", ".codex/AGENTS.md"),
    (".claude/AGENTS.md", ".codex/AGENTS.md"),
    ("~/.claude-config/skills/", "~/.codex/skills/"),
    ("~/.claude-config/skills", "~/.codex/skills"),
    ("~/.claude/skills/", "~/.codex/skills/"),
    ("~/.claude/skills", "~/.codex/skills"),
    (".claude/skills/", ".codex/skills/"),
    (".claude/skills", ".codex/skills"),
    ("CLAUDE.md", "AGENTS.md"),
)

REGEX_PATH_REWRITES = (
    (r"(?<![A-Za-z0-9_-])~\/\.claude(?![A-Za-z0-9_-])", "~/.codex"),
    (r"(?<![A-Za-z0-9_-])\.claude(?![A-Za-z0-9_-])", ".codex"),
)

TOOL_MAPPINGS = {
    "Read": "Use Codex file reads or shell commands such as `Get-Content` and `rg`.",
    "Write": "Use `apply_patch` for manual edits or a generator script when appropriate.",
    "Edit": "Use `apply_patch` for manual edits.",
    "Glob": "Use `rg --files` or equivalent shell file discovery.",
    "Grep": "Use `rg` or equivalent text search.",
    "Bash": "Use the shell tool available in the Codex environment.",
    "Skill": "Open the referenced `SKILL.md` and follow it.",
    "ToolSearch": "Use Codex `tool_search` when connector tools are needed.",
    "AskUserQuestion": "Ask the user directly, or use `request_user_input` when that mode is available.",
    "WebSearch": "Use the web search tool when freshness or source verification matters.",
    "WebFetch": "Use web open/search or a shell fetch command such as `curl` when appropriate.",
    "TaskCreate": "Use `update_plan` for plan/task tracking.",
    "TaskUpdate": "Use `update_plan` for plan/task tracking.",
    "TaskList": "Use `update_plan` for plan/task tracking.",
    "TaskGet": "Use `update_plan` for plan/task tracking.",
    "TeamCreate": "Use `spawn_agent` for sub-agents when explicitly appropriate.",
    "SendMessage": "Use `send_input` for an existing sub-agent.",
    "CronCreate": "Use Codex automations only when the user explicitly asks for recurring work.",
    "EnterPlanMode": "There is no direct Codex equivalent; keep planning in the main thread.",
    "ExitPlanMode": "There is no direct Codex equivalent; keep planning in the main thread.",
}

SUBAGENT_MAPPINGS = {
    "general-purpose": "Use the default Codex agent type.",
    "Explore": "Use an explorer sub-agent for bounded codebase questions.",
    "Plan": "Plan in the parent thread or spawn a planning-only agent if needed.",
}

MANUAL_REVIEW_PATTERNS = (
    ("context: fork", "Claude context forking was detected and may need manual adaptation."),
    ("fork_context", "Fork-context behavior was detected and may need manual adaptation."),
    ("hooks", "Hook-specific behavior was detected and may need manual adaptation."),
    ("approval", "Approval-policy language was detected and should be reviewed for Codex."),
    ("permissions", "Permission-policy language was detected and should be reviewed for Codex."),
)

TREE_IGNORE_PATTERNS = (
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
)


@dataclass
class SourceEntry:
    source_path: Path
    source_type: str
    instruction_path: Path | None = None


@dataclass
class PortedSkill:
    name: str
    source_type: str
    source_path: str
    output_path: str
    path_rewrites: int
    detected_tools: list[str]
    detected_subagents: list[str]
    preserved_frontmatter_keys: list[str]
    manual_review_items: list[str]
    primary_instruction_file: str
    companion_docs: list[str] = field(default_factory=list)


def split_frontmatter(text: str) -> tuple[str | None, str]:
    if not text.startswith("---"):
        return None, text
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.DOTALL)
    if not match:
        return None, text
    return match.group(1), match.group(2)


def parse_frontmatter(block: str | None) -> dict:
    if not block:
        return {}
    if yaml is not None:
        try:
            parsed = yaml.safe_load(block)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    parsed: dict[str, object] = {}
    for line in block.splitlines():
        if not line or line.startswith((" ", "\t")) or ":" not in line:
            continue
        key, value = line.split(":", 1)
        parsed[key.strip()] = strip_quotes(value.strip())
    return parsed


def strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def slugify(value: str) -> str:
    normalized = value.strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized)
    normalized = re.sub(r"-{2,}", "-", normalized).strip("-")
    return normalized or "ported-skill"


def title_case(name: str) -> str:
    return " ".join(part.capitalize() for part in name.split("-"))


def yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def rewrite_paths(text: str) -> tuple[str, int]:
    updated = text
    replacements = 0
    for old, new in PATH_REWRITES:
        count = updated.count(old)
        if count:
            updated = updated.replace(old, new)
            replacements += count
    for pattern, replacement in REGEX_PATH_REWRITES:
        updated, count = re.subn(pattern, replacement, updated)
        replacements += count
    return updated, replacements


def detect_tokens(text: str, candidates: dict[str, str]) -> list[str]:
    found: list[str] = []
    for token in candidates:
        pattern = rf"(?<![A-Za-z0-9_-]){re.escape(token)}(?![A-Za-z0-9_-])"
        if re.search(pattern, text):
            found.append(token)
    return found


def detect_manual_review_items(
    raw_frontmatter: str | None,
    body: str,
    parsed_frontmatter: dict,
    source_type: str,
) -> list[str]:
    items: list[str] = []
    searchable = "\n".join(filter(None, [raw_frontmatter or "", body]))
    for needle, note in MANUAL_REVIEW_PATTERNS:
        if needle in searchable:
            items.append(note)

    preserved_keys = sorted(set(parsed_frontmatter.keys()) - {"name", "description"})
    if preserved_keys:
        items.append(
            "Non-standard frontmatter keys were preserved in the migration report for manual review."
        )
    if source_type in {"claude-repo", "library-claude-repo"}:
        items.append(
            "Repository-level CLAUDE/AGENTS instructions were ported as a single Codex skill and may need manual decomposition for finer-grained discovery."
        )
    return dedupe(items)


def dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def copy_tree(source: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination, onerror=handle_remove_readonly)
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns(*TREE_IGNORE_PATTERNS))


def handle_remove_readonly(func, path, exc_info) -> None:
    try:
        os.chmod(path, stat.S_IWRITE)
    except OSError:
        pass
    func(path)


def rewrite_auxiliary_files(skill_dir: Path) -> int:
    rewrites = 0
    for path in skill_dir.rglob("*"):
        if not path.is_file():
            continue
        if path.name == "SKILL.md":
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        updated, count = rewrite_paths(content)
        if count:
            path.write_text(updated, encoding="utf-8")
            rewrites += count
    return rewrites


def discover_instruction_file(source: Path) -> Path | None:
    for name in ("CLAUDE.md", "AGENTS.md"):
        candidate = source / name
        if candidate.exists():
            return candidate
    return None


def collect_companion_docs(source_path: Path, instruction_path: Path) -> list[str]:
    if not source_path.is_dir():
        return []

    companion_docs: list[str] = []
    for child in sorted(source_path.iterdir()):
        if not child.is_file():
            continue
        if child == instruction_path:
            continue
        if child.suffix.lower() == ".md":
            companion_docs.append(child.name)
    return companion_docs


def derive_description(parsed_frontmatter: dict, body: str, name: str) -> str:
    raw_description = parsed_frontmatter.get("description")
    if isinstance(raw_description, str) and raw_description.strip():
        return raw_description.strip()

    for line in body.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return (
                f"Ported Claude Code skill '{name}'. Use when Codex needs the preserved workflow "
                "with Codex compatibility notes and migration diagnostics."
            )

    return (
        f"Ported Claude Code skill '{name}'. Use when Codex needs the preserved workflow "
        "with Codex compatibility notes and migration diagnostics."
    )


def discover_source_entries(source: Path) -> list[SourceEntry]:
    if (source / "SKILL.md").exists():
        return [
            SourceEntry(
                source_path=source,
                source_type="skill",
                instruction_path=source / "SKILL.md",
            )
        ]

    entries: list[SourceEntry] = []

    root_instruction = discover_instruction_file(source)
    if root_instruction is not None:
        entries.append(
            SourceEntry(
                source_path=source,
                source_type="claude-repo",
                instruction_path=root_instruction,
            )
        )

    skills_dir = source / "skills"
    if skills_dir.is_dir():
        for child in sorted(skills_dir.iterdir()):
            if child.is_dir() and (child / "SKILL.md").exists():
                entries.append(
                    SourceEntry(
                        source_path=child,
                        source_type="plugin-skill",
                        instruction_path=child / "SKILL.md",
                    )
                )

    agents_dir = source / "agents"
    if agents_dir.is_dir():
        for child in sorted(agents_dir.glob("*.md")):
            if child.stem.lower() == "readme":
                continue
            entries.append(SourceEntry(source_path=child, source_type="plugin-agent"))

    for child in sorted(source.iterdir()):
        if not child.is_dir():
            continue
        if (child / "SKILL.md").exists():
            entries.append(
                SourceEntry(
                    source_path=child,
                    source_type="library-skill",
                    instruction_path=child / "SKILL.md",
                )
            )
            continue
        child_instruction = discover_instruction_file(child)
        if child_instruction is not None:
            entries.append(
                SourceEntry(
                    source_path=child,
                    source_type="library-claude-repo",
                    instruction_path=child_instruction,
                )
            )

    if entries:
        return entries

    raise ValueError(
        f"No Claude Code skills, repository guides, or plugin agents found under {source}"
    )


def build_compatibility_section(
    detected_tools: list[str],
    detected_subagents: list[str],
    preserved_keys: list[str],
    manual_review_items: list[str],
    source_type: str,
    primary_instruction_name: str,
    companion_docs: list[str],
) -> str:
    lines = [
        "## Compatibility Layer",
        "",
        f"- Source type: `{source_type}`",
        f"- Primary instruction file: `{primary_instruction_name}`",
        "- Migration report: `references/codexport-report.md`",
    ]

    if companion_docs:
        joined = ", ".join(f"`{name}`" for name in companion_docs)
        lines.append(f"- Preserved companion docs: {joined}")

    if detected_tools:
        lines.append("- Claude-native tools detected:")
        for token in detected_tools:
            lines.append(f"  - `{token}` -> {TOOL_MAPPINGS[token]}")

    if detected_subagents:
        lines.append("- Claude-native sub-agents detected:")
        for token in detected_subagents:
            lines.append(f"  - `{token}` -> {SUBAGENT_MAPPINGS[token]}")

    if preserved_keys:
        joined = ", ".join(f"`{key}`" for key in preserved_keys)
        lines.append(f"- Preserved non-standard frontmatter keys in report: {joined}")

    if manual_review_items:
        lines.append("- Manual review items:")
        for item in manual_review_items:
            lines.append(f"  - {item}")

    lines.extend(
        [
            "",
            "## Ported Claude Instructions",
            "",
            "The body below is preserved as closely as possible, with only safe path rewrites applied.",
            "",
            "---",
            "",
        ]
    )
    return "\n".join(lines)


def build_skill_markdown(
    name: str,
    description: str,
    body: str,
    compatibility_section: str,
) -> str:
    title = title_case(name)
    body = body.strip()
    return (
        f"---\n"
        f"name: {name}\n"
        f"description: {yaml_quote(description)}\n"
        f"---\n\n"
        f"# {title}\n\n"
        f"## Overview\n\n"
        f"This skill was ported by Codexport for Codex. Read the compatibility layer first, "
        f"then follow the preserved instructions.\n\n"
        f"{compatibility_section}\n"
        f"{body}\n"
    )


def build_report(
    *,
    name: str,
    source_type: str,
    source_path: Path,
    instruction_path: Path,
    path_rewrites: int,
    detected_tools: list[str],
    detected_subagents: list[str],
    preserved_keys: list[str],
    manual_review_items: list[str],
    raw_frontmatter: str | None,
    companion_docs: list[str],
) -> str:
    lines = [
        f"# Codexport Report: {name}",
        "",
        f"- Source type: `{source_type}`",
        f"- Source path: `{source_path}`",
        f"- Primary instruction file: `{instruction_path}`",
        f"- Path rewrites applied: `{path_rewrites}`",
        "",
    ]

    if companion_docs:
        lines.extend(
            [
                "## Preserved Companion Docs",
                "",
            ]
        )
        for doc in companion_docs:
            lines.append(f"- `{doc}`")
        lines.append("")

    lines.extend(
        [
        "## Detected Claude Constructs",
        "",
        ]
    )

    if detected_tools:
        lines.append("### Tools")
        for token in detected_tools:
            lines.append(f"- `{token}` -> {TOOL_MAPPINGS[token]}")
        lines.append("")

    if detected_subagents:
        lines.append("### Sub-agents")
        for token in detected_subagents:
            lines.append(f"- `{token}` -> {SUBAGENT_MAPPINGS[token]}")
        lines.append("")

    if preserved_keys:
        lines.append("## Preserved Frontmatter Keys")
        for key in preserved_keys:
            lines.append(f"- `{key}`")
        lines.append("")

    if manual_review_items:
        lines.append("## Manual Review Items")
        for item in manual_review_items:
            lines.append(f"- {item}")
        lines.append("")

    if raw_frontmatter:
        lines.extend(
            [
                "## Original Frontmatter",
                "",
                "```yaml",
                raw_frontmatter.rstrip(),
                "```",
                "",
            ]
        )

    if source_type == "plugin-agent":
        lines.append("This skill was generated from a Claude plugin agent prompt.")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def port_skill_entry(entry: SourceEntry, output_root: Path) -> PortedSkill:
    if entry.source_type == "plugin-agent":
        instruction_path = entry.source_path
    else:
        instruction_path = entry.instruction_path or entry.source_path / "SKILL.md"

    raw_content = instruction_path.read_text(encoding="utf-8")
    raw_frontmatter, body = split_frontmatter(raw_content)
    parsed_frontmatter = parse_frontmatter(raw_frontmatter)

    source_name = parsed_frontmatter.get("name")
    if not isinstance(source_name, str) or not source_name.strip():
        source_name = entry.source_path.stem if entry.source_type == "plugin-agent" else entry.source_path.name
    name = slugify(source_name)
    description = derive_description(parsed_frontmatter, body, name)

    destination = output_root / name
    if entry.source_type == "plugin-agent":
        if destination.exists():
            shutil.rmtree(destination)
        destination.mkdir(parents=True)
    else:
        copy_tree(entry.source_path, destination)
        skill_md_path = destination / "SKILL.md"
        if skill_md_path.exists():
            skill_md_path.unlink()

    (destination / "references").mkdir(parents=True, exist_ok=True)

    auxiliary_rewrites = 0
    if entry.source_type != "plugin-agent":
        auxiliary_rewrites = rewrite_auxiliary_files(destination)

    rewritten_body, body_rewrites = rewrite_paths(body)
    searchable_text = "\n".join(filter(None, [raw_frontmatter or "", rewritten_body]))
    detected_tools = detect_tokens(searchable_text, TOOL_MAPPINGS)
    detected_subagents = detect_tokens(searchable_text, SUBAGENT_MAPPINGS)
    preserved_keys = sorted(set(parsed_frontmatter.keys()) - {"name", "description"})
    manual_review_items = detect_manual_review_items(
        raw_frontmatter,
        rewritten_body,
        parsed_frontmatter,
        entry.source_type,
    )
    companion_docs = collect_companion_docs(entry.source_path, instruction_path)

    compatibility_section = build_compatibility_section(
        detected_tools=detected_tools,
        detected_subagents=detected_subagents,
        preserved_keys=preserved_keys,
        manual_review_items=manual_review_items,
        source_type=entry.source_type,
        primary_instruction_name=instruction_path.name,
        companion_docs=companion_docs,
    )
    skill_markdown = build_skill_markdown(
        name=name,
        description=description,
        body=rewritten_body,
        compatibility_section=compatibility_section,
    )
    (destination / "SKILL.md").write_text(skill_markdown, encoding="utf-8")

    report = build_report(
        name=name,
        source_type=entry.source_type,
        source_path=entry.source_path,
        instruction_path=instruction_path,
        path_rewrites=auxiliary_rewrites + body_rewrites,
        detected_tools=detected_tools,
        detected_subagents=detected_subagents,
        preserved_keys=preserved_keys,
        manual_review_items=manual_review_items,
        raw_frontmatter=raw_frontmatter,
        companion_docs=companion_docs,
    )
    (destination / "references" / "codexport-report.md").write_text(report, encoding="utf-8")

    return PortedSkill(
        name=name,
        source_type=entry.source_type,
        source_path=str(entry.source_path),
        output_path=str(destination),
        path_rewrites=auxiliary_rewrites + body_rewrites,
        detected_tools=detected_tools,
        detected_subagents=detected_subagents,
        preserved_frontmatter_keys=preserved_keys,
        manual_review_items=manual_review_items,
        primary_instruction_file=str(instruction_path),
        companion_docs=companion_docs,
    )


def convert_source(source: str | Path, output: str | Path) -> dict:
    source_path = Path(source).resolve()
    output_path = Path(output).resolve()
    output_path.mkdir(parents=True, exist_ok=True)

    entries = discover_source_entries(source_path)
    ported = [port_skill_entry(entry, output_path) for entry in entries]
    manifest = {
        "source": str(source_path),
        "output": str(output_path),
        "ported_skills": [asdict(item) for item in ported],
    }
    (output_path / "codexport-manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert Claude Code skills into Codex-compatible skills with migration reports."
    )
    parser.add_argument("--source", required=True, help="Path to a Claude skill, library, or plugin repo")
    parser.add_argument("--output", required=True, help="Path where converted skills should be written")
    args = parser.parse_args(argv)

    manifest = convert_source(args.source, args.output)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
