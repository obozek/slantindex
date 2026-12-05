from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.check_portraits import images


class PortraitCheckTest(unittest.TestCase):
    def test_finds_shipped_unshown_and_shown_missing_images(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / "profily").mkdir()
            for name in ("shown.webp", "withdrawn.webp"):
                (site / "profily" / name).write_bytes(b"RIFF")
            (site / "hoste").mkdir()
            (site / "hoste" / "index.html").write_text(
                '<img src="/profily/shown.webp"><img src="/profily/missing.webp">', encoding="utf-8")
            shipped, referenced = images(site)
            self.assertEqual(shipped - referenced, {"withdrawn.webp"})
            self.assertEqual(referenced - shipped, {"missing.webp"})

    def test_site_without_images_is_clean(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(images(Path(tmp)), (set(), set()))


if __name__ == "__main__":
    unittest.main()
