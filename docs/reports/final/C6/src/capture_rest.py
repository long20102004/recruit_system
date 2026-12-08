"""Hình 6.1-6.3, 6.6 (candidate) and 6.10 (recruiter) after the CV was re-extracted by the fine-tuned model on the GPU."""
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

def shot(pg, name, wait=2500):
    pg.wait_for_timeout(wait)
    pg.screenshot(path=f"{OUT}/{name}.png")
    print("saved", name, pg.url)

with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = login(ctx, "hocnguyen1102.work@gmail.com", "Hirelens@2026")
    pg.goto(f"{BASE}/candidate/cvs"); shot(pg, "H6-3_cv_list", 4000)
    pg.goto(f"{BASE}/candidate/matching"); pg.wait_for_timeout(3000)
    pg.get_by_role("button", name="Tính lại").click()
    pg.wait_for_timeout(60000)
    shot(pg, "H6-6_matching")
    pg.goto(f"{BASE}/candidate"); shot(pg, "H6-1_dashboard", 6000)
    pg.get_by_role("button", name="Ứng tuyển").first.click()
    shot(pg, "H6-2_apply_dialog")
    ctx.close()

    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = login(ctx, "recruiter@hirelens.local", "demo1234")
    pg.goto(f"{BASE}/recruiter/matching"); pg.wait_for_timeout(2000)
    pg.get_by_role("button", name="Chạy matching").click()
    pg.wait_for_timeout(60000)
    shot(pg, "H6-10_ranking")
    pg.locator("xpath=//*[contains(text(),'NGUYEN VAN HOC')]"
               "/following::button[normalize-space()='Vì sao?'][1]").first.click()
    shot(pg, "H6-10_ranking_explain", 4000)
    b.close()
