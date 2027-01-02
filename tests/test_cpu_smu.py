"""The CPU side of the SMU: the address/value pair and the thermal guard."""
import importlib.util
import os
import subprocess
import sys
import time

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="needs flock and sh")


VENDOR = "vendor/bc250_smu_oc/bc250_smu/transport.py"
GDDR6 = "system/usr/lib/skillfish/gddr6/bc250_smu/transport.py"


def load_transport(which=VENDOR):
    path = os.path.join(ROOT, which)
    spec = importlib.util.spec_from_file_location("transport", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_address_and_value_are_written_under_one_lock(monkeypatch, tmp_path):
    mod = load_transport()
    calls = []
    conf = tmp_path / "config"
    conf.write_bytes(bytes(256))
    monkeypatch.setattr(mod.fcntl, "flock", lambda fd, op: calls.append(
        "lock" if op & mod.fcntl.LOCK_EX else "unlock"))
    write, read = os.pwrite, os.pread
    monkeypatch.setattr(mod.os, "pwrite",
                        lambda fd, d, o: (calls.append(o), write(fd, d, o))[1])
    monkeypatch.setattr(mod.os, "pread",
                        lambda fd, n, o: (calls.append(o), read(fd, n, o))[1])
    t = mod.Bc250PciTransport("x", use_flock=True)
    t._config_path = str(conf)
    t.open()
    t.write_smu_reg(0x1234, 5)
    t.read_smu_reg(0x1234)
    t.close()
    assert calls == ["lock", 0xB8, 0xBC, "unlock"] * 2


@pytest.mark.parametrize("which", [VENDOR, GDDR6])
def test_a_lock_held_by_somebody_else_does_not_stop_us_for_ever(
        tmp_path, monkeypatch, which):
    import fcntl
    mod = load_transport(which)
    monkeypatch.setattr(mod.os, "geteuid", lambda: 0)
    conf = tmp_path / "config"
    conf.write_bytes(bytes(256))
    with open(conf, "rb") as other:            # reading is enough to hold it
        fcntl.flock(other, fcntl.LOCK_EX)
        t = (mod.Bc250PciTransport("x", use_flock=True) if which == VENDOR
             else mod.Bc250PciTransport("x"))
        t._config_path = str(conf)
        t.open()
        start = time.monotonic()
        for _ in range(200):                   # one second in all, not for each
            t.write_smu_reg(0x1234, 5)
        assert 0.9 < time.monotonic() - start < 5
        # once it has been free, it is worth waiting for again
        fcntl.flock(other, fcntl.LOCK_UN)
        t.write_smu_reg(0x1234, 5)
        assert t._patience == 1.0
        t.close()


def guard(tmp_path, millidegrees, smu_ok=True, clock=3700, target=None, rounds=8, applied=True, stamp=7):
    """Run the real script on a fake /sys and /run for a few rounds.

    `clock` is what the CPU runs; with a `target` it was the guard that lowered it.
    Returns the clock left at the end, None if nothing was ever applied."""
    for d in ("hwmon0", "bin", "state"):
        (tmp_path / d).mkdir()
    (tmp_path / "hwmon0/name").write_text("k10temp\n")
    if millidegrees is not None:
        (tmp_path / "hwmon0/temp1_input").write_text(f"{millidegrees}\n")
    mark = tmp_path / "applied"
    if applied:
        mark.write_text(f"frequency={clock}\nscale=-20\nmax_temperature=90\nstamp={stamp}\n")
    if target:
        (tmp_path / "state/tg").write_text(f"obiettivo={target}\nnostro=7\n")
    # does what bc250_apply.py does with the mark, and keeps what it was asked
    (tmp_path / "apply.py").write_text(f"""import configparser, sys, time
c = configparser.ConfigParser(); c.read(sys.argv[2]); o = c["overclock"]
with open({str(tmp_path / "asked")!r}, "a") as f:
    f.write("%s %s %s\\n" % (o["frequency"], o["scale"], o["max_temperature"]))
if not {smu_ok}: sys.exit(1)
with open({str(mark)!r}, "w") as f:
    f.write("frequency=%s\\nscale=%s\\nmax_temperature=%s\\nstamp=%d\\n" % (o["frequency"], o["scale"], o["max_temperature"], time.time_ns()))
""")
    stop = tmp_path / "rounds"
    stub = {"systemctl": "exit 3",
            "sleep": f'echo x >> {stop}; [ $(wc -l < {stop}) -ge {rounds} ] && '
                     'kill $PPID; exit 0'}
    for name, body in stub.items():
        p = tmp_path / "bin" / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755)
    with open(os.path.join(ROOT, "system/usr/local/bin/skillfish-thermal-guard.sh"),
              encoding="utf-8") as f:
        s = f.read()
    for a, b in (("/sys/class/hwmon/hwmon*", f"{tmp_path}/hwmon0"),
                 ("/etc/skillfish/thermal-guard.conf", f"{tmp_path}/none"),
                 ("/run/skillfish-cpu-applied", str(mark)),
                 ("/run/skillfish-thermal-guard", f"{tmp_path}/state/tg"),
                 ("/opt/bc250_smu_oc/bc250_apply.py", f"{tmp_path}/apply.py")):
        assert a in s
        s = s.replace(a, b)
    code = "\n".join(x for x in s.splitlines() if not x.lstrip().startswith("#"))
    assert "/etc/bc250-smu-oc.conf" not in code      # the choice of the user
    script = tmp_path / "guard.sh"
    script.write_text(s)
    env = dict(os.environ, PATH=f"{tmp_path}/bin:{os.environ['PATH']}")
    subprocess.run(["sh", str(script)], env=env, timeout=30, capture_output=True)
    asked = tmp_path / "asked"
    for line in asked.read_text().splitlines() if asked.exists() else ():
        assert line.endswith(" -20 90")              # undervolt and limit in use
    return int(mark.read_text().split("frequency=")[1].split()[0]) if mark.exists() else None


def test_guard_steps_down_when_hot(tmp_path):
    assert guard(tmp_path, 97000) == 3500
    assert (tmp_path / "asked").read_text().split()[::3] == ["3600", "3500"]


def test_guard_climbs_back_when_cold(tmp_path):
    assert guard(tmp_path, 60000, clock=3600, target=3700) == 3700


def test_guard_does_not_climb_without_a_temperature(tmp_path):
    assert guard(tmp_path, None, clock=3600, target=3700) == 3600


def test_guard_does_not_record_a_clock_the_smu_refused(tmp_path):
    assert guard(tmp_path, 97000, smu_ok=False) == 3700


@pytest.mark.parametrize("degrees", [97000, 50000])
def test_guard_leaves_a_stock_processor_alone(tmp_path, degrees):
    # until 26.12.7 it "lowered" a stock CPU to the clock in the file minus 100, and
    # a minute after every boot it gave back the MHz taken away before the restart
    assert guard(tmp_path, degrees, applied=False, target=3800) is None
    assert not (tmp_path / "asked").exists()


def test_guard_does_not_raise_a_clock_somebody_else_has_set(tmp_path):
    # the clock it had left at 3600, applied by hand since: 3700 is not ours to give
    assert guard(tmp_path, 60000, clock=3600, target=3700, stamp=8) == 3600


# --- what bc250_apply.py leaves behind ----------------------------------------

@pytest.fixture
def apply_mod(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(os.path.join(ROOT, "vendor/bc250_smu_oc"))
    monkeypatch.syspath_prepend(os.path.join(ROOT, "system/opt/bc250_smu_oc"))
    spec = importlib.util.spec_from_file_location(
        "bc250_apply", os.path.join(ROOT, "system/opt/bc250_smu_oc/bc250_apply.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sent = []

    class Smu:
        refuse = False

        def __init__(self, **_k):
            pass

        def __getattr__(self, name):
            def call(value=None):
                if Smu.refuse and "0x8f" in name:
                    raise RuntimeError("no")
                sent.append((name[3:7], value))
            return call
    monkeypatch.setattr(mod, "Bc250Smu", Smu)
    monkeypatch.setattr(mod, "APPLIED", str(tmp_path / "applied"))
    monkeypatch.setattr(mod, "SMU_LOCK", str(tmp_path / "lock"))
    monkeypatch.setattr(mod.os, "geteuid", lambda: 0)

    def run(mhz, scale):
        conf = tmp_path / "c"
        mod.write_config(mhz, scale, 95, str(conf))
        sent.clear()
        mod.apply_config(str(conf))
        return [(n, v) for n, v in sent if n in ("0x50", "0x8f")]
    return mod, run, Smu


def test_a_deeper_undervolt_never_meets_the_higher_clock(apply_mod):
    _mod, run, _smu = apply_mod
    assert run(3800, -16) == [("0x50", -16), ("0x8f", 3800)]      # from stock, upwards
    assert run(3600, -30) == [("0x8f", 3600), ("0x50", -30)]      # down: clock first
    assert run(3700, -10) == [("0x50", -10), ("0x8f", 3700)]      # up: volts first


def test_only_a_clock_that_went_in_is_marked(apply_mod):
    mod, run, smu = apply_mod
    assert mod.applied_frequency() is None
    run(3700, -10)
    assert mod.applied_frequency() == 3700
    smu.refuse = True
    with pytest.raises(RuntimeError):
        run(3900, -24)
    assert mod.applied_frequency() == 3700


# --- from the old guard to the new one ------------------------------------------

def migrate(tmp_path, file_mhz, target, ours, ran, status=0):
    """The step of the postinst of skillfish-base, on fake /etc, /var and /run."""
    with open(os.path.join(ROOT, "scripts/build-debs-ci.sh"), encoding="utf-8") as f:
        step = f.read().split("# BEGIN guard-migration\n")[1].split("# END guard-migration")[0]
    for a, b in (("/var/lib/skillfish/thermal-guard", "old"), ("/etc/bc250-smu-oc.conf", "oc.conf"),
                 ("/run/skillfish-cpu-applied", "applied"), ("/run/skillfish-thermal-guard", "state"),
                 ("/proc/cpuinfo", "cpuinfo")):
        assert a in step
        step = step.replace(a, str(tmp_path / b))
    (tmp_path / "old").write_text(f"obiettivo={target}\nnostro={ours}\n")
    (tmp_path / "oc.conf").write_text(f"[overclock]\nfrequency = {file_mhz}\nscale = -16\nmax_temperature = 95\n")
    (tmp_path / "cpuinfo").write_text("cpu MHz\t\t: 1400.000\ncpu MHz\t\t: 3499.000\n")
    (tmp_path / "bin").mkdir()
    fake = tmp_path / "bin/systemctl"
    fake.write_text(f"#!/bin/sh\ncase \"$*\" in *MainStatus*) echo {status};; show*) echo {ran};; esac\nexit 0\n")
    fake.chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}/bin:{os.environ['PATH']}")
    r = subprocess.run(["sh", "-ec", step, "postinst", "configure", "26.12.7"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert not (tmp_path / "old").exists()
    return [(tmp_path / n).read_text() if (tmp_path / n).exists() else None for n in ("oc.conf", "applied", "state")]


def test_an_update_gives_back_the_clock_the_old_guard_had_taken(tmp_path):
    conf, mark, state = migrate(tmp_path, 3600, 3800, 3600, ran=81234567)
    assert "frequency = 3800\n" in conf and "scale = -16" in conf
    assert mark == "frequency=3600\nscale=-16\nmax_temperature=95\nstamp=1\n"     # what is running now
    assert state == "obiettivo=3800\nnostro=1\n"


def test_an_overclock_the_smu_refused_is_not_the_one_in_use(tmp_path):
    _conf, mark, _state = migrate(tmp_path, 3900, 3900, 3900, ran=81234567, status=1)
    assert mark is None


def test_an_update_touches_nothing_where_the_guard_had_done_nothing(tmp_path):
    conf, mark, state = migrate(tmp_path, 3700, 3700, 3700, ran=0)
    assert "frequency = 3700\n" in conf and mark is None and state is None
