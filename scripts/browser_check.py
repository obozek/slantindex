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
                    disputed = next((applied["assessment"] for row in selection["credits"]
                                     for applied in row["axes"].values()
                                     if applied["status"] == "disputed" and applied["assessment"]), None)
                    if disputed:
                        evidence = page.locator(f'.credits a[href="/posudek/{disputed}/"]').first
                        expect(evidence).to_contain_text("rozporné podklady")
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
                    page.get_by_role("link",name="Podklad posouzení").first.click()
                    page.get_by_role("link",name="Otevřít původní doklad").click()
                    assert page.url.endswith("/metodika/#doklad-model")
                if mode == "observed" and data.get("researchWindow"):
                    audit = data["researchWindow"]
                    page.locator('.coverage-overview a[href="/minuty/"]').click()
                    expect(page.locator("tbody tr")).to_have_count(len(data["airtime"]))
                    expect(page.get_by_role("link", name="Nahrávka ↗").first).to_have_attribute("href", data["airtime"][0]["recording"])
                    page.get_by_label("Vysílací termíny", exact=True).select_option("bez-minut")
                    untimed = [r for r in data["airtime"] if r["externalGuests"] and r["minutes"] == 0]
                    expect(page.locator("tr[data-minutes]:visible")).to_have_count(len(untimed))
                    page.reload()
                    expect(page.get_by_label("Vysílací termíny", exact=True)).to_have_value("bez-minut")
                    page.get_by_role("link", name="Přehled stanice").click()
                    page.get_by_role("link", name="Podklady k hodnotě · Kulturní osa").click()
                    detail = page.locator("#detail-cultural")
                    expect(detail).to_have_js_property("open", True)
                    detail.get_by_text("Rozpis podle pořadů", exact=True).click()
                    expect(detail.locator("tbody tr")).to_have_count(len(audit["shows"]))
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    detail.screenshot(path=str(args.screenshots/f"research-{mode}-{size}.png"))
                    if audit["shows"]:
                        show, totals = next(iter(audit["shows"].items()))
                        detail.get_by_role("link", name=show, exact=True).click()
                        sample = page.locator("#minutaz")
                        expect(page.locator("h1")).to_have_text(show)
                        expect(sample.locator("time").first).to_have_attribute("datetime", audit["first"])
                        expect(sample.locator("time").last).to_have_attribute("datetime", audit["last"])
                        displayed = [float("".join(text.split()).replace(",", "."))
                                     for text in sample.locator("dd").all_text_contents()]
                        assert displayed == [totals[k] for k in ("guests", "episodes", "airings", "minutes")]
                        expected = [r for r in data["airtime"] if r["show"] == show]
                        if expected:
                            sample.locator("summary").click()
                            expect(sample.locator("tbody tr")).to_have_count(len(expected))
                            expect(sample.get_by_role("link", name="Nahrávka ↗").first).to_have_attribute("href", expected[0]["recording"])
                        page.get_by_role("link", name="Detail · Ekonomická osa").click()
                        expect(page.locator("#detail-economic").get_by_role("link", name="Počty hostů a minuty ve zpracovaném vzorku")).to_have_attribute("href", "#minutaz")
                        roles = page.locator("details").filter(has=page.get_by_role("navigation", name="Role ve vysílání", include_hidden=True))
                        roles.locator("summary").click()
                        roles.get_by_role("link", name="Moderování", exact=True).click()
                        expect(page.locator("#minutaz")).to_have_count(0)
                if mode == "observed" and data["broadcasts"]:
                    page.goto(base + "/")
                    page.get_by_role("link", name="Díly a nahrávky ↗").click()
                    expect(page.locator("h1")).to_have_text("Pořady a zastoupené organizace")
                    recording = data["broadcasts"][0]
                    panel = page.locator(f"#dil-{recording['slots'][0]['id']}")
                    query = page.get_by_role("searchbox", name="Hledat pořad, téma, organizaci nebo hosta")
                    query.fill("nenalezeny-dil-999")
                    expect(page.locator("#recording-count")).to_have_text("Nalezené díly: 0")
                    page.evaluate("(id) => { location.hash = id; }", panel.get_attribute("id"))
                    expect(panel).to_have_js_property("open", True)
                    expect(query).to_have_value("")
                    expect(panel.get_by_role("link", name="Nahrávka ČRo ↗")).to_have_attribute(
                        "href", recording["source"])
                    page.goto(base + "/porady/#" + panel.get_attribute("id"))
                    page.reload()
                    expect(panel).to_have_js_property("open", True)
                    expect(panel.get_by_role("link", name="Nahrávka ČRo ↗")).to_be_visible()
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
                    if data["institutions"]:
                        page.get_by_role("link", name="Instituce", exact=True).click()
                    for profile in data["institutions"]:
                        assert page.goto(base + "/instituce/").ok
                        page.locator(f'li[id="{profile["id"]}"]').get_by_role("link", name=profile["name"], exact=True).click()
                        card = page.locator("main")
                        expect(card.locator("h1")).to_have_text(profile["name"])
                        expect(card.locator("svg[data-axis]")).to_have_count(2)
                        expect(card.get_by_role("link", name="Původní podklad ↗")).to_have_attribute("href", profile["publication"])
                        if profile.get("verification"):
                            expect(card.get_by_role("link", name="Porovnání a zdrojové nahrávky ↗")).to_have_attribute(
                                "href", profile["verification"]["source"])
                            card.screenshot(path=str(args.screenshots / f"institution-{profile['id']}-{size}.png"))
                        expect(card.get_by_role("link", name=profile["example"]["topic"] + " ↗", exact=True)).to_have_attribute("href", profile["example"]["url"])
                    assessments = (data.get("researchWindow") or {}).get("assessments", {})
                    if "paq-research-economic-2025" in assessments:
                        assert page.goto(base + "/instituce/").ok
                        paq = page.locator("li#paq-research")
                        paq.get_by_role("link", name="Ekonomická osa · +1", exact=True).click()
                        source = assessments["paq-research-economic-2025"]["evidence"]["url"]
                        expect(page.locator("main a[href=" + repr(source) + "]")).to_be_visible()
                    if "alarm-cultural-2026-11" in assessments:
                        assessment = 'a[href="/posudek/alarm-cultural-2026-11/"]'
                        for path, container in (
                            ("/instituce/", "li#alarm"),
                            ("/instituce/alarm/", "main"),
                            ("/porady/#org-alarm", "#org-alarm"),
                        ):
                            assert page.goto(base + path).ok
                            expect(page.locator(container).locator(assessment)).to_have_text(
                                "Kulturní osa · nedostatek podkladů")
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert page.goto(base + "/hoste/").ok
                personal = page.locator('#guest-list a[href="/posudek/apolena-rychlikova-economic-2026/"]')
                if "apolena-rychlikova-economic-2026" in (data.get("researchWindow") or {}).get("assessments", {}):
                    expect(personal).to_have_text("Ekonomická osa · +1")
                if page.locator('a[href="/hoste/pavel-vana/"]').count():
                    query = page.get_by_role("searchbox", name="Vyhledat hosta")
                    query.fill("vana   pavel")
                    rows = page.locator("#guest-list li:visible")
                    expect(rows).to_have_count(1)
                    expect(rows.first).to_contain_text("Pavel Váňa")
                    expect(rows.first.get_by_role("link", name="Matematicko-fyzikální fakulta Univerzity Karlovy")).to_be_visible()
                    query.fill("")
                if page.locator('a[href="/hoste/daniela-kolenovska/"]').count():
                    row = page.locator("#guest-list li").filter(has=page.get_by_role("link", name="Daniela Kolenovská"))
                    workplace = "Institut mezinárodních studií Fakulty sociálních věd Univerzity Karlovy"
                    expect(row).to_contain_text(workplace)
                    row.get_by_role("link", name="Daniela Kolenovská").click()
                    affiliation = page.get_by_role("region", name="Vazby na instituce")
                    expect(affiliation).to_contain_text(workplace)
                    expect(affiliation.get_by_role("link", name="Univerzita Karlova")).to_be_visible()
                    assert page.goto(base + "/hoste/").ok
                if page.locator(".profile-list img").count():
                    page.locator(".profile-list a").filter(has=page.locator("img")).first.click()
                    expect(page.locator(".profile-heading img")).to_be_visible()
                    assert page.locator(".profile-heading img").evaluate("image => image.naturalWidth > 0")
                    expect(page.locator("svg[data-axis]")).to_have_count(2)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.screenshot(path=str(args.screenshots / f"guest-{mode}-{size}.png"))
                    terms = page.get_by_role("list", name="Termíny v programu ČRo")
                    if terms.count():
                        name = page.locator("main h1").inner_text()
                        # The last listed slot can be a repeat on a different Prague day.
                        link = terms.last.get_by_role("link").last
                        target = link.get_attribute("href").split("#")[1]
                        link.click()
                        page.locator("#" + target).get_by_role("link", name=name, exact=True).click()
                        expect(page.locator("main h1")).to_have_text(name)
                    institution = page.locator('main a[href^="/instituce/"]')
                    if institution.count():
                        institution.last.click()
                        expect(page.locator("main h1")).to_be_visible()
                page.get_by_role("link",name="Archiv",exact=True).click()
                expect(page.locator("tr[id^='den-']")).to_have_count(len(data["days"]))
                if data.get("programmeInventory"):
                    expect(page.locator("#porady tbody tr")).to_have_count(len(data["programmeInventory"]))
                if mode == "observed":
                    day = data["days"][-1]["date"]
                    page.locator("#den-" + day + " th a").click()
                    expect(page.get_by_role("link", name="Denní data v JSON")).to_have_attribute("href", f"/den/{day}.json")
                    entries = (data.get("scheduleEntries") or {}).get(day)
                    if entries:
                        page.locator(".schedule summary").click()
                        expect(page.locator(".schedule tbody tr")).to_have_count(len(entries))
                        if page.locator(".schedule a").count():
                            page.locator(".schedule a").first.click()
                            expect(page.locator("li:target")).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    chamber = page.locator('a[href="/instituce/hospodarska-komora-cr/"]')
                    if chamber.count():
                        assert page.goto(base + "/instituce/hospodarska-komora-cr/").ok
                        window_count = page.get_by_role("link", name=re.compile(r"^Aktuální 30denní okno"))
                        expect(window_count).to_contain_text("spárované díly: 1 · termíny v programu: 1")
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                monday = data.get("additionalSchedules", {}).get("2026-11-30", {})
                if any(slot["id"] == 21384283 for slot in monday.get("airings", [])):
                    page.goto(base + "/den/2026-11-30/#termin-21384283")
                    book = page.locator("#termin-21384283")
                    expect(book).to_contain_text("Kateřina Svátková")
                    expect(book.locator('a[href^="/hoste/"]')).to_have_count(0)
                if not data["records"]["entity"] and any(slot["id"] == 21384264 for slot in monday.get("airings", [])):
                    page.goto(base + "/den/2026-11-30/#termin-21384264")
                    repeat = page.locator("#termin-21384264")
                    expect(repeat).to_contain_text("repríza")
                    repeat.get_by_role("link", name="Lubomír Kopeček", exact=True).click()
                    terms = page.get_by_role("list", name="Termíny v programu ČRo")
                    expect(terms.locator('a[href="/den/2026-11-30/#termin-21384264"]')).to_be_visible()
                saturday = data.get("additionalSchedules", {}).get("2026-11-28", {})
                if not data["records"]["entity"] and {21384057, 21384101} <= {a["id"] for a in saturday.get("airings", [])}:
                    assert page.goto(base + "/den/2026-11-28/").ok
                    for slot_id in (21384057, 21384101):
                        lab = page.locator(f"#termin-{slot_id}")
                        expect(lab.locator('a[href^="/hoste/"]')).to_have_text(["Jan Borovička", "Miroslav Kolařík"])
                        expect(lab).to_contain_text("· studentka")
                        expect(lab).to_contain_text("Moderování a autorství článku ČRo: Martina Mašková.")
                    lab.get_by_role("link", name="Jan Borovička").click()
                    expect(page.get_by_role("heading", level=1)).to_have_text("Jan Borovička")
                    expect(page.get_by_role("link", name="Obě pracoviště podle Ústavu jaderné fyziky AV ČR")).to_be_visible()
                    expect(page.get_by_text("Bez schváleného skóre", exact=True)).to_have_count(2)
                    terms = page.get_by_role("list", name="Termíny v programu ČRo")
                    expect(terms.locator("li").filter(has_text=" · repríza").get_by_role("link", name="21:33", exact=False)).to_be_visible()
                if not data["records"]["entity"] and any(slot["id"] == 21384078 for slot in saturday.get("airings", [])):
                    page.goto(base + "/den/2026-11-28/#termin-21384078")
                    row = page.locator("#termin-21384078")
                    expect(row.locator('a[href^="/hoste/"]')).to_have_text(["Anna Abramchuk", "Anna Datiashvili", "Maja Penčić"])
                    row.get_by_role("link", name="Anna Abramchuk", exact=True).click()
                    page.get_by_role("region", name="Vazby na instituce").get_by_role("link", name="Asociace MOST UA-CZ", exact=True).click()
                    expect(page.get_by_role("heading", level=1)).to_have_text("Asociace MOST UA-CZ")
                    expect(page.get_by_role("link", name="Anna Abramchuk", exact=True)).to_be_visible()
                if not data["records"]["entity"] and any(clip["slotId"] == 21383715 for clip in data["excerpts"]):
                    page.goto(base + "/den/2026-11-25/#cast-21383715")
                    excerpt = page.locator("#cast-21383715")
                    expect(excerpt.locator('a[href^="/hoste/"]')).to_have_text(["Aleš Bělohradský", "Petr Mach"])
                    excerpt.get_by_role("link", name="Petr Mach").click()
                    expect(page.locator("main h1")).to_have_text("Petr Mach")
                    expect(page.locator('main a[href*="#termin-"]')).to_have_count(0)
                    page.get_by_role("link", name="Doložená část pořadu").click()
                    expect(page.locator("details:target").get_by_role("link", name="Aleš Bělohradský")).to_be_visible()
                    expect(page.locator("details:target")).to_contain_text("Podpis článku ČRo: Daniela Vrbová, ntu.")
                if not data["records"]["entity"] and any(clip["slotId"] == 21383597 for clip in data["excerpts"]):
                    page.goto(base + "/den/2026-11-24/")
                    for block, name in [(21383597, "Filip Medelský"), (21383602, "Lukáš Týfa")]:
                        links = page.locator(f'#cast-{block} a[href^="/hoste/"]')
                        expect(links).to_have_text([name])
                        links.click()
                        expect(page.locator("main h1")).to_have_text(name)
                        day_link = page.locator('main a[href*="#cast-"]')
                        expect(day_link).to_have_attribute("href", f"/den/2026-11-24/#cast-{block}")
                        page.get_by_role("link", name="Doložená část pořadu").click()
                        parts = page.locator("details:target").get_by_role("list", name="Části podle programových bloků")
                        group = parts.get_by_role("listitem").filter(has=page.get_by_role("link", name=name))
                        expect(group.locator('a[href^="/hoste/"]')).to_have_count(1)
                        group.locator('a[href^="/den/"]').click()
                        expect(page.locator(f"#cast-{block}:target")).to_be_visible()
                if not data["records"]["entity"] and any(clip["slotId"] == 21383484 for clip in data["excerpts"]):
                    page.goto(base + "/den/2026-11-23/#cast-21383484")
                    block = page.locator("#cast-21383484")
                    expect(block.locator('a[href^="/hoste/"]')).to_have_text(["Martin Kupka", "Petra Vodová", "Radim Ivan"])
                    expect(block.locator("time")).to_have_text("07:10")
                    card = block.get_by_role("link", name="Karta ČRo")
                    expect(card).to_have_attribute("href", re.compile(r"^https://plus\.rozhlas\.cz/.*-9658294$"))
                    block.get_by_role("link", name="Petra Vodová").click()
                    expect(page.get_by_role("region", name="Vazby na instituce").get_by_role("link").first).to_have_attribute("href", "/instituce/univerzita-hradec-kralove/")
                    expect(page.get_by_text("Bez schváleného skóre", exact=True)).to_have_count(2)
                    page.get_by_role("link", name="Doložená část pořadu").click()
                    panel = page.locator("details:target")
                    expect(panel).to_contain_text("Hosté jednotlivých rozhovorů")
                    expect(panel).to_contain_text("Podpis článku ČRo: Martina Mašková, ntu.")
                if not data["records"]["entity"] and {21382343, 21383497} <= {
                    slot["id"] for episode in data["broadcasts"] for slot in episode["slots"]
                }:
                    page.goto(base + "/hoste/libor-vondracek/")
                    terms = page.get_by_role("list", name="Termíny v programu ČRo")
                    expect(terms).to_have_count(2)
                    for day, slot_id, guests, repeats in [
                        ("12", 21382343, ["Karel Haas", "Libor Vondráček"], 3),
                        ("23", 21383497, ["Libor Vondráček", "Mariana Novotná Nachtigallová"], 2),
                    ]:
                        first = page.locator(f'a[href="/den/2026-11-{day}/#termin-{slot_id}"]')
                        episode = terms.filter(has=first)
                        expect(episode.locator("li").filter(has_text=" · repríza")).to_have_count(repeats)
                        first.click()
                        row = page.locator(f"#termin-{slot_id}")
                        expect(row.locator('a[href^="/hoste/"]')).to_have_text(guests)
                        row.get_by_role("link", name="Libor Vondráček", exact=True).click()
                if not data["records"]["entity"] and any(slot["id"] == 21383095
                        for episode in data["broadcasts"] for slot in episode["slots"]):
                    page.goto(base + "/den/2026-11-19/#termin-21383095")
                    row = page.locator("#termin-21383095")
                    expect(row.locator('a[href^="/hoste/"]')).to_have_text(["Pavel Pospěch"])
                    expect(row).to_contain_text("pracoviště: Masarykova univerzita")
                    row.get_by_role("link", name="Pavel Pospěch").click()
                    terms = page.get_by_role("list", name="Termíny v programu ČRo")
                    expect(terms.locator("li").filter(has_text=" · repríza")).to_have_count(2)
                    page.get_by_role("region", name="Vazby na instituce").locator('a[href="/instituce/masarykova-univerzita/"]').click()
                    expect(page.get_by_role("link", name="Pavel Pospěch")).to_be_visible()
                if not data["records"]["entity"] and any(slot["id"] == 21382876
                        for episode in data["broadcasts"] for slot in episode["slots"]):
                    page.goto(base + "/den/2026-11-17/#termin-21382876")
                    row = page.locator("#termin-21382876")
                    expect(row.locator('a[href^="/hoste/"]')).to_have_text(["František Mikloško"])
                    row.get_by_role("link", name="KDH", exact=True).click()
                    expect(page.get_by_role("heading", level=1)).to_have_text("KDH")
                    expect(page.locator("figcaption a").first).to_have_text("Kresťanskodemokratické hnutie")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                sunday = data.get("additionalSchedules", {}).get("2026-11-29", {})
                sunday_slots = {airing["id"] for airing in sunday.get("airings", [])}
                if not data["records"]["entity"] and {21384139, 21384141}.issubset(sunday_slots):
                    assert page.goto(base + "/den/2026-11-29/").ok
                    # The article links both halves of Vertikála. The guests belong to different slots.
                    news = page.locator("#termin-21384139")
                    debate = page.locator("#termin-21384141")
                    expect(news.locator('a[href^="/hoste/"]')).to_have_text(["Daniel Mrázek"])
                    expect(debate.locator('a[href^="/hoste/"]')).to_have_text(["Benedikt Mohelník", "Petr Kratochvíl"])
                    expect(debate.get_by_role("link", name="Eva Hůlková")).to_be_visible()
                    expect(debate).not_to_contain_text("Podpis článku")
                if not data["records"]["entity"] and any(a["id"] == 21384154 for a in sunday.get("airings", [])):
                    page.goto(base + "/den/2026-11-29/#termin-21384154")
                    slot = page.locator("#termin-21384154")
                    expect(slot.locator('a[href^="/hoste/"]')).to_have_text(["Michael Romancov", "Milan Slezák", "Petr Knap"])
                    expect(slot.get_by_text("Moderování a autorství článku ČRo: Tomáš Pavlíček.", exact=True)).to_be_visible()
                    slot.get_by_role("link", name="Petr Knap").click()
                    expect(page.locator("main h1")).to_have_text("Petr Knap")
                    expect(page.locator('main a[href^="/instituce/"]')).to_have_count(0)
                    expect(page.get_by_role("link", name="iROZHLAS, rozhovor k normě Euro 7")).to_be_visible()
                page.get_by_role("link", name="Ověření", exact=True).click()
                expect(page.locator("h1")).to_have_text("Jak ověřit výsledky")
                expect(page.get_by_role("link", name="kontrolní skript")).to_have_attribute("href", "/verify_release.py")
                if data.get("textReviews"):
                    section = page.locator("#textove-doklady")
                    bundle = data["textReviews"]
                    scores = {key: review for key, review in bundle["assessments"].items()
                              if review["status"] == "scored" and review["score"] is not None}
                    if scores:
                        catalogue = section.locator("summary").filter(has_text="Použitelné číselné posudky")
                        catalogue.click()
                        expect(catalogue.locator("..").locator('a[href^="/posudek/"]')).to_have_count(len(scores))
                    expect(section.get_by_role("link", name="pokrytí skórem podle minut")).to_have_attribute(
                        "href", "#pokryti-os")
                    scored_counts = []
                    for axis, name in (("economic", "Ekonomická osa"), ("cultural", "Kulturní osa")):
                        rows = [row for row in bundle["decisions"] if row["axis"] == axis]
                        scored = [row for row in rows if row["status"] == "relevant"
                                  and row.get("assessment") in scores]
                        scored_counts.append(str(len(scored)))
                        axis_section = section.get_by_role("region", name=name)
                        if scored:
                            summary = axis_section.locator("summary").filter(has_text="Příspěvky s přiřazeným skóre")
                            summary.click()
                            disclosure = summary.locator("..")
                            expect(disclosure.locator('a[href^="/posudek/"]')).to_have_count(len(scored))
                            expect(disclosure.get_by_text("Bez váhy ve výpočtu", exact=False)).to_have_count(
                                sum(not row["slots"] for row in scored))
                            summary.click()
                        exclusions = [row for row in rows if row["status"] == "excluded"]
                        if exclusions:
                            summary = axis_section.locator("summary").filter(has_text="Doklady k vyřazením")
                            disclosure = summary.locator("..")
                            summary.click()
                            expect(disclosure.get_by_role("link", name="Doklad ČRo")).to_have_count(len(exclusions))
                            expect(disclosure.locator("q").first).not_to_be_empty()
                            summary.click()
                    expect(section.get_by_role("row").filter(has_text="Příspěvky s přiřazeným skóre")
                           .get_by_role("cell")).to_have_text(scored_counts)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors,errors
                page.close()
            browser.close()
    finally:
        server.shutdown()


if __name__=="__main__":
    main()
