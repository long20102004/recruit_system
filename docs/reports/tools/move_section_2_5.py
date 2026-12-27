"""Đưa mục 2.5 (Kiến trúc tổng thể) lên đầu chương 2, thành 2.1; các mục 2.1-2.4 cũ thành 2.2-2.5.

    python3 docs/reports/tools/move_section_2_5.py report_v9.docx [report.docx ...]   (ghi đè; chỉ chạy khi bản cũ đã có trong git)
Đánh lại số mục, số hình, số bảng của chương 2 theo thứ tự mới và sửa mọi tham chiếu trong toàn tài liệu,
đồng thời sắp lại các dòng mục lục và danh mục hình, bảng. Số trang trong các danh sách cần cập nhật lại sau bước này.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx_edit import Doc, W  # noqa: E402

SEC = {"1": "2", "2": "3", "3": "4", "4": "5", "5": "1"}            # chỉ số mục cấp 2 của chương 2: cũ -> mới
FIG = {16: 1, **{k: k + 1 for k in range(1, 16)}}                    # hình: cũ -> mới (17-25 giữ nguyên)
TAB = {9: 1, 10: 2, 11: 3, **{k: k + 3 for k in range(1, 9)}}        # bảng: cũ -> mới (12 giữ nguyên)
fig = lambda n: FIG.get(n, n)  # noqa: E731
tab = lambda n: TAB.get(n, n)  # noqa: E731
HEAD_STYLES = ("935", "936", "948")


def replace_spans(d, p, spans):
    """spans: [(start, end, text)] theo vị trí trong chuỗi nối của các w:t; giữ nguyên ranh giới run."""
    ts = list(p.iter(W + "t"))
    offs, pos = [], 0
    for t in ts:
        n = len(t.text or "")
        offs.append((pos, pos + n))
        pos += n
    for s, e, new in sorted(spans, reverse=True):
        first = True
        for t, (a, b) in zip(ts, offs):
            if b <= s or a >= e:
                if not (a == b == s and first and e == s):
                    continue
            txt = t.text or ""
            ls, le = max(s, a) - a, min(e, b) - a
            t.text = txt[:ls] + (new if first else "") + txt[le:]
            if first:
                first = False
        if first and ts:  # chèn tại điểm rỗng: không xảy ra với các mẫu dưới đây
            raise ValueError("không chèn được")


def rewrite(d, p):
    t = d.text(p)
    spans = []
    for m in re.finditer(r"(?<![\d.])(Hình|Bảng)\s2\.(\d+)(?:\s*([–-])\s*2\.(\d+))?(?![\d])", t):
        f = fig if m.group(1) == "Hình" else tab
        a = f(int(m.group(2)))
        s = m.start(2)
        if m.group(4):
            spans.append((s, m.end(), f"{a}{m.group(3)}2.{f(int(m.group(4)))}"))
        else:
            spans.append((s, m.end(2), str(a)))
    for m in re.finditer(r"(mục\s+)((?:2\.\d(?:\.\d)?)(?:\s*(?:,|và)\s*2\.\d(?:\.\d)?)*)", t):
        base = m.start(2)
        for n in re.finditer(r"(?<![\d.])2\.(\d)((?:\.\d)?)(?![\d])", m.group(2)):
            spans.append((base + n.start(1), base + n.end(1), SEC.get(n.group(1), n.group(1))))
    return spans


def patch(path):
    d = Doc(path)
    body = d.root.find(W + "body")
    ps = d.ps
    find = lambda pref, lo=300: next(i for i in range(lo, len(ps)) if d.text(ps[i]).startswith(pref))  # noqa: E731
    i25, i26, i21 = find("2.5 Kiến trúc tổng thể"), find("2.6 Thiết kế lớp"), find("2.1 Định nghĩa yêu cầu")
    assert i21 < i25 < i26, (i21, i25, i26)
    kids = list(body)
    a, b, c = kids.index(ps[i25]), kids.index(ps[i26]), kids.index(ps[i21])
    block = kids[a:b]
    for e in block:
        body.remove(e)
    at = list(body).index(ps[i21])
    for k, e in enumerate(block):
        body.insert(at + k, e)

    # 1) số mục, số hình, số bảng, tham chiếu trong toàn tài liệu
    n_span = 0
    for p in list(d.root.iter(W + "p")):
        t = d.text(p)
        spans = rewrite(d, p)
        m = re.match(r"^2\.(\d)(\.\d)?(?=[\s\D])", t)
        st = p.find(W + "pPr/" + W + "pStyle")
        head = st is not None and st.get(W + "val") in HEAD_STYLES
        in_toc = bool(m) and re.match(r"^2\.\d(\.\d)?\s", t) and len(t) < 120
        if m and (head or in_toc) and not re.match(r"^2\.\d+[,\d]", t):
            spans.append((1 + 1, 1 + 2, SEC.get(m.group(1), m.group(1))))
        if spans:
            replace_spans(d, p, spans)
            n_span += len(spans)

    # 2) sắp lại dòng mục lục (2.1-2.4 cũ nay là 2.2-2.5, 2.1 mới là cụm 2.5 cũ) và danh mục hình, bảng của chương 2
    parent = {c: pr for pr in d.root.iter() for c in pr}
    allp = list(d.root.iter(W + "p"))
    front_end = next(k for k, e in enumerate(allp) if d.text(e).strip() == "MỞ ĐẦU" and e.find(W + "pPr") is not None and not list(e.iter(W + "hyperlink")))
    sec_key = lambda t: tuple(int(x) for x in re.match(r"^2\.(\d+)(?:\.(\d+))?", t).groups(default="0"))  # noqa: E731

    def reorder(pred, key):
        sel = [e for e in allp[:front_end] if pred(d.text(e))]
        pr = parent[sel[0]]
        assert all(parent[e] is pr for e in sel), "các dòng không cùng nơi chứa"
        sibs = list(pr)
        pos = [sibs.index(e) for e in sel]
        assert pos == list(range(pos[0], pos[-1] + 1)), "các dòng không liền nhau"
        for e in sel:
            pr.remove(e)
        for k, e in enumerate(sorted(sel, key=lambda e: key(d.text(e)))):
            pr.insert(pos[0] + k, e)
        return len(sel)

    n1 = reorder(lambda t: re.match(r"^2\.\d(\.\d)?\s", t) is not None and len(t) < 120, sec_key)
    n2 = reorder(lambda t: re.match(r"^Hình 2\.\d+[:.\s]", t) is not None and len(t) < 220, lambda t: int(re.match(r"^Hình 2\.(\d+)", t).group(1)))
    n3 = reorder(lambda t: re.match(r"^Bảng 2\.\d+[:.\s]", t) is not None and len(t) < 220, lambda t: int(re.match(r"^Bảng 2\.(\d+)", t).group(1)))
    print("sắp lại:", n1, "dòng mục lục,", n2, "hình,", n3, "bảng")
    tmp = path + ".tmp"
    d.save(tmp)
    Path(tmp).replace(path)
    print("đã sửa", path, "| vị trí khối:", i25, "->", i21, "| số chỗ đổi số:", n_span)


if __name__ == "__main__":
    for f in sys.argv[1:]:
        patch(f)
