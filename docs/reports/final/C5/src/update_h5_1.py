"""Generate H5-1_trien_khai_container.svg and H5-1_trien_khai_container.png from Ch4 SVG."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[5]
SRC_SVG = ROOT / "docs/reports/final/ch4/src/H4-1_trien_khai_container.svg"
OUT_SVG = ROOT / "docs/reports/final/C5/src/H5-1_trien_khai_container.svg"
OUT_PNG = ROOT / "docs/reports/final/C5/figures/H5-1_trien_khai_container.png"

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)


def main() -> None:
    tree = ET.parse(SRC_SVG)
    root = tree.getroot()

    # Expand canvas slightly so browser -> Deepgram WebSocket path has clean margins
    new_w, new_h = 1720, 1020
    root.set("width", str(new_w))
    root.set("height", str(new_h))
    root.set("viewBox", f"0 0 {new_w} {new_h}")

    bg = root.find(f"{{{SVG_NS}}}rect")
    assert bg is not None
    bg.set("width", str(new_w))
    bg.set("height", str(new_h))

    # 1. Update HTTPS -> HTTP on browser <-> api-gateway, Deepgram backend label -> token,
    #    remove erroneous outbox branch from interview-service, move "SMTP triển khai" label,
    #    and wrap "Lưu trữ dữ liệu" onto two lines so the green line doesn't cross it.
    texts = list(root.findall(f"{{{SVG_NS}}}text"))
    rects = list(root.findall(f"{{{SVG_NS}}}rect"))

    changed_gateway = False
    changed_deepgram = False
    shifted_footer = False
    moved_smtp_prod = False
    wrapped_storage = False

    # Remove orange outbox polyline originating from interview-service (x=895)
    removed_interview_outbox = False
    for pl in list(root.findall(f"{{{SVG_NS}}}polyline")):
        pts = pl.get("points", "")
        if pts.startswith("895,453 ") and pl.get("stroke") == "#C46B1D":
            root.remove(pl)
            removed_interview_outbox = True

    for el in texts:
        txt = "".join(el.itertext())
        if txt == "HTTPS" and el.get("x") == "217.5":
            el.text = "HTTP"
            changed_gateway = True
        elif txt == "HTTPS: âm thanh câu trả lời":
            el.text = "HTTPS: cấp token tạm thời"
            changed_deepgram = True
        elif txt == "SMTP triển khai":
            el.set("x", "1418.0")
            el.set("y", "429")
            moved_smtp_prod = True
        elif txt == "Lưu trữ dữ liệu":
            el.text = "Lưu trữ"
            el.set("y", "556")
            el2 = ET.Element(
                f"{{{SVG_NS}}}text",
                {
                    "x": el.get("x", "451"),
                    "y": "575",
                    "text-anchor": el.get("text-anchor", "start"),
                    "font-family": el.get("font-family", "Arial,DejaVu Sans,sans-serif"),
                    "font-size": el.get("font-size", "16"),
                    "font-weight": el.get("font-weight", "700"),
                    "fill": el.get("fill", "#438054"),
                },
            )
            el2.text = "dữ liệu"
            idx = list(root).index(el)
            root.insert(idx + 1, el2)
            wrapped_storage = True
        elif txt.startswith("HireLens · NTD:"):
            el.set("y", "1002")
            shifted_footer = True

    for r in rects:
        if r.get("x") == "194" and r.get("y") == "548":
            r.set("x", "198")
            r.set("width", "39")
        elif r.get("x") == "1094" and r.get("y") == "496":
            r.set("x", "1108")
            r.set("width", "182")
        elif r.get("x") == "1333" and r.get("y") == "657":
            r.set("x", "1365")
            r.set("y", "415")
            r.set("width", "106")

    assert (
        changed_gateway
        and changed_deepgram
        and shifted_footer
        and removed_interview_outbox
        and moved_smtp_prod
        and wrapped_storage
    )

    # 2. Add browser -> Deepgram WebSocket (WSS) path along the outer margin
    ws_line = ET.Element(
        f"{{{SVG_NS}}}polyline",
        {
            "points": "106,648 106,689 208,689 208,966 1698,966 1698,509 1618,509",
            "fill": "none",
            "stroke": "#626B75",
            "stroke-width": "1.65",
            "marker-end": "url(#external)",
        },
    )
    # Insert after existing polylines (before first text)
    children = list(root)
    first_text_idx = next(i for i, c in enumerate(children) if c.tag == f"{{{SVG_NS}}}text")
    root.insert(first_text_idx, ws_line)

    # Add label with white halo rect on the bottom segment
    lbl_rect = ET.Element(
        f"{{{SVG_NS}}}rect",
        {
            "x": "815",
            "y": "955",
            "width": "196",
            "height": "19",
            "fill": "white",
            "opacity": ".94",
        },
    )
    lbl_text = ET.Element(
        f"{{{SVG_NS}}}text",
        {
            "x": "913.0",
            "y": "969",
            "text-anchor": "middle",
            "font-family": "Arial,DejaVu Sans,sans-serif",
            "font-size": "12",
            "font-weight": "400",
            "fill": "#626B75",
        },
    )
    lbl_text.text = "WebSocket (WSS): âm thanh"

    # Insert before the footer text
    children = list(root)
    footer_idx = next(
        i for i, c in enumerate(children) if c.tag == f"{{{SVG_NS}}}text" and "".join(c.itertext()).startswith("HireLens · NTD:")
    )
    root.insert(footer_idx, lbl_rect)
    root.insert(footer_idx + 1, lbl_text)

    OUT_SVG.parent.mkdir(parents=True, exist_ok=True)
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    tree.write(OUT_SVG, encoding="utf-8", xml_declaration=False)
    print("Wrote", OUT_SVG)

    html = (
        "<!doctype html><html><body style='margin:0;padding:0;background:white;'>"
        f"{OUT_SVG.read_text(encoding='utf-8')}"
        "</body></html>"
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": new_w, "height": new_h}, device_scale_factor=2)
        page.set_content(html)
        page.screenshot(path=str(OUT_PNG))
        browser.close()
    print("Rendered", OUT_PNG)


if __name__ == "__main__":
    main()
