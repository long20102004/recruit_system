"""Build the revised standalone chapter-1 docx from docs/reports/base.docx (extraction + edit_ch1.apply).

    <venv with python-docx>/python build_ch1.py <base.docx> <out.docx>
"""
from __future__ import annotations

import copy
import sys

import docx
from docx.oxml.ns import qn
from lxml import etree

SRC, OUT = sys.argv[1], sys.argv[2]
d = docx.Document(SRC)
body = d.element.body


def text(e):
    return "".join(t.text or "" for t in e.iter(qn("w:t")))


els = list(body)
start = next(i for i, e in enumerate(els) if e.tag == qn("w:p") and text(e).startswith("CHƯƠNG 1."))
end = next(i for i, e in enumerate(els) if e.tag == qn("w:p") and text(e).startswith("CHƯƠNG 2."))
while els[start - 1].tag == qn("w:bookmarkStart"):
    start -= 1
while els[end - 1].tag == qn("w:bookmarkStart"):
    end -= 1

# footer (page numbers) of the main body section, re-attached to the final section
footer = None
for sp in body.iter(qn("w:sectPr")):
    for r in sp.findall(qn("w:footerReference")):
        footer = copy.deepcopy(r)
final_sect = els[-1]
assert final_sect.tag == qn("w:sectPr")
for i, e in enumerate(els):
    if not (start <= i < end) and e is not final_sect:
        body.remove(e)
# a section break inside the kept range would end chapter 1 with a dangling sectPr in its last paragraph
for p in body.findall(qn("w:p")):
    ppr = p.find(qn("w:pPr"))
    if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
        ppr.remove(ppr.find(qn("w:sectPr")))
if footer is not None and final_sect.find(qn("w:footerReference")) is None:
    final_sect.insert(0, footer)
for pm in final_sect.findall(qn("w:pgMar")):
    pm.set(qn("w:gutter"), pm.get(qn("w:gutter"), "0"))
for pg in final_sect.findall(qn("w:pgNumType")):
    final_sect.remove(pg)
final_sect.append(final_sect.makeelement(qn("w:pgNumType"), {qn("w:start"): "1"}))

import edit_ch1  # noqa: E402

edit_ch1.apply(d)

# drop images that belong to other chapters
doc_xml = etree.tostring(d.element, encoding="unicode")
for rid, rel in list(d.part.rels.items()):
    if rel.reltype.endswith("/image") and f'"{rid}"' not in doc_xml:
        d.part.drop_rel(rid)
d.core_properties.title = "Chương 1. Tổng quan bài toán và công nghệ"
d.save(OUT)
print("saved", OUT)
