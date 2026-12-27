"""Sau khi chuyển khối có ngắt phần (sectPr), đưa pgNumType start=1 và footer của phần đánh số Ả Rập về phần ngay sau phần số La Mã.

    python3 docs/reports/tools/fix_section_numbering.py report_v9.docx [report.docx ...]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx_edit import Doc, W  # noqa: E402

AFTER_PGMAR = ("paperSrc", "pgBorders", "lnNumType")


def patch(path):
    d = Doc(path)
    sects = []
    for p in d.root.iter(W + "p"):
        sp = p.find(W + "pPr/" + W + "sectPr")
        if sp is not None:
            sects.append(sp)
    roman = next(k for k, s in enumerate(sects) if (s.find(W + "pgNumType") is not None and s.find(W + "pgNumType").get(W + "fmt") == "lowerRoman"))
    target = sects[roman + 1]
    src = next(s for s in sects[roman + 1:] if s.find(W + "pgNumType") is not None and s.find(W + "pgNumType").get(W + "start") == "1")
    if src is target:
        print(path, ": đã đúng")
        return
    moved = [e for e in list(src) if e.tag in (W + "footerReference", W + "headerReference", W + "pgNumType")]
    for e in moved:
        src.remove(e)
    refs = [e for e in moved if e.tag != W + "pgNumType"]
    for k, e in enumerate(refs):
        target.insert(k, e)
    pg = [e for e in moved if e.tag == W + "pgNumType"]
    if pg:
        kids = list(target)
        anchor = max((i for i, e in enumerate(kids) if e.tag in (W + "pgSz", W + "pgMar", *(W + t for t in AFTER_PGMAR))), default=-1)
        target.insert(anchor + 1, pg[0])
    tmp = path + ".tmp"
    d.save(tmp)
    Path(tmp).replace(path)
    print(path, ": đã chuyển", [e.tag.split('}')[1] for e in moved])


if __name__ == "__main__":
    for f in sys.argv[1:]:
        patch(f)
