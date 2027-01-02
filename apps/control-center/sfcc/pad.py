"""Gamepad navigation for the Control Center.

A controller is enough to drive the whole window: the D-pad or the left stick
moves the keyboard focus, A activates, B goes back (Escape), LB/RB switch the
section, Start opens the Status page. Everything is turned into the key
presses the widgets already understand, so no page needs to know about pads.

Reads /dev/input through python3-evdev; when the module or the device is
missing the window simply works without it. Pads can come and go: the folder is
looked at every three seconds, and all the ones connected work.
"""
import select
import threading
import time

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QAbstractItemView, QApplication

try:
    import evdev
    from evdev import ecodes as E
except ImportError:  # the package is only Recommended
    evdev = None
    E = None

# stick: beyond this fraction of the full range it counts as a press
SOGLIA = 0.55
# repeat while held (seconds)
PRIMA_RIPETIZIONE = 0.45
RIPETIZIONE = 0.12


def _e_pad(dev):
    """A gamepad: pad buttons AND sticks or a hat.

    ydotoold's virtual device declares every button there is, BTN_SOUTH
    included, and has no axes. It was taken for a pad on every machine that
    runs ydotool (both test machines do): the window listened to it, and an
    automation typing through ydotool could have moved the focus."""
    if "ydotool" in (dev.name or "").lower():
        return False
    caps = dev.capabilities()
    keys = caps.get(E.EV_KEY, [])
    if E.BTN_SOUTH not in keys and E.BTN_GAMEPAD not in keys:
        return False
    return bool(caps.get(E.EV_ABS))


class _Reader:
    """One pad: its events, turned into the names the window knows."""

    def __init__(self, dev, emit):
        self.dev, self.emit = dev, emit
        self.ranges = {code: (info.min, info.max) for code, info in dev.capabilities().get(E.EV_ABS, [])}
        self.held = {}      # (what is held, direction) -> when it repeats next
        self.buttons = {E.BTN_SOUTH: "ok", E.BTN_EAST: "indietro", E.BTN_TL: "sezione-prec",
                        E.BTN_TR: "sezione-succ", E.BTN_START: "stato"}
        self.dpad = {E.BTN_DPAD_UP: "su", E.BTN_DPAD_DOWN: "giu",
                     E.BTN_DPAD_LEFT: "sinistra", E.BTN_DPAD_RIGHT: "destra"}
        self.axes = {E.ABS_Y: ("su", "giu"), E.ABS_X: ("sinistra", "destra"),
                     E.ABS_HAT0Y: ("su", "giu"), E.ABS_HAT0X: ("sinistra", "destra")}

    def _direction(self, source, name, down):
        # by source: a stick that trembles at its centre must not let go of the D-pad
        if not down:
            self.held.pop((source, name), None)
        elif (source, name) not in self.held:
            self.held[(source, name)] = time.monotonic() + PRIMA_RIPETIZIONE
            self.emit(name)

    def _position(self, code, value):
        """From -1 to 1, whatever range the pad declares."""
        lo, hi = self.ranges.get(code, (-1, 1))
        return (value - (lo + hi) / 2.0) / ((hi - lo) / 2.0 or 1)

    def event(self, ev):
        if ev.type == E.EV_KEY and ev.value != 2:           # 2 = repeat, we do our own
            if ev.code in self.dpad:
                self._direction("dpad", self.dpad[ev.code], ev.value == 1)
            elif ev.value == 1 and ev.code in self.buttons:
                self.emit(self.buttons[ev.code])
        elif ev.type == E.EV_ABS and ev.code in self.axes:
            f = self._position(ev.code, ev.value)
            low, high = self.axes[ev.code]
            self._direction(ev.code, low, f < -SOGLIA)
            self._direction(ev.code, high, f > SOGLIA)

    def repeat(self):
        now = time.monotonic()
        for key, when in list(self.held.items()):
            if now >= when:
                self.held[key] = now + RIPETIZIONE
                self.emit(key[1])


class Pad(QObject):
    """Emits `tasto(nome)` from a reader thread; the window maps names to keys."""

    tasto = pyqtSignal(str)
    collegato = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._vivo = True
        self._thread = None
        self.nome = ""
        if evdev is not None:
            app = QApplication.instance()
            if app is not None:
                app.aboutToQuit.connect(self.ferma)
            self._thread = threading.Thread(target=self._giro, daemon=True)
            # when the window is up: started here, it found the pad before anybody listened
            QTimer.singleShot(0, self._thread.start)

    def ferma(self):
        self._vivo = False

    def _emetti(self, segnale, *valori):
        """Emit from the reader thread, unless the window is already gone.

        The thread outlives the Qt object when the window closes: emitting then
        raised "wrapped C/C++ object of type Pad has been deleted", printed as a
        traceback on every exit on a machine with a pad-like input device. The
        release check found it by opening the window offscreen (22/09/2026).
        """
        if not self._vivo:
            return False
        try:
            segnale.emit(*valori)
            return True
        except RuntimeError:
            # the C++ side of this object was deleted: stop reading
            self._vivo = False
            return False

    # ---- reader thread ---------------------------------------------------------
    def _new_pads(self, seen):
        """The pads plugged in since the last look. `seen` holds the nodes already
        looked at: opening all of them every few seconds would be for nothing."""
        paths = set(evdev.list_devices())
        seen &= paths
        out = []
        for p in sorted(paths - seen):
            try:
                d = evdev.InputDevice(p)
            except OSError:
                continue        # not ready yet: the next round tries again
            seen.add(p)
            try:
                if _e_pad(d):
                    out.append(d)
                    continue
            except OSError:
                # gone while we were asking what it is
                pass
            d.close()
        return out

    def _giro(self):
        """Every pad that is connected drives the window, not only the first one.
        The thread sleeps until one of them moves."""
        seen, pads, look = set(), {}, 0.0
        while self._vivo:
            now = time.monotonic()
            if now >= look:
                look = now + 3
                for d in self._new_pads(seen):
                    pads[d.fileno()] = _Reader(d, lambda name: self._emetti(self.tasto, name))
                    self.nome = d.name
                    self._emetti(self.collegato, True)
            held = any(r.held for r in pads.values())
            try:
                ready = select.select(list(pads), [], [], 0.03 if held else 0.5)[0]
            except (OSError, ValueError):
                ready = list(pads)      # one of them is gone: its read says which
            for fd in ready:
                try:
                    for ev in pads[fd].dev.read():
                        pads[fd].event(ev)
                except BlockingIOError:
                    continue
                except OSError:
                    # unplugged: the others go on. Forgotten too, or the same pad back
                    # under the same name within three seconds would not be looked at
                    gone = pads.pop(fd).dev
                    seen.discard(gone.path)
                    try:
                        gone.close()
                    except OSError:
                        # already gone: nothing left to close
                        pass
                    if not pads:
                        self.nome = ""
                        self._emetti(self.collegato, False)
            for r in pads.values():
                r.repeat()
        for r in pads.values():
            r.dev.close()


# what each pad action becomes on the keyboard
TASTI = {
    "su": (Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier),
    "giu": (Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier),
    "sinistra": (Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier),
    "destra": (Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier),
    "ok": (Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier),
    "indietro": (Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier),
}


# an open menu or drop-down list takes the arrows and Return
TASTI_MENU = {"su": Qt.Key.Key_Up, "giu": Qt.Key.Key_Down, "ok": Qt.Key.Key_Return}


def _in_a_list(w, nome):
    """Is there another row that way? Past the last one the focus moves on as elsewhere."""
    if not isinstance(w, QAbstractItemView) or w.model() is None or nome not in ("su", "giu"):
        return False
    row, rows = w.currentIndex().row(), w.model().rowCount()
    return row < rows - 1 if nome == "giu" else row > 0


def invia_tasto(nome):
    """Deliver the key press (and release) to the widget that has the focus."""
    popup = QApplication.activePopupWidget()
    w = (popup.focusWidget() or popup) if popup else QApplication.focusWidget()
    if w is None:
        return
    key, mod = TASTI[nome]
    if nome in TASTI_MENU and (popup or _in_a_list(w, nome)):
        key, mod = TASTI_MENU[nome], Qt.KeyboardModifier.NoModifier
    QApplication.postEvent(w, QKeyEvent(QEvent.Type.KeyPress, key, mod))
    QApplication.postEvent(w, QKeyEvent(QEvent.Type.KeyRelease, key, mod))
