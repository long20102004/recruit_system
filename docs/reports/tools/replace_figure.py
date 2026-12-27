"""Thay ảnh của một hình trong .docx theo chú thích, giữ rộng, đổi cao theo tỉ lệ ảnh mới.

    python3 docs/reports/tools/replace_figure.py <docx> "Hình 2.1:" <ảnh.png>   (ghi đè tệp docx, nên chỉ chạy khi đã có bản trong git)
"""
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx_edit import Doc, W  # noqa: E402

R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"


def main(docx, caption, png):
    d = Doc(docx)
    idx = [i for i, p in enumerate(d.ps) if d.text(p).startswith(caption)][-1]
    pos = d.order[id(d.ps[idx])]
    drawing = max((e for e in d.root.iter(W + "drawing") if d.order[id(e)] < pos), key=lambda e: d.order[id(e)])
    rid = next(x.get(R_EMBED) for x in drawing.iter() if x.get(R_EMBED))
    rels = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="(media/[^"]+)"', d.zin.read("word/_rels/document.xml.rels").decode()))
    media = rels[rid]
    data = Path(png).read_bytes()
    w, h = struct.unpack(">II", data[16:24])
    for e in drawing.iter():
        if e.tag.endswith("}extent") or e.tag.endswith("}ext"):
            if e.get("cx") and e.get("cy"):
                e.set("cy", str(round(int(e.get("cx")) * h / w)))
    d.replace_media(media.split("/")[-1], data)
    out = docx + ".tmp"
    d.save(out)
    Path(out).replace(docx)
    print(f"{docx}: {caption} -> {media} ({w}x{h})")


if __name__ == "__main__":
    main(*sys.argv[1:4])
