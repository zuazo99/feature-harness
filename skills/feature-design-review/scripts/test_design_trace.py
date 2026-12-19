import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import design_trace

CONTRACT = """---
id: DEMO
title: Demo
owner: UX
status: approved
revision: 2
design_source: stitch
design_file: none
tags_object: DemoTags
code: app/src/main/kotlin/demo
screenshots: app/src/test/screenshots
---
# Demo

## 3. Estados
| ID | Cuándo | Qué se ve | Referencia de diseño | Captura | Estado |
|---|---|---|---|---|---|
| DEMO@content | hay datos | lista | design/stitch/demo | demo_content | construido |
{extra_state}
## 4. Elementos
| ID | Elemento | Tipo | Contenido | Oblig. | Estados | Fuente | Estado |
|---|---|---|---|---|---|---|---|
| DEMO.title | Título | texto | «Demo» | sí | siempre | spec | construido |
| DEMO.save | Guardar | acción principal | guarda | sí | @content | spec | {save_status} |
"""

TAGS = """package demo
internal object DemoTags {{
{consts}
}}
"""

SCREEN = """package demo
fun Screen() {{
    Text("Demo", Modifier.testTag(DemoTags.TITLE))
{extra}
}}
"""

TEST = """package demo
class ScreenTest {{
    fun `demo S1 given content when shown then shows title`() {{
        onNodeWithTag(DemoTags.TITLE).assertIsDisplayed()
{extra}
    }}
}}
"""


class DesignTraceTest(unittest.TestCase):
    def build(self, *, consts='    const val TITLE = "DEMO.title"', screen_extra="", test_extra="",
              save_status="previsto: demo-save", extra_state="", screenshots=("demo_content_default.png",),
              contract=None):
        root = Path(self.tmp.name)
        (root / "design/stitch/demo").mkdir(parents=True)
        (root / "docs/design/screens").mkdir(parents=True)
        (root / "docs/design/screens/demo.design.md").write_text(
            contract or CONTRACT.format(save_status=save_status, extra_state=extra_state), encoding="utf-8")
        main = root / "app/src/main/kotlin/demo"
        main.mkdir(parents=True)
        (main / "DemoInteraction.kt").write_text(TAGS.format(consts=consts), encoding="utf-8")
        (main / "DemoScreen.kt").write_text(SCREEN.format(extra=screen_extra), encoding="utf-8")
        test = root / "app/src/test/kotlin/demo"
        test.mkdir(parents=True)
        (test / "DemoScreenTest.kt").write_text(TEST.format(extra=test_extra), encoding="utf-8")
        shots = root / "app/src/test/screenshots"
        shots.mkdir(parents=True)
        for name in screenshots:
            (shots / name).write_bytes(b"png")
        (root / "feature_list.json").write_text(json.dumps({"features": [{"id": "demo-save"}]}), encoding="utf-8")
        return root

    def run_trace(self, root, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = design_trace.main([*args, "--root", str(root)])
        return code, out.getvalue()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_complete_matrix_passes_and_skips_rows_planned_for_other_features(self):
        root = self.build()

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 0, out)
        self.assertIn("previsto: demo-save (no se comprueba)", out)

    def test_planned_row_is_checked_for_its_own_feature(self):
        root = self.build()

        code, out = self.run_trace(root, "DEMO", "--feature", "demo-save")

        self.assertEqual(code, 1)
        self.assertIn("FALTA const en DemoTags", out)

    def test_built_element_without_const_is_a_gap(self):
        root = self.build(save_status="construido")

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 1)
        self.assertIn("DEMO.save", out)

    def test_const_not_used_in_production_code_is_a_gap(self):
        root = self.build(consts='    const val TITLE = "DEMO.title"\n    const val SAVE = "DEMO.save"',
                          save_status="construido", test_extra="        onNodeWithTag(DemoTags.SAVE)")

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 1)
        self.assertIn("FALTA uso en código", out)

    def test_const_without_test_is_a_gap(self):
        root = self.build(consts='    const val TITLE = "DEMO.title"\n    const val SAVE = "DEMO.save"',
                          save_status="construido", screen_extra="    Button(Modifier.testTag(DemoTags.SAVE))")

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 1)
        self.assertIn("FALTA test", out)

    def test_tag_not_in_contract_is_invented(self):
        root = self.build(consts='    const val TITLE = "DEMO.title"\n    const val BADGE = "DEMO.badge"')

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 1)
        self.assertIn("INVENTADO: DemoTags.BADGE", out)

    def test_literal_test_tag_in_screen_code_is_reported(self):
        root = self.build(screen_extra='    Box(Modifier.testTag("DEMO.title"))')

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 1)
        self.assertIn("LITERAL", out)

    def test_state_without_screenshot_is_a_gap(self):
        root = self.build(screenshots=())

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 1)
        self.assertIn("FALTA demo_content*.png", out)

    def test_screenshots_of_a_longer_state_name_do_not_count_for_the_shorter_one(self):
        root = self.build(screenshots=("demo_content_banner_default.png",),
                          extra_state="| DEMO@banner | aviso | aviso | — | demo_content_banner | construido |")

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 1)
        self.assertIn("FALTA demo_content*.png", out)

    def test_declared_gap_is_listed_and_passes(self):
        root = self.build(extra_state="| DEMO@empty | sin datos | aviso | — | — sin referencia (motivo) | construido |")

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 0, out)
        self.assertIn("HUECO declarado", out)

    def test_lint_rejects_unknown_status_and_unknown_feature(self):
        root = self.build(save_status="hecho",
                          extra_state="| DEMO@empty | sin datos | aviso | — | — x | previsto: nope |")

        code, out = self.run_trace(root, "--lint")

        self.assertEqual(code, 1)
        self.assertIn("Estado 'hecho'", out)
        self.assertIn("'nope', que no existe", out)

    def test_lint_rejects_changed_columns(self):
        root = self.build(contract=CONTRACT.replace("| ID | Elemento |", "| Id | Elemento |").format(
            save_status="construido", extra_state=""))

        code, out = self.run_trace(root, "--lint")

        self.assertEqual(code, 1)
        self.assertIn("columnas de 'Elementos'", out)

    def new_screen_without_code(self):
        planned = CONTRACT.format(save_status="previsto: demo-save", extra_state="").replace(
            "| construido |", "| previsto: demo-save |")
        root = self.build(contract=planned)
        shutil.rmtree(root / "app/src/main/kotlin/demo")
        return root

    def test_new_screen_without_code_passes_while_nothing_is_checked(self):
        root = self.new_screen_without_code()

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 0, out)
        self.assertIn("sin código todavía", out)

    def test_new_screen_without_code_cannot_be_checked_for_its_feature(self):
        root = self.new_screen_without_code()

        code, out = self.run_trace(root, "DEMO", "--feature", "demo-save")

        self.assertEqual(code, 2)
        self.assertIn("hay filas que comprobar: DEMO.title", out)

    def test_built_row_without_code_cannot_be_checked(self):
        root = self.build()
        shutil.rmtree(root / "app/src/main/kotlin/demo")

        code, out = self.run_trace(root, "DEMO")

        self.assertEqual(code, 2)
        self.assertIn("no existe el código", out)

    def test_unknown_screen_cannot_be_checked(self):
        root = self.build()

        code, out = self.run_trace(root, "OTHER")

        self.assertEqual(code, 2)
        self.assertIn("no hay contrato con id OTHER", out)


if __name__ == "__main__":
    unittest.main()
