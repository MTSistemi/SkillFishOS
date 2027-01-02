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


def test_without_a_system_to_keep_the_installer_opens_by_itself(make):
    w = make(True, {"--systems": (0, "[]")})
    w.look()
    until(lambda: w.opened)
    assert not w.isVisible()


@pytest.mark.parametrize("answer", [(1, "broken"), (0, "nonsense [")])
def test_a_search_that_failed_is_told(make, answer):
    """The installer alone would say: there is nothing to keep here."""
    w = make(True, {"--systems": answer})
    w.look()
    until(w.isVisible)
    assert not w.opened and "could not be looked for" in words(w) and answer[1] in words(w)
    press(w, "Open the installer")
    assert w.opened


@pytest.mark.parametrize("live, inside, told", [(False, ["/home"], True), (False, [], False), (True, ["/home"], False)])
def test_files_saved_after_the_move_would_stay_behind(make, live, inside, told):
    w = make(live, {"--check": (0, json.dumps({**WHAT, "inside": inside})), "--from": (0, "[100%] Done. Restart\n")})
    w.review(OURS)
    until(lambda: "Ready to update" in words(w))
    assert ("Close the other programs" in words(w)) is told
    press(w, "Update now")
    until(lambda: w.title.text() == "Done")
    assert any(b.text() == "Later" for b in w.pages.currentWidget().findChildren(QPushButton)) is not told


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
    assert asked == ["--look --systems --json", "--look --check --json --disk /dev/nvme0n1p2 --subvolume @",
                     "--from live --disk /dev/nvme0n1p2 --subvolume @ --yes"]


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


CONTENT = b"an ISO image" * 1000


@pytest.fixture
def getting(make, monkeypatch, tmp_path):
    """getting(curl body) -> the window on a release to download; curl is a script, "$out" its file and "$url" the address."""
    import hashlib
    folder = tmp_path / "Downloads"
    release = {"version": "27.01", "debian": "13", "name": "SkillFishOS-27.01-bc250.iso", "urls": ["https://one/a", "https://two/a"],
               "sha256": hashlib.sha256(CONTENT).hexdigest(), "size": len(CONTENT)}

    def build(body, room=0, offered=True):
        w = make(False, {"--systems": (0, json.dumps([OURS])), "--check": (0, json.dumps(WHAT))})
        names = w.offer.__func__.__globals__
        monkeypatch.setattr(names["next_release"], "offered", lambda: dict(release) if offered else None)
        monkeypatch.setattr(names["next_release"], "ROOM", room)
        monkeypatch.setattr(names["QStandardPaths"], "writableLocation", lambda _where: str(folder))
        (tmp_path / "content").write_bytes(CONTENT)
        bin_ = tmp_path / "bin"
        bin_.mkdir(exist_ok=True)
        (bin_ / "curl").write_text('#!/bin/sh\nfor url; do :; done\nwhile [ $# -gt 1 ]; do [ "$1" = -o ] && out=$2; shift; done\n'
                                   'echo "$url" >> %s/urls\nall=%s/content\n%s\n' % (tmp_path, tmp_path, body))
        (bin_ / "curl").chmod(0o755)
        monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
        w.iso_file, w.urls = folder / release["name"], tmp_path / "urls"
        w.show()
        w.offer()
        return w
    return build


def test_the_next_release_is_downloaded_checked_and_looked_at(getting):
    w = getting('cat "$all" > "$out"')
    assert "27.01 is ready" in words(w) and "Debian 13" in words(w)
    press(w, "Download and go on")
    until(lambda: w.asked.exists() and "--systems" in w.asked.read_text())
    assert w.iso_file.read_bytes() == CONTENT and not os.path.exists(f"{w.iso_file}.part")
    assert w.source == str(w.iso_file)


def test_a_download_stopped_half_way_goes_on_from_the_next_mirror(getting):
    w = getting('case "$url" in *one*) head -c 5000 "$all" > "$out"; exit 18;; esac\ntail -c +5001 "$all" >> "$out"')
    press(w, "Download and go on")
    until(w.iso_file.exists)
    assert w.iso_file.read_bytes() == CONTENT and w.urls.read_text().split() == ["https://one/a", "https://two/a"]


def test_without_a_network_it_says_so_and_keeps_what_it_has(getting):
    w = getting('[ -e "$out" ] || head -c 5000 "$all" > "$out"; exit 7')
    press(w, "Download and go on")
    until(lambda: "The download stopped" in words(w))
    assert "Code: 7" in words(w) and os.path.getsize(f"{w.iso_file}.part") == 5000
    press(w, "Try again")
    until(lambda: w.urls.read_text().count("https") == 4)


def test_a_damaged_file_is_never_used(getting):
    w = getting('tr a b < "$all" > "$out"')
    press(w, "Download and go on")
    until(lambda: "damaged" in words(w))
    assert not w.iso_file.exists() and not os.path.exists(f"{w.iso_file}.part") and not w.asked.exists()


def test_without_room_the_download_does_not_start(getting):
    w = getting("exit 9", room=10 ** 18)
    press(w, "Download and go on")
    assert "Not enough space" in words(w) and not w.urls.exists()


def test_with_nothing_to_download_it_points_to_the_hub(getting):
    w = getting("exit 9", offered=False)
    assert "no new release" in words(w) and "the Hub" in words(w)


def test_closing_stops_the_download(getting, tmp_path):
    w = getting('echo $$ > %s/pid\nexec sleep 60' % "$(dirname \"$all\")")
    press(w, "Download and go on")
    until(lambda: (tmp_path / "pid").exists() and (tmp_path / "pid").read_text().strip())
    w.close()
    assert w.getting is None and not os.path.exists("/proc/" + (tmp_path / "pid").read_text().strip())
