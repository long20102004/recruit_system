"""Mục 2.1 chưa chia dịch vụ: việc chia dịch vụ (bảng dịch vụ, sơ đồ gói, cấu trúc thành phần, tổ chức gói mã nguồn)
chuyển thành 2.6.4 và 2.6.5 sau phần thiết kế lớp; 2.1.4 Phân quyền thành 2.1.2.

    python3 docs/reports/tools/split_service_from_2_1.py report_v9.docx [report.docx ...]   (ghi đè; chỉ chạy khi bản cũ đã có trong git)
Sau bước này chạy update_list_pages.py để cập nhật số trang.
"""
import copy
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx_edit import Doc, W  # noqa: E402
from move_section_2_5 import replace_spans  # noqa: E402

HEADS = [("2.1.2 Cấu trúc thành phần và phân tầng dịch vụ", "2.6.4 Phân chia dịch vụ và cấu trúc thành phần"),
         ("2.1.3 Tổ chức các gói mã nguồn", "2.6.5 Tổ chức các gói mã nguồn"),
         ("2.1.4 Phân quyền", "2.1.2 Phân quyền")]
SEC3 = {"2.1.4": "2.1.2"}
EDITS = [  # (đầu đoạn, cũ, mới)
    ("Chương này trình bày kiến trúc tổng thể", "Phần kiến trúc nêu cách chia dịch vụ và kiểm soát quyền;",
     "Phần kiến trúc nêu cách lựa chọn kiến trúc và kiểm soát quyền, còn việc chia dịch vụ được thực hiện sau khi thiết kế lớp;"),
    ("Thứ nhất, phần nghiệp vụ và phần AI", "ba dịch vụ AI có thể chạy trên máy có GPU", "các thành phần AI có thể chạy trên máy có GPU"),
    ("Thứ ba, các miền nghiệp vụ của HireLens",
     "là bốn nhóm dữ liệu có vòng đời khác nhau và ít khi cần cập nhật trong cùng giao dịch. Mỗi nhóm được giao cho một dịch vụ để thay đổi lược đồ, kiểm thử và triển khai riêng.",
     "là các nhóm dữ liệu có vòng đời khác nhau và ít khi cần cập nhật trong cùng giao dịch, nên có thể giao cho các dịch vụ riêng để thay đổi lược đồ, kiểm thử và triển khai riêng; cách chia cụ thể được xác định ở mục 2.6.4 sau khi thiết kế lớp."),
    ("Tổ chức kiến trúc microservice trong HireLens", "Tổ chức kiến trúc microservice trong HireLens", "Nguyên tắc tổ chức kiến trúc microservice"),
    ("HireLens gồm một cổng API, bốn dịch vụ nghiệp vụ",
     "HireLens gồm một cổng API, bốn dịch vụ nghiệp vụ Spring Boot và ba dịch vụ AI FastAPI. Bảng 2.2 liệt kê trách nhiệm của từng dịch vụ. Các dịch vụ được tổ chức theo những nguyên tắc sau:",
     "Các dịch vụ của HireLens được tổ chức theo những nguyên tắc sau; việc chia thành các dịch vụ cụ thể được xác định ở mục 2.6.4 sau khi thiết kế lớp:"),
    ("Dữ liệu thuộc về dịch vụ:", "mỗi dịch vụ nghiệp vụ có một cơ sở dữ liệu MySQL riêng, dịch vụ đối sánh dùng PostgreSQL.",
     "mỗi dịch vụ nghiệp vụ có một cơ sở dữ liệu riêng, chủ yếu là MySQL, còn phần đối sánh dùng PostgreSQL."),
    ("Số thành phần tăng lên làm việc cài đặt", "để bốn dịch vụ nghiệp vụ không phải cài đặt lại; ngược lại, khi mô-đun này thay đổi, cả bốn dịch vụ phải được dựng lại.",
     "để các dịch vụ nghiệp vụ không phải cài đặt lại; ngược lại, khi mô-đun này thay đổi, mọi dịch vụ dùng nó phải được dựng lại."),
    ("HireLens dùng mô hình kiểm soát truy cập dựa trên vai trò", "Dịch vụ định danh quản lý vai trò, màn hình và quyền.", "Thành phần định danh quản lý vai trò, màn hình và quyền."),
]
INTRO = ("Sau khi phân tích chức năng và thiết kế lớp ở mục 2.6.1–2.6.3, các lớp được nhóm theo miền nghiệp vụ và theo yêu cầu tài nguyên để chia thành dịch vụ. "
         "HireLens gồm một cổng API, bốn dịch vụ nghiệp vụ Spring Boot và ba dịch vụ AI FastAPI. Bảng 2.2 liệt kê trách nhiệm của từng dịch vụ.")
CAPRE = re.compile(r"^(Hình|Bảng) 2\.(\d+):")


def patch(path):
    d = Doc(path)
    body = d.root.find(W + "body")
    ps = list(d.root.iter(W + "p"))
    T = [d.text(p) for p in ps]
    find = lambda pref, lo=300: next(i for i in range(lo, len(ps)) if T[i].startswith(pref))  # noqa: E731

    # --- thứ tự chú thích trước khi chuyển
    def caps():
        return [(CAPRE.match(d.text(p)).group(1), int(CAPRE.match(d.text(p)).group(2)), p) for p in d.root.iter(W + "p") if CAPRE.match(d.text(p)) and not list(p.iter(W + "hyperlink"))]
    before = {(k, n): p for k, n, p in caps()}

    # --- 1) sửa câu chữ ở 2.1 và các chỗ nhắc việc chia dịch vụ
    for pref, old, new in EDITS:
        i = find(pref)
        d.sub(i, old, new)

    # --- 2) chuyển khối
    h212, h214, h27 = ps[find("2.1.2 Cấu trúc thành phần")], ps[find("2.1.4 Phân quyền")], ps[find("2.7 Thiết kế cơ sở")]
    cap_t = ps[find("Bảng 2.2: Các dịch vụ")]
    kids = list(body)
    a, b = kids.index(h212), kids.index(h214)
    block = kids[a:b]
    t0 = kids.index(cap_t)
    assert kids[t0 + 1].tag == W + "tbl"
    tblock = kids[t0:t0 + 2]
    for e in tblock + block:
        body.remove(e)
    intro = copy.deepcopy(next(p for p in block if p.tag == W + "p" and len(d.text(p)) > 200))
    for att in [k for k in intro.attrib if k.endswith("paraId") or k.endswith("textId")]:
        del intro.attrib[att]
    for k in [k for k in intro if k.tag not in (W + "pPr", W + "r")]:
        intro.remove(k)
    d.set_text(intro, INTRO)
    for r in [r for r in intro if r.tag == W + "r"][1:]:
        intro.remove(r)
    at = list(body).index(h27)
    new_block = [block[0], intro] + tblock + block[1:]
    for k, e in enumerate(new_block):
        body.insert(at + k, e)

    # --- 3) số chú thích mới theo thứ tự mới
    after = caps()
    FIG, TAB = {}, {}
    cf = ct = 0
    for k, n, p in after:
        old = next(o for o, q in before.items() if q is p)
        if k == "Hình":
            cf += 1
            FIG[old[1]] = cf
        else:
            ct += 1
            TAB[old[1]] = ct

    def rewrite(p):
        t = d.text(p)
        spans = []
        for m in re.finditer(r"(?<![\d.])(Hình|Bảng)\s2\.(\d+)(?:\s*([–-])\s*2\.(\d+))?(?![\d])", t):
            f = (FIG if m.group(1) == "Hình" else TAB)
            a_ = f.get(int(m.group(2)), int(m.group(2)))
            if m.group(4):
                spans.append((m.start(2), m.end(), f"{a_}{m.group(3)}2.{f.get(int(m.group(4)), int(m.group(4)))}"))
            else:
                spans.append((m.start(2), m.end(2), str(a_)))
        for m in re.finditer(r"(?<![\d.])2\.\d\.\d(?![\d])", t):
            if m.group(0) in SEC3 and re.search(r"mục\s+(?:[\d.]+\s*(?:,|và)\s*)*$", t[:m.start()]):
                spans.append((m.start(), m.end(), SEC3[m.group(0)]))
        return spans

    n_sp = 0
    for p in list(d.root.iter(W + "p")):
        t = d.text(p)
        spans = rewrite(p)
        for old, new in HEADS:  # tiêu đề trong thân bài và dòng mục lục
            if t.startswith(old):
                spans.append((0, len(old), new))
        if spans:
            replace_spans(d, p, sorted(set(spans)))
            n_sp += len(spans)

    # --- 4) sắp lại mục lục và danh mục hình, bảng
    parent = {c: pr for pr in d.root.iter() for c in pr}
    allp = list(d.root.iter(W + "p"))
    front_end = next(k for k, e in enumerate(allp) if d.text(e).strip() == "MỞ ĐẦU" and e.find(W + "pPr") is not None and not list(e.iter(W + "hyperlink")))
    sec_key = lambda t: tuple(int(x) for x in re.match(r"^2\.(\d+)(?:\.(\d+))?", t).groups(default="0"))  # noqa: E731

    def reorder(pred, key):
        sel = [e for e in allp[:front_end] if pred(d.text(e))]
        pr = parent[sel[0]]
        sibs = list(pr)
        pos = [sibs.index(e) for e in sel]
        assert all(parent[e] is pr for e in sel) and pos == list(range(pos[0], pos[-1] + 1))
        for e in sel:
            pr.remove(e)
        for k, e in enumerate(sorted(sel, key=lambda e: key(d.text(e)))):
            pr.insert(pos[0] + k, e)

    reorder(lambda t: re.match(r"^2\.\d(\.\d)?\s", t) is not None and len(t) < 120, sec_key)
    reorder(lambda t: re.match(r"^Hình 2\.\d+[:.\s]", t) is not None and len(t) < 220, lambda t: int(re.match(r"^Hình 2\.(\d+)", t).group(1)))
    reorder(lambda t: re.match(r"^Bảng 2\.\d+[:.\s]", t) is not None and len(t) < 220, lambda t: int(re.match(r"^Bảng 2\.(\d+)", t).group(1)))
    tmp = path + ".tmp"
    d.save(tmp)
    Path(tmp).replace(path)
    print("đã sửa", path, "| hình:", FIG, "| bảng:", TAB, "| số chỗ đổi:", n_sp)


if __name__ == "__main__":
    for f in sys.argv[1:]:
        patch(f)
