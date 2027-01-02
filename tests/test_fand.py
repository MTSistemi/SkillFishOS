"""Tests for the fan daemon's decisions. No hardware, no root, no PWM written.

This is the most safety-critical pure logic in the project after the GPU
governor: get it wrong and a board cooks. The tests are therefore written the
way the code is -- around the ways it can be wrong, not the ways it works.

The four that matter:

* emergency must not go through the curve at all. A curve whose last point is
  70% would otherwise cap the fan at 70% while the chip passes 90 C.
* the minimum must survive everything. Many 3-wire fans stop below a threshold
  and do not restart until the PWM climbs well past it, so "0% because it is
  cold" is a trap that ends with a stopped fan and no tachometer.
* anticipation must only ever add. A falling temperature is not a reason to
  slow down right now; that is the curve's job, with hysteresis.
* an unknown game must be treated as heavy. Being wrong upwards costs one
  minute of fan noise once; being wrong downwards costs heat exactly when the
  most heat is arriving.
"""
import io
import json
import importlib.machinery
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DAEMON = ROOT / "apps" / "fan" / "skillfish-fand"
SHARED = ROOT / "system" / "usr" / "share" / "skillfish"

# The daemon and its helper import hwmon from /usr/share/skillfish. Loaded here
# first, it is the copy of the repository: with the packages installed the tests
# would otherwise check the code of the machine, and on a CI runner find none.
sys.path.insert(0, str(SHARED))
sys.modules.pop("hwmon", None)
import hwmon  # noqa: E402


@pytest.fixture()
def fand(tmp_path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader("skillfish_fand", str(DAEMON))
    spec = importlib.util.spec_from_loader("skillfish_fand", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    # nothing in the tests may touch the real system, or wait for a real chip
    monkeypatch.setattr(mod.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(mod, "CONF", str(tmp_path / "ventola.json"))
    monkeypatch.setattr(mod, "STATO", str(tmp_path / "stato.json"))
    monkeypatch.setattr(mod, "ORIGINALE", str(tmp_path / "originale.json"))
    monkeypatch.setattr(mod, "ORIGINALE_SH", str(tmp_path / "originale.txt"))
    monkeypatch.setattr(mod, "ANSWERED", str(tmp_path / "answered.json"))
    monkeypatch.setattr(mod, "APPRESI", str(tmp_path / "appresi.json"))
    monkeypatch.setattr(mod, "CATALOGO", str(tmp_path / "catalogo.json"))
    return mod


CURVE = [(40, 30), (55, 40), (65, 60), (75, 85), (85, 100)]


def test_curve_interpolates_between_points(fand):
    assert fand.interpola(CURVE, 40) == 30
    assert fand.interpola(CURVE, 55) == 40
    assert fand.interpola(CURVE, 60) == 50      # halfway between 40 and 60
    assert fand.interpola(CURVE, 85) == 100


def test_curve_is_never_extrapolated(fand):
    """Below the first point and above the last, the curve holds.

    Extrapolating downwards would invent fan speeds slower than anything the
    user drew.
    """
    assert fand.interpola(CURVE, -20) == 30
    assert fand.interpola(CURVE, 200) == 100


def test_empty_curve_means_full_speed(fand):
    assert fand.interpola([], 30) == 100


def demone(fand, **conf):
    import io as _io
    import json as _json
    base = {"attivo": True, "pwm": "test:pwm1", "sorgente": ["test:temp1"],
            "curva": [list(p) for p in CURVE], "minimo": 30, "isteresi": 3,
            "emergenza": 88}
    base.update(conf)
    with _io.open(fand.CONF, "w", encoding="utf-8") as f:
        f.write(_json.dumps(base))
    return fand.Demone()


def test_emergency_ignores_the_curve(fand):
    """A curve that tops out at 70% must not cap the fan during an emergency."""
    d = demone(fand, curva=[[40, 30], [80, 70]], emergenza=88)
    assert d.decidi(90.0, time.time(), False) == 100.0
    assert "emergency" in d.motivo


def test_no_temperature_means_full_speed(fand):
    """The chip vanished, or every source went implausible.

    Without this the fan would sit on the last value written, forever.
    """
    d = demone(fand)
    assert d.decidi(None, time.time(), False) == 100.0


def test_minimum_wins_over_a_cold_curve(fand):
    d = demone(fand, curva=[[40, 0], [80, 100]], minimo=35)
    assert d.decidi(20.0, time.time(), False) == 35


def test_minimum_cannot_be_configured_below_the_floor(fand):
    """A fan that stops does not restart on its own. 0% is not an option."""
    d = demone(fand, minimo=0)
    assert d.conf["minimo"] == fand.SOGLIA_MINIMA


def test_anticipation_raises_the_fan_before_the_heat(fand):
    d = demone(fand)
    now = time.time()
    # two degrees per second for six seconds: a game just started
    d.storia_t = [(now - 6 + i, 50.0 + 2.0 * i) for i in range(7)]
    calmo = fand.interpola(CURVE, 62.0)
    assert d.decidi(62.0, now, False) > calmo
    assert "anticipating" in d.motivo


def test_anticipation_never_lowers_the_fan(fand):
    """Falling fast is not a reason to slow down now."""
    d = demone(fand, isteresi=0)
    now = time.time()
    d.storia_t = [(now - 6 + i, 80.0 - 3.0 * i) for i in range(7)]
    assert d.decidi(62.0, now, False) == pytest.approx(fand.interpola(CURVE, 62.0))


def test_power_slope_adds_anticipation_on_its_own(fand):
    """Watts rise before degrees do: they are the cause, not the effect."""
    d = demone(fand)
    now = time.time()
    d.storia_t = [(now - 6 + i, 62.0) for i in range(7)]        # flat
    d.storia_w = [(now - 6 + i, 20.0 + 8.0 * i) for i in range(7)]  # 8 W/s
    assert d.decidi(62.0, now, False) > fand.interpola(CURVE, 62.0)


def test_hysteresis_holds_the_fan_through_sensor_jitter(fand):
    d = demone(fand, isteresi=5)
    now = time.time()
    d.ultimo_duty = fand.interpola(CURVE, 70.0)
    # half a degree down is jitter, not cooling
    assert d.decidi(69.5, now, False) == d.ultimo_duty
    # ten degrees down is real
    assert d.decidi(60.0, now + 5, False) < d.ultimo_duty


def test_precooling_lifts_the_floor_but_emergency_still_wins(fand):
    d = demone(fand)
    now = time.time()
    duty = d.decidi(45.0, now, True)
    assert duty >= d.conf["predittivo"]["preraffredda"]
    assert d.decidi(95.0, now, True) == 100.0


def test_a_broken_config_falls_back_instead_of_dying(fand):
    """The daemon is also the emergency: refusing to start is the worst option."""
    import io as _io
    with _io.open(fand.CONF, "w", encoding="utf-8") as f:
        f.write("{ this is not json")
    c = fand.carica_conf()
    assert c["attivo"] is False          # hands the fan back to the chip
    assert c["curva"]


def test_unknown_game_is_treated_as_heavy(fand):
    g = fand.Giochi(fand.CONF_PREDEFINITA)
    assert g.peso("Some Game Nobody Measured Yet") is True


def test_a_measured_light_game_stops_pre_cooling(fand):
    """This is the Cyberpunk / Roblox distinction, and it is measured, not guessed."""
    g = fand.Giochi(fand.CONF_PREDEFINITA)
    g.appresi = {"Roblox": {"picco_watt": 18.0},
                 "Cyberpunk 2077": {"picco_watt": 62.0}}
    assert g.peso("Roblox") is False
    assert g.peso("Cyberpunk 2077") is True


def test_measurement_beats_the_shipped_catalogue(fand):
    """What this machine actually did outranks what we guessed for everyone."""
    g = fand.Giochi(fand.CONF_PREDEFINITA)
    g.catalogo = {"Some Title": {"pesante": True}}
    g.appresi = {"Some Title": {"picco_watt": 12.0}}
    assert g.peso("Some Title") is False


def _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=1):
    """A pwm/pwm_enable pair on disk, standing in for /sys."""
    pwm = tmp_path / "pwm2"
    pwm.write_text(str(value))
    (tmp_path / "pwm2_enable").write_text(str(mode))

    class FakePwm:
        chiave = "test.0:pwm2"
        percorso = str(pwm)

    # patched on the module object, not by dotted name: the daemon is loaded
    # with exec_module and never lands in sys.modules, so a string target
    # cannot find it.
    monkeypatch.setattr(fand.hwmon, "elenca", lambda: ([], [FakePwm()]))
    return pwm


def test_the_firmware_value_is_captured_once_per_boot(fand, tmp_path, monkeypatch):
    """Found by testing, not by reading: this one bit for real.

    After a SIGKILL systemd restarts the daemon, which re-reads the PWM and
    finds OUR value in it -- and records that as "the original". Restart after
    restart the firmware's value is lost, and "put things back" comes to mean
    "put our own value back". Worse for the MODE: the chip may have been
    governing the fan itself (mode 2), and we would leave it on mode 1 with
    nobody in charge, which is a fan nailed to a fixed number forever.
    """
    _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)

    primo = fand.Uscita("test.0:pwm2")
    assert primo.prendi()
    assert primo.originale["valore"] == 94
    assert primo.originale["modo"] == 2
    primo.scrivi(100)                       # now the file holds 255, not 94

    # the daemon is killed and restarted: a second Uscita over the same output
    secondo = fand.Uscita("test.0:pwm2")
    assert secondo.prendi()
    assert secondo.originale["valore"] == 94, "recorded our own value as the original"
    assert secondo.originale["modo"] == 2

    secondo.rilascia()
    assert (tmp_path / "pwm2").read_text() == "94"
    assert (tmp_path / "pwm2_enable").read_text() == "2"


def test_restore_from_outside_survives_a_dead_process(fand, tmp_path, monkeypatch):
    """ExecStopPost is the only path that runs after a SIGKILL."""
    _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    u = fand.Uscita("test.0:pwm2")
    u.prendi()
    u.scrivi(100)
    assert (tmp_path / "pwm2").read_text() == "255"

    # the process is gone; only the file is left
    fand.ripristina_da_fuori()
    assert (tmp_path / "pwm2").read_text() == "94"
    assert (tmp_path / "pwm2_enable").read_text() == "2"


def test_value_is_restored_before_the_mode(fand, tmp_path, monkeypatch):
    """Order matters: mode first would let the chip apply OUR value for an instant."""
    _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    u = fand.Uscita("test.0:pwm2")
    u.prendi()
    u.scrivi(100)
    ordine = []
    vero = fand.Uscita._scrivi

    def spia(percorso, valore):
        ordine.append(percorso.split("/")[-1])
        return vero(percorso, valore)

    monkeypatch.setattr(fand.Uscita, "_scrivi", staticmethod(spia))
    u.rilascia()
    assert ordine == ["pwm2", "pwm2_enable"]


@pytest.mark.parametrize("cmdline,expected", [
    ("/home/u/.local/share/Steam/steamapps/common/Cyberpunk 2077/bin/x64/game.exe",
     "Cyberpunk 2077"),
    # the Flatpak Steam, which is what SkillFishOS actually ships
    ("/home/u/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/"
     "common/Black Myth Wukong Benchmark Tool/b1.exe",
     "Black Myth Wukong Benchmark Tool"),
    # Proton and the runtimes live in the same folder and are not games
    ("/x/steamapps/common/Proton - Experimental/proton waitforexitandrun", ""),
    ("/x/steamapps/common/SteamLinuxRuntime_sniper/_v2-entry-point", ""),
    ("/usr/bin/firefox", ""),
    # how Steam really starts a Windows game, and how its process looks after
    ("/s/SteamLaunch AppId=1091500 -- /s/steamapps/common/SteamLinuxRuntime_sniper/_v2-entry-point "
     "--verb=waitforexitandrun -- /s/steamapps/common/Proton 10.0/proton waitforexitandrun "
     "/s/steamapps/common/Cyberpunk 2077/REDprelauncher.exe", "Cyberpunk 2077"),
    ("Z:\\home\\u\\.local\\share\\Steam\\steamapps\\common\\Cyberpunk 2077\\bin\\x64\\Cyberpunk2077.exe",
     "Cyberpunk 2077"),
    ("/x/steamapps/common/SteamWorld Dig/game", "SteamWorld Dig"),
])
def test_game_name_from_command_line(fand, cmdline, expected):
    assert fand.Giochi._nome_gioco(cmdline) == expected


# --------------------------------------------------------- memory pressure
# On 06-07/12/2026 the bc250-dev ran out of memory for hours. The daemon missed
# WatchdogSec eleven times, and the Python restore in ExecStopPost timed out
# too. The tests below pin down the three things changed because of it.

RESTORE = ROOT / "apps" / "fan" / "skillfish-fand-restore"


def test_restore_line_is_written_for_the_shell_script(fand, tmp_path, monkeypatch):
    """The sh restore cannot parse JSON: the daemon keeps a one-line copy."""
    pwm = _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    u = fand.Uscita("test.0:pwm2")
    assert u.prendi()
    assert (tmp_path / "originale.txt").read_text() == "%s 94 2\n" % pwm


def test_restore_line_is_written_even_when_the_json_already_exists(fand, tmp_path, monkeypatch):
    """A daemon upgraded from a version that only wrote the JSON finds the JSON
    on restart and must still leave the line behind for the new restore."""
    _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    fand.Uscita("test.0:pwm2").prendi()
    (tmp_path / "originale.txt").unlink()
    fand.Uscita("test.0:pwm2").prendi()
    assert (tmp_path / "originale.txt").exists()


def test_release_forgets_both_records(fand, tmp_path, monkeypatch):
    _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    u = fand.Uscita("test.0:pwm2")
    u.prendi()
    u.rilascia()
    assert not (tmp_path / "originale.json").exists()
    assert not (tmp_path / "originale.txt").exists()


@pytest.mark.skipif(sys.platform.startswith("win") or shutil.which("sh") is None,
                    reason="needs a POSIX sh")
def test_shell_restore_hands_the_fan_back(fand, tmp_path, monkeypatch):
    """The real script, pointed at the test files instead of /run and /sys."""
    _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    u = fand.Uscita("test.0:pwm2")
    u.prendi()
    u.scrivi(100)
    assert (tmp_path / "pwm2").read_text() == "255"

    script = RESTORE.read_text()
    script = script.replace("/run/skillfish/ventola-originale.txt",
                            str(tmp_path / "originale.txt"))
    script = script.replace("/run/skillfish/ventola-originale.json",
                            str(tmp_path / "originale.json"))
    script = script.replace("/sys/*) ;;", "%s/*) ;;" % tmp_path)
    copia = tmp_path / "restore.sh"
    copia.write_text(script)
    r = subprocess.run(["sh", str(copia)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "pwm2").read_text().strip() == "94"
    assert (tmp_path / "pwm2_enable").read_text().strip() == "2"
    assert not (tmp_path / "originale.txt").exists()


@pytest.mark.skipif(sys.platform.startswith("win") or shutil.which("sh") is None,
                    reason="needs a POSIX sh")
def test_shell_restore_refuses_to_write_outside_sys(tmp_path):
    """It runs as root: a tampered record must not become a write anywhere."""
    bersaglio = tmp_path / "not-sysfs"
    bersaglio.write_text("keep")
    (tmp_path / "originale.txt").write_text("%s 0 1\n" % bersaglio)
    script = RESTORE.read_text().replace("/run/skillfish/ventola-originale.txt",
                                         str(tmp_path / "originale.txt"))
    copia = tmp_path / "restore.sh"
    copia.write_text(script)
    r = subprocess.run(["sh", str(copia)], capture_output=True, text=True)
    assert r.returncode != 0
    assert bersaglio.read_text() == "keep"


def test_command_lines_are_read_once_per_process(fand, monkeypatch):
    """Reading /proc/<pid>/cmdline reads the other process's memory, which waits
    for the disk when that process is in swap. It used to happen for every
    process every second; now only for processes not seen before."""
    vivi = ["1", "200", "300"]
    letture = []
    vero_open = fand.io.open

    class Finto(object):
        def __init__(self, pid):
            self.pid = pid

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return "/x/steamapps/common/Game %s/g.exe\x00" % self.pid

    def finto_open(percorso, *a, **k):
        if str(percorso).startswith("/proc/"):
            pid = str(percorso).split("/")[2]
            letture.append(pid)
            return Finto(pid)
        return vero_open(percorso, *a, **k)

    monkeypatch.setattr(fand.os, "listdir",
                        lambda p: list(vivi) + ["self", "meminfo"] if p == "/proc" else [])
    monkeypatch.setattr(fand.io, "open", finto_open)

    g = fand.Giochi(fand.CONF_PREDEFINITA)
    assert len(g._processi()) == 3
    assert sorted(letture) == ["1", "200", "300"]

    letture.clear()
    g._processi()
    assert letture == [], "command lines re-read for processes already seen"

    vivi.remove("200")
    vivi.append("400")
    righe = dict(g._processi())
    assert letture == ["400"]
    assert "200" not in righe and "400" in righe
    assert "200" not in g._righe, "a dead pid must be forgotten"


# ------------------------------------------------- second reading, 29/12/2026
@pytest.mark.parametrize("broken", [
    {"minimo": "abc"}, {"emergenza": [], "isteresi": {}}, {"predittivo": "yes"},
    {"predittivo": {"finestra": None, "guadagno": "x"}}, {"curva": [["a", 1], 5, [40, 30]]},
    {"curva": 7, "sorgente": "x", "pwm": 3}, {"emergenza": float("nan")},
])
def test_wrong_values_in_the_config_become_the_default_ones(fand, broken):
    import json
    with open(fand.CONF, "w") as f:
        json.dump(broken, f)
    d = fand.Demone()
    assert 20 <= d.conf["minimo"] <= 100
    assert 50 <= d.conf["emergenza"] <= 105
    assert 20 <= d.decidi(60.0, 1.0, False) <= 100
    assert d.temperatura({}) is None


class Sensor(object):
    tipo = "temp"
    unita = "C"

    def __init__(self, v):
        self.v = v

    percorso = "/proc/self/stat"
    sleeping = False

    def leggi(self):
        return self.v

    def asleep(self):
        return self.sleeping

    def etichetta(self, _):
        return "x"


def test_a_sensor_that_stops_answering_means_full_speed_even_if_another_is_cool(fand, monkeypatch):
    now = [100.0]
    monkeypatch.setattr(fand.time, "monotonic", lambda: now[0])
    d = fand.Demone()
    d.conf["sorgente"] = ["cpu", "ssd", "gone"]
    cpu, ssd = Sensor(80.0), Sensor(40.0)
    assert d.temperatura({"cpu": cpu, "ssd": ssd}) == 80.0
    cpu.v = None
    now[0] += 1
    assert d.temperatura({"cpu": cpu, "ssd": ssd}) == 80.0, "one failed read is not a fault"
    now[0] += 5
    assert d.temperatura({"cpu": cpu, "ssd": ssd}) is None
    cpu.v = 70.0
    assert d.temperatura({"cpu": cpu, "ssd": ssd}) == 70.0


def test_a_card_asleep_and_a_disk_taken_out_do_not_raise_the_fan(fand, monkeypatch):
    now = [100.0]
    monkeypatch.setattr(fand.time, "monotonic", lambda: now[0])
    d = fand.Demone()
    d.conf["sorgente"] = ["0000:00:18.3:temp1", "0000:03:00.0:temp1", "nvme0:temp1", "2:0:0:0:temp1"]
    cpu, gpu, ssd, usb = (Sensor(v) for v in (50.0, 60.0, 40.0, 30.0))
    seen = dict(zip(d.conf["sorgente"], (cpu, gpu, ssd, usb)))
    assert d.temperatura(seen) == 60.0
    gpu.v, gpu.sleeping = None, True
    usb.v, usb.percorso = None, "/nonexistent/temp1_input"
    del seen["nvme0:temp1"]
    for _ in range(20):
        now[0] += 1
        assert d.temperatura(seen) == 50.0
    assert d.silent == ["nvme0:temp1", "2:0:0:0:temp1"]
    # it wakes up, and the first reading fails: that is not a fault yet
    gpu.sleeping = False
    now[0] += 1
    assert d.temperatura(seen) == 50.0
    now[0] += 5
    assert d.temperatura(seen) is None
    # nobody else answers: a card asleep is not a reason to stay slow
    gpu.sleeping, cpu.v = True, None
    now[0] += 5
    assert d.temperatura(seen) is None


def test_a_card_asleep_stays_known_when_the_sensors_are_listed_again(fand, monkeypatch, tmp_path):
    # the whole way, from the files of the kernel: the list is made again every ten
    # seconds, and a card that refuses to be read must not drop out of it
    now = [100.0]
    monkeypatch.setattr(fand.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(fand.hwmon, "BASE", str(tmp_path))
    for n, chip, value in ((0, "k10temp", "50000"), (1, "amdgpu", "60000")):
        d = tmp_path / ("hwmon%d" % n)
        (d / "device" / "power").mkdir(parents=True)
        (d / "name").write_text(chip)
        (d / "temp1_input").write_text(value)
        (d / "device" / "power" / "runtime_status").write_text("active")
    d = fand.Demone()
    canali, _ = d._canali()
    d.conf["sorgente"] = sorted(canali)
    assert len(canali) == 2 and d.temperatura(canali) == 60.0
    card = tmp_path / "hwmon1"
    (card / "temp1_input").write_text("")            # as a read that fails: no number
    (card / "device" / "power" / "runtime_status").write_text("suspended")
    for _ in range(3):
        now[0] += 10
        assert d.temperatura(d._canali()[0]) == 50.0
    assert d.silent == []
    # awake and still without an answer: that one is a fault
    (card / "device" / "power" / "runtime_status").write_text("active")
    for _ in range(3):
        now[0] += 10
        t = d.temperatura(d._canali()[0])
    assert t is None


def test_a_sensor_lost_before_a_restart_is_still_lost_after(fand, monkeypatch):
    now = [100.0]
    monkeypatch.setattr(fand.time, "monotonic", lambda: now[0])
    d = fand.Demone()
    cpu, ssd = Sensor(80.0), Sensor(40.0)
    d.conf["sorgente"] = ["cpu", "ssd", "never"]
    assert d.temperatura({"cpu": cpu, "ssd": ssd}) == 80.0 and d.silent == ["never"]
    cpu.v = None
    d = fand.Demone()
    d.conf["sorgente"] = ["cpu", "ssd", "never"]
    assert d.temperatura({"cpu": cpu, "ssd": ssd}) == 40.0
    now[0] += 5
    assert d.temperatura({"cpu": cpu, "ssd": ssd}) is None and d.silent == ["cpu", "never"]
    for damage in ("7", "{half", "null", '{"sources": 7}'):
        pathlib.Path(fand.ANSWERED).write_text(damage)
        assert fand.Demone().sources == {}


def test_the_fan_is_taken_back_and_a_refusal_needs_three_rounds(fand, tmp_path, monkeypatch):
    pwm = _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    mode = tmp_path / "pwm2_enable"
    u = fand.Uscita("test.0:pwm2")
    u.prendi()
    u.scrivi(50)
    mode.write_text("2")                # what a sleep does
    u.scrivi(100)
    assert mode.read_text() == "1" and pwm.read_text() == "255"
    assert not u.rifiutato
    for n in range(3):
        assert not u.rifiutato
        pwm.write_text("51")            # the firmware puts its own back
        u.scrivi(100)
    assert u.rifiutato
    u.scrivi(100)
    assert not u.rifiutato


def test_an_output_with_a_new_path_keeps_the_value_of_the_firmware(fand, tmp_path, monkeypatch):
    _fake_pwm(fand, tmp_path, monkeypatch, value=94, mode=2)
    fand.Uscita("test.0:pwm2").prendi()
    other = tmp_path / "hwmon9"
    other.mkdir()
    pwm = _fake_pwm(fand, other, monkeypatch, value=200, mode=1)
    u = fand.Uscita("test.0:pwm2")
    u.prendi()
    assert (u.originale["valore"], u.originale["modo"], u.originale["percorso"]) == (94, 2, str(pwm))
    assert (tmp_path / "originale.txt").read_text() == "%s 94 2\n" % pwm


def test_the_graph_starts_again_when_the_clock_is_set(fand):
    d = fand.Demone()
    for s in (1000, 1001, 1003):
        d._segna("k", s, 1)
    assert d.storia["k"] == {"t0": 1000, "v": [1, 1, None, 1]}
    d._segna("k", 1003, 2)
    assert len(d.storia["k"]["v"]) == 4
    d._segna("k", 1790000000, 3)
    assert d.storia["k"] == {"t0": 1790000000, "v": [3]}
    d._segna("k", 1789990000, 4)
    assert d.storia["k"] == {"t0": 1789990000, "v": [4]}


def test_a_short_session_does_not_make_a_game_light(fand, monkeypatch):
    now, running = [100.0], []
    monkeypatch.setattr(fand.time, "monotonic", lambda: now[0])
    g = fand.Giochi(fand.CONF_PREDEFINITA)
    monkeypatch.setattr(g, "_processi", lambda: list(running))
    line = "/x/steamapps/common/Big/g"

    def session(seconds, watt):
        running[:] = [("1", line)]
        g.aggiorna(watt)
        now[0] += seconds
        running.append(("2", line))
        starting = g.aggiorna(watt)
        running[:] = []
        g.aggiorna(watt)
        now[0] += 1
        return starting

    session(10, 20.0)
    assert g.peso("Big") is True and "Big" not in g.appresi
    assert session(600, 80.0) is False, "a second process is not a second start"
    assert g.appresi["Big"]["picco_watt"] == 80.0
    session(10, 20.0)
    assert g.appresi["Big"]["picco_watt"] == 80.0
    session(600, 20.0)
    assert g.peso("Big") is False


# ---- the output of older releases, and what the windows propose ----

class Channel(Sensor):
    modo, valore = 2, 127

    def __init__(self, chip, key, kind, index, value):
        Sensor.__init__(self, value)
        self.chip, self.chiave_chip, self.tipo, self.indice = chip, key, kind, index
        self.chiave = "%s:%s%d" % (key, kind, index)


def test_the_daemon_moves_from_pwm6_to_the_fan_that_turns_and_stays_there(fand, monkeypatch):
    import json
    monkeypatch.setattr(hwmon, "is_bc250", lambda: True)
    key = "nct6687.2592"
    fans = [Channel("nct6686", key, "fan", i, 1300 if i == 2 else 0) for i in (2, 6)]
    canali = {c.chiave: c for c in fans + [Channel("k10temp", "k10temp.0", "temp", 1, 45.0)]}
    pwm = {p.chiave: p for p in (Channel("nct6686", key, "pwm", i, 0) for i in (2, 6))}
    d = demone(fand, attivo=False, pwm=key + ":pwm6", sorgente=[])
    d.giro(canali, pwm)
    state = json.loads(pathlib.Path(fand.STATO).read_text())
    assert state["pwm"] == key + ":pwm2" and state["sorgente"] == ["k10temp.0:temp1"]
    # the board drives the fan: its value and the temperature, not "no temperature, 100 %"
    assert state["temperatura"] == 45.0 and state["duty"] == 49.8 and not state["in_controllo"]
    fans[0].v = 0                          # it stops: not a reason to go back
    d.giro(canali, pwm)
    assert d.conf["pwm"] == key + ":pwm2"
    # the graphics driver arrives later: it is proposed too
    canali["amdgpu.0:temp1"] = Channel("amdgpu", "amdgpu.0", "temp", 1, 50.0)
    d.giro(canali, pwm)
    assert d.conf["sorgente"] == ["k10temp.0:temp1", "amdgpu.0:temp1"]


def test_a_fan_that_stops_for_a_moment_keeps_its_output(fand, monkeypatch):
    monkeypatch.setattr(hwmon, "is_bc250", lambda: True)
    key = "nct6687.2592"
    fans = [Channel("nct6686", key, "fan", i, 1300) for i in (2, 6)]
    canali = {c.chiave: c for c in fans + [Channel("k10temp", "k10temp.0", "temp", 1, 45.0)]}
    pwm = {p.chiave: p for p in (Channel("nct6686", key, "pwm", i, 0) for i in (2, 6))}
    d = demone(fand, attivo=False, pwm=key + ":pwm6", sorgente=[])
    d.giro(canali, pwm)
    fans[1].v = 0
    d.giro(canali, pwm)
    assert d.conf["pwm"] == key + ":pwm6"


@pytest.fixture
def helper(monkeypatch, tmp_path):
    loader = importlib.machinery.SourceFileLoader("skillfish_fan_helper", str(DAEMON.with_name("skillfish-fan-helper")))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("skillfish_fan_helper", loader))
    loader.exec_module(m)
    monkeypatch.setattr(m, "CONF", str(tmp_path / "ventola.json"))
    monkeypatch.setattr(m, "ETICHETTE", str(tmp_path / "etichette.json"))
    monkeypatch.setattr(m.os, "geteuid", lambda: 0)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)

    def ask(action, **data):
        monkeypatch.setattr(m.sys, "argv", ["helper", action])
        monkeypatch.setattr(m.sys, "stdin", io.StringIO(json.dumps(data)))
        return m.main()
    m.ask = ask
    return m


def test_renaming_a_sensor_keeps_the_names_of_the_others(helper):
    helper.ask("etichette", **{"a.1:temp1": "Front", "a.1:temp2": "Back"})
    helper.ask("etichette", **{"a.1:temp2": "Rear"})
    assert helper.leggi_json(helper.ETICHETTE) == {"a.1:temp1": "Front", "a.1:temp2": "Rear"}
    helper.ask("etichette", **{"a.1:temp1": ""})
    assert helper.leggi_json(helper.ETICHETTE) == {"a.1:temp2": "Rear"}


def test_what_the_page_does_not_show_is_not_reset(helper):
    curve = [[40, 30], [80, 100]]
    helper.ask("scrivi", attivo=False, curva=curve, predittivo={"watt_pesante": 80, "guadagno": 2})
    helper.ask("scrivi", attivo=False, curva=curve, predittivo={"guadagno": 4})
    kept = helper.leggi_json(helper.CONF)["predittivo"]
    assert kept["watt_pesante"] == 80 and kept["guadagno"] == 4


@pytest.mark.parametrize("action", ["accendi", "scrivi"])
def test_a_service_that_does_not_stay_up_is_not_ok(helper, monkeypatch, capsys, action):
    monkeypatch.setattr(helper, "complete", lambda d: d)
    data = {"attivo": True, "pwm": "a.1:pwm1", "sorgente": ["a.1:temp1"], "curva": [[40, 30], [80, 100]]}
    monkeypatch.setattr(helper.subprocess, "call", lambda cmd: 0 if "enable" in cmd else 3)
    with pytest.raises(SystemExit) as e:
        helper.ask(action, **data)
    assert e.value.code and "did not start" in capsys.readouterr().err
    monkeypatch.setattr(helper.subprocess, "call", lambda cmd: 0)
    assert helper.ask(action, **data) == 0


def test_the_helper_fills_in_what_a_new_system_has_not_chosen(monkeypatch, helper):
    monkeypatch.setattr(hwmon, "elenca", lambda: ([], []))
    monkeypatch.setattr(hwmon, "suggested", lambda c, p: ("chip.0:pwm2", ["cpu.0:temp1"]))
    curve = [[40, 30], [80, 100]]
    done = helper.pulisci(helper.complete({"attivo": True, "curva": curve}))
    assert done["pwm"] == "chip.0:pwm2" and done["sorgente"] == ["cpu.0:temp1"]
    kept = helper.complete({"attivo": True, "curva": curve, "pwm": "chip.0:pwm4", "sorgente": ["x.0:temp3"]})
    assert kept["pwm"] == "chip.0:pwm4" and kept["sorgente"] == ["x.0:temp3"]
    assert "pwm" not in helper.complete({"attivo": False, "curva": curve})      # off: nothing to choose
