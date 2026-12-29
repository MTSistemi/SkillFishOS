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
from http.server import ThreadingHTTPServer

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DAEMON = ROOT / "apps" / "dashboard" / "skillfish-dashboardd"
WEB = ROOT / "apps" / "dashboard" / "web"
ME = pwd.getpwuid(os.getuid()).pw_name


@pytest.fixture()
def dash(tmp_path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader("dashboardd", str(DAEMON))
    spec = importlib.util.spec_from_loader("dashboardd", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    for name in ("CONF", "SECRET_F", "REVOKED_F"):
        monkeypatch.setattr(m, name, str(tmp_path / os.path.basename(getattr(m, name))))
    monkeypatch.setattr(m, "JOB_DIR", str(tmp_path / "jobs"))
    monkeypatch.setattr(m, "I18N_DIR", str(ROOT / "system" / "usr" / "share" / "skillfish" / "i18n"))
    monkeypatch.setattr(m, "WEB", str(WEB))
    monkeypatch.syspath_prepend(str(ROOT / "system" / "usr" / "share" / "skillfish"))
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
    import re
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
    assert dash.cc_profilo_applica("mine")["ok"]
    assert seen[0] == {"cmd": "apply-cpu", "mhz": 3800, "scale": -16, "temp": 90}
    assert seen[1]["curva"] == [[30, 20], [80, 100]]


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


def test_logging_out_closes_the_session(server, dash):
    cookie = "sfdash=" + dash.make_token(ME)
    assert ask(server, "GET", "/api/me", Cookie=cookie)[0] == 200
    ask(server, "POST", "/api/logout", Cookie=cookie)
    assert ask(server, "GET", "/api/me", Cookie=cookie)[0] == 401


def test_no_page_escapes_the_web_folder(server, dash):
    for p in ("/static/../skillfish-dashboardd", "/static/%2e%2e/skillfish-dashboardd", "/static//etc/passwd"):
        assert ask(server, "GET", p, Cookie="sfdash=" + dash.make_token(ME))[0] in (403, 404), p


def test_the_heat_rule_reads_the_chips_itself(dash, tmp_path):
    for i, (chip, value) in enumerate((("nvme", "99000"), ("k10temp", "61500"), ("amdgpu", "72000"), ("k10temp", "bad"))):
        d = tmp_path / ("hwmon%d" % i)
        d.mkdir()
        (d / "name").write_text(chip + "\n")
        (d / "temp1_input").write_text(value)
    assert dash.hottest(str(tmp_path)) == 72.0
    assert dash.hottest(str(tmp_path / "none")) == 0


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
