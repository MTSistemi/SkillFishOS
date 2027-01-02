"""The window that decides what the HUD shows."""
import ast
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")
from PyQt6.QtCore import QEvent                                 # noqa: E402
from PyQt6.QtWidgets import QApplication                        # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "system/usr/share/skillfish"))
import aiuto                                                     # noqa: E402 - ours, not the installed one
APP = QApplication.instance() or QApplication([])


@pytest.fixture
def hud(tmp_path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader("hud_window", str(ROOT / "apps/hud/skillfish-hud-editor"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("hud_window", loader))
    loader.exec_module(m)
    monkeypatch.setattr(m, "PREF", str(tmp_path / "hud.json"))
    monkeypatch.setattr(m, "AUTO", str(tmp_path / "autostart.desktop"))
    monkeypatch.setattr(m.hud_dati, "dati", lambda: {"thread": 8, "cpu_mhz_g": "3.5"})
    yield m
    for w in APP.topLevelWidgets():          # or its timer goes on during the tests of others
        w.close()
        w.deleteLater()
    APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.mark.parametrize("text", ["", "[1]", "{broken", '{"larghezza": "wide", "font": null, "voci": "cpu"}'])
def test_a_damaged_file_does_not_keep_it_shut(hud, text):
    pathlib.Path(hud.PREF).write_text(text)
    w = hud.Finestra()
    assert w.larghezza.value() == 240 and w.dim.value() == 9
    assert w.scelte() == hud.ORDINE_PREDEFINITO
    w.resize(900, 600)
    w.grab()                                # draws the preview too


def test_nothing_chosen_stays_nothing(hud):
    pathlib.Path(hud.PREF).write_text(json.dumps({"voci": [], "larghezza": 300}))
    w = hud.Finestra()
    assert w.scelte() == [] and w.larghezza.value() == 300


def test_the_open_window_follows_a_change_of_theme(hud):
    import palette
    before, w = dict(palette.PALETTE), hud.Finestra()
    try:
        for name in ("pearl", "steampunk"):
            w.tema_nuovo(palette.OWN[name])
            text = palette.OWN[name]["text"]
            assert w.elenco.item(0).foreground().color().name() == text
            assert w.anteprima.CHIARO.name() == hud.HUD_COLOURS.get(name, hud.BRASS_HUD)[1]
            assert text in APP.palette().windowText().color().name()
            sheets = {b.styleSheet() for b in w.findChildren(hud.Aiuto)}
            assert sheets == {palette.restyle(aiuto._BRASS, palette.OWN[name])}
        w.grab()
    finally:
        palette.adopt(before)


def test_the_preview_has_the_colours_the_hud_gets():
    """One list for the real HUD, in skillfish-theme, and the same here."""
    theme = (ROOT / "system/usr/local/bin/skillfish-theme").read_text(encoding="utf-8")
    window = (ROOT / "apps/hud/skillfish-hud-editor").read_text(encoding="utf-8")
    colours = ast.literal_eval(theme.split("\nHUD = ", 1)[1].split("\n}", 1)[0] + "\n}")
    for name, row in colours.items():
        assert "(" + ", ".join('"#%s"' % c for c in row) + ")" in window, name
