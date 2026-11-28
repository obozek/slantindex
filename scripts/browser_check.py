"""Exercise the compiled site in Chromium at desktop and mobile sizes."""
import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--screenshots",type=Path,default=Path("build/screenshots"))
    args=parser.parse_args()
    data=json.loads((args.directory/"data.json").read_text())
    mode=data["mode"]
    args.screenshots.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(args.directory)))
    Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch()
            for size in [390,1280]:
                page=browser.new_page(viewport={"width":size,"height":900})
                errors=[]
                page.on("pageerror",lambda exc:errors.append(str(exc)))
                page.on("console",lambda msg:errors.append(msg.text) if msg.type=="error" else None)
                assert page.goto(base+"/").ok
                assert page.locator("html").get_attribute("lang")=="cs"
                assert page.locator(".demo").count()==int(mode=="demo")
                page.keyboard.press("Tab")
                assert page.locator(".skip").evaluate("(el)=>document.activeElement===el")
                assert page.locator(".skip").evaluate("(el)=>getComputedStyle(el).outlineStyle!=='none'")
                page.screenshot(path=str(args.screenshots/f"{mode}-{size}.png"))
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.get_by_role("link",name="Externí komentáře",exact=True).click()
                assert page.locator('[aria-current="page"]').inner_text()=="Externí komentáře"
                if mode=="demo":
                    expected=data["views"]["prehled"]["filters"]["komentatori"]["summary"]["axes"]["economic"]["time"]
                    cell=page.locator("#economic").locator("..").locator(".index")
                    if expected["index"] is None:
                        assert cell.inner_text()=="Index neurčen"
                    page.locator('a[href="#economic-bin--1"]').click()
                    panel=page.locator("#economic-bin--1")
                    expect(panel).to_have_js_property("open", True)
                    panel.locator('a[href^="/vysilani/"]').first.click()
                    page.get_by_role("link",name="Podklad pro skóre").first.click()
                    page.get_by_role("link",name="Otevřít původní doklad").click()
                    assert page.url.endswith("/metodika/#doklad-model")
                else:
                    measures = data["views"]["prehled"]["filters"]["komentatori"]["summary"]["axes"]
                    for axis, measure in measures.items():
                        indicator = page.locator(f'article[aria-labelledby="{axis}"] .index')
                        if measure["time"]["index"] is None:
                            expect(indicator).to_have_text("Index neurčen")
                        else:
                            expect(indicator).not_to_have_text("Index neurčen")
                if mode == "observed":
                    page.get_by_role("link", name="Instituce", exact=True).click()
                    for profile in data["institutions"]:
                        card = page.locator("article#" + profile["id"])
                        expect(card.get_by_role("heading")).to_have_text(profile["name"])
                        expect(card.get_by_role("link", name="Původní podklad ↗")).to_have_attribute("href", profile["publication"])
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
