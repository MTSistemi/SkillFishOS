"""Tests for the web panel: sessions, answers, files written for a user, long jobs."""
import http.client
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import pwd
import re
import sys
import threading
import time
import types
from http.server import ThreadingHTTPServer

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DAEMON = ROOT / "apps" / "dashboard" / "skillfish-dashboardd"
WEB = ROOT / "apps" / "dashboard" / "web"
ME = pwd.getpwuid(os.getuid()).pw_name


@pytest.fixture()
def dash(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "system" / "usr" / "share" / "skillfish"))
    loader = importlib.machinery.SourceFileLoader("dashboardd", str(DAEMON))
    spec = importlib.util.spec_from_loader("dashboardd", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    for name in ("CONF", "SECRET_F", "REVOKED_F"):
        monkeypatch.setattr(m, name, str(tmp_path / os.path.basename(getattr(m, name))))
    monkeypatch.setattr(m, "JOB_DIR", str(tmp_path / "jobs"))
    monkeypatch.setattr(m, "I18N_DIR", str(ROOT / "system" / "usr" / "share" / "skillfish" / "i18n"))
    monkeypatch.setattr(m, "WEB", str(WEB))
    monkeypatch.delitem(sys.modules, "palette", raising=False)
    m.REVOKED.clear()
    return m


# ---- configuration and secret ----

def test_a_broken_configuration_does_not_open_the_terminal(dash):
    pathlib.Path(dash.CONF).write_text("{ half a fi", encoding="utf-8")
    on = [k for k, v in dash.load_conf()["modules"].items() if v]
    assert sorted(on) == ["status", "telemetry"]


def test_the_backup_is_used_when_the_configuration_is_broken(dash):
    pathlib.Path(dash.CONF).write_text("", encoding="utf-8")
    pathlib.Path(dash.CONF + ".bak").write_text(json.dumps({"port": 9999, "modules": {"kvm": False}}), encoding="utf-8")
    c = dash.load_conf()
    assert c["port"] == 9999 and c["modules"]["kvm"] is False


def test_never_configured_means_the_defaults(dash):
    assert dash.load_conf()["modules"]["terminal"] is True


def test_a_short_secret_is_made_again(dash):
    pathlib.Path(dash.SECRET_F).write_bytes(b"")
    s = dash.get_secret()
    assert len(s) == 32 and dash.get_secret() == s
    assert os.stat(dash.SECRET_F).st_mode & 0o777 == 0o600


# ---- Proton ----

def test_proton_is_not_chosen_under_an_open_launcher(dash, monkeypatch, tmp_path):
    monkeypatch.setattr(dash, "user_home", lambda: str(tmp_path))
    monkeypatch.setattr(dash, "desktop_user", lambda: ME)
    monkeypatch.setattr(dash, "_cc_utente", lambda: (os.getuid(), os.getgid(), str(tmp_path)))
    monkeypatch.setattr(dash, "e_bc250", lambda: False)
    for folder in ("GE-Proton11-6", ".ge-proton-x1"):
        pathlib.Path(dash._cc_proton_dir("steam"), folder).mkdir(parents=True)
    conf = tmp_path / ".var/app/com.valvesoftware.Steam/data/Steam/config/config.vdf"
    conf.parent.mkdir(parents=True)
    conf.write_text('"Steam"\n{\n}\n')
    monkeypatch.setattr(dash.steamconf, "launcher_open", lambda which: True)
    assert "Steam" in dash.cc_proton_default("steam", "GE-Proton11-6")["err"]
    assert conf.read_text() == '"Steam"\n{\n}\n'
    monkeypatch.setattr(dash.steamconf, "launcher_open", lambda which: False)
    done = dash.cc_proton_default("steam", "GE-Proton11-6")
    state = dash.cc_proton()
    assert done["ok"] and state["default_steam"] == "GE-Proton11-6" and state["steam"] == ["GE-Proton11-6"]


# ---- sessions ----

def test_a_session_is_good_until_it_is_closed(dash):
    a, b = dash.make_token("mario"), dash.make_token("mario")
    assert a != b and dash.check_token(a) == dash.check_token(b) == "mario"
    dash.revoke_token(a)
    assert dash.check_token(a) is None and dash.check_token(b) == "mario"
    assert dash._revoked_load() == dash.REVOKED          # and it survives a restart


@pytest.mark.parametrize("tok", ["", "x", "é", "bWFyaW98MXwyfDM=", "a" * 5000])
def test_nonsense_is_not_a_session(dash, tok):
    assert dash.check_token(tok) is None
    dash.revoke_token(tok)


def test_a_changed_or_expired_session_is_refused(dash, monkeypatch):
    import base64
    raw = base64.urlsafe_b64decode(dash.make_token("mario")).decode()
    assert dash.check_token(base64.urlsafe_b64encode(raw.replace("mario", "root").encode()).decode()) is None
    t = dash.make_token("mario")
    later = time.time() + dash.SESSION_TTL + 5
    monkeypatch.setattr(dash.time, "time", lambda: later)
    assert dash.check_token(t) is None


def test_only_so_many_attempts_then_the_window_opens_again(dash):
    dash._login_fails.clear()
    n = sum(dash.login_allowed("1.2.3.4", now=1000) for _ in range(20))
    assert n == dash.LOGIN_MAX
    assert dash.login_allowed("5.6.7.8", now=1000)                       # somebody else
    assert dash.login_allowed("1.2.3.4", now=1000 + dash.LOGIN_WINDOW)


def test_a_service_account_does_not_get_in(dash):
    assert dash.may_administer("root") and not dash.may_administer("nobody")
    assert not dash.may_administer("does-not-exist") and not dash.may_administer("a\0b")


# ---- answers ----

def test_an_error_always_has_the_same_name_and_the_language_of_the_page(dash, monkeypatch):
    monkeypatch.setattr(dash, "i18n_voci", lambda la: {"Unknown app.": "App sconosciuta.", "%s is not installed.": "%s non è installato."} if la == "it" else {})
    assert dash.localized({"ok": False, "err": "Unknown app."}, "it") == {"ok": False, "err": "App sconosciuta.", "error": "App sconosciuta."}
    assert dash.localized({"ok": False, "errore": "Unknown app."}, "fr")["error"] == "Unknown app."
    assert dash.localized(dash._no("%s is not installed.", "ttyd"), "it")["error"] == "ttyd non è installato."
    assert dash.localized(dash._no("%s is not installed.", "ttyd"), "de")["error"] == "ttyd is not installed."


def test_the_helper_speaks_both_languages(dash):
    r = {"ok": False, "err": "no 3", "err_it": "niente 3", "msg_campo": "err", "msg_en": "no %d", "msg_valori": [3]}
    assert dash.localized(r, "it")["error"] == "niente 3" and dash.localized(r, "en")["error"] == "no 3"


def test_a_good_answer_is_left_as_it_is(dash):
    for good in ({"ok": True, "err": ""}, {"ok": True, "err": "warning"}, {"lines": []}, [1]):
        assert dash.localized(good, "it") == good


def test_a_broken_translation_does_not_break_the_answer(dash, monkeypatch):
    monkeypatch.setattr(dash, "i18n_voci", lambda la: {"%s is not installed.": "%s %s non c'è"})
    assert dash.localized(dash._no("%s is not installed.", "ttyd"), "it")["error"] == "ttyd is not installed."


def test_every_error_text_is_english(dash):
    src = DAEMON.read_text(encoding="utf-8")
    texts = re.findall(r'"(?:error|errore|err)": "([^"]+)"', src)
    assert len(texts) > 40
    italian = re.compile(r"\b(non|manca|sconosciut\w|azione|nessun\w?|valido|del|gia'|della|spento)\b")
    assert [t for t in texts if italian.search(t)] == []


# ---- presets and profiles ----

def test_a_preset_says_what_was_refused(dash, monkeypatch):
    seen = []

    def helper(reqs, timeout=40):
        seen.extend(reqs)
        return {"ok": reqs[0]["cmd"] != "apply-cpu", "err": "too fast"} if reqs[0]["cmd"] == "apply-cpu" else {"ok": True}
    monkeypatch.setattr(dash, "tuner_cmd", helper)
    monkeypatch.setattr(dash, "list_presets", lambda: [{"name": "Turbo", "cpu": {"frequency": 3900, "scale": -24}, "gpu": {"max_mhz": 2200, "max_mv": 900}, "fan": {"mode": "auto"}}])
    monkeypatch.setattr(dash, "_cc_conf_governor", lambda: {"curva": [[350, 570], [2100, 1075]], "freq_max": 1500})
    r = dash.apply_preset("turbo")
    assert r["ok"] is False and r["error"] == "CPU: too fast"
    gov = next(x for x in seen if x["cmd"] == "gov-set")["conf"]
    # inside the curve of this board, whose points do not move
    assert gov["freq_max"] == 2100 and gov["curva"] == [[350, 570], [2100, 1075]]
    assert not [x for x in seen if "fan" in x["cmd"] or "ventola" in x["cmd"]]


def test_a_profile_keeps_the_undervolt_it_was_saved_with(dash, monkeypatch):
    seen = []
    monkeypatch.setattr(dash, "tuner_cmd", lambda reqs, timeout=40: seen.extend(reqs) or {"ok": True})
    monkeypatch.setattr(dash, "ventola_scrivi", lambda c: seen.append(c) or {"ok": True})
    monkeypatch.setattr(dash, "ventola_conf", lambda: {"pwm": "a:pwm2", "sorgente": ["a:t"], "curva": [[0, 30], [90, 100]]})
    monkeypatch.setattr(dash, "e_bc250", lambda: True)
    monkeypatch.setattr(dash, "_cpu_on_disk", lambda: (3500, 0, 95))
    monkeypatch.setattr(dash, "cc_profili", lambda: {"profili": {"mine": {
        "cpu": 3800, "scale": -16, "temp": 90, "ventola": "personalizzata", "curva": [[30, 20], [80, 100]], "scx": False}}})
    monkeypatch.setattr(dash, "_unit_says", lambda what, unit: "disabled")
    r = dash.cc_profilo_applica("mine")
    assert r["ok"] and r["until_restart"]
    assert seen[0] == {"cmd": "apply-cpu", "mhz": 3800, "scale": -16, "temp": 90}
    assert seen[1]["curva"] == [[30, 20], [80, 100]]


def test_a_profile_nobody_follows_is_not_the_active_one(dash, monkeypatch):
    p = {"tetto": 2100, "cpu": 3800, "ventola": "x", "scx": False}
    now = dict(p, scale=0, temp=95, curva=[])
    assert dash._profile_in_use(p, dict(now, gov=True, oc=True), True)
    assert not dash._profile_in_use(p, dict(now, gov=False, oc=True), True)
    assert not dash._profile_in_use(p, dict(now, gov=True, oc=False), True)
    monkeypatch.setattr(dash, "_unit_says", lambda what, unit: "disabled")
    assert dash._until_restart(p) and dash._until_restart({"tetto": 2100})
    assert not dash._until_restart({"cpu": 3500})
    monkeypatch.setattr(dash, "_unit_says", lambda what, unit: "enabled")
    assert not dash._until_restart(p)


# ---- files written for the user ----

def test_the_file_of_a_user_is_replaced_whole(dash, tmp_path):
    f = tmp_path / "conf" / "a.json"
    dash.user_write(ME, str(f), "one")
    os.chmod(f, 0o600)
    dash.user_write(ME, str(f), "two", backup=".bak")
    assert f.read_text() == "two" and (tmp_path / "conf" / "a.json.bak").read_text() == "one"
    assert f.stat().st_mode & 0o777 == 0o600
    assert sorted(p.name for p in f.parent.iterdir()) == ["a.json", "a.json.bak"]
    assert dash.user_read(ME, str(f)) == "two"


def test_a_file_that_cannot_be_written_says_so(dash):
    with pytest.raises(OSError):
        dash.user_write(ME, "/proc/skillfish/x", "no")
    with pytest.raises(OSError):
        dash.user_write("does-not-exist", "/tmp/x", "no")


# ---- long jobs ----

def _job(dash, cmds, **more):
    d = pathlib.Path(dash.JOB_DIR)
    d.mkdir(exist_ok=True)
    (d / "hub.json").write_text(json.dumps({"title": "t", "cmds": cmds, "stop": True, "done": False, "rc": None, "t": time.time(), **more}))


def test_a_job_ends_with_the_first_error(dash, capfd):
    _job(dash, [["true"], ["false"], ["echo", "never"]])
    assert dash.job_main("hub") == 1
    assert "never" not in capfd.readouterr().out.replace("$ echo never", "")
    j = dash.job_state("hub")
    assert j["done"] and j["rc"] == 1


def test_a_job_cut_by_a_power_cut_is_not_running_for_ever(dash, monkeypatch):
    monkeypatch.setattr(dash, "unit_active", lambda u: False)
    _job(dash, [["true"]], t=time.time() - 60)
    j = dash.job_state("hub")
    assert not j["running"] and j["done"] and j["rc"] == -1
    _job(dash, [["true"]])                       # just started: systemd may not know it yet
    assert dash.job_state("hub")["running"]


def test_no_second_job_over_the_first(dash, monkeypatch):
    monkeypatch.setattr(dash, "unit_active", lambda u: True)
    _job(dash, [["true"]])
    assert dash.job_start("hub", "x", [["true"]])["error"] == "Another operation is already running."


@pytest.mark.parametrize("name", ["vlc-", "-y", "a b", "a;b", "../x", "", "Vlc"])
def test_a_name_apt_would_read_differently_is_refused(dash, monkeypatch, name):
    monkeypatch.setattr(dash, "job_start", lambda *a, **k: pytest.fail("started"))
    assert not dash.hub_op("install", "apt", name)["ok"]


def test_a_real_package_name_is_accepted(dash, monkeypatch):
    monkeypatch.setattr(dash, "job_start", lambda name, title, cmds, **k: {"ok": True, "cmds": cmds})
    for name in ("vlc", "g++", "libstdc++6", "0ad", "python3.13"):
        assert dash.hub_op("install", "apt", name)["cmds"][-1][-1] == name


# ---- the server ----

@pytest.fixture()
def server(dash, monkeypatch):
    monkeypatch.setattr(dash, "CONFIG", {"user": "", "modules": {"tuner": True}})
    s = ThreadingHTTPServer(("127.0.0.1", 0), dash.Handler)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1]
    s.shutdown()
    s.server_close()


def ask(port, method, path, body=None, **headers):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(method, path, body, headers)
    r = c.getresponse()
    return r.status, r.read(), r


def test_without_a_session_nothing_answers(server):
    for path in ("/api/tuner", "/api/status", "/api/config", "/terminal/", "/kvm/vnc.html"):
        assert ask(server, "GET", path)[0] in (401, 403), path
    assert ask(server, "POST", "/api/power", '{"action":"reboot"}')[0] == 401


def test_the_theme_is_public_and_only_colours(server):
    code, body, r = ask(server, "GET", "/api/theme.js")
    assert code == 200 and b"SF_THEMES" in body and b"/home/" not in body


def test_a_body_too_large_is_refused_before_reading_it(server):
    code, body, _r = ask(server, "POST", "/api/login", None, **{"Content-Length": str(10 ** 10)})
    assert code == 413 and json.loads(body)["ok"] is False


def test_an_error_in_a_route_is_an_answer(server, dash, monkeypatch):
    def boom(*a):
        raise KeyError("x")
    monkeypatch.setattr(dash, "list_presets", boom)
    code, body, _r = ask(server, "GET", "/api/tuner", Cookie="sfdash=" + dash.make_token(ME))
    assert code == 500 and "KeyError" in json.loads(body)["error"]


def test_bad_json_is_a_bad_request(server, dash):
    cookie = "sfdash=" + dash.make_token(ME)
    for body in ("{", "[]", "3"):
        assert ask(server, "POST", "/api/tuner/preset", body, Cookie=cookie)[0] == 400


def test_the_language_comes_from_the_page(server, dash, monkeypatch):
    monkeypatch.setattr(dash, "i18n_voci", lambda la: {"Unknown preset.": "Preset sconosciuto."} if la == "it" else {})
    cookie = "sfdash=" + dash.make_token(ME)

    def said(**h):
        return json.loads(ask(server, "POST", "/api/tuner/preset", '{"name":"?"}', **h)[1])["error"]
    assert said(Cookie=cookie + "; sflang=it") == "Preset sconosciuto."
    assert said(Cookie=cookie + "; sflang=en", **{"Accept-Language": "it-IT"}) == "Unknown preset."
    assert said(Cookie=cookie, **{"Accept-Language": "it-IT,en"}) == "Preset sconosciuto."


@pytest.mark.parametrize("lang, preset, speaks", [
    ("it", "Preset «Stock» applicato", "Italian"), ("de", "Vorgabe «Stock» angewendet", "German"),
    ("en", "Preset «Stock» applied", "English"), ("ja", "Preset «Stock» applied", "English")])
def test_the_heat_rule_and_the_diagnosis_speak_the_language_of_the_page(server, dash, monkeypatch, lang, preset, speaks):
    monkeypatch.setitem(dash.CONFIG, "modules", {"rules": True, "aiops": True})
    monkeypatch.setitem(dash._RULES, "last_action", "12:00:00 — 91°C ≥ 90°C")
    monkeypatch.setattr(dash, "_studio_up", lambda: True)
    monkeypatch.setattr(dash, "read_all", dict)
    asked = []
    monkeypatch.setattr(dash, "ai_chat", lambda model, messages: asked.append(messages) or {"ok": True, "message": "ok"})
    monkeypatch.setattr(dash, "I18N_DIR", str(ROOT / "system/usr/share/skillfish/i18n"))
    cookie = "sfdash=%s; sflang=%s" % (dash.make_token(ME), lang)
    code, body, _ = ask(server, "GET", "/api/rules", Cookie=cookie)
    assert code == 200 and json.loads(body)["last_action"] == "12:00:00 — 91°C ≥ 90°C → " + preset
    # not a BC-250, or a helper that says no: the page does not claim it was applied
    monkeypatch.setitem(dash._RULES, "refused", dash._all_done([("CPU", {"ok": False, "error": "no smu"})]))
    said = json.loads(ask(server, "GET", "/api/rules", Cookie=cookie)[1])["last_action"]
    assert preset not in said and "Stock" in said and said.endswith("CPU: no smu")
    code, body, _ = ask(server, "POST", "/api/aiops/diagnose", b"{}", Cookie=cookie)
    assert code == 200 and "Answer in %s," % speaks in asked[0][0]["content"]


def test_logging_out_closes_the_session(server, dash):
    cookie = "sfdash=" + dash.make_token(ME)
    assert ask(server, "GET", "/api/me", Cookie=cookie)[0] == 200
    ask(server, "POST", "/api/logout", Cookie=cookie)
    assert ask(server, "GET", "/api/me", Cookie=cookie)[0] == 401


def test_no_page_escapes_the_web_folder(server, dash):
    for p in ("/static/../skillfish-dashboardd", "/static/%2e%2e/skillfish-dashboardd", "/static//etc/passwd",
              "/guide/../dashboard/index.html", "/guide//etc/passwd"):
        assert ask(server, "GET", p, Cookie="sfdash=" + dash.make_token(ME))[0] in (403, 404), p


def test_the_heat_rule_reads_the_chips_itself(dash, tmp_path):
    for i, (chip, value) in enumerate((("nvme", "99000"), ("k10temp", "61500"), ("amdgpu", "72000"), ("k10temp", "bad"))):
        d = tmp_path / ("hwmon%d" % i)
        d.mkdir()
        (d / "name").write_text(chip + "\n")
        (d / "temp1_input").write_text(value)
    assert dash.hottest(str(tmp_path)) == 72.0
    assert dash.hottest(str(tmp_path / "none")) == 0


def test_the_heat_rule_remembers_a_refusal(dash, monkeypatch):
    class Enough(Exception):
        pass

    def one_round(s):
        raise Enough
    monkeypatch.setitem(dash.CONFIG, "modules", {"rules": True})
    monkeypatch.setattr(dash, "_RULES", {"hot": 5, "last_action": "", "refused": None, "armed": True})
    monkeypatch.setattr(dash, "rules_cfg", lambda: {"enabled": True, "temp_limit": 90, "samples": 1})
    monkeypatch.setattr(dash, "hottest", lambda: 95.0)
    monkeypatch.setattr(dash, "vf_governor_attivo", lambda: False)
    monkeypatch.setattr(dash.time, "sleep", one_round)
    for answer in ({"ok": False, "error": "no smu"}, {"ok": True}):
        monkeypatch.setattr(dash, "apply_preset", lambda name, gpu: answer)
        dash._RULES.update(armed=True, hot=5)
        with pytest.raises(Enough):
            dash.rules_loop()
        assert dash._RULES["last_action"] and not dash._RULES["armed"]
        assert dash._RULES["refused"] == (None if answer["ok"] else answer)


def test_the_pages_say_why_something_was_refused():
    for page in WEB.glob("*.html"):
        assert not re.search(r"\btoast\w*\.err", page.read_text(encoding="utf-8")), page.name


def test_the_lines_written_by_hand_survive_the_network_setting(dash, tmp_path, monkeypatch):
    conf = tmp_path / "unsloth"
    conf.write_text("UNSLOTH_BIND=0.0.0.0\nUNSLOTH_PORT=9000\n")
    monkeypatch.setattr(dash, "UNSLOTH_DEFAULT_F", str(conf))
    monkeypatch.setattr(dash, "unit_active", lambda unit: False)
    real = dash.subprocess.Popen
    monkeypatch.setattr(dash.subprocess, "Popen", lambda cmd, *a, **k: (
        pytest.fail("nothing to restart") if "restart" in cmd else real(cmd, *a, **k)))
    # the engine alone answers on Studio's port: that is not Studio running
    monkeypatch.setattr(dash, "_port_open", lambda port: True)
    dash.ai_conf_set({"lan": False, "parallel": 2})
    lines = [x for x in conf.read_text().splitlines() if not x.startswith("#")]
    assert lines == ["UNSLOTH_BIND=127.0.0.1", "UNSLOTH_PARALLEL=2", "UNSLOTH_PORT=9000"]


# ---- what a review of the panel found (December 2026) ----

def _in(dash):
    return {"Cookie": "sfdash=" + dash.make_token(ME)}


@pytest.fixture()
def admin(dash, monkeypatch):
    monkeypatch.setattr(dash, "may_administer", lambda user: True)
    return _in(dash)


@pytest.mark.parametrize("headers,code", [
    ({"Sec-Fetch-Site": "same-origin"}, 404), ({}, 404),
    ({"Sec-Fetch-Site": "same-site"}, 403), ({"Sec-Fetch-Site": "cross-site"}, 403),
    ({"Origin": "https://board:47990", "Host": "board:8443"}, 403),
    ({"Origin": "https://board:8443", "Host": "board:8443"}, 404)])
def test_only_the_pages_of_the_panel_give_orders(server, admin, headers, code):
    assert ask(server, "POST", "/api/none", "{}", **admin, **headers)[0] == code


def test_a_page_of_another_port_does_not_open_the_terminal(server, dash, admin, monkeypatch):
    monkeypatch.setitem(dash.CONFIG["modules"], "terminal", True)
    monkeypatch.setattr(dash, "terminal_start", lambda: pytest.fail("opened"))
    code, _, _ = ask(server, "GET", "/terminal/ws", Upgrade="websocket", **admin, **{"Sec-Fetch-Site": "same-site"})
    assert code == 403


@pytest.mark.parametrize("path", ["/api/logout", "/api/none", "/api/login"])
def test_what_follows_on_the_connection_is_a_request_of_its_own(server, dash, monkeypatch, path):
    monkeypatch.setattr(dash, "login_allowed", lambda ip: False)
    c = http.client.HTTPConnection("127.0.0.1", server, timeout=10)
    c.request("POST", path, '{"name": "x"}')
    c.getresponse().read()
    c.request("GET", "/api/theme.js")
    assert c.getresponse().status == 200


def test_a_guest_does_not_clear_the_failed_attempts(server, dash, monkeypatch):
    monkeypatch.setattr(dash, "pam_check", lambda u, p: u == "guest")
    monkeypatch.setattr(dash, "may_administer", lambda user: False)
    codes = [ask(server, "POST", "/api/login", json.dumps({"user": u, "pass": "x"}))[0]
             for u in ["admin", "admin", "guest"] * 6]
    assert 403 in codes and codes[-1] == 429


def test_our_session_stays_with_us(server, dash, admin, monkeypatch, tmp_path):
    """The program behind the proxy gets the request without the session."""
    import socket
    sock, got = str(tmp_path / "k"), []
    s = socket.socket(socket.AF_UNIX)
    s.bind(sock)
    s.listen(1)

    def serve():
        c, _ = s.accept()
        got.append(c.recv(65536).decode())
        c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
        c.close()
    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setitem(dash.CONFIG["modules"], "kvm", True)
    monkeypatch.setattr(dash, "_alive", lambda name: True)
    monkeypatch.setattr(dash, "KVM_SOCK", sock)
    code, body, _ = ask(server, "GET", "/kvm/vnc.html", Cookie=admin["Cookie"] + "; lang=it")
    assert (code, body) == (200, b"ok")
    assert "sfdash" not in got[0] and "lang=it" in got[0] and got[0].startswith("GET /vnc.html ")


def test_the_password_of_the_desktop_is_not_on_a_command_line(dash, monkeypatch, tmp_path):
    ran, files = [], []
    monkeypatch.setattr(dash, "desktop_user", lambda: ME)
    monkeypatch.setattr(dash, "TTYD_DIR", str(tmp_path))
    monkeypatch.setattr(dash, "KVM_SOCK", str(tmp_path / "k"))
    monkeypatch.setattr(dash, "user_write", lambda u, p, t: files.append((p, t)))
    monkeypatch.setattr("shutil.which", lambda p: "/usr/bin/" + p)
    monkeypatch.setattr(dash.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(dash.time, "sleep", lambda s: None)
    up = set()
    monkeypatch.setattr(dash, "_alive", lambda n: n in up)
    monkeypatch.setattr(dash, "_spawn", lambda n, argv, **k: (ran.append(argv), up.add(n)))
    r = dash.kvm_start()
    assert r == {"ok": True, "password": dash.VNC_PASS}
    assert files[0][1].strip() == dash.VNC_PASS and files[0][0].startswith("/run/user/")
    assert not [a for argv in ran for a in argv if dash.VNC_PASS in a]
    assert any(a.startswith("--unix-listen=") for a in ran[1])
    up.clear()
    monkeypatch.setattr(dash, "_spawn", lambda n, argv, **k: None)
    assert dash.kvm_start()["ok"] is False


def test_studio_is_believed_only_when_it_is_ours(dash, monkeypatch):
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(1)
    monkeypatch.setattr(dash, "UNSLOTH_PORT", s.getsockname()[1])
    monkeypatch.setattr(dash, "_unsloth_home", lambda: "")
    assert dash._listener_uid(dash.UNSLOTH_PORT) == os.getuid()
    assert dash._studio_up()
    monkeypatch.setattr(dash, "_listener_uid", lambda port: 65534)
    assert not dash._studio_up()
    assert dash._studio("/api/auth/login", {"password": "x"}) is None


def test_a_forgotten_trial_ends_by_itself(dash, monkeypatch, tmp_path):
    f, ran = tmp_path / "trial", []
    monkeypatch.setattr(dash, "GOV_TRIAL_F", str(f))
    monkeypatch.setattr(dash, "GOV_TRIAL_SECS", 0.1)

    def cmd(reqs, timeout=60):
        ran.append(reqs[0]["cmd"])
        if reqs[0]["cmd"] == "gov-prova":
            f.write_text("one")
        return {"ok": True, "conf": {}}
    monkeypatch.setattr(dash, "tuner_cmd", cmd)
    dash.cc_gov_post({"azione": "prova", "conf": {}})
    time.sleep(0.4)
    assert ran == ["gov-prova", "gov-annulla"]
    # confirmed, or replaced by a trial of somebody else: not ours to cancel
    dash.cc_gov_post({"azione": "prova", "conf": {}})
    f.write_text("two")
    time.sleep(0.4)
    assert ran == ["gov-prova", "gov-annulla", "gov-prova"]


def test_stopping_the_service_puts_the_values_back(dash, monkeypatch, tmp_path):
    f, ran = tmp_path / "trial", []
    f.write_text("one")
    monkeypatch.setattr(dash, "GOV_TRIAL_F", str(f))
    dash.GOV_TRIAL["mine"] = "one"
    monkeypatch.setattr(dash, "tuner_cmd", lambda reqs, timeout=60: ran.append(reqs[0]["cmd"]) or {"ok": True})
    dash.leave_nothing_on_trial()
    assert ran == ["gov-annulla"]


def test_stop_during_the_change_starts_no_load(dash, monkeypatch):
    p = dash.ProvaCpuWeb()
    ran = []

    def cmd(reqs, timeout=60):
        ran.append(reqs[0]["cmd"])
        if reqs[0]["cmd"] == "cpu-volatile":
            p.ferma()
        return {"ok": True}
    monkeypatch.setattr(dash, "tuner_cmd", cmd)
    monkeypatch.setattr(dash.subprocess, "Popen", lambda *a, **k: pytest.fail("load started"))
    p._giro([(3500, 0, 60)])
    assert ran == ["cpu-volatile", "get", "apply-cpu"] and p.fermata


@pytest.mark.parametrize("answer,words", [
    ({"ok": False, "fuori": {"campo": "frequency", "min": 3500, "max": 4500}}, "va da 3500 a 4500 MHz"),
    ({"ok": False, "motivo": "riga-vuota"}, "almeno una coppia"),
    ({"ok": False}, "rifiutata")])
def test_a_refusal_always_has_words(dash, answer, words):
    assert words in dash.localized(answer, "it")["error"]
    assert dash.localized(answer, "en")["error"].endswith(".")


def test_every_source_of_a_file_is_switched(dash):
    two = ("# Debian\nTypes: deb\nURIs: http://a\nEnabled: yes\nSigned-By:\n -----BEGIN\n .\n AAA\n\n"
           "Types: deb\nURIs: http://security\n")
    off = dash.deb822_enabled(two, False)
    assert off.count("Enabled: no") == 2 and "yes" not in off
    assert " -----BEGIN\n .\n AAA\nEnabled: no\n\nTypes" in off
    assert dash.deb822_enabled(off, True).count("Enabled: yes") == 2
    assert dash.deb822_enabled("# only a comment\n", False) == "# only a comment\n"


def test_a_command_that_fails_is_a_failure(dash, monkeypatch):
    class R:
        returncode, stdout, stderr = 1, "", "Operation not supported\n"
    monkeypatch.setattr(dash.subprocess, "run", lambda *a, **k: R)
    assert dash.wol_enable(True) == {"ok": False, "error": "Operation not supported"}
    assert dash.power_schedule("reboot", 5)["ok"] is False
    monkeypatch.setattr(dash, "_zt", lambda a: "")
    assert dash.zt_join("a" * 16)["ok"] is False
    monkeypatch.setattr(dash, "_zt", lambda a: "200 join OK")
    assert dash.zt_join("a" * 16)["ok"] is True


def test_the_greeter_is_not_the_user_of_the_desktop(dash, monkeypatch):
    class R:
        stdout = "  1 109 sddm seat0 tty1\n  4 1001 anna seat0 tty2\n"
    monkeypatch.setattr(dash.subprocess, "run", lambda *a, **k: R)
    assert dash.hud_utente() == "anna"


def test_the_descriptions_of_the_programs_lose_everything_but_text():
    page = (WEB / "hub.html").read_text(encoding="utf-8")
    kept = re.search(r"KEPT=new Set\(\[(.*?)\]\)", page).group(1)
    assert not re.search(r'"(A|IFRAME|IMG|SVG|OBJECT|FORM|MATH|LINK|BASE)"', kept)
    assert "setAttribute" not in page.split("function sanitize", 1)[1].split("async function", 1)[0]
    card = (WEB / "app.js").read_text(encoding="utf-8")
    assert "esc(ver)" in card and "esc(s.backend" in card


def test_the_way_back_from_ai_mode_works_with_the_ai_card_off(server, dash, monkeypatch):
    asked = []
    monkeypatch.setattr(dash, "ai_mode", lambda action: asked.append(action) or {"ok": True})
    cookie = "sfdash=" + dash.make_token(ME)
    assert ask(server, "GET", "/api/ai/mode", Cookie=cookie)[0] == 200
    assert ask(server, "POST", "/api/ai/mode", '{"azione": "off"}', Cookie=cookie)[0] == 200
    assert ask(server, "POST", "/api/ai/mode", '{"azione": "on"}', Cookie=cookie)[0] == 403
    assert asked == ["stato", "off"]
    assert ask(server, "POST", "/api/ai/mode", '{"azione": "off"}')[0] == 401


def test_a_profile_sets_the_fan_on_a_new_system_too(dash, monkeypatch):
    sent = []
    monkeypatch.setattr(dash, "e_bc250", lambda: False)
    monkeypatch.setattr(dash, "ventola_conf", lambda: {})
    monkeypatch.setattr(dash, "ventola_scrivi", lambda c: sent.append(c) or {"ok": True})
    monkeypatch.setattr(dash, "tuner_cmd", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(dash, "cc_profili", lambda: {"profili": {"quiet": {"ventola": "mine", "curva": [[40, 30], [80, 100]]}}})
    assert dash.cc_profilo_applica("quiet")["ok"]
    assert sent[0]["attivo"] and len(sent[0]["curva"]) > 1


def test_zerotier_is_installed_from_its_own_archive_with_the_key_we_ship(dash, monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(dash, "job_state", lambda name, lines=0: {"running": False, "title": "", "done": True, "rc": None, "log": ""})
    monkeypatch.setattr(dash, "job_start", lambda name, title, cmds: started.append((name, title, cmds)) or {"ok": True})
    monkeypatch.setattr(dash, "ZT_KEY", str(ROOT / "system/usr/share/skillfish/zerotier.asc"))
    monkeypatch.setattr(dash, "ZT_KEYRING", str(tmp_path / "keyrings/zerotier.asc"))
    monkeypatch.setattr(dash, "ZT_SOURCE", str(tmp_path / "zerotier.sources"))
    monkeypatch.setattr(dash, "zt_known", lambda: False)
    assert dash.zt_install()["ok"]
    source = (tmp_path / "zerotier.sources").read_text()
    assert "https://download.zerotier.com/debian/trixie" in source and "Signed-By: " + dash.ZT_KEYRING in source
    assert "BEGIN PGP PUBLIC KEY BLOCK" in (tmp_path / "keyrings/zerotier.asc").read_text()
    assert started[0][:2] == ("hub", "ZeroTier") and started[0][2][1][-1] == "zerotier-one"


def test_a_zerotier_network_without_a_name_is_read_right(dash, monkeypatch):
    nets = [{"id": "a" * 16, "nwid": "a" * 16, "name": "", "mac": "02:00", "status": "REQUESTING_CONFIGURATION", "assignedAddresses": []},
            {"nwid": "b" * 16, "name": "two words", "status": "OK", "assignedAddresses": ["10.0.0.2/24", "fd00::1/64"]}]
    asked = []

    def run(cmd, **k):
        asked.append(cmd)
        return types.SimpleNamespace(stdout=json.dumps(nets) if "listnetworks" in cmd else "200 info abcdef0123 1.14.0 ONLINE")
    monkeypatch.setattr(dash.shutil, "which", lambda n: "/usr/sbin/" + n)
    monkeypatch.setattr(dash.subprocess, "run", run)
    s = dash.zt_status()
    assert [(n["name"], n["status"], n["ip"]) for n in s["networks"]] == [
        ("", "REQUESTING_CONFIGURATION", "-"), ("two words", "OK", "10.0.0.2, fd00::1")]
    assert s["online"] and ["zerotier-cli", "-j", "listnetworks"] in asked


def test_a_studio_that_does_not_answer_has_not_finished_downloading(dash, monkeypatch):
    monkeypatch.setattr(dash, "_unsloth_key", lambda: "k")
    monkeypatch.setattr(dash, "_studio_up", lambda: True)
    for said, answered in ((None, False), ({"_error": 500}, False), ({"downloads": []}, True)):
        monkeypatch.setattr(dash, "_studio", lambda *a, **k: said)
        d = dash.ai_downloads()
        assert d["answered"] is answered and d["downloads"] == []


def test_an_archive_of_zerotier_already_there_is_left_alone(dash, tmp_path):
    (tmp_path / "sources.list.d").mkdir()
    old = tmp_path / "sources.list.d/zerotier.list"
    old.write_text("# deb https://download.zerotier.com/debian/bookworm bookworm main\n")
    assert not dash.zt_known(str(tmp_path))
    old.write_text("deb [signed-by=/x.gpg] https://download.zerotier.com/debian/bookworm bookworm main\n")
    assert dash.zt_known(str(tmp_path))


def test_an_archive_of_zerotier_that_apt_does_not_read_does_not_count(dash, tmp_path):
    """The button would have said "installing" and failed for ever."""
    (tmp_path / "sources.list.d").mkdir()
    line = "deb https://download.zerotier.com/debian/bookworm bookworm main\n"
    (tmp_path / "sources.list.d/zerotier.list.save").write_text(line)
    assert not dash.zt_known(str(tmp_path))
    ours = tmp_path / "sources.list.d/zerotier.sources"
    ours.write_text(dash.ZT_REPO % "/k.asc" + "Enabled: no\n")
    assert not dash.zt_known(str(tmp_path))
    ours.write_text(dash.ZT_REPO % "/k.asc" + "Enabled: yes\n\nTypes: deb\nURIs: https://example.org/x\nEnabled: no\n")
    assert dash.zt_known(str(tmp_path))


def test_without_zerotier_the_card_says_so_and_why_the_installation_failed(dash, monkeypatch):
    monkeypatch.setattr(dash.shutil, "which", lambda name: None)
    job = {"running": True, "title": "ZeroTier", "done": False, "rc": None, "log": ""}
    monkeypatch.setattr(dash, "job_state", lambda name, lines=0: job)
    assert dash.zt_status()["installed"] is False and dash.zt_status()["installing"]
    job.update(running=False, done=True, rc=100, log="E: no network")
    assert dash.zt_status()["error"] == "E: no network"


def test_the_fan_page_says_that_the_service_is_off(server, dash, monkeypatch):
    monkeypatch.setitem(dash.CONFIG, "modules", {"ventola": True})
    monkeypatch.setattr(dash, "ventola_stato", lambda: {})
    monkeypatch.setattr(dash, "ventola_demone", lambda: False)
    answer = json.loads(ask(server, "GET", "/api/ventola", Cookie="sfdash=" + dash.make_token(ME) + "; sflang=en")[1])
    assert answer["ok"] is False and "service is off" in answer["error"]


def test_no_preset_and_no_default_goes_over_the_limit_of_the_gpu(dash):
    presets = json.loads((ROOT / "system/usr/share/skillfish/tuner-presets.json").read_text(encoding="utf-8"))["presets"]
    assert max(p["gpu"]["max_mhz"] for p in presets) <= 2100
    # an empty request to these moved the GPU to 2200 MHz, and no page of ours used them
    source = (ROOT / "apps/dashboard/skillfish-dashboardd").read_text(encoding="utf-8")
    assert '"/api/tuner/gpu"' not in source and '"/api/tuner/test-gpu"' not in source


def test_a_page_left_open_during_an_update_still_finds_the_renamed_ones(server, dash):
    for old, new in dash.OLD_PAGES.items():
        code, body, _r = ask(server, "GET", "/static/" + old)
        assert code == 200 and body == (WEB / new).read_bytes(), old


# ---- the Hub page: what the window already did ----

def test_what_goes_away_with_a_package_is_said_before(dash, monkeypatch):
    said = {}
    monkeypatch.setattr(dash.subprocess, "run", lambda argv, **k: types.SimpleNamespace(**said))
    said.update(returncode=0, stderr="", stdout="Purg kate [1]\nPurg kde-standard [5]\nRemv konsole [2]\n")
    assert dash.hub_removal("kate") == {"ok": True, "allowed": True, "others": ["kde-standard", "konsole"]}
    said.update(returncode=100, stdout="WARNING: The following essential packages will be removed.\n")
    assert dash.hub_removal("dpkg")["allowed"] is False
    said.update(returncode=100, stdout="")                       # refused: apt itself will say why
    assert dash.hub_removal("kate") == {"ok": True, "allowed": True, "others": []}

    def late(argv, **k):
        raise dash.subprocess.TimeoutExpired(argv, 60)
    monkeypatch.setattr(dash.subprocess, "run", late)            # no list, no question
    assert dash.hub_removal("kate")["ok"] is False
    assert dash.hub_removal("-o=x")["ok"] is False


def test_what_the_page_did_not_show_is_not_removed(dash, monkeypatch):
    monkeypatch.setattr(dash, "job_start", lambda name, title, cmds, **k: {"ok": True, "cmds": cmds})
    for op, pkg in (("upgrade", ""), ("install", "vlc")):
        cmd = [c for c in dash.hub_op(op, "apt", pkg, ["kate", "libc6:i386"])["cmds"] if "--agreed" in c][0]
        assert cmd[cmd.index("--agreed") + 1] == "kate libc6:i386"
        assert cmd[-1] == (pkg or "full-upgrade")
        assert not dash.hub_op(op, "apt", pkg, ["-oX=y"])["ok"]
    repair = dash.hub_op("upgrade", "", "")["cmds"][2]
    assert "--fix-broken" in repair and "--no-remove" in repair


def test_an_update_cut_short_reaches_the_page(dash, monkeypatch):
    monkeypatch.setattr(dash.apt_updates, "look", lambda: {"updates": [], "removed": ["kate"], "halfway": True, "error": "E: x"})
    monkeypatch.setattr(dash, "flatpak_users", lambda: [])
    monkeypatch.setattr(dash.subprocess, "run", lambda argv, **k: types.SimpleNamespace(returncode=0, stdout="", stderr=""))
    u = dash.hub_updates()
    assert u["count"] == 0 and u["apt"] == {"removed": ["kate"], "halfway": True, "error": "E: x"}


def test_the_flatpaks_of_a_user_are_seen_updated_and_removed_as_that_user(dash, monkeypatch):
    emu = "/home/gamer/.local/share/flatpak/app"
    monkeypatch.setattr(dash, "flatpak_users", lambda: [("gamer", "/home/gamer")])
    monkeypatch.setattr(dash, "_names", lambda d: {"/var/lib/flatpak/app": ["org.kde.kate"], emu: ["org.ryujinx"]}[d])
    monkeypatch.setattr(dash.shutil, "which", lambda x: "/usr/bin/" + x if x == "flatpak" else None)
    monkeypatch.setattr(dash, "job_start", lambda name, title, cmds, **k: {"ok": True, "cmds": cmds})
    user = ["runuser", "-u", "gamer", "--", "env", "-u", "XDG_RUNTIME_DIR", "HOME=/home/gamer", "flatpak", "--user"]
    assert user + ["update", "-y", "--noninteractive"] in dash.hub_op("upgrade", "", "")["cmds"]
    assert dash.hub_op("remove", "flatpak", "org.ryujinx")["cmds"] == [
        user + ["uninstall", "-y", "--noninteractive", "org.ryujinx"]]
    assert dash.hub_op("remove", "flatpak", "org.kde.kate")["cmds"] == [
        ["flatpak", "uninstall", "--system", "-y", "--noninteractive", "org.kde.kate"]]

    def run(argv, **k):
        out = "org.ryujinx\t1.3\n" if "--user" in argv else "Application ID\tVersion\norg.kde.kate\t26\n"
        return types.SimpleNamespace(returncode=0, stderr="", stdout=out if "remote-ls" in argv else "")
    monkeypatch.setattr(dash.subprocess, "run", run)
    assert [u["pkg"] for u in dash.hub_updates()["updates"]] == ["org.kde.kate", "org.ryujinx"]


def test_an_app_just_installed_is_shown_as_such_at_once(dash, monkeypatch):
    app = {"key": "apt:kate", "installed": False}
    monkeypatch.setattr(dash, "HUBCAT", dict(dash.HUBCAT, by_key={"apt:kate": app}))
    monkeypatch.setattr(dash, "_HUB_SEEN", {})
    monkeypatch.setattr(dash, "cat_build_async", lambda: None)
    monkeypatch.setattr(dash, "job_start", lambda *a, **k: {"ok": True})
    end = {"running": False, "done": True, "title": "install kate", "log": "", "rc": 1}
    monkeypatch.setattr(dash, "job_state", lambda name, lines=300: dict(end))
    dash.hub_op("install", "apt", "kate")
    dash.hub_job()
    assert app["installed"] is False, "it did not go well"
    end.update(log="again", rc=0)
    dash.hub_op("install", "apt", "kate")
    dash.hub_job()
    assert app["installed"] is True
    # another operation is running: nothing of what was asked now is to be believed
    monkeypatch.setattr(dash, "job_start", lambda *a, **k: {"ok": False, "error": "busy"})
    dash.hub_op("remove", "apt", "kate")
    end.update(log="third")
    dash.hub_job()
    assert app["installed"] is True


def test_wake_on_lan_is_remembered_at_the_next_start(dash, monkeypatch):
    ran = []

    class R:
        returncode, stdout, stderr = 0, "", ""
    monkeypatch.setattr(dash, "_primary_nic", lambda: "eth0")
    monkeypatch.setattr(dash.subprocess, "run", lambda argv, **k: ran.append(argv) or R)
    assert dash.wol_enable(False)["ok"] is True
    assert ran == [["ethtool", "-s", "eth0", "wol", "d"], ["systemctl", "disable", "skillfish-wol.service"]]
    ran.clear()
    dash.wol_enable(True)
    assert ran[-1] == ["systemctl", "enable", "skillfish-wol.service"]
    # a card that refuses: the service stays as it was
    ran.clear()
    R.returncode, R.stderr = 1, "Operation not supported"
    assert dash.wol_enable(False)["ok"] is False
    assert len(ran) == 1


def test_waking_another_machine(dash, monkeypatch):
    sent, fails = [], []

    class Socket:
        def __init__(self, *kind):
            assert kind == (dash.socket.AF_INET, dash.socket.SOCK_DGRAM)

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def setsockopt(self, *what):
            assert what == (dash.socket.SOL_SOCKET, dash.socket.SO_BROADCAST, 1)

        def sendto(self, packet, to):
            if fails:
                raise OSError("Network is unreachable")
            sent.append((packet, to))
    monkeypatch.setattr(dash.socket, "socket", Socket)
    assert dash.wol_send("02:00:00:aA:00:01") == {"ok": True, "mac": "02:00:00:aA:00:01"}
    assert set(sent) == {(b"\xff" * 6 + b"\x02\x00\x00\xaa\x00\x01" * 16, ("255.255.255.255", 9))}
    sent.clear()
    for wrong in ("", None, 7, "02:00:00:00:00", "02:00:00:00:00:01\n", "-h"):
        assert dash.wol_send(wrong)["ok"] is False and not sent
    fails.append(1)
    assert dash.wol_send("02-00-00-00-00-01") == {"ok": False, "error": "Network is unreachable"}


@pytest.mark.parametrize("mode,what", [("reboot", "reboot"), ("poweroff", "poweroff"), ("halt", "poweroff")])
def test_the_planned_power_off_is_read_from_systemd(dash, monkeypatch, tmp_path, mode, what):
    plan = tmp_path / "scheduled"
    real = open
    monkeypatch.setattr(dash, "open", lambda p, *a, **k: real(plan if "shutdown/scheduled" in str(p) else p, *a, **k),
                        raising=False)
    assert dash.power_planned() is None
    plan.write_text("USEC=1798833600000000\nWARN_WALL=1\nMODE=%s\n" % mode)
    assert dash.power_planned() == {"what": what, "at": 1798833600}
    plan.write_text("rubbish\n")
    assert dash.power_planned() is None


def sse(*pieces):
    return [b"data: " + (p if isinstance(p, bytes) else json.dumps(p).encode()) + b"\n" for p in pieces]


def word(text, name="content", **more):
    return {"choices": [{"delta": {name: text}, **more}]}


def test_the_answer_is_passed_on_word_by_word(dash):
    said = list(dash.chat_stream.pieces(sse(word("hm", "reasoning_content"), word("Cia"), word("o"),
                                     {"choices": [], "timings": {"predicted_per_second": 31.24}}, b"[DONE]")))
    assert said == [{"think": "hm"}, {"text": "Cia"}, {"text": "o"}, {"done": True, "speed": 31.2, "count": 3}]
    # no [DONE], but the engine said it had finished
    assert list(dash.chat_stream.pieces(sse(word("a", finish_reason="stop"))))[-1]["done"] is True
    # the engine gives no figure: counted here
    assert list(dash.chat_stream.pieces(sse(word("a"), word("b"), b"[DONE]")))[-1]["speed"] > 0


def test_an_answer_cut_short_is_not_a_finished_one(dash):
    def breaks():
        yield from sse(word("a"))
        raise ConnectionResetError("gone")
    assert list(dash.chat_stream.pieces(sse(word("a"))))[-1] == {"cut": True}
    assert list(dash.chat_stream.pieces(breaks()))[-1] == {"error": "gone"}
    assert list(dash.chat_stream.pieces(sse({"error": {"message": "no memory"}}))) == [{"error": "no memory"}]


@pytest.fixture
def engine(dash, monkeypatch):
    """A made-up AI engine: what it answers is in .lines, how many it managed to send in .sent."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Engine(BaseHTTPRequestHandler):
        lines, sent, asked, refuse, gone = [], 0, None, False, threading.Event()

        def log_message(self, *a):
            pass

        def do_POST(self):
            Engine.asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(400 if Engine.refuse else 200)
            self.end_headers()
            if Engine.refuse:
                self.wfile.write(b'{"error": {"message": "the context is full"}}')
                return
            try:
                for line in Engine.lines:
                    self.wfile.write(line)
                    self.wfile.flush()
                    Engine.sent += 1
            except OSError:
                Engine.gone.set()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Engine)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setattr(dash, "UNSLOTH_PORT", httpd.server_address[1])
    monkeypatch.setattr(dash, "_studio_up", lambda: True)
    monkeypatch.setattr(dash, "_unsloth_key", lambda: "sk-x")
    monkeypatch.setitem(dash.CONFIG, "modules", {"ai": True})
    yield Engine
    httpd.shutdown()
    httpd.server_close()


def test_the_chat_page_gets_the_answer_as_it_is_written(server, dash, engine):
    cookie = "sfdash=" + dash.make_token(ME)
    body = json.dumps({"model": "m", "messages": [{"role": "user", "content": "hi"}], "stream": True})
    engine.lines = sse(word("Ci"), word("ao"), b"[DONE]")
    code, out, head = ask(server, "POST", "/api/ai/chat", body, Cookie=cookie)
    got = [json.loads(x[6:]) for x in out.decode().split("\n") if x.startswith("data: ")]
    assert code == 200 and [p.get("text") for p in got] == ["Ci", "ao", None] and got[-1]["done"]
    assert engine.asked["stream"] is True and engine.asked["model"] == "m"
    engine.lines = sse(word("Ci"))
    said = ask(server, "POST", "/api/ai/chat", body, Cookie=cookie)[1].decode()
    assert "cut short" in said and "Ci" in said
    # the engine refuses: a plain answer, with its reason
    engine.refuse = True
    code, out, head = ask(server, "POST", "/api/ai/chat", body, Cookie=cookie)
    assert json.loads(out) == {"ok": False, "error": "Unsloth: the context is full"}


def test_stop_reaches_the_engine(server, dash, engine):
    """Nobody reads any more: the connection with the engine closes and the GPU is free."""
    engine.lines = sse(word("x" * 4096)) * 20000            # 80 MB: never all of it in the buffers
    conn = http.client.HTTPConnection("127.0.0.1", server)
    conn.request("POST", "/api/ai/chat", json.dumps({"messages": [], "stream": True}),
                 {"Cookie": "sfdash=" + dash.make_token(ME), "Content-Type": "application/json"})
    answer = conn.getresponse()
    assert answer.read(100)
    answer.close()
    conn.close()
    assert engine.gone.wait(20) and engine.sent < 20000


def test_the_web_hub_answers_in_the_order_of_the_window(dash, monkeypatch):
    def app(name, votes=0, cats=("Game",), ours=False, **more):
        return dict({"key": "apt:" + name, "backend": "apt", "pkgid": name.lower(), "name": name, "summary": "",
                     "rating_n": votes, "cats": list(cats), "ours": ours}, **more)
    apps = [app("A launcher", summary="starts steam too"), app("Steam tools", 3), app("Steam", 900),
            app("SkillFishOS base", cats=(), ours=True), app("SkillFishOS Hub", ours=True)]
    monkeypatch.setattr(dash, "HUBCAT", dict(dash.HUBCAT, apps=apps, ready=True))
    monkeypatch.setattr(dash.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    assert [a["name"] for a in dash.hub_search("steam")["results"]] == ["Steam", "Steam tools", "A launcher"]
    close = dash.hub_search("staem")
    assert close["results"][0]["name"] == "Steam" and close["closest"] is True
    assert [a["name"] for a in dash.hub_catalog({"ours": "1"})["apps"]] == ["SkillFishOS Hub", "SkillFishOS base"]


@pytest.mark.parametrize("program", ["skillfish-dashboardd", "skillfish-hub-catalog"])
def test_flatpak_never_runs_as_root_on_the_home_of_somebody(program, monkeypatch, tmp_path):
    source = (ROOT / "apps" / "dashboard" / program).read_text(encoding="utf-8")
    body = re.search(r'^HOMES = .*?(?=\n\n\ndef (?!flatpak_users))', source, re.S | re.M).group(0)
    m = {"os": os, "glob": __import__("glob"), "stat": __import__("stat")}
    exec(body, m)                       # only this function: the catalogue wants AppStream
    m["HOMES"] = str(tmp_path)
    (tmp_path / "me/.local/share/flatpak/app").mkdir(parents=True)
    (tmp_path / "eve/.local/share/flatpak").mkdir(parents=True)
    (tmp_path / "eve/.local/share/flatpak/app").symlink_to("/usr")      # a folder of root
    (tmp_path / "me2").symlink_to(tmp_path / "me")
    me = os.getuid()
    if me < 1000:
        assert m["flatpak_users"]() == []
    else:
        assert m["flatpak_users"]() == [(ME, str(tmp_path / "eve")), (ME, str(tmp_path / "me"))]


def test_what_is_out_of_place_is_asked_once_a_minute(dash, monkeypatch):
    import health
    asked = []

    def findings():
        asked.append(1)
        return [health.finding("full", "Il disco %s", "The disk %s", "/"), health.finding("held", "a", "b", user=False)]
    monkeypatch.setattr(health, "findings", findings)
    for _ in range(3):
        assert dash.out_of_place() == [{"id": "full", "en": "The disk %s", "values": ["/"]}]
    assert len(asked) == 1
    dash._HEALTH["when"] -= 61
    monkeypatch.setattr(health, "findings", lambda: 1 / 0)
    assert dash.out_of_place() == []


def test_the_theme_of_the_desktop_is_changed_by_its_user(server, dash, monkeypatch, tmp_path):
    for name in ("abyss", "pearl"):
        folder = tmp_path / ("org.skillfish." + name) / "contents/previews"
        folder.mkdir(parents=True)
        (folder / "preview.png").write_bytes(b"png " + name.encode())
    monkeypatch.setitem(dash.CONFIG, "modules", {"status": True})
    monkeypatch.setattr(dash, "LOOKS", str(tmp_path))
    monkeypatch.setattr(dash, "THEME_CMD", str(tmp_path))
    monkeypatch.setattr(dash, "hud_utente", lambda: "anna")
    session = {}
    done = []
    monkeypatch.setattr(dash, "hud_ambiente", lambda user: session)
    monkeypatch.setattr(dash, "hud_come_utente", lambda *a: done.append(a) or (0, ""))
    cookie = "sfdash=" + dash.make_token(ME)
    assert dash.desktop_themes()["themes"] == ["abyss", "pearl"]
    # the theme shown is the one of who is at the desktop, not of the account in dashboard.json
    with monkeypatch.context() as m:
        m.setattr(pwd, "getpwnam", lambda u: types.SimpleNamespace(pw_dir="/h/" + u))
        assert dash.theme_home() == "/h/anna"
    assert ask(server, "GET", "/api/theme/picture?name=pearl", Cookie=cookie)[0] == 200
    for name in ("coral", "../abyss", ""):
        assert ask(server, "GET", "/api/theme/picture?name=" + name, Cookie=cookie)[0] == 404
    assert ask(server, "GET", "/api/theme/picture?name=pearl")[0] == 401
    assert ask(server, "POST", "/api/theme/desktop", '{"name": "pearl"}')[0] == 401
    refused = dash.desktop_theme_set("pearl")
    assert not refused["ok"] and "No desktop" in refused["error"] and done == []
    session["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/run/user/1000/bus"
    assert ask(server, "POST", "/api/theme/desktop", '{"name": "pearl"}', Cookie=cookie)[0] == 200
    assert done == [("anna", [str(tmp_path), "pearl"], session)]
    for name in ("coral", "--sync", None, ["pearl"]):
        assert dash.desktop_theme_set(name)["ok"] is False
    assert len(done) == 1


def test_the_chat_does_not_load_a_model_that_does_not_fit(dash, monkeypatch):
    monkeypatch.setattr(dash, "_studio_up", lambda: True)
    monkeypatch.setattr(dash, "_unsloth_key", lambda: "sk-x")
    monkeypatch.setattr(dash.ai_fit, "refusal", lambda name: (dash.ai_fit.NEVER, "20.5", "13.3"))
    asked = []
    monkeypatch.setattr(dash.urllib.request, "urlopen", lambda *a, **k: asked.append(a))
    r = dash.localized(dash.ai_chat("Big", [{"role": "user", "content": "hi"}]), "it")
    assert r["ok"] is False and "20.5 GB" in r["error"] and "troppo grande" in r["error"] and not asked


def test_the_password_of_the_desktop_is_not_in_the_request():
    page = (pathlib.Path(__file__).resolve().parents[1] / "apps" / "dashboard" / "web" / "app.js").read_text(encoding="utf-8")
    [address] = re.findall(r'openFrame\("Desktop \(KVM\)", (.*?)\)\);', page)
    # after the "#" it stays in the browser: no log of the server has it
    sent, _, kept = address.partition("#")
    assert "j.password" in kept and "password" not in sent


# ---- what stays open, and what belongs to somebody else ----

def _websocket(dash, monkeypatch, tmp_path, cookie):
    """An open remote desktop through the panel: the two ends, and its server."""
    import socket

    class Plain(socket.socket):
        def pending(self):              # what a TLS connection has and a plain one has not
            return 0

    class Handler(dash.Handler):
        def setup(self):
            self.request = Plain(fileno=self.request.detach())
            dash.Handler.setup(self)
    back = socket.socket(socket.AF_UNIX)
    back.bind(str(tmp_path / "ws"))
    back.listen(1)
    monkeypatch.setattr(dash, "KVM_SOCK", str(tmp_path / "ws"))
    monkeypatch.setattr(dash, "_alive", lambda name: True)
    monkeypatch.setattr(dash, "STILL_SECS", 0.1)
    monkeypatch.setattr(dash, "CONFIG", {"user": "", "modules": {"kvm": True, "telemetry": True}})
    s = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    page = socket.create_connection(s.server_address, timeout=5)
    page.sendall(("GET /kvm/ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nCookie: %s\r\n\r\n" % cookie).encode())
    behind, _ = back.accept()
    behind.settimeout(5)
    assert behind.recv(4096).startswith(b"GET /ws ")
    back.close()
    return page, behind, s


@pytest.mark.parametrize("end", ["logout", "card"])
def test_an_open_desktop_ends_with_the_session_or_the_card(dash, admin, monkeypatch, tmp_path, end):
    page, behind, s = _websocket(dash, monkeypatch, tmp_path, admin["Cookie"])
    time.sleep(0.5)                                     # quiet, and still allowed
    behind.sendall(b"picture")
    assert page.recv(100) == b"picture"
    if end == "logout":
        dash.revoke_token(admin["Cookie"].split("=", 1)[1])
    else:
        dash.CONFIG["modules"]["kvm"] = False
    assert page.recv(100) == b"" and behind.recv(100) == b""
    s.shutdown()
    s.server_close()


def test_the_live_values_end_with_the_session(server, dash, admin, monkeypatch):
    monkeypatch.setitem(dash.CONFIG["modules"], "telemetry", True)
    monkeypatch.setattr(dash, "read_all", lambda: {"cpu_temp": 50.0})
    c = http.client.HTTPConnection("127.0.0.1", server, timeout=5)
    c.request("GET", "/api/telemetry", headers=admin)
    r = c.getresponse()
    assert r.readline().startswith(b"data: ")
    dash.revoke_token(admin["Cookie"].split("=", 1)[1])
    r.read()                                            # it comes to an end


def test_a_card_turned_off_stops_its_program(server, dash, admin, monkeypatch):
    stopped = []
    monkeypatch.setattr(dash, "terminal_stop", lambda: stopped.append("terminal"))
    monkeypatch.setattr(dash, "kvm_stop", lambda: stopped.append("kvm"))
    for card, on in (("terminal", True), ("terminal", False), ("kvm", False), ("hub", False)):
        assert ask(server, "POST", "/api/config", json.dumps({"module": card, "on": on}), **admin)[0] == 200
    assert stopped == ["terminal", "kvm"]


def test_the_files_of_a_user_are_read_as_that_user(dash, monkeypatch, tmp_path):
    asked = []

    def read(user, path):
        asked.append((user, path))
        raise OSError("no")
    monkeypatch.setattr(dash, "user_read", read)
    monkeypatch.setattr(dash, "desktop_user", lambda: "anna")
    monkeypatch.setattr(dash, "user_home", lambda: str(tmp_path))
    monkeypatch.setattr(dash, "_unsloth_home", lambda: str(tmp_path))
    monkeypatch.setattr(dash.studio_user, "find", lambda: "studio")
    dash.cc_proton()
    dash.cc_profili()
    assert dash.ai_setup("long enough")["ok"] is False
    assert [u for u, _ in asked] == ["anna", "anna", "anna", "studio"]


def test_a_pipe_in_the_place_of_a_file_is_an_error(dash, monkeypatch, tmp_path):
    run = dash.subprocess.run
    monkeypatch.setattr(dash.subprocess, "run", lambda argv, **k: run(argv, **dict(k, timeout=0.3)))
    os.mkfifo(tmp_path / "f")
    with pytest.raises(OSError):
        dash.user_read(ME, str(tmp_path / "f"))


def test_values_that_did_not_come_back_are_said(dash, monkeypatch):
    p = dash.ProvaCpuWeb()
    assert p.stato()["tornati"] is True                 # asked by the page before any test
    monkeypatch.setattr(dash, "tuner_cmd", lambda reqs, timeout=60: {"ok": reqs[0]["cmd"] == "get"})
    p._giro([(3500, 0, 60)])
    assert p.stato()["tornati"] is False
    monkeypatch.setattr(dash, "tuner_cmd", lambda reqs, timeout=60: {"ok": reqs[0]["cmd"] != "cpu-volatile"})
    p._giro([(3500, 0, 60)])
    assert p.stato()["tornati"] is True


def test_a_program_is_opened_on_the_desktop_or_the_page_knows_why(dash, monkeypatch, tmp_path):
    ran, session, said = [], {}, types.SimpleNamespace(returncode=0, stderr="")
    monkeypatch.setattr(dash, "desktop_user", lambda: ME)
    monkeypatch.setattr(dash, "hud_ambiente", lambda user: dict(session))
    monkeypatch.setattr(dash.subprocess, "run", lambda argv, **k: ran.append(argv) or said)
    app = tmp_path / "skillfish-gaming-mode"
    assert "not installed" in dash.localized(dash.launch_app([str(app)]), "en")["error"]
    app.write_text("#!/bin/sh\n")
    app.chmod(0o755)
    assert "Nobody" in dash.launch_app([str(app)])["error"] and not ran
    session["DISPLAY"] = ":1"
    monkeypatch.setattr(dash.steamconf, "launcher_open", lambda which: True)
    assert "Steam" in dash.launch_app([str(app)])["error"] and not ran
    monkeypatch.setattr(dash.steamconf, "launcher_open", lambda which: False)
    assert dash.launch_app([str(app)]) == {"ok": True}
    assert "DISPLAY=:1" in ran[0] and "--setenv=DISPLAY" in ran[0] and ran[0][-1] == str(app)
    said.returncode, said.stderr = 1, "Failed to start\n"
    assert dash.launch_app([str(app)]) == {"ok": False, "error": "Failed to start"}


def test_leaving_a_network_says_what_zerotier_said(dash, monkeypatch):
    for answer, ok in (("200 leave OK", True), ("", False), ("zerotier-cli: no connection", False)):
        monkeypatch.setattr(dash, "_zt", lambda args, a=answer: a)
        assert dash.zt_leave("0123456789abcdef")["ok"] is ok
    assert dash.zt_leave("x")["ok"] is False


def test_a_calibration_that_is_not_running_is_not_undone(dash, monkeypatch):
    monkeypatch.setattr(dash, "calibra_in_corso", lambda: False)
    monkeypatch.setattr(dash.subprocess, "run", lambda *a, **k: pytest.fail("the old curve came back"))
    assert dash.calibra_ferma()["ok"]
