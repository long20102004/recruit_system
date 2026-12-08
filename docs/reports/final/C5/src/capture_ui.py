"""Capture Mailpit and RabbitMQ management screenshots from the running local stack.

    /tmp/opencode/dv/bin/python capture_ui.py <out dir>
"""
import sys

from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=2)

    pg.goto("http://localhost:8025/")
    pg.get_by_text("Đơn ứng tuyển Đang xem xét").first.click()
    pg.get_by_text("Xem chi tiết").first.wait_for()
    pg.wait_for_timeout(800)
    pg.screenshot(path=f"{OUT}/H5-9_mailpit_email.png")

    pg.goto("http://localhost:15672/")
    pg.fill("input[name=username]", "guest")
    pg.fill("input[name=password]", "guest")
    pg.click("input[type=submit]")
    pg.wait_for_selector("#main")
    pg.goto("http://localhost:15672/#/queues")
    pg.wait_for_selector("table.list")
    pg.wait_for_timeout(1500)
    pg.screenshot(path=f"{OUT}/H5-8_rabbitmq_queues.png")
    b.close()
print("ok")
