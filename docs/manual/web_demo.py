#!/usr/bin/env python3
"""The Remote Manager of this source tree, for the pictures of the manual.

    sudo LANG=it_IT.UTF-8 web_demo.py [PORT]     then node web_shots.mjs, from any computer

LANG is the language of the descriptions in the Hub: one server for each language.

It answers on 127.0.0.1 only, without a password and without a certificate, and it
only reads: every change is refused. The address, the name of the machine and the
name of the user are invented.
"""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.dont_write_bytecode = True
sys.path.insert(0, ROOT + "/system/usr/share/skillfish")

loader = importlib.machinery.SourceFileLoader("dashboardd", ROOT + "/apps/dashboard/skillfish-dashboardd")
dash = importlib.util.module_from_spec(importlib.util.spec_from_loader("dashboardd", loader))
loader.exec_module(dash)

state = tempfile.mkdtemp(prefix="skf-web-")
for name in ("CONF", "SECRET_F", "REVOKED_F"):
    setattr(dash, name, os.path.join(state, os.path.basename(getattr(dash, name))))
dash.JOB_DIR = state + "/jobs"
dash.HUB_CATALOG = ROOT + "/apps/dashboard/skillfish-hub-catalog"
dash.WEB = ROOT + "/apps/dashboard/web"
dash.GUIDE = HERE
dash.I18N_DIR = ROOT + "/system/usr/share/skillfish/i18n"
dash.LOOKS = ROOT + "/theme/look-and-feel"
dash.THEME_CMD = ROOT + "/system/usr/local/bin/skillfish-theme"
dash.CONFIG = {"user": "", "modules": dict(dash.MODULI_PREDEFINITI)}

real_sysinfo = dash.sysinfo


def sysinfo():
    s = real_sysinfo()
    s.update(host="skillfish", ip="192.168.1.50", gateway="192.168.1.1", kernel="7.4.1-skillfishos",
             freezes=0, freeze_last="")
    for net in s.get("reti") or []:
        net["indirizzi"] = ["192.168.1.50/24"] if net["indirizzi"] else []
    return s


dash.sysinfo = sysinfo
real_themes = dash.desktop_themes
dash.desktop_themes = lambda: dict(real_themes(), used="steampunk")
dash.zt_status = lambda: {"ok": True, "installed": True, "address": "a1b2c3d4e5", "online": True, "networks": []}


class Demo(dash.Handler):
    def _user(self):
        return None if self._cookie("demo") == "login" else "mario"

    def do_GET(self):
        if self.path.startswith(("/terminal", "/kvm")):       # these would start a program
            return self._json(403, {"error": "demo"})
        return super().do_GET()

    def do_POST(self):
        self._json(403, {"error": "demo"})


dash.cat_build_async()
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8499
print("http://127.0.0.1:%d" % port, flush=True)
server = ThreadingHTTPServer(("127.0.0.1", port), Demo)
server.daemon_threads = True
server.serve_forever()
