"""The system scripts, run for real with fake commands on the PATH.

Their paths are written in full (/etc/fstab, /var/lib/skillfish...), so each test
works on a copy of the script where those paths point into a temporary folder.
"""
import ast
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "system/usr/local/bin"
LIB = ROOT / "system/usr/local/lib/skillfish"
UNITS = ROOT / "system/etc/systemd/system"
pytestmark = pytest.mark.skipif(os.name == "nt", reason="the scripts are for Linux")


def module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


class Box:
    """A folder with fake commands, and scripts whose paths point inside it."""

    def __init__(self, tmp):
        self.tmp, self.bin = tmp, tmp / "bin"
        self.bin.mkdir()
        self.calls = tmp / "calls"
        self.calls.write_text("")

    def fake(self, name, body="exit 0"):
        f = self.bin / name
        f.write_text('#!/bin/bash\necho "%s $*" >> "%s"\n%s\n' % (name, self.calls, body))
        f.chmod(0o755)

    def script(self, source, **paths):
        text = pathlib.Path(source).read_text(encoding="utf-8")
        for old, new in paths.items():
            assert old in text, old
            text = text.replace(old, str(new))
        f = self.tmp / (pathlib.Path(source).name + ".copy")
        f.write_text(text, encoding="utf-8")
        return f

    def run(self, *cmd):
        env = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ["PATH"]))
        return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env, timeout=60)

    def called(self, start):
        return [c for c in self.calls.read_text().splitlines() if c.startswith(start)]


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


# --------------------------------------------------- what is written, and when --
CURVE = "[x]\na = 1\n[[safe-points]]\nfrequency = 350\nvoltage = 700\n[[safe-points]]\nfrequency = 2000\nvoltage = %d\n"


@pytest.fixture
def calibrate(monkeypatch, tmp_path):
    m = module(BIN / "skillfish-gpu-calibrate", "sf_calibrate")
    for k, v in {"GOV": "config.toml", "STATO": "", "SEGNAPOSTO": "mark", "PARTENZA": "start.toml"}.items():
        monkeypatch.setattr(m, k, str(tmp_path / v))
    monkeypatch.setattr(m, "sh", lambda *a, **k: None)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    m.gov = tmp_path / "config.toml"
    m.gov.write_text(CURVE % 1000)
    return m


def test_each_calibration_puts_its_own_start_aside(calibrate):
    for mv in (1000, 1020):
        calibrate.gov.write_text(CURVE % mv)
        calibrate.segna(calibrate.leggi_curva())
        calibrate.togli_segno()
    calibrate.scrivi_curva([(350, 700), (2000, 1060)])
    assert calibrate.ripristina() == 0 and calibrate.gov.read_text() == CURVE % 1020


def test_a_calibration_after_one_cut_short_starts_from_the_good_curve(calibrate, monkeypatch):
    good = calibrate.leggi_curva()
    calibrate.segna(good)
    calibrate.scrivi_curva([(350, 700), (2000, 940)])      # the trial, and then a hang
    monkeypatch.setattr(calibrate, "why_no_check", lambda: "")
    monkeypatch.setattr(calibrate, "altro_governor", lambda: "")
    monkeypatch.setattr(calibrate, "prova_a_ondate", lambda *a: (1, False, 0))   # nothing passes
    assert calibrate.taratura() == 1
    assert calibrate.leggi_curva() == good


def checker(calibrate, monkeypatch, tmp_path, script):
    p = tmp_path / "checker"
    p.write_text("#!/bin/sh\n" + script)
    p.chmod(0o755)
    monkeypatch.setattr(calibrate, "VERIFICA", str(p))


def test_a_checker_that_cannot_start_is_not_a_hung_gpu(calibrate, monkeypatch, tmp_path, capsys):
    checker(calibrate, monkeypatch, tmp_path, "echo no OpenCL GPU; exit 2\n")
    monkeypatch.setattr(calibrate, "altro_governor", lambda: "")
    before = calibrate.gov.read_text()
    assert calibrate.taratura() == 2 and calibrate.verifica() == 2
    assert "no OpenCL GPU" in capsys.readouterr().err
    assert calibrate.gov.read_text() == before, "no voltage is tried without a way to check it"
    monkeypatch.setattr(calibrate, "VERIFICA", str(tmp_path / "missing"))
    assert calibrate.verifica() == 2


def test_the_calibration_reads_what_the_checker_prints(calibrate, monkeypatch, tmp_path):
    source = (ROOT / "vendor/gpu-verify/skillfish-gpu-verify.c").read_text(encoding="utf-8")
    lines = [l for l in re.findall(r'printf\("([^"]*)\\n"', source) if l.startswith("  wrong ")]
    assert len(lines) == 2
    said = "round 9  integer errors 1  float errors 1\n" + "\n".join(l % n for l, n in zip(lines, (3, 4)))
    checker(calibrate, monkeypatch, tmp_path, "cat <<'E'\n%s\nE\nexit 1\n" % said.replace("%ld", "%d"))
    assert calibrate.why_no_check() == ""
    assert calibrate.una_prova(1) == (7, False)
    checker(calibrate, monkeypatch, tmp_path, "echo cut short; exit 2\n")
    assert calibrate.una_prova(1) == (0, True)


@pytest.mark.parametrize("damage", [None, "", "{half"])
def test_a_calibration_cut_short_gives_the_start_back(calibrate, damage):
    calibrate.segna(calibrate.leggi_curva())
    calibrate.scrivi_curva([(350, 700), (2000, 1060)])
    if damage is not None:
        pathlib.Path(calibrate.SEGNAPOSTO).write_text(damage)
    # started again before anybody put things right: the copy is still the good one
    calibrate.segna([(2000, 1060)]) if damage is None else None
    if damage is None:
        assert pathlib.Path(calibrate.PARTENZA).read_text() == CURVE % 1000
        assert calibrate.ripristina() == 0
    else:
        assert calibrate.recupero() == 0
    assert calibrate.gov.read_text() == CURVE % 1000 and not os.path.exists(calibrate.SEGNAPOSTO)


def test_two_switches_of_the_ai_mode_wait_for_each_other(box):
    lock = box.tmp / "lock"
    s = box.script(BIN / "skillfish-ai-mode", **{"/run/skillfish-ai-mode.lock": lock, "/var/lib/skillfish": box.tmp / "lib",
                                                 "/var/log/": str(box.tmp) + "/", "flock -w 90": "flock -w 1"})
    text = s.read_text()
    for part in ('uno_alla_volta\n    if [ -f "$SEGNA" ]', "uno_alla_volta\n    # A marker"):
        assert part in text
    f = box.tmp / "two.sh"
    f.write_text('log() { echo "$*"; }\nstato_json() { echo state; }\nLUCCHETTO="%s"\n%s\nuno_alla_volta\necho in\nsleep "$1"\n'
                 % (lock, text[text.index("uno_alla_volta() {"):text.index("log() {")]))
    first = subprocess.Popen(["bash", str(f), "2"], stdout=subprocess.PIPE, text=True)
    assert first.stdout.readline() == "in\n"
    r = box.run("bash", f, "0")
    assert r.returncode == 1 and "in progress" in r.stdout and "state" in r.stdout
    first.wait()
    assert box.run("bash", f, "0").stdout == "in\n"


@pytest.fixture
def cmos(monkeypatch, tmp_path):
    m = module(BIN / "skillfish-memcfg", "sf_memcfg")
    size = m.AREA[1] - m.AREA[0]
    m.mem = bytearray(size)
    block = bytearray(0x20)
    block[0:4] = b"CMSB"
    block[m.OFF_UMA:m.OFF_UMA + 2] = (512).to_bytes(2, "little")
    block[m.OFF_CHECKSUM:m.OFF_CHECKSUM + 2] = m.somma16(bytes(block[m.PAYLOAD[0]:m.PAYLOAD[1]])).to_bytes(2, "little")
    off = 0
    while off < size - 0x20:
        m.mem[:] = bytes(size)
        m.mem[off:off + 0x20] = block
        if m.trova_blocco(bytes(m.mem), m.AREA[0]) is not None:
            break
        off += 1
    m.written = []

    class Fake:
        def __init__(self, sola_lettura=True):
            pass

        def blocco(self, a, b):
            return bytes(m.mem[a - m.AREA[0]:b - m.AREA[0]])

        def scrivi(self, i, v):
            m.written.append(i)
            m.mem[i - m.AREA[0]] = v & 0xFF

        def chiudi(self):
            pass
    monkeypatch.setattr(m, "Cmos", Fake)
    monkeypatch.setattr(m, "BACKUP", str(tmp_path / "backup"))
    monkeypatch.setattr(m, "LUCCHETTO", str(tmp_path / "lock"))
    monkeypatch.setattr(m, "e_bc250", lambda: True)
    return m


def test_the_memory_settings_are_not_written_without_the_lock(cmos, monkeypatch, tmp_path):
    monkeypatch.setattr(cmos.os, "geteuid", lambda: 1000)
    assert cmos.blocca() is None and not (tmp_path / "lock").exists()
    monkeypatch.setattr(cmos.os, "geteuid", lambda: 0)
    held = cmos.blocca(True)
    assert held is not None
    held.close()
    monkeypatch.setattr(cmos, "LUCCHETTO", str(tmp_path / "missing" / "lock"))
    assert cmos.blocca() is None
    with pytest.raises(SystemExit):
        cmos.blocca(True)


def test_a_damaged_copy_of_the_memory_settings_is_not_written(cmos, monkeypatch, tmp_path):
    good = bytes(cmos.mem)
    f = tmp_path / "copy.bin"
    args = type("A", (), {"file": str(f), "forza": False})
    base = cmos.leggi_config(cmos.Cmos())[0]["base"] - cmos.AREA[0]
    bad = bytearray(good)
    bad[base + cmos.OFF_UMA] ^= 1
    f.write_bytes(bytes(bad))
    with pytest.raises(SystemExit):
        cmos.cmd_restore(args)
    f.write_bytes(good)
    monkeypatch.setattr(cmos, "e_bc250", lambda: False)
    with pytest.raises(SystemExit):
        cmos.cmd_restore(args)
    assert not cmos.written
    monkeypatch.setattr(cmos, "e_bc250", lambda: True)
    cmos.mem[base + cmos.OFF_UMA] ^= 4
    # all of the file, with the request in the place of what the firmware had answered
    assert cmos.cmd_restore(args) == 0
    assert bytes(cmos.mem) == good[:base] + b"APCB" + good[base + 4:]
    assert cmos.leggi_config(cmos.Cmos())[0]["checksum_ok"]
    # the checksum closes the job: until then the firmware must refuse the block
    assert cmos.written[-2:] == [cmos.AREA[0] + base + cmos.OFF_CHECKSUM + i for i in (0, 1)]
    assert os.listdir(cmos.BACKUP)


def test_a_refused_request_can_be_made_again(cmos):
    args = type("A", (), {"mb": 512, "forza": False})
    base = cmos.leggi_config(cmos.Cmos())[0]["base"] - cmos.AREA[0]
    for answer in (b"CMSB", b"$ABL", b"APCB"):
        cmos.mem[base:base + 4] = answer
        assert cmos.cmd_set(args) == 0
        assert not cmos.written, "it was already so"
    # the firmware said no, and the value it refused is still in the block
    for answer in cmos.REFUSED:
        cmos.mem[base:base + 4] = answer
        cmos.written.clear()
        assert cmos.cmd_set(args) == 0
        assert cmos.written and bytes(cmos.mem[base:base + 4]) == b"APCB"


# ------------------------------------------------------------- the graphics card --
def drm(tmp, number):
    """/sys/class/drm with the GPU of the BC-250 as card0 or as card1."""
    top = tmp / "drm"
    dev = top / ("card%d" % number) / "device"
    (dev / "hwmon/hwmon5").mkdir(parents=True)
    if number:
        (top / "card0/device").mkdir(parents=True)               # the boot screen
    for name, text in {"mem_info_vram_total": 512 << 20, "mem_info_vram_used": 64 << 20,
                       "pp_dpm_sclk": "0: 350Mhz\n1: 1500Mhz *", "hwmon/hwmon5/temp1_input": 47000,
                       "hwmon/hwmon5/power1_average": 30000000}.items():
        (dev / name).write_text("%s\n" % text)
    port = top / ("card%d-DP-1" % number)
    port.mkdir()
    (port / "edid").write_text("x" * 128)
    (port / "status").write_text("connected\n")
    return top


@pytest.mark.parametrize("number", [0, 1])
def test_the_gpu_is_found_whatever_its_number(box, number):
    top = drm(box.tmp, number)
    hud = box.script(BIN / "skillfish-hud-val", **{"/sys/class/drm": top, "/run/": "%s/run/" % box.tmp})
    for key, value in {"gpu_freq": "1500 MHz", "vram": "64", "vram_tot": "512", "gpu_temp": "47",
                       "apu_power": "30"}.items():
        assert box.run("bash", hud, key).stdout.strip() == value, key
    # nobody measures the load: no answer, and not a GPU at rest
    assert box.run("bash", hud, "gpu_util").stdout == ""
    (box.tmp / "run").mkdir(exist_ok=True)
    (box.tmp / "run/skillfish-gpu-util").write_text("0\n")
    assert box.run("bash", hud, "gpu_util").stdout == "0\n"
    game = box.script(BIN / "skillfish-hud-gpu", **{"/sys/class/drm": top, "/run/": "%s/run/" % box.tmp})
    assert "47 C  1500 MHz  30 W  64 MiB" in box.run("sh", game).stdout
    # the sampler is running: its numbers, without asking the SMU again
    powers = box.tmp / "run/skillfish-potenze"
    powers.write_text("91.7 12.0 70.1\n")
    (box.tmp / "run/skillfish-gpu-freq").write_text("1850\n")
    assert "47 C  1850 MHz  91 W  64 MiB" in box.run("sh", game).stdout
    # it has stopped: old numbers are not shown
    os.utime(powers, (1, 1))
    assert "47 C  1500 MHz  30 W  64 MiB" in box.run("sh", game).stdout


REGULATORS = {"name": "bc250_vrm", "in0_input": 12130, "in1_input": 1042, "in2_input": 981, "curr1_input": 12300,
              "curr2_input": 90000, "temp1_input": 44000, "temp2_input": 51000}


def chips(top, *described):
    for n, files in enumerate(described):
        (top / ("hwmon%d" % n)).mkdir(parents=True)
        for name, text in files.items():
            (top / ("hwmon%d" % n) / name).write_text("%s\n" % text)
    return top


def test_the_voltage_regulators_are_read_where_they_are(box):
    top = drm(box.tmp, 0)
    near = {"name": "nct6686", "temp3_input": 48000, "fan2_input": 1300}

    def everything(hwmon):
        hud = box.script(BIN / "skillfish-hud-val", **{"/sys/class/drm": top, "/sys/class/hwmon": hwmon})
        lines = box.run("bash", hud, "all").stdout.split("\n")
        said = dict(line.split(" ", 1) for line in lines if " " in line)
        assert said["vrm_temp"] == box.run("bash", hud, "vrm_temp").stdout.strip()
        return [said[k] for k in ("vrm_temp", "vin", "cpu_a", "gpu_a", "cpu_mv")]
    assert everything(chips(box.tmp / "new", near, REGULATORS)) == ["51", "12.13", "12.3", "90.0", "1042"]
    panel = box.script(BIN / "skillfish-hud-val", **{"/sys/class/drm": top, "/sys/class/hwmon": box.tmp / "new"})
    assert box.run("bash", panel, "vrm").stdout == "12.13 V   GPU 90 A   51°C\n"
    # an older kernel: the sensor the board has near them, and nothing made up
    assert everything(chips(box.tmp / "old", near)) == ["48", "", "", "", ""]
    assert everything(chips(box.tmp / "pc", {"name": "coretemp", "temp1_input": 50000})) == [""] * 5
    panel = box.script(BIN / "skillfish-hud-val", **{"/sys/class/drm": top, "/sys/class/hwmon": box.tmp / "old"})
    assert box.run("bash", panel, "vrm").stdout == ""


def test_the_panel_reads_its_sensors_without_starting_programs(box):
    """Ten values every two seconds: with a cat and an awk for each it was the most expensive
    thing of ours on the desktop."""
    top = drm(box.tmp, 0)
    chip = {"name": "nct6686", "fan1_input": 0, "fan2_input": 1387, "fan3_input": 640}
    hwmon = chips(box.tmp / "hw", {"name": "k10temp", "temp1_input": 52500}, chip, {"name": "amdgpu", "fan1_input": 900})
    (hwmon / "hwmon2" / "device" / "drm").mkdir(parents=True)
    (box.tmp / "run").mkdir(exist_ok=True)
    (box.tmp / "run/skillfish-gpu-freq").write_text("1850\n")
    hud = box.script(BIN / "skillfish-hud-val", **{"/sys/class/drm": top, "/sys/class/hwmon": hwmon,
                                                   "/run/": "%s/run/" % box.tmp})
    for key, value in {"cpu_temp": "53", "gpu_temp": "47", "gpu_freq": "1850 MHz", "vram": "64",
                       "fan": "1387", "fan_all": "1387 · 640"}.items():
        p = subprocess.run([shutil.which("bash"), str(hud), key], env={"PATH": "/nowhere"}, capture_output=True, text=True, timeout=20)
        assert (p.stdout.strip(), p.stderr) == (value, ""), key


def test_the_cluster_reads_the_gpu_whatever_its_number(box):
    top = drm(box.tmp, 1)
    m = module(box.script(BIN / "skillfish-cluster", **{"/sys/class/drm": top}), "sf_cluster_card")
    here = m.locale()
    there = json.loads(box.run("python3", "-c", m.RACCOGLI).stdout)
    for d in (here, there):
        assert (d["vram_totale"], d["clock"], d["temp"], d["watt"]) == (512 << 20, 1500, 47, 30)


def test_a_monitor_is_followed_whatever_the_number_of_the_card(box):
    top = drm(box.tmp, 1)
    debug = box.tmp / "dri/1/DP-1"
    debug.mkdir(parents=True)
    (debug / "trigger_hotplug").write_text("")
    script = box.script(BIN / "skillfish-dp-hotswap.sh",
                        **{"/sys/class/drm": top, "/sys/kernel/debug/dri": box.tmp / "dri"})
    # the second sleep is the end of the first round
    box.fake("sleep", 'n=$(grep -c "^sleep" "%s"); [ "$n" -ge 2 ] && kill $PPID; exit 0' % box.calls)
    box.run("bash", script)
    assert (debug / "trigger_hotplug").read_text() == "1\n"


def test_no_invisible_characters_in_the_code():
    # a "\1" written through one shell too many becomes the byte 0x01: the line
    # looks right in an editor, and does nothing
    bad = []
    for folder in ("system", "apps", "packages", "scripts", "iso", "kernel-build", "tests"):
        for f in (ROOT / folder).rglob("*"):
            if f.is_file() and not f.is_symlink():
                data = f.read_bytes()
                if b"\0" not in data and re.search(rb"[\x01-\x08\x0e-\x1a\x1c-\x1f]", data):
                    bad.append(str(f.relative_to(ROOT)))
    assert not bad


def test_memory_settings_are_read_one_program_at_a_time(cmos, monkeypatch):
    monkeypatch.setattr(cmos.time, "sleep", lambda s: None)
    monkeypatch.setattr(cmos.os, "geteuid", lambda: 0)
    held = cmos.blocca()
    with pytest.raises(SystemExit):
        cmos.blocca()
    held.close()
    cmos.blocca().close()


def test_a_full_disk_does_not_empty_fstab(box):
    fstab = box.tmp / "fstab"
    fstab.write_text("UUID=1 / btrfs defaults 0 0")
    text = (BIN / "skillfish-games-subvolume").read_text(encoding="utf-8")
    body = text[text.index("scrivi_fstab() {"):text.index("\ncrea() {")].replace("/etc/fstab", str(fstab))
    f = box.tmp / "w.sh"
    f.write_text('msg() { echo "$*"; }\n%s\n%s | scrivi_fstab\n' % (body, "awk -v r=\"$1\" '{ print } END { print r }' '%s'" % fstab))
    box.fake("sync", "exit 1")
    assert box.run("bash", f, "NEW /games").returncode != 0 and fstab.read_text() == "UUID=1 / btrfs defaults 0 0"
    box.fake("sync")
    assert box.run("bash", f, "NEW /games").returncode == 0
    assert fstab.read_text() == "UUID=1 / btrfs defaults 0 0\nNEW /games\n"
    assert sorted(p.name for p in box.tmp.glob("fstab*")) == ["fstab"]


def test_the_boot_parameters_are_replaced_whole(box):
    grub = box.tmp / "grub"
    line = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet tsc=directsync splash"\n'
    grub.write_text(line)
    grub.chmod(0o640)
    s = box.script(BIN / "skillfish-clean-cmdline", **{"/etc/default/grub": grub, "/sys/devices/virtual/dmi/id/product_name": box.tmp / "none"})
    box.fake("sync", "exit 1")
    assert "left as it was" in box.run("bash", s).stderr and grub.read_text() == line
    box.fake("sync")
    box.run("bash", s)
    assert grub.read_text() == 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n' and grub.stat().st_mode & 0o777 == 0o640


def test_the_cluster_node_is_a_copy_of_root(monkeypatch, tmp_path):
    m = module(BIN / "skillfish-cluster", "sf_cluster")
    built, home = tmp_path / "bin", tmp_path / "opt/rpc"
    built.mkdir()
    (built / "ggml-rpc-server").write_text("node")
    (built / "ggml-rpc-server").chmod(0o755)
    (built / "libggml.so.0").write_text("lib")
    (built / "libggml.so").symlink_to("libggml.so.0")
    (built / "notes").write_text("not ours")
    monkeypatch.setattr(m, "NODO", str(home / "ggml-rpc-server"))
    assert m._metti_nodo(str(built), []) == (m.NODO, "")
    assert sorted(p.name for p in home.iterdir()) == ["ggml-rpc-server", "libggml.so", "libggml.so.0", "version"]
    assert os.access(m.NODO, os.X_OK) and (home / "libggml.so").read_text() == "lib"
    # a library that is a link to somebody else's file does not get in
    (built / "libggml-x.so").symlink_to("/etc/shadow")
    assert m._metti_nodo(str(built), [])[0] == "" and not (home / "libggml-x.so").exists()


@pytest.mark.parametrize("before", [None, "", "old-key", "old-key\n"])
def test_the_key_of_the_cluster_does_not_break_the_ones_there(box, before):
    src = (BIN / "skillfish-cluster").read_text(encoding="utf-8")
    tree = ast.parse(src)
    cmd = next(ast.literal_eval(n.left) for n in ast.walk(tree)
               if isinstance(n, ast.BinOp) and isinstance(n.left, ast.Constant) and "authorized_keys" in str(n.left.value))
    keys = box.tmp / ".ssh/authorized_keys"
    keys.parent.mkdir()
    if before is not None:
        keys.write_text(before)
    for _ in range(2):
        r = subprocess.run(["sh", "-c", cmd % ("'new key'", "'new key'")], env=dict(os.environ, HOME=str(box.tmp)))
        assert r.returncode == 0
    assert keys.read_text().splitlines() == (["old-key"] if before and before.strip() else []) + ["new key"]


@pytest.mark.parametrize("body,runs", [("#!/bin/sh\necho installed >> $HOME/done\n", True), ("<html>404</html>", False), ("", False),
                                       ("#!/bin/sh\necho installed >> $HOME/done\nif true; then\n", False), (None, False)])
def test_only_a_whole_installer_is_run(box, body, runs):
    text = (BIN / "skillfish-unsloth-update").read_text(encoding="utf-8")
    start = text.index("sh -c '") + 7
    inner = text[start:text.index("' || {", start)]
    if body is None:
        box.fake("curl", "exit 22")
    else:
        (box.tmp / "body").write_text(body)
        box.fake("curl", 'cat "%s/body" > "$3"' % box.tmp)
    r = subprocess.run(["sh", "-c", inner], env=dict(os.environ, HOME=str(box.tmp), PATH="%s:%s" % (box.bin, os.environ["PATH"])),
                       capture_output=True, text=True)
    assert (r.returncode == 0) == runs and (box.tmp / "done").exists() == runs


def test_the_update_is_for_the_studio_in_use(box):
    """A second user pressing the button got 4 GB of their own, and the one in use stayed old."""
    text = (BIN / "skillfish-unsloth-update").read_text(encoding="utf-8")
    body = text[text.index("utente_vero() {"):text.index("\n}\n") + 3] + "utente_vero\n"
    for owner, expected in (("ann", "ann"), ("", "bob")):
        box.fake("python3", "echo '%s'" % owner)
        r = subprocess.run(["bash", "-c", body], capture_output=True, text=True,
                           env=dict(os.environ, SUDO_USER="bob", PATH="%s:%s" % (box.bin, os.environ["PATH"])))
        assert r.stdout.strip() == expected


# ------------------------------------------------- boot menu, SSD cleanup, fan --
MENU = """menuentry 'SkillFish OS' --class debian $menuentry_id_option 'gnulinux-simple-aa-bb' {
}
submenu '%s' $menuentry_id_option 'gnulinux-advanced-aa-bb' {
\tmenuentry '%s 7.4.0-skillfishos' --class debian $menuentry_id_option 'gnulinux-7.4.0-skillfishos-advanced-aa-bb' {
\t}
\tmenuentry '%s 7.4.0-skillfishos (recovery)' --class debian $menuentry_id_option 'gnulinux-7.4.0-skillfishos-recovery-aa-bb' {
\t}
}
"""


@pytest.mark.parametrize("sub,entry", [
    ("Advanced options for SkillFish OS", "SkillFish OS, with Linux"),
    ("Opzioni avanzate per SkillFish OS", "SkillFish OS, con Linux"),
    ("Расширенные параметры", "SkillFish OS, с Linux"),
])
def test_a_kernel_is_found_in_the_boot_menu_in_any_language(box, sub, entry):
    cfg = box.tmp / "grub.cfg"
    cfg.write_text(MENU % (sub, entry, entry), encoding="utf-8")
    text = (BIN / "skillfish-kernel-helper").read_text(encoding="utf-8")
    body = text[text.index("grub_target() {"):]
    f = box.tmp / "target.sh"
    f.write_text('set -eu\nGCFG="%s"\n%s\ngrub_target "$1"\n' % (cfg, body[:body.index("\n}") + 2]), encoding="utf-8")
    r = box.run("bash", f, "7.4.0-skillfishos")
    assert r.stdout.strip() == "gnulinux-advanced-aa-bb>gnulinux-7.4.0-skillfishos-advanced-aa-bb"
    assert box.run("bash", f, "7.4.0").returncode != 0


@pytest.mark.parametrize("line,expected", [
    ("OnCalendar=*-*-* 04:30:00", "giorno\t04:30"), ("OnCalendar=Mon *-*-* 04:30:00", "settimana\t04:30"),
    ("OnCalendar=*-*-01 04:30:00", "mese\t04:30"), (None, "settimana\t"),
])
def test_the_period_of_the_ssd_cleanup_is_read_back(box, line, expected):
    if line:
        d = box.tmp / "units" / "fstrim.timer.d"
        d.mkdir(parents=True)
        (d / "zz-skillfish.conf").write_text("[Timer]\nOnCalendar=\n%s\n" % line)
    box.fake("systemctl", '[ "$1" = is-enabled ] && echo enabled; exit 0')
    box.fake("btrfs")
    s = box.script(ROOT / "apps/snapshots/skillfish-btrfs-manutenzione", **{"/etc/systemd/system": box.tmp / "units"})
    row = [x for x in box.run("bash", s, "stato").stdout.splitlines() if x.startswith("LAVORO\ttrim")]
    assert row and row[0].startswith("LAVORO\ttrim\t" + expected)


def test_a_fan_curve_too_long_is_refused_not_cut():
    fan = module(ROOT / "apps/fan/skillfish-fan-helper", "sf_fan_helper")
    points = [[30 + 4 * i, 20 + 5 * i] for i in range(fan.PUNTI_MAX + 1)]
    assert len(fan.pulisci({"curva": points[:-1], "sorgenti": ["cpu"]})["curva"]) == fan.PUNTI_MAX
    with pytest.raises(SystemExit):
        fan.pulisci({"curva": points, "sorgenti": ["cpu"]})


# ------------------------------------------------------------------ units --
def test_host_keys_do_not_start_a_disabled_ssh():
    lines = (UNITS / "skillfish-sshd-keygen.service").read_text(encoding="utf-8").splitlines()
    assert not [x for x in lines if x.startswith(("Wants=", "Requires=")) and "ssh" in x]
    assert "Before=ssh.service ssh.socket sshd.service" in lines


def test_first_boot_service_can_be_started_again_in_the_same_boot():
    lines = (UNITS / "skillfish-firstboot-flatpaks.service").read_text(encoding="utf-8").splitlines()
    assert "RemainAfterExit=yes" not in lines


# ---------------------------------------------------- the kernel manager --
@pytest.mark.parametrize("status", ["hold ok installed", "install ok installed"])
def test_a_held_kernel_is_purged_not_deleted_by_hand(box, status):
    boot = box.tmp / "boot"
    boot.mkdir()
    for v in ("1.0-old", "2.0-new"):
        (boot / ("vmlinuz-" + v)).write_text("")
    box.fake("id", "echo 0")
    box.fake("uname", "echo 2.0-new")
    box.fake("dpkg-query", '[[ "$*" == *linux-image-1.0-old ]] && printf "%s"' % status)
    for c in ("apt-get", "apt-mark", "update-grub", "grub-mkconfig"):
        box.fake(c)
    s = box.script(BIN / "skillfish-kernel-helper", **{"/boot": boot})
    r = box.run("bash", s, "uninstall", "1.0-old")
    assert "purging: linux-image-1.0-old" in r.stdout, r.stdout + r.stderr
    assert box.called("apt-get -o DPkg::Lock::Timeout=300 purge -y linux-image-1.0-old")
    assert not box.called("apt-get autoremove")       # nobody asked for more than this kernel
    assert (boot / "vmlinuz-1.0-old").exists()        # apt's job, not rm's


def test_a_kernel_that_stays_keeps_its_hold_and_its_place(box):
    boot, grub = box.tmp / "boot", box.tmp / "grub"
    boot.mkdir()
    for v in ("1.0-old", "2.0-new"):
        (boot / ("vmlinuz-" + v)).write_text("")
    line = 'GRUB_DEFAULT="gnulinux-advanced-a>gnulinux-1.0-old-advanced-a"\n'
    grub.write_text(line)
    box.fake("uname", "echo 2.0-new")
    box.fake("dpkg-query", '[[ "$*" == *linux-image-1.0-old ]] && printf "hold ok installed"')
    box.fake("apt-mark", '[ "$1" = showhold ] && echo linux-image-1.0-old; exit 0')
    box.fake("apt-get", "exit 100")
    for c in ("update-grub", "grub-mkconfig"):
        box.fake(c)
    s = box.script(BIN / "skillfish-kernel-helper", **{"/boot": boot, "G=/etc/default/grub": "G=%s" % grub})
    r = box.run("bash", s, "uninstall", "1.0-old")
    assert r.returncode == 6 and "FAILED" in r.stdout
    assert grub.read_text() == line and box.called("apt-mark hold linux-image-1.0-old")


def test_removing_a_kernel_leaves_the_default_of_another(box):
    boot, grub = box.tmp / "boot", box.tmp / "grub"
    boot.mkdir()
    for v in ("1.0-sf", "1.0-sf-x64"):
        (boot / ("vmlinuz-" + v)).write_text("")
    line = 'GRUB_DEFAULT="gnulinux-advanced-a>gnulinux-1.0-sf-x64-advanced-a"\n'
    grub.write_text(line)
    box.fake("uname", "echo 1.0-sf-x64")
    box.fake("dpkg-query")
    for c in ("apt-get", "apt-mark", "update-grub", "grub-mkconfig"):
        box.fake(c)
    s = box.script(BIN / "skillfish-kernel-helper", **{"/boot": boot, "G=/etc/default/grub": "G=%s" % grub,
                                                       "/usr/lib/modules": box.tmp, "/lib/modules": box.tmp})
    assert box.run("bash", s, "uninstall", "1.0-sf").returncode == 0
    assert grub.read_text() == line and not (boot / "vmlinuz-1.0-sf").exists()


@pytest.mark.parametrize("gone", [True, False])
def test_the_default_does_not_go_back_to_a_kernel_that_is_gone(box, gone):
    """apt fails for another package too, after it has removed this one."""
    boot, grub = box.tmp / "boot", box.tmp / "grub"
    boot.mkdir()
    for v in ("1.0-a", "1.0-b"):
        (boot / ("vmlinuz-" + v)).write_text("")
    line = 'GRUB_DEFAULT="gnulinux-advanced-x>gnulinux-1.0-a-advanced-x"\n'
    grub.write_text(line)
    box.fake("uname", "echo 1.0-b")
    box.fake("dpkg-query", "printf 'hold ok installed'")
    box.fake("apt-get", ("rm -f %s/vmlinuz-1.0-a; " % boot if gone else "") + "exit 100")
    for c in ("apt-mark", "update-grub", "grub-mkconfig"):
        box.fake(c)
    s = box.script(BIN / "skillfish-kernel-helper", **{"/boot": boot, "G=/etc/default/grub": "G=%s" % grub,
                                                       "/usr/lib/modules": box.tmp, "/lib/modules": box.tmp})
    assert box.run("bash", s, "uninstall", "1.0-a").returncode == (0 if gone else 6)
    assert (grub.read_text() == line) is not gone


# --------------------------------------------------- the /games subvolume --
def games(box, mount_ok=True, fstab="UUID=x / btrfs defaults 0 0\n"):
    box.fake("find")                                  # not the /games of this machine
    etc = box.tmp / "fstab"
    etc.write_text(fstab)
    box.fake("findmnt", 'case "$*" in *SOURCE*) echo "/dev/sda2[/@]";; *FSTYPE*) echo btrfs;; '
                        '*OPTIONS*) echo "rw,noatime,compress=zstd:3,ssd,subvolid=256,subvol=/@";; esac')
    box.fake("mountpoint", "exit 1")
    box.fake("btrfs")
    box.fake("umount")
    box.fake("blkid", "echo 1234-abcd")
    box.fake("mount", '[ "$1" = -o ] && exit 0; exit %d' % (0 if mount_ok else 32))
    box.fake("systemctl")
    for c in ("chattr", "chown", "flatpak"):
        box.fake(c)
    s = box.script(BIN / "skillfish-games-subvolume",
                   **{"/etc/fstab": etc, "mkdir -p /games": "mkdir -p %s/games" % box.tmp})
    return box.run("bash", s, "crea"), etc


def test_games_line_mounts_and_never_stops_the_boot(box):
    r, etc = games(box)
    line = etc.read_text().splitlines()[-1]
    assert r.returncode == 0, r.stdout + r.stderr
    assert line == ("UUID=1234-abcd /games btrfs rw,noatime,compress=zstd:3,ssd,nofail,"
                    "subvol=/@games 0 0")


def test_games_line_that_does_not_mount_is_taken_out(box):
    before = "UUID=x / btrfs defaults 0 0"            # and no newline at the end
    r, etc = games(box, mount_ok=False, fstab=before)
    assert r.returncode == 1
    assert etc.read_text().rstrip("\n") == before


# ----------------------------------------------------------- the mirrors --
SIGNED = ("-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA512\n\n# ours\nhttps://good.example/apt\n"
          "-----BEGIN PGP SIGNATURE-----\n\niQabc\n-----END PGP SIGNATURE-----\n")


def test_only_the_signed_text_is_read():
    m = module(BIN / "skillfish-aggiorna-mirror", "mirror")
    good = ["https://good.example/apt"]
    assert m.valida(m.testo_firmato(SIGNED.encode())) == good
    assert m.valida(m.testo_firmato(SIGNED.replace("\n", "\r\n").encode())) == good
    evil = "https://evil.example/apt\n"
    for bad in ("x\n\n" + evil + SIGNED,                              # in front of the block
                SIGNED + evil,                                        # after it
                SIGNED + SIGNED,
                SIGNED.replace("Hash: SHA512\n", "Hash: SHA512\n" + evil),   # among the headers
                "", "https://good.example/apt\n"):
        assert m.testo_firmato(bad.encode()) is None, bad


# ------------------------------------------------------- the Hub's engine --
def engine(box, command, **more):
    for c in ("systemctl", "apt-get", "dpkg", "gpg", "flatpak", "snap", "fwupdmgr"):
        if not (box.bin / c).exists():
            box.fake(c, "exit 1" if c == "systemctl" else "exit 0")
    state, src, keys = box.tmp / "hub", box.tmp / "src", box.tmp / "keys"
    for d in (state, src, keys):
        d.mkdir(exist_ok=True)
    s = box.script(LIB / "hub-comune.sh", **dict({
        "/var/lib/skillfish/hub": state, "/etc/apt/sources.list.d": src,
        "/usr/share/keyrings": keys, "/home/": "%s/home/" % box.tmp}, **more))
    return box.run("bash", "-c", '. "%s"; %s' % (s, command)), state, src, keys


@pytest.mark.parametrize("name,good", [
    ("vlc", 1), ("g++", 1), ("libc6:i386", 1), ("python3.13", 1), ("0ad", 1), ("libstdc++6", 1),
    ("./x.deb", 0), ("/tmp/x.deb", 0), ("-oAPT::Update::Pre-Invoke::=sh", 0), ("--reinstall", 0),
    ("sudo-", 0), ("a b", 0), ("", 0), ("vlc=1.0", 0), ("vlc/sid", 0), ("x;id", 0)])
def test_only_package_names_reach_apt(box, name, good):
    r, *_ = engine(box, "nomi_pacchetto '%s'" % name)
    assert (r.returncode == 0) == bool(good)


def test_a_local_file_does_not_enter_from_the_signed_door(box):
    r, *_ = engine(box, "esegui_azione installa ./x.deb")
    assert r.returncode == 2 and not box.called("apt-get")
    r, *_ = engine(box, "esegui_azione firmware --force")
    assert r.returncode == 2 and not box.called("fwupdmgr")


def test_a_quote_in_a_file_name_keeps_the_state_readable(box):
    _r, state, *_ = engine(box, r"""scrivi_stato finita 1 deb '/tmp/a "b" \c.deb'""")
    d = json.loads((state / "tx.json").read_text())
    assert d["stato"] == "finita" and d["azione"] == 'deb /tmp/a "b" \\c.deb'


def test_a_failed_user_flatpak_update_is_not_a_success(box):
    (box.tmp / "home/anna/.local/share/flatpak/app").mkdir(parents=True)
    box.fake("runuser", '[[ "$*" == *"--user update"* ]] && exit 7; exit 0')
    r, state, *_ = engine(box, "esegui_azione aggiorna")
    assert r.returncode == 7, r.stdout + r.stderr
    assert json.loads((state / "tx.json").read_text())["rc"] == 7
    assert box.called("dpkg --force-confdef --force-confold --configure -a")


def test_an_update_repairs_first_and_asks_before_removing(box):
    share = ROOT / "system/usr/share/skillfish"
    log = box.tmp / "apt.log"
    box.fake("apt-get", 'echo "$*" >> %s\ncase "$*" in *--assume-no*) printf "%%s\\n" "The following packages will be REMOVED:" "   kate (1)";; esac' % log)
    r, state, *_ = engine(box, "esegui_azione aggiorna", **{"/usr/share/skillfish": share})
    steps = [x for x in log.read_text().splitlines() if "--assume-no" not in x]
    assert r.returncode == 75 and json.loads((state / "tx.json").read_text())["rc"] == 75
    assert any("--no-remove --fix-broken install" in x for x in steps)
    assert not any("full-upgrade" in x for x in steps), "kate was nobody's choice"
    log.unlink()
    r, *_ = engine(box, "esegui_azione aggiorna --agreed kate", **{"/usr/share/skillfish": share})
    steps = [x for x in log.read_text().splitlines() if "--assume-no" not in x]
    assert r.returncode == 0 and any(x.endswith("full-upgrade") for x in steps)
    log.unlink()
    r, *_ = engine(box, "esegui_azione installa vlc --agreed kate", **{"/usr/share/skillfish": share})
    assert r.returncode == 0 and "-y" in log.read_text().split(" install vlc")[1]
    r, *_ = engine(box, "esegui_azione aggiorna --agreed -oX=y", **{"/usr/share/skillfish": share})
    assert r.returncode == 2


def test_a_repository_that_does_not_work_is_not_ok(box):
    box.fake("apt-get", "exit 100")
    r, _s, src, _k = engine(box, "repo_aggiungi prova VHlwZXM6IGRlYgo=")
    assert r.returncode == 100 and "OK" not in r.stdout
    assert not list(src.iterdir()), "a dead source would break every update from now on"
    (src / "debian.sources").write_text("the real one")
    r, _s, src, _k = engine(box, "repo_aggiungi debian VHlwZXM6IGRlYgo=")
    assert r.returncode == 1 and (src / "debian.sources").read_text() == "the real one"
    r, _s, src, _k = engine(box, "repo_aggiungi altra '%%%'")
    assert r.returncode == 1 and not (src / "altra.sources").exists()


def test_a_page_that_is_not_a_key_does_not_replace_the_good_one(box):
    box.fake("gpg", "exit 2")
    box.fake("dpkg", "exit 1")
    (box.tmp / "keys").mkdir()
    (box.tmp / "keys/prova.gpg").write_text("good")
    r, *_x, keys = engine(box, "chiave_aggiungi prova PGh0bWw+")
    assert r.returncode == 1 and "not a valid key" in r.stderr
    assert (keys / "prova.gpg").read_text() == "good"


def test_a_key_another_repository_uses_is_not_replaced(box):
    box.fake("gpg", "cat")
    box.fake("dpkg", "exit 1")
    _r, _state, src, keys = engine(box, ":")
    (keys / "prova.gpg").write_text("good")
    listed = src / "prova.list"
    listed.write_text("deb [signed-by=%s] https://x stable main\n" % (keys / "prova.gpg"))
    r, *_ = engine(box, "chiave_aggiungi prova bmV3")
    assert r.returncode == 1 and "another repository" in r.stderr
    assert (keys / "prova.gpg").read_text() == "good" and not (keys / "prova.gpg.nuovo").exists()
    r, *_ = engine(box, "chiave_aggiungi prova Z29vZA==")       # the same one
    assert r.returncode == 0
    listed.unlink()                                             # nobody uses it any more
    r, *_ = engine(box, "chiave_aggiungi prova bmV3")
    assert r.returncode == 0 and (keys / "prova.gpg").read_text() == "new"


def test_the_notifier_starts_the_hub_in_its_own_unit(monkeypatch):
    m = module(ROOT / "apps/hub/skillfish-hub-notify", "notify")
    seen = []
    monkeypatch.setattr(m.subprocess, "call", lambda c: seen.append(c) or 0)
    monkeypatch.setattr(m.subprocess, "Popen", lambda *a, **k: pytest.fail("child of the service"))
    m.open_apart("skillfish-hub")
    assert seen[0][:2] == ["systemd-run", "--user"] and seen[0][-1].endswith("/skillfish-hub")
    assert "--setenv=SFX_HUB_VIEW=updates" in seen[0]


# ------------------------------------------------------- the calibration --
def test_no_calibration_when_nobody_reads_that_curve(monkeypatch, tmp_path):
    m = module(BIN / "skillfish-gpu-calibrate", "calibrate")
    conf = tmp_path / "config.toml"
    conf.write_text("[[safe-points]]\nfrequency = 2000\nvoltage = 1000\n")
    monkeypatch.setattr(m, "GOV", str(conf))
    monkeypatch.setattr(m, "VERIFICA", str(conf))
    monkeypatch.setattr(m, "STATO", str(tmp_path / "state"))
    monkeypatch.setattr(m, "scrivi_curva", lambda _p: pytest.fail("the curve was written"))
    monkeypatch.setattr(m, "segna", lambda _p: pytest.fail("the marker was written"))
    monkeypatch.setattr(m.subprocess, "call", lambda _c: 0)          # the V/F governor is active
    assert m.taratura() == 2
    monkeypatch.setattr(m.subprocess, "call", lambda _c: 3)
    assert m.altro_governor() == ""
    monkeypatch.setattr(m, "GOV", str(tmp_path / "missing"))
    assert m.altro_governor()


# ------------------------------------------------------ the 8-core unlock --
def test_the_unlock_does_not_reboot_for_ever(tmp_path):
    source = (BIN / "skillfish-core-unlock").read_text(encoding="utf-8")
    keep = [n for n in ast.parse(source).body
            if isinstance(n, ast.FunctionDef) and "reboot" in n.name
            or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("COUNTER", "MAX_REBOOTS")]
    space = {"os": os, "sys": __import__("sys")}
    exec(compile(ast.Module(keep, []), "unlock", "exec"), space)
    counter = str(tmp_path / "lib" / "reboots")
    ask = [space["may_reboot"](counter) for _ in range(8)]
    # three reboots, then a boot that goes on with 6 cores, then it tries again
    assert ask == [True, True, True, False, True, True, True, False]
    space["forget_reboots"](counter)                     # the 8 cores are there
    assert space["reboots_so_far"](counter) == 0 and not os.path.exists(counter)
    (tmp_path / "file").write_text("")
    assert space["may_reboot"](str(tmp_path / "file" / "x")) is False      # it cannot be counted
    # the count comes before the write in the SMU, and is dropped when the 8 cores are on
    assert source.index("if not may_reboot():") < source.index("st = send(MSG_WRITE")
    assert "if mask == 0xFF:\n    forget_reboots()" in source


# ---------------------------------------------------------- the first boot --
def first_boot(box, free_mb, network="exit 0"):
    state = box.tmp / "lib"
    state.mkdir()
    (state / "primo-avvio-scelte.txt").write_text("org.example.App\n")
    box.fake("df", 'printf "Avail\\n %dM\\n"' % free_mb)
    box.fake("flatpak", '[ "$1" = install ] && exit 1; [ "$1" = info ] && exit 1; exit 0')
    for c in ("runuser", "pgrep", "sleep", "du"):
        box.fake(c, "exit 1")
    box.fake("getent", network)
    s = box.script(BIN / "skillfish-install-flatpaks", **{
        "/var/lib/skillfish": state, "/var/log/skillfish-flatpaks.log": box.tmp / "log",
        "/usr/local/bin/skillfish-giochi-cartella": box.tmp / "none"})
    box.run("bash", s)
    return json.loads((state / "flatpaks-stato.json").read_text())


@pytest.mark.parametrize("runtime,kb", [("exit 0", 621900), ("exit 1", 621900 + 1200000)])
def test_the_bar_knows_how_much_has_to_arrive(box, runtime, kb):
    # as flatpak 1.18 writes it, with a no-break space before the unit
    box.fake("flatpak", '''case "$*" in
"info "*) %s ;;
*--cached*) echo "Version: 51.1" ;;
*heroic*) printf ' Download Size: 323.8\\302\\240MB\\nInstalled Size: 621.9\\302\\240MB\\n       Runtime: org.x.Platform/x86_64/26.08\\n' ;;
*Platform*) printf 'Installed: 1.2\\302\\240GB\\n' ;;
esac''' % runtime)
    text = (BIN / "skillfish-install-flatpaks").read_text(encoding="utf-8")
    s = box.tmp / "size"
    s.write_text("export LC_ALL=C.UTF-8\n" + text[text.index("remoto() {"):text.index("# The window is told")]
                 + "peso_atteso com.heroic; echo nothing | peso\n", encoding="utf-8")
    assert box.run("bash", s).stdout.split() == [str(kb), "0"]


def test_no_space_is_said_to_the_window(box):
    d = first_boot(box, 1200)
    assert d["fase"] == "spazio"
    assert d["app"][0]["stato"] == "attesa" and not box.called("flatpak install")


def test_with_space_it_does_try(box):
    d = first_boot(box, 90000)
    assert d["fase"] == "incompleto" and len(box.called("flatpak install")) == 3


def test_it_waits_for_the_wifi_to_be_connected(box):
    # two looks without a network, then it is there: the download starts by itself
    count = box.tmp / "looks"
    d = first_boot(box, 90000, 'echo x >> %s; [ "$(wc -l < %s)" -gt 2 ]' % (count, count))
    assert len(count.read_text().split()) >= 3
    assert "waiting for it" in (box.tmp / "log").read_text()
    assert d["fase"] == "incompleto" and box.called("flatpak install")


# --------------------------------------------- root in the homes of others --
def test_the_menu_fix_does_not_follow_a_link_as_root():
    source = (BIN / "skillfish-menu-icon-fix").read_text(encoding="utf-8")
    body = source.split("def sistema_da_utente", 1)[1].split("def main", 1)[0]
    assert "os.seteuid(casa.st_uid)" in body
    assert "sistema_da_utente(p)" in source.split("def main", 1)[1]


def test_the_games_folder_writes_the_heroic_file_as_the_user():
    source = (BIN / "skillfish-giochi-cartella").read_text(encoding="utf-8")
    assert 'cat > "$CONF_H"' not in source
    assert 'runuser -u "$UTENTE" -- tee "$CONF_H"' in source
    assert "chown -R" not in source


def test_the_copies_are_the_same():
    for a, b in (("apps/hub/skillfish-hub", "skillfish-hub"),
                 ("apps/hub/skillfish-hub-helper", "skillfish-hub-helper"),
                 ("apps/kernel-manager/skillfish-kernel-helper", "skillfish-kernel-helper")):
        assert (ROOT / a).read_bytes() == (BIN / b).read_bytes(), b


@pytest.mark.parametrize("action,verb", [("apt-install", "install"), ("apt-remove", "purge")])
@pytest.mark.parametrize("copy", [BIN / "skillfish-hub-helper", ROOT / "apps/hub/skillfish-hub-helper"])
def test_the_helper_hands_the_names_to_apt(box, action, verb, copy):
    """The names are arguments of apt, on one command: once a line break here
    made the shell run the first package as if it were a program."""
    box.fake("vlc", 'echo "ran as a program"')
    engine(box, "true")                                   # writes the patched engine
    s = box.script(copy, **{"/usr/local/lib/skillfish/hub-comune.sh": box.tmp / "hub-comune.sh.copy"})
    r = box.run("bash", s, action, "vlc", "mpv")
    assert r.returncode == 0, r.stderr
    line = [c for c in box.called("apt-get") if " %s " % verb in c]
    assert len(line) == 1 and line[0].endswith(" %s vlc mpv" % verb), box.calls.read_text()
    assert not box.called("vlc")
    n = len(box.called("apt-get"))
    assert box.run("bash", s, action, "./x.deb").returncode == 2
    assert len(box.called("apt-get")) == n


def test_every_script_still_parses():
    """bash -n and a compile of everything these fixes touched."""
    for name in ("skillfish-hub-helper", "skillfish-kernel-helper", "skillfish-games-subvolume",
                 "skillfish-giochi-cartella", "skillfish-install-flatpaks",
                 "skillfish-primo-avvio-helper", "skillfish-repair-desktop"):
        subprocess.run(["bash", "-n", str(BIN / name)], check=True)
    subprocess.run(["bash", "-n", str(LIB / "hub-comune.sh")], check=True)
    for name in ("skillfish-core-unlock", "skillfish-gpu-calibrate", "skillfish-menu-icon-fix",
                 "skillfish-aggiorna-mirror", "skillfish-hub"):
        compile((BIN / name).read_text(encoding="utf-8"), name, "exec")


# ------------------------------------------------------ the Console session --
@pytest.mark.parametrize("settings, variables, expected", [
    (None, [], "-W 1920 -H 1080 -r 60"),
    ({"console": {"w": 3840, "h": 2160, "r": 120}}, [], "-W 3840 -H 2160 -r 120"),
    ({"console": {"w": 3840, "h": 2160, "r": 120}}, ["GAMESCOPE_W=1280", "GAMESCOPE_H=720"], "-W 1280 -H 720 -r 120"),
    ({"console": {"w": "3840; reboot", "h": 2160, "r": 120}}, [], "-W 1920 -H 1080 -r 60"),
    ({"console": {"w": 3840}}, [], "-W 1920 -H 1080 -r 60"),
])
def test_the_console_uses_the_size_chosen_in_the_control_center(box, settings, variables, expected):
    home = box.tmp / "home"
    (home / ".config" / "skillfish").mkdir(parents=True)
    if settings is not None:
        (home / ".config" / "skillfish" / "control-center.json").write_text(json.dumps(settings))
    box.fake("gamescope")
    s = box.script(BIN / "skillfish-gaming-mode", **{
        "GS=/usr/games/gamescope": "GS=%s" % (box.bin / "gamescope"),
        "/sys/class/drm": box.tmp / "none", "/usr/local/bin/skillfish-console-native": "true"})
    box.run("env", "-u", "GAMESCOPE_W", "-u", "GAMESCOPE_H", "-u", "GAMESCOPE_R",
            "HOME=%s" % home, *variables, "bash", s)
    assert expected in box.called("gamescope")[0]


# ----------------------------------------------------------- the ISO images --
@pytest.mark.parametrize("still_open", [True, False])
def test_an_image_in_use_is_not_called_unmounted(box, still_open):
    box.fake("losetup", "echo /dev/loop7")
    box.fake("udisksctl", '[ "$1" = unmount ] && exit 1; exit 0' if still_open
             else '[ "$1" = unmount ] && touch %s; exit 0' % (box.tmp / "out"))
    box.fake("findmnt", '[ -e %s ] || { [ "${@: -1}" = /dev/loop7 ] && echo /run/media/x; }' % (box.tmp / "out"))
    box.fake("kdialog")
    s = box.script(BIN / "skillfish-iso-mount", **{"/usr/local/lib/skillfish/lang.sh": box.tmp / "none"})
    r = box.run("sh", s, "-u", "/tmp/some.iso")
    assert r.returncode == (1 if still_open else 0)
    for _ in range(50):                 # the notice is sent aside
        if box.called("kdialog"):
            break
        time.sleep(0.05)
    said = " ".join(box.called("kdialog"))
    assert ("still in use" in said) is still_open
    assert bool(box.called("udisksctl loop-delete")) is not still_open


@pytest.mark.parametrize("on", [0, 1])
def test_every_repository_of_a_file_is_switched(box, on):
    src = box.tmp / "src"
    src.mkdir()
    f = src / "debian.sources"
    f.write_text("# Debian\nTypes: deb\nURIs: http://a\nenabled: %s\n\nTypes: deb\nURIs: http://security\n"
                 % ("no" if on else "yes"))
    r, *_ = engine(box, "repo_accendi debian %d" % on)
    assert r.returncode == 0, r.stderr
    word = "yes" if on else "no"
    assert f.read_text() == ("# Debian\nTypes: deb\nURIs: http://a\nEnabled: %s\n\n"
                             "Types: deb\nURIs: http://security\nEnabled: %s\n" % (word, word))
    assert [x.name for x in src.iterdir()] == ["debian.sources"]


@pytest.mark.parametrize("text", ["Перед обновлением " * 20, "x" * 119 + "перед", "prima dell'aggiornamento"], ids=["russian", "on the edge", "short"])
def test_a_long_snapshot_description_is_cut_between_letters(box, text):
    out = box.tmp / "description"
    box.fake("snapper", '[ "$3" = create ] && printf %s "${@: -1}" > "' + str(out) + '"\nexit 0')
    script = box.script(ROOT / "apps/snapshots/skillfish-snapshots-helper",
                        **{"/usr/local/bin/skillfish-snapshot-menu": box.tmp / "none"})
    r = box.run("env", "LC_ALL=C", "bash", script, "crea", text)        # pkexec clears the language
    assert r.returncode == 0, r.stderr
    assert out.read_bytes().decode("utf-8") == text[:120]


# ------------------------------------------------------ the HUD configuration --
def test_a_hud_configuration_cut_short_does_not_take_the_place_of_the_good_one(box):
    box.fake("val", "echo 5")
    script = box.script(BIN / "skillfish-hud-config", **{"/usr/local/bin/skillfish-hud-val": box.bin / "val"})
    out = box.tmp / "skillfish.conf"
    box.fake("skillfish-theme")
    assert box.run("bash", script, out).returncode == 0
    good = out.read_text()
    assert good.rstrip().endswith("]];") and out.stat().st_mode & 0o777 == 0o644
    # the disk fills up half way
    box.fake("skillfish-theme", 'head -c 300 "$2" > "$2.x"; cat "$2.x" > "$2"; rm "$2.x"')
    r = box.run("bash", script, out)
    assert r.returncode == 1 and "stays" in r.stderr
    assert out.read_text() == good
    assert [p.name for p in box.tmp.glob("skillfish.conf*")] == ["skillfish.conf"], "nothing left behind"


def test_the_hud_writes_the_regulators_only_when_asked_and_there(box):
    script = box.script(BIN / "skillfish-hud-config", **{"/usr/local/bin/skillfish-hud-val": box.bin / "val"})
    out, chosen = box.tmp / "skillfish.conf", box.tmp / "hud.json"
    box.fake("skillfish-theme")

    def line():
        r = box.run("env", "SKILLFISH_HUD_PREF=%s" % chosen, "bash", script, out)
        assert r.returncode == 0, r.stderr
        return "skillfish-hud-val vrm}" in out.read_text()
    box.fake("val", "echo 5")
    assert not line()                                           # nobody asked for it
    chosen.write_text('{"voci": ["titolo", "vrm"]}')
    assert line()
    box.fake("val", '[ "$1" = vrm ] || echo 5')
    assert not line()                                           # an older kernel, or a PC


def test_every_entry_of_the_hud_is_known_everywhere():
    m = module(ROOT / "system/usr/share/skillfish/hud_dati.py", "sf_hud_data")
    writer = (BIN / "skillfish-hud-config").read_text(encoding="utf-8")
    window = (ROOT / "apps/hud/skillfish-hud-editor").read_text(encoding="utf-8")
    page = (ROOT / "apps/dashboard/web/hud.html").read_text(encoding="utf-8")
    for key in m.CHIAVI:
        assert "\nb_%s(){" % key in writer and '        ("%s", L(' % key in window, key
        assert re.search(r"\b%s: \"" % key, page) and 'k === "%s"' % key in page, key
    # what the previews show is what the module reads
    read = set(re.findall(r"\bd\.(\w+)", page[page.index("function anteprima"):page.index("function daPref")]))
    read |= set(re.findall(r'd(?:\.get\(|\[)"(\w+)"', window[window.index("def righe"):window.index("def paintEvent")]))
    source = (ROOT / "system/usr/share/skillfish/hud_dati.py").read_text(encoding="utf-8")
    for key in read:
        assert '"%s"' % key in source, key


def test_a_second_start_of_the_hud_takes_the_place_of_the_first(box):
    conf = box.tmp / ".config/conky/skillfish.conf"
    conf.parent.mkdir(parents=True)
    conf.write_text("-- a configuration\n")
    box.fake("conky")
    box.fake("pkill", "exit 1")                                 # nothing was running: not an error
    r = box.run("env", "HOME=%s" % box.tmp, "sh",
                box.script(BIN / "skillfish-hud", **{"/usr/local/bin/skillfish-hud-config": box.tmp / "none"}))
    assert r.returncode == 0, r.stderr
    killed, started = box.calls.read_text().splitlines()
    line = "conky -p 8 -c %s" % conf
    assert killed == "pkill -u %d -xf %s" % (os.getuid(), line) and started == line


# --------------------------------------------------------------- Secure Boot --
@pytest.mark.parametrize("state, enrolled, code, asked", [
    ("SecureBoot enabled", True, 1, False),
    ("SecureBoot disabled", True, 0, True),
    ("SecureBoot disabled", False, 0, False),
])
def test_the_key_is_not_removed_while_secure_boot_needs_it(monkeypatch, capsys, tmp_path, state, enrolled, code, asked):
    m = module(BIN / "skillfish-secureboot", "sf_secureboot")
    cert = tmp_path / "key.cer"
    cert.write_text("x")
    calls = []
    monkeypatch.setattr(m, "CERT", str(cert))
    monkeypatch.setattr(m, "LANG", "en")
    monkeypatch.setattr(m, "_TR", lambda s: s)
    monkeypatch.setattr(m.os, "geteuid", lambda: 0)
    monkeypatch.setattr(m, "sh", lambda cmd: (0, state if "--sb-state" in cmd else
                                              "Subject: CN=SkillFishOS Secure Boot" if enrolled else ""))
    monkeypatch.setattr(m.subprocess, "call", lambda cmd: calls.append(cmd) or 0)
    assert m.togli() == code
    assert bool(calls) is asked
    if asked:
        said = capsys.readouterr().out
        assert "Delete MOK" in said and "Enroll MOK" not in said


def test_the_map_of_the_compute_units_is_read_back_as_it_was_saved(box):
    box.fake("id", "echo 0")
    box.fake("umr")
    s = box.script(BIN / "skillfish-cu", **{
        "UMR=/usr/local/bin/umr": "UMR=%s" % (box.bin / "umr"),
        "/etc/skillfish/cu-boot.conf": box.tmp / "cu-boot.conf"})
    assert json.loads(box.run("bash", s, "boot-get").stdout) == {"keep": False, "rows": []}
    saved = box.run("bash", s, "boot-save", 31, 31, 7, 15)
    assert saved.returncode == 0, saved.stderr
    assert json.loads(box.run("bash", s, "boot-get").stdout) == {"keep": True, "rows": [31, 31, 7, 15]}


@pytest.mark.parametrize("suite, asks_testing", [("trixie", False), ("sid", True), ("unstable", True)])
def test_the_desktop_repair_takes_from_testing_only_on_sid(box, suite, asks_testing):
    (box.tmp / "history.log").write_text(
        "Start-Date: 2026-09-21  10:00:00\nCommandline: packagekit role='update-packages'\n"
        "Remove: plasma-workspace:amd64 (4:6.5.4-1), dolphin:amd64 (4:25.12)\nEnd-Date: 2026-09-21\n")
    box.fake("id", "echo 0")
    box.fake("dpkg-query")                                   # nothing of it is installed
    box.fake("apt-cache", '[ "$1" = policy ] && echo "        500 http://deb.debian.org/debian %s/main amd64 Packages"'
             "; exit 0" % suite)
    box.fake("apt-get", "case \"$*\" in *' install '*) echo 'The following packages have unmet dependencies:'; exit 100;; esac")
    temporary = box.tmp / "testing.sources"
    s = box.script(BIN / "skillfish-repair-desktop", **{
        "/var/log/apt/": "%s/" % box.tmp, "/etc/apt/sources.list.d/zz-skillfish-repair-testing.sources": temporary,
        "/etc/apt/preferences.d/zz-skillfish-repair-testing.pref": box.tmp / "testing.pref"})
    r = box.run("bash", s, "--dry-run")
    assert r.returncode == 1 and "Nothing has been changed" in r.stderr
    assert ("Debian testing" in r.stdout) is asks_testing
    assert len([c for c in box.called("apt-get") if "update" in c]) == (3 if asks_testing else 1)
    assert not temporary.exists()


@pytest.mark.parametrize("rows, works, code, written", [
    ("31 31 31 99", True, 0, {"0x1f"}),                     # edited by hand, badly: all of them on
    ("31 31 7 15", True, 0, {"0x1f", "0x7", "0xf"}),
    ("31 31 7 15", False, 1, set()),                        # umr refuses: nothing else is tried
])
def test_a_saved_map_that_makes_no_sense_does_not_leave_cus_off(box, rows, works, code, written):
    box.fake("id", "echo 0")
    log = box.tmp / "written"
    box.fake("umr", 'case "$3" in -w) %s; echo "$5" >> %s;; *) echo 0x0000001f;; esac' % (
        ":" if works else "exit 1", log))
    (box.tmp / "cu-boot.conf").write_text("rows=%s\n" % rows)
    s = box.script(BIN / "skillfish-cu", **{
        "UMR=/usr/local/bin/umr": "UMR=%s" % (box.bin / "umr"), "RUN=/run/skillfish": "RUN=%s" % (box.tmp / "run"),
        "/etc/skillfish/cu-boot.conf": box.tmp / "cu-boot.conf"})
    r = box.run("bash", s, "boot")
    assert r.returncode == code, r.stderr
    got = set(log.read_text().split()) - {"0x0"} if log.exists() else set()
    assert got == written
    assert ("all of them on" in r.stderr) is rows.endswith("99")


@pytest.mark.parametrize("ours, ceiling", [(True, "1900"), (False, "2000")])
def test_the_freeze_log_says_the_ceiling_that_was_in_use(box, ours, ceiling):
    box.fake("systemctl", "exit %d" % (0 if ours else 1))
    box.fake("skillfish-is-bc250", "exit 0")
    (box.tmp / "stock.toml").write_text(CURVE % 1000)
    (box.tmp / "ours.json").write_text('{\n "curva": [[350, 700], [2100, 1050]],\n "freq_max": 1900,\n "freq_min": 350\n}\n')
    (box.tmp / "state").mkdir()
    (box.tmp / "state/detector-armed").write_text("")
    s = box.script(BIN / "skillfish-freeze-check.sh", **{
        "STATO=/var/lib/skillfish": "STATO=%s" % (box.tmp / "state"),
        "/var/log/skillfish-freeze.log": box.tmp / "freeze.log", "/run/skillfish-freeze-detected": box.tmp / "flag",
        "/usr/local/bin/skillfish-is-bc250": box.bin / "skillfish-is-bc250",
        "/etc/cyan-skillfish-governor/config.toml": box.tmp / "stock.toml",
        "/etc/skillfish-vf-governor.json": box.tmp / "ours.json"})
    assert box.run("bash", s, "boot").returncode == 0
    assert "gpu_max=%sMHz" % ceiling in (box.tmp / "freeze.log").read_text()


def test_a_calibration_that_is_interrupted_puts_the_curve_back(calibrate, monkeypatch, capsys):
    good = calibrate.leggi_curva()
    restarts = []
    monkeypatch.setattr(calibrate, "why_no_check", lambda: "")
    monkeypatch.setattr(calibrate, "altro_governor", lambda: "")
    monkeypatch.setattr(calibrate, "sh", lambda cmd, **k: restarts.append(cmd))
    monkeypatch.setattr(calibrate.signal, "signal", lambda *a: None)

    def trial(*_):
        assert calibrate.leggi_curva() != good               # the value on trial is the one in use
        raise KeyboardInterrupt
    monkeypatch.setattr(calibrate, "prova_a_ondate", trial)
    assert calibrate.taratura() == 130
    assert calibrate.leggi_curva() == good and restarts[-1].startswith("systemctl start")
    assert not os.path.exists(calibrate.SEGNAPOSTO)


@pytest.mark.parametrize("env, words", [("LANG=it_IT.UTF-8", "it_IT.UTF-8"), ("LC_ALL=de_DE.UTF-8", "de_DE.UTF-8"),
                                        ("LC_MESSAGES=fr_FR.UTF-8", "fr_FR.UTF-8")])
def test_the_panel_speaks_the_language_of_the_user(box, env, words):
    conf = box.tmp / ".config/conky/skillfish.conf"
    conf.parent.mkdir(parents=True)
    conf.write_text("-- a configuration\n")
    box.fake("pkill", "exit 1")
    box.fake("conky", 'echo "$LANG $LC_MESSAGES ${LC_ALL:-none}"')
    r = box.run("env", "-u", "LC_ALL", "-u", "LC_MESSAGES", "-u", "LANG", env, "HOME=%s" % box.tmp, "sh",
                box.script(BIN / "skillfish-hud", **{"/usr/local/bin/skillfish-hud-config": box.tmp / "none"}))
    assert r.stdout.split() == ["C.UTF-8", words, "none"], "dates as always, words of the user"
    share = ROOT / "system/usr/share/skillfish"
    words_py = box.script(share / "i18n.py", **{"/usr/share/skillfish/i18n": share / "i18n"})
    lang = box.script(ROOT / "system/usr/local/lib/skillfish/lang.sh",
                      **{"/usr/share/skillfish/i18n.py": words_py})
    val = box.script(BIN / "skillfish-hud-val", **{"/usr/local/lib/skillfish/lang.sh": lang})
    say = {k: box.run("env", "-u", "LC_ALL", "LANG=C.UTF-8", "LC_MESSAGES=" + words, "bash", val, k).stdout
           for k in ("lbl_use", "lbl_disk")}
    assert say == {"it": {"lbl_use": "uso\n", "lbl_disk": "DISCO\n"}, "de": {"lbl_use": "Last\n", "lbl_disk": "DISK\n"},
                   "fr": {"lbl_use": "util.\n", "lbl_disk": "DISQUE\n"}}[words[:2]]


# ------------------------------------------------------- the mods of Minecraft --
def test_the_minecraft_mods_take_the_place_of_those_of_before(box):
    home = box.tmp / "home"
    mods = home / ".minecraft/mods"
    mods.mkdir(parents=True)
    (mods / "my-own.jar").write_text("mine")
    box.fake("id", "echo 0")
    box.fake("getent", "echo 'gamer:x:1000:1000::%s:/bin/bash'" % home)
    box.fake("runuser", 'shift 3; exec "$@"')                    # -u name --
    box.fake("java")
    box.fake("curl", r"""
out=; for a in "$@"; do [ "$last" = -o ] && out=$a; last=$a; done
case "$last" in
  *versions/installer) echo '[{"url": "https://fabric/i.jar", "stable": true}]' ;;
  *versions/loader)    echo '[{"version": "0.19", "stable": true}]' ;;
  *project/sodium/*)   echo "[{\"version_type\": \"alpha\", \"files\": [{\"filename\": \"sodium-$BUILD.jar\", \"url\": \"https://m/s-$BUILD\"}]}]" ;;
  *project/lithium/*)  echo '[{"version_type": "release", "files": [{"filename": "../../evil.jar", "url": "https://m/e"}]}]' ;;
  *project/*)          echo '[]' ;;
  *s-3)                echo half > "$out"; exit 22 ;;
  *)                   echo "$last" > "$out" ;;
esac""")
    script = ROOT / "scripts/install-minecraft-mods.sh"
    there = lambda: sorted(p.name for p in mods.iterdir())

    def install(build):
        r = box.run("env", "BUILD=%s" % build, "SUDO_USER=gamer", "bash", script, "26.2")
        assert r.returncode == 0, r.stderr
        return r.stdout

    assert "unexpected file name" in install(1)
    assert there() == [".skillfish-mods", "my-own.jar", "sodium-1.jar"]
    install(2)                                                   # a newer one: the old one goes, mine stays
    assert there() == [".skillfish-mods", "my-own.jar", "sodium-2.jar"]
    assert "download failed" in install(3)                       # cut short: the one of before stays
    assert there() == [".skillfish-mods", "my-own.jar", "sodium-2.jar"]
    jar = box.called("java")[0].split()[2]
    assert not pathlib.Path(jar).parent.exists(), "the temporary folder is removed"
    assert all("runuser -u gamer" in c for c in box.called("runuser"))


@pytest.mark.parametrize("uid, held", [(0, True), (990, True), (1000, False)])
def test_the_crash_socket_is_held_up_for_people_only(box, uid, held):
    """Tried without end for root and the login screen, it was half of the journal."""
    box.fake("id", "echo %d" % uid)
    early = box.tmp / "early"
    r = box.run("sh", ROOT / "system/usr/lib/systemd/user-generators/skillfish-drkonqi-quiet", box.tmp / "n", early, box.tmp / "l")
    assert r.returncode == 0
    link = early / "sockets.target.upholds/drkonqi-coredump-launcher.socket"
    assert (os.path.islink(link) and os.readlink(link) == "/dev/null") is held


def test_the_running_managers_of_the_system_read_the_new_generator():
    """Without it the journal goes on filling after the upgrade, until the next restart."""
    text = (ROOT / "scripts/build-debs-ci.sh").read_text(encoding="utf-8")
    loop = text[text.index("for M in $(systemctl list-units --plain --no-legend 'user@*.service'"):]
    loop = loop[:loop.index("done")]
    assert '"$U" -lt 1000' in loop and 'systemctl reload "$M"' in loop


@pytest.mark.parametrize("state, at_work, refused", [
    ("ready", False, False), ("reading", True, False), ("preparing", True, False),
    ("reading", False, True), ("failed", True, True)])
def test_a_memory_reading_at_work_is_not_one_cut_off(box, state, at_work, refused):
    """Between two samples the guard says "reading": the page asked for a restart."""
    (box.tmp / "name").write_text("BC-250\n")
    (box.tmp / "guard").write_text('{"state": "%s"}' % state)
    (box.tmp / "collector").write_text("")
    path = box.script(BIN / "skillfish-gddr6-helper", **{
        "/sys/class/dmi/id/product_name": box.tmp / "name", "/run/bc250-memory/patch-state.json": box.tmp / "guard",
        "/usr/lib/skillfish/gddr6/collector.py": box.tmp / "collector"})
    helper = {"__name__": "helper"}
    exec(compile(pathlib.Path(path).read_text(encoding="utf-8"), str(path), "exec"), helper)
    helper["attiva"] = lambda: at_work
    assert bool(helper["perche_no"]()) is refused
