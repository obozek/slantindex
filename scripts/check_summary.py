"""Compare the small public snapshot with its rendered release in either mode."""
import json
import re
import sys
from pathlib import Path


def check(root):
    release = json.loads((root / "data.json").read_text())
    summary = json.loads((root / "summary.json").read_text())
    guide = (root / "llms.txt").read_text()
    assert summary["version"] == 1
    assert summary["mode"] == release["mode"] and summary["station"] == release["station"]
    assert summary["period"] == dict(first=release["first"], last=release["last"], timeZone="Europe/Prague")
    assert summary["schedule"] == dict(availableDays=release["recovered"], slots=release["slots"])
    assert summary["matched"] == dict(recordings=len(release["broadcasts"]),
                                      airings=sum(len(ep["slots"]) for ep in release["broadcasts"]))
    source = release["views"]["prehled"]["filters"]["externi"]["summary"]["axes"]
    for axis in ("economic", "cultural"):
        assert summary["axes"][axis] == {k: source[axis]["time"][k] for k in ("index", "coverage", "reasons")}
    audit = release["researchWindow"]
    assert summary["auditedSample"] == (None if audit is None else dict(
        guests=audit["guests"], recordings=audit["episodes"], airings=audit["airings"], estimatedMinutes=audit["minutes"]))
    assert release["first"] in guide and release["last"] in guide
    assert ("Modelová ukázka" in guide) == (release["mode"] == "demo")
    for url in re.findall(r"\]\((/[^)]+)\)", guide):
        path = root / url.lstrip("/")
        assert (path / "index.html" if url.endswith("/") else path).is_file(), url
    print("Public summary, provenance and guide links match the full release.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
