"""The Control Center window, offscreen: what a page shows and what it asks the
helper to do. No root, no board: the helper is a stand-in that answers."""
import importlib
import importlib.machinery
import importlib.util
import io
import json
import os
import pathlib
import sys
import tarfile
import threading
import time
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "control-center"
SHARE = ROOT / "system" / "usr" / "share" / "skillfish"
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
pytest.importorskip("PyQt6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for folder in (str(APP), str(SHARE)):
    if folder not in sys.path:
        sys.path.append(folder)

from PyQt6.QtWidgets import QApplication, QMessageBox          # noqa: E402

from sfcc import common, helper as cc_helper, window as cc_window                      # noqa: E402

app = QApplication.instance() or QApplication([])


class FakeHelper:
    def __init__(self, answers=None):
        self.asked, self.answers = [], answers or {}
        self.lock = threading.Lock()

    def attivo(self):
        return True

    def cmd(self, insisti=True, **kw):
        self.asked.append(kw)
        r = self.answers.get(kw["cmd"], {"ok": True})
        return dict(r(kw) if callable(r) else r)

    def chiudi(self):
        pass

    def names(self):
        return [a["cmd"] for a in self.asked]


def spin(until, seconds=10):
    end = time.monotonic() + seconds
    while not until() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert until()


@pytest.fixture()
def window(monkeypatch, tmp_path):
    """Build a window: window(page, bc250=True, answers={...})."""
    made = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    # what is out of place on the machine of the tests is not our business
    monkeypatch.setattr(module("status").health, "findings", lambda: [])

    def build(page="stato", bc250=True, answers=None, **kw):
        monkeypatch.setattr(cc_window, "e_bc250", lambda: bc250)
        w = cc_window.Finestra("console", **kw)
        w.demone = FakeHelper(answers)
        for p in w.pagine.values():
            p.demone = w.demone
        w.mostra(page)
        made.append(w)
        return w
    yield build
    for w in made:
        w.close()
        w.deleteLater()
    spin(lambda: not cc_helper.lavori_in_corso())


def module(name):
    return importlib.import_module("sfcc.pages." + name)


# ------------------------------------------------------- talking to the helper --
REFUSAL = {"ok": False, "err": "2000 mV is outside 700-1129", "err_it": "2000 mV fuori dai limiti 700-1129",
           "msg_campo": "err", "msg_en": "%d mV is outside %d-%d", "msg_valori": [2000, 700, 1129]}


@pytest.mark.parametrize("lang, table, expected", [
    ("it", {}, "2000 mV fuori dai limiti 700-1129"),
    ("en", {}, "2000 mV is outside 700-1129"),
    ("de", {"%d mV is outside %d-%d": "%d mV liegt nicht in %d-%d"}, "2000 mV liegt nicht in 700-1129"),
    ("de", {"%d mV is outside %d-%d": "a broken translation %d"}, "2000 mV is outside 700-1129"),
])
def test_a_refusal_is_shown_in_the_language_of_the_window(monkeypatch, lang, table, expected):
    monkeypatch.setattr(cc_helper, "LANG", lang)
    monkeypatch.setattr(cc_helper, "_TR", lambda en: table.get(en, en))
    assert cc_helper.nella_lingua(dict(REFUSAL))["err"] == expected


class Pipe:
    """The helper process, as far as Demone can tell."""

    def __init__(self, replies):
        self.replies, self.sent = list(replies), []
        self.stdin = self.stdout = self

    def poll(self):
        return None

    def write(self, text):
        self.sent.append(json.loads(text))

    def flush(self):
        pass

    def readline(self):
        return self.replies.pop(0) if self.replies else ""


def test_a_password_refused_once_is_asked_again_at_the_next_click(monkeypatch):
    started = []

    def popen(*a, **k):
        started.append(1)
        return Pipe([] if len(started) == 1 else ['{"ready": true}\n', '{"ok": true}\n', '{"ok": true, "n": 7}\n'])
    monkeypatch.setattr(cc_helper.subprocess, "Popen", popen)
    d = cc_helper.Demone()
    assert d.cmd(cmd="x")["annullato"]
    # what nobody asked for does not bring the dialog back
    assert d.cmd(insisti=False, cmd="x")["annullato"] and len(started) == 1
    assert d.cmd(cmd="x")["n"] == 7
    assert [s["cmd"] for s in d.p.sent] == ["sorveglia-prove", "x"]


def test_a_click_during_a_long_command_does_not_freeze_the_window():
    d = cc_helper.Demone()
    d.attesa_finestra = 0.05
    with d.lock:
        t0 = time.monotonic()
        r = d.cmd(cmd="x")
    assert r["occupato"] and time.monotonic() - t0 < 1


# ----------------------------------------------------------------- readings --
def test_the_cpu_temperature_is_found_on_an_intel_too(monkeypatch):
    chips = {"coretemp": 51000}
    monkeypatch.setattr(common, "hwmon_valore", lambda chip, v: chips.get(chip))
    assert common.gradi_cpu() == 51000
    chips["k10temp"] = 62000
    assert common.gradi_cpu() == 62000


def test_the_fan_speed_comes_from_the_service_file():
    state = {"sensori": [{"type": "temp", "value": 50}, {"type": "fan", "value": 0}, {"type": "fan", "value": 1244}]}
    assert common.giri_ventola(state) == 1244


# ----------------------------------------------------------- the PC and the board --
def test_a_pc_is_not_shown_the_controls_of_the_board(window):
    w = window("tuner", bc250=False)
    t = w.pagine["tuner"]
    assert t.curva.isHidden() and t.interruttore.isHidden()
    texts = [b.text() for b in t.findChildren(type(t.b_applica))]
    assert "CU" not in texts and "VRAM" not in texts and "CPU" in texts
    w.mostra("stato")
    assert w.pagine["stato"].c_cu.parent() is None


def test_the_board_has_all_of_them(window):
    w = window("tuner")
    t = w.pagine["tuner"]
    assert not t.curva.isHidden()
    assert {"CPU", "CU", "VRAM", "Test"} <= {b.text() for b in t.findChildren(type(t.b_applica))}


# --------------------------------------------------------------------- tuner --
def test_a_refused_password_does_not_leave_an_empty_panel(window):
    w = window("tuner", answers={"ping": {"ok": False, "annullato": True, "err": "no"}})
    t = w.pagine["tuner"]
    t._apri_pannello("vram", "VRAM", t._pan_vram)
    spin(lambda: w.et_toast.text() == "no")
    assert "vram" not in t.pannelli
    w.demone.answers["ping"] = {"ok": True}
    t._apri_pannello("vram", "VRAM", t._pan_vram)
    spin(lambda: "vram" in t.pannelli)


def test_the_curve_is_read_again_when_somebody_else_changed_it(window, monkeypatch, tmp_path):
    tuner = module("tuner")
    conf = tmp_path / "gov.json"
    conf.write_text(json.dumps({"curva": [[350, 700], [2100, 1050]], "freq_max": 2100}))
    monkeypatch.setattr(tuner, "GOV_CONF", str(conf))
    w = window("tuner")
    t = w.pagine["tuner"]
    assert t.tetto.value() == 2100
    w.mostra("console")
    assert w.focusWidget() is w.bottoni["console"]      # the outline of the keyboard is where the page is
    conf.write_text(json.dumps({"curva": [[350, 700], [2100, 1050]], "freq_max": 1850}))
    os.utime(conf, (1, 1))
    w.mostra("tuner")
    assert t.tetto.value() == 1850
    # but not over what is being edited
    t.tetto.setValue(1900)
    os.utime(conf, (2, 2))
    w.mostra("console")
    w.mostra("tuner")
    assert t.tetto.value() == 1900


def test_the_trial_of_another_window_is_left_alone(window):
    w = window("tuner", answers={"gov-prova": {"ok": False, "codice": "prova", "err": "a trial is already running"}})
    t = w.pagine["tuner"]
    t._applica()
    spin(lambda: "already running" in t.et_salva.text())
    assert "gov-annulla" not in w.demone.names()


def governor_defaults():
    loader = importlib.machinery.SourceFileLoader("vf_governor", str(ROOT / "packages/skillfish-vf-governor/usr/bin/skillfish-vf-governor"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("vf_governor", loader))
    loader.exec_module(m)
    return m


def test_a_key_missing_from_the_file_is_shown_as_the_governor_runs_it(window, monkeypatch, tmp_path):
    """The file we ship has no step and no confirmations: the panel showed 10 MHz
    and 1, the bottom of the scale, and Apply wrote them."""
    tuner = module("tuner")
    defaults = governor_defaults().PREDEFINITA
    assert tuner.AVANZATE == {k: defaults[k] for k in tuner.AVANZATE}
    shipped = json.loads((ROOT / "packages/skillfish-vf-governor/etc/skillfish-vf-governor.json").read_text())
    conf = tmp_path / "gov.json"
    conf.write_text(json.dumps(shipped))
    monkeypatch.setattr(tuner, "GOV_CONF", str(conf))
    w = window("tuner")
    t = w.pagine["tuner"]
    t._apri_pannello("avanzate", "x", t._pan_avanzate)
    t._applica_avanzate()
    sent = next(a["conf"] for a in w.demone.asked if a["cmd"] == "gov-set")
    assert {k: sent[k] for k in tuner.AVANZATE} == tuner.AVANZATE
    # the curve being edited keeps what another window wrote in the meantime
    t.tetto.setValue(1900)
    conf.write_text(json.dumps(dict(shipped, gradi_max=85)))
    t._applica_avanzate()
    assert t.tetto.value() == 1900
    assert t._conf_candidata()["gradi_max"] == 85 and t._conf_candidata()["freq_max"] == 1900


def test_a_panel_opened_again_shows_what_is_true_now(window, monkeypatch, tmp_path):
    tuner = module("tuner")
    conf = tmp_path / "gov.json"
    conf.write_text(json.dumps({"curva": [[350, 700], [2100, 1050]], "gradi_max": 88}))
    monkeypatch.setattr(tuner, "GOV_CONF", str(conf))
    t = window("tuner").pagine["tuner"]
    t._apri_pannello("avanzate", "x", t._pan_avanzate)
    first = t.pannelli["avanzate"]
    t.av["gradi_max"].setValue(80)
    t._apri_pannello("avanzate", "x", t._pan_avanzate)
    assert t.pannelli["avanzate"] is first and t.av["gradi_max"].value() == 80, "it is on the screen: left alone"
    first.hide()
    conf.write_text(json.dumps({"curva": [[350, 700], [2100, 1050]], "gradi_max": 85}))
    t._apri_pannello("avanzate", "x", t._pan_avanzate)
    assert t.av["gradi_max"].value() == 85


def test_an_old_heartbeat_is_not_a_reading(window, monkeypatch):
    tuner = module("tuner")
    beat = {"quando": time.time(), "mhz": 2100, "tetto": 2100, "gradi": 80, "watt": 150, "carico": 99}
    monkeypatch.setattr(tuner, "battito", lambda: dict(beat))
    monkeypatch.setattr(tuner, "hwmon_valore", lambda chip, item: 350000000 if item == "freq1_input" else None)
    t = window("tuner").pagine["tuner"]
    seen = []
    monkeypatch.setattr(t.curva, "aggiorna_vivo", lambda mhz, mv: seen.append(mhz))
    t.aggiorna()
    beat["quando"] -= 60
    t.aggiorna()
    assert seen == [2100, 350]


@pytest.mark.parametrize("when", ["refused", "stopped"])
def test_a_cpu_test_leaves_no_load_behind(monkeypatch, when):
    tuner = module("tuner")
    started = []

    class Load:
        returncode = None

        def poll(self):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def wait(self):
            return self.returncode

    def popen(*a, **k):
        started.append(Load())
        p._stop = True                  # Stop, before the thread says what it started
        return started[-1]

    monkeypatch.setattr(tuner.subprocess, "Popen", popen)
    answer = {"ok": False, "err": "another trial"} if when == "refused" else {"ok": True}
    p = tuner.ProvaCpu(FakeHelper({"cpu-volatile": answer}), [(3600, 0, 60)], 95)
    p.run()
    if when == "refused":
        assert not started and p.rifiuto["err"] == "another trial"
    else:
        assert started[0].returncode == -15


def test_a_refused_cpu_test_says_why(window):
    t = window("tuner").pagine["tuner"]
    t._apri_pannello("cpu", "CPU", t._pan_cpu)
    spin(lambda: "cpu" in t.pannelli)
    t._prova = module("tuner").ProvaCpu(t.demone, [], 95, t)
    t._prova.rifiuto = {"ok": False, "err": "another trial"}
    t._prova_fine = lambda best: t.et_cpu.setText("does not hold")
    t._prova_finita(None)
    assert t.et_cpu.text() == "another trial"


def test_a_switch_that_did_not_work_goes_back(window):
    t = window("tuner", answers={"core-unlock-set": {"ok": False, "err": "no"}, "cpu-smt": {"ok": False, "err": "no"},
                                 "core-unlock": {"ok": True, "supportato": True, "abilitato": False},
                                 "cpu-cores": {"ok": True, "smt": "on", "cores": []}}).pagine["tuner"]
    t._apri_pannello("core", "x", t._pan_core)
    spin(lambda: "core" in t.pannelli)
    t.core8.click()
    t.smt.click()
    assert not t.core8.isChecked() and t.smt.isChecked()


# ----------------------------------------------------------------------- fan --
def test_a_fan_test_that_did_not_run_says_nothing_about_the_fan(window):
    w = window("ventola")
    p = w.pagine["ventola"]
    p._prova_finita({"ok": False, "annullato": True, "err": "cancelled"})
    assert "cancelled" in p.et_prova.text() and "firmware" not in p.et_prova.text()
    p._prova_finita({"ok": True, "dati": {"risponde": False, "letture": []}})
    assert "firmware" in p.et_prova.text()


def test_on_a_new_system_the_fan_page_names_the_curve_it_shows(window, monkeypatch, tmp_path):
    fan = module("fan")
    monkeypatch.setattr(fan, "VENTOLA_CONF", str(tmp_path / "not-there.json"))
    monkeypatch.setattr(fan, "ventola_viva", lambda: {"pwm": "chip.0:pwm2", "sorgente": ["cpu.0:temp1"], "sensori": []})
    w = window("ventola")
    p = w.pagine["ventola"]
    p.aggiorna()
    assert p._preset_scelto() == "equilibrato"
    p.interruttore.setChecked(True)
    p.salva()
    sent = [a for a in w.demone.asked if a["cmd"] == "ventola"][-1]["dati"]
    assert sent["pwm"] == "chip.0:pwm2" and sent["sorgente"] == ["cpu.0:temp1"] and sent["attivo"]


def test_the_fan_page_follows_the_file_too(window, monkeypatch, tmp_path):
    fan = module("fan")
    conf = tmp_path / "ventola.json"
    conf.write_text(json.dumps({"attivo": True, "curva": fan.PRESET["silenzioso"], "preset": "silenzioso", "minimo": 30}))
    monkeypatch.setattr(fan, "VENTOLA_CONF", str(conf))
    w = window("ventola")
    p = w.pagine["ventola"]
    w.mostra("console")
    conf.write_text(json.dumps({"attivo": True, "curva": fan.PRESET["massimo"], "preset": "massimo", "minimo": 45}))
    os.utime(conf, (1, 1))
    w.mostra("ventola")
    assert p.minimo.value() == 45 and p._preset_scelto() == "massimo"
    p.minimo.setValue(50)
    os.utime(conf, (2, 2))
    w.mostra("console")
    w.mostra("ventola")
    assert p.minimo.value() == 50


# ------------------------------------------------------------------ profiles --
STATE = {"tetto": 2000, "cpu": 3700, "scale": -10, "temp": 90, "ventola": "personalizzata",
         "curva": [[40, 30], [80, 100]], "scx": True}


def test_a_profile_with_its_own_fan_curve_is_active_only_with_that_curve():
    profili = module("profiles")
    p = dict(STATE, curva=[[40.0, 30.0], [80.0, 100.0]])
    assert profili.in_uso(p, STATE)
    assert not profili.in_uso(dict(p, curva=[[40, 30], [80, 90]]), STATE)
    assert not profili.in_uso(dict(p, scale=0), STATE)
    # the shipped ones say nothing about undervolt and limit
    assert profili.in_uso({k: p[k] for k in ("tetto", "cpu", "ventola", "scx")}, STATE)
    # on a PC the ceiling and the CPU do not count
    assert profili.in_uso(dict(p, tetto=1, cpu=1), STATE, bc250=False)


def test_a_profile_is_not_active_when_nobody_follows_it():
    # after a restart the files still said 2000 and 3700, with the governor off and the
    # CPU at its stock clock, and the card kept saying "active"
    profili = module("profiles")
    assert profili.in_uso(STATE, dict(STATE, gov=True, oc=True))
    assert not profili.in_uso(STATE, dict(STATE, gov=False, oc=True))
    assert not profili.in_uso(STATE, dict(STATE, gov=True, oc=False))
    stock = dict(STATE, cpu=3500)
    del stock["scale"]
    assert profili.in_uso(stock, dict(STATE, cpu=3500, gov=True, oc=False))


@pytest.fixture()
def profiles(window, monkeypatch, tmp_path):
    profili = module("profiles")
    for name, data in (("GOV_CONF", {"curva": [[350, 700], [2100, 1050]], "freq_max": 2000}),
                       ("VENTOLA_CONF", {"pwm": "x", "sorgente": ["y"], "preset": "personalizzata", "curva": [[40, 30], [80, 100]]})):
        f = tmp_path / name
        f.write_text(json.dumps(data))
        monkeypatch.setattr(profili, name, str(f))
    monkeypatch.setattr(profili, "PROFILI_UTENTE", str(tmp_path / "mine.json"))
    monkeypatch.setattr(profili, "leggi_testo", lambda p: "[overclock]\nfrequency = 3700\nscale = -10\nmax_temperature = 90\n")
    monkeypatch.setattr(profili.QInputDialog, "getText", lambda *a: ("Mine", True))
    return window


def test_saving_and_applying_a_profile_keeps_curve_and_undervolt(profiles, tmp_path):
    w = profiles("profili")
    p = w.pagine["profili"]
    p._salva_attuale()
    saved = json.loads((tmp_path / "mine.json").read_text())["mine"]
    assert saved["curva"] == [[40, 30], [80, 100]] and saved["scale"] == -10 and saved["temp"] == 90
    p._applica("mine")
    spin(lambda: not p._in_corso)
    sent = {a["cmd"]: a for a in w.demone.asked}
    assert sent["ventola"]["dati"]["curva"] == [[40, 30], [80, 100]]
    assert (sent["apply-cpu"]["mhz"], sent["apply-cpu"]["scale"], sent["apply-cpu"]["temp"]) == (3700, -10, 90)


@pytest.mark.parametrize("enabled", [True, False])
def test_a_profile_the_next_boot_forgets_says_so(profiles, monkeypatch, enabled):
    profili = module("profiles")
    monkeypatch.setattr(profili, "sh", lambda cmd, t=30: (0, "enabled" if enabled else "disabled", ""))
    p = profiles("profili").pagine["profili"]
    said = []
    monkeypatch.setattr(p, "toast", lambda text, *a: said.append(text))
    p._applica("prestazioni")
    spin(lambda: not p._in_corso)
    assert any(x in said[-1] for x in ("until the next restart", "fino al riavvio")) is not enabled
    assert p.griglia.isEnabled()


def test_going_back_from_a_trial_does_not_hold_the_window(window, monkeypatch):
    tuner = module("tuner")
    monkeypatch.setattr(tuner.ProvaCurva, "exec", lambda self: 0)
    from PyQt6.QtCore import QThread
    threads = []
    def undo(kw):
        threads.append(QThread.currentThread() is app.thread())
        return {"ok": True}
    w = window("tuner", answers={"gov-annulla": undo})
    t = w.pagine["tuner"]
    t._applica()
    spin(lambda: t.et_salva.text().startswith(("cancelled", "annullata")))
    assert threads == [False] and t.b_applica.isEnabled()


def test_a_profile_of_the_same_name_is_not_replaced_without_asking(profiles, monkeypatch, tmp_path):
    (tmp_path / "mine.json").write_text('{"mine": {"nome_it": "Mine", "nome_en": "Mine", "tetto": 1500}}')
    p = profiles("profili").pagine["profili"]
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    p._salva_attuale()
    assert json.loads((tmp_path / "mine.json").read_text())["mine"]["tetto"] == 1500
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    p._salva_attuale()
    assert json.loads((tmp_path / "mine.json").read_text())["mine"]["tetto"] == 2000


def test_a_refused_password_is_asked_once_per_profile(profiles):
    w = profiles("profili", answers={k: {"ok": False, "annullato": True} for k in ("gov-set", "apply-cpu", "ventola", "scx-set")})
    p = w.pagine["profili"]
    p._applica("equilibrato")
    p._applica("equilibrato")            # a second click while the first is at work
    spin(lambda: not p._in_corso)
    assert w.demone.names() == ["gov-set"]


def test_switching_the_engine_does_not_hold_the_window(window):
    threads = []

    def service(kw):
        threads.append(threading.current_thread() is threading.main_thread())
        return {"ok": True}
    w = window("ai", answers={"servizio": service})
    a = w.pagine["ai"]
    a._accendi(False)
    assert not a.acceso.isEnabled()
    spin(lambda: not a.occupato)
    assert threads == [False] and w.demone.asked[-1]["azione"] == "stop"


@pytest.mark.parametrize("on", [True, False])
def test_ai_mode_says_when_nothing_would_be_left_running(window, monkeypatch, on):
    a = window("ai").pagine["ai"]
    asked = []
    monkeypatch.setattr(module("ai"), "rete_della_sessione", lambda: "")
    monkeypatch.setattr(QMessageBox, "question", lambda s, t, text, *k: asked.append(text) or QMessageBox.StandardButton.No)
    a.livello.blockSignals(True)
    a.livello.setCurrentIndex(a.livello.findData("studio"))
    a.acceso.setChecked(on)
    a._ai_mode()
    assert ("Unsloth Studio" in asked[0]) is not on


def test_a_slow_sampler_is_kept_until_it_ends(window, monkeypatch):
    """Let go while it runs, Qt ended the whole program."""
    monitor = module("monitor")
    gate, reading = threading.Event(), threading.Event()

    def slow_reading(bc250):
        reading.set()
        gate.wait(20)
        return {}
    monkeypatch.setattr(monitor, "leggi_tutto", slow_reading)
    m = window("monitor").pagine["monitor"]
    s = m.campionatore
    spin(reading.is_set)
    monkeypatch.setattr(s, "wait", lambda ms=0: False)
    m._ferma_campionatore()
    assert m.campionatore is None and s in monitor._ending
    gate.set()
    spin(lambda: s not in monitor._ending)


def test_a_sampler_that_ends_at_the_last_moment_is_not_kept(window, monkeypatch):
    monitor = module("monitor")
    monkeypatch.setattr(monitor, "leggi_tutto", lambda bc250: {})
    m = window("monitor").pagine["monitor"]
    s = m.campionatore
    spin(s.isRunning)
    really = s.wait
    monkeypatch.setattr(s, "wait", lambda ms=0: really(5000) and False)      # gone, but the answer was "not yet"
    m._ferma_campionatore()
    assert s not in monitor._ending


def test_a_name_that_was_not_saved_is_not_shown(window, monkeypatch):
    fan = module("fan")
    monkeypatch.setattr(fan.QInputDialog, "getText", lambda *a, **k: ("Front", True))
    w = window("ventola", answers={"ventola": lambda kw: {"ok": False, "err": "no"}})
    f = w.pagine["ventola"]
    f.grafico.serie["a.1:temp1"] = s = {"etichetta": "Temp 1", "visibile": True}
    monkeypatch.setattr(f, "_tessera", lambda k: types.SimpleNamespace(aggiorna=lambda s: None))
    f._rinomina_serie("a.1:temp1")
    spin(lambda: w.demone.asked)
    spin(lambda: not cc_helper.lavori_in_corso())
    assert s["etichetta"] == "Temp 1" and w.demone.asked[-1]["dati"] == {"a.1:temp1": "Front"}


# --------------------------------------------------------------------- games --
def test_a_click_on_one_launcher_leaves_the_other(window, monkeypatch, tmp_path):
    games = module("games")
    monkeypatch.setattr(games, "OVERRIDES", str(tmp_path / "overrides"))
    (tmp_path / "overrides").mkdir()
    steam = tmp_path / "overrides" / games.STEAM_APP
    steam.write_text("[Environment]\nPROTON_FSR4_UPGRADE=1\n")
    page = window("giochi").pagine["giochi"]
    page.f_heroic.click()
    assert steam.read_text() == "[Environment]\nPROTON_FSR4_UPGRADE=1\n"
    assert games._fsr4_stato(games.HEROIC_APP) and not games._fsr4_stato(games.STEAM_APP)
    switched = []
    fake = types.SimpleNamespace(accendi=lambda a: switched.append(a), spegni=lambda a: switched.append("off " + a),
                                 app_attiva=lambda a: a in switched)
    monkeypatch.setattr(games, "_mesa_modulo", lambda: fake)
    page.m_steam.setEnabled(True)
    page.m_steam.click()
    assert switched == [games.STEAM_APP]
    spin(lambda: not page._mesa_legge)
    assert page.m_steam.isChecked() and not page.m_heroic.isChecked()


def tarball(path, name, files):
    with tarfile.open(path, "w:gz") as t:
        for f, data in files.items():
            info = tarfile.TarInfo("%s/%s" % (name, f))
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))


def test_a_proton_is_installed_whole_and_replaces_the_old_copy(tmp_path):
    games = module("games")
    tools = tmp_path / "tools"
    (tools / "GE-Proton11-6").mkdir(parents=True)
    (tools / "GE-Proton11-6" / "left-over").write_text("old")
    tarball(tmp_path / "a.tar.gz", "GE-Proton11-6", {"proton": b"new"})
    games.estrai(str(tmp_path / "a.tar.gz"), str(tools))
    assert [p.name for p in tools.iterdir()] == ["GE-Proton11-6"]
    assert [p.name for p in (tools / "GE-Proton11-6").iterdir()] == ["proton"]


def test_a_proton_cut_short_leaves_nothing_that_looks_installed(tmp_path):
    games = module("games")
    tools = tmp_path / "tools"
    tools.mkdir()
    tarball(tmp_path / "a.tar.gz", "GE-Proton11-6", {"proton": os.urandom(200000), "files": os.urandom(200000)})
    whole = (tmp_path / "a.tar.gz").read_bytes()
    (tmp_path / "a.tar.gz").write_bytes(whole[:len(whole) // 2])
    with pytest.raises(Exception):
        games.estrai(str(tmp_path / "a.tar.gz"), str(tools))
    assert list(tools.iterdir()) == []


def test_a_launcher_configuration_is_replaced_in_one_step(tmp_path, monkeypatch):
    games = module("games")
    conf = tmp_path / "config.json"
    conf.write_text("old")
    conf.chmod(0o600)
    games.scrivi_intero(str(conf), "new")
    assert conf.read_text() == "new" and conf.stat().st_mode & 0o777 == 0o600
    monkeypatch.setattr(games.os, "replace", lambda a, b: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        games.scrivi_intero(str(conf), "newer")
    assert conf.read_text() == "new" and [p.name for p in tmp_path.iterdir()] == ["config.json"]


# ------------------------------------------------------------------- monitor --
RECORDING = "# SkillFishOS Monitor recording v2\nt_sec,cpu_temp,fan\n0.0,50,1200\n1.0,51,1300\n"


def test_a_recording_given_on_the_command_line_opens(window, tmp_path):
    f = tmp_path / "rec.sfmon"
    f.write_text(RECORDING)
    w = window("monitor", file_da_aprire=str(f))
    m = w.pagine["monitor"]
    assert m._vista_path == str(f) and not m.riga_vista.isHidden()
    assert w.file_da_aprire is None
    m._chiudi_registrazione()
    assert m._vista is None and m.campionatore is not None


def test_rec_with_a_recording_open_records_the_machine(window, monkeypatch, tmp_path):
    monitor = module("monitor")
    monkeypatch.setattr(monitor, "REC_DIR", str(tmp_path / "out"))
    f = tmp_path / "rec.sfmon"
    f.write_text(RECORDING)
    w = window("monitor", file_da_aprire=str(f))
    m = w.pagine["monitor"]
    m.b_rec.setChecked(True)
    assert m._vista is None and m.campionatore is not None
    m._campione({"_t": time.time(), "cpu_temp": 55.0})
    # opening another one does not lose what is being recorded
    m._carica(str(f))
    m._campione({"_t": time.time(), "cpu_temp": 56.0})
    assert len(m._rec[2]) >= 2
    m.b_rec.setChecked(False)
    assert m._rec is None and m.campionatore is None


def test_a_full_disk_ends_the_recording_and_says_so(window, monkeypatch, tmp_path):
    monitor = module("monitor")
    monkeypatch.setattr(monitor, "REC_DIR", str(tmp_path / "out"))
    m = window("monitor").pagine["monitor"]
    said = []
    monkeypatch.setattr(m, "toast", lambda text, seconds=4: said.append(text))
    m.b_rec.setChecked(True)
    m._chiudi_file()
    m._rec_file = open("/dev/full", "w", buffering=1)
    m._rec = (monitor.csv.writer(m._rec_file), m._rec_file, [], time.time())
    m._campione({"_t": time.time(), "cpu_temp": 55.0})
    assert m._rec is None and m._rec_file is None and not m.b_rec.isChecked()
    assert "space" in said[-1].lower() or "spazio" in said[-1].lower()
    m._campione({"_t": time.time(), "cpu_temp": 56.0})


def test_an_exported_recording_opens_again(window, monkeypatch, tmp_path):
    monitor = module("monitor")
    f = tmp_path / "rec.sfmon"
    f.write_text(RECORDING)
    m = window("monitor", file_da_aprire=str(f)).pagine["monitor"]
    said = []
    monkeypatch.setattr(m, "toast", lambda text, seconds=4: said.append(text))
    # onto itself: the recording must still be there afterwards
    monkeypatch.setattr(monitor.QFileDialog, "getSaveFileName", lambda *a, **k: (str(f), ""))
    m._esporta_csv()
    assert f.read_text() == RECORDING and said
    out = tmp_path / "rec.csv"
    monkeypatch.setattr(monitor.QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    m._esporta_csv()
    assert "cpu_temp" not in out.read_text().splitlines()[0]
    before = m._vista
    m._chiudi_registrazione()
    m._carica(str(out))
    assert m._vista_path == str(out) and len(m._vista) == len(before)
    m._chiudi_registrazione()
    (tmp_path / "other.csv").write_text("t_sec,apples,pears\n0,1,2\n")
    m._carica(str(tmp_path / "other.csv"))
    assert m._vista is None


def test_the_error_of_the_memory_reading_stays_on_screen(window, monkeypatch):
    monitor = module("monitor")
    monkeypatch.setattr(monitor, "gddr6_disponibile", lambda: True)
    monkeypatch.setattr(monitor, "gddr6_stato", lambda: {"attiva": False})
    w = window("monitor", answers={"gddr6": {"ok": False, "errore": "This is not a BC-250."}})
    card = w.pagine["monitor"].scheda_mem
    assert w.pagine["monitor"]._giro_mem.isActive()
    card._premuto()
    spin(lambda: not card._chiesto)
    assert "BC-250" in card.nota.text()
    w.mostra("console")
    assert not w.pagine["monitor"]._giro_mem.isActive()


def test_the_memory_card_goes_on_with_a_recording_open(window, monkeypatch, tmp_path):
    monitor = module("monitor")
    monkeypatch.setattr(monitor, "gddr6_disponibile", lambda: True)
    on = [False]
    go = threading.Event()

    def state():
        now = on[0]
        go.wait(5)
        return {"attiva": now}
    monkeypatch.setattr(monitor, "gddr6_stato", state)
    w = window("monitor", answers={"gddr6": lambda kw: on.__setitem__(0, True) or {"ok": True}})
    m = w.pagine["monitor"]
    f = tmp_path / "rec.csv"
    f.write_text("t_sec,cpu_temp\n0,50\n1,51\n")
    m._carica(str(f))
    assert m._vista is not None and m._giro_mem.isActive()
    # the state asked for before the press comes back after it
    assert m.scheda_mem._chiesto
    m.scheda_mem._premuto()
    go.set()
    spin(lambda: m.scheda_mem._attiva)
    # the threads of the readings do not pile up
    spin(lambda: not w.findChildren(cc_helper.Lavoro))


# ---------------------------------------------------------- closing, downloads --
def test_closing_during_a_download_asks_first(window, monkeypatch):
    games = module("games")
    w = window("console")
    go = threading.Event()

    class Slow(games.Scarica):
        def run(self):
            go.wait(10)
    t = Slow("", "x", [], None, w)
    t.start()
    asked = []
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: asked.append(a[2]) or QMessageBox.StandardButton.No)
    w.show()
    closed = w.close()
    assert not closed and w.isVisible() and games.Scarica.lungo in asked[0]
    assert cc_helper.lavori_in_corso(w) and not w.riapri()
    # the system closes it: nobody is there to answer
    w.senza_domande = True
    closed = w.close()
    assert closed and len(asked) == 2
    go.set()
    t.wait(5000)
    assert not cc_helper.lavori_in_corso(w)


def test_what_a_cut_download_left_is_removed_later(monkeypatch, tmp_path):
    games = module("games")
    temp, tools = tmp_path / "tmp", tmp_path / "tools"
    for d in (temp, tools, tools / ".ge-proton-old" / "GE-Proton11-1", tools / ".ge-proton-new", tools / "GE-Proton11-6"):
        d.mkdir(parents=True, exist_ok=True)
    (temp / "ge-proton-a.tar.gz").write_text("half")
    (temp / "ge-proton-b.tar.gz").write_text("in use")
    (temp / "something.tar.gz").write_text("not ours")
    for p in (temp / "ge-proton-a.tar.gz", temp / "something.tar.gz", tools / ".ge-proton-old", tools / "GE-Proton11-6"):
        os.utime(p, (1, 1))
    monkeypatch.setattr(games.tempfile, "gettempdir", lambda: str(temp))
    games.togli_avanzi([str(tools), str(tmp_path / "missing")])
    assert sorted(p.name for p in temp.iterdir()) == ["ge-proton-b.tar.gz", "something.tar.gz"]
    assert sorted(p.name for p in tools.iterdir()) == [".ge-proton-new", "GE-Proton11-6"]


def test_the_default_proton_is_not_removed(window, monkeypatch, tmp_path):
    games = module("games")
    steam, heroic = tmp_path / "steam", tmp_path / "heroic"
    for d in (steam, heroic):
        (d / "GE-Proton11-6").mkdir(parents=True)
    monkeypatch.setattr(games, "STEAM_TOOLS", str(steam))
    monkeypatch.setattr(games, "HEROIC_TOOLS", str(heroic))
    monkeypatch.setattr(games, "proton_installati", lambda: {"steam": ["GE-Proton11-6"], "heroic": ["GE-Proton11-6"]})
    monkeypatch.setattr(games.Pagina, "_scarica_elenco", lambda self: {"ok": True, "versioni": []})
    monkeypatch.setattr(games, "steam_default", lambda: "GE-Proton11-6")
    monkeypatch.setattr(games, "heroic_default", lambda: "")
    g = window("giochi").pagine["giochi"]
    said = []
    monkeypatch.setattr(g, "toast", lambda text, seconds=4: said.append(text))
    g._proton_elenca()
    g.lista.setCurrentRow(0)
    g._rimuovi()
    assert "Steam" in said[-1] and (steam / "GE-Proton11-6").is_dir()
    monkeypatch.setattr(games, "steam_default", lambda: "")
    monkeypatch.setattr(games, "giochi_con", lambda who, folder, name: 2 if who == "Steam" else 1)
    asked = []
    yes = games.QMessageBox.StandardButton.Yes
    monkeypatch.setattr(games.QMessageBox, "question", lambda *a: asked.append(a[2]) or yes)
    g._rimuovi()
    assert "3" in asked[0].split("\n\n")[1]
    assert not (steam / "GE-Proton11-6").exists() and not (heroic / "GE-Proton11-6").exists()


def test_a_failed_fsr4_switch_is_not_covered_by_a_success(window, monkeypatch):
    games = module("games")
    monkeypatch.setattr(games.Pagina, "_scarica_elenco", lambda self: {"ok": True, "versioni": []})
    monkeypatch.setattr(games, "_fsr4_stato", lambda a: False)
    g = window("giochi").pagine["giochi"]
    monkeypatch.setattr(games, "_fsr4_set", lambda a, on: (_ for _ in ()).throw(OSError("read only")))
    said = []
    monkeypatch.setattr(g, "toast", lambda text, seconds=4: said.append(text))
    g.f_steam.click()
    assert len(said) == 1 and "read only" in said[0] and not g.f_steam.isChecked()


# ------------------------------------------------------------- kernel, emulators --
def test_flathub_is_added_for_the_user_before_installing(window, monkeypatch, tmp_path):
    emulators = module("emulators")
    monkeypatch.setattr(emulators, "EMU_SH", str(ROOT / "system/usr/local/share/skillfish/install-emulators.sh"))
    monkeypatch.setattr(emulators, "sh", lambda *a, **k: (0, "", ""))
    calls = tmp_path / "calls"
    (tmp_path / "bin").mkdir()
    fake = tmp_path / "bin" / "flatpak"
    fake.write_text('#!/bin/sh\n[ "$1" = info ] && exit 1\necho "$@" >> "%s"\n' % calls)
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", "%s:%s" % (fake.parent, os.environ["PATH"]))
    e = window("emulatori").pagine["emulatori"]
    one = next(iter(e.caselle))
    for i, c in e.caselle.items():
        c.setChecked(i == one)
    e._installa()
    spin(lambda: e._lavoro is None)
    lines = [x for x in calls.read_text().splitlines() if x.split()[0] in ("remote-add", "install")]
    assert lines[0].startswith("remote-add --user --if-not-exists flathub https://")
    row = next(x for x in emulators.elenco_emulatori() if x["chiave"] == one)
    assert lines[1] == "install --user -y flathub " + row["id"]


def test_one_emulator_gone_from_flathub_does_not_stop_the_others(window, monkeypatch, tmp_path):
    emulators = module("emulators")
    monkeypatch.setattr(emulators, "EMU_SH", str(ROOT / "system/usr/local/share/skillfish/install-emulators.sh"))
    monkeypatch.setattr(emulators, "sh", lambda *a, **k: (0, "", ""))
    calls = tmp_path / "calls"
    (tmp_path / "bin").mkdir()
    fake = tmp_path / "bin" / "flatpak"
    fake.write_text('#!/bin/sh\ncase "$1 $5" in info*|"install org.libretro"*) exit 1 ;; esac\n'
                    'echo "$@" >> "%s"\n' % calls)
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", "%s:%s" % (fake.parent, os.environ["PATH"]))
    e = window("emulatori").pagine["emulatori"]
    for i, c in e.caselle.items():
        c.setChecked(i in ("retroarch", "dolphin"))
    e._installa()
    spin(lambda: e._lavoro is None)
    assert "install --user -y flathub org.DolphinEmu.dolphin-emu" in calls.read_text()
    said = e.log.toPlainText()
    assert "\x1b" not in said and "RetroArch" in said


def test_emudeck_is_never_left_waiting_for_an_answer(window, monkeypatch, tmp_path):
    emulators = module("emulators")
    monkeypatch.setattr(emulators, "sh", lambda *a, **k: (0, "", ""))
    monkeypatch.setattr(emulators, "EMUDECK_APP", str(tmp_path / "none"))
    script = tmp_path / "emudeck.sh"
    script.write_text('echo "asked $1"; read -r x; echo "answer <$x>"\n')
    monkeypatch.setattr(emulators, "EMUDECK_SH", str(script))
    asked = []
    no = emulators.QMessageBox.StandardButton.No
    monkeypatch.setattr(emulators.QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or no)
    free = [3 * 1024 ** 3]
    monkeypatch.setattr(emulators.shutil, "disk_usage", lambda p: type("U", (), {"free": free[0]}))
    e = window("emulatori").pagine["emulatori"]
    e._emudeck()
    assert len(asked) == 1 and e._lavoro is None, "with little space it asks, and stops at a no"
    free[0] = 100 * 1024 ** 3
    e._emudeck()
    spin(lambda: e._lavoro is None)
    assert len(asked) == 1
    assert "asked --yes" in e.log.toPlainText() and "answer <>" in e.log.toPlainText()


def test_the_outcome_of_a_kernel_change_stays_on_screen(window, monkeypatch):
    kernel = module("kernel")
    monkeypatch.setattr(kernel, "installati", lambda: ["7.4.0-skillfishos", os.uname().release])
    monkeypatch.setattr(kernel, "dimensione_mb", lambda kv: 100.0)
    w = window("kernel", answers={"kernel": {"ok": False, "err": "no grub here"}})
    k = w.pagine["kernel"]
    k._predefinito()
    assert not k.b_pred.isEnabled()
    spin(k.b_pred.isEnabled)
    assert k.et.text() == "no grub here"


def test_the_emulators_page_is_not_drawn_twice(window, monkeypatch):
    emulators = module("emulators")
    monkeypatch.setattr(emulators, "sh", lambda *a, **k: (0, "", ""))
    w = window("emulatori")
    e = w.pagine["emulatori"]
    e.log.setPlainText("what flatpak said")
    e._finito(0)
    assert e._v.count() == 1 and "what flatpak said" in e.log.toPlainText()


# ----------------------------------------------------------------- snapshots --
HERE_ALL_RIGHT = {"fs": "", "live": False, "chiusi": []}


def snapshots_page(window, monkeypatch, **where):
    snapshots = module("snapshots")
    monkeypatch.setattr(snapshots, "leggi_tutto", lambda: (
        [], ("1", "2"), snapshots.DaParte(), {}, None, None, [], None, dict(HERE_ALL_RIGHT, **where)))
    s = window("snapshots").pagine["snapshots"]
    spin(s.scelta_bersaglio.isEnabled)
    spin(lambda: s.lista.count())
    return s, s.lista.itemAt(0).widget().text()


def test_a_system_without_snapshots_promises_none(window, monkeypatch):
    s, text = snapshots_page(window, monkeypatch, fs="ext4")
    assert "ext4" in text and not s.bcrea.isEnabled() and not s.schede.isTabVisible(1)


def test_a_closed_disk_is_not_a_disk_without_snapshots(window, monkeypatch):
    s, text = snapshots_page(window, monkeypatch, live=True, chiusi=["/dev/sda3"])
    assert not s.chiuso.isHidden() and "/dev/sda3" in s.chiuso_testo.text()
    assert "btrfs" not in text and not s.bcrea.isEnabled() and s.lista.itemAt(0).widget().isHidden()


def test_the_normal_system_sees_neither_notice(window, monkeypatch):
    s, _text = snapshots_page(window, monkeypatch)
    assert s.chiuso.isHidden() and s.bcrea.isEnabled() and s.schede.isTabVisible(1)


def test_a_snapshot_is_made_off_the_gui_thread(window, monkeypatch):
    snapshots = module("snapshots")
    empty = ([], None, snapshots.DaParte(), {}, None, None, [], None, HERE_ALL_RIGHT)
    threads = []
    monkeypatch.setattr(snapshots, "leggi_tutto", lambda: threads.append(threading.current_thread()) or empty)
    monkeypatch.setattr(snapshots.QInputDialog, "getText", lambda *a: ("before a test", True))
    w = window("snapshots", answers={"snapshot": lambda kw: threads.append(threading.current_thread()) or {"ok": True}})
    s = w.pagine["snapshots"]
    spin(s.bcrea.isEnabled)
    s._crea()
    assert not s.bcrea.isEnabled()
    spin(s.bcrea.isEnabled)
    assert s.stato.objectName() == "bene"
    assert w.demone.asked[-1]["args"] == ["crea", "before a test"]
    assert threads and threading.main_thread() not in threads


def test_the_dates_of_the_schedule_are_in_the_language_of_the_window():
    short = module("snapshots").data_corta
    said = short("Sun 2027-01-03 03:01:39 CET")
    assert "Sun" not in said and "CET" not in said and "27" in said
    assert short("n/a") == "n/a" and short("") == ""


def test_the_running_system_cannot_be_discarded(window, monkeypatch):
    snapshots = module("snapshots")
    aside = snapshots.DaParte(["@-rotto-20261229-200000"])
    aside.in_uso = True
    monkeypatch.setattr(snapshots, "leggi_tutto", lambda: ([], None, aside, {}, None, None, [], None, HERE_ALL_RIGHT))
    s = window("snapshots").pagine["snapshots"]
    spin(s.bcrea.isEnabled)
    back, discard = s.b_avviso
    assert not back.isHidden() and not discard.isEnabled()
    aside.in_uso = False
    s._mostra()
    assert discard.isEnabled()
    # what a "go back" left can be thrown away, not gone back to
    aside[:] = ["@-annullato-20261229-210000"]
    s._mostra()
    assert back.isHidden() and discard.isEnabled()


# ------------------------------------------------------------------------ AI --
def test_studio_says_why_in_three_shapes():
    ai = module("ai")
    assert ai.perche({"detail": "model not found"}, "?") == "model not found"
    assert ai.perche({"detail": [{"msg": "field required"}, "x"]}, "?") == "field required; x"
    assert ai.perche({"detail": {"message": "busy"}}, "?") == "busy"
    assert ai.perche({"error": {"message": "no model loaded"}}, "?") == "no model loaded"
    assert ai.perche(None, "no reply") == "no reply"


def test_a_reply_to_the_chat_that_was_cleared_is_dropped(window):
    a = window("ai").pagine["ai"]
    a.msgs.append({"role": "user", "content": "hello"})
    late = {"r": {"detail": [{"msg": "x"}]}, "s": 1.0, "chat": a._chat}
    a._nuova_chat()
    a._risposta_arrivata(late)
    assert a.msgs == [] and a.risposta.toPlainText() == ""
    # and an answer that is not a sentence does not break the page
    a.msgs.append({"role": "user", "content": "hello"})
    a._risposta_arrivata(dict(late, chat=a._chat))
    assert a.msgs == [] and "x" in a.risposta.toPlainText()


def test_a_download_is_finished_only_when_studio_says_so(window, monkeypatch):
    w = window("ai")
    a = w.pagine["ai"]
    monkeypatch.setattr(a, "_modelli", lambda *x: None)
    a.barra.show()
    a._download_letto({"attivi": None, "prog": None})
    assert not a.barra.isHidden()
    a._download_letto({"attivi": {"downloads": []}, "prog": {"downloaded_bytes": 10, "expected_bytes": 100}})
    assert a.barra.isHidden() and "finished" not in w.et_toast.text() and "finito" not in w.et_toast.text()


def test_a_cluster_that_did_not_start_is_not_reported_as_started(window):
    a = window("ai").pagine["ai"]
    a._cluster_esito({"ok": False, "schede": [{"ip": "10.0.0.2", "ok": False}, {"ip": "10.0.0.3", "ok": True}]}, True)
    assert "10.0.0.2" in a.cl_esito.text() and "10.0.0.3" not in a.cl_esito.text()


def test_a_board_can_be_taken_out_of_the_cluster(window, monkeypatch, tmp_path):
    ai = module("ai")
    state = tmp_path / "cluster.json"
    state.write_text('{"schede": [{"ip": "locale", "locale": true}, {"ip": "10.0.0.2", "nome": "AMD BC-250"}]}')
    monkeypatch.setattr(ai, "CLUSTER_STATO", str(state))
    a = window("ai", answers={"cluster": {"ok": True, "pulita": True}}).pagine["ai"]
    a._cluster_leggi()
    assert [a.cl_quale.itemData(i) for i in range(a.cl_quale.count())] == ["10.0.0.2"]
    a._cluster_togli()
    spin(lambda: "10.0.0.2" in a.cl_esito.text())
    state.unlink()
    a._cluster_leggi()
    assert a.cl_quale.count() == 0 and a.w_togli.isHidden() and a.cluster.dati["schede"] == []


def test_the_nodes_start_only_after_a_yes(window, monkeypatch):
    w = window("ai", answers={"cluster": {"ok": True, "schede": []}})
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    w.pagine["ai"]._cluster_avvia()
    spin(lambda: not cc_helper.lavori_in_corso())
    assert not [c for c in w.demone.asked if c.get("azione") == "avvia"]


@pytest.mark.parametrize("ram_kb, most", [(15904 * 1024, 14), (15360 * 1024, 14), (15300 * 1024, 13), (32000 * 1024, 30)])
def test_the_gtt_slider_offers_only_what_the_script_accepts(window, monkeypatch, ram_kb, most):
    ai = module("ai")
    monkeypatch.setattr(ai, "meminfo", lambda: {"MemTotal": ram_kb * 1024, "MemAvailable": 1})
    monkeypatch.setattr(ai, "gtt_richiesto", lambda: (8192, "ttm"))
    a = window("ai").pagine["ai"]
    assert a.gtt.maximum() == most
    assert most * 1024 <= ram_kb // 1024 - 1024


def test_a_network_of_one_user_only_is_pointed_out(monkeypatch):
    ai = module("ai")

    def nmcli(private):
        def sh(cmd, t=30, **k):
            if "--active" in cmd:
                return 0, "u1:Home\\: 5G\nu2:lo", ""
            return (0, "802-11-wireless\n" + private, "") if "u1" in cmd else (0, "loopback\n", "")
        return sh
    monkeypatch.setattr(ai, "sh", nmcli("user:anna"))
    assert ai.rete_della_sessione() == "Home: 5G"
    monkeypatch.setattr(ai, "sh", nmcli(""))
    assert ai.rete_della_sessione() == ""
    monkeypatch.setattr(ai, "sh", lambda *a, **k: (127, "", "no nmcli"))
    assert ai.rete_della_sessione() == ""


def test_the_cluster_draws_its_boards():
    """INCAVO was used and never defined: the first board drawn closed the page."""
    cluster = importlib.import_module("sfcc.cluster")
    c = cluster.Cluster()
    c.resize(600, 200)
    c.aggiorna({"schede": [{"nome": "a", "ip": "10.0.0.2", "ok": True, "nodo": True, "memoria_totale": 16 << 30,
                            "memoria_usata": 4 << 30, "carico": 40, "watt": 60, "gradi": 55}],
                "memoria_totale": 16 << 30, "memoria_usata": 4 << 30, "watt_totali": 60})
    picture = c.grab().toImage()
    assert not picture.isNull()
    # the mark of the load stays on its bar: it used to run down to the next board
    x = round(17 + (600 - 20) * 0.4)
    ratio = picture.devicePixelRatio()
    empty = picture.pixelColor(int(x * ratio), int(110 * ratio))
    assert empty == picture.pixelColor(int((x + 30) * ratio), int(110 * ratio))


# --------------------------------------------------------------------- theme --
def test_the_theme_choice_is_there_only_with_two_themes(window, monkeypatch, tmp_path):
    status = module("status")
    monkeypatch.setattr(common, "CMD_TEMA", str(tmp_path / "skillfish-theme"))
    looks = tmp_path / "looks"
    (looks / "org.skillfish.steampunk").mkdir(parents=True)
    assert common.temi_installati(str(looks)) == []
    (tmp_path / "skillfish-theme").write_text("")
    assert [n for n, _ in common.temi_installati(str(looks))] == ["steampunk"]
    monkeypatch.setattr(status, "temi_installati", lambda: common.temi_installati(str(looks)))
    assert window("stato").pagine["stato"].b_temi == {}
    (looks / "org.skillfish.abyss").mkdir()
    assert set(window("stato").pagine["stato"].b_temi) == {"steampunk", "abyss"}


def test_changing_the_theme_opens_the_window_again(window, monkeypatch):
    status = module("status")
    monkeypatch.setattr(status, "temi_installati", lambda: [("steampunk", "Steampunk"), ("abyss", "Abyss")])
    ran, started, code = [], [], [1]
    monkeypatch.setattr(status, "sh", lambda cmd, t=30: ran.append(cmd) or (code[0] if "theme" in cmd else 0, "", "no Plasma"))
    monkeypatch.setattr(status.Pagina, "_leggi_mesa", lambda self: {})
    monkeypatch.setitem(status.style.PALETTE, "name", "steampunk")
    w = window("stato")
    s = w.pagine["stato"]
    monkeypatch.setattr(status.subprocess, "Popen", lambda cmd, **k: started.append(cmd))
    w.show()
    s.b_temi["abyss"].click()
    spin(lambda: w.et_toast.text() == "no Plasma")
    assert s.b_temi["steampunk"].isChecked() and w.isVisible() and not started
    code[0] = 0
    s.b_temi["abyss"].click()
    spin(lambda: started)
    assert ran[-1].endswith("skillfish-theme abyss") and started[0][-2:] == ["--pagina", "stato"]
    assert not w.isVisible() and "theme" not in " ".join(w.demone.names())


def test_the_legend_of_a_chart_always_fits_and_keeps_its_numbers():
    from sfcc.unit_chart import GraficoUnita
    from PyQt6.QtGui import QFontMetrics
    names = ["Processor average", "Processor lowest", "Processor highest", "Graphics card", "Memory"]
    g = GraficoUnita("Clocks", "MHz", [("k%d" % i, n, "#ffffff") for i, n in enumerate(names)])
    g.campiona(1.0, {"k%d" % i: 3000 + i for i in range(5)})
    metrics = QFontMetrics(g.font())
    for room in (900, 400, 300):
        entries = g._voci(metrics, room, 0)
        assert len(entries) == 5
        assert [e[3].split()[-1] for e in entries] == [str(3000 + i) for i in range(5)]
        assert sum(metrics.horizontalAdvance(e[3]) + 22 for e in entries) - 6 <= room


def test_another_theme_offers_to_open_again_and_keeps_the_window(window, monkeypatch):
    from sfcc import style
    started = []
    w = window()
    monkeypatch.setattr(cc_window.subprocess, "Popen",
                        lambda cmd, **_k: started.append(cmd) if "--pagina" in cmd else None)
    w._tema_nuovo(dict(style.PALETTE, name="other"))
    assert not w.r_tema.isHidden() and started == []
    w._tema_nuovo(dict(style.PALETTE))                   # back to the one in use
    assert w.r_tema.isHidden()
    w.show()
    assert w.riapri() and started[0][-2:] == ["--pagina", w.attuale]
    assert not w.isVisible()


@pytest.mark.parametrize("page", ["stato", "giochi", "ai", "profili", "console", "emulatori", "kernel", "iso"])
def test_no_page_is_cut_off_at_the_right(window, page):
    """The pages have no horizontal bar: what is wider than the window is lost."""
    from PyQt6.QtWidgets import QScrollArea
    from sfcc import style
    before = app.styleSheet()
    app.setStyleSheet(style.QSS)              # the padding of the buttons counts
    try:
        w = window(page)
        w.show()
        for width in (1700, 1100, 900):       # made narrow, as somebody would
            w.resize(width, 800)
            for _ in range(5):
                app.processEvents()
            for area in w.pagine[page].findChildren(QScrollArea):
                if area.widget() and area.widget().objectName() == "pagina":
                    assert area.widget().width() <= area.viewport().width(), width
    finally:
        app.setStyleSheet(before)


def test_cards_that_do_not_fit_go_to_the_next_row():
    from PyQt6.QtWidgets import QFrame, QScrollArea
    from sfcc import style
    cards = [QFrame() for _ in range(3)]
    for c, least in zip(cards, (330, 380, 310)):
        c.setMinimumWidth(least)
    area = QScrollArea()
    area.setWidgetResizable(True)
    grid = style.griglia_schede(*cards)
    area.setWidget(grid)
    area.show()
    for width, columns in ((1300, 3), (1000, 2), (500, 1), (1300, 3)):
        area.resize(width, 600)
        for _ in range(5):
            app.processEvents()
        assert grid.colonne == columns and grid.width() <= area.viewport().width()
        if columns == 2:                      # the third card has the whole row
            assert cards[2].width() > cards[0].width() + cards[1].width()
    area.deleteLater()


def test_a_new_board_is_told_that_the_governor_waits(window, monkeypatch, tmp_path):
    from sfcc.pages import status
    settings = tmp_path / "control-center.json"
    state = ["off"]
    monkeypatch.setattr(status, "IMPOSTAZIONI", str(settings))
    monkeypatch.setattr(status, "governor_state", lambda: state[0])
    monkeypatch.setattr(common, "governor_state", lambda: state[0])
    monkeypatch.setattr(status, "battito", lambda: None)
    page = window().pagine["stato"]
    page.aggiorna()
    assert not page.c_consiglio.isHidden()
    assert page.r_tetto.text() == page.r_gpu_carico.text() == "—"
    assert page.b_gov.text() == common.L("governor spento", "governor off")
    # turned on: nothing left to say
    state[0] = "on"
    page.aggiorna()
    assert page.c_consiglio.isHidden()
    assert page.b_gov.text() == common.L("governor fermo", "governor stopped")
    # "leave it off" is remembered, and the other settings stay
    state[0] = "off"
    settings.write_text(json.dumps({"other": 1}))
    page._niente_consiglio()
    page.aggiorna()
    assert page.c_consiglio.isHidden()
    assert json.loads(settings.read_text()) == {"other": 1, "governor_hint_off": True}


def test_a_pc_is_not_told_about_the_governor(window, monkeypatch):
    from sfcc.pages import status
    monkeypatch.setattr(status, "governor_state", lambda: "off")
    page = window(bc250=False).pagine["stato"]
    page.aggiorna()
    assert page.c_consiglio.isHidden()


def test_the_console_size_is_kept_and_a_missing_steam_is_said(window, monkeypatch, tmp_path):
    from sfcc.pages import console
    settings = tmp_path / "control-center.json"
    settings.write_text(json.dumps({"other": 1}))
    started, said = [], []
    monkeypatch.setattr(console, "IMPOSTAZIONI", str(settings))
    monkeypatch.setattr(console, "GAMING_MODE", str(settings))
    monkeypatch.setattr(console, "sh", lambda *a, **k: (1, "", ""))
    monkeypatch.setattr(console.subprocess, "Popen", lambda *a, **k: started.append(a))
    page = window("console").pagine["console"]
    monkeypatch.setattr(page, "toast", lambda t, *a: said.append(t))
    page.steam = False
    page._avvia()
    assert not started and "Steam" in said[0]
    page.ris.setCurrentIndex(page.ris.findText("3840×2160"))
    page._salva_misura()
    assert json.loads(settings.read_text()) == {"other": 1, "console": {"w": 3840, "h": 2160, "r": 60}}
    page.steam = True
    monkeypatch.setattr(console.steamconf, "launcher_open", lambda which: False)
    page._avvia()
    assert started


@pytest.mark.parametrize("closes", [True, False])
def test_the_console_waits_for_the_steam_of_the_desktop(window, monkeypatch, tmp_path, closes):
    from sfcc.pages import console
    started, said, steam = [], [], [True]
    monkeypatch.setattr(console, "IMPOSTAZIONI", str(tmp_path / "control-center.json"))
    monkeypatch.setattr(console, "GAMING_MODE", str(tmp_path))
    monkeypatch.setattr(console.steamconf, "launcher_open", lambda which: steam[0])
    monkeypatch.setattr(console.subprocess, "Popen", lambda *a, **k: started.append(a))
    real = console.close_steam
    monkeypatch.setattr(console, "close_steam", lambda: real(0.1))

    def sh(cmd, *a, **k):
        if "-shutdown" in cmd:
            steam[0] = not closes
        return 0, "", ""
    monkeypatch.setattr(console, "sh", sh)
    page = window("console").pagine["console"]
    monkeypatch.setattr(page, "toast", lambda t, *a: said.append(t))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    page._avvia()
    assert not started and not said and steam[0]
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    page._avvia()
    spin(lambda: started or len(said) > 1)
    assert bool(started) == closes


def test_a_late_no_about_the_old_key_does_not_wipe_the_new_one(window, monkeypatch):
    ai = module("ai")
    written = []
    monkeypatch.setattr(ai, "salva_chiave", written.append)
    page = window("ai").pagine["ai"]
    page.chiave = "sk-new"
    page._studio_letto({"chiave": "sk-old", "v1": {"_errore": 401}})
    assert page.chiave == "sk-new" and written == []
    page._studio_letto({"chiave": "sk-new", "v1": {"_errore": 401}})
    assert page.chiave == "" and written == [""]


def test_a_name_repeated_in_the_legend_is_said_once():
    from sfcc.unit_chart import GraficoUnita
    from PyQt6.QtGui import QFontMetrics
    names = ["CPU avg", "CPU min", "CPU max", "GPU", "GPU ceiling"]
    g = GraficoUnita("Clocks", "MHz", [("k%d" % i, n, "#ffffff") for i, n in enumerate(names)])
    metrics = QFontMetrics(g.font())
    full = sum(metrics.horizontalAdvance("%s —" % n) + 22 for n in names) - 6
    said = [e[3].rpartition(" ")[0] for e in g._voci(metrics, full - 1, 0)]
    assert said == ["CPU avg", "min", "max", "GPU", "ceiling"]
    # shorter still: every line keeps a name, as long as three letters fit
    room = sum(metrics.horizontalAdvance("WWW… —") + 22 for _ in names)
    assert all(e[3].rpartition(" ")[0] for e in g._voci(metrics, room, 0))


def test_the_processor_is_not_reported_as_a_graphics_driver():
    status = module("status")
    soft = "Devices:\n========\nGPU0:\n\tdriverName = llvmpipe\n\tdriverInfo = Mesa 26.3.2-2 (LLVM 22.1.8)\n"
    radv = "GPU%d:\n\tdriverName = radv\n\tdriverInfo = Mesa 26.3.3 (git-fdf425f624)\n"
    said = status.Pagina._driver_grafico
    assert "Mesa" not in said(soft) and said(soft)
    assert "26.3.3" in said(soft + radv % 1) and "26.3.3" in said(radv % 0 + soft.replace("GPU0", "GPU1"))
    assert said("") == ""


def test_without_the_ai_engine_the_button_to_press_is_install(window, monkeypatch):
    page = window("ai").pagine["ai"]
    ai = module("ai")
    monkeypatch.setattr(ai, "sh", lambda cmd, *a, **k: (3, "inactive\ndisabled\n", ""))
    for there, name in ((False, "primario"), (True, "")):
        monkeypatch.setattr(ai, "UNSLOTH_BIN", sys.executable if there else "/nonexistent")
        monkeypatch.setattr(ai, "BIN_UTENTE", sys.executable)
        page.aggiorna()
        assert page.b_aggiorna.objectName() == name
        assert not page.b_apri.isEnabled()
        assert page.b_reset.isHidden() is not there


@pytest.mark.parametrize("args, section", [
    (["--page", "fan"], "ventola"), (["--pagina", "ventola"], "ventola"), (["--page=games"], "giochi"), ([], "stato")])
def test_a_section_opens_by_its_english_name_and_by_the_old_one(monkeypatch, args, section):
    loader = importlib.machinery.SourceFileLoader("cc_launcher", str(APP / "skillfish-control-center"))
    launcher = importlib.util.module_from_spec(importlib.util.spec_from_loader("cc_launcher", loader))
    loader.exec_module(launcher)
    asked = []

    class Stop(Exception):
        pass

    def window(page, _file):
        asked.append(page)
        raise Stop
    monkeypatch.setattr(launcher, "Finestra", window)
    monkeypatch.setattr(launcher.style, "applica", lambda _app: None)
    monkeypatch.setattr(launcher, "QApplication", lambda _argv: app)
    monkeypatch.setattr(launcher.sys, "argv", ["skillfish-control-center"] + args)
    with pytest.raises(Stop):
        launcher.main()
    assert asked == [section] and section in [s[0] for s in cc_window.SEZIONI]


def test_every_section_has_its_module():
    for s in cc_window.SEZIONI:
        assert hasattr(module(s[4]), "Pagina"), s[0]


def test_the_pad_is_for_the_window_in_front(window, monkeypatch):
    w = window()
    first = w.attuale
    monkeypatch.setattr(QApplication, "activeWindow", staticmethod(lambda: None))
    w._dal_pad("sezione-succ")
    assert w.attuale == first, "a game is in front"
    monkeypatch.setattr(QApplication, "activeWindow", staticmethod(lambda: w))
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: w))
    w._dal_pad("sezione-succ")
    assert w.attuale == first, "a question is waiting"
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: None))
    w._dal_pad("sezione-succ")
    assert w.attuale != first


@pytest.mark.parametrize("grub, expected", [
    ("0", "7.3.11-skillfishos-x64"),
    ("gnulinux-advanced-aa>gnulinux-7.3.8-skillfishos-advanced-aa", "7.3.8-skillfishos"),
    ("gnulinux-advanced-aa>gnulinux-7.3.8-skillfishos-x64-advanced-aa", "7.3.8-skillfishos-x64"),
    ("Advanced options for SkillFishOS>SkillFishOS, with Linux 7.3.8-skillfishos", "7.3.8-skillfishos"),
    ("gnulinux-advanced-aa>gnulinux-7.1.0-gone-advanced-aa", "")])
def test_one_kernel_only_is_the_default(monkeypatch, grub, expected):
    kernel = module("kernel")
    names = ["7.3.8-skillfishos", "7.3.11-skillfishos-x64", "7.3.8-skillfishos-x64", "7.3.11-skillfishos"]
    monkeypatch.setattr(kernel.glob, "glob", lambda p: ["/boot/vmlinuz-" + n for n in names])
    found = kernel.installati()
    assert found == ["7.3.11-skillfishos-x64", "7.3.11-skillfishos", "7.3.8-skillfishos-x64", "7.3.8-skillfishos"]
    assert kernel.predefinito(grub, found) == expected


def test_the_default_kept_by_grub_is_read(monkeypatch):
    kernel = module("kernel")
    files = {"/etc/default/grub": 'GRUB_DEFAULT=saved\n', "/boot/grub/grubenv": "# GRUB\nsaved_entry=a>b\n####"}
    monkeypatch.setattr(kernel, "leggi_testo", lambda p: files.get(p, ""))
    assert kernel.grub_default() == "a>b"


def test_the_list_of_images_is_not_drawn_again_under_a_click(window, monkeypatch):
    iso = module("iso")
    mounted = [("/home/x/a.iso", "/dev/loop0", "/media/a")]
    monkeypatch.setattr(iso, "montate", lambda: list(mounted))
    w = window("iso")
    page = w.pagine["iso"]
    page.aggiorna()
    row = page.lista.itemAt(0).widget()
    page.aggiorna()
    assert page.lista.itemAt(0).widget() is row
    mounted.append(("/home/x/b.iso", "/dev/loop1", ""))
    page.aggiorna()
    assert page.lista.count() == 2


def test_the_wheel_scrolls_the_page_and_leaves_the_controls_alone(window):
    from PyQt6.QtCore import QPoint, QPointF, Qt
    from PyQt6.QtGui import QWheelEvent
    w = window("ai", answers={"ai-livello": {"ok": True}})
    page = w.pagine["ai"]
    before = (page.livello.currentIndex(), page.slot.value())

    def turn(widget):
        ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120), Qt.MouseButton.NoButton,
                         Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(widget, ev)
    for widget in (page.livello, page.slot, page.gtt):
        assert widget.focusPolicy() == Qt.FocusPolicy.StrongFocus
        turn(widget)
    assert (page.livello.currentIndex(), page.slot.value()) == before
    assert "ai-livello" not in w.demone.names()


def test_studio_answering_late_does_not_stop_the_window(window, monkeypatch):
    ai = module("ai")
    gate = threading.Event()
    where = []

    def studio(path, *a, **k):
        where.append(threading.current_thread() is threading.main_thread())
        gate.wait(5)
        return {"requires_password_change": False}
    monkeypatch.setattr(ai, "studio", studio)
    monkeypatch.setattr(ai, "chiave", lambda: "")
    page = window("ai").pagine["ai"]
    page.attivo = True
    start = time.monotonic()
    page._accesso(True)
    page._accesso(True)
    assert time.monotonic() - start < 1 and page.w_chiave.isHidden(), "nothing is asked before Studio has said who it is"
    gate.set()
    spin(lambda: not page.w_chiave.isHidden())
    assert where == [False]


def test_enter_does_not_send_over_an_answer_on_its_way(window):
    page = window("ai").pagine["ai"]
    page.b_invia.setEnabled(False)
    page.domanda.setText("again")
    page.domanda.returnPressed.emit()
    assert page.msgs == [] and page.domanda.text() == "again"


def test_a_recording_is_on_the_disk_while_it_is_made(window, monkeypatch, tmp_path):
    monitor = module("monitor")
    monkeypatch.setattr(monitor, "REC_DIR", str(tmp_path))
    asked = []
    monkeypatch.setattr(monitor, "sul_disco", lambda fh: asked.append(fh.name))
    page = window("monitor").pagine["monitor"]
    page._ferma_campionatore()
    page._rec_toggle(True)
    t0 = page._rec[3]
    for i in range(8):
        page._campione({"_t": t0 + i, "cpu_temp": 50.0 + i})
    lines = pathlib.Path(page._rec_path).read_text().splitlines()
    assert len(lines) == 3 + 8 and ",57.0" not in lines[3] and "57.0" in lines[-1]
    assert len(asked) == 2
    page._rec_toggle(False, riepilogo=False)


def test_a_long_recording_is_drawn_from_few_points_and_keeps_its_peaks():
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from sfcc.unit_chart import GraficoUnita
    g = GraficoUnita("Power", "W", [("a", "GPU", "#ffffff"), ("b", "CPU", "#ff0000")])
    g.resize(700, 220)
    rows = [(float(i), {"a": 50.0 + i % 7, "b": 20.0}) for i in range(20000)]
    rows[12345][1]["a"] = 210.0                          # one second
    g.carica(rows)
    g.grab()
    lines = g._tracce[1]
    assert len(lines["a"]) <= 2 * g.width() and len(lines["b"]) <= 2 * g.width()
    low, high = g._scala()
    a = g._area()
    peak = a.bottom() - (210.0 - low) / (high - low) * a.height()
    assert min(s.y1() for s in lines["a"]) == pytest.approx(peak)
    # moving the cursor works nothing out again, hiding a line does
    g.imposta_cursore(12345.2)
    g.grab()
    assert g._tracce[1] is lines and g.valore_a("a", 12345.2) == 210.0
    at = g._legenda["a"].center()
    QTest.mouseClick(g, Qt.MouseButton.LeftButton, pos=at)
    g.grab()
    assert set(g._tracce[1]) == {"b"} and g._scala()[1] < 100


def test_two_knots_never_share_a_clock():
    from sfcc.chart import CurvaVF
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    c = CurvaVF(autonomo=True)
    c.resize(900, 400)
    c.imposta([[350, 700], [1900, 950], [2000, 1000], [2100, 1050]])
    told = []
    c.cambiata.connect(lambda: told.append(1))

    def at(mhz, mv):
        return c._px(mhz, mv).toPoint()
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=at(1900, 950))
    QTest.mouseMove(c, at(2060, 950))                    # past the next one
    # the other button on the point that is being moved: it used to take it away
    QTest.mousePress(c, Qt.MouseButton.RightButton, pos=at(1995, 950))
    QTest.mouseMove(c, at(2060, 950))
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=at(2060, 950))
    assert [p[0] for p in c.punti] == [350, 1995, 2000, 2100]
    # a double click right below a knot adds nothing
    QTest.mouseDClick(c, Qt.MouseButton.LeftButton, pos=at(2100, 800))
    assert len(c.punti) == 4
    # a curve loaded while a point is held
    QTest.mousePress(c, Qt.MouseButton.LeftButton, pos=at(*c.punti[3]))
    c.imposta([[350, 700], [2100, 1050]])
    QTest.mouseMove(c, at(1500, 900))
    QTest.mouseRelease(c, Qt.MouseButton.LeftButton, pos=at(1500, 900))
    assert c.punti == [[350, 700], [2100, 1050]]


@pytest.mark.parametrize("apu, sampler, expected", [
    (True, {}, (30.0, None)),                                # the whole chip, never called GPU
    (True, {"apu_w": 29.1, "gpu_w": 3.6}, (29.1, 3.6)),
    (False, {}, (None, 30.0)),                               # a card of its own
])
def test_the_power_of_the_chip_is_not_called_gpu(monkeypatch, apu, sampler, expected):
    monitor = module("monitor")
    monkeypatch.setattr(monitor, "battito", lambda: {"quando": time.time(), "mhz": 350, "tetto": 2100,
                                                     "gradi": 40, "watt": 30.0, "carico": 0})
    monkeypatch.setattr(monitor, "potenze", lambda: dict(sampler))
    v = monitor.leggi_tutto(apu)
    assert (v.get("apu_w"), v.get("gpu_w")) == expected


def test_the_charts_of_the_regulators_are_there_only_with_their_readings(window, monkeypatch, tmp_path):
    monitor, common = module("monitor"), module("monitor").hwmon_valore.__globals__
    monkeypatch.setattr(monitor.Campionatore, "start", lambda self: None)
    p = window("monitor").pagine["monitor"]
    rare = [p.grafici["amp"], p.grafici["vin"]]
    sample = dict.fromkeys(monitor.REC_KEYS, None)
    sample.update(_t=1000.0, _threads=[], gpu_mv=900, vrm_temp=48.0)
    p._campione(dict(sample))
    assert [g.isHidden() for g in rare] == [True, True] and not p.grafici["fan"].isHidden()
    volts = p.grafici["volt"]

    def legend():
        return [k for k, _c, _v, _t in volts._voci(volts.fontMetrics(), 900, 0)]
    assert legend() == ["gpu_mv", "soc_mv"]

    chip = {"in0_input": 12130, "in1_input": 1042, "curr1_input": 12300, "curr2_input": 0, "temp1_input": 44000,
            "temp2_input": 51000}
    monkeypatch.setitem(common, "hwmon_valore", lambda name, what: chip.get(what) if name == "bc250_vrm" else None)
    read = common["regulators"]()
    assert read == {"vin": 12.13, "cpu_mv": 1042, "vrm_temp": 51.0, "cpu_a": 12.3, "gpu_a": 0.0}
    p._campione(dict(sample, _t=1001.0, **read))
    assert [g.isHidden() for g in rare] == [False, False] and legend() == ["gpu_mv", "soc_mv", "cpu_mv"]
    at = [p.g.getItemPosition(p.g.indexOf(w)) for w in p.in_page + [p.barre]]
    assert len({(r, c) for r, c, _h, _w in at}) == len(at) and at[-1][0] > at[-2][0]

    # a recording made elsewhere has no such columns, and its charts go away
    (tmp_path / "old.sfmon").write_text("t_sec,gpu_mv\n0,900\n1,905\n")
    p._carica(str(tmp_path / "old.sfmon"))
    assert [g.isHidden() for g in rare] == [True, True]
    monkeypatch.setitem(common, "hwmon_valore", lambda name, what: None)
    assert common["regulators"]() == {}


def test_the_problem_report_is_shown_before_anything_is_done_with_it(window, monkeypatch, tmp_path):
    from PyQt6.QtWidgets import QApplication, QFileDialog
    w = window("stato")
    report = sys.modules["sfcc.report"]
    answers = {"ok": True, "text": "## SkillFishOS report\n\n### System"}

    class Helper:
        def cmd(self, **kw):
            assert kw == {"cmd": "report"}
            return dict(answers)

    def opened():
        d = report.ReportWindow(Helper(), w)
        assert not d.b_copy.isEnabled()
        end = time.time() + 10
        while time.time() < end and "…" in d.text.toPlainText():
            QApplication.processEvents()
            time.sleep(0.01)
        return d
    d = opened()
    d.b_copy.click()
    assert QApplication.clipboard().text() == answers["text"] and d.said.text()
    out = tmp_path / "r.md"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    d.b_save.click()
    assert out.read_text(encoding="utf-8") == answers["text"]
    d.close()

    # closed while it is still collecting: the rest of the program goes on
    gate = threading.Event()
    slow = type("Slow", (), {"cmd": lambda self, **kw: gate.wait(10) and dict(answers)})()
    d = report.ReportWindow(slow, w)
    d.show()
    d.close()
    for _ in range(20):
        QApplication.processEvents()
        QApplication.sendPostedEvents(None, 52)     # DeferredDelete
    gate.set()
    spin(lambda: not cc_helper.lavori_in_corso())

    # no password: what this user can read is better than nothing
    answers.clear()
    answers.update(ok=False, annullato=True, err="no")
    script = tmp_path / "skillfish-report"
    script.write_text("#!/bin/sh\necho 'seen by the user'\n")
    script.chmod(0o755)
    monkeypatch.setattr(report, "COMMAND", str(script))
    d = opened()
    assert d.text.toPlainText() == "seen by the user\n" and d.b_copy.isEnabled()
    d.close()
    # a helper that failed says why, and there is nothing to copy
    answers.clear()
    answers.update(ok=False, err="broken")
    d = opened()
    assert d.text.toPlainText() == "broken" and not d.b_copy.isEnabled()
    d.close()


def test_a_sensor_that_appears_keeps_the_ticks_not_saved(window):
    p = window("ventola").pagine["ventola"]
    p.conf = {"sorgente": ["cpu"]}

    def sensor(key):
        return {"key": key, "label": key, "type": "temp", "value": 40.0}
    p._riempi_sorgente([sensor("cpu"), sensor("gpu")])
    p.caselle_sorgente["cpu"].setChecked(False)
    p.caselle_sorgente["gpu"].setChecked(True)
    p._riempi_sorgente([sensor("cpu"), sensor("gpu"), sensor("nvme")])
    assert {k: c.isChecked() for k, c in p.caselle_sorgente.items()} == {"cpu": False, "gpu": True, "nvme": False}


# ------------------------------------------------------------- the quick AI chat --
@pytest.fixture()
def chat(window, monkeypatch):
    """The AI page in front of a made-up engine: chat.say("...") and what it answered."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Engine(BaseHTTPRequestHandler):
        words, asked, refuse, go = [], [], False, threading.Event()

        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            Engine.asked.append([m["role"] + ":" + m["content"] for m in body["messages"]])
            self.send_response(400 if Engine.refuse else 200)
            self.end_headers()
            if Engine.refuse:
                self.wfile.write(b'{"detail": "the context is full"}')
                return
            try:
                for w in Engine.words:
                    if w is None:
                        Engine.go.wait(10)
                        continue
                    self.wfile.write(b"data: " + (w if isinstance(w, bytes) else json.dumps(
                        {"choices": [{"delta": {"content": w}}]}).encode()) + b"\n\n")
                    self.wfile.flush()
            except OSError:
                pass                    # the window stopped it
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Engine)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    ai = module("ai")
    monkeypatch.setattr(ai, "UNSLOTH_URL", "http://127.0.0.1:%d" % httpd.server_address[1])
    page = window("ai").pagine["ai"]
    page.timer.stop()
    spin(lambda: not cc_helper.lavori_in_corso())
    page.attivo, page.chiave = True, "sk-x"
    page.modello.addItem("m")
    page.modello.setCurrentText("m")

    def say(text):
        page.domanda.setText(text)
        page.b_invia.click()
    page.engine, page.say = Engine, say
    yield page
    Engine.go.set()
    httpd.shutdown()
    httpd.server_close()


def test_the_quick_chat_writes_while_the_model_does(chat):
    chat.engine.words = ["\n", "Ci", "ao\n", None, "bello", b"[DONE]"]
    chat.say("hi")
    spin(lambda: "Ciao" in chat.risposta.toPlainText())
    assert chat._scrive and "bello" not in chat.risposta.toPlainText()       # still going
    chat.engine.go.set()
    spin(lambda: not chat._scrive)
    assert chat.risposta.toPlainText() == "> hi\nCiao\nbello\n"
    assert "tok/s" in chat.r_velocita.text()
    chat.engine.words = ["ok", b"[DONE]"]
    chat.say("again")
    spin(lambda: not chat._scrive)
    assert chat.engine.asked[-1] == ["user:hi", "assistant:Ciao\nbello", "user:again"]


def test_the_quick_chat_can_be_stopped(chat):
    chat.engine.words = ["one", None, "two", b"[DONE]"]
    chat.say("hi")
    spin(lambda: "one" in chat.risposta.toPlainText())
    chat.b_invia.click()
    assert not chat._scrive and chat.msgs[-1] == {"role": "assistant", "content": "one"}
    chat.engine.go.set()
    spin(lambda: not cc_helper.lavori_in_corso())
    assert "two" not in chat.risposta.toPlainText()


def test_a_question_without_an_answer_does_not_stay(chat):
    chat.engine.refuse = True
    chat.say("hi")
    spin(lambda: not chat._scrive)
    assert "the context is full" in chat.risposta.toPlainText() and chat.msgs == []
    chat.engine.refuse, chat.engine.words = False, ["half"]
    chat.say("hi")
    spin(lambda: not chat._scrive)
    assert "⚠" in chat.risposta.toPlainText() and chat.msgs[-1]["content"] == "half"


def test_what_needs_attention_is_said_on_the_status_page(window, monkeypatch):
    status = module("status")
    found = [{"id": "newer-kernel", "it": "Il kernel %s, non il %s.", "en": "Kernel %s, not %s.", "values": ["7.4.10", "7.4.9"],
              "page": "kernel", "user": True},
             {"id": "unclean", "it": "x", "en": "x", "values": [], "page": "", "user": False}]
    monkeypatch.setattr(status.health, "findings", lambda: list(found))
    w = window("stato")
    page = w.pagine["stato"]

    def said():
        return [e.text() for e in page.c_health.findChildren(status.QLabel) if "7.4.10" in e.text()]
    page._checked = None
    page._check()
    spin(said)
    assert not page.c_health.isHidden() and len(said()) == 1 and "x" not in said()
    [go] = [b for b in page.c_health.findChildren(status.QPushButton) if b.text().strip() == w.bottoni["kernel"].text().strip()]
    go.click()
    assert w.bottoni["kernel"].isChecked()
    # a minute later it has been put right
    found.clear()
    page._check()
    assert not page.c_health.isHidden()         # not asked again so soon
    page._checked -= status.CHECK_EVERY + 1
    page._check()
    spin(page.c_health.isHidden)
    # a check that fails leaves things as they are
    page._show_health(OSError("x"))
    assert page.c_health.isHidden()
