"""Check rendered internal routes and fragments, including targets hidden inside openable details."""
from check_summary import check as check_summary
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urljoin, urlsplit


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])


def check(root):
    pages = {}
    for file in root.rglob("*.html"):
        path = "/" + file.relative_to(root).as_posix()
        key = path.removesuffix("index.html")
        parser = Links()
        parser.feed(file.read_text())
        pages[key] = parser
    failures = set()
    for origin, page in pages.items():
        for href in page.links:
            dest = urlsplit(urljoin("https://local.test" + origin, href))
            if dest.netloc != "local.test" or dest.scheme != "https":
                continue
            path = unquote(dest.path)
            key = path if path in pages else path.rstrip("/") + "/"
            if key not in pages:
                if not (root / path.lstrip("/")).is_file():
                    failures.add((origin, href))
            elif dest.fragment and unquote(dest.fragment) not in pages[key].ids:
                failures.add((origin, href))
    if failures:
        raise SystemExit(f"{len(failures)} broken internal links: {sorted(failures)[:12]}")
    print(f"Verified internal links and fragments across {len(pages)} rendered pages.")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    check(root)
    check_summary(root)
