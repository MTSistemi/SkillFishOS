"""The gamepad that drives the Control Center: pads made of a pipe, no hardware."""
import os
import pathlib
import sys
import time
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
pytest.importorskip("PyQt6")
evdev = pytest.importorskip("evdev")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for folder in (ROOT / "apps/control-center", ROOT / "system/usr/share/skillfish"):
    if str(folder) not in sys.path:
        sys.path.append(str(folder))

from evdev import AbsInfo, ecodes as E                 # noqa: E402
from PyQt6.QtWidgets import (QApplication, QComboBox, QListWidget, QPushButton,  # noqa: E402
                             QVBoxLayout, QWidget)

from sfcc import pad                                   # noqa: E402

app = QApplication.instance() or QApplication([])


class FakeDev:
    def __init__(self, name, keys=(E.BTN_SOUTH,), axes=True):
        self.name, self.keys, self.axes = name, list(keys), axes
        self.r, self.w = os.pipe()
        self.todo, self.gone, self.closed = [], False, False

    def capabilities(self):
        # the sticks of a DualSense go from 0 to 255, the D-pad from -1 to 1
        stick, hat = AbsInfo(128, 0, 255, 0, 0, 0), AbsInfo(0, -1, 1, 0, 0, 0)
        return {E.EV_KEY: self.keys,
                E.EV_ABS: [(E.ABS_X, stick), (E.ABS_Y, stick), (E.ABS_HAT0X, hat), (E.ABS_HAT0Y, hat)]
                if self.axes else []}

    def fileno(self):
        return self.r

    def send(self, *events):
        self.todo += [types.SimpleNamespace(type=t, code=c, value=v) for t, c, v in events]
        os.write(self.w, b"x")

    def unplug(self):
        self.gone = True
        os.write(self.w, b"x")

    def read(self):
        os.read(self.r, 64)
        if self.gone:
            raise OSError(19, "No such device")
        out, self.todo = self.todo, []
        yield from out

    def close(self):
        self.closed = True


@pytest.fixture
def pads(monkeypatch):
    """Start a Pad with these devices; `said` holds what the window would hear."""
    devices, made, opened = {}, [], []

    def open_device(path):
        opened.append(path)
        devices[path].path = path
        return devices[path]
    monkeypatch.setattr(pad.evdev, "list_devices", lambda: list(devices))
    monkeypatch.setattr(pad.evdev, "InputDevice", open_device)

    def start(**named):
        devices.update(named)
        p = pad.Pad()
        p.said, p.seen, p.opened, p.devices = [], [], opened, devices
        p.tasto.connect(p.said.append)
        p.collegato.connect(p.seen.append)
        made.append(p)
        return p
    yield start
    for p in made:
        p.ferma()
        if p._thread.ident:
            p._thread.join(3)
        assert not p._thread.is_alive()


def wait(until, seconds=6):
    end = time.monotonic() + seconds
    while not until() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    assert until()


def test_the_arrows_walk_a_list_and_then_leave_it():
    w = QWidget()
    v = QVBoxLayout(w)
    games, after = QListWidget(), QPushButton("after")
    games.addItems(["one", "two", "three"])
    v.addWidget(games)
    v.addWidget(after)
    w.show()
    w.activateWindow()
    games.setFocus()
    wait(lambda: QApplication.focusWidget() is games)
    seen = []
    for name in ("giu", "giu", "su", "giu"):
        pad.invia_tasto(name)
        app.processEvents()
        seen.append(games.currentRow())
    assert seen == [1, 2, 1, 2]             # the first row is current as soon as the list has the focus
    pad.invia_tasto("giu")
    wait(lambda: QApplication.focusWidget() is after)
    w.close()


def test_a_drop_down_is_opened_and_picked():
    c = QComboBox()
    c.addItems(["1080", "1440", "2160"])
    c.show()
    c.activateWindow()
    c.setFocus()
    wait(lambda: QApplication.focusWidget() is c)
    pad.invia_tasto("ok")
    wait(lambda: QApplication.activePopupWidget() is not None)
    for name in ("giu", "giu", "ok"):
        pad.invia_tasto(name)
        app.processEvents()
    wait(lambda: QApplication.activePopupWidget() is None)
    assert c.currentText() == "2160"
    c.close()


def test_every_pad_moves_the_window(pads):
    one, two = FakeDev("one"), FakeDev("two")
    p = pads(a=one, b=two, keyboard=FakeDev("keys", keys=(E.KEY_A,)),
             virtual=FakeDev("ydotoold virtual device"))
    wait(lambda: p.seen == [True, True])
    one.send((E.EV_KEY, E.BTN_SOUTH, 1), (E.EV_KEY, E.BTN_SOUTH, 0))
    wait(lambda: p.said == ["ok"])
    two.send((E.EV_KEY, E.BTN_TR, 1), (E.EV_KEY, E.BTN_TR, 0))
    wait(lambda: p.said == ["ok", "sezione-succ"])
    # one goes, the other still works
    del p.devices["a"]
    one.unplug()
    wait(lambda: one.closed)
    two.send((E.EV_KEY, E.BTN_EAST, 1), (E.EV_KEY, E.BTN_EAST, 0))
    wait(lambda: p.said[-1] == "indietro")
    assert p.seen == [True, True]
    del p.devices["b"]
    two.unplug()
    wait(lambda: p.seen == [True, True, False])


def test_a_direction_held_repeats_and_stops(pads):
    one = FakeDev("one")
    p = pads(a=one)
    wait(lambda: p.seen)
    one.send((E.EV_ABS, E.ABS_HAT0Y, 1))
    wait(lambda: p.said)
    # a stick that trembles at its centre does not let go of the D-pad
    one.send((E.EV_ABS, E.ABS_Y, 130))
    wait(lambda: len(p.said) >= 3)
    assert set(p.said) == {"giu"}
    one.send((E.EV_ABS, E.ABS_HAT0Y, 0))
    wait(lambda: not one.todo)
    time.sleep(0.1)
    app.processEvents()
    n = len(p.said)
    time.sleep(0.5)
    app.processEvents()
    assert len(p.said) == n


def test_the_stick_counts_only_past_the_middle(pads):
    one = FakeDev("one")
    p = pads(a=one)
    wait(lambda: p.seen)
    one.send((E.EV_ABS, E.ABS_X, 90), (E.EV_ABS, E.ABS_X, 160), (E.EV_ABS, E.ABS_X, 255), (E.EV_ABS, E.ABS_X, 128))
    wait(lambda: p.said)
    assert p.said == ["destra"]


def test_a_pad_back_at_once_under_the_same_name_works(pads):
    one, again = FakeDev("one"), FakeDev("one")
    p = pads(a=one)
    wait(lambda: p.seen == [True])
    p.devices["a"] = again
    one.unplug()
    wait(lambda: p.seen == [True, False, True])
    again.send((E.EV_KEY, E.BTN_SOUTH, 1), (E.EV_KEY, E.BTN_SOUTH, 0))
    wait(lambda: p.said == ["ok"])


def test_a_device_is_looked_at_once(pads):
    p = pads(a=FakeDev("one"), keyboard=FakeDev("keys", keys=(E.KEY_A,)))
    wait(lambda: p.seen)
    time.sleep(3.6)
    assert sorted(p.opened) == ["a", "keyboard"]
