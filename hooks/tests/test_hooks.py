"""Tests of the plugin hooks: each hook runs as Claude Code runs it (JSON on stdin, decision on stdout).

Plugin hooks fire for every tool call, also inside subagents; the role hooks act only when agent_type names
their subagent ("feature-harness:planner", or "planner" for a project agent).

Run: python3 -B -m unittest discover -s hooks/tests -q   (needs jq for the shell hooks)
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1] / "scripts"
PLUGIN = "feature-harness"


def run(hook, event, project=None, raw=None):
    env = dict(os.environ)
    if project:
        env["CLAUDE_PROJECT_DIR"] = str(project)
    result = subprocess.run([str(HOOKS / hook)], input=raw if raw is not None else json.dumps(event),
                            capture_output=True, text=True, env=env, timeout=20)
    denied = '"permissionDecision": "deny"' in result.stdout.replace('":"', '": "')
    return result.returncode, denied, result.stdout + result.stderr


def as_agent(event, agent):
    if agent:
        event["agent_id"] = "agent-test"
        event["agent_type"] = agent
    return event


def bash(command, cwd=".", agent=None):
    return as_agent({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}, agent)


def write(path, content="x", cwd=".", agent=None):
    return as_agent({"tool_name": "Write", "tool_input": {"file_path": str(path), "content": content},
                     "cwd": str(cwd)}, agent)


def edit(path, old, new, cwd=".", agent=None):
    return as_agent({"tool_name": "Edit", "tool_input": {"file_path": str(path), "old_string": old,
                                                         "new_string": new}, "cwd": str(cwd)}, agent)


class PlannerWriteScopeTest(unittest.TestCase):
    project = Path("/repo")

    def decide(self, rel, agent=f"{PLUGIN}:planner"):
        return run("planner-write-scope.sh", write(self.project / rel, agent=agent), self.project)

    def test_allows_specs_screen_contracts_and_feature_list(self):
        for rel in ("docs/specs/x.md", "docs/design/screens/home.design.md", "feature_list.json"):
            with self.subTest(rel=rel):
                self.assertEqual(self.decide(rel)[:2], (0, False))

    def test_denies_code_other_design_files_and_traversal(self):
        for rel in ("app/src/main/X.kt", "docs/design/screens/notes.md", "docs/specs/../../AGENTS.md", "DESIGN.md"):
            with self.subTest(rel=rel):
                self.assertTrue(self.decide(rel)[1])

    def test_project_agent_with_the_bare_name_is_also_scoped(self):
        self.assertTrue(self.decide("app/src/main/X.kt", agent="planner")[1])

    def test_main_session_and_other_agents_are_not_scoped(self):
        for agent in (None, f"{PLUGIN}:implementer", "Explore"):
            with self.subTest(agent=agent):
                self.assertEqual(self.decide("app/src/main/X.kt", agent=agent)[:2], (0, False))


class ReviewerBashScopeTest(unittest.TestCase):
    def decide(self, command, agent=f"{PLUGIN}:validator"):
        return run("reviewer-bash-scope.sh", bash(command, agent=agent))

    def test_allows_reading_and_comparing_against_the_baseline(self):
        for command in ("git status", "git diff HEAD",
                        "python3 compare_images.py build/visual-evidence/f/before/a.png build/visual-evidence/f/after/a.png"):
            with self.subTest(command=command):
                self.assertEqual(self.decide(command)[:2], (0, False))

    def test_denies_git_writes_and_writes_to_the_baseline(self):
        for agent in (f"{PLUGIN}:validator", f"{PLUGIN}:design-reviewer"):
            for command in ("git commit -m x", "git checkout -- a.kt", "git stash",
                            "rm build/visual-evidence/f/before/a.png", "cp x.png build/visual-evidence/f/implementer/x.png"):
                with self.subTest(agent=agent, command=command):
                    self.assertTrue(self.decide(command, agent)[1])

    def test_main_session_and_implementer_may_commit(self):
        for agent in (None, f"{PLUGIN}:implementer"):
            with self.subTest(agent=agent):
                self.assertEqual(self.decide("git commit -m x", agent)[:2], (0, False))

    def test_fails_closed_on_invalid_input(self):
        self.assertEqual(run("reviewer-bash-scope.sh", None, raw="not json")[0], 2)


class NoAcceptedStatusTest(unittest.TestCase):
    agent = f"{PLUGIN}:implementer"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.features = self.root / "feature_list.json"
        self.features.write_text(json.dumps({"features": [
            {"id": "a", "status": "accepted"}, {"id": "b", "status": "not_started"}]}, indent=2))

    def tearDown(self):
        self.tmp.cleanup()

    def test_allows_marking_passing(self):
        event = edit(self.features, '"status": "not_started"', '"status": "passing"', self.root, self.agent)

        self.assertEqual(run("no-accepted-status.py", event)[:2], (0, False))

    def test_denies_an_edit_that_marks_accepted(self):
        event = edit(self.features, '"status": "not_started"', '"status": "accepted"', self.root, self.agent)

        code, denied, out = run("no-accepted-status.py", event)

        self.assertTrue(denied, out)
        self.assertIn("b", out)

    def test_denies_a_write_that_adds_accepted_and_allows_one_that_keeps_it(self):
        added = json.dumps({"features": [{"id": "a", "status": "accepted"}, {"id": "b", "status": "accepted"}]})
        kept = json.dumps({"features": [{"id": "a", "status": "accepted"}, {"id": "b", "status": "passing"}]})

        self.assertTrue(run("no-accepted-status.py", write(self.features, added, agent=self.agent))[1])
        self.assertFalse(run("no-accepted-status.py", write(self.features, kept, agent=self.agent))[1])

    def test_denies_shell_commands_that_name_feature_list_and_accepted(self):
        self.assertTrue(run("no-accepted-status.py",
                            bash("sed -i '' 's/passing/accepted/' feature_list.json", agent=self.agent))[1])
        self.assertFalse(run("no-accepted-status.py", bash("./gradlew test", agent=self.agent))[1])

    def test_ignores_other_files_and_denies_broken_json(self):
        self.assertFalse(run("no-accepted-status.py", write(self.root / "PROGRESS.md", "accepted", agent=self.agent))[1])
        self.assertTrue(run("no-accepted-status.py", write(self.features, "{broken", agent=self.agent))[1])

    def test_the_orchestrator_may_mark_accepted(self):
        event = edit(self.features, '"status": "not_started"', '"status": "accepted"', self.root)

        self.assertEqual(run("no-accepted-status.py", event)[:2], (0, False))


class NoCapturesInCommitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        git = lambda *args: subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        git("init", "-q")
        self.git = git

    def tearDown(self):
        self.tmp.cleanup()

    def stage(self, rel):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        self.git("add", "-f", rel)

    def commit(self, command="git commit -m 'feat: x'"):
        return run("no-captures-in-commit.py", bash(command, self.root))

    def test_allows_screenshot_references_resources_and_code(self):
        for rel in ("app/src/test/screenshots/home_default.png", "app/src/main/res/mipmap/ic.png",
                    "web/public/logo.png", "app/X.kt"):
            self.stage(rel)

        self.assertEqual(self.commit()[:2], (0, False))

    def test_denies_captures_ui_dumps_and_data_dumps(self):
        for rel in ("build/visual-evidence/f/after/home.png", "home.png", "window_dump.xml", "base.dump"):
            with self.subTest(rel=rel):
                self.git("reset", "-q")
                self.stage(rel)
                code, denied, out = self.commit()
                self.assertTrue(denied, out)

    def test_ignores_commands_that_do_not_commit(self):
        self.stage("home.png")

        self.assertFalse(run("no-captures-in-commit.py", bash("git status", self.root))[1])


if __name__ == "__main__":
    unittest.main()
