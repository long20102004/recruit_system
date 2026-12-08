import sys
from playwright.sync_api import sync_playwright
OUT, BASE = sys.argv[1], "http://localhost:5173"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
    pg.goto(f"{BASE}/login")
    pg.locator("input[type=email]").first.fill("recruiter@hirelens.local")
    pg.locator("input[type=password]").first.fill("demo1234")
    pg.get_by_role("button", name="Đăng nhập", exact=True).click()
    pg.wait_for_timeout(3000)
    pg.goto(f"{BASE}/recruiter/matching"); pg.wait_for_timeout(5000)
    heads = pg.get_by_text("#2 • NGUYEN VAN HOC", exact=False)
    print("rank2 found:", heads.count())
    pg.get_by_role("button", name="Vì sao?").nth(1).click()
    pg.get_by_text("Đang tải giải thích").wait_for(state="detached", timeout=600000)
    pg.wait_for_timeout(2000)
    pg.screenshot(path=f"{OUT}/H6-10_ranking_explain.png"); print("saved explain")
    b.close()
