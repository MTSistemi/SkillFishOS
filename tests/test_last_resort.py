"""A window stays open when an error reaches nobody: PyQt would end the program."""
import os
import pathlib
import re
import subprocess
import sys
import textwrap

import pytest

pytest.importorskip("PyQt6")
ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARED = ROOT / "system/usr/share/skillfish"
WINDOWS = sorted(p for p in (ROOT / "apps").glob("*/skillfish-*")
                 if p.is_file() and "QApplication(sys.argv)" in p.read_text(encoding="utf-8"))

START = """
import sys, threading
sys.path.insert(0, %r)
from PyQt6.QtCore import QThread, QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox
app = QApplication(sys.argv)
def said(parent, title, text):
    assert threading.current_thread() is threading.main_thread()
    print("SAID", title, "|", text.replace("\\n", " "), flush=True)
QMessageBox.warning = said
def broken():
    raise OSError("no such folder")
QTimer.singleShot(400, lambda: (print("STILL HERE", flush=True), app.exit(0)))
""" % str(SHARED)


def run(body, lang="C"):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", LC_ALL=lang, LANG=lang, LANGUAGE="")
    return subprocess.run([sys.executable, "-c", START + textwrap.dedent(body) + "\nsys.exit(app.exec())"],
                          capture_output=True, text=True, env=env, timeout=60)


def test_without_it_the_program_ends():
    r = run("""
        import ctypes
        ctypes.CDLL(None).prctl(4, 0)       # PR_SET_DUMPABLE: it falls on purpose, no crash report
        QTimer.singleShot(0, broken)""")
    assert r.returncode != 0 and "STILL HERE" not in r.stdout


def test_an_error_that_repeats_is_said_once_and_always_written():
    r = run("""
        from last_resort import install
        install("Fan")
        t = QTimer(); t.timeout.connect(broken); t.start(50)""")
    assert r.returncode == 0 and r.stdout.endswith("STILL HERE\n")
    assert r.stdout.count("SAID") == 1 and "SAID Fan | Something went wrong:" in r.stdout
    assert "OSError: no such folder" in r.stdout
    assert r.stderr.count("OSError: no such folder") > 2


def test_an_error_in_the_background_is_said_by_the_window():
    r = run("""
        from last_resort import install
        install("Hub")
        class Work(QThread):
            def run(self):
                broken()
        w = Work(); w.start()""", "it_IT.UTF-8")
    assert r.returncode == 0 and "STILL HERE" in r.stdout, r.stderr
    assert "SAID Hub | Qualcosa è andato storto:" in r.stdout


def test_the_window_can_say_it_its_own_way_even_a_broken_one():
    r = run("""
        from last_resort import install
        def tell(what):
            print("TOAST", what, flush=True)
            broken()
        install("Control Center", tell)
        QTimer.singleShot(0, broken)""")
    assert r.returncode == 0 and "TOAST OSError: no such folder" in r.stdout and "STILL HERE" in r.stdout


def test_a_start_that_fails_does_not_promise_a_window():
    r = run("""
        from last_resort import install
        install("HUD")
        broken()""")
    assert r.returncode == 1 and "SAID" not in r.stdout and "OSError" in r.stderr


@pytest.mark.parametrize("window", WINDOWS, ids=lambda p: p.name)
def test_every_window_has_it(window):
    text = window.read_text(encoding="utf-8")
    start = text.index("QApplication(sys.argv)")
    assert re.search(r"from last_resort import install\n\s+install\(\"SkillFish", text[start:start + 1500])
    assert re.search(r"^import .*\btraceback\b", text, re.M)      # the way out on an older base


def test_the_windows_are_all_found():
    assert len(WINDOWS) == 10


def test_on_an_older_base_the_window_stays_open_too():
    r = run("""
        import traceback
        sys.excepthook = traceback.print_exception
        QTimer.singleShot(0, broken)""")
    assert r.returncode == 0 and "STILL HERE" in r.stdout and "OSError" in r.stderr
