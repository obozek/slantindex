"""Check rendered internal routes and fragments, including targets hidden inside openable details."""
from check_summary import check as check_summary
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urljoin, urlsplit


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.alternate_json = []
        self.dates = []
        self.dials = []
        self.demo = False

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "svg" and "data-axis" in attrs and "compact" not in attrs.get("class", "").split():
            value = attrs["data-value"]
            self.dials.append((attrs["data-axis"], None if value == "unknown" else float(value)))
        if tag == "time" and "datetime" in attrs:
            self.dates.append(attrs["datetime"])
        if tag == "aside" and "demo" in attrs.get("class", "").split():
            self.demo = True
        if tag == "link" and attrs.get("rel") == "alternate" and attrs.get("type") == "application/json":
            self.alternate_json.append(attrs["href"])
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
    summary = json.loads((root / "summary.json").read_bytes())
    homepage = pages["/"]
    expected = [(key, item["index"]) for key, item in summary["axes"].items()]
    if sorted(homepage.dials) != sorted(expected):
        raise ValueError("Homepage dials disagree with summary.json")
    if homepage.dates[:2] != [summary["period"]["first"], summary["period"]["last"]]:
        raise ValueError("Homepage period disagrees with summary.json")
    if homepage.demo != (summary["mode"] == "demo") or homepage.alternate_json != ["/summary.json"]:
        raise ValueError("Homepage mode or alternate JSON link disagrees with summary.json")
    failures = set()
    for origin, page in pages.items():
        if origin.startswith("/den/") and page.alternate_json != [origin.rstrip("/") + ".json"]:
            raise ValueError(f"Missing daily evidence link in {origin}")
        for href in page.links + page.alternate_json:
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
