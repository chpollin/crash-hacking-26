"""Exercise the local versions and their shared record in Chrome."""

import argparse

from playwright.sync_api import expect, sync_playwright


def check(base: str) -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(base_url=base)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("https://**", lambda route: route.abort())
        for width, height in [(360, 740), (1280, 800)]:
            page.set_viewport_size({"width": width, "height": height})
            page.goto("/#development")
            expect(page.locator("#development")).to_be_in_viewport()
            assert page.evaluate("document.documentElement.scrollWidth") == width
            expect(page.locator(".tile")).to_have_count(3)

        for label in ["early cube", "published cube"]:
            page.goto("/#development")
            page.get_by_role("link", name=label, exact=True).click()
            drawer = page.locator("#drawer")
            expect(drawer).to_contain_text("Skapuliermadonna")
            if label == "published cube":
                drawer.locator(".rec-toggle").first.click()
                expect(drawer).to_contain_text("Matched by name")
            expect(drawer).to_contain_text("Graz")

        for view in ["map", "cube", "explore"]:
            page.goto("/")
            page.locator(f'a[href="?view={view}"]').first.click()
            expect(page.locator("#view")).not_to_be_empty()
            assert f"view={view}" in page.url

        page.goto("/collections/?view=collections")
        expect(page.locator("body")).to_contain_text("Albertina")
        page.goto("/collections/?view=ledger")
        expect(page.locator("body")).to_contain_text("Mosaic")
        page.goto("/basel/")
        page.get_by_role("button", name="Reverse order").click()
        expect(page.locator("#graph b").first).to_have_text("GND 4004617-5")
        page.route("**/data/bins.json", lambda route: route.fulfill(status=503))
        page.goto("/")
        expect(page.get_by_role("alert")).to_contain_text("could not be loaded")
        page.unroute("**/data/bins.json")
        page.get_by_text("Retry").click()
        expect(page.locator(".tile")).to_have_count(3)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    check(parser.parse_args().base)
