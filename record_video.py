"""Record the ParityPilot demo walkthrough with Playwright (1440x900 webm)."""
import time
from playwright.sync_api import sync_playwright

URL = "http://localhost:8501"
OUT = "/tmp/paritypilot/video"


def scroll_to(pg, selector, pause=1.2):
    try:
        pg.locator(selector).first.scroll_into_view_if_needed(timeout=4000)
    except Exception:
        pass
    pg.wait_for_timeout(int(pause * 1000))


def wheel(pg, dy, steps=6):
    for _ in range(steps):
        pg.mouse.wheel(0, dy // steps)
        pg.wait_for_timeout(120)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900},
                        record_video_dir=OUT,
                        record_video_size={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.goto(URL)
    pg.wait_for_selector("text=ParityPilot", timeout=20000)
    pg.wait_for_timeout(2500)

    # 1. supply: linger on COBOL + input
    scroll_to(pg, "text=1. Supply - legacy module + sample input", 1.5)
    wheel(pg, 500)
    pg.wait_for_timeout(1500)
    scroll_to(pg, "text=E0003 is the trap", 2.0)

    # 2. translate
    scroll_to(pg, "text=2. Translate - Gemini explains and drafts the Python", 1.0)
    pg.get_by_role("button", name="Explain + Translate with Gemini").click()
    pg.wait_for_selector("text=MAIN-PARA", timeout=30000)
    pg.wait_for_timeout(1200)
    scroll_to(pg, "text=MAIN-PARA", 1.6)
    scroll_to(pg, "text=Translated Python (human-editable before any run)", 2.0)

    # 3. parity check
    scroll_to(pg, "text=3. Verify - run BOTH programs on the same input", 0.8)
    pg.get_by_role("button", name="Run parity check").click()
    pg.wait_for_selector("text=Output parity", timeout=60000)
    pg.wait_for_timeout(800)
    scroll_to(pg, "text=Output parity", 2.5)
    scroll_to(pg, "text=MISMATCH", 2.5)
    scroll_to(pg, "text=record(s) diverge", 2.0)

    # 4. repair
    scroll_to(pg, "text=4. Repair - the diff goes back to Gemini", 1.0)
    pg.get_by_role("button", name="Repair with Gemini").click()
    pg.wait_for_selector("text=Repair diagnosis", timeout=60000)
    pg.wait_for_timeout(1000)
    # run parity again on repaired code
    scroll_to(pg, "text=3. Verify - run BOTH programs on the same input", 0.8)
    pg.get_by_role("button", name="Run parity check").click()
    pg.wait_for_selector("text=100.0%", timeout=60000)
    pg.wait_for_timeout(800)
    scroll_to(pg, "text=Ready for human accept", 2.5)

    # 5. review accept
    scroll_to(pg, "text=5. Review - a human accepts, edits or rejects", 1.0)
    pg.get_by_text("Accept", exact=True).click()
    pg.wait_for_timeout(2000)
    scroll_to(pg, "text=Download evidence report", 2.5)

    # 6. robustness
    scroll_to(pg, "text=Robustness: invalid input and API-failure handling", 1.0)
    pg.get_by_text("Robustness: invalid input and API-failure handling").click()
    pg.wait_for_timeout(800)
    pg.get_by_role("button", name="Run with empty input").click()
    pg.wait_for_selector("text=Input file is empty", timeout=30000)
    pg.wait_for_timeout(2500)

    ctx.close()
    b.close()
print("recorded")
