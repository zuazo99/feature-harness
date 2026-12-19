import contextlib
import io
import os
import tempfile
import unittest

import design_checks as dc

DUMP = """<?xml version='1.0' encoding='UTF-8'?>
<hierarchy rotation="0">
  <node text="" class="android.widget.FrameLayout" clickable="false" bounds="[0,0][1080,2424]">
    <node text="Pedir el Plan" class="android.view.View" clickable="true" bounds="[42,2100][1038,2247]"/>
    <node text="" content-desc="Ajustes" class="android.view.View" clickable="true" bounds="[960,120][1080,240]"/>
    <node text="Ver" class="android.view.View" clickable="true" bounds="[42,600][242,700]"/>
  </node>
</hierarchy>
"""


class DesignChecksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dump = os.path.join(self.tmp.name, "dump.xml")
        with open(self.dump, "w") as f:
            f.write(DUMP)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = dc.main(list(args))
        return code, out.getvalue()

    def test_small_targets_are_reported_in_dp(self):
        # density 420: 'Ver' is 100 px high = 38 dp; the 'Ajustes' icon is 120 px = 46 dp; both < 48.
        code, out = self.run_main("touch-targets", self.dump, "--density", "420")
        self.assertEqual(code, 1)
        self.assertIn("'Ver' 76x38 dp", out)
        self.assertIn("'Ajustes' 46x46 dp", out)
        self.assertNotIn("'Pedir el Plan'", out)

    def test_all_large_enough_passes(self):
        code, out = self.run_main("touch-targets", self.dump, "--density", "160", "--min", "48")
        self.assertEqual(code, 0, out)

    def test_primary_action_needs_56_dp(self):
        # 147 px at density 420 = 56 dp: passes 56; at density 480 = 49 dp: fails the primary minimum only
        code, out = self.run_main("touch-targets", self.dump, "--density", "480", "--min", "30",
                                  "--primary-text", "Pedir el Plan")
        self.assertEqual(code, 1)
        self.assertIn("'Pedir el Plan'", out)
        self.assertIn("< 56 dp", out)

    def test_status_line_after_xml_is_ignored(self):
        with open(self.dump, "a") as f:
            f.write("UI hierchary dumped to: /dev/tty\n")
        self.assertEqual(self.run_main("touch-targets", self.dump, "--density", "160")[0], 0)

    def test_unreadable_dump_is_not_checkable(self):
        bad = os.path.join(self.tmp.name, "bad.xml")
        with open(bad, "w") as f:
            f.write("<hierarchy")
        self.assertEqual(self.run_main("touch-targets", bad, "--density", "420")[0], 2)

    def test_dump_without_clickables_is_not_checkable(self):
        empty = os.path.join(self.tmp.name, "empty.xml")
        with open(empty, "w") as f:
            f.write('<hierarchy><node clickable="false" bounds="[0,0][10,10]"/></hierarchy>')
        self.assertEqual(self.run_main("touch-targets", empty, "--density", "420")[0], 2)

    def test_contrast_known_values(self):
        # White on #D97736: an orange button that fails WCAG AA for normal text (under 4.5:1).
        code, out = self.run_main("contrast", "#ffffff", "#d97736")
        self.assertEqual(code, 1)
        self.assertIn("3.16:1", out)
        code, out = self.run_main("contrast", "#000000", "#ffffff")
        self.assertEqual(code, 0)
        self.assertIn("21.00:1", out)

    def test_bad_colour_is_not_checkable(self):
        self.assertEqual(self.run_main("contrast", "white", "#000000")[0], 2)


if __name__ == "__main__":
    unittest.main()
