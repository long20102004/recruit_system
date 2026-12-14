"""Công cụ sửa report.docx bằng thư viện chuẩn (không cần python-docx/lxml): đổi chữ theo đoạn, ô bảng, xóa hàng, thay ảnh."""
import re
import zipfile
import io
import xml.etree.ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = "{%s}" % W_NS
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


class Doc:
    def __init__(self, path):
        self.path = path
        self.zin = zipfile.ZipFile(path)
        raw = self.zin.read("word/document.xml")
        self.raw = raw.decode("utf-8")
        for _, (prefix, uri) in ET.iterparse(io.BytesIO(raw), events=("start-ns",)):
            ET.register_namespace(prefix, uri)
        self.root = ET.fromstring(raw)
        self.ps = list(self.root.iter(W + "p"))
        self.order = {id(e): k for k, e in enumerate(self.root.iter())}
        self.media = {}

    # ---------- đoạn văn
    @staticmethod
    def text(p):
        return "".join(t.text or "" for t in p.iter(W + "t"))

    def set_text(self, p, new):
        ts = list(p.iter(W + "t"))
        if not ts:
            raise ValueError("đoạn không có w:t")
        first = next((t for t in ts if t.text), ts[0])
        for t in ts:
            t.text = ""
        first.text = new
        first.set(XML_SPACE, "preserve")

    def para(self, i, expect=None):
        p = self.ps[i]
        if expect is not None and expect not in self.text(p):
            raise ValueError(f"đoạn {i} không chứa {expect!r}: {self.text(p)[:80]!r}")
        return p

    def set_para(self, i, new, expect=None):
        self.set_text(self.para(i, expect), new)

    def sub(self, i, old, new):
        p = self.ps[i]
        t = self.text(p)
        if t.count(old) != 1:
            raise ValueError(f"đoạn {i}: {old!r} xuất hiện {t.count(old)} lần")
        self.set_text(p, t.replace(old, new))

    # ---------- bảng
    def tbl_after(self, caption_idx):
        pos = self.order[id(self.ps[caption_idx])]
        for e in self.root.iter(W + "tbl"):
            if self.order[id(e)] > pos:
                return e
        raise ValueError("không thấy bảng sau đoạn")

    @staticmethod
    def rows(tbl):
        return [r for r in tbl if r.tag == W + "tr"]

    def set_cell(self, tbl, r, c, new):
        row = self.rows(tbl)[r]
        cell = [x for x in row if x.tag == W + "tc"][c]
        p = next(cell.iter(W + "p"))
        self.set_text(p, new)

    def cell_text(self, tbl, r, c):
        row = self.rows(tbl)[r]
        cell = [x for x in row if x.tag == W + "tc"][c]
        return "".join(self.text(p) for p in cell.iter(W + "p"))

    def del_rows(self, tbl, idxs):
        rows = self.rows(tbl)
        for i in sorted(idxs, reverse=True):
            tbl.remove(rows[i])

    # ---------- ảnh
    def replace_media(self, name, data):
        self.media["word/media/" + name] = data

    # ---------- ghi
    def save(self, out):
        s = ET.tostring(self.root, encoding="unicode")
        head = re.search(r"<w:document\b[^>]*>", self.raw).group(0)
        et_head = re.match(r"<w:document\b[^>]*>", s).group(0)
        have = set(re.findall(r'xmlns:(\w+)=', head))
        extra = "".join(f' xmlns:{m.group(1)}="{m.group(2)}"' for m in re.finditer(r'xmlns:(\w+)="([^"]*)"', et_head) if m.group(1) not in have)
        s = s.replace(et_head, head[:-1] + extra + ">", 1)
        xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + s
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
            for item in self.zin.infolist():
                data = self.zin.read(item.filename)
                if item.filename == "word/document.xml":
                    data = xml.encode("utf-8")
                elif item.filename in self.media:
                    data = self.media[item.filename]
                zo.writestr(item, data)
