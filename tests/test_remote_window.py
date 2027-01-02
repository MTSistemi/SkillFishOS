"""The native window of the Remote Manager."""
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
from PyQt6.QtGui import QImageReader                            # noqa: E402
from PyQt6.QtWidgets import QApplication                        # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "system/usr/share/skillfish"))
APP = QApplication.instance() or QApplication([])


@pytest.fixture
def window(monkeypatch):
    monkeypatch.setenv("LC_ALL", "it_IT.UTF-8")
    loader = importlib.machinery.SourceFileLoader("remote_window", str(ROOT / "apps/dashboard/skillfish-remote-manager"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("remote_window", loader))
    loader.exec_module(m)
    return m


def test_it_has_every_module_of_the_server(window):
    """Three pages of the server were missing here, and nobody could switch them off."""
    server = (ROOT / "apps/dashboard/skillfish-dashboardd").read_text(encoding="utf-8")
    meta = ast.literal_eval("{" + server.split("\nMODULE_META = {", 1)[1].split("\n}", 1)[0] + "}")
    here = {mid: (icon, name) for mid, icon, name, _ready in window.MODULES}
    assert here == {mid: (m["icon"], m["name"]) for mid, m in meta.items()}


@pytest.mark.parametrize("state, said", [("enabled", "sì"), ("disabled", "no"), ("masked", "masked"), ("", "?")])
def test_the_state_at_boot_is_in_words(window, monkeypatch, state, said):
    status = {"active": "active", "enabled": state, "host": "Fish", "ip": "192.168.1.50", "port": 8443,
              "user": "mario", "modules": {"giochi": True}}
    monkeypatch.setattr(window, "ctl", lambda args, privileged=False: (True, json.dumps(status)))
    w = window.Manager()
    assert w.state_lbl.text().endswith(": " + said)
    assert w.checks["giochi"].isChecked() and not w.checks["profili"].isChecked()
    w.deleteLater()


@pytest.fixture()
def ctl():
    loader = importlib.machinery.SourceFileLoader("remote_ctl", str(ROOT / "apps/dashboard/skillfish-remote-ctl"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("remote_ctl", loader))
    loader.exec_module(m)
    return m


def test_the_configuration_is_whole_and_everybody_can_read_it(ctl, tmp_path, monkeypatch):
    conf = tmp_path / "dashboard.json"
    conf.write_text("{}")
    conf.chmod(0o600)               # as an old release left it: the window drew every box empty
    monkeypatch.setattr(ctl, "CONF", str(conf))
    monkeypatch.setattr(ctl.os, "makedirs", lambda *a, **k: None)
    before = os.umask(0o077)
    try:
        ctl.save({"port": 9000})
    finally:
        os.umask(before)
    assert json.loads(conf.read_text()) == {"port": 9000} and conf.stat().st_mode & 0o777 == 0o644
    assert sorted(os.listdir(tmp_path)) == ["dashboard.json", "dashboard.json.bak"]
    # damaged by hand: one box ticked must not lose the port, the networks and the others
    conf.write_text("{ not json")
    assert ctl.load() == {"port": 9000}
    conf.write_text(json.dumps({"port": 9000}))
    # what cannot be written leaves the old one as it was
    with pytest.raises(TypeError):
        ctl.save({"port": object()})
    assert json.loads(conf.read_text()) == {"port": 9000}


def test_the_account_it_names_exists(ctl, monkeypatch):
    """The file we ship says "skillfish": on most machines nobody is called that."""
    pwd = pytest.importorskip("pwd")
    monkeypatch.delenv("PKEXEC_UID", raising=False)
    me = pwd.getpwuid(os.getuid()).pw_name
    assert ctl.login_name({"user": "nobody-is-called-this"}) == me
    assert ctl.login_name({}) == me
    assert ctl.login_name({"user": "root"}) == "root"
    monkeypatch.setenv("PKEXEC_UID", "0")
    assert ctl.login_name({"user": "nobody-is-called-this"}) == "root"


def test_the_modules_wear_the_drawings_of_the_web_pages(window, monkeypatch):
    """Emoji look different on every system and follow no theme."""
    icons = str(ROOT / "apps/dashboard/web/icons.js")
    pictures = window.drawings(icons)
    assert not [icon for _mid, icon, _name, _ready in window.MODULES if icon.replace("\ufe0f", "") not in pictures]
    monkeypatch.setattr(window, "DRAWINGS", icons)
    monkeypatch.setattr(window, "ctl", lambda args, privileged=False: (False, ""))
    w = window.Manager()
    for mid, _icon, name, _ready in window.MODULES:
        assert w.checks[mid].text() == name.replace("&", "&&")
        if b"svg" in QImageReader.supportedImageFormats():     # a part of Qt that Plasma brings along
            assert not w.checks[mid].icon().isNull()
    w.deleteLater()


def test_it_opens_without_the_drawings_and_on_a_small_screen(window, monkeypatch, tmp_path):
    monkeypatch.setattr(window, "DRAWINGS", str(tmp_path / "missing.js"))
    monkeypatch.setattr(window, "ctl", lambda args, privileged=False: (False, ""))
    w = window.Manager()
    assert w.checks["ventola"].icon().isNull()
    assert w.minimumSizeHint().height() < 400           # the rest scrolls
    w.deleteLater()
