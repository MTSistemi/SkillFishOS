# -*- coding: utf-8 -*-
"""The privileged helper, started once and talked to over JSON lines.

Pages that only READ (status, monitor, fan readings) never start it: the
password is asked the first time something has to be WRITTEN as root, and
then kept for the session by polkit (auth_admin_keep). One helper for every
section instead of one per app, which is the point of a single window.
"""
import json
import subprocess
import threading

from PyQt6.QtCore import QThread, pyqtSignal

from .common import HELPER, L, LANG, _TR


def nella_lingua(r):
    """The refusals of the helper come with both languages: keep the right one."""
    campo = r.get("msg_campo") if isinstance(r, dict) else None
    if not campo:
        return r
    if LANG == "it":
        r[campo] = r.get(campo + "_it") or r.get(campo)
        return r
    en, valori = r.get("msg_en") or "", tuple(r.get("msg_valori") or ())
    try:
        r[campo] = _TR(en) % valori if valori else _TR(en)
    except (TypeError, ValueError):
        # a translation with the wrong placeholders: the English is already there
        pass
    return r


class Demone:
    def __init__(self):
        self.p = None
        self.lock = threading.Lock()
        # how long a click may wait for a command already running: past this the
        # window would look frozen, so it is told instead of being kept waiting
        self.attesa_finestra = 2.0
        self.rifiutato = False

    def attivo(self):
        return self.p is not None and self.p.poll() is None

    def avvia(self):
        """Start the helper through pkexec. False if the user cancelled.

        Called with the lock held: two threads asking at once would otherwise
        show two password dialogs and leave one helper behind.
        """
        if self.attivo():
            return True
        if self.rifiutato:
            return False
        try:
            self.p = subprocess.Popen(["pkexec", HELPER], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      text=True, bufsize=1)
            riga = self.p.stdout.readline()
            if not riga:
                self.p = None
                self.rifiutato = True
                return False
            pronto = json.loads(riga).get("ready", False)
            # ask it to undo what is only on trial if this window goes away,
            # even in a way that runs no code of ours
            self._scambia({"cmd": "sorveglia-prove"})
            return pronto
        except Exception:
            self.p = None
            self.rifiutato = True
            return False

    def _scambia(self, kw):
        self.p.stdin.write(json.dumps(kw) + "\n")
        self.p.stdin.flush()
        return self.p.stdout.readline()

    def cmd(self, insisti=True, **kw):
        """Send one command and wait for its reply. Never raises.

        A command is normally the answer to a click, so a password refused
        earlier is asked again: without that, one Cancel (or one mistyped
        password) left every button of the window silent for good.

        ⚠️ `insisti=False` for what nobody asked for (automatic reads, putting a
        value back): those would show the password dialog on their own.
        """
        in_finestra = threading.current_thread() is threading.main_thread()
        if not self.lock.acquire(timeout=self.attesa_finestra if in_finestra else -1):
            return {"ok": False, "occupato": True,
                    "err": L("un'altra operazione è ancora in corso: riprova fra poco",
                             "another operation is still running: try again in a moment")}
        try:
            if insisti:
                self.rifiutato = False
            if not self.avvia():
                return {"ok": False, "annullato": True,
                        "err": L("autenticazione annullata", "authentication cancelled")}
            try:
                riga = self._scambia(kw)
                if not riga:
                    self.p = None
                    return {"ok": False, "err": L("helper terminato", "helper exited")}
                return nella_lingua(json.loads(riga))
            except Exception as e:
                self.p = None
                return {"ok": False, "err": str(e)}
        finally:
            self.lock.release()

    def chiudi(self):
        if self.attivo():
            try:
                # the pipe is closed too: a helper busy with something long finds
                # it when it is done, and leaves on its own
                self.p.stdin.write('{"cmd":"quit"}\n')
                self.p.stdin.close()
                self.p.wait(timeout=3)
            except Exception:
                try:
                    self.p.kill()
                except Exception:
                    # already dead: nothing left to kill
                    pass
        self.p = None


class Lavoro(QThread):
    """Run a function off the GUI thread and hand its result back."""
    finito = pyqtSignal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            r = self.fn()
        except Exception as e:
            r = {"ok": False, "err": str(e)}
        self.finito.emit(r)


_lavori = []


def _via(t):
    if t in _lavori:
        _lavori.remove(t)


def in_sfondo(fn, poi, padre=None):
    """Start fn in a thread; call poi(result) on the GUI thread when done."""
    t = Lavoro(fn, padre)
    _lavori.append(t)
    t.finito.connect(poi)
    # ⚠️ only here, when the thread is over: at `finito` it is still inside run(),
    # and letting go of a QThread that runs takes the whole program down
    t.finished.connect(lambda: _via(t))
    # with a parent it would stay until the window closes, one every few seconds
    t.finished.connect(t.deleteLater)
    t.start()
    return t


def lavori_in_corso(finestra=None):
    """True while a thread of ours runs: those of in_sfondo, and with `finestra`
    the ones its pages made themselves (downloads, installations, tests)."""
    altri = finestra.findChildren(QThread) if finestra is not None else []
    return any(t.isRunning() for t in _lavori + altri)
