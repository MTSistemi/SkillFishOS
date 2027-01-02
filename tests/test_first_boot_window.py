"""The first window of a new system: what to install."""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")
from PyQt6.QtCore import QPoint, Qt, QTimer                     # noqa: E402
from PyQt6.QtTest import QTest                                  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMessageBox           # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "system/usr/share/skillfish"))
APP = QApplication.instance() or QApplication([])


@pytest.fixture
def first(monkeypatch, tmp_path):
    monkeypatch.setenv("LC_ALL", "en_US.UTF-8")
    loader = importlib.machinery.SourceFileLoader("first_boot", str(ROOT / "apps/first-boot/skillfish-primo-avvio"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("first_boot", loader))
    loader.exec_module(m)
    monkeypatch.setattr(m, "CATALOGO", str(ROOT / "system/usr/share/skillfish/primo-avvio-catalogo.json"))
    monkeypatch.setattr(m, "STATO", str(tmp_path / "state.json"))
    monkeypatch.setattr(m, "governor_is_off", lambda: False)
    return m


def fake_pkexec(tmp_path, monkeypatch, body):
    p = tmp_path / "pkexec"
    p.write_text("#!/bin/sh\n" + body + "\n")
    p.chmod(0o755)
    monkeypatch.setenv("PATH", "%s:%s" % (tmp_path, os.environ["PATH"]))


def test_the_window_is_alive_while_the_password_is_asked(first, monkeypatch, tmp_path):
    fake_pkexec(tmp_path, monkeypatch, 'sleep 1; echo "$@" > %s/asked' % tmp_path)
    w = first.Finestra()
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(w.scelta.isEnabled()))
    timer.start(50)
    w.installa(["org.mozilla.firefox"])
    timer.stop()
    assert len(ticks) >= 3 and not any(ticks)          # it went on drawing, and took no other click
    assert (tmp_path / "asked").read_text().split()[1:] == ["installa", "org.mozilla.firefox"]
    assert w.pile.currentWidget() is w.avanz
    w.avanz.t.stop()
    w.deleteLater()


@pytest.mark.parametrize("code, told", [(126, False), (1, True)])
def test_a_refusal_leaves_the_choice_on_the_screen(first, monkeypatch, tmp_path, code, told):
    fake_pkexec(tmp_path, monkeypatch, "echo broken >&2; exit %d" % code)
    said = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a: said.append(a[2])))
    w = first.Finestra()
    w.installa(["org.mozilla.firefox"])
    assert w.pile.currentWidget() is w.scelta and w.scelta.isEnabled()
    assert said == (["broken"] if told else [])
    w.deleteLater()


def test_a_click_anywhere_on_the_card_ticks_it(first):
    w = first.Finestra()
    w.show()
    end = time.time() + 0.2
    while time.time() < end:
        APP.processEvents()
    card = w.scelta.voci[0]
    before = card.casella.isChecked()
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(card.width() - 5, card.height() - 5))
    assert card.casella.isChecked() is not before
    QTest.mouseClick(card.casella, Qt.MouseButton.LeftButton, pos=QPoint(8, card.casella.height() // 2))
    assert card.casella.isChecked() is before           # the box itself counts once, not twice
    w.deleteLater()


def state(first, boot, phase="incompleto"):
    pathlib.Path(first.STATO).write_text(json.dumps({"fase": phase, "avvio": boot, "corrente": 2, "app": [
        {"nome": "Steam", "stato": "fatta", "perc": 100}, {"nome": "Firefox", "stato": "errore", "perc": 0}]}))


def test_the_end_of_the_last_start_is_not_the_end_of_this_one(first):
    page = first.PaginaAvanzamento(lambda: None)
    state(first, "another-boot")
    page.parti()
    assert page.t.isActive()                            # it goes on looking
    assert page.righe["Firefox"].stato.text() == "waiting" and page.righe["Steam"].stato.text() == "done"
    assert "next boot" in page.nota.text() and "did not download" not in page.nota.text()
    state(first, first.this_boot())
    page.leggi()
    assert not page.t.isActive() and "did not download" in page.nota.text()
    assert "failed" in page.righe["Firefox"].stato.text()
    page.deleteLater()


@pytest.mark.parametrize("works", [True, False])
def test_a_theme_can_be_chosen_and_the_ticks_stay(first, monkeypatch, tmp_path, works):
    command = tmp_path / "skillfish-theme"
    command.write_text('#!/bin/sh\necho "$@" >> %s/asked\n%s\n' % (tmp_path, "exit 0" if works else "echo no Plasma >&2; exit 1"))
    command.chmod(0o755)
    monkeypatch.setattr(first, "THEME", str(command))
    monkeypatch.setattr(first, "LOOKS", str(ROOT / "theme/look-and-feel/org.skillfish.%s/contents/defaults"))
    monkeypatch.setattr(first, "IN_USE", "steampunk")
    again, told = [], []
    monkeypatch.setattr(first.os, "execv", lambda *a: again.append(a))
    monkeypatch.setattr(first.QMessageBox, "warning", lambda *a: told.append(a[-1]))
    w = first.Finestra()
    assert [b.text() for b in w.scelta.looks] == ["Steampunk", "Abyss", "Coral", "Medusa", "Pearl"]
    assert [b.isChecked() for b in w.scelta.looks] == [True, False, False, False, False]
    w.scelta.looks[0].click()                                   # the one in use: nothing to do
    assert not (tmp_path / "asked").exists() and w.scelta.looks[0].isChecked()
    w.scelta.segna(["com.valvesoftware.Steam"])
    w.scelta.looks[2].click()
    assert (tmp_path / "asked").read_text() == "coral\n"
    if works:
        assert [a[1][2:] for a in again] == [["--chosen", "com.valvesoftware.Steam"]] and not told
    else:
        assert not again and told == ["no Plasma"]
        assert w.scelta.isEnabled() and [b.isChecked() for b in w.scelta.looks] == [True, False, False, False, False]
    w.deleteLater()


def test_without_our_themes_nothing_is_asked(first, monkeypatch):
    monkeypatch.setattr(first, "THEME", "/nowhere")
    w = first.Finestra()
    assert w.scelta.looks == []
    w.deleteLater()
