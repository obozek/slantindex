"""Render the four-guest methodology example in an isolated Astro site and exercise both axes."""
from contextlib import closing
from datetime import date
from fractions import Fraction
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from slantindex.analysis import measure
from slantindex.archive import connect
from slantindex.demo import demo_pack
from slantindex.editorial import import_pack
from slantindex.release import build, json_value

ROOT = Path(__file__).resolve().parents[1]
LAST = date(2026, 11, 27)


def example():
    pack = demo_pack(LAST)
    ep = pack["episode"][0]
    ep["made"] = str(LAST)
    ep["appearances"].pop("m")
    ep["appearances"]["c"].update(capacity="independent", represents=None)
    ep["appearances"]["b"]["exclusions"] = {"cultural": {
        "reason": "Modelový příspěvek řeší pouze hospodářská pravidla.",
        "source": "#doklad-model", "quote": "Syntetický údaj pro kontrolu výpočtu.",
        "author": "Modelový dokument", "date": str(LAST), "ruleVersion": "fixture-1", "origin": "synthetic",
    }}
    pack["episode"] = [ep]
    pack["assessment"] = [a for a in pack["assessment"] if a["id"] != "d-economic"]
    disputed = next(a for a in demo_pack(LAST)["assessment"] if a["id"] == "d-economic")
    pack["assessment"].append(dict(disputed, id="c-review", subject="c"))
    air = pack["airing"][0]
    air.update(start=f"{LAST}T10:00:00+01:00", end=f"{LAST}T11:40:00+01:00")
    air["segments"] = [dict(start=start,end=end,people=[p],complete=True,estimated=False)
                       for p,start,end in (("a",0,3600),("b",3600,4800),("c",4800,5400),("d",5400,6000))]
    pack["airing"] = [air]
    return pack


def main():
    with TemporaryDirectory() as directory, closing(connect(":memory:")) as db:
        work = Path(directory) / "site"
        work.mkdir()
        (work.parent / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
        (work.parent / "data").symlink_to(ROOT / "data", target_is_directory=True)
        import_pack(db, example())
        result = build(db, LAST, "demo", work)
        choice = result["views"]["prehled"]["filters"]["externi"]
        raw = measure(choice["credits"],"economic")
        assert (raw["index"],raw["coverage"],raw["reviewed"]) == (Fraction(1,2),Fraction(4,5),Fraction(9,10))
        assert raw["sensitivity"] == [0,Fraction(4,5)]
        assert measure(choice["credits"],"economic","episode")["index"] == 0
        assert choice["summary"]["axes"]["economic"]["time"]["index"] is None
        shutil.copytree(ROOT/"site/src", work/"src")
        for name in ("package.json","astro.config.mjs"):
            shutil.copy(ROOT/"site"/name, work/name)
        (work/"node_modules").symlink_to(ROOT/"site/node_modules",target_is_directory=True)
        (work/"src/generated/release.json").write_text(json.dumps(result,default=json_value))
        subprocess.run(["npm","run","build"],cwd=work,check=True,env=os.environ | {"SLANTINDEX_MODE":"demo"})
        with ThreadingHTTPServer(("127.0.0.1",0), partial(SimpleHTTPRequestHandler,directory=str(work/"dist"))) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as driver:
                    browser = driver.chromium.launch()
                    page = browser.new_page()
                    assert page.goto(f"http://127.0.0.1:{server.server_port}/").ok
                    expect(page.locator('svg[data-axis="economic"]').first).to_have_attribute("data-value","unknown")
                    page.get_by_role("link",name="Detail · Ekonomická osa").click()
                    detail = page.locator("#detail-economic")
                    expect(detail).to_contain_text("Skórem pokryto 80 %, redakčně posouzeno 90 %")
                    expect(detail).to_contain_text("méně než 3 hosté se skóre")
                    expect(detail).to_contain_text("méně než 10 vystoupení se skóre v premiérách")
                    page.get_by_role("link", name="Ověření", exact=True).click()
                    coverage = page.locator("#pokryti-os")
                    expect(coverage.get_by_role("row", name="Minuty mimo rozsah osy").get_by_role("cell")).to_have_text(["0 0 %", "20 20 %"])
                    expect(coverage.get_by_role("row", name="Minuty v základu pokrytí").get_by_role("cell")).to_have_text(["100", "80"])
                    expect(coverage.get_by_role("row", name="Pokrytí skórem").get_by_role("cell")).to_have_text(["80 %", "75 %"])
                    browser.close()
            finally:
                server.shutdown()


if __name__ == "__main__":
    main()
