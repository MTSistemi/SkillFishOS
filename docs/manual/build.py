#!/usr/bin/env python3
"""The manuals as PDF, from guide.json and the pictures.

    build.py OUT [--html]

The pictures are the ones keep.py put in pictures/. OUT gets
skillfishos-<manual>-<lang>.pdf.
The PDF is made by WeasyPrint, or by Chrome where WeasyPrint is not installed; it
is made twice, because the numbers in the table of contents are read from the
first one. Needs python3-pil and pdftotext.
"""
import concurrent.futures
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
LANGS = ("it", "en")
SAY = {"toc": {"it": "Indice", "en": "Contents"}, "version": {"it": "Versione", "en": "Version"},
       "warn": {"it": "Attenzione", "en": "Warning"}, "note": {"it": "Nota", "en": "Note"}}
ORANGE = (240, 132, 28)
CROP = (560, 330)          # what a step shows around the control, in pixels of the picture

CSS = """
@page { size: A4; margin: 17mm 16mm 18mm; @bottom-left { content: "%(foot)s"; font: 8pt "DejaVu Sans", sans-serif; color: #7a8087 }
  @bottom-right { content: counter(page); font: 8pt "DejaVu Sans", sans-serif; color: #7a8087 } }
@page :first { margin: 0; @bottom-left { content: "" } @bottom-right { content: "" } }
* { box-sizing: border-box }
body { font: 9.6pt/1.5 "DejaVu Sans", sans-serif; color: #1d2226; margin: 0 }
a { color: inherit; text-decoration: none }
.cover { height: 296mm; padding: 62mm 24mm 0; background: #14181b; color: #f2efe9; break-after: page; print-color-adjust: exact; -webkit-print-color-adjust: exact }
.cover img { width: 34mm } .cover h1 { font-size: 33pt; line-height: 1.15; margin: 14mm 0 4mm; break-before: auto; border: 0; padding: 0; color: #f2efe9 }
.cover p { font-size: 13pt; color: #c3beb4; margin: 0 0 3mm } .cover .v { margin-top: 74mm; font-size: 10pt; color: #e08a2c }
.toc { break-after: page } .toc h1 { break-before: auto }
.toc div { display: flex; border-bottom: .3pt solid #dfe2e5; padding: .75mm 0 } .toc .c { font-weight: bold; margin-top: 2mm }
.toc span { flex: 1 } .toc .s { padding-left: 7mm }
h1 { font-size: 20pt; line-height: 1.2; margin: 0 0 4mm; padding-bottom: 2.5mm; border-bottom: 1.4pt solid #f0841c; break-before: page }
h2 { font-size: 13pt; margin: 8mm 0 2.5mm; break-after: avoid } h1, h2 { string-set: none }
.intro { font-size: 10.4pt; color: #454d54 }
p { margin: 0 0 2.6mm; orphans: 3; widows: 3 }
code { font: 8.6pt "DejaVu Sans Mono", monospace; background: #eef0f2; padding: 0 1mm; border-radius: 1mm; overflow-wrap: anywhere }
pre { font: 8pt/1.5 "DejaVu Sans Mono", monospace; background: #20262b; color: #e9ecee; padding: 3mm 4mm; border-radius: 1.5mm; margin: 0 0 3mm; white-space: pre-wrap; overflow-wrap: anywhere; break-inside: avoid; print-color-adjust: exact; -webkit-print-color-adjust: exact }
.box { border-left: 1.2mm solid #4d86ab; background: #edf4f8; padding: 2.4mm 4mm; margin: 0 0 3mm; break-inside: avoid; print-color-adjust: exact; -webkit-print-color-adjust: exact } .box b.t { display: block }
.box.w { border-color: #c8401f; background: #fbeeea }
figure { margin: 2mm 0 5mm; break-inside: avoid; text-align: center } figure img { max-width: 100%%; max-height: 118mm; border: .4pt solid #9aa1a7 }
figcaption { font-size: 8.4pt; color: #5b636a; margin-top: 1.5mm }
.step { display: table; width: 100%%; border-top: .4pt solid #d7dbde; padding: 3mm 0; break-inside: avoid }
.step > div { display: table-cell; vertical-align: top } .step .n { width: 10mm }
.step .n b { display: block; width: 6.6mm; height: 6.6mm; line-height: 6.6mm; border-radius: 50%%; text-align: center; background: #f0841c; color: #fff; font-size: 9pt; print-color-adjust: exact; -webkit-print-color-adjust: exact }
.step .i { width: 80mm; padding-left: 5mm } .step .i img { width: 75mm; border: .4pt solid #9aa1a7 }
.step .then { color: #454d54; margin: 0; padding-left: 5mm; text-indent: -5mm } .step .then::before { content: "\\2192"; display: inline-block; width: 5mm; text-indent: 0; color: #f0841c }
.steps { margin: 0 0 4mm; border-bottom: .4pt solid #d7dbde }
table { width: 100%%; border-collapse: collapse; margin: 0 0 4mm; font-size: 8.7pt } th, td { text-align: left; vertical-align: top; padding: 1.5mm 2mm; border-bottom: .4pt solid #d7dbde }
th { background: #eef0f2; print-color-adjust: exact; -webkit-print-color-adjust: exact } tr { break-inside: avoid } thead { display: table-header-group }
td:first-child { font-weight: 600 } .k { color: #fefefe; font-size: 1pt; line-height: 1; position: absolute }
"""


def rich(text):
    """**bold** and `code` of the text of the manual."""
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


class Manual:
    def __init__(self, guide, which, lang, work):
        self.version, self.which, self.lang = guide["version"], which, lang
        self.man, self.dir, self.work = guide["manuals"][which], os.path.join(HERE, "pictures", lang), work
        self.missing, self.crops = [], 0
        with open(os.path.join(self.dir, "marks.json"), encoding="utf-8") as f:
            self.marks = json.load(f)

    def t(self, x):
        return x if isinstance(x, str) else x[self.lang]

    def picture(self, name, mark=None):
        """The file to show: the whole picture, or what is around the mark, framed."""
        src = os.path.join(self.dir, name + ".webp")
        if not os.path.exists(src):
            self.missing.append("%s: no picture" % name)
            return None
        im = Image.open(src).convert("RGB")
        if mark:
            at = self.marks.get(name, {}).get("marks", {}).get(self.t(mark))
            if not at:
                self.missing.append("%s: no place for %r" % (name, self.t(mark)))
            else:
                # The marks are in the points of the window: a phone picture has more pixels.
                k = im.width / self.marks[name]["size"][0]
                x, y, w, h = (v * k for v in at)
                cw, ch = min(im.width, max(CROP[0] * k, w + 60 * k)), min(im.height, max(CROP[1] * k, h + 60 * k))
                pad, wide = 5 * k, max(3, round(3 * k))
                ImageDraw.Draw(im).rounded_rectangle(
                    [max(1, x - pad), max(1, y - pad), min(im.width - 2, x + w + pad), min(im.height - 2, y + h + pad)],
                    8 * k, outline=ORANGE, width=wide)
                left = min(max(0, x + w / 2 - cw / 2), im.width - cw)
                top = min(max(0, y + h / 2 - ch / 2), im.height - ch)
                im = im.crop([round(v) for v in (left, top, left + cw, top + ch)])
        self.crops += 1
        out = "%s-%s-%03d.png" % (self.which, self.lang, self.crops)
        im.quantize(192, dither=Image.Dither.NONE).save(os.path.join(self.work, out), optimize=True)
        return out

    def block(self, b):
        if "p" in b:
            return "<p>%s</p>" % rich(self.t(b["p"]))
        for kind, css in (("note", "box"), ("warn", "box w")):
            if kind in b:
                return '<div class="%s"><b class="t">%s</b>%s</div>' % (css, SAY[kind][self.lang], rich(self.t(b[kind])))
        if "code" in b:
            return "<pre>%s</pre>" % html.escape(b["code"], quote=False)
        if "shot" in b:
            f = self.picture(b["shot"])
            return f and '<figure><img src="%s"><figcaption>%s</figcaption></figure>' % (f, rich(self.t(b["caption"]))) or ""
        if "table" in b:
            head, *rows = [[rich(self.t(c)) for c in r] for r in b["table"]]
            return "<table><thead><tr><th>%s</th></tr></thead>%s</table>" % ("</th><th>".join(head), "".join(
                "<tr><td>%s</td></tr>" % "</td><td>".join(r) for r in rows))
        out = []
        for n, s in enumerate(b["steps"], 1):
            f = self.picture(s["shot"], s.get("mark")) if "shot" in s else None
            out.append('<div class="step"><div class="n"><b>%d</b></div><div><p>%s</p>%s</div>%s</div>' % (
                n, rich(self.t(s["do"])), '<p class="then">%s</p>' % rich(self.t(s["then"])) if "then" in s else "",
                '<div class="i"><img src="%s"></div>' % f if f else ""))
        return '<div class="steps">%s</div>' % "".join(out)

    def body(self):
        """The chapters, once: only the table of contents changes between the two passes."""
        out, self.toc = [], []
        for c, chap in enumerate(self.man["chapters"], 1):
            def head(tag, ident, number, title):
                self.toc.append((tag, ident, number, title))
                return '<%s id="%s"><span class="k">@%s@</span>%s %s</%s>' % (tag, ident, ident, number, rich(title), tag)
            out.append(head("h1", chap["id"], "%d." % c, self.t(chap["title"])))
            out.append('<p class="intro">%s</p>' % rich(self.t(chap["intro"])))
            for n, sec in enumerate(chap["sections"], 1):
                out.append(head("h2", "%s-%s" % (chap["id"], sec["id"]), "%d.%d" % (c, n), self.t(sec["title"])))
                out += [self.block(b) for b in sec["blocks"]]
        return "\n".join(out)

    def page(self, body, pages):
        title = self.t(self.man["title"])
        toc = "".join('<div class="%s"><span><a href="#%s">%s %s</a></span>%s</div>' % (
            "c" if tag == "h1" else "s", i, n, rich(t), pages.get(i, "")) for tag, i, n, t in self.toc)
        return ('<!doctype html><html lang="%s"><meta charset="utf-8"><title>SkillFishOS - %s</title><style>%s</style>'
                '<div class="cover"><img src="logo.svg"><h1>SkillFishOS<br>%s</h1><p>%s</p><p class="v">%s %s</p></div>'
                '<div class="toc"><h1>%s</h1>%s</div>%s</html>') % (
            self.lang, title, CSS % {"foot": "SkillFishOS %s - %s" % (self.version, title)}, title,
            rich(self.t(self.man["subtitle"])), SAY["version"][self.lang], self.version, SAY["toc"][self.lang], toc, body)


def to_pdf(source, target):
    try:
        import weasyprint
        weasyprint.HTML(filename=source).write_pdf(target)
        return
    except ImportError:
        chrome = next(filter(None, map(shutil.which, ("google-chrome", "chromium"))), None)
        if not chrome:
            sys.exit("Neither WeasyPrint nor Chrome is installed.")
    with tempfile.TemporaryDirectory(prefix="skf-chrome-") as profile:
        subprocess.run([chrome, "--headless", "--disable-gpu", "--no-first-run", "--user-data-dir=" + profile,
                        "--no-pdf-header-footer", "--print-to-pdf=" + target, "file://" + source],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)


def build(guide, which, lang, out, keep):
    with tempfile.TemporaryDirectory(prefix="skf-manual-") as work:
        shutil.copy(os.path.join(HERE, "../../system/usr/share/icons/hicolor/scalable/apps/skillfishos.svg"),
                    os.path.join(work, "logo.svg"))
        m = Manual(guide, which, lang, work)
        body, pages = m.body(), {}
        name = "skillfishos-%s-%s" % (which, lang)
        source, target = os.path.join(work, name + ".html"), os.path.join(out, name + ".pdf")
        for _ in range(2):                       # the second time the contents know the pages
            with open(source, "w", encoding="utf-8") as f:
                f.write(m.page(body, pages))
            to_pdf(source, target)
            text = subprocess.run(["pdftotext", "-raw", target, "-"], capture_output=True, text=True, check=True).stdout
            pages = {i: n for n, sheet in enumerate(text.split("\f"), 1) for i in re.findall(r"@([a-z0-9-]+)@", sheet)}
        lost = [i for _t, i, _n, _x in m.toc if i not in pages]
        if keep:
            shutil.copytree(work, os.path.join(out, name), dirs_exist_ok=True)
    return name, len(text.split("\f")) - 1, m.missing + ["%s: page not found" % i for i in lost]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(HERE, "guide.json"), encoding="utf-8") as f:
        guide = json.load(f)
    bad = 0
    with concurrent.futures.ProcessPoolExecutor() as pool:
        jobs = [pool.submit(build, guide, w, la, out, "--html" in sys.argv) for w in guide["manuals"] for la in LANGS]
        for job in jobs:
            name, sheets, wrong = job.result()
            print("%s: %d pages" % (name, sheets))
            for w in wrong:
                bad += 1
                print("  FAILED %s" % w)
    sys.exit(bool(bad))
