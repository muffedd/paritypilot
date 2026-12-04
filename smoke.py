import sys, time
from playwright.sync_api import sync_playwright

URL = "http://localhost:8501"
shots = sys.argv[1:] or ["smoke_initial"]

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(URL)
    pg.wait_for_timeout(6000)
    pg.screenshot(path=f"/tmp/paritypilot/shots/{shots[0]}.png", full_page=True)
    b.close()
print("ok")
