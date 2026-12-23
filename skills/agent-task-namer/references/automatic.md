# Automatic naming: setup and maintenance

Read this only when the user requests installing, enabling, changing, or removing automatic naming, or when a diagnosis needs configuration details. For “installed but not naming” reports, start with [troubleshooting.md](troubleshooting.md). Routine renaming does not require hook configuration.

## How it works

Installing the skill alone provides explicit invocation and matching by its description. For Codex and Claude Code's `SessionStart` event, bundled with both plugins or configured by hand, `scripts/session_start.py` emits `hookSpecificOutput.additionalContext` to remind the main agent to read this skill. It does not call a model, read conversation transcripts, rename tasks, or save state, apart from the Claude plugin's [first-prompt marker](#first-prompt-reminder). No arguments retain the original Codex behavior; `--client claude-code` selects Claude Code. Unknown clients fail without emitting a reminder. Subagent events and identities are skipped; a custom main-agent `agent_type` alone is not a subagent identity.

The Hook carries the trusted identity, lifecycle event, and scope of the reminder. Naming eligibility is maintained in [the main Skill](../SKILL.md#automatic-naming-eligibility); the Hook does not decide newness, language, date, user-title protection, or no-change scope. Lifecycle events are not creation timestamps. The skill selects the [client workflow](clients.md).

## Codex plugin installation

This public GitHub repository includes `.agents/plugins/marketplace.json` and can be added to Codex as a repository marketplace. Add it and install the plugin with:

```sh
codex plugin marketplace add deronendless/agent-task-namer
codex plugin add agent-task-namer@agent-task-namer
```

Restart Codex, then review and trust the bundled Hook from the plugin detail page. This repository marketplace is separate from publication in OpenAI's universal Plugins Directory.

Codex discovers the enabled plugin's bundled hook automatically. `.codex-plugin/plugin.json` declares it explicitly as `./hooks/codex.json` instead of relying on the default `hooks/hooks.json` location, because Claude Code also loads that default file from the same repository. Upgrading an installed plugin from a release that still used `hooks/hooks.json` changes the hook definition's location, so Codex may ask the user to review and trust the hook again. Users do not need to add it to their own `hooks.json` or `config.toml`. The local host must provide `python3` on `PATH`; the plugin does not bundle a Python runtime. Plugin commands resolve packaged files through `PLUGIN_ROOT`, which Codex supplies for the installed plugin; do not replace it with an author's machine-specific path.

Installation does not grant hook trust. In the desktop app's plugin detail page, review the hook and choose **Trust all** to trust this plugin's pending hooks in one operation. **Review** opens the hook details. The CLI equivalent is `/hooks`. After the current definition is trusted and enabled, subsequent new tasks require no per-session setup. A changed definition may require review again. See the official [plugin hook trust rules](https://developers.openai.com/plugins/build/plugins#bundled-mcp-servers-and-lifecycle-hooks).

When migrating from a standalone Skill hook, inspect the active hook sources and disable or remove only the previous `agent-task-namer` naming-hook entry before enabling the plugin hook. Codex merges hooks from different sources, so leaving both active produces duplicate reminders. Preserve unrelated hooks and settings. Do not register the plugin hook again in user configuration.

To disable automatic naming while retaining on-demand naming, disable this plugin's naming hook in the app's Hooks settings or CLI `/hooks`. Disabling the entire plugin also removes its skill from use. Verify activation in a dedicated new task after the normal trust flow; installation or saved configuration alone is not verification.

To refresh the repository catalog, run `codex plugin marketplace upgrade agent-task-namer`, then update or reinstall the plugin through Codex. A changed Hook definition may require trust review again.

## Codex standalone Skill configuration

Install the repository's `skills/agent-task-namer/` directory as the standalone skill. It contains `SKILL.md`, `agents/`, `references/`, and `scripts/`; it needs no files from the plugin root. The installed directory remains `~/.codex/skills/agent-task-namer/` (or the skill directory selected by the user's installer).

Existing standalone installations copied from the former repository-root layout keep the same installed `SKILL.md` and `scripts/session_start.py` paths, so their hook commands need no change. For new installs or updates, copy the contents of `skills/agent-task-namer/`, not the whole repository. If a skill symlink or hook command points directly into a Git checkout, update that path to the checkout's `skills/agent-task-namer/` directory; changed hook commands require the normal trust review. Preserve local customizations when updating.

The hook can be configured in `$CODEX_HOME/hooks.json` (usually `~/.codex/hooks.json`) or the corresponding `config.toml`. Inspect existing definitions before adding it, preserve other hooks, and avoid registering this script more than once. Hooks from multiple sources are merged for execution; do not install by overwriting the entire configuration file.

The example below shows the configuration structure. During installation, replace the path with the actual absolute path on the user's machine, use a verified Python 3 interpreter, and quote paths containing spaces correctly:

```json
{
  "hooks": {
    "SessionStart": [{
      "matcher": "^(startup|resume|clear|compact)$",
      "hooks": [{
        "type": "command",
        "command": "python3 /absolute/path/agent-task-namer/scripts/session_start.py",
        "timeout": 3,
        "additionalContextLimit": 600
      }]
    }]
  }
}
```

Unmanaged hooks must be reviewed and trusted by the user through the desktop app's Hooks settings or `/hooks` in the Codex CLI. New or changed hook definitions will not run until trusted. Do not edit trust records, use trust-bypass arguments, or claim that saving configuration means activation succeeded. These rules apply to both standalone and plugin-bundled hooks. If hooks are disabled in the current environment, explain that state first and follow the user's choice about enabling them.

To disable automatic naming, disable this hook in the app's Hooks settings or CLI `/hooks`, or remove only its configuration entry. The skill remains available on demand. No scheduled tasks, background services, or direct changes to the Codex database are needed.

## Claude Code plugin installation

This public GitHub repository also includes `.claude-plugin/marketplace.json`, so it can be added to Claude Code as a plugin marketplace. In a Claude Code terminal session, run:

```text
/plugin marketplace add deronendless/agent-task-namer
/plugin install agent-task-namer@agent-task-namer
```

The install command opens the plugin's details, which list one skill and two hooks, `SessionStart` and `UserPromptSubmit`. Review them, then choose the user, project, or local scope. The marketplace entry publishes the repository root as the plugin, so `.claude-plugin/plugin.json` sits beside the marketplace file and names `./skills/` and `./hooks/claude-code.json` explicitly; Claude Code copies the whole root into its plugin cache during installation. The same shared `scripts/session_start.py` runs with `--client claude-code`.

Claude Code loads the enabled plugin's bundled `hooks/claude-code.json` automatically. Users do not add it to `settings.json`. The Codex plugin's hook is `hooks/codex.json`, declared by `.codex-plugin/plugin.json`; the repository deliberately has no `hooks/hooks.json`, which Claude Code would load alongside the Claude hook. The hook command resolves packaged files through `${CLAUDE_PLUGIN_ROOT}`, which Claude Code supplies for the installed plugin; do not replace it with an author's machine-specific path. The local host must provide `python3` on `PATH`; the plugin does not bundle a Python runtime. Claude Code has no separate hook trust step for plugins: installing the plugin at a scope is the review and trust decision, so inspect the details pane and `hooks/claude-code.json` before installing. Project-scope plugins additionally follow workspace trust.

### First-prompt reminder

The agent can skip the startup reminder when it goes straight to work, so the plugin also runs the script on `UserPromptSubmit`. At `startup` it creates an empty file named after the session ID in `${CLAUDE_PLUGIN_DATA}/pending/`; the first prompt deletes it and adds one short sentence. Later prompts add no context. Markers older than seven days are removed at the next startup. If the directory is unavailable, only the startup reminder runs. This improves the odds of naming but cannot guarantee it.

A session handed off by Claude Desktop inherits its conversation, so startup naming does not apply. The hook recognizes the fixed opening of the App's handoff message and allows one rename for the new task. That wording is not a documented interface: if the App changes it, handed-off sessions keep their titles. Prompts are only compared with this opening, never stored. The standalone configuration below does not include either reminder.

Plugin skills carry the plugin prefix: invoke the skill as `/agent-task-namer:agent-task-namer`. Description matching works as before. Plugins installed for the user are shared between the terminal and Claude Desktop's local Code sessions; the Desktop plugin browser is under **+ › Plugins**.

Do not run the plugin hook and a standalone `SessionStart` hook for this skill at the same time. Claude Code merges plugin hooks with user and project hooks, so both would fire on every new session and the agent would receive two reminders. When migrating from the [standalone configuration](#claude-sessionstart-hook), inspect the active `hooks.SessionStart` entries in `~/.claude/settings.json` and project settings, and remove only the previous `agent-task-namer` naming-hook entry before installing the plugin. Preserve unrelated hooks and settings. A standalone copy under `~/.claude/skills/agent-task-namer/` can stay for `/agent-task-namer` invocation, but keep only one hook source.

To disable automatic naming while retaining on-demand naming, disable the plugin in `/plugin` or with `claude plugin disable agent-task-namer@agent-task-namer`; that also removes its skill from use until re-enabled. To receive a new release, run `/plugin marketplace update agent-task-namer` and then update the plugin from the **Installed** tab; the plugin version follows `.claude-plugin/plugin.json`. Verify activation in a dedicated new session; installation alone is not verification.

## Claude Code local installation

Use this when the plugin marketplace is unavailable. Install the repository's `skills/agent-task-namer/` directory at `~/.claude/skills/agent-task-namer/`. The installed directory contains `SKILL.md` and `scripts/` directly, without an extra nested `skills/` directory. Existing standalone copies retain their script paths; symlinks into the old repository root must point to the new skill directory. Preserve any existing files and compare them before updating; do not overwrite external changes. Use `agent-task-namer` for the repository and skill directory, and `/agent-task-namer` for Claude invocation.

### Desktop Code

For local sessions in the Desktop app's **Code** tab, use the [native current-session tools](claude-desktop.md). No SDK environment is required. The Desktop app ships its own Claude Code runtime, so the terminal's `claude --version` does not establish Desktop capabilities. Check the tools exposed in the actual session. Desktop local sessions load `~/.claude/skills/` and share hook settings with the CLI; see the official [Desktop shared configuration](https://code.claude.com/docs/en/desktop#shared-configuration).

For automatic naming, install the [Claude Code plugin](#claude-code-plugin-installation) or configure the [SessionStart hook below](#claude-sessionstart-hook), not both. Installing the Codex plugin does not install a Claude Skill or register a Claude hook; the Claude Code plugin does. A terminal SDK rename does not update the Desktop sidebar reliably; do not use it as a fallback for missing Desktop tools.

## Claude Code local CLI setup

Only the Claude bridge needs the optional official SDK. Use a Python 3.10+ interpreter to create a virtual environment outside the skill and repository:

```sh
python3 -m venv "$HOME/.local/share/agent-task-namer/venv"
"$HOME/.local/share/agent-task-namer/venv/bin/python" -m pip install -r "$HOME/.claude/skills/agent-task-namer/scripts/requirements-claude.txt"
```

Replace `python3` with the path to a Python 3.10+ interpreter if needed. The requirements file pins the SDK version. Codex and suggestion mode need no SDK. The bridge uses only local session helpers, never starts another model, and does not need an API key of its own. Do not install into system Python or bundle the virtual environment in the skill. For another virtual-environment location, use that interpreter explicitly when calling the bridge.

Check `claude --version` and the documented capabilities of the actual executable. If required skill identity substitution or session metadata is missing, follow the user's upgrade preference and the [official setup instructions](https://code.claude.com/docs/en/setup) for their existing installation channel. Test stable versions before changing claims of support; do not guess a minimum version from the SDK version.

## Claude SessionStart hook

This manual configuration is for the standalone Skill. The [Claude Code plugin](#claude-code-plugin-installation) bundles the same hook, so skip this section when the plugin is installed. First use a dedicated test project: put the hook in that project's `.claude/settings.local.json`, or pass a settings file to the CLI with `claude --settings /absolute/path/test-settings.json`. Review the workspace through Claude's normal trust flow. After testing, merge only the entry below into `~/.claude/settings.json`, preserving other settings and hooks. Remove the same naming-hook entry from the test project's settings, or stop passing the temporary CLI settings file, so both sources do not run it. Replace the interpreter and script paths with verified absolute paths and quote paths with spaces:

```json
{
  "hooks": {
    "SessionStart": [{
      "matcher": "^(startup|resume|clear|compact|fork)$",
      "hooks": [{
        "type": "command",
        "command": "python3 /absolute/path/agent-task-namer/scripts/session_start.py --client claude-code",
        "timeout": 3
      }]
    }]
  }
}
```

Claude workspace trust and Codex hook trust are separate. Do not copy Codex's `additionalContextLimit` or edit trust records. Do not use noninteractive execution to bypass a pending trust decision. Saving configuration is not proof the reminder ran. The hook supplies the runtime session ID and directory; the main agent must inspect the current session through the appropriate client workflow before naming. Desktop uses its native `self` selector and Desktop metadata, while the CLI bridge uses the trusted runtime UUID. Both preserve known user-chosen titles. The CLI bridge additionally preserves any non-null SDK `custom_title`: that field can contain a user-set or AI-generated title, so it cannot establish origin and may cause an otherwise new session to be skipped. Do not remove that guard to force activation.

If the selected client's required tools or CLI SDK are missing, its identity is inconsistent, or the session is unreadable, use suggestion mode. A `conflict` requires a fresh read and reassessment; an unverified write requires a read before any targeted retry. Never fix these conditions by editing private session files. Desktop Chat, Cowork, cloud sessions, and Claude batch/restore are outside this version's scope.

To disable, remove only this script's Claude hook entry. Keep unrelated hooks, the optional on-demand skill, user sessions, and Codex batch records.

## Verification

Follow the [acceptance checks](validation.md) for script tests and activation checks in dedicated tasks or sessions. Keep environment details and run results outside the repository; mark only observed capabilities as verified.

Official references: [Codex Skills](https://learn.chatgpt.com/docs/build-skills), [Codex Hooks](https://learn.chatgpt.com/docs/hooks), [Claude Skills](https://code.claude.com/docs/en/skills), [Claude Hooks](https://code.claude.com/docs/en/hooks).
