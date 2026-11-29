"""Exercise the compiled site in Chromium at desktop and mobile sizes."""
import argparse
import json
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--screenshots",type=Path,default=Path("build/screenshots"))
    parser.add_argument("--url", choices=["https://slantindex-plus.pages.dev","https://slantindex-plus-demo.pages.dev"],
                        help="Exercise the isolated HTTPS deployment directly")
    args=parser.parse_args()
    data = None if args.url else json.loads((args.directory/"data.json").read_text())
    args.screenshots.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(args.directory)))
    Thread(target=server.serve_forever,daemon=True).start()
    base=args.url or f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            if args.url:
                probe = browser.new_page()
                result = probe.goto(args.url + "/")
                assert result.ok, (result.status, probe.title())
                data = probe.evaluate("""async () => {
                    const response = await fetch('/data.json');
                    if (!response.ok) throw Error('Public data HTTP ' + response.status);
                    return response.json();
                }""")
                probe.close()
                assert data["mode"] == ("demo" if "-demo." in args.url else "observed")
            mode = data["mode"]
            for size in [390,1280]:
                page=browser.new_page(viewport={"width":size,"height":900})
                errors=[]
                page.on("pageerror",lambda exc:errors.append(str(exc)))
                page.on("console",lambda msg:errors.append(msg.text) if msg.type=="error" else None)
                assert page.goto(base+"/").ok
                assert page.locator("html").get_attribute("lang")=="cs"
                assert page.locator(".demo").count()==int(mode=="demo")
                picker = page.locator("details").filter(has=page.get_by_role("navigation", name="Role ve vysílání", include_hidden=True)).first
                picker.locator("summary").first.click()
                picker.get_by_role("link", name="Hosté", exact=True).click()
                assert page.url.endswith("/role/hoste/")
                page.get_by_role("link", name="Základní pohled").click()
                assert page.locator(".instrument").count() == 2
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=str(args.screenshots/f"{mode}-{size}.png"))
                page.locator(".history").screenshot(path=str(args.screenshots/f"trend-{mode}-{size}.png"))
                page.keyboard.press("Tab")
                expect(page.locator(".skip")).to_be_focused()
                assert page.locator(".skip").evaluate("(el)=>getComputedStyle(el).outlineStyle!=='none'")
                selection = data["views"]["prehled"]["filters"]["externi"]
                for axis in ("economic", "cultural"):
                    value = selection["summary"]["axes"][axis]["time"]["index"]
                    dial = page.locator(f'.instrument svg[data-axis="{axis}"]')
                    if value is None:
                        expect(dial).to_have_attribute("data-value", "unknown")
                        assert dial.locator(".needle").count() == 0
                    else:
                        assert float(dial.get_attribute("data-value")) == value
                        assert dial.locator(".needle").count() == 1
                page.get_by_role("link", name="Detail · Ekonomická osa").click()
                expect(page.locator("#detail-economic")).to_have_js_property("open", True)
                if mode == "demo":
                    org = page.locator(".organizations li").filter(has_text="Modelový ústav")
                    expected = {row["airing"] for row in selection["credits"] if row["represents"] == "ustav"}
                    expect(org.locator(".org-name small")).to_have_text(f"{len(expected)} doložených vysílání")
                    assert org.locator('svg[data-axis="economic"]').get_attribute("data-value") == "-1"
                    org.get_by_role("link", name="Modelový ústav").click()
                    expect(page.locator("h1")).to_have_text("Modelový ústav")
                    page.get_by_role("link", name="Přehled stanice").click()
                    page.locator(".directory-grid a").first.click()
                    expect(page.locator(".crumb")).to_contain_text("Pořad")
                    page.get_by_role("link", name="Přehled stanice").click()
                    page.locator(".history svg a").first.focus()
                    page.keyboard.press("Enter")
                    expect(page.locator("h1")).to_have_text("Podklady k bodu trendu")
                    page.get_by_role("link", name="Přehled stanice").click()
                    page.get_by_role("link", name="Detail · Ekonomická osa").click()
                    page.locator('a[href="#economic-bin--1"]').click()
                    panel = page.locator("#economic-bin--1")
                    expect(panel).to_have_js_property("open", True)
                    panel.locator('a[href^="/vysilani/"]').first.click()
                    page.get_by_role("link",name="Podklad pro skóre").first.click()
                    page.get_by_role("link",name="Otevřít původní doklad").click()
                    assert page.url.endswith("/metodika/#doklad-model")
                if mode == "observed" and data.get("researchWindow"):
                    audit = data["researchWindow"]
                    page.get_by_role("link", name="Vysílání a podklady pro minutáž ↗").click()
                    expect(page.locator("tbody tr")).to_have_count(len(data["airtime"]))
                    expect(page.get_by_role("link", name="Nahrávka ↗").first).to_have_attribute("href", data["airtime"][0]["recording"])
                    page.get_by_role("link", name="Přehled stanice").click()
                    page.get_by_role("link", name="Podklady k hodnotě · Kulturní osa").click()
                    detail = page.locator("#detail-cultural")
                    expect(detail).to_have_js_property("open", True)
                    detail.get_by_text("Rozpis podle pořadů", exact=True).click()
                    expect(detail.locator("tbody tr")).to_have_count(len(audit["shows"]))
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    detail.screenshot(path=str(args.screenshots/f"research-{mode}-{size}.png"))
                if mode == "observed" and data["broadcasts"]:
                    page.goto(base + "/")
                    page.get_by_role("link", name="Díly a nahrávky ↗").click()
                    expect(page.locator("h1")).to_have_text("Pořady a zastoupené organizace")
                    recording = data["broadcasts"][0]
                    panel = page.locator(f"#dil-{recording['slots'][0]['id']}")
                    panel.locator(":scope > summary").click()
                    expect(panel.get_by_role("link", name="Nahrávka ČRo ↗")).to_have_attribute(
                        "href", recording["source"])
                    assert panel.locator("[data-airings] > li").count() == len(recording["slots"])
                    bounded = next((clip for clip in recording.get("clips", []) if clip.get("editionWindows")), None)
                    if bounded:
                        clip_row = panel.locator("li").filter(has=page.get_by_role("link", name=bounded["topic"] + " ↗", exact=True))
                        disclosure = clip_row.locator("details")
                        disclosure.locator(":scope > summary").focus()
                        page.keyboard.press("Enter")
                        expect(disclosure).to_have_js_property("open", True)
                        page.keyboard.press("Tab")
                        start, end = bounded["editionWindows"][0]
                        expect(page.locator(":focus")).to_have_attribute(
                            "href", f"{recording['creditAudio']['url']}#t={start:g},{end:g}")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if mode == "observed":
                    if data.get("stationCues"):
                        hour = data["stationCues"][0]
                        page.goto(base + "/porady/")
                        page.get_by_role("link", name="Přejít na příspěvky v hodinových záznamech").click()
                        section = page.locator("#hodinove-zaznamy")
                        expect(section.locator("details")).to_have_count(len(data["stationCues"]))
                        disclosure = section.locator("details").first
                        disclosure.locator("summary").focus()
                        page.keyboard.press("Enter")
                        expect(disclosure).to_have_js_property("open", True)
                        cue = hour["segments"][0]
                        for key, label in (("intro", "Začátek"), ("exit", "Závěr")):
                            start, end = cue[key]
                            expect(disclosure.get_by_role("link", name=re.compile("^" + label)).first).to_have_attribute(
                                "href", f"{hour['audio']['url']}#t={start},{end}")
                    if any(ep["organizations"] for ep in data["broadcasts"]):
                        page.goto(base + "/porady/#organizace")
                        query = page.get_by_role("searchbox", name="Hledat podle názvu organizace")
                        query.fill("neni-takova-organizace-999")
                        expect(page.locator("#org-count")).to_have_text("Nalezené organizace: 0")
                        first = page.locator("[data-organization]").first
                        page.evaluate("(id) => { location.hash = id; }", first.get_attribute("id"))
                        expect(first).to_be_visible()
                        expect(first).to_have_js_property("open", True)
                        expect(first.locator("svg[data-axis]")).to_have_count(2)
                        expect(query).to_have_value("")
                        first.screenshot(path=str(args.screenshots / f"organization-{mode}-{size}.png"))
                    page.get_by_role("link", name="Instituce", exact=True).click()
                    for profile in data["institutions"]:
                        card = page.locator("article#" + profile["id"])
                        expect(card.get_by_role("heading")).to_have_text(profile["name"])
                        expect(card.get_by_role("link", name="Původní podklad ↗")).to_have_attribute("href", profile["publication"])
                        if profile.get("verification"):
                            expect(card.get_by_role("link", name="Porovnání a zdrojové nahrávky ↗")).to_have_attribute(
                                "href", profile["verification"]["source"])
                            card.screenshot(path=str(args.screenshots / f"institution-{profile['id']}-{size}.png"))
                        expect(card.get_by_role("link", name=profile["example"]["topic"], exact=False)).to_have_attribute("href", profile["example"]["url"])
                page.get_by_role("link",name="Archiv",exact=True).click()
                assert page.locator("tbody tr").count()==30
                assert not errors,errors
                page.close()
            browser.close()
    finally:
        server.shutdown()


if __name__=="__main__":
    main()
