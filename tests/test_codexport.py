import importlib.util
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
MODULE_PATH = REPO_ROOT / "skill" / "codexport" / "scripts" / "codexport.py"


def load_module():
    spec = importlib.util.spec_from_file_location("codexport_module", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class CodexportTests(unittest.TestCase):
    def test_converts_single_skill_with_report_and_path_rewrites(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source-skill"
            source.mkdir()
            (source / "scripts").mkdir()
            (source / "scripts" / "helper.py").write_text("print('helper')\n", encoding="utf-8")
            (source / "SKILL.md").write_text(
                textwrap.dedent(
                    """\
                    ---
                    name: sample-claude-skill
                    description: Port me
                    allowed-tools:
                      - Read
                      - Edit
                    metadata:
                      owner: anthropic
                    ---

                    # Sample Claude Skill

                    Use `Read`, `Edit`, and `AskUserQuestion`.
                    Check `CLAUDE.md`.
                    Read from `~/.claude/skills/helpers`.
                    """
                ),
                encoding="utf-8",
            )
            output = root / "converted"

            manifest = module.convert_source(source, output)

            self.assertEqual(len(manifest["ported_skills"]), 1)
            skill_dir = output / "sample-claude-skill"
            skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
            report = (skill_dir / "references" / "codexport-report.md").read_text(encoding="utf-8")

            self.assertTrue((skill_dir / "scripts" / "helper.py").exists())
            self.assertIn("Compatibility Layer", skill_md)
            self.assertIn("~/.codex/skills/helpers", skill_md)
            self.assertIn("AGENTS.md", skill_md)
            self.assertIn("AskUserQuestion", report)
            self.assertIn("allowed-tools", report)

    def test_rewrites_claude_agents_paths_to_codex_agents_paths(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source-skill"
            source.mkdir()
            (source / "SKILL.md").write_text(
                textwrap.dedent(
                    """\
                    ---
                    name: claude-agents-rewrite
                    description: Port AGENTS path references
                    ---

                    # Claude Agents Rewrite

                    Update `~/.claude/CLAUDE.md` and `.claude/CLAUDE.md`.
                    """
                ),
                encoding="utf-8",
            )
            output = root / "converted"

            module.convert_source(source, output)

            skill_md = (output / "claude-agents-rewrite" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("~/.codex/AGENTS.md", skill_md)
            self.assertIn(".codex/AGENTS.md", skill_md)
            self.assertNotIn("~/.claude/AGENTS.md", skill_md)
            self.assertNotIn(".claude/AGENTS.md", skill_md)

    def test_converts_skill_library_from_sibling_directories(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            library = root / "library"
            library.mkdir()
            for name in ("alpha-skill", "beta-skill"):
                skill_dir = library / name
                skill_dir.mkdir()
                (skill_dir / "SKILL.md").write_text(
                    textwrap.dedent(
                        f"""\
                        ---
                        name: {name}
                        description: {name} description
                        ---

                        # {name}
                        """
                    ),
                    encoding="utf-8",
                )

            output = root / "converted"
            manifest = module.convert_source(library, output)

            self.assertEqual({entry["name"] for entry in manifest["ported_skills"]}, {"alpha-skill", "beta-skill"})
            self.assertTrue((output / "alpha-skill" / "SKILL.md").exists())
            self.assertTrue((output / "beta-skill" / "SKILL.md").exists())

    def test_converts_plugin_agents_into_codex_skills(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            plugin = root / "plugin-repo"
            (plugin / "agents").mkdir(parents=True)
            (plugin / "skills").mkdir()
            (plugin / ".claude-plugin").mkdir()
            (plugin / ".claude-plugin" / "marketplace.json").write_text(
                '{"name":"demo-market","plugins":[]}',
                encoding="utf-8",
            )
            (plugin / "agents" / "reviewer.md").write_text(
                textwrap.dedent(
                    """\
                    ---
                    name: reviewer
                    description: Review code changes
                    ---

                    # Reviewer

                    Use `Read` and `TaskCreate`.
                    """
                ),
                encoding="utf-8",
            )

            output = root / "converted"
            manifest = module.convert_source(plugin, output)

            self.assertEqual(len(manifest["ported_skills"]), 1)
            agent_skill = output / "reviewer"
            self.assertTrue((agent_skill / "SKILL.md").exists())
            report = (agent_skill / "references" / "codexport-report.md").read_text(encoding="utf-8")
            self.assertIn("plugin agent", report.lower())
            self.assertIn("TaskCreate", report)

    def test_converts_root_claude_repo_with_non_python_assets(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "ios-simulator-skill"
            (source / "scripts").mkdir(parents=True)
            (source / "README.md").write_text("# iOS Simulator Skill\n", encoding="utf-8")
            (source / "scripts" / "setup.ps1").write_text(
                "Write-Host 'See ~/.claude/skills/helpers and ~/.claude/CLAUDE.md'\n"
                "$ClaudeDir = Join-Path $HomeDir '.claude'\n",
                encoding="utf-8",
            )
            (source / "CLAUDE.md").write_text(
                textwrap.dedent(
                    """\
                    # CLAUDE.md - Developer Guide

                    This repository provides a Claude-oriented entry guide.

                    Use `Read` and `Bash`.
                    Follow `~/.claude/CLAUDE.md`.
                    """
                ),
                encoding="utf-8",
            )

            output = root / "converted"
            manifest = module.convert_source(source, output)

            self.assertEqual(len(manifest["ported_skills"]), 1)
            skill_dir = output / "ios-simulator-skill"
            skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
            report = (skill_dir / "references" / "codexport-report.md").read_text(encoding="utf-8")
            setup_ps1 = (skill_dir / "scripts" / "setup.ps1").read_text(encoding="utf-8")

            self.assertTrue((skill_dir / "CLAUDE.md").exists())
            self.assertIn("Source type: `claude-repo`", skill_md)
            self.assertIn("~/.codex/AGENTS.md", skill_md)
            self.assertIn("Primary instruction file", report)
            self.assertIn("Repository-level CLAUDE/AGENTS instructions", report)
            self.assertIn("~/.codex/skills/helpers", setup_ps1)
            self.assertIn("~/.codex/AGENTS.md", setup_ps1)
            self.assertIn("'.codex'", setup_ps1)

    def test_converts_library_of_claude_repos_from_sibling_directories(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            library = root / "claude-library"
            library.mkdir()
            for name in ("alpha-repo", "beta-repo"):
                repo_dir = library / name
                repo_dir.mkdir()
                (repo_dir / "README.md").write_text(f"# {name}\n", encoding="utf-8")
                (repo_dir / "CLAUDE.md").write_text(
                    textwrap.dedent(
                        f"""\
                        # {name}

                        Use `Read`.
                        """
                    ),
                    encoding="utf-8",
                )

            output = root / "converted"
            manifest = module.convert_source(library, output)

            self.assertEqual(
                {entry["name"] for entry in manifest["ported_skills"]},
                {"alpha-repo", "beta-repo"},
            )
            self.assertTrue((output / "alpha-repo" / "SKILL.md").exists())
            self.assertTrue((output / "beta-repo" / "SKILL.md").exists())

    def test_reconverts_claude_repo_without_copying_git_metadata(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "repo-with-git"
            (source / ".git" / "objects" / "pack").mkdir(parents=True)
            (source / ".git" / "objects" / "pack" / "pack.idx").write_text("git-pack\n", encoding="utf-8")
            (source / "CLAUDE.md").write_text(
                textwrap.dedent(
                    """\
                    # Repo Guide

                    Use `Read`.
                    """
                ),
                encoding="utf-8",
            )

            output = root / "converted"

            module.convert_source(source, output)
            generated_repo = output / "repo-with-git"
            self.assertFalse((generated_repo / ".git").exists())

            module.convert_source(source, output)
            self.assertTrue((generated_repo / "SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
