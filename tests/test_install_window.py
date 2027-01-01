"""The window of the USB stick: keep what is on the computer, or start from scratch."""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import re
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton      # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "system/usr/share/skillfish"))
APP = QApplication.instance() or QApplication([])
OURS = {"device": "/dev/nvme0n1p2", "subvolume": "@", "name": "SkillFishOS 26.12.7", "debian": "sid", "users": ["ann", "bob"]}
WHAT = {"from": "SkillFishOS 26.12.7", "debian": "sid", "users": ["ann", "bob"], "etc": ["fstab"], "left": ["/etc/bash.bashrc"],
        "sources": [], "packages": ["cowsay", "htop"]}


@pytest.fixture
def make(monkeypatch, tmp_path):
    """make(live, {first words: (code, output)}) -> the window, with skillfish-move made up."""
    monkeypatch.setenv("LC_ALL", "en_US.UTF-8")
    loader = importlib.machinery.SourceFileLoader("install_window", str(ROOT / "apps/first-boot/skillfish-install"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("install_window", loader))
    loader.exec_module(m)
    windows = []

    def build(live, answers):
        monkeypatch.setattr(m, "LIVE", live)
        monkeypatch.setattr(m, "network", lambda: True)
        body = "".join('*"%s"*) cat %s/%d; exit %d;;\n' % (words, tmp_path, n, code) for n, (words, (code, _t)) in enumerate(answers.items()))
        for n, (_code, text) in enumerate(answers.values()):
            (tmp_path / str(n)).write_text(text, encoding="utf-8")
        tool = tmp_path / "move"
        tool.write_text('#!/bin/sh\necho "$@" >> %s/asked\ncase "$*" in *--unlock*) cat > %s/phrase;; esac\ncase "$*" in\n%sesac\nexit 9\n' % (tmp_path, tmp_path, body))
        tool.chmod(0o755)
        opened = []
        w = m.Window("live", start_installer=lambda: opened.append(1))
        monkeypatch.setattr(w, "command", lambda arguments: (str(tool), arguments))
        w.opened, w.asked = opened, tmp_path / "asked"
        windows.append(w)
        return w
    yield build
    for w in windows:
        w.busy = False
        w.close()
        w.deleteLater()


def until(true, seconds=10):
    end = time.time() + seconds
    while not true():
        assert time.time() < end, "it did not happen"
        APP.processEvents()
        time.sleep(0.01)


def words(w):
    page = w.pages.currentWidget() or w
    return "\n".join([w.title.text(), w.sub.text(), *(x.text() for x in page.findChildren(QLabel)),
                      *(x.toPlainText() for x in page.findChildren(QPlainTextEdit))])


def press(w, text):
    next(b for b in w.pages.currentWidget().findChildren(QPushButton) if b.text() == text).click()


@pytest.mark.parametrize("answer", [(0, "[]"), (1, "broken"), (0, "nonsense [")])
def test_without_a_system_to_keep_the_installer_opens_by_itself(make, answer):
    w = make(True, {"--systems": answer})
    w.look()
    until(lambda: w.opened)
    assert not w.isVisible()


def test_on_an_installed_system_nobody_is_sent_to_the_installer(make):
    w = make(False, {"--systems": (1, "not allowed")})
    w.look()
    until(w.isVisible)
    assert not w.opened and "not allowed" in words(w) and "Install from scratch" not in words(w)


def test_the_whole_way(make):
    w = make(True, {"--systems": (0, "warning\n" + json.dumps([OURS])), "--check": (0, json.dumps(WHAT)),
                    "--from": (0, "[  2%] looking\n[ 40%] taking users along\nNot there in the new system: cowsay\n[100%] Done. Restart\n")})
    w.look()
    until(lambda: "SkillFishOS 26.12.7" in words(w))
    assert "ann, bob" in words(w) and "Install from scratch" in words(w) and not w.opened
    press(w, "Update and keep everything")
    until(lambda: "Ready to update" in words(w))
    assert "/etc/bash.bashrc" in words(w) and "Added programs to install again: 2" in words(w)
    press(w, "Update now")
    assert w.busy
    until(lambda: w.title.text() == "Done")
    assert "cowsay" in words(w) and w.bar is not None and not w.busy
    asked = w.asked.read_text().splitlines()
    assert asked == ["--look --systems --json", "--look --check --json --disk /dev/nvme0n1p2", "--from live --disk /dev/nvme0n1p2 --yes"]


def test_an_error_is_shown_and_the_way_back_is_open(make):
    w = make(True, {"--systems": (0, json.dumps([OURS])), "--from": (1, "[  2%] looking\nsomething went wrong\nskillfish-move: the disk is full\nTraceback\n")})
    w.system = OURS
    w.go()
    until(lambda: "It did not work" in words(w))
    assert "the disk is full" in words(w) and "looking" not in words(w)
    press(w, "Back")
    until(lambda: "What do you want to do?" in words(w))


def test_a_refused_system_says_why(make):
    w = make(True, {"--check": (1, "skillfish-move: 10 GB free on the disk are needed, there are 2")})
    w.review(OURS)
    until(lambda: "10 GB free" in words(w))
    assert not any(b.text() == "Update now" for b in w.pages.currentWidget().findChildren(QPushButton))


def test_an_encrypted_disk_is_opened_with_its_passphrase(make, tmp_path):
    w = make(True, {"--systems": (0, json.dumps([{"device": "/dev/sda3", "locked": True}])), "--unlock": (2, "No key available")})
    w.look()
    until(lambda: "/dev/sda3" in words(w))
    field = w.pages.currentWidget().findChild(QLineEdit)
    assert field.echoMode() == QLineEdit.EchoMode.Password
    field.setText("pässe wört")
    press(w, "Open")
    until(lambda: "It did not open" in words(w))
    assert (tmp_path / "phrase").read_text(encoding="utf-8") == "pässe wört\n" and field.isEnabled()
    assert "pässe" not in w.asked.read_text()            # never on the command line


def test_it_does_not_close_half_way(make, monkeypatch):
    w = make(True, {})
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: told.append(a[2]))
    w.show()
    w.busy = True
    closed = w.close()
    assert not closed and told and w.isVisible()


def test_polkit_tells_looking_from_working():
    policy = (ROOT / "apps/first-boot/os.skillfish.move.policy").read_text(encoding="utf-8")
    look, work = re.findall(r"<action id=.*?</action>", policy, re.S)
    assert 'argv1">--look<' in look and "argv1" not in work and "auth_admin_keep" not in work
    assert all(x.count("xml:lang") == 16 and ">/usr/local/bin/skillfish-move<" in x for x in (look, work))
    window = (ROOT / "apps/first-boot/skillfish-install").read_text(encoding="utf-8")
    assert window.count('"--look"') == 3 and "os.skillfish.move." in (ROOT / "system/usr/local/bin/skillfish-live-polkit").read_text(encoding="utf-8")


def test_the_icon_reaches_the_installer_even_if_the_window_fails():
    hook = (ROOT / "iso/config/hooks/normal/0130-calamares-install.hook.chroot").read_text(encoding="utf-8")
    assert 'Exec=sh -c "skillfish-install || pkexec calamares"' in hook
