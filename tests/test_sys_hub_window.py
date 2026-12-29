"""The window that follows a transaction must notice when the work has died."""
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
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "system/usr/share/skillfish"))
import palette                                                  # noqa: E402


@pytest.fixture(scope="module")
def hub():
    loader = importlib.machinery.SourceFileLoader("hub_window", str(ROOT / "apps/hub/skillfish-hub"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("hub_window", loader))
    loader.exec_module(mod)
    return mod


@pytest.fixture
def state(hub, tmp_path, monkeypatch):
    f = tmp_path / "tx.json"
    monkeypatch.setattr(hub, "TX_JSON", str(f))
    monkeypatch.setattr(hub.os.path, "isdir", lambda p: True)

    def write(age, unit, **more):
        f.write_text(json.dumps(dict({"stato": "in-corso", "rc": None, "azione": "aggiorna",
                                      "quando": int(time.time() - age)}, **more)))
        monkeypatch.setattr(hub, "run", lambda cmd, t=0: (0 if unit == "active" else 3, unit + "\n", ""))
    return write


@pytest.mark.parametrize("age,unit,running", [
    (3600, "active", True), (3600, "inactive", False), (3600, "failed", False),
    (2, "inactive", True),            # just written: the unit may still have to start
    (3600, "", True)])                # systemctl says nothing: no verdict
def test_a_dead_transaction_is_not_running(hub, state, age, unit, running):
    state(age, unit)
    assert hub.tx_in_corso() is running


def test_a_finished_one_is_neither(hub, state):
    state(3600, "inactive", stato="finita", rc=0)
    assert hub.tx_in_corso() is False and hub.tx_interrotta(hub.tx_stato()) is False


def test_the_window_ends_when_the_work_has_died(hub, state, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(hub, "TX_LOG", str(tmp_path / "none.log"))
    state(3600, "inactive")
    ended = []
    w = hub.SeguiTransazione(None, "x", alla_fine=ended.append)
    for _ in range(12):
        w._giro()
    assert ended == [None] and not w._timer.isActive()
    assert w.log.toPlainText().strip()
    w.deleteLater()
    app.processEvents()


def test_the_key_address_never_goes_through_a_shell():
    source = (ROOT / "apps/hub/skillfish-hub").read_text(encoding="utf-8")
    assert '["bash", "-c"' not in source


def test_an_open_window_takes_the_colours_of_another_theme(hub):
    from PyQt6.QtWidgets import QApplication, QLabel
    app = QApplication.instance() or QApplication([])
    before, sheet = dict(palette.PALETTE), app.styleSheet()

    class Window:
        rebuilt = 0

        def _build_categories(self):
            self.rebuilt += 1

    window, label = Window(), QLabel("x")
    try:
        palette.adopt(palette.BRASS)
        label.setStyleSheet("color:#d8a849;")
        assert "#d8a849" in label.styleSheet()
        hub._new_theme(app, window, dict(palette.ABYSS))
        assert palette.ABYSS["accent"] in label.styleSheet() and window.rebuilt == 1
        hub._new_theme(app, window, dict(palette.BRASS))
        assert "#d8a849" in label.styleSheet()
    finally:
        palette.adopt(before)
        app.setStyleSheet(sheet)
        label.deleteLater()
