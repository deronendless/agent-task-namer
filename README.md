# Agent Task Namer

[简体中文](README.zh-CN.md)

Automatically add a type, creation date, and topic to task titles in Codex and Claude Desktop's local Code sessions, so you can find them in the sidebar.

![Task titles before and after naming with type, creation date, and topic](assets/readme/before-after-en.png)

*Illustrative comparison of the same tasks using consistent type, creation date, and topic.*

Each title follows the language of that task's main request. Dates use the task's creation day in Beijing time by default and stay the same when you continue chatting. Titles you explicitly chose are preserved.

## Get started in Codex

For **local tasks in Codex desktop**, with official task read and rename tools available. Automatic naming also requires **Python 3** and the one-time setup below.

Install the plugin by adding this public GitHub repository as a Codex repository marketplace. Run:

```sh
codex plugin marketplace add deronendless/agent-task-namer
codex plugin add agent-task-namer@agent-task-namer
```

Restart Codex. Open **Plugins**, select **Agent Task Namer**, review the bundled startup Hook, and choose **Trust all**.

If repository marketplaces are unavailable, install the standalone Skill by sending this to Codex:

```text
Install the agent-task-namer skill from https://github.com/deronendless/agent-task-namer/tree/v0.1.8/skills/agent-task-namer
```

After installation, try naming the current task:

```text
$agent-task-namer Rename this task using the standard format.
```

Your sidebar title should change to the format shown above. Already accurate titles are kept; without a reliable creation time, you get a type and topic draft instead of a guessed date.

## Name new tasks automatically

The plugin already includes the automatic-naming Hook, so it needs no separate Hook configuration after you trust it.

If you installed the standalone Skill, send:

```text
$agent-task-namer Enable automatic naming for new tasks.
```

Complete the client's initial hook trust prompt, then create a new local task and make a normal request, such as “Help me fix the login error.” Naming runs once that task's first substantive request is clear; opening an empty task does not name it. Continuing or resuming an existing task does not trigger a new automatic rename.

Do not enable both the plugin and standalone naming Hooks, because they would emit duplicate reminders. See [setup and migration](skills/agent-task-namer/references/automatic.md) when switching installation methods.

If naming does not work, send:

```text
$agent-task-namer Check why automatic task naming is not working.
```

See [troubleshooting](skills/agent-task-namer/references/troubleshooting.md) for checks and next steps.

## Get started in Claude Code

For **local sessions in Claude Desktop's Code tab**, which expose native current-session tools. Automatic naming also requires **Python 3**. The same plugin loads in the terminal CLI, where renaming remains experimental.

Add this public GitHub repository as a Claude Code plugin marketplace and install the plugin. In a Claude Code terminal session, run:

```text
/plugin marketplace add deronendless/agent-task-namer
/plugin install agent-task-namer@agent-task-namer
```

The details pane lists what the plugin adds: one skill and two hooks. `SessionStart` reminds Claude to name a new session, and `UserPromptSubmit` repeats that in one sentence with the first message only. Review them, then choose a scope. The bundled hooks need no entry in `settings.json` and run from the next session start. The terminal and Desktop's local Code sessions share user settings, so a plugin installed for your user in one is available in the other.

If repository marketplaces are unavailable, install the standalone Skill instead: copy `skills/agent-task-namer/` to `~/.claude/skills/agent-task-namer/`, then ask `/agent-task-namer` to enable automatic naming for new sessions. Do not combine the plugin with a standalone naming hook, or every new session gets two reminders; see [setup and migration](skills/agent-task-namer/references/automatic.md#claude-code-plugin-installation).

After installation, try naming the current session. Plugin skills carry the plugin prefix:

```text
/agent-task-namer:agent-task-namer Rename this session using the standard format.
```

The sidebar title should change to the format shown above. New sessions are named automatically once their first substantive request is clear.

## Scope and privacy

**Where automatic naming works**

| Environment | Support |
|---|---|
| Codex local tasks | Yes |
| Claude Desktop, local sessions in the Code tab | Yes |
| Claude Code terminal CLI | Experimental; needs the optional SDK |
| Claude chat on web, desktop or mobile, Cowork, and cloud sessions | No |

The hooks only remind the agent; the agent does the renaming. An occasional session can still keep its default title, in which case ask for a rename.

**What the hooks do**

| Hook | Client | When it runs | What it adds |
|---|---|---|---|
| `SessionStart` | Codex, Claude Code | A session starts, resumes, is cleared or compacted, or is forked (Claude Code only) | For a new session, a reminder to name it; otherwise, a note to keep the current title |
| `UserPromptSubmit` | Claude Code | Every message you send | One sentence with the first message of a new session, or a naming reminder when Claude Desktop hands a task to a new session; nothing for other messages |

**What happens to your data**

- Both hooks run one local Python script, [`session_start.py`](skills/agent-task-namer/scripts/session_start.py). It uses only the standard library and makes no network requests.
- The script receives your message from Claude Code but only checks whether it opens with Claude Desktop's handoff text. It does not save or log messages, and does not read conversation transcripts.
- In Claude Code it creates an empty file named after the session ID in the plugin's data directory. The first message deletes it; leftovers older than seven days are removed when another new session starts. The Codex hook stores nothing.
- To choose a title, the agent uses the conversation already in the session, through the client you are using. The plugin sends nothing to its author or any other service.

## More ways to use it

The plugin page offers three starters: **name this task**, **preview project titles**, and **diagnose automatic naming**. Preview does not apply changes.

- **Preview or organize Codex tasks:** ask `$agent-task-namer` to “Preview new titles without applying them” or “Organize the titles of all tasks in this project.” [Batch rename and restore](skills/agent-task-namer/references/batch.md).
- **Change the language:** ask “Translate this task's title into English, keeping the format.”
- **Claude Desktop, local Code sessions:** install the plugin above, or the standalone Skill, and ask for a rename or a diagnosis. Requires native current-session tools; the [Desktop setup](skills/agent-task-namer/references/automatic.md#desktop-code) needs no SDK.
- **Claude Code local CLI (experimental):** install the same plugin or Skill and [set up the optional SDK](skills/agent-task-namer/references/automatic.md#claude-code-local-cli-setup). CLI end-to-end validation is pending. Claude batch rename and restore are not included.
- **Other agents:** load the [Skill](skills/agent-task-namer/SKILL.md) and ask for a title suggestion. Direct renaming is not included.

## Validation

Run the offline checks from the repository root:

```sh
python3 -m unittest discover -s skills/agent-task-namer/scripts
python3 -m unittest discover -s hooks
python3 skills/agent-task-namer/scripts/eval_cases.py check
```

The structured cases cover naming eligibility, languages, dates, and readback failures. The hook tests also check both plugin packages, including every path the Claude Code plugin references. `check` validates case structure only. See [behavior evaluation](skills/agent-task-namer/references/validation.md) for blind simulated traces and separate live-client checks.

---

[Detailed rules](skills/agent-task-namer/SKILL.md) · [MIT License](LICENSE)

Community skill; not an official OpenAI or Anthropic product.
