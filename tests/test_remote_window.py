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


def test_the_account_it_names_exists(tmp_path, monkeypatch):
    """The file we ship says "skillfish": on most machines nobody is called that."""
    pwd = pytest.importorskip("pwd")
    loader = importlib.machinery.SourceFileLoader("remote_ctl", str(ROOT / "apps/dashboard/skillfish-remote-ctl"))
    ctl = importlib.util.module_from_spec(importlib.util.spec_from_loader("remote_ctl", loader))
    loader.exec_module(ctl)
    monkeypatch.delenv("PKEXEC_UID", raising=False)
    me = pwd.getpwuid(os.getuid()).pw_name
    assert ctl.login_name({"user": "nobody-is-called-this"}) == me
    assert ctl.login_name({}) == me
    assert ctl.login_name({"user": "root"}) == "root"
    monkeypatch.setenv("PKEXEC_UID", "0")
    assert ctl.login_name({"user": "nobody-is-called-this"}) == "root"
