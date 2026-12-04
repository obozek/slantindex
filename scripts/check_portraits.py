"""Fail when a built site ships a portrait or logo that no page shows, or shows one that is missing.

PRIVACY.md: a withdrawn person must not stay reachable through a direct URL. A portrait file
without a page that shows it is such a copy.
"""
import argparse
import re
import sys
from pathlib import Path

REFERENCE = re.compile(r"/profily/([A-Za-z0-9._-]+\.webp)")


def images(directory):
    """Return (shipped, referenced) image file names under profily/ in a built site."""
    folder = directory / "profily"
    shipped = {path.name for path in folder.glob("*.webp")} if folder.is_dir() else set()
    referenced = set()
    for page in directory.rglob("*.html"):
        referenced.update(REFERENCE.findall(page.read_text(encoding="utf-8")))
    return shipped, referenced


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Built site, for example site/dist")
    args = parser.parse_args()
    shipped, referenced = images(args.directory)
    problems = []
    if shipped - referenced:
        problems.append("shipped but shown on no page: " + ", ".join(sorted(shipped - referenced))
                        + ". Emit only images of published pages (site/src/pages/profily/[id].webp.ts).")
    if referenced - shipped:
        problems.append("shown but missing: " + ", ".join(sorted(referenced - shipped))
                        + ". Add the file to site/profily/ with its credit in data/research/profile-images.json.")
    if problems:
        sys.exit("profily/ images " + " ".join(problems))
    print(f"profily/: {len(shipped)} images, each shown on a page")


if __name__ == "__main__":
    main()
