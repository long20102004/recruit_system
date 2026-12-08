"""Real application by the author's account, then recruiter ranking with explanation (Hình 6.10).

    /tmp/opencode/dv/bin/python capture_c6_apply.py <out dir>
"""
import sys

from playwright.sync_api import sync_playwright

OUT, BASE = sys.argv[1], "http://localhost:5173"


def login(ctx, email, pw):
    pg = ctx.new_page()
    pg.goto(f"{BASE}/login")
    pg.locator("input[type=email]").first.fill(email)
    pg.locator("input[type=password]").first.fill(pw)
    pg.get_by_role("button", name="Đăng nhập", exact=True).click()
    pg.wait_for_timeout(3000)
    return pg


with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = login(ctx, "hocnguyen1102.work@gmail.com", "Hirelens@2026")
    pg.goto(f"{BASE}/candidate/matching")
    pg.wait_for_timeout(4000)
    pg.locator("xpath=//*[normalize-space(text())='Junior Backend Developer (Java)']"
               "/following::button[normalize-space()='Ứng tuyển'][1]").first.click()
    pg.wait_for_timeout(1500)
    pg.get_by_role("button", name="Gửi đơn ứng tuyển").click()
    pg.wait_for_timeout(4000)
    pg.goto(f"{BASE}/candidate/applications"); pg.wait_for_timeout(3000)
    pg.screenshot(path=f"{OUT}/applications_after.png")
    ctx.close()

    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = login(ctx, "recruiter@hirelens.local", "demo1234")
    pg.goto(f"{BASE}/recruiter/matching")
    pg.wait_for_timeout(2000)
    pg.get_by_role("button", name="Chạy matching").click()
    pg.wait_for_timeout(60000)
    pg.screenshot(path=f"{OUT}/H6-10_ranking.png")
    pg.locator("xpath=//*[contains(text(),'NGUYEN VAN HOC')]"
               "/following::button[normalize-space()='Vì sao?'][1]").first.click()
    pg.wait_for_timeout(4000)
    pg.screenshot(path=f"{OUT}/H6-10_ranking_explain.png")
    print("done")
    b.close()
