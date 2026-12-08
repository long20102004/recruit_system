"""Render a captured command output (text file) as a terminal-style PNG.

    /tmp/opencode/dv/bin/python render_terminal.py <prompt line> <output.txt> <out.png>

The text is drawn verbatim; nothing is generated or edited.
"""
import sys

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Regular.ttf"
BOLD = "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Bold.ttf"
SIZE, PAD, LH = 26, 36, 34
BG, FG, PROMPT = (30, 30, 30), (220, 220, 220), (110, 200, 120)

prompt, src, out = sys.argv[1], sys.argv[2], sys.argv[3]
lines = open(src, encoding="utf-8").read().rstrip("\n").expandtabs(8).split("\n")
font, bold = ImageFont.truetype(FONT, SIZE), ImageFont.truetype(BOLD, SIZE)
cw = font.getlength("M")
width = int(max(*(len(x) + 2 for x in prompt.split("\n")), *(len(l) for l in lines)) * cw + 2 * PAD)
height = (len(lines) + (0 if prompt == "-" else len(prompt.split("\n")))) * LH + 2 * PAD + 30
img = Image.new("RGB", (width, height), BG)
d = ImageDraw.Draw(img)
for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
    d.ellipse((PAD + i * 30, 14, PAD + i * 30 + 16, 30), fill=c)
y = PAD + 20 - (LH if prompt == "-" else 0)
if prompt != "-":
    plines = prompt.split("\n")
    d.text((PAD, y), "$ " + plines[0], font=bold, fill=PROMPT)
    for pl in plines[1:]:
        y += LH
        d.text((PAD, y), pl, font=bold, fill=PROMPT)
for line in lines:
    y += LH
    if line.startswith("$ "):
        d.text((PAD, y), line, font=bold, fill=PROMPT)
    else:
        d.text((PAD, y), line, font=font, fill=FG)
img.save(out)
print(out, img.size)
