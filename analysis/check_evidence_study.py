"""Run against the loopback experiment with the optional local Playwright installation."""

import argparse
import json
from itertools import product
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8786/"
LAYERS = ["Catalogue", "Interpretation", "Enrichment"]


def check(out: Path):
    out.mkdir(exist_ok=True, parents=True)
    evidence = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        for width, height in [(1280, 800), (360, 740)]:
            for view in ("field", "layer"):
                page = browser.new_page(viewport={"width": width, "height": height})
                page.set_default_timeout(4000)
                url = f"{BASE}?view={view}"
                page.goto(url)
                page.wait_for_selector("summary")
                cases = page.request.get(BASE + "cases.json").json()
                assert len(cases) == 4

                def shot(state, page=page, prefix=f"{view}-{width}"):
                    page.screenshot(path=out / f"{prefix}-{state}.png", full_page=True)

                shot("initial")
                for name, item in cases.items():
                    page.select_option("#record", name)
                    for flags in product([False, True], repeat=3):
                        for layer, on in zip(LAYERS, flags, strict=True):
                            page.locator(f'input[value="{layer}"]').set_checked(on)
                        assert page.locator("h1").inner_text() == item["title"]
                        assert page.evaluate(
                            "document.documentElement.scrollWidth <= innerWidth"
                        )
                        assert page.evaluate("document.documentElement.lang") == "en"
                        text = page.locator("#claims").inner_text()
                        rows = page.locator("details").evaluate_all(
                            "els=>els.map(e=>[e.dataset.field,e.querySelector('summary').innerText,e.querySelector('div').textContent])"
                        )
                        key = (name, flags)
                        # Layouts group rows differently. Compare the set of facts a reader can inspect.
                        originals = {r[0] for r in rows}
                        facts = set()
                        for f, values in item["fields"].items():
                            if flags[0]:
                                assert f in originals
                            if f in originals:
                                assert any(
                                    " / ".join(values) in r[2]
                                    for r in rows
                                    if r[0] == f
                                )
                                facts.add(f)
                        body = page.locator("#claims").text_content()
                        assert ("The project assigns creation" in body) == flags[1]
                        if flags[0] or flags[1]:
                            assert str(item["time"]["start"]) in text
                        for place in item["places"]:
                            if any(flags):
                                assert place["label"] in text
                            if flags[1]:
                                assert place["rule"] in page.locator(
                                    "details"
                                ).evaluate_all("els=>els.map(e=>e.dataset.rule)")
                                facts.add(place["rule"])
                            if flags[2]:
                                if place["uri"]:
                                    assert (
                                        page.locator("#claims a").first.get_attribute(
                                            "href"
                                        )
                                        == place["uri"]
                                    )
                                    assert (
                                        "Disputed GeoNames ID"
                                        if "geonames" in place["uri"]
                                        else "Disputed GND ID"
                                    ) in text
                                    assert (
                                        "field contains the identifier"
                                        if place["inField"]
                                        else "absent from this field"
                                    ) in body
                                else:
                                    assert "No linked ID" in text
                                facts.add(place["uri"] or "unlinked")
                            else:
                                assert page.locator("#claims a").count() == 0
                        assert sorted(facts) == evidence.setdefault(key, sorted(facts))
                        if name == "print" and not any(flags):
                            shot("empty")
                    if name == "print":
                        shot("full")
                        page.locator("details").filter(
                            has_text="Disputed GeoNames ID"
                        ).locator("summary").click()
                        assert (
                            "absent from this field"
                            in page.locator("details[open]").inner_text()
                        )
                        shot("link")
                        page.get_by_text("Same place entry: Basel / Concert").click()
                        page.wait_for_selector("summary")
                        assert page.locator("#record").input_value() == "concert"
                        assert (
                            "field contains the identifier"
                            in page.locator("#claims").text_content()
                        )
                        page.go_back()
                        page.wait_for_selector("summary")
                        assert page.locator("#record").input_value() == "print"
                        if not page.locator("details[open]").count():
                            page.locator("details").filter(
                                has_text="Disputed GeoNames ID"
                            ).locator("summary").click()
                        page.locator("details[open] summary").click()
                        page.locator("summary").first.focus()
                        page.keyboard.press("Enter")
                        assert page.locator("details[open]").count() == 1
                        shot("evidence")
                        page.reload()
                        page.wait_for_selector("summary")
                        assert page.locator("#record").input_value() == "print"
                        assert page.locator("input:checked").count() == 3
                page.get_by_role("button", name="Reset layers").click()
                assert page.locator("input:checked").count() == 1
                page.route(
                    "**/cases.json", lambda route: route.fulfill(status=404, body="")
                )
                page.reload()
                page.wait_for_selector("text=Records unavailable")
                assert not page.locator("form").is_visible()
                shot("error")
                page.close()
        browser.close()
    print(len(evidence) * 4, "states checked")
    (out / "answers.json").write_text(
        json.dumps(
            {k: rows for (k, flags), rows in evidence.items() if all(flags)},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    check(parser.parse_args().out)
