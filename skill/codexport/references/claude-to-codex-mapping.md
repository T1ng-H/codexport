# Claude To Codex Mapping

Use this file when a migrated skill's report mentions Claude-native constructs and you need to judge whether the generated Codex compatibility layer is sufficient.

## Tool Mappings

| Claude construct | Codex direction |
|---|---|
| `Read` | Use Codex file reads or shell commands such as `Get-Content` and `rg` |
| `Write` | Use `apply_patch` for manual edits or a generator script when appropriate |
| `Edit` | Use `apply_patch` for manual edits |
| `Glob` | Use `rg --files` or equivalent shell discovery |
| `Grep` | Use `rg` for text search |
| `Bash` | Use the shell tool available in Codex |
| `Skill` | Open the referenced `SKILL.md` and follow it |
| `ToolSearch` | Use Codex `tool_search` when connector tools are needed |
| `AskUserQuestion` | Ask in-thread directly, or use `request_user_input` only when that mode exists |
| `WebSearch` | Use Codex web search when freshness or attribution matters |
| `WebFetch` | Use Codex web tools or a shell fetch command when appropriate |
| `TaskCreate` / `TaskUpdate` / `TaskList` / `TaskGet` | Use `update_plan` |
| `TeamCreate` | Use `spawn_agent` only when delegation is explicitly appropriate |
| `SendMessage` | Use `send_input` |
| `CronCreate` | Use Codex automations only when the user explicitly asks |
| `EnterPlanMode` / `ExitPlanMode` | No direct public equivalent; keep planning in the main thread |

## Sub-Agent Mappings

| Claude construct | Codex direction |
|---|---|
| `general-purpose` | Use the default agent type |
| `Explore` | Use an explorer sub-agent for bounded codebase questions |
| `Plan` | Plan in the parent thread or use a planning-only sub-agent deliberately |

## Safe Path Rewrites

Codexport applies these rewrites automatically:

- `~/.claude-config/skills` -> `~/.codex/skills`
- `~/.claude/skills` -> `~/.codex/skills`
- `.claude/skills` -> `.codex/skills`
- `~/.claude/CLAUDE.md` -> `~/.codex/AGENTS.md`
- `.claude/CLAUDE.md` -> `.codex/AGENTS.md`
- `CLAUDE.md` -> `AGENTS.md`

These rewrites are applied across UTF-8 text files, so shell scripts, PowerShell files, config files, and plain markdown docs can all be migrated together when they are text-readable.

## Manual Review Triggers

If a report mentions any of these, treat the migration as "ported but not fully verified":

- hook or hooks
- `context: fork`
- `fork_context`
- approval-policy or permissions-policy language
- repository-level `CLAUDE.md` instructions that act as a broad entry guide rather than a focused skill
- plugin runtime assumptions that rely on Claude-specific install flows

## Heuristic

Prefer preserving source intent over aggressively rewriting prose. If a Claude-specific term has execution implications, keep it visible in the report and add or patch an explicit Codex instruction instead of doing a risky blind substitution.
