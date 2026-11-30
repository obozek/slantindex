"""Compare the public homepage, data downloads and frontend assets to the CI build."""
import argparse
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


def verify(directory, origin, revision, fetch=urlopen):
    assets = sorted(path for path in (directory / "_astro").rglob("*") if path.is_file())
    if not assets:
        raise ValueError("The build contains no frontend assets")
    public_files = ["index.html", "data.json", "summary.json", "schedule.json", "llms.txt", "slantindex.sqlite", "verify_release.py", "overeni/index.html"]
    for path in [directory / name for name in public_files] + assets:
        route = "/" if path == directory / "index.html" else "/" + path.relative_to(directory).as_posix()
        route = route.removesuffix("index.html") if route.endswith("/index.html") else route
        url = origin.rstrip("/") + quote(route) + "?revision=" + quote(revision, safe="")
        request = Request(url, headers={"Cache-Control": "no-cache", "Accept-Encoding": "identity"})
        with fetch(request, timeout=12) as response:
            if response.read() != path.read_bytes():
                raise ValueError(f"Deployed file differs from verified build: {route}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("origin")
    parser.add_argument("revision")
    args = parser.parse_args()
    verify(args.directory, args.origin, args.revision)
