"""Cập nhật số trang trong mục lục, danh mục hình và danh mục bảng theo bản PDF dựng từ chính tệp docx (LibreOffice).

    python3 docs/reports/tools/update_list_pages.py <docx> <pdf>
Số trang in ở chân trang của PDF được dùng làm số trang. Chỉ sửa dòng nào có số khác.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx_edit import Doc, W  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402


def pages_of(pdf):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
    out = []
    for k in range(1, n + 1):
        txt = subprocess.run(["pdftotext", "-f", str(k), "-l", str(k), "-layout", pdf, "-"], capture_output=True, text=True).stdout
        lines = [l.strip() for l in txt.split("\n") if l.strip()]
        printed = next((int(l) for l in reversed(lines[-3:]) if re.fullmatch(r"\d{1,3}", l)), None)
        out.append((printed, [re.sub(r"\s+", " ", l) for l in lines]))
    return out


def main(docx, pdf):
    d = Doc(docx)
    allp = list(d.root.iter(W + "p"))
    front_end = next(k for k, e in enumerate(allp) if d.text(e).strip() == "MỞ ĐẦU" and not list(e.iter(W + "hyperlink")))
    pg = pages_of(pdf)
    start_pdf = next(i for i, (_, ls) in enumerate(pg) if i > 8 and any(l == "MỞ ĐẦU" for l in ls))
    entry = re.compile(r"^((?:\d+(?:\.\d+){0,2}\s)|(?:Hình|Bảng|Phụ lục|PHỤ LỤC|CHƯƠNG|MỞ ĐẦU|KẾT LUẬN|TÀI LIỆU))")
    squash = lambda s: re.sub(r"\s+", "", s)  # noqa: E731
    flat = [squash("".join(ls)) for _, ls in pg]
    track, changed, miss = {}, 0, []
    for p in allp[:front_end]:
        ts = [t for t in p.iter(W + "t")]
        hl = list(p.iter(W + "hyperlink"))
        if not ts or not hl:
            continue
        last = ts[-1] if len(ts) > 1 and re.fullmatch(r"\d{1,3}", (ts[-1].text or "").strip()) else None
        if last is None:  # số trang bị trống: tìm run kết quả của trường PAGEREF (ngay sau fldChar "separate")
            runs = list(hl[0])
            k = next((j for j, r in enumerate(runs) if r.tag == W + "r" and any(f.get(W + "fldCharType") == "separate" for f in r.iter(W + "fldChar"))), None)
            if k is None or k + 1 >= len(runs) or runs[k + 1].tag != W + "r" or runs[k + 1].find(W + "t") is not None:
                continue
            last = ET.SubElement(runs[k + 1], W + "t")
            last.text = ""
            ts = ts + [last]
        title = re.sub(r"\s+", " ", "".join(t.text or "" for t in ts[:-1])).strip()
        if not entry.match(title):
            continue
        kind = "Hình" if title.startswith("Hình") else "Bảng" if title.startswith("Bảng") else "mục"
        key = squash(title)[:38]
        hit = next((i for i in range(max(track.get(kind, start_pdf), start_pdf), len(pg)) if key in flat[i]), None)
        if hit is None:
            miss.append(title[:60])
            continue
        track[kind] = hit
        new = str(pg[hit][0])
        if (last.text or "").strip() != new:
            last.text = new
            last.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            changed += 1
    tmp = docx + ".tmp"
    d.save(tmp)
    Path(tmp).replace(docx)
    print(f"{docx}: sửa {changed} số trang; không tìm thấy {len(miss)}", miss[:6])


if __name__ == "__main__":
    main(*sys.argv[1:3])
