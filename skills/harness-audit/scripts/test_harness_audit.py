import contextlib
import io
import json
import os
import pathlib
import stat
import tempfile
import unittest

import harness_audit as ha


def write(root, rel, text, executable=False):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if executable:
        p.chmod(p.stat().st_mode | stat.S_IXUSR)


class HarnessAuditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        r = self.root
        write(r, "AGENTS.md", "# agents\n")
        write(r, ".claude/skills/feature-x/SKILL.md", "---\nname: feature-x\n---\nRead `../../../AGENTS.md`.\n")
        write(r, ".claude/rules/x-rules.md", "Procedure in `../skills/feature-x/SKILL.md`.\n")
        write(r, ".claude/hooks/scope.sh", "#!/bin/sh\n", executable=True)
        write(r, ".claude/agents/worker.md",
              '---\nname: worker\nskills:\n  - feature-x\nhooks:\n  PreToolUse:\n    - matcher: "Bash"\n'
              '      hooks:\n        - type: command\n          command: "\\"$CLAUDE_PROJECT_DIR\\"/.claude/hooks/scope.sh"\n---\n')
        self.features = [
            {"id": "a", "visual": False, "depends_on": []},
            {"id": "b", "visual": True, "depends_on": ["a"]},
        ]
        self.save()

    def tearDown(self):
        self.tmp.cleanup()

    def save(self):
        write(self.root, "feature_list.json", json.dumps(self.features))

    def run_audit(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ha.main([str(self.root)])
        return code, out.getvalue()

    def test_clean_harness_passes(self):
        code, out = self.run_audit()
        self.assertEqual(code, 0, out)

    def test_screen_contract_with_wrong_id_or_status_is_reported(self):
        write(self.root, "docs/design/screens/home.design.md", "---\nid: PROFILE\nstatus: done\n---\n# Home\n")
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("does not match the file name", out)
        self.assertIn("status must be draft or approved", out)

    def test_pending_visual_feature_spec_must_name_a_screen_contract(self):
        write(self.root, "docs/specs/b.md", "## Visual Design Impact\n- UI involved: yes\n")
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("visual feature 'b' has a spec that names no docs/design/screens/ contract", out)
        write(self.root, "docs/specs/b.md", "- Screen contracts: `docs/design/screens/home.design.md` rev 1\n")
        self.assertEqual(self.run_audit()[0], 0)

    def test_missing_hook_of_agent_is_reported(self):
        os.remove(self.root / ".claude/hooks/scope.sh")
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("registers missing .claude/hooks/scope.sh", out)

    def test_broken_link_is_reported_unless_optional(self):
        write(self.root, ".claude/skills/feature-x/SKILL.md",
              "---\nname: feature-x\n---\nRead `../../../ARCHITECTURE.md`.\n")
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("ARCHITECTURE.md", out)
        write(self.root, ".claude/skills/harness-audit/SKILL.md", "---\nname: harness-audit\n---\n")
        write(self.root, ha.OPTIONAL_FILE, "ARCHITECTURE.md   # optional on purpose\n")
        self.assertEqual(self.run_audit()[0], 0)

    def test_feature_without_boolean_visual(self):
        self.features[1]["visual"] = "yes"
        del self.features[0]["visual"]
        self.save()
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("'a' has no boolean 'visual'", out)
        self.assertIn("'b' has no boolean 'visual'", out)

    def test_missing_dependency_and_cycle(self):
        self.features[0]["depends_on"] = ["b"]
        self.features.append({"id": "c", "visual": False, "depends_on": ["zzz"]})
        self.save()
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("'c' depends on missing 'zzz'", out)
        self.assertEqual(out.count("cycle"), 1)

    def test_duplicate_id(self):
        self.features.append({"id": "a", "visual": False, "depends_on": []})
        self.save()
        self.assertIn("duplicate id 'a'", self.run_audit()[1])

    def test_agent_with_missing_skill_and_non_executable_hook(self):
        write(self.root, ".claude/agents/worker.md",
              '---\nname: worker\nskills:\n  - ghost\nhooks:\n  PreToolUse:\n    - hooks:\n'
              '        - command: "\\"$CLAUDE_PROJECT_DIR\\"/.claude/hooks/plain.sh"\n---\n')
        write(self.root, ".claude/hooks/plain.sh", "#!/bin/sh\n")
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("missing skill 'ghost'", out)
        self.assertIn("non-executable .claude/hooks/plain.sh", out)

    def test_skill_name_must_match_folder(self):
        write(self.root, ".claude/skills/feature-x/SKILL.md", "---\nname: other\n---\n")
        self.assertIn("name is not 'feature-x'", self.run_audit()[1])

    def test_rule_without_skill_pointer(self):
        write(self.root, ".claude/rules/x-rules.md", "No pointer.\n")
        self.assertIn("does not point to a SKILL.md", self.run_audit()[1])

    def test_project_without_own_claude_folder_is_audited_with_the_plugin(self):
        import shutil
        shutil.rmtree(self.root / ".claude")

        code, out = self.run_audit()

        self.assertEqual(code, 0, out)

    def test_unquoted_colon_space_in_frontmatter_is_reported(self):
        write(self.root, ".claude/agents/worker.md",
              '---\nname: worker\ndescription: Runs when entry has "visual": true.\nskills:\n  - feature-x\n---\n')
        code, out = self.run_audit()
        self.assertEqual(code, 1)
        self.assertIn("unquoted frontmatter value contains ': '", out)
        # Single-quoted and folded block scalars both pass
        write(self.root, ".claude/agents/worker.md",
              '---\nname: worker\ndescription: \'Runs when entry has "visual": true.\'\nskills:\n  - feature-x\n---\n')
        self.assertEqual(self.run_audit()[0], 0)
        write(self.root, ".claude/skills/feature-x/SKILL.md",
              '---\nname: feature-x\ndescription: >-\n  Runs when entry has "visual": true.\n---\nRead `../../../AGENTS.md`.\n')
        self.assertEqual(self.run_audit()[0], 0)

    def test_cannot_audit_without_feature_list(self):
        os.remove(self.root / "feature_list.json")
        self.assertEqual(self.run_audit()[0], 2)


if __name__ == "__main__":
    unittest.main()
