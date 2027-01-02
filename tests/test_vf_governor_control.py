"""The V/F governor and its watchdog against a simulated SMU.

The simulated chip has the delays measured on the board: a new clock is there
0.7 ms after the message, a new rail climbs or falls over 1.8 ms. At every moment it checks the
one thing that hangs a BC-250: a clock on a rail lower than that clock needs.
"""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import types

import pytest

BIN = os.environ.get("VF_BIN") or os.path.join(
    os.path.dirname(__file__), "..", "packages", "skillfish-vf-governor", "usr", "bin")
SHIPPED = os.path.join(os.path.dirname(__file__), "..", "packages",
                       "skillfish-vf-governor", "etc", "skillfish-vf-governor.json")


def shipped_values():
    with open(SHIPPED, encoding="utf-8") as f:
        return json.load(f)


def load(name):
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"),
                                                  os.path.join(BIN, name))
    mod = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


class Clock:
    """Stands in for the `time` module: sleeping moves it, nothing else waits."""

    def __init__(self):
        self.now, self.wall = 1000.0, 1.8e9

    def monotonic(self):
        return self.now

    perf_counter = monotonic

    def time(self):
        return self.wall + self.now

    def sleep(self, s):
        self.now += s


class Chip:
    """The GPU side of the SMU."""

    def __init__(self, clock, curve_mv):
        self.clock, self.curve_mv = clock, curve_mv
        self.mhz = [(0, 350)]
        self.ramp = (0, 700, 700)     # start, from, to
        self.load, self.temp, self.watts = 0, 50, 60
        self.droop = 0
        self.dead = False             # the mailbox answers nothing
        self.asleep = False           # no load: the clock reads 350 by itself
        self.refuse = set()
        self.log, self.short = [], []

    def _at(self, history):
        return [v for t, v in history if t <= self.clock.now][-1]

    def rail(self):
        start, a, b = self.ramp
        return a + (b - a) * min(1.0, (self.clock.now - start) / 1.8e-3)

    def check(self):
        """The rail against the clock, now and where they are both heading."""
        f, mv = self._at(self.mhz), self.rail()
        need = self.curve_mv(f)
        if mv < need - 26:            # one 25 MHz rung of slack
            self.short.append((round(self.clock.now, 4), f, round(mv), need))

    def advance(self, s):
        end = self.clock.now + s
        # fine steps while something is moving, one leap once it has settled
        while self.clock.now < min(end, self.settled()):
            self.clock.now = min(end, self.clock.now + 1e-4)
            self.check()
        self.clock.now = max(end, self.clock.now)
        self.check()

    def settled(self):
        return max(self.ramp[0], self.mhz[-1][0]) + 2e-3

    def smu(self, msg, param=0):
        self.advance(70e-6)
        if self.dead or msg in self.refuse:
            return None
        self.log.append((msg, param))
        if msg == 0x37:
            return self._at(self.mhz)
        if msg == 0x39:
            self.mhz.append((self.clock.now + 0.7e-3, param))
        elif msg == 0x3B:
            self.ramp = (self.clock.now, self.rail(), 1550 - param * 6.25)
        return param

    def hwmon(self, name):
        self.advance(30e-6)
        if self.dead:
            return None
        return {"temp1_input": None if self.temp is None else self.temp * 1000,
                "power1_average": self.watts * 1000000,
                "freq1_input": (350 if self.asleep else self._at(self.mhz)) * 1000000,
                "in0_input": int(self.rail()) - self.droop}[name]


@pytest.fixture
def rig(monkeypatch, tmp_path):
    def build(**settings):
        gov = load("skillfish-vf-governor")
        clock = Clock()
        conf = shipped_values()
        conf.update(settings)
        full = dict(gov.PREDEFINITA)
        full.update(conf)
        chip = Chip(clock, lambda f: gov.mv_per(full["curva"], f))
        clock.sleep = chip.advance
        fake_time = types.SimpleNamespace(
            monotonic=clock.monotonic, perf_counter=clock.perf_counter,
            time=clock.time, sleep=chip.advance,
            strftime=lambda *a: "2026-01-01 00:00:00", localtime=lambda *a: None)
        monkeypatch.setattr(gov, "time", fake_time)
        monkeypatch.setattr(gov, "smu", chip.smu)
        monkeypatch.setattr(gov, "hwmon", chip.hwmon)
        if hasattr(gov, "_SENSORE_MV"):       # before 26.12.6: its own path cache
            monkeypatch.setattr(gov, "millivolt", lambda: chip.hwmon("in0_input"))
            monkeypatch.setattr(gov, "frequenza_vera",
                                lambda: None if chip.dead
                                else chip.hwmon("freq1_input") // 1000000)
        monkeypatch.setattr(gov, "fence_fatte", lambda: None)
        monkeypatch.setattr(gov, "Grbm", lambda: types.SimpleNamespace(
            vivo=True, mai_vivo=False, chiudi=lambda: None,
            quota=lambda _s: chip.load))
        monkeypatch.setattr(gov, "Grafica", lambda: types.SimpleNamespace(
            valore=0.0, assente=True, quota=lambda: None, chiudi=lambda: None))
        for name in ("BATTITO", "USCITA", "LUCCHETTO", "AVVISO", "STATO"):
            monkeypatch.setattr(gov, name, str(tmp_path / name), raising=False)
        real = gov.Traccia
        monkeypatch.setattr(gov, "Traccia", lambda *_: real(None))
        g = gov.Governor(full, False, False)

        def ticks(n, load=None):
            if load is not None:
                chip.load = load
            for _ in range(n):
                g.giro()
                chip.advance(full["intervallo"])
        return types.SimpleNamespace(gov=gov, g=g, chip=chip, clock=clock,
                                     ticks=ticks, conf=full, tmp=tmp_path)
    return build


# --- transitions --------------------------------------------------------------

def test_climb_from_idle_never_runs_short_of_volts(rig):
    r = rig()
    r.ticks(3, load=0)
    r.ticks(1, load=100)
    assert r.g.applicata == 2100          # still one tick from idle to the top
    assert r.chip.short == []


def test_no_step_of_a_climb_is_longer_than_400_mhz(rig):
    r = rig()
    r.ticks(3, load=0)
    r.ticks(1, load=100)
    clocks = [p for m, p in r.chip.log if m == 0x39]
    assert max(b - a for a, b in zip([350] + clocks, clocks)) <= 400


def test_load_coming_and_going_never_runs_short_of_volts(rig):
    r = rig()
    for i in range(400):
        r.ticks(1, load=(100, 0, 60, 0, 100, 75, 20, 0, 0, 0)[i % 10])
    assert r.chip.short == []


def test_climb_under_droop_is_not_given_up(rig):
    # 35 mV of droop is what the board shows at 2100 under load. The ceiling comes
    # back 25 MHz at a time, and each rung is smaller than the droop.
    r = rig()
    r.ticks(1, load=100)
    r.chip.droop = 35
    r.g.tetto = 1900
    r.ticks(2)
    assert r.g.applicata == 1900
    r.g.tetto = 1925
    r.ticks(1)
    assert r.g.applicata >= 1925


def test_a_steady_load_does_not_pile_up_droop(rig):
    # The two hangs of 13/12/2026: at a steady clock the loop kept adding and never
    # applied, up to droop_max, and the next 25 MHz rung got all of it at once:
    # 980 -> 1112 mV going from 1950 to 1975 MHz.
    r = rig(droop_attivo=True, freq_max=1975)
    r.g.tetto = 1950
    r.chip.droop, r.chip.watts = 40, 170
    r.ticks(50, load=100)
    before = r.g.mv_applicata
    r.g.tetto = 1975
    r.ticks(1)
    assert r.g.applicata == 1975
    assert r.g.mv_applicata - before <= 40


def short_board(rig, droop=45):
    # bc250-dev as it was set on 24/12/2026: 1100 mV at 2100 leaves 29 for droop
    curve = shipped_values()["curva"][:-1] + [[2100, 1100]]
    r = rig(droop_attivo=True, curva=curve)
    r.chip.droop, r.chip.watts = droop, 140
    return r


def test_droop_does_not_pile_up_behind_the_voltage_limit(rig):
    r = short_board(rig)
    r.chip.watts = 170                    # so the ceiling only moves when told
    r.g.tetto = 1975
    r.ticks(20, load=100)
    settled = r.g.mv_applicata
    r.g.tetto = 2100
    r.ticks(100)
    r.g.tetto = 1975
    r.ticks(1)
    assert r.g.applicata == 1975
    assert r.g.mv_applicata <= settled + 15


def test_a_clock_the_rail_cannot_feed_is_given_up(rig):
    r = short_board(rig)
    r.ticks(50, load=100)                 # 10 s
    assert r.g.applicata < 2100
    f = r.g.applicata
    fed = r.chip.rail() - r.chip.droop
    assert fed >= r.gov.mv_per(r.conf["curva"], f) - r.conf["droop_tolleranza"] - 1
    # and it is not tried again at every tick
    before = len([1 for m, p in r.chip.log if m == 0x39 and p == 2100])
    r.ticks(100)
    assert len([1 for m, p in r.chip.log if m == 0x39 and p == 2100]) == before
    assert r.chip.short == []


def test_a_clock_given_up_for_volts_is_tried_again_when_the_load_is_lighter(rig):
    r = short_board(rig)
    r.ticks(50, load=100)
    assert r.g.applicata < 2100
    r.chip.droop = 10
    r.ticks(500)                          # 100 s
    assert r.g.applicata == 2100


def test_a_curve_over_the_voltage_limit_loses_the_clock_not_the_volts():
    # 1110 mV at 2100 MHz hung bc250-dev on the second climb, twice out of two
    gov = load("skillfish-vf-governor")
    base = shipped_values()["curva"][:-1]
    assert gov.MV_MASSIMI <= 1075
    for top, best in (([2100, 1050], 2100), ([2100, 1075], 2100), ([2100, 1100], 2075)):
        c, _ = gov.prepara({"curva": base + [top], "freq_max": 2100})
        gov.stringi_limiti(c)
        assert c["freq_max"] == best, top
        assert gov.mv_per(c["curva"], best) < 1076
    # an old curve up to 2200: 2100 is the last clock that fits
    c, _ = gov.prepara({"curva": base + [[2100, 1075], [2200, 1125]], "freq_max": 2200})
    assert any("hangs the board" in n for n in gov.stringi_limiti(c)) and c["freq_max"] == 2100


def test_no_volt_over_the_limit_reaches_the_firmware():
    gov = load("skillfish-vf-governor")
    for mv in (1076, 1110, 1129, 1300):
        assert 1550 - gov.vid_da_mv(mv) * 6.25 <= 1075
    assert gov.mv_bersaglio([[350, 700], [2100, 1075]], 2100, True, 10) == (1075, 0)


def test_no_climb_when_the_rail_does_not_come_up(rig):
    r = rig()
    r.ticks(2, load=0)
    r.chip.droop = 150
    r.ticks(5, load=100)
    assert r.g.applicata < 2100


def test_a_descent_that_is_not_seen_arriving_keeps_the_rail_high(rig):
    r = rig()
    r.ticks(2, load=100)
    high = r.g.mv_applicata
    r.chip.refuse.add(0x37)               # the readback stops answering
    r.ticks(20, load=0)
    assert r.g.mv_applicata == high
    r.chip.refuse.clear()
    r.ticks(1)
    assert (r.g.applicata, r.g.mv_applicata) == (350, 700)
    assert r.chip.short == []


def test_a_load_does_not_wait_for_the_next_tick(rig):
    r = rig()
    r.ticks(3, load=0)
    r.chip.load = 100
    before = r.clock.now
    r.g.pausa()
    assert r.clock.now - before < 0.03
    # once: if the climb does not take, the next look waits for the regular tick
    before = r.clock.now
    r.g.pausa()
    assert r.clock.now - before >= r.conf["intervallo"]


@pytest.mark.parametrize("why", ["at the ceiling", "no load", "turned off"])
def test_the_pause_is_whole_when_there_is_nothing_to_climb(rig, why):
    r = rig(**({"anticipo": 0} if why == "turned off" else {}))
    r.ticks(3, load=100 if why == "at the ceiling" else 0)
    if why == "turned off":
        r.chip.load = 100
    before = r.clock.now
    r.g.pausa()
    assert r.clock.now - before >= r.conf["intervallo"] - 1e-6


def test_early_ticks_never_run_short_of_volts(rig):
    r = rig()
    for i in range(300):
        r.chip.load = (100, 0, 0, 90, 0, 0, 0, 0, 0, 100)[i % 10]
        r.g.giro()
        r.g.pausa()
    assert r.chip.short == []


def test_a_stuck_lock_does_not_keep_the_clock_up(rig, monkeypatch):
    import contextlib

    @contextlib.contextmanager
    def refused(wait):
        r.chip.advance(wait)
        yield False
    r = rig()
    r.ticks(3, load=100)
    monkeypatch.setattr(r.gov, "lucchetto", refused)
    r.ticks(2, load=0)
    assert r.g.applicata == 2100          # a moment is not a reason
    r.ticks(20)
    assert r.g.applicata == 350
    r.ticks(20, load=100)
    assert r.g.applicata == 350           # and never upwards
    assert r.chip.short == []


# --- a GPU that stops answering -----------------------------------------------

def test_survives_a_gpu_that_stops_answering(rig):
    r = rig()
    r.ticks(3, load=100)
    r.chip.mhz.append((r.clock.now, 350))   # the clock falls first...
    r.ticks(4)
    r.chip.dead = True                      # ...then everything goes quiet
    r.ticks(30)
    r.chip.dead = False
    r.ticks(20)
    assert r.g.applicata == 2100
    assert r.chip.short == []


def test_survives_a_collapse_with_the_mailbox_refusing(rig):
    r = rig()
    r.ticks(3, load=100)
    r.chip.mhz.append((r.clock.now, 350))
    r.chip.refuse |= {0x39, 0x3B}         # sensors alive, commands refused
    r.ticks(20)
    r.chip.refuse.clear()
    r.ticks(20)
    assert r.g.applicata == 2100


def test_survives_when_the_first_command_is_refused(rig):
    r = rig()
    r.chip.dead = True
    r.ticks(5, load=100)
    r.chip.dead = False
    r.ticks(3)
    assert r.g.applicata == 2100


def test_idle_clock_of_a_vanished_load_is_not_a_collapse(rig):
    # the GPU goes idle: the chip reads 350 by itself, and that is not a fault
    r = rig()
    r.ticks(3, load=100)
    r.chip.log.clear()
    r.chip.asleep = True
    r.ticks(2, load=0)
    assert not [m for m in r.chip.log if m[0] in (0x39, 0x3B)]


# --- what we do not know is not good news -------------------------------------

def test_unreadable_temperature_lowers_the_ceiling(rig):
    r = rig()
    r.ticks(3, load=100)
    r.chip.temp = None
    r.ticks(100)
    assert r.g.tetto < 1700


def test_a_blind_governor_brings_the_clock_down_in_the_end(rig):
    # Neither the power nor the temperature: a reset of the GPU, and it is left alone
    # while it lasts. After half a minute it is not a reset, and 2100 is no place to be.
    r = rig()
    r.ticks(3, load=100)
    hwmon = r.chip.hwmon
    r.gov.hwmon = lambda name: None if name in ("temp1_input", "power1_average") else hwmon(name)
    r.ticks(100)                            # 20 s
    assert r.g.applicata == 2100
    r.ticks(100)
    assert r.g.applicata == 350 and r.chip.short == []
    r.gov.hwmon = hwmon
    r.ticks(400)
    assert r.g.applicata > 1000


def test_the_curve_in_use_is_told_before_the_idle_board_is_measured(rig, monkeypatch):
    r = rig()
    told = []
    os.unlink(r.gov.STATO)
    monkeypatch.setattr(r.gov.Governor, "calibra",
                        lambda self: told.append(json.load(open(r.gov.STATO, encoding="utf-8"))) or 10.0)
    r.gov.Governor(r.conf, False, False)
    assert told[0]["curva"] == [list(p) for p in r.conf["curva"]] and told[0]["pid"] == os.getpid()


@pytest.mark.skipif(sys.platform == "win32", reason="needs sh")
def test_without_the_command_of_our_kernel_nothing_is_taken_over(tmp_path):
    with open(os.path.join(BIN, "../lib/skillfish-vf-governor/stock-governor"), encoding="utf-8") as f:
        s = f.read()
    node = "/sys/kernel/debug/dri/0000:01:00.0/amdgpu_smu_send_raw"
    assert node in s
    script = tmp_path / "s"
    script.write_text(s.replace(node, str(tmp_path / "node")).replace("sleep 0.1", "sleep 0"))

    def check():
        return subprocess.run(["sh", str(script), "check"], capture_output=True, text=True)
    r = check()
    assert r.returncode == 1 and "SkillFishOS kernel" in r.stderr
    (tmp_path / "node").write_text("")
    assert check().returncode == 0
    unit = os.path.join(BIN, "../../lib/systemd/system/skillfish-vf-governor.service")
    with open(unit, encoding="utf-8") as f:
        steps = [x.split()[-1] for x in f if x.startswith("ExecStartPre=")]
    assert steps == ["check", "claim"]


def test_ceiling_does_not_climb_back_blind(rig):
    r = rig()
    r.ticks(3, load=100)
    r.chip.temp = 91
    r.ticks(20)
    low = r.g.tetto
    assert low < 2100
    r.chip.temp = None
    r.ticks(100)
    assert r.g.tetto <= low


def test_thermal_control_does_not_depend_on_the_wall_clock(rig):
    r = rig()
    r.ticks(5, load=100)
    r.clock.wall -= 7200                   # NTP takes two hours away
    fake = r.gov.time
    fake.monotonic, fake.time = fake.monotonic, r.clock.time
    r.chip.temp = 91
    r.ticks(20)
    assert r.g.tetto < 2100


def test_a_video_does_not_hold_the_clock_up(rig, monkeypatch):
    # 01/01/2027: a video in the browser hands over 259 small jobs a second and keeps
    # the chip 1% busy. Counted as load, they held 2100 MHz and 84 W all along.
    r = rig()
    monkeypatch.setattr(r.gov, "fence_fatte", lambda: int(r.clock.monotonic() * 259))
    r.ticks(100, load=1)
    assert r.g.fence_ritmo > 200 and r.g.applicata == 350
    r.ticks(3, load=100)                  # and a real load still gets everything
    assert r.g.applicata == 2100


def test_without_the_register_the_jobs_handed_over_still_count(rig, monkeypatch):
    r = rig()
    monkeypatch.setattr(r.gov, "fence_fatte", lambda: int(r.clock.monotonic() * 2000))
    r.g.grafica.quota = lambda: 5.0
    r.chip.load = None
    r.ticks(100)
    assert r.g.applicata == 2100


def test_unknown_load_holds_the_clock(rig):
    r = rig()
    r.ticks(3, load=100)
    r.g.grbm.quota = lambda _s: None
    r.g.grafica.assente = False
    r.ticks(20)
    assert r.g.applicata == 2100


# --- configuration ------------------------------------------------------------

def test_built_in_values_are_the_shipped_ones():
    gov = load("skillfish-vf-governor")
    shipped = shipped_values()
    assert {k: gov.PREDEFINITA[k] for k in shipped} == shipped


@pytest.mark.parametrize("text", [
    "", "{", "[]", '{"curva": []}', '{"curva": [[350, 900], [2100, 700]]}',
    '{"freq_max": 2600}', '{"freq_min": 3000}', '{"gradi_max": 120}',
    '{"passo_tetto_giu": 0}', '{"freq_max": 1' + "0" * 400 + "}",
    '{"freq_min": NaN}', '{"passo_tetto_urgente": 0}',
    '{"curva": [[350, 700], [2100, 1e999]]}', '{"freq_max": 1e999}',
    '{"watt_max": "a lot"}', '{"intervallo": 0}', '{"curva": null}'])
def test_a_bad_file_still_gives_a_safe_configuration(tmp_path, text):
    gov = load("skillfish-vf-governor")
    p = tmp_path / "c.json"
    p.write_text(text)
    c, notes = gov.carica(str(p))
    assert notes
    assert c["curva"][0][0] <= c["freq_min"] <= c["freq_max"] <= c["curva"][-1][0]
    assert c["gradi_ok"] < c["gradi_max"] < c["gradi_rottura"] < 98
    assert c["watt_ok"] <= c["watt_max"] <= c["watt_rottura"]
    assert c["intervallo"] >= 0.05
    assert c["passo_tetto_giu"] > 0 and c["passo_tetto_urgente"] > 0


def test_last_good_file_is_used_when_the_current_one_is_broken(tmp_path):
    gov = load("skillfish-vf-governor")
    p = tmp_path / "c.json"
    p.write_text("{")
    (tmp_path / "c.json.buono").write_text('{"freq_max": 1800}')
    assert gov.carica(str(p))[0]["freq_max"] == 1800


# --- heartbeat and watchdog ---------------------------------------------------

def test_heartbeat_is_never_seen_empty(rig, monkeypatch):
    r = rig()
    r.ticks(1)
    seen = []
    real = open

    def spying(path, *a, **k):
        f = real(path, *a, **k)
        if "BATTITO" in str(path):
            with real(r.gov.BATTITO) as g:
                seen.append(g.read())
        return f
    monkeypatch.setattr(r.gov, "open", spying, raising=False)
    r.ticks(3)
    assert seen and all(s.strip() for s in seen)


@pytest.fixture
def dog(monkeypatch, tmp_path):
    wd = load("skillfish-vf-watchdog")
    for name in ("BATTITO", "USCITA", "LUCCHETTO", "AVVISO"):
        monkeypatch.setattr(wd, name, str(tmp_path / name))
    (tmp_path / "node").write_text("")
    monkeypatch.setattr(wd, "NODO_SMU", str(tmp_path / "node"))
    acts = []
    state = types.SimpleNamespace(temp=50, parks=True)
    monkeypatch.setattr(wd, "gradi", lambda: state.temp)
    monkeypatch.setattr(wd, "libera", lambda why, kind: acts.append(kind) or state.parks)
    g = wd.Guardiano(5.0)
    g.polso = wd.Polso(wd.BATTITO, wd.USCITA)
    return types.SimpleNamespace(wd=wd, g=g, acts=acts, state=state,
                                 beat=tmp_path / "BATTITO", bye=tmp_path / "USCITA")


def test_watchdog_ignores_an_empty_heartbeat(dog):
    dog.beat.write_text("1 2100")
    dog.g.giro(0)
    dog.beat.write_text("")
    dog.g.giro(1)
    dog.beat.write_text("2 2100")
    dog.g.giro(2)
    assert dog.acts == []


def test_watchdog_acts_once_on_a_stale_heartbeat_and_rearms(dog):
    dog.beat.write_text("1 2100")
    for t in range(20):
        dog.g.giro(t)
    assert dog.acts == ["fermo"]
    dog.beat.write_text("2 350")
    dog.g.giro(20)
    for t in range(21, 40):
        dog.g.giro(t)
    assert dog.acts == ["fermo", "fermo"]


def test_watchdog_acts_when_the_heartbeat_is_gone(dog):
    dog.beat.write_text("1 2100")
    dog.g.giro(0)
    dog.beat.unlink()
    for t in range(1, 20):
        dog.g.giro(t)
    assert dog.acts == ["sparito"]


def test_watchdog_leaves_a_clean_exit_alone(dog):
    dog.beat.write_text("1 2100")
    dog.g.giro(0)
    dog.bye.write_text("ok")
    dog.beat.unlink()
    for t in range(1, 20):
        dog.g.giro(t)
    assert dog.acts == []


def test_watchdog_keeps_acting_while_it_is_too_hot(dog):
    dog.beat.write_text("1 2100")
    dog.state.temp = 99
    for t in range(40):
        dog.g.giro(t)
    assert dog.acts == ["caldo"] * 3


def test_watchdog_insists_when_the_board_does_not_go_down(dog):
    dog.beat.write_text("1 2100")
    dog.state.parks = False
    for t in range(17):
        dog.g.giro(t)
    assert dog.acts == ["fermo"] * 3      # at 6, 11 and 16 s
    dog.state.parks = True
    for t in range(17, 60):
        dog.g.giro(t)
    assert dog.acts == ["fermo"] * 4


def test_watchdog_has_nothing_to_insist_with_on_another_kernel(dog, tmp_path):
    (tmp_path / "node").unlink()
    dog.beat.write_text("1 2100")
    dog.state.parks = False
    for t in range(70):
        dog.g.giro(t)
    assert dog.acts == ["fermo"] * 2      # once a minute, not every five seconds


def watchdog_on(r, monkeypatch):
    wd = load("skillfish-vf-watchdog")
    for name in ("LUCCHETTO", "AVVISO"):
        monkeypatch.setattr(wd, name, getattr(r.gov, name))
    monkeypatch.setattr(wd, "smu", lambda m, p=0: r.chip.smu(m, p) is not None)
    monkeypatch.setattr(wd, "smu_leggi", r.chip.smu)
    monkeypatch.setattr(wd, "c_e_il_governor_di_serie", lambda: False)
    monkeypatch.setattr(wd, "time", types.SimpleNamespace(
        monotonic=r.clock.monotonic, perf_counter=r.clock.perf_counter,
        time=r.clock.time, sleep=r.chip.advance))
    return wd


@pytest.mark.parametrize("kind", ["caldo", "fermo"])
def test_a_park_the_firmware_refused_is_not_believed(rig, monkeypatch, kind):
    r = rig()
    r.ticks(3, load=100)
    wd = watchdog_on(r, monkeypatch)
    r.chip.refuse.add(0x39)
    assert not wd.libera("test", kind)
    assert os.path.exists(r.gov.AVVISO)
    r.ticks(4)                             # still refused: nothing may move
    assert r.chip.short == []
    r.chip.refuse.clear()
    r.ticks(2)
    if kind == "caldo":
        assert r.chip._at(r.chip.mhz) < 500
    r.ticks(400)
    assert r.g.applicata == 2100
    assert r.chip.short == []


def test_heat_brings_the_clock_down_after_a_collapse(rig):
    # The clock falls by itself, the climb back fails, and then the chip goes back
    # to the last clock it was told. Heat must still bring it down.
    r = rig()
    r.ticks(3, load=100)
    r.chip.mhz.append((r.clock.now, 350))
    r.chip.droop = 150
    r.ticks(4)
    told = [p for m, p in r.chip.log if m == 0x39][-1]
    r.chip.mhz.append((r.clock.now, told))
    r.chip.temp = 95
    r.ticks(60)
    assert r.chip._at(r.chip.mhz) == 350


def test_a_curve_that_starts_high_never_gets_its_first_clock_on_700_mv(
        rig, monkeypatch):
    r = rig(curva=[[1000, 800], [1600, 850], [2100, 1050]], freq_min=1000)
    monkeypatch.setattr(r.gov, "c_e_il_governor_di_serie", lambda: False)
    r.ticks(3, load=100)
    wd = watchdog_on(r, monkeypatch)
    assert wd.libera("test", "fermo")
    r.ticks(5)
    assert r.g.applicata == 2100
    assert wd.libera("test", "fermo")
    r.g.libera()                           # parks again, from 350 on 700
    # the simulated chip asks 800 mV at 350 too, because the curve starts there
    assert [s for s in r.chip.short if s[1] > 350] == []


def test_no_climb_while_the_power_reads_zero(rig):
    r = rig()
    r.ticks(3, load=100)
    r.chip.mhz.append((r.clock.now, 350))
    r.ticks(1)
    r.chip.watts = 0
    r.chip.log.clear()
    r.ticks(1)
    assert [m for m in r.chip.log if m[0] in (0x39, 0x3B)] == []
    r.chip.watts = 90
    r.ticks(12)
    assert r.chip._at(r.chip.mhz) == 2100


def test_a_clock_the_firmware_holds_low_is_not_kicked_again_and_again(rig, monkeypatch):
    r = rig()
    r.ticks(3, load=100)
    monkeypatch.setattr(r.gov, "frequenza_vera", lambda: 1600)
    r.chip.log.clear()
    r.ticks(300)                           # a minute
    assert [p for m, p in r.chip.log if m == 0x39].count(350) <= 4


def test_a_clock_above_ours_is_brought_down(rig):
    r = rig()
    r.ticks(3, load=0)
    r.chip.mhz.append((r.clock.now, 1500))
    r.ticks(5, load=0)
    assert r.chip._at(r.chip.mhz) == 350


def test_heat_wins_over_a_power_sensor_that_reads_zero(rig):
    r = rig()
    r.ticks(5, load=100)
    r.chip.watts = 0
    r.ticks(10)
    assert r.g.applicata == 2100          # held still
    r.chip.temp = 95
    r.ticks(60)
    assert r.g.applicata < 1000


def test_an_exit_is_clean_only_if_the_board_went_down(rig, monkeypatch):
    r = rig()
    monkeypatch.setattr(r.gov, "c_e_il_governor_di_serie", lambda: False)
    r.ticks(3, load=100)
    r.chip.refuse.add(0x39)
    r.g.libera()
    assert os.path.exists(r.gov.BATTITO) and not os.path.exists(r.gov.USCITA)
    r.chip.refuse.clear()
    r.g.libera()
    assert os.path.exists(r.gov.USCITA) and not os.path.exists(r.gov.BATTITO)
    assert r.chip._at(r.chip.mhz) == 350


def test_the_clock_is_not_released_on_a_rail_still_held(rig, monkeypatch):
    r = rig()
    monkeypatch.setattr(r.gov, "c_e_il_governor_di_serie", lambda: True)
    r.ticks(3, load=100)
    r.chip.refuse.add(0x3C)
    assert not r.g.libera()
    assert 0x3A not in [m for m, _ in r.chip.log]
    assert r.chip._at(r.chip.mhz) == 350  # parked instead
    r.chip.refuse.clear()
    assert r.g.libera()
    assert [m for m, _ in r.chip.log][-2:] == [0x3C, 0x3A]


@pytest.mark.skipif(sys.platform == "win32", reason="needs flock")
@pytest.mark.parametrize("refusals, sent, status", [
    (0, [0x3C, 0x3A], None), (2, [0x3C] * 3 + [0x3A], None), (9, [0x3C] * 3, 1)])
def test_release_tool_keeps_the_clock_when_the_rail_stays(
        monkeypatch, tmp_path, refusals, sent, status):
    tool = load("skillfish-vf-rilascia")
    log = []

    def smu(msg, param=0):
        log.append(msg)
        return "no" if len(log) <= refusals else None
    monkeypatch.setattr(tool, "smu", smu)
    monkeypatch.setattr(tool, "LUCCHETTO", str(tmp_path / "lock"))
    monkeypatch.setattr(tool.os, "geteuid", lambda: 0)
    monkeypatch.setattr(tool.sys, "argv", ["x", "--per-serie"])
    if status is None:
        tool.main()
    else:
        with pytest.raises(SystemExit) as e:
            tool.main()
        assert e.value.code == status
    assert log == sent


def test_release_tool_survives_an_error_of_the_node(monkeypatch, tmp_path):
    tool = load("skillfish-vf-rilascia")
    node = tmp_path / "node"
    node.write_text("")
    monkeypatch.setattr(tool, "NODO", str(node))

    def broken(*_):
        raise OSError(5, "Input/output error")
    monkeypatch.setattr(tool.os, "write", broken)
    assert "Input/output" in tool.smu(0x3C)


def test_watchdog_does_not_release_a_board_that_has_a_governor(rig, monkeypatch):
    r = rig()
    wd = watchdog_on(r, monkeypatch)
    monkeypatch.setattr(wd, "c_e_il_governor_di_serie", lambda: True)
    monkeypatch.setattr(wd, "BATTITO", str(r.tmp / "BATTITO"))
    r.ticks(1)
    os.utime(wd.BATTITO, (r.clock.time(), r.clock.time()))
    r.chip.log.clear()
    wd.riconsegna()
    assert r.chip.log == []


@pytest.mark.parametrize("seed", range(int(os.environ.get("VF_SEEDS", "25"))))
def test_whatever_happens_volts_and_heat_are_respected(rig, monkeypatch, seed):
    """Random trouble: refused messages, collapses, droop, heat, watchdog parks,
    a lock held by others, a curve that starts high. Two things must hold: no clock
    on a rail too low for it, and a hot board that listens ends up at the bottom."""
    import contextlib
    import random
    rnd = random.Random(seed)
    high = rnd.random() < 0.3
    r = rig(**({"curva": [[1000, 800], [1600, 850], [2100, 1050]],
                "freq_min": 1000} if high else {}),
            droop_attivo=rnd.random() < 0.3)
    wd = watchdog_on(r, monkeypatch)
    denied = [False]

    @contextlib.contextmanager
    def lock(wait):
        if denied[0]:
            r.chip.advance(wait)
        yield not denied[0]
    monkeypatch.setattr(r.gov, "lucchetto", lock)
    monkeypatch.setattr(wd, "lucchetto", lock)
    told = 350
    for _ in range(150):
        r.chip.load = rnd.choice((0, 0, 20, 60, 90, 100, 100))
        event = rnd.random()
        if event < 0.10:
            r.chip.refuse = {m for m in (0x37, 0x39, 0x3B) if rnd.random() < 0.5}
        elif event < 0.25:
            r.chip.refuse = set()
        elif event < 0.30:
            r.chip.mhz.append((r.clock.now, 350))          # falls by itself...
        elif event < 0.35:
            r.chip.mhz.append((r.clock.now, told))         # ...and comes back
        elif event < 0.40:
            r.chip.droop = rnd.choice((0, 35, 45, 150))
        elif event < 0.45:
            r.chip.temp = rnd.choice((50, 70, 90, 95, None))
        elif event < 0.48:
            r.chip.watts = rnd.choice((0, 60, 120, 190))
        elif event < 0.52:
            denied[0] = not denied[0]
        elif event < 0.56:
            wd.libera("test", rnd.choice(("caldo", "fermo")))
        r.ticks(rnd.randint(1, 4))
        told = ([p for m, p in r.chip.log if m == 0x39] or [350])[-1]
        assert [s for s in r.chip.short if s[1] > 350] == [], seed
    r.chip.refuse, r.chip.temp, denied[0] = set(), 95, False
    r.ticks(60)
    assert r.chip._at(r.chip.mhz) <= r.g.fondo_curva()


def test_governor_starts_again_from_where_the_watchdog_parked(rig):
    r = rig()
    r.ticks(3, load=100)
    # the watchdog parks, properly, and leaves word
    r.chip.smu(0x39, 350)
    r.chip.advance(0.005)
    r.chip.smu(0x3B, 136)
    r.chip.advance(0.005)
    with open(r.gov.AVVISO, "w") as f:
        f.write("350 700 caldo\n")
    r.ticks(2)
    assert r.g.tetto < 500                # heat: back up slowly, from the bottom
    assert not os.path.exists(r.gov.AVVISO)
    r.ticks(400)
    assert r.g.applicata == 2100
    assert r.chip.short == []


@pytest.mark.skipif(sys.platform == "win32", reason="needs flock")
@pytest.mark.parametrize("moment", range(1, 40))
def test_watchdog_and_governor_never_mix_their_messages(rig, monkeypatch, moment):
    """The two real programs on the same chip, the governor ticking at any moment
    of the watchdog's park. The clock of one on the rail of the other is a hang."""
    r = rig()
    r.ticks(3, load=100)
    wd = load("skillfish-vf-watchdog")
    for name in ("LUCCHETTO", "AVVISO"):
        monkeypatch.setattr(wd, name, getattr(r.gov, name, ""), raising=False)
    steps = []

    def meanwhile():
        steps.append(1)
        if len(steps) == moment:
            r.g.crollato_da = 2           # the governor has seen the clock fall
            r.g.giro()

    def smu(msg, param=0):
        meanwhile()
        return r.chip.smu(msg, param)

    def sleep(s):
        meanwhile()
        r.chip.advance(s)

    monkeypatch.setattr(wd, "smu", lambda m, p=0: smu(m, p) is not None)
    monkeypatch.setattr(wd, "smu_leggi", smu)
    monkeypatch.setattr(wd, "c_e_il_governor_di_serie", lambda: False)
    monkeypatch.setattr(wd, "time", types.SimpleNamespace(
        monotonic=r.clock.monotonic, perf_counter=r.clock.perf_counter,
        time=r.clock.time, sleep=sleep))
    if hasattr(wd, "Polso"):
        wd.libera("test", "fermo")
    else:
        wd.libera("test")
    r.ticks(5)
    assert r.chip.short == []
    assert r.g.applicata == 2100


def test_an_upgrade_starts_the_governor_whatever_came_before():
    # three starts in five minutes and systemd refuses the fourth: an upgrade
    # right after a few changes of settings left the board parked at 350 MHz
    postinst = (pathlib.Path(__file__).resolve().parents[1]
                / "packages/skillfish-vf-governor/DEBIAN/postinst").read_text(encoding="utf-8")
    lines = [r.strip() for r in postinst.splitlines()]
    clear = next(i for i, r in enumerate(lines) if r.startswith("systemctl reset-failed") and "skillfish-vf-governor" in r)
    start = next(i for i, r in enumerate(lines) if r.startswith("systemctl start skillfish-vf-governor"))
    assert clear < start


# --- what is in use, for whoever changes the configuration --------------------

def state(r):
    with open(r.gov.STATO, encoding="utf-8") as f:
        return json.load(f)


def test_the_state_file_follows_the_reloads(rig):
    r = rig()
    r.g.scrivi_stato()
    first = state(r)
    assert first["pid"] == os.getpid() and first["ricariche"] == 0
    assert first["curva"] == [list(p) for p in r.conf["curva"]]
    conf = r.tmp / "conf.json"
    conf.write_text(json.dumps(dict(r.conf, freq_max=1800)))
    r.g.ricarica(str(conf))
    assert (state(r)["ricariche"], state(r)["freq_max"]) == (1, 1800)
    # a file it refuses leaves the counter alone: nobody is told it was taken
    conf.write_text("{ half a file")
    r.g.ricarica(str(conf))
    conf.write_text(json.dumps(dict(r.conf, freq_max=100)))
    r.g.ricarica(str(conf))
    assert state(r)["ricariche"] == 1


def test_a_reload_does_not_claim_a_curve_it_did_not_take(rig):
    r = rig()
    r.g.scrivi_stato()
    conf = r.tmp / "conf.json"
    conf.write_text(json.dumps(dict(r.conf, curva=[[350, 750], [2100, 1000]])))
    r.g.ricarica(str(conf))
    assert state(r)["curva"] == [list(p) for p in r.conf["curva"]]


def test_the_state_file_goes_away_on_a_clean_exit(rig):
    r = rig()
    r.ticks(3, load=0)
    r.g.scrivi_stato()
    r.g.libera()
    assert not os.path.exists(r.gov.STATO)


def test_a_dry_run_says_nothing(rig):
    r = rig()
    r.g.prova = True
    os.unlink(r.gov.STATO)
    r.g.scrivi_stato()
    assert not os.path.exists(r.gov.STATO)
