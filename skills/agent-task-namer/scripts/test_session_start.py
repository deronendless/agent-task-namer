"""Run with python3 test_session_start.py. No live client tools are invoked."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


SCRIPT = Path(__file__).with_name("session_start.py").resolve()


class SessionStartTest(unittest.TestCase):
    def run_hook(self, event, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], input=event, text=True,
            capture_output=True, check=True,
        )

    def test_lifecycle_payload(self):
        for source in ("startup", "resume", "clear", "compact"):
            with self.subTest(source=source):
                result = self.run_hook(json.dumps({
                    "hook_event_name": "SessionStart", "source": source,
                    "session_id": "thr_123", "transcript_path": "private-transcript-path",
                }))
                output = json.loads(result.stdout)["hookSpecificOutput"]
                self.assertEqual(output["hookEventName"], "SessionStart")
                self.assertIn("thr_123", output["additionalContext"])
                self.assertIn(str(SCRIPT.parent.parent / "SKILL.md"), output["additionalContext"])
                self.assertNotIn("private-transcript-path", result.stdout)
                self.assertEqual(result.stderr, "")

    def test_codex_startup_is_actionable_and_other_sources_preserve_title(self):
        skill = str(SCRIPT.parent.parent / "SKILL.md")
        event = {"hook_event_name": "SessionStart", "session_id": "thr_123"}
        event["source"] = "startup"
        context = json.loads(self.run_hook(json.dumps(event)).stdout)["hookSpecificOutput"]["additionalContext"]
        # Protocol wiring only; naming decisions are evaluated with blind cases.
        for phrase in ("STARTUP/root", skill, "session_id=thr_123", "source=startup",
                       "automatic naming eligibility", "read_thread", "set_thread_title",
                       "omit threadId", "Root only", "subagents ignore"):
            self.assertIn(phrase, context)
        self.assertLess(context.index(skill), context.index("set_thread_title"))
        self.assertLess(len(context), 800)

        for source in ("resume", "clear", "compact"):
            with self.subTest(source=source):
                event["source"] = source
                context = json.loads(self.run_hook(json.dumps(event)).stdout)["hookSpecificOutput"]["additionalContext"]
                self.assertIn(f"source={source}", context)
                self.assertIn("does not authorize automatic naming", context)
                self.assertIn("Preserve the current title", context)
                self.assertNotIn("set_thread_title", context)
                self.assertNotIn("automatic task-title metadata update", context)
                self.assertNotIn("project files or content", context)
                self.assertLess(len(context), 1200)

    def test_irrelevant_or_invalid_input_is_nonblocking(self):
        for payload in ("bad json", "null", "[]", "{}", json.dumps({
            "hook_event_name": "SubagentStart", "source": "startup", "session_id": "thr_123",
        }), json.dumps({
            "hook_event_name": "SessionStart", "source": "startup", "session_id": "bad\ncontext",
        })):
            with self.subTest(payload=payload):
                self.assertEqual(self.run_hook(payload).stdout, "")

    def test_excessive_json_depth_is_nonblocking(self):
        payload = "[" * 2000 + "]" * 2000
        for args in ((), ("--client", "claude-code")):
            with self.subTest(args=args):
                result = self.run_hook(payload, *args)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "")

    def test_unicode_install_path_with_ascii_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = (Path(tmp) / "中文 skill").resolve()
            (skill / "scripts").mkdir(parents=True)
            (skill / "SKILL.md").write_text("Test skill", encoding="utf-8")
            script = skill / "scripts" / SCRIPT.name
            shutil.copyfile(SCRIPT, script)
            event = {"hook_event_name": "SessionStart", "source": "startup",
                     "session_id": "abc123", "cwd": str(skill)}
            for args in ((), ("--client", "claude-code")):
                with self.subTest(args=args):
                    result = subprocess.run(
                        [sys.executable, str(script), *args], input=json.dumps(event),
                        text=True, capture_output=True, check=True,
                        env={**os.environ, "PYTHONIOENCODING": "ascii"},
                    )
                    output = json.loads(result.stdout)["hookSpecificOutput"]
                    self.assertIn(str(skill / "SKILL.md"), output["additionalContext"])
                    self.assertEqual(result.stderr, "")

    def test_claude_and_subagent_routing(self):
        event = {"hook_event_name": "SessionStart", "source": "startup",
                 "session_id": "abc123", "cwd": str(SCRIPT.parent),
                 "agent_type": "custom-main-agent"}
        context = json.loads(self.run_hook(json.dumps(event), "--client", "claude-code").stdout)["hookSpecificOutput"]["additionalContext"]
        for phrase in ("CLAUDE STARTUP/root", f"first read {SCRIPT.parent.parent / 'SKILL.md'}",
                       '"session_id": "abc123"', "official SDK bridge", "rename once",
                       "read back to verify", "If the Skill cannot be read, skip naming",
                       "Root agent only", "subagents must ignore this reminder"):
            self.assertIn(phrase, context)
        self.assertNotIn("set_thread_title", context)
        self.assertLess(len(context), 1200)
        for source in ("startup", "resume", "clear", "compact", "fork"):
            event["source"] = source
            result = self.run_hook(json.dumps(event), "--client", "claude-code")
            context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
            identity_text = context.split("Trusted Claude Code runtime identity: ", 1)[1]
            identity, _ = json.JSONDecoder().raw_decode(identity_text)
            self.assertEqual(identity, {"session_id": event["session_id"],
                                        "directory": event["cwd"], "source": source})
            self.assertNotIn("set_thread_title", context)
            if source != "startup":
                self.assertIn("does not authorize automatic naming", context)
                self.assertIn("Preserve the current title", context)
                self.assertNotIn("rename once", context)
                self.assertNotIn("authorizes one automatic rename", context)
            self.assertLess(len(context), 1200)
        event["source"] = "startup"
        for field in ("agent_id", "parent_tool_use_id"):
            for args in ((), ("--client", "claude-code")):
                self.assertEqual(self.run_hook(json.dumps({**event, field: "child"}), *args).stdout, "")
        self.assertEqual(self.run_hook(json.dumps({**event, "cwd": "relative"}), "--client", "claude-code").stdout, "")
        result = subprocess.run([sys.executable, str(SCRIPT), "--client", "unknown"],
                                input=json.dumps(event), text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


class PromptReminderTest(unittest.TestCase):
    HEADER = "Task (from the session that started this one):\n"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data = Path(temporary.name) / "plugin data"
        self.pending = self.data / "pending"

    def run_hook(self, *args, data=True, **event):
        env = {key: value for key, value in os.environ.items() if key != "CLAUDE_PLUGIN_DATA"}
        if data:
            env["CLAUDE_PLUGIN_DATA"] = str(self.data)
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *(args or ("--client", "claude-code"))],
            input=json.dumps({"session_id": "abc123", "cwd": str(SCRIPT.parent), **event}),
            text=True, capture_output=True, check=True, env=env,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout else None

    def start(self, source="startup", **kwargs):
        return self.run_hook(hook_event_name="SessionStart", source=source, **kwargs)

    def prompt(self, text="修复登录报错", **kwargs):
        return self.run_hook(hook_event_name="UserPromptSubmit", prompt=text, **kwargs)

    def test_first_prompt_reminds_exactly_once_and_stays_short(self):
        self.start()
        self.assertIsNone(self.prompt(session_id="other"))
        self.assertIsNone(self.prompt(agent_id="child"))
        output = self.prompt()
        self.assertEqual(output["hookEventName"], "UserPromptSubmit")
        self.assertIn("agent-task-namer", output["additionalContext"])
        self.assertLess(len(output["additionalContext"]), 160)
        self.assertNotIn("修复登录报错", output["additionalContext"])
        self.assertEqual(list(self.pending.iterdir()), [])
        self.assertIsNone(self.prompt())

    def test_other_lifecycle_events_leave_no_marker(self):
        for source in ("resume", "clear", "compact", "fork"):
            with self.subTest(source=source):
                self.start(source)
                self.assertIsNone(self.prompt())
        self.assertFalse(self.pending.exists())

    def test_handoff_is_recognized_only_as_the_opening_of_the_message(self):
        handoff = self.HEADER + "Continue the task you were in the middle of in this conversation."
        self.start("fork")
        for text in (handoff, "<system-reminder>\nnotes\n</system-reminder>\n\n" + handoff):
            context = self.prompt(text)["additionalContext"]
            self.assertTrue(context.startswith("CLAUDE HANDOFF/root"))
            self.assertIn(str(SCRIPT.parent.parent / "SKILL.md"), context)
        for text in ("看看这段：\n" + handoff, self.HEADER + "Background: other work",
                     "<system-reminder>" + handoff, None):
            with self.subTest(text=text):
                self.assertIsNone(self.prompt(text))

    def test_missing_or_unusable_data_directory_is_nonblocking(self):
        self.assertIsNotNone(self.start(data=False))
        self.assertIsNone(self.prompt(data=False))
        self.data.write_text("not a directory", encoding="utf-8")
        self.assertIsNotNone(self.start())
        self.assertIsNone(self.prompt())

    def test_stale_markers_are_removed(self):
        self.pending.mkdir(parents=True)
        for name, age in (("old", 8), ("recent", 1)):
            (self.pending / name).touch()
            stamp = time.time() - age * 24 * 3600
            os.utime(self.pending / name, (stamp, stamp))
        self.start()
        self.assertEqual({path.name for path in self.pending.iterdir()}, {"recent", "abc123"})

    def test_codex_ignores_prompt_events_and_writes_no_marker(self):
        self.assertIsNotNone(self.run_hook("--client", "codex", hook_event_name="SessionStart", source="startup"))
        self.assertIsNone(self.run_hook("--client", "codex", hook_event_name="UserPromptSubmit", prompt="x"))
        self.assertFalse(self.pending.exists())


if __name__ == "__main__":
    unittest.main()
