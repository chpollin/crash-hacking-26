"""Verify the standalone Basel comparison with local Chrome and Playwright."""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def check(directory: Path):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.route("https://**", lambda route: route.abort())
        page.route("http://**", lambda route: route.abort())
        for width in (320, 360, 1280):
            page.set_viewport_size({"width": width, "height": 800})
            page.goto((directory / "index.html").resolve().as_uri())
            page.evaluate("document.fonts.ready")
            order = ["GeoNames 2661604", "GeoNames 7285161", "GND 4004617-5"]
            for expected in (order, order[::-1], order):
                assert page.locator("#graph b").all_inner_texts() == expected
                assert page.locator(".mark").all_inner_texts() == ["No ID", *order[:2]]
                assert (
                    page.locator(".row small").first.inner_text()
                    == "Proposed for all records"
                )
                for summary in page.locator("summary").all():
                    summary.press("Enter")
                    assert page.locator("details[open] a").count() == 1
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    )
                    page.wait_for_function(
                        """() => {
                      const paths = document.querySelectorAll('path:not(.halo)');
                      const records = document.querySelectorAll('details[data-link]');
                      const centre = e => e.getBoundingClientRect().top + e.getBoundingClientRect().height/2;
                      return paths.length === 2 && records.length === 2 && [...records].every((r,i)=>{
                        const p = paths[i], top = p.ownerSVGElement.getBoundingClientRect().top;
                        const target = document.getElementById(r.dataset.link);
                        return target.querySelector('b').textContent === r.querySelector('.mark').textContent &&
                          Math.abs(p.getPointAtLength(0).y + top - centre(r.querySelector('summary'))) < 1 &&
                          Math.abs(p.getPointAtLength(p.getTotalLength()).y + top - centre(target)) < 1;
                      });
                    }""",
                        timeout=3000,
                    )
                    summary.press("Enter")
                page.locator("button").press("Space")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    check(parser.parse_args().directory)
