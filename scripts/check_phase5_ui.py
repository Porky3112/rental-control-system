"""Offline Edge smoke test. Requires Playwright and never contacts the API."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright


STATIC = Path(__file__).resolve().parents[1] / "app/static"


def respond(route):
    path = route.request.url.removeprefix("http://localhost/")
    if path in ("", "static/modules.js", "static/app.js", "static/styles.css"):
        route.fulfill(path=STATIC / (path.split("/")[-1] or "index.html"))
    elif path == "api/finance/monthly-summary?year=2026&month=12":
        values = dict(billed="1000.00", fees="1.00", paid="250.00", outstanding="751.00")
        route.fulfill(json=dict(as_of="2026-12-16", totals=values,
                                properties=[dict(name="Casa <B>", property_id=9, **values)]))
    elif path == "api/finance/monthly-summary?year=2027&month=01":
        route.fulfill(json=dict(properties=[]))
    elif path.startswith("api/"):
        route.fulfill(status=403, json={"detail": "Acceso denegado"})
    else:
        route.fulfill(body="")


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="msedge")
    page = browser.new_page()
    page.route("**/*", respond)
    page.goto("http://localhost/")
    page.evaluate("""() => {
        currentUser = {role:'admin'};
        $('app').hidden = $('portfolio-module').hidden = false;
    }""")
    page.click('[aria-controls="portfolio-module"]')
    selector = page.locator("#portfolio-month")
    selector.fill("2026-12")
    expect(page.locator("#portfolio-results tbody th")).to_have_text("Casa <B> (#9)")
    expect(page.locator("#portfolio-results tfoot td").last).to_contain_text("751")
    selector.fill("2027-01")
    expect(page.locator("#portfolio-status")).to_contain_text("No hay obligaciones")
    expect(page.locator("#portfolio-results table")).to_have_count(0)
    selector.fill("2027-02")
    expect(page.locator("#portfolio-status")).to_have_text("Acceso denegado")
    browser.close()
