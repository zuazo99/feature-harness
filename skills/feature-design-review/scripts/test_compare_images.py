import os, subprocess, sys, tempfile, unittest, zlib, struct
sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image
import compare_images as ci

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "compare_images.py")


def png(path, size=(20, 20), color=(10, 20, 30), pixels=()):
    im = Image.new("RGB", size, color)
    for xy, c in pixels:
        im.putpixel(xy, c)
    im.save(path)
    return path


class Compare(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = lambda n: os.path.join(self.d.name, n)

    def tearDown(self):
        self.d.cleanup()

    def run_cli(self, *args):
        return ci.main([str(a) for a in args])

    def test_identical_is_0(self):
        self.assertEqual(0, self.run_cli(png(self.p("a.png")), png(self.p("b.png"))))

    def test_one_pixel_is_1_with_count_and_bbox(self):
        a, b = png(self.p("a.png")), png(self.p("b.png"), pixels=[((5, 7), (255, 0, 0))])
        status, msg = ci.compare(a, b, [], [], 0, None)
        self.assertEqual(1, status)
        self.assertIn("1 px", msg)
        self.assertIn("x0=5 y0=7 x1=6 y1=8", msg)

    def test_change_inside_ignore_is_0(self):
        a, b = png(self.p("a.png")), png(self.p("b.png"), pixels=[((5, 7), (255, 0, 0))])
        self.assertEqual(0, self.run_cli(a, b, "--ignore", "[0,0][10,10]"))

    def test_change_outside_only_is_0_and_inside_is_1(self):
        a, b = png(self.p("a.png")), png(self.p("b.png"), pixels=[((15, 15), (255, 0, 0))])
        self.assertEqual(0, self.run_cli(a, b, "--only", "0,0,10,10"))
        self.assertEqual(1, self.run_cli(a, b, "--only", "10,10,20,20"))

    def test_tolerance(self):
        a, b = png(self.p("a.png")), png(self.p("b.png"), pixels=[((1, 1), (12, 20, 30))])
        self.assertEqual(1, self.run_cli(a, b))
        self.assertEqual(0, self.run_cli(a, b, "--tolerance", "2"))

    def test_size_mismatch_is_2(self):
        self.assertEqual(2, self.run_cli(png(self.p("a.png")), png(self.p("b.png"), size=(21, 20))))

    def test_missing_file_is_2(self):
        self.assertEqual(2, self.run_cli(png(self.p("a.png")), self.p("nope.png")))

    def test_bad_box_is_2(self):
        a = png(self.p("a.png"))
        self.assertEqual(2, self.run_cli(a, a, "--only", "1,2,3"))

    def test_empty_or_corrupt_capture_is_2(self):
        empty = self.p("empty.png")
        open(empty, "wb").close()
        self.assertEqual(2, self.run_cli(png(self.p("a.png")), empty))

    def test_empty_compared_area_is_2(self):
        a, b = png(self.p("a.png")), png(self.p("b.png"), pixels=[((5, 7), (255, 0, 0))])
        self.assertEqual(2, self.run_cli(a, b, "--only", "30,30,40,40"))
        self.assertEqual(2, self.run_cli(a, b, "--ignore", "0,0,20,20"))

    def test_diff_image_written(self):
        a, b = png(self.p("a.png")), png(self.p("b.png"), pixels=[((5, 7), (255, 0, 0))])
        out = self.p("diff/x.png")
        self.assertEqual(1, self.run_cli(a, b, "--diff", out))
        self.assertTrue(os.path.isfile(out))

    def test_directory_mode(self):
        for sub in ("before", "after"):
            os.makedirs(self.p(sub))
        png(self.p("before/home.png")); png(self.p("after/home.png"))
        png(self.p("before/list.png")); png(self.p("after/list.png"))
        png(self.p("after/new.png"))
        self.assertEqual(0, self.run_cli(self.p("before"), self.p("after")))
        os.remove(self.p("after/list.png"))
        self.assertEqual(2, self.run_cli(self.p("before"), self.p("after")))

    def test_png_not_written_by_pillow(self):
        # stdlib-made 4x4 red PNG, like the probe the agent reads
        def chunk(t, data):
            c = struct.pack(">I", len(data)) + t + data
            return c + struct.pack(">I", zlib.crc32(t + data) & 0xffffffff)
        raw = b"".join(b"\x00" + b"\xff\x00\x00" * 4 for _ in range(4))
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
        raw_path = self.p("raw.png")
        with open(raw_path, "wb") as f:
            f.write(data)
        pil_path = self.p("pil.png")
        Image.new("RGB", (4, 4), (255, 0, 0)).save(pil_path)
        self.assertEqual(0, self.run_cli(raw_path, pil_path))

    def test_without_pillow_is_2(self):
        # -s hides user site-packages, where `pip install --user` puts Pillow
        r = subprocess.run([sys.executable, "-s", "-I", SCRIPT, "a.png", "b.png"],
                           capture_output=True, text=True)
        try:
            import PIL
            in_system = not PIL.__file__.startswith(os.path.expanduser("~"))
        except ImportError:
            in_system = False
        if in_system:
            self.skipTest("Pillow is installed system-wide")
        self.assertEqual(2, r.returncode)
        self.assertIn("pip install --user pillow", r.stderr)


if __name__ == "__main__":
    unittest.main()
