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

            page.get_by_role("link", name="early cube", exact=True).click()
            page.wait_for_url("**/early/?view=cube*")
            drawer = page.locator("#drawer")
            record = "6a89e433-72fe-4496-8114-bf901df57b1d"
            expect(drawer).to_contain_text("Skapuliermadonna", timeout=25000)
            for target in ["/first/", "/early/", "/published/", "/"]:
                page.locator("#versions select").select_option(target)
                page.locator("#versions button").click()
                expect(page.locator("#versions select")).to_have_value(target)
                expect(drawer).to_contain_text("Skapuliermadonna", timeout=25000)
                assert record in page.url
                if target in ("/published/", "/"):
                    card = drawer.locator("#rec-" + record)
                    expect(card.locator(".rec-toggle")).to_have_attribute(
                        "aria-expanded", "true"
                    )
                    expect(card).to_contain_text("Graz, Matched by name")
            page.locator("#versions a").click()
            expect(page.locator("#development")).to_be_in_viewport()

        page.goto("/?view=cube&window=-42.5,26.176,77.5,79.824")
        expect(page.locator(".opt .glyph")).to_have_count(4)
        chart = page.locator(".band-plot canvas")
        chart.press("End")
        expect(page.locator(".band-reading")).to_contain_text("2020")
        expect(page.locator(".band-und").first).to_contain_text("631")
        expect(page.locator(".band-und").last).to_contain_text("2,009")
        page.locator(".band-half").click()
        expect(page.locator(".band")).to_be_hidden()
        page.wait_for_url("**/*part=date-only*")

        for view in ["map", "cube", "explore"]:
            page.goto("/")
            page.locator(f'a[href="?view={view}"]').first.click()
            expect(page.locator("#view")).not_to_be_empty()
            page.wait_for_url(f"**/*view={view}*")

        page.goto("/collections/?view=collections")
        expect(page.locator("body")).to_contain_text("Albertina")
        page.goto("/collections/?view=ledger")
        expect(page.locator("body")).to_contain_text("Mosaic")
        if page.locator('#versions option[value="/offline/"]').count():
            page.goto("/offline/?view=cube&open=geonames-2761367")
            expect(page.locator("#drawer")).to_contain_text("Wien", timeout=25000)
        page.goto("/pilot/")
        expect(page.locator("#versions")).to_have_count(0)
        page.goto("/basel/")
        reverse = page.get_by_role("button", name="Reverse order")
        reverse.click()
        expect(page.locator("#graph b").first).to_have_text("GND 4004617-5")
        reverse.click()
        expect(page.locator("#graph b").first).to_have_text("GeoNames 2661604")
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
