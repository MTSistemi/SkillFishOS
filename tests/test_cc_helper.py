"""skillfish-cc-helper without root and without a board: what it refuses, in
which language, and what it undoes when the window that asked goes away."""
import importlib.machinery
import importlib.util
import io
import json
import os
import pathlib
import re
import stat
import subprocess
import sys
import threading
import time
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HELPER = ROOT / "apps" / "control-center" / "skillfish-cc-helper"
EFI = ROOT / "system" / "usr" / "local" / "bin" / "skillfish-coreunlock-efi"
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
sys.path.append(str(ROOT / "system/usr/share/skillfish"))       # studio_user, as the helper finds it


@pytest.fixture()
def helper(monkeypatch):
    loader = importlib.machinery.SourceFileLoader("cc_helper", str(HELPER))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("cc_helper", loader))
    loader.exec_module(mod)
    mod.calls = []

    def sh(cmd, timeout=30, *a, **k):
        mod.calls.append(cmd)
        return types.SimpleNamespace(returncode=mod.codes.get(cmd, 0), stdout="", stderr="")
    mod.codes = {}
    monkeypatch.setattr(mod, "sh", sh)
    monkeypatch.setattr(mod, "_log", lambda msg: None)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    return mod


IS_BC250 = "/usr/local/bin/skillfish-is-bc250"


def test_a_refusal_carries_both_languages(helper):
    r = helper.handle({"cmd": "no-such-command"})
    assert r["ok"] is False
    assert r["err"] == "unknown command" and r["err_it"] == "comando sconosciuto"
    assert json.loads(json.dumps(r)) == r


def test_without_sysbench_nothing_is_applied(helper, monkeypatch):
    monkeypatch.setattr(helper.shutil, "which", lambda name: None)
    monkeypatch.setattr(helper, "apply_cpu", lambda *a, **k: pytest.fail("applied"))
    for cmd in ("test-cpu", "suggest-uv", "bench-cpu"):
        r = helper.handle({"cmd": cmd, "mhz": 3900, "scale": -24, "temp": 85})
        assert r["ok"] is False and "sysbench" in r["err"], cmd


def test_a_refusal_keeps_the_values_apart(helper):
    r = helper.gov_set({"curva": [[350, 700], [2000, 2000]]})
    assert r["err"] == "2000 mV is outside 700-1129"
    assert r["err_it"] == "2000 mV fuori dai limiti 700-1129"
    assert r["msg_en"] % tuple(r["msg_valori"]) == r["err"]


def test_every_refusal_has_an_english_sentence():
    """A dictionary with an Italian "err" in it is what the other languages saw."""
    text = HELPER.read_text(encoding="utf-8")
    for word in ("manca ", "non valid", "mancante", "sconosciut", "fallit", "applicazione"):
        for field in ('"err": "', '"errore": "'):
            assert field + word not in text


def test_a_leftover_trial_is_told_apart_by_a_code(helper, monkeypatch, tmp_path):
    trial = tmp_path / "gov-prova.json"
    trial.write_text("{}")
    monkeypatch.setattr(helper, "GOV_PROVA", str(trial))
    curve = {"curva": [[350, 700], [2000, 1000]], "freq_max": 2000}
    assert helper.gov_prova(curve)["codice"] == "prova"
    assert trial.exists()


def test_a_trial_nobody_follows_does_not_stop_the_next_one(helper, monkeypatch, tmp_path):
    trial = tmp_path / "gov-prova.json"
    monkeypatch.setattr(helper, "GOV_PROVA", str(trial))
    now = helper.time.time()
    for started, running in ((now - 20, True), (now - 600, False), (now + 600, False)):
        trial.write_text(json.dumps({"candidata": {}, "da": started}))
        assert helper._prova_in_corso() is running
        assert trial.exists() is running
    assert helper._prova_in_corso() is False


def test_a_refused_trial_is_not_undone_when_the_window_closes(helper, monkeypatch, tmp_path):
    trial = tmp_path / "gov-prova.json"
    trial.write_text("{}")
    monkeypatch.setattr(helper, "GOV_PROVA", str(trial))
    monkeypatch.setattr(helper, "gov_annulla", lambda: pytest.fail("it belongs to another window"))
    talk(helper, monkeypatch, WATCH, {"cmd": "gov-prova", "conf": {"curva": [[350, 700], [2000, 1000]], "freq_max": 2000}})
    assert trial.exists()


def test_the_core_unlock_is_refused_on_a_pc(helper):
    helper.codes[IS_BC250] = 1
    assert helper.core_unlock_get()["supportato"] is False
    assert helper.core_unlock_set(True)["err"] == "only on a BC-250"
    assert helper.coreunlock_efi_get() == {"ok": True, "supportato": False}
    assert helper.coreunlock_efi_set(True)["ok"] is False
    assert not any("installa" in c for c in helper.calls)


def test_the_efi_program_is_not_installed_on_a_pc(tmp_path):
    fake = tmp_path / "bin"
    fake.mkdir()
    script = tmp_path / "efi"
    # the check calls its helper by full path: point it at a machine that says no
    script.write_text(EFI.read_text(encoding="utf-8").replace("/usr/local/bin/skillfish-is-bc250", str(fake / "is-bc250"))
                      .replace("ESP=/boot/efi", "ESP=%s" % tmp_path))
    (tmp_path / "EFI").mkdir()
    for name, body in (("is-bc250", "exit 1"), ("efibootmgr", "echo called >> %s/log" % tmp_path)):
        (fake / name).write_text("#!/bin/sh\n%s\n" % body)
        (fake / name).chmod(0o755)
    env = dict(os.environ, PATH="%s:%s" % (fake, os.environ["PATH"]))
    for action in ("installa", "prova"):
        r = subprocess.run(["sh", str(script), action], capture_output=True, text=True, env=env)
        assert r.returncode == 1 and "BC-250" in r.stderr
    assert not (tmp_path / "log").exists()
    assert not (tmp_path / "EFI" / "SKILLFISHOS").exists()


def cores(smt, refuse=()):
    """Two cores, two threads each, everything off but cpu0."""
    return {"ok": True, "nproc": 1, "smt": smt, "cores": [
        {"core": 0, "online": True, "removable": False,
         "cpus": [{"cpu": 0, "online": True, "removable": False}, {"cpu": 1, "online": False, "removable": True}]},
        {"core": 1, "online": False, "removable": True,
         "cpus": [{"cpu": 2, "online": False, "removable": True}, {"cpu": 3, "online": False, "removable": True}]}]}


@pytest.mark.parametrize("smt, written", [("on", [1, 2, 3]), ("off", [2]), ("forceoff", [2])])
def test_with_smt_off_the_second_threads_are_left_alone(helper, monkeypatch, smt, written):
    done = []
    monkeypatch.setattr(helper, "cpu_cores_get", lambda: cores(smt))
    monkeypatch.setattr(helper, "_wr", lambda p, d: done.append((int(p.split("/cpu")[2].split("/")[0]), d)))
    r = helper.cpu_cores_set([{"core": 0, "online": True}, {"core": 1, "online": True}])
    assert r["ok"] and done == [(n, "1") for n in written]


def test_a_thread_the_kernel_refuses_does_not_stop_the_others(helper, monkeypatch):
    done = []

    def write(path, data):
        if "/cpu1/" in path:
            raise OSError("Operation not permitted")
        done.append(path)
    monkeypatch.setattr(helper, "cpu_cores_get", lambda: cores("on"))
    monkeypatch.setattr(helper, "_wr", write)
    r = helper.cpu_cores_set([{"core": 0, "online": True}, {"core": 1, "online": True}])
    assert r["ok"] is False and r["err"] == "the kernel refused threads 1"
    assert len(done) == 2


UNIT = "skillfish-unsloth.service"


def test_taking_the_engine_off_the_network_restarts_it(helper, monkeypatch, tmp_path):
    monkeypatch.setattr(helper, "UNSLOTH_DEFAULT", str(tmp_path / "unsloth"))
    assert helper.unsloth_conf_set(False, 2)["bind"] == "127.0.0.1"
    assert "systemctl restart " + UNIT in helper.calls


def test_a_failed_restart_is_not_reported_as_applied(helper, monkeypatch, tmp_path):
    monkeypatch.setattr(helper, "UNSLOTH_DEFAULT", str(tmp_path / "unsloth"))
    helper.codes["systemctl restart " + UNIT] = 1
    r = helper.unsloth_conf_set(False, 2)
    assert r["ok"] is False and "did not restart" in r["err"]


def test_an_engine_that_is_off_is_not_started(helper, monkeypatch, tmp_path):
    monkeypatch.setattr(helper, "UNSLOTH_DEFAULT", str(tmp_path / "unsloth"))
    helper.codes["systemctl is-active " + UNIT] = 3
    assert helper.unsloth_conf_set(True, 2)["ok"]
    assert "systemctl restart " + UNIT not in helper.calls


def test_the_lines_written_by_hand_survive_the_network_setting(helper, monkeypatch, tmp_path):
    conf = tmp_path / "unsloth"
    conf.write_text("# mine\nUNSLOTH_BIND=0.0.0.0\nUNSLOTH_PORT=9000\nLLAMA_ARG_CACHE_TYPE_K=f16\n")
    monkeypatch.setattr(helper, "UNSLOTH_DEFAULT", str(conf))
    for _ in range(2):
        helper.unsloth_conf_set(False, 2)
    lines = [x for x in conf.read_text().splitlines() if not x.startswith("#")]
    assert lines == ["UNSLOTH_BIND=127.0.0.1", "UNSLOTH_PARALLEL=2", "UNSLOTH_PORT=9000", "LLAMA_ARG_CACHE_TYPE_K=f16"]


# ---------------------------------------------------------------- CPU overclock --
@pytest.fixture()
def overclock(helper, monkeypatch, tmp_path):
    """The backend is a stand-in that writes down what the next boot would apply
    at the moment the value goes in, which is when a board hangs."""
    conf = tmp_path / "oc.conf"
    conf.write_text("[overclock]\nfrequency = 3700\nscale = -10\nmax_temperature = 90\n")
    (tmp_path / "bc250_apply.py").write_text("")
    for k, v in {"OC_CONF": conf, "OC_PROVA": tmp_path / "trial.conf", "OC_DIR": tmp_path}.items():
        monkeypatch.setattr(helper, k, str(v))
    helper.at_risk, helper.rc = [], 0

    def sh(cmd, *a, **k):
        if "--apply" in cmd:
            assert cmd.endswith(helper.OC_PROVA)
            helper.at_risk.append(conf.read_text())
        return types.SimpleNamespace(returncode=helper.rc, stdout="", stderr="refused")
    monkeypatch.setattr(helper, "sh", sh)
    helper.conf = conf
    return helper


def test_a_value_that_hangs_the_board_is_not_there_at_the_next_boot(overclock):
    assert overclock.apply_cpu(4000, -20, 90)
    assert "frequency = 3700" in overclock.at_risk[0] and "frequency = 4000" in overclock.conf.read_text()


def test_a_refused_value_and_a_trial_leave_the_file_alone(overclock):
    assert overclock.cpu_volatile(4000, -20, 90)["ok"]
    overclock.rc = 1
    assert not overclock.apply_cpu(4100, -20, 90)
    assert "frequency = 3700" in overclock.conf.read_text()


def talk(helper, monkeypatch, *commands):
    """Send the commands and then close the pipe, as a window that dies does."""
    applied = []
    monkeypatch.setattr(helper, "_cpu_conf", lambda: {"frequency": 3700, "scale": -10, "max_temperature": 90})
    monkeypatch.setattr(helper, "apply_cpu", lambda *a: applied.append(a) or True)
    monkeypatch.setattr(helper, "cpu_volatile", lambda *a: {"ok": True})
    monkeypatch.setattr(helper, "apply_cpu_esito", lambda *a: (True, None))
    monkeypatch.setattr(helper, "_esito_cpu", lambda ok, why: {"ok": ok})
    monkeypatch.setattr(sys, "argv", ["skillfish-cc-helper"])
    monkeypatch.setattr(sys, "stdin", io.StringIO("".join(json.dumps(c) + "\n" for c in commands)))
    monkeypatch.setattr(sys, "stdout", io.StringIO())
    helper.main()
    return applied


WATCH = {"cmd": "sorveglia-prove"}
STEP = {"cmd": "cpu-volatile", "mhz": 4000, "scale": -36, "temp": 90}


def test_a_window_that_dies_during_a_cpu_test_leaves_the_applied_values(helper, monkeypatch):
    assert talk(helper, monkeypatch, WATCH, STEP) == [(3700, -10, 90)]


def test_a_test_that_ended_well_is_not_undone(helper, monkeypatch):
    apply = {"cmd": "apply-cpu", "mhz": 4000, "scale": -36, "temp": 90}
    assert talk(helper, monkeypatch, WATCH, STEP, apply) == []


def test_the_remote_manager_keeps_its_step_between_two_calls(helper, monkeypatch):
    """It starts the helper once per command: leaving must not undo anything."""
    assert talk(helper, monkeypatch, STEP) == []


def test_a_curve_on_trial_goes_away_with_the_window(helper, monkeypatch, tmp_path):
    trial = tmp_path / "gov-prova.json"
    undone = []
    monkeypatch.setattr(helper, "GOV_PROVA", str(trial))
    monkeypatch.setattr(helper, "gov_prova", lambda c: trial.write_text("{}") and {"ok": True, "conf": c})
    monkeypatch.setattr(helper, "gov_annulla", lambda: undone.append(1))
    talk(helper, monkeypatch, WATCH, {"cmd": "gov-prova", "conf": {}})
    assert undone == [1]


def test_the_scripts_stay_executable_text():
    assert EFI.read_bytes().startswith(b"#!/bin/sh\n") and b"\r" not in EFI.read_bytes()
    assert b"\r" not in HELPER.read_bytes()
    assert stat.S_ISREG(HELPER.stat().st_mode)


def test_turning_the_core_unlock_off_reaches_the_firmware(helper, monkeypatch, tmp_path):
    tool, asked = tmp_path / "efi", []
    tool.write_text("")
    for k in ("SEGNAPOSTO_CORE", "CORE_EFI_NO"):
        monkeypatch.setattr(helper, k, str(tmp_path / k))
    (tmp_path / "SEGNAPOSTO_CORE").write_text("")
    monkeypatch.setattr(helper, "COREUNLOCK_EFI", str(tool))
    monkeypatch.setattr(helper, "e_bc250", lambda: True)
    rc = types.SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(helper, "sh", lambda c, t=0: asked.append(c) or rc)
    assert helper.core_unlock_set(False)["ok"] and str(tool) + " togli" in asked
    assert not (tmp_path / "SEGNAPOSTO_CORE").exists() and not (tmp_path / "CORE_EFI_NO").exists()
    # off by hand, that one alone: the next update of skillfish-base looks at this file
    assert helper.coreunlock_efi_set(False)["ok"] and (tmp_path / "CORE_EFI_NO").exists()
    assert helper.coreunlock_efi_set(True)["ok"] and not (tmp_path / "CORE_EFI_NO").exists()
    rc.returncode, rc.stderr = 1, "no efivars"
    assert helper.core_unlock_set(False) == {"ok": False, "err": "no efivars"}


def test_the_release_check_knows_every_command():
    """Without an entry there the check fails on the board, on the day of the release."""
    src = (ROOT / "apps/control-center/skillfish-cc-helper").read_text(encoding="utf-8")
    known = (ROOT / "tests/release/suite/coverage.py").read_text(encoding="utf-8")
    table = known[known.index("CC_COMMANDS = {"):]
    table = table[:table.index("\n}\n")]
    commands = set(re.findall(r'^\s+if c == "([a-z0-9-]+)":', src, re.M))
    assert commands and not [c for c in commands if '"%s":' % c not in table]


def test_the_new_studio_password_is_sent_once(helper, monkeypatch):
    """The raw output of the command holds it too: a second copy for nobody."""
    said = {"text": "New password for 'unsloth': PulpBalconyThrong\n"}
    monkeypatch.setattr(helper, "_unsloth_utente", lambda: "someone")
    monkeypatch.setattr(helper.pwd, "getpwnam", lambda u: types.SimpleNamespace(pw_dir="/home/someone"))
    monkeypatch.setattr(helper.os, "access", lambda p, m: True)
    monkeypatch.setattr(helper, "_studio_nuova_chiave", lambda p: ("", "no key"))
    monkeypatch.setattr(helper.subprocess, "run", lambda *a, **k: types.SimpleNamespace(
        returncode=0, stdout=said["text"], stderr=""))
    r = helper.unsloth_password_reset()
    assert r["password"] == "PulpBalconyThrong"
    assert json.dumps(r).count("PulpBalconyThrong") == 1
    # not readable: then the window needs the output, or nobody gets in again
    said["text"] = "The password is now PulpBalconyThrong\n"
    r = helper.unsloth_password_reset()
    assert r["password"] == "" and "PulpBalconyThrong" in r["uscita"]


def test_a_password_refused_by_studio_is_not_repeated(helper, monkeypatch):
    import urllib.error
    import urllib.request
    chosen = 'caffè"corto' + "x" * 20

    def urlopen(req, timeout=0):
        if req.full_url.endswith("/login"):
            return io.BytesIO(b'{"access_token": "t"}')
        body = json.dumps({"detail": "too weak", "input": json.loads(req.data)}).encode()
        raise urllib.error.HTTPError(req.full_url, 422, "no", {}, io.BytesIO(body))
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    import studio_user
    monkeypatch.setattr(helper, "_unsloth_utente", lambda: "")
    monkeypatch.setattr(studio_user, "listener_uid", lambda port: 0)
    it, en, values = helper._studio_cambia_password("OldOneGenerated", chosen)
    text = en % values
    assert "422" in text and "too weak" in text and "***" in text
    assert "corto" not in text and "OldOneGenerated" not in text


def test_the_password_goes_to_studio_and_to_nobody_else(helper, monkeypatch, tmp_path):
    import urllib.request
    import studio_user
    sent = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=0: sent.append(req.full_url) or io.BytesIO(b"{}"))
    monkeypatch.setattr(helper, "_unsloth_utente", lambda: "ann")
    monkeypatch.setattr(helper.pwd, "getpwnam", lambda u: types.SimpleNamespace(pw_uid=1000))
    monkeypatch.setattr(studio_user, "SETTINGS", str(tmp_path / "settings"))
    (tmp_path / "settings").write_text("UNSLOTH_BIND=0.0.0.0\n#UNSLOTH_PORT=1\nUNSLOTH_PORT='9000'\n")
    for who in (1001, None):            # another account, or nobody yet
        monkeypatch.setattr(studio_user, "listener_uid", lambda port, who=who: who)
        with pytest.raises(OSError):
            helper._studio_call("/api/auth/login", {"password": "secret"})
    assert not sent
    monkeypatch.setattr(studio_user, "listener_uid", lambda port: 1000)
    helper._studio_call("/api/auth/login", {"password": "secret"})
    assert sent == ["http://127.0.0.1:9000/api/auth/login"]


def test_who_listens_on_a_port(helper):
    import socket
    import studio_user
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen(1)
        port = s.getsockname()[1]
        assert studio_user.listener_uid(port) == os.getuid()
    assert studio_user.listener_uid(port) is None


def test_a_window_that_is_gone_ends_the_helper(helper, monkeypatch):
    class Gone(io.StringIO):
        def write(self, s):
            if "ready" not in s:
                raise BrokenPipeError()
            return len(s)
    undone = []
    monkeypatch.setattr(helper, "rimetti_prove", lambda: undone.append(1))
    monkeypatch.setattr(helper.sys, "argv", ["skillfish-cc-helper"])
    monkeypatch.setattr(helper.sys, "stdin", io.StringIO('{"cmd": "none"}\n{"cmd": "none"}\n'))
    monkeypatch.setattr(helper.sys, "stdout", Gone())
    helper.main()
    assert undone == [1]


def test_limits_the_governor_would_ignore_are_refused(helper, monkeypatch):
    """Out of order or too high, the governor runs the shipped ones and says
    nothing: the panel went on showing 210 W."""
    loader = importlib.machinery.SourceFileLoader("vf_governor", str(ROOT / "packages/skillfish-vf-governor/usr/bin/skillfish-vf-governor"))
    gov = importlib.util.module_from_spec(importlib.util.spec_from_loader("vf_governor", loader))
    loader.exec_module(gov)
    assert helper.GRADI_ROTTURA_MAX == gov.GRADI_ROTTURA_MASSIMI and helper.WATT_ROTTURA == gov.PREDEFINITA["watt_rottura"]
    base = json.loads((ROOT / "packages/skillfish-vf-governor/etc/skillfish-vf-governor.json").read_text())
    monkeypatch.setattr(helper, "gov_leggi", lambda *a: dict(base))
    for wrong in ({"watt_max": 210}, {"watt_ok": 190}, {"watt_ok": 180}, {"gradi_rottura": 98}):
        assert helper.gov_valida(dict(base, **wrong))[0] is None, wrong
    assert helper.gov_valida(dict(base, watt_max=200))[0]["watt_max"] == 200
    # an old file with such a value does not stop a new curve
    base["watt_max"] = 210
    assert helper.gov_valida(dict(base, freq_max=1900))[0]["freq_max"] == 1900


# --- the governor: a reload when it is enough, a restart when it is not --------

CURVE = [[350, 700], [1500, 850], [2100, 1050]]


@pytest.fixture
def governor(helper, monkeypatch, tmp_path):
    """A governor in the other process: it answers a reload by counting it."""
    state, conf = tmp_path / "state", tmp_path / "conf.json"
    beat = tmp_path / "beat"
    beat.write_text("1 350 2100 50 30 0\n")
    g = types.SimpleNamespace(pid=4242, answers=True, restarts=0, read=[], state=state, conf=conf,
                              late=0, starts=True, reads_as=None, running=CURVE, active=True)

    def write(n, curve=CURVE):
        state.write_text(json.dumps({"pid": 4242, "ricariche": n, "curva": curve}))

    def sh(cmd, timeout=30, *a, **k):
        helper.calls.append(cmd)
        if cmd.startswith("systemctl reload") and g.answers:
            g.read.append(json.loads(conf.read_text())["freq_max"])
            write(len(g.read))
            beat.write_text("%s 350 2100 50 30 0\n" % time.time())
        out = str(g.pid) + "\n" if "MainPID" in cmd else ""
        if cmd.startswith("systemctl stop"):
            g.active = False
        rc = 3 if "is-active" in cmd and not g.active else 0
        return types.SimpleNamespace(returncode=rc, stdout=out, stderr="")

    def boot():
        """What the governor does after systemctl start has already returned."""
        if g.late:
            time.sleep(g.late)
        c = json.loads(conf.read_text())
        g.read.append(c["freq_max"])
        g.running = c["curva"]
        write(0, g.reads_as or c["curva"])
        beat.write_text("%s 350 2100 50 30 0\n" % time.time())

    def restart():
        g.restarts += 1
        g.pid = 4242
        state.unlink(missing_ok=True)
        if not g.starts:
            return True
        t = threading.Thread(target=boot, daemon=True)
        t.start()
        if not g.late:
            t.join()
        return True
    conf.write_text(json.dumps({"curva": CURVE, "freq_min": 350, "freq_max": 2100}))
    write(0)
    monkeypatch.setattr(helper, "sh", sh)
    monkeypatch.setattr(helper, "gov_riavvia", restart)
    monkeypatch.setattr(helper, "GOV_STATO", str(state))
    monkeypatch.setattr(helper, "GOV_BATTITO", str(beat))
    for name, seconds in (("_gov_letta", 2), ("_gov_batte", 2)):
        real = getattr(helper, name)
        monkeypatch.setattr(helper, name, lambda x, real=real, seconds=seconds: real(x, seconds))
    monkeypatch.setattr(helper, "GOV_PROVA", str(tmp_path / "trial.json"))
    monkeypatch.setattr(helper, "GOV_BUONO", str(tmp_path / "good.json"))

    def save(c, path=str(conf)):
        pathlib.Path(path).write_text(json.dumps(c))
    monkeypatch.setattr(helper, "gov_scrivi", save)
    monkeypatch.setattr(helper, "gov_leggi", lambda *a: json.loads(conf.read_text()))
    return g


def test_a_new_limit_is_a_reload(helper, governor):
    r = helper.gov_set({"curva": CURVE, "freq_min": 350, "freq_max": 1800})
    assert r["ok"] is True, r
    assert governor.restarts == 0 and governor.read == [1800]


def test_a_new_curve_is_a_restart(helper, governor):
    r = helper.gov_set({"curva": CURVE[:-1] + [[2100, 1040]], "freq_min": 350, "freq_max": 2100})
    assert r["ok"] is True, r
    assert governor.restarts == 1 and not any("reload" in c for c in helper.calls)


@pytest.mark.parametrize("trouble", ["no file", "another pid", "no answer", "broken file"])
def test_a_governor_that_does_not_answer_is_restarted(helper, governor, trouble):
    if trouble == "no file":              # an older governor, or a stopped one
        governor.state.unlink()
    elif trouble == "another pid":
        governor.pid = 77
    elif trouble == "broken file":
        governor.state.write_text('{"pid": 4242}')
    else:
        governor.answers = False
    assert helper.gov_set({"curva": CURVE, "freq_min": 350, "freq_max": 1800})["ok"] is True
    assert governor.restarts == 1


def test_a_trial_is_read_before_the_good_one_goes_back(helper, governor):
    assert helper.gov_prova({"curva": CURVE, "freq_min": 350, "freq_max": 1900})["ok"] is True
    assert governor.read == [1900]
    assert json.loads(governor.conf.read_text())["freq_max"] == 2100
    assert helper.gov_annulla()["ok"] is True
    assert governor.read == [1900, 2100] and governor.restarts == 0


# --- a curve on trial -----------------------------------------------------------

NEW = CURVE[:-1] + [[2100, 1040]]


def test_the_curve_on_trial_is_the_one_that_runs(helper, governor):
    # systemctl start returns before the governor has read its file: until 26.12.7 the
    # good curve was already back by then, and "Keep" saved one that had never run
    governor.late = 0.5
    r = helper.gov_prova({"curva": NEW, "freq_min": 350, "freq_max": 2100})
    assert r["ok"] is True, r
    assert governor.running == NEW
    assert json.loads(governor.conf.read_text())["curva"] == CURVE
    assert helper.gov_conferma()["ok"] is True
    assert json.loads(governor.conf.read_text())["curva"] == NEW


@pytest.mark.parametrize("trouble", ["another curve", "no heartbeat"])
def test_a_curve_the_governor_did_not_take_is_not_on_trial(helper, governor, monkeypatch, trouble):
    if trouble == "another curve":
        governor.reads_as = [[350, 700], [2000, 1000]]
    else:
        monkeypatch.setattr(helper, "_gov_batte", lambda _before: False)
    r = helper.gov_prova({"curva": NEW, "freq_min": 350, "freq_max": 2100})
    assert r["ok"] is False and "did not take" in r["err"]
    assert not os.path.exists(helper.GOV_PROVA)
    assert json.loads(governor.conf.read_text())["curva"] == CURVE
    assert governor.running == CURVE


def test_the_good_curve_goes_back_on_the_disk_whatever_happens(helper, governor, monkeypatch):
    monkeypatch.setattr(helper, "gov_applica", lambda c: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        helper.gov_prova({"curva": NEW, "freq_min": 350, "freq_max": 2100})
    assert json.loads(governor.conf.read_text())["curva"] == CURVE


def test_a_governor_that_was_off_is_off_again_after_a_trial(helper, governor):
    governor.active, governor.pid = False, 0
    assert helper.gov_prova({"curva": NEW, "freq_min": 350, "freq_max": 2100})["ok"] is True
    governor.active = True
    helper.calls.clear()
    assert helper.gov_annulla()["ok"] is True
    assert "systemctl stop skillfish-vf-governor" in " ".join(helper.calls) and not governor.active
    assert governor.restarts == 1


def test_the_governor_is_not_switched_on_where_it_can_do_nothing(helper, governor, monkeypatch, tmp_path):
    monkeypatch.setattr(helper, "NODO_SMU", str(tmp_path / "missing"))
    r = helper.gov_attiva(True)
    assert r["ok"] is False and "this kernel" in r["err"]
    assert not any("enable" in c for c in helper.calls)
