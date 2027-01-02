# -*- coding: utf-8 -*-
"""skillfish-report: what it says, and above all what it must never say."""
import importlib.machinery
import importlib.util
import json
import os
import re
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "system", "usr", "local", "bin", "skillfish-report")
NAMES = [("bc250-salotto", "host"), ("giovanna", "user"), ("Rossi", "user")]


@pytest.fixture
def rep(monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(REPO, "system", "usr", "share", "skillfish"))
    monkeypatch.delitem(sys.modules, "health", raising=False)
    loader = importlib.machinery.SourceFileLoader("sf_report", SCRIPT)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("sf_report", loader))
    loader.exec_module(m)
    return m


@pytest.mark.parametrize("line, clean", [
    ("wlan0: authenticated with 3c:a6:2f:01:9e:b4 (local=a8:a1:59:b2:8b:e8)", "wlan0: authenticated with <mac> (local=<mac>)"),
    ("root=UUID=8dba7950-6468-4004-8e98-06002d961c7e ro", "root=UUID=<uuid> ro"),
    ("nfs: server 192.168.1.20 not responding", "nfs: server <ip> not responding"),
    ("from 2a02:26f7:c9c4:4000::1a and fe80::1", "from <ip> and <ip>"),
    ("from 2a02:26f7:c9c4:4000:12:34:56:78 now", "from <ip> now"),
    ("FAT-fs (sda1): /media/giovanna/Foto di Anna", "FAT-fs (sda1): /media/<user>/<label>"),
    ("The disk /run/media/giovanna/Anna Foto is full at 99%: games", "The disk /run/media/<user>/<label> is full at 99%: games"),
    ("hid-generic 0005:057E:2009.0003: input,hidraw2: BLUETOOTH HID v80.01 Gamepad [Pad of Anna] on 3c:a6:2f:01:9e:b4",
     "hid-generic 0005:057E:2009.0003: input,hidraw2: BLUETOOTH HID v80.01 Gamepad [<name>] on <mac>"),
    ("bc250-salotto.local is the name", "<host>.local is the name"),
    ("usb 1-2: SerialNumber: 0123456789ABCDEF", "usb 1-2: SerialNumber: <serial>"),
    ("usb 1-2: Product: Giovanna's iPhone", "usb 1-2: Product: <name>"),
    ("input: Pad of Giovanna as /devices/virtual/misc/uhid/0005", "input: <name> as /devices/virtual/misc/uhid/0005"),
    ("BTRFS: device label FotoCasa devid 1", "BTRFS: device label <label> devid 1"),
    ("mail giovanna.rossi@example.com", "mail <mail>"),
    ('connect to SSID "Casa Rossi" failed', "connect to SSID <network> failed"),
    ("File /var/log/journal/5421702bbd014dbd8987f2ec19414076/system.journal corrupted", "File /var/log/journal/<id>/system.journal corrupted"),
    ("r8152 2-1:1.0 enx3ca62f019eb4: renamed from eth0", "r8152 2-1:1.0 enx<mac>: renamed from eth0"),
    ("root=UUID=1A2B-3C4D ro", "root=UUID=<uuid> ro"),
    ("nvme-eui.0025385b21404a5f-part2 and wwn-0x5002538e4093a2c1", "nvme-eui.<serial>-part2 and wwn-<serial>"),
    # what looks like personal data and is not: the report needs it
    ("Mesa 26.3.3 (git-fdf425f624) at 0xffffffff81234567", None),
    ("amdgpu 0000:01:00.0: amdgpu: ring gfx_0.0.0 timeout", None),
    ("[12:34:56] nvme nvme0: I/O 12 QID 3 timeout at 0x1f:0x2e", None),
    ("listening on 127.0.0.1 and 0.0.0.0", None),
    ("kernel 7.4.1-skillfishos, curve 350:700 600:700", None),
])
def test_personal_data_goes_and_the_rest_stays(rep, line, clean):
    assert rep.without_private(line, NAMES) == (line if clean is None else clean)


def test_a_version_is_not_an_address(rep):
    assert rep.without_private("steam 1.0.0.87", [], versions=True) == "steam 1.0.0.87"


def test_the_names_are_the_ones_of_this_machine(rep, monkeypatch):
    class P:
        def __init__(self, name, uid, gecos):
            self.pw_name, self.pw_uid, self.pw_gecos = name, uid, gecos
    monkeypatch.setattr(rep.pwd, "getpwall", lambda: [P("root", 0, "root"), P("anna", 1000, "Anna Maria Bianchi,,,"),
                                                      P("skillfish", 1001, "SkillFish"), P("nobody", 65534, "nobody")])
    monkeypatch.setattr(rep.os, "uname", lambda: type("U", (), {"nodename": "casa-anna.lan", "release": "7.4.1"}))
    names = rep.private_names()
    assert {n for n, _w in names} == {"casa-anna", "anna", "Anna", "Maria", "Bianchi"}
    assert rep.without_private("casa-anna anna mariachi steam", names) == "<host> <user> mariachi steam"


def test_the_same_message_is_one_line(rep):
    lines = ["ring gfx timeout, signaled seq=%d" % n for n in range(30)] + ["other"] * 1 + ["[\\_PR.C00A]", "[\\_PR.C00F]"]
    assert rep.grouped(lines) == ["  30x ring gfx timeout, signaled seq=0", "      other", "   2x [\\_PR.C00A]"]
    assert len(rep.grouped(["line " + "x" * n for n in range(1, 60)], 40)) == 41


def fake(rep, monkeypatch, tmp_path, **said):
    """A machine where the commands answer what is written here, and nothing else."""
    def run(*argv, **_k):
        line = " ".join(x for x in argv if "${" not in x)
        for key, text in said.items():
            if line.startswith(key.replace("_", " ")):
                return text
        return ""
    monkeypatch.setattr(rep, "run", run)
    monkeypatch.setattr(rep.health, "run", run)
    for where, name in ((rep, "FREEZE_LOG"), (rep.health, "FREEZE_FLAG"), (rep, "PSTORE"), (rep, "GOVERNOR")):
        monkeypatch.setattr(where, name, str(tmp_path / name))
    monkeypatch.setattr(rep, "private_names", lambda: NAMES)
    monkeypatch.setattr(rep, "sensors", lambda: "")
    monkeypatch.setattr(rep.os, "uname", lambda: type("U", (), {"nodename": "bc250-salotto", "release": "7.4.0-skillfishos"}))


def dpkg(*packages):
    return "\n".join("installed %s" % p for p in packages)


def test_what_stands_out_comes_first(rep, monkeypatch, tmp_path):
    fake(rep, monkeypatch, tmp_path, **{
        "dpkg-query": dpkg("skillfish-base", "linux-image-7.4.0-skillfishos", "linux-image-7.4.10-skillfishos",
                           "linux-image-7.4.9-skillfishos"),
        "systemctl --failed": "skillfish-fand.service loaded failed failed Fan",
        "df --output=source": "Filesystem Use% Mounted on\n/dev/nvme0n1p2 99% /\n/dev/nvme0n1p1 4% /boot/efi",
        "apt-mark showhold": "linux-image-7.4.0-skillfishos\nsteam-installer",
        "systemctl is-enabled skillfish-vf-governor": "disabled",
    })
    for where in (rep, rep.health):
        monkeypatch.setattr(where, "is_bc250", lambda: True)
    (tmp_path / "FREEZE_FLAG").write_text("1\n")
    (tmp_path / "GOVERNOR").write_text(json.dumps({"curva": [[350, 700], [2100, 1050]], "freq_max": 2100}))
    text = rep.report()
    top = text.split("### System")[0]
    for said in ("Kernel 7.4.10-skillfishos is installed, but the machine still runs 7.4.0-skillfishos", "went down by itself",
                 "skillfish-fand.service", "/ is full at 99%", "kept back from updates: steam-installer.", "governor is off"):
        assert said in top, said
    assert "350:700 2100:1050" in text and "freq_max=2100" in text


def test_the_subvolumes_of_a_disk_are_one_line(rep, monkeypatch):
    monkeypatch.setattr(rep, "run", lambda *a, **k: (
        "Filesystem Type Size Used Avail Use% Mounted on\n/dev/nvme0n1p2 btrfs 932G 460G 471G 50% /\n"
        "/dev/nvme0n1p2 btrfs 932G 460G 471G 50% /home\n/dev/sda1 ext4 1T 1G 1T 1% /media/My games"))
    assert rep.disks().splitlines()[1:] == ["btrfs    932G  460G  471G  50%  /  /home", "ext4       1T    1G    1T   1%  /media/My games"]
    # a label with a blank is told from the next place by the two that part them
    monkeypatch.setattr(rep, "run", lambda *a, **k: "h\n/dev/sda1 ext4 1T 1G 1T 1% /run/media/me/Anna Foto\n/dev/sda1 ext4 1T 1G 1T 1% /mnt/x")
    assert rep.without_private(rep.disks(), []).splitlines()[1].endswith("/run/media/me/<label>  /mnt/x")
    monkeypatch.setattr(rep, "run", lambda *a, **k: "")
    assert rep.disks() == ""


def test_a_healthy_machine_and_a_poor_one(rep, monkeypatch, tmp_path):
    fake(rep, monkeypatch, tmp_path, **{"dpkg-query": dpkg("linux-image-7.4.0-skillfishos", "linux-image-7.3.8-skillfishos")})
    for where in (rep, rep.health):
        monkeypatch.setattr(where, "is_bc250", lambda: False)
    text = rep.report()
    assert "Nothing out of place was found." in text and "### Settings of the board" not in text
    assert text.count("~~~") % 2 == 0


def test_the_fences_are_closed_even_when_it_is_cut(rep, monkeypatch, tmp_path):
    fake(rep, monkeypatch, tmp_path, **{"lspci": "x", "journalctl": "\n".join("%s ~~~ bad" % ("w" * n) for n in range(1, 900))})
    monkeypatch.setattr(rep, "LONGEST", 3000)
    text = rep.report()
    assert len(text) < 3200 and "(cut here" in text
    assert len(re.findall(r"(?m)^~~~", text)) % 2 == 0


def test_the_known_noise_is_left_out(rep, monkeypatch):
    noise = ["virt/tdx: TDX not supported by the host platform", "ACPI Error: AE_NOT_FOUND, During name lookup",
             "nct6687: loading out-of-tree module taints kernel."]
    monkeypatch.setattr(rep, "run", lambda *a, **k: "\n".join(noise))
    assert rep.kernel_says(0) == ["nothing but the usual ones"]
    monkeypatch.setattr(rep, "run", lambda *a, **k: "\n".join(noise + ["amdgpu: ring gfx_0.0.0 timeout"]))
    assert rep.kernel_says(0) == ["      amdgpu: ring gfx_0.0.0 timeout"]


def test_the_crashed_programs_come_without_their_path(rep, monkeypatch):
    monkeypatch.setattr(rep, "run", lambda *a, **k: (
        "08e9e52bef Fri 2027-01-01 14:39:26 CET 1353 1001 1001 SIGABRT present /home/giovanna/game.x86_64 227.4K\n"
        "Fri 2027-01-02 18:18:36 CET   77976 1001 1001 SIGSEGV none     /usr/bin/plasmashell -"))
    assert rep.crashed_programs() == "      2027-01-02 SIGSEGV plasmashell\n      2027-01-01 SIGABRT game.x86_64"


def test_a_memory_dump_is_two_lines(rep):
    dump = ["python3 invoked oom-killer: order=0", "Call Trace:", " <TASK>", "Mem-Info:"]
    end = "Out of memory: Killed process 7 (heroic) total-vm:1kB"
    other = "amdgpu: ring gfx_0.0.0 timeout"
    assert rep.without_memory_dumps([other, *dump, end, other]) == [other, dump[0], end, other]
    # without its end nothing is thrown away
    assert rep.without_memory_dumps([*dump, *dump, end]) == [*dump, dump[0], end]
    assert rep.without_memory_dumps([other, *dump]) == [other, *dump]
