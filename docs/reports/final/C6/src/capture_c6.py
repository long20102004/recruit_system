"""Capture Chapter 6 candidate screens (Hình 6.1–6.6) with the author's real account and CV.

    /tmp/opencode/dv/bin/python capture_c6.py <out dir>

Runs the real flow on the local stack: upload CV -> AI extraction -> save -> list, editor, matching,
dashboard, apply dialog. Uses full Chromium (new headless) so the PDF preview renders.
"""
import sys

from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
BASE = "http://localhost:5173"
CV_PDF = "/home/hocnguyen/Downloads/Nguyen Van Hoc CV.pdf"
EMAIL, PW = "hocnguyen1102.work@gmail.com", "Hirelens@2026"


def shot(pg, name):
    pg.wait_for_timeout(2500)
    pg.screenshot(path=f"{OUT}/{name}.png")
    print("saved", name, pg.url)


with sync_playwright() as p:
    b = p.chromium.launch(channel="chromium")
    pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
    pg.goto(f"{BASE}/login")
    pg.locator("input[type=email]").first.fill(EMAIL)
    pg.locator("input[type=password]").first.fill(PW)
    pg.get_by_role("button", name="Đăng nhập", exact=True).click()
    pg.wait_for_url("**/candidate**")

    # 6.4 upload + extraction
    pg.goto(f"{BASE}/candidate/cv")
    pg.wait_for_timeout(2000)
    pg.locator("input[type=file]").first.set_input_files(CV_PDF)
    pg.get_by_text("AI đã trích xuất xong").wait_for(timeout=900000)
    shot(pg, "H6-4_upload_extract")
    pg.get_by_role("button", name="Lưu CV").last.click()
    pg.get_by_text("Hồ sơ đã lưu").wait_for(timeout=60000)

    # 6.3 CV list, 6.5 editor, 6.6 matching, 6.1 dashboard
    pg.goto(f"{BASE}/candidate/cvs"); shot(pg, "H6-3_cv_list")
    pg.goto(f"{BASE}/candidate/matching"); pg.wait_for_timeout(8000); shot(pg, "H6-6_matching")
    pg.goto(f"{BASE}/candidate"); pg.wait_for_timeout(5000); shot(pg, "H6-1_dashboard")

    # 6.2 apply dialog on the first open job (dialog only, not submitted)
    pg.get_by_role("button", name="Ứng tuyển").first.click()
    shot(pg, "H6-2_apply_dialog")
    b.close()
