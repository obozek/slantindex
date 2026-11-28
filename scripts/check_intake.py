"""Submit one labelled synthetic receipt through the published form in Chromium."""
from uuid import UUID

from playwright.sync_api import sync_playwright


def main():
    with sync_playwright() as driver:
        browser = driver.chromium.launch()
        page = browser.new_page()
        base = "https://slantindex-plus.pages.dev"
        assert page.goto(base + "/opravy/").ok
        page.get_by_label("Cesta ke stránce s chybou").fill("/archiv/")
        page.get_by_label("Co potřebuje opravu a proč?").fill(
            "Syntetická kontrola provozu SlantIndexu. Nejde o podnět čtenáře.")
        with page.expect_response(base + "/api/corrections") as response:
            page.get_by_role("button", name="Odeslat soukromý podnět").click()
        assert response.value.status == 201, response.value.status
        print("SYNTHETIC_RECEIPT", UUID(response.value.text().split()[-1]))
        browser.close()


if __name__ == "__main__":
    main()
