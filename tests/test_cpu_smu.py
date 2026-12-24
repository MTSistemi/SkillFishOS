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


def guard(tmp_path, millidegrees, smu_ok, clock=3700, target=None, rounds=8):
    """Run the real script on a fake /sys and /etc for a few rounds."""
    for d in ("hwmon0", "bin", "state"):
        (tmp_path / d).mkdir()
    (tmp_path / "hwmon0/name").write_text("k10temp\n")
    if millidegrees is not None:
        (tmp_path / "hwmon0/temp1_input").write_text(f"{millidegrees}\n")
    oc = tmp_path / "oc.conf"
    oc.write_text(f"[overclock]\nfrequency = {clock}\nscale = -20\n")
    if target:
        (tmp_path / "state/tg").write_text(f"obiettivo={target}\nnostro={clock}\n")
    (tmp_path / "apply.py").write_text(f"import sys; sys.exit({0 if smu_ok else 1})\n")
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
                 ("/etc/bc250-smu-oc.conf", str(oc)),
                 ("/var/lib/skillfish/thermal-guard", f"{tmp_path}/state/tg"),
                 ("/opt/bc250_smu_oc/bc250_apply.py", f"{tmp_path}/apply.py")):
        assert a in s
        s = s.replace(a, b)
    script = tmp_path / "guard.sh"
    script.write_text(s)
    env = dict(os.environ, PATH=f"{tmp_path}/bin:{os.environ['PATH']}")
    subprocess.run(["sh", str(script)], env=env, timeout=30, capture_output=True)
    text = oc.read_text()
    assert "scale = -20" in text
    return int(text.split("frequency = ")[1].split()[0])


def test_guard_steps_down_when_hot(tmp_path):
    assert guard(tmp_path, 97000, True) == 3500


def test_guard_climbs_back_when_cold(tmp_path):
    assert guard(tmp_path, 60000, True, clock=3600, target=3700) == 3700


def test_guard_does_not_climb_without_a_temperature(tmp_path):
    assert guard(tmp_path, None, True, clock=3600, target=3700) == 3600


def test_guard_does_not_record_a_clock_the_smu_refused(tmp_path):
    assert guard(tmp_path, 97000, False) == 3700
