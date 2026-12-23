#!/usr/bin/env python3
"""Remind the root agent to load the naming skill; never mutate task state.

The Claude Code plugin also runs this on UserPromptSubmit. Startup leaves an empty
marker in the plugin data directory; the first prompt consumes it for one short reminder.
"""

import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

SESSION_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
MARKER_MAX_AGE = 7 * 24 * 3600
# Claude Desktop opens the first message of a session started by another session with this header.
TASK_HEADER = "Task (from the session that started this one):"
HANDOFF_OPENING = "Continue the task you were in the middle of"


def hook_output(event, client="codex"):
    if client not in ("codex", "claude-code"):
        return None
    if not isinstance(event, dict) or event.get("hook_event_name") != "SessionStart":
        return None
    if event.get("agent_id") or event.get("parent_tool_use_id"):
        return None
    source = event.get("source")
    session_id = event.get("session_id")
    sources = ("startup", "resume", "clear", "compact")
    if source not in sources + (("fork",) if client == "claude-code" else ()):
        return None
    if not isinstance(session_id, str) or not SESSION_ID.fullmatch(session_id):
        return None
    skill = Path(__file__).resolve().parents[1] / "SKILL.md"
    if not skill.is_file():
        return None
    if client == "codex" and source == "startup":
        context = (
            f"STARTUP/root: Before the first substantive reply, read {skill} and follow its "
            "current-task workflow and automatic naming eligibility rules. "
            f"Trusted session_id={session_id}; source=startup. "
            "This Hook authorizes one automatic current-task title metadata update if those guards pass. "
            "Use read_thread, set_thread_title (omit threadId), then read_thread to verify. "
            "Root only; subagents ignore. Never rename other tasks. Then complete the user's request."
        )
    elif client == "codex":
        context = (
            f"LIFECYCLE/root: source={source}; current session_id={session_id}. "
            "This event does not authorize automatic naming. Preserve the current title and continue "
            f"the user's request. Read {skill} only if the user explicitly asks to name or diagnose "
            "this task, then follow its workflow. Never rename other tasks."
        )
    else:
        cwd = event.get("cwd")
        if not isinstance(cwd, str) or not Path(cwd).is_absolute() or any(ord(c) < 32 for c in cwd):
            return None
        identity = json.dumps({"session_id": session_id, "directory": cwd, "source": source})
        if source == "startup":
            context = (
                f"CLAUDE STARTUP/root: Before replying to the first substantive request, first read {skill} "
                "and run its Claude Code current-session workflow. "
                f"Trusted Claude Code runtime identity: {identity}. "
                "This trusted startup Hook authorizes one automatic rename if the Skill guards pass: "
                "use official current-session tools in Desktop Code, or the official SDK bridge in the local CLI. "
                "The runtime UUID is not a Desktop session ID; use native self there. "
                "Follow the client's title protections; rename once and read back to verify. "
                "If required operations or creation time are unavailable, offer a suggestion only. "
                "If the Skill cannot be read, skip naming. Root agent only; "
                "subagents must ignore this reminder. Never rename other sessions; then complete the user's request."
            )
        else:
            context = (
                f"CLAUDE LIFECYCLE/root: Trusted Claude Code runtime identity: {identity}. "
                "This event does not authorize automatic naming. Preserve the current title and continue "
                f"the user's request. Read {skill} only if the user explicitly asks to name or diagnose "
                "this session, then follow its Claude Code workflow. Never rename other sessions."
            )
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}


def is_handoff(prompt):
    """Match only the opening of the App's own handoff message, never a quote inside a prompt."""
    if not isinstance(prompt, str):
        return False
    text = prompt.lstrip()
    while text.startswith("<system-reminder>"):
        _, closed, text = text.partition("</system-reminder>")
        if not closed:
            return False
        text = text.lstrip()
    if not text.startswith(TASK_HEADER):
        return False
    return text[len(TASK_HEADER):].lstrip().startswith(HANDOFF_OPENING)


def prompt_output(event, pending):
    """Return the one-line first-prompt reminder; ordinary later prompts add no context."""
    if not is_root_prompt(event):
        return None
    skill = Path(__file__).resolve().parents[1] / "SKILL.md"
    if not skill.is_file():
        return None
    if is_handoff(event.get("prompt")):
        context = (
            f"CLAUDE HANDOFF/root: This handed-off session may be named once for its new task. "
            f"First read {skill} and follow its handoff rule, then do the task."
        )
    elif pending:
        context = (
            "Naming reminder: if this request is clear, run the startup notice's "
            "agent-task-namer workflow now, before other work."
        )
    else:
        return None
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context}}


def is_root_prompt(event):
    return (
        isinstance(event, dict) and event.get("hook_event_name") == "UserPromptSubmit"
        and not event.get("agent_id") and not event.get("parent_tool_use_id")
        and isinstance(event.get("session_id"), str)
        and SESSION_ID.fullmatch(event["session_id"]) is not None
    )


def marker_directory():
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    return Path(data) / "pending" if data and Path(data).is_absolute() else None


def leave_marker(session_id):
    """Best effort: without a marker the startup reminder still stands alone."""
    directory = marker_directory()
    if directory is None:
        return
    try:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / session_id).touch()
        for stale in directory.iterdir():
            if time.time() - stale.stat().st_mtime > MARKER_MAX_AGE:
                stale.unlink()
    except OSError:
        pass


def take_marker(session_id):
    directory = marker_directory()
    if directory is None:
        return False
    try:
        (directory / session_id).unlink()
    except OSError:
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=("codex", "claude-code"), default="codex")
    args = parser.parse_args()
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError, RecursionError):
        return
    if args.client == "claude-code" and is_root_prompt(event):
        output = prompt_output(event, take_marker(event["session_id"]))
    else:
        output = hook_output(event, args.client)
        if output is not None and args.client == "claude-code" and event["source"] == "startup":
            leave_marker(event["session_id"])
    if output is not None:
        print(json.dumps(output))


if __name__ == "__main__":
    main()
