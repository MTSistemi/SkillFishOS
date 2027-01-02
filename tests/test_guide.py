"""The manuals: guide.json, its pictures, the Guide of the Control Center and the page of
the Remote Manager. A step that names a picture or a control must find it."""
import json
import os
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANUAL = ROOT / "docs" / "manual"
GUIDE = json.loads((MANUAL / "guide.json").read_text(encoding="utf-8"))
LANGS = ("it", "en")


def walk(x):
    yield x
    for y in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()):
        yield from walk(y)


def test_every_text_is_in_both_languages():
    for x in walk(GUIDE):
        if isinstance(x, dict) and ("it" in x or "en" in x):
            assert set(x) == set(LANGS) and all(x.values()), x
            assert x["it"].count("**") % 2 == x["en"].count("**") % 2 == 0, x


@pytest.mark.parametrize("lang", LANGS)
def test_every_picture_and_every_control_is_there(lang):
    folder = MANUAL / "pictures" / lang
    marks = json.loads((folder / "marks.json").read_text(encoding="utf-8"))
    used = set()
    for x in walk(GUIDE):
        if isinstance(x, dict) and "shot" in x:
            used.add(x["shot"])
            mark = x.get("mark")
            if mark:
                mark = mark if isinstance(mark, str) else mark[lang]
                assert mark in marks[x["shot"]]["marks"], (x["shot"], mark)
    assert used == {p.stem for p in folder.glob("*.webp")} == set(marks)


@pytest.mark.parametrize("which", GUIDE["manuals"])
def test_the_chapters_can_be_reached(which):
    chapters = GUIDE["manuals"][which]["chapters"]
    assert len({c["id"] for c in chapters}) == len(chapters)
    for c in chapters:
        assert len({s["id"] for s in c["sections"]}) == len(c["sections"]) > 0


def test_a_section_the_text_sends_to_exists():
    """"see **Title**" is a link: the title has to be the one of a section."""
    for which, manual in GUIDE["manuals"].items():
        for lang, see in (("it", r"[Vv]edi \*\*(.+?)\*\*"), ("en", r"[Ss]ee \*\*(.+?)\*\*")):
            titles = {x["title"][lang] for c in manual["chapters"] for x in [c] + c["sections"]}
            for x in walk(manual):
                if isinstance(x, dict) and lang in x:
                    assert set(re.findall(see, x[lang])) <= titles, x[lang]


@pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
def test_the_guide_of_the_control_center(monkeypatch):
    pytest.importorskip("PyQt6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.syspath_prepend(str(ROOT / "apps" / "control-center"))
    monkeypatch.syspath_prepend(str(ROOT / "system" / "usr" / "share" / "skillfish"))
    from PyQt6.QtWidgets import QApplication, QWidget
    app = QApplication.instance() or QApplication([])
    from sfcc.pages import guide
    monkeypatch.setattr(guide.Guide.__init__, "__defaults__", (str(MANUAL), "en"))

    class Window(QWidget):
        demone = None
    window = Window()
    p = guide.Pagina(window)
    p.resize(1100, 800)
    p.show()
    p.attiva()
    for which, manual in GUIDE["manuals"].items():
        p.choose(which)
        for c in manual["chapters"]:
            p.go(c["id"])
            assert p.shown[:2] == (which, c["id"])
    p.choose("user")
    link = re.search(r'href="#(cc/cc-open)"', p.guide.chapter("user", "snapshots", 900))
    p.go(*link.group(1).split("/"))
    assert p.tree.currentItem().text(0) == "Opening the Control Center"
    # a picture is cut around the control, and one that is missing is not a crash
    whole, cut = p.guide.picture("status-theme"), p.guide.picture("status-theme|Abyss")
    assert cut.width() == guide.STEP_WIDTH < whole.width()
    assert p.guide.picture("no-such-picture").isNull()
    p.search.setText("fan silent")
    found = [p.tree.topLevelItem(i) for i in range(p.tree.topLevelItemCount())]
    assert "Setting the fan" in {t.child(n).text(0) for t in found for n in range(t.childCount())}
    p.search.setText("zzzz")
    assert p.tree.topLevelItemCount() == 1 and not p.tree.topLevelItem(0).childCount()
    p.close()
    app.processEvents()
