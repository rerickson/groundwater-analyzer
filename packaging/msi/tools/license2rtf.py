"""Convert the plain-text LICENSE into license.rtf for the WiX licence dialog.

    python packaging/msi/tools/license2rtf.py LICENSE packaging/msi/license.rtf
"""
import re
import sys


def esc(t):
    out = []
    for c in t:
        if c in "\\{}":
            out.append("\\" + c)
        elif ord(c) > 127:
            out.append("\\u%d?" % ord(c))
        else:
            out.append(c)
    return "".join(out)


src, dst = sys.argv[1:3]
text = open(src, encoding="utf-8").read()
# Re-flow hard-wrapped paragraphs; keep blank lines as paragraph breaks.
paras = [re.sub(r"\s*\n\s*", " ", p.strip()) for p in re.split(r"\n\s*\n", text) if p.strip()]
body = []
for i, p in enumerate(paras):
    bold = i < 3 or p.isupper() or re.match(r"^\d+\. [A-Z][^.]+\.", p) is not None
    if bold and re.match(r"^\d+\. ", p):
        head, rest = p.split(".", 2)[0:2], p.split(".", 2)[2] if p.count(".") >= 2 else ""
        body.append("{\\b %s.%s.}%s\\par\\par" % (esc(head[0]), esc(head[1]), esc(rest)))
    elif bold:
        body.append("{\\b %s}\\par\\par" % esc(p))
    else:
        body.append("%s\\par\\par" % esc(p))
rtf = "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Segoe UI;}}\\fs18\n" + "\n".join(body) + "\n}"
open(dst, "w", encoding="ascii").write(rtf)
print("wrote", dst)
