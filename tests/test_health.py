# -*- coding: utf-8 -*-
"""What is out of place: said when it is, and silent the rest of the time."""
import importlib.util
import json
import os
import pathlib
import re

import pytest

SHARE = pathlib.Path(__file__).resolve().parents[1] / "system" / "usr" / "share" / "skillfish"
NEW, OLD = "7.4.10-skillfishos", "7.4.9-skillfishos"


@pytest.fixture
def machine(monkeypatch, tmp_path):
    """A machine where everything is in order, and the means to spoil it."""
    spec = importlib.util.spec_from_file_location("health_under_test", SHARE / "health.py")
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    h.said = {
        "dpkg-query": "installed linux-image-%s\ninstalled linux-image-%s\nconfig-files linux-image-7.5.0-skillfishos\n"
                      "installed linux-image-7.9.1-amd64" % (OLD, NEW),
        "df": "Filesystem Use% Mounted on\n/dev/nvme0n1p2 40% /\n/dev/nvme0n1p1 4% /boot/efi",
        "systemctl is-enabled": "enabled", "systemctl is-active": "active",
        "apt-mark": "linux-image-%s" % OLD,
    }
    h.files = {"/proc/mounts": "/dev/nvme0n1p2 / btrfs rw,noatime,ro_x 0 0\n/dev/sr0 /media/cd iso9660 ro 0 0"}
    h.running = NEW

    def run(*argv, **_k):
        line = " ".join(argv)
        return next((text for start, text in h.said.items() if line.startswith(start)), "")
    monkeypatch.setattr(h, "run", run)
    monkeypatch.setattr(h, "read", lambda p: h.files.get(p, ""))
    monkeypatch.setattr(h, "is_bc250", lambda: True)
    monkeypatch.setattr(h, "FREEZE_FLAG", str(tmp_path / "flag"))
    monkeypatch.setattr(h, "DPKG_LOCKS", (str(tmp_path / "lock"),))
    monkeypatch.setattr(h.os, "uname", lambda: type("U", (), {"release": h.running}))
    return h


def ids(h, user=None):
    return [f["id"] for f in h.findings() if user is None or f["user"] == user]


def test_a_machine_in_order_says_nothing(machine):
    assert ids(machine) == []


def test_a_machine_without_our_commands_says_nothing(machine, monkeypatch):
    machine.said, machine.files = {}, {}
    monkeypatch.setattr(machine, "is_bc250", lambda: False)
    assert ids(machine) == []


def test_a_newer_kernel_that_is_not_running(machine):
    machine.running = OLD
    [f] = machine.findings()
    assert f["id"] == "newer-kernel" and f["values"] == [NEW, OLD] and f["user"] and f["page"] == "kernel"


def test_a_kernel_removed_or_of_debian_is_not_newer(machine):
    machine.said["dpkg-query"] = "config-files linux-image-%s\ninstalled linux-image-7.9.1-amd64\ninstalled linux-image-%s" % (NEW, OLD)
    machine.running = OLD
    assert ids(machine) == []


@pytest.mark.parametrize("default, file", [
    ('GRUB_DEFAULT="gnulinux-advanced-1>gnulinux-%s-advanced-1"' % OLD, "/etc/default/grub"),
    ("GRUB_DEFAULT=saved", "/boot/grub/grubenv")])
@pytest.mark.parametrize("picked, installed, shown", [(200, 100, False), (100, 200, True)])
def test_an_older_kernel_picked_on_purpose_is_left_alone(machine, monkeypatch, default, file, picked, installed, shown):
    machine.running = OLD
    machine.files.update({"/etc/default/grub": default,
                          "/boot/grub/grubenv": "saved_entry=gnulinux-advanced-1>gnulinux-%s-advanced-1" % OLD})
    times = {file: picked, "/var/lib/dpkg/info/linux-image-%s.list" % NEW: installed}
    real = os.stat
    monkeypatch.setattr(machine.os, "stat", lambda p, *a, **k: type("St", (), {"st_mtime": times[p]}) if p in times else real(p, *a, **k))
    # the report says it in any case
    assert ids(machine) == ["newer-kernel"]
    assert ids(machine, user=True) == (["newer-kernel"] if shown else [])


def test_a_full_disk_is_named_once(machine):
    machine.said["df"] = ("Filesystem Use% Mounted on\n/dev/nvme0n1p2 97% /\n/dev/nvme0n1p2 97% /home\n"
                          "/dev/sda1 95% /games/My games\n/dev/sdb1 - /mnt/odd\n/dev/sdc1 94% /mnt/c\n"
                          "Azahar.AppImage 100% /tmp/.mount_AzaharX\n/dev/sr0 100% /run/media/me/A disc")
    machine.files["/proc/mounts"] += ("\nAzahar.AppImage /tmp/.mount_AzaharX fuse.Azahar.AppImage ro,nosuid 0 0\n"
                                      "/dev/sr0 /run/media/me/A\\040disc udf ro,nosuid 0 0")
    assert [f["values"] for f in machine.findings()] == [["/", "97%"], ["/games/My games", "95%"]]


def test_a_read_only_system_disk(machine):
    machine.files["/proc/mounts"] = "/dev/nvme0n1p2 / btrfs ro,noatime 0 0"
    assert ids(machine, user=True) == ["read-only"]


def test_an_update_left_halfway_but_not_one_under_way(machine, tmp_path):
    machine.said["dpkg --audit"] = "The following packages are only half configured"
    assert ids(machine, user=True) == ["halfway"]
    lock = tmp_path / "lock"
    lock.write_text("")
    machine.files["/proc/locks"] = "1: POSIX  ADVISORY  WRITE 812 103:02:%d 0 EOF" % os.stat(lock).st_ino
    assert ids(machine) == []


def test_who_uses_the_machine_hears_of_our_services_only(machine):
    machine.said["systemctl --failed"] = ("skillfish-fand.service loaded failed failed Fan\n"
                                          "bluetooth.service loaded failed failed Bluetooth")
    assert ids(machine, user=True) == ["service"] and ids(machine, user=False) == ["other-service"]


def test_a_governor_switched_off_is_a_choice_and_one_that_stopped_is_not(machine):
    machine.said["systemctl is-active"] = "failed"
    machine.said["systemctl --failed"] = "skillfish-vf-governor.service loaded failed failed Governor"
    assert ids(machine, user=True) == ["governor-down"]
    machine.said["systemctl is-active"], machine.said["systemctl --failed"] = "activating", ""
    assert ids(machine) == []
    machine.said["systemctl is-enabled"] = "disabled"
    assert ids(machine, user=True) == [] and ids(machine) == ["governor-off"]


def test_every_finding_for_the_user_is_translated():
    source = (SHARE / "health.py").read_text(encoding="utf-8")
    calls = re.findall(r'finding\("([\w-]+)",\s*((?:"[^"]*"\s*)+),\s*((?:"[^"]*"\s*)+)(.*?)\)\)', source, re.S)
    assert len(calls) == source.count("out.append(finding(")
    joined = {name: ("".join(re.findall(r'"([^"]*)"', it)), "".join(re.findall(r'"([^"]*)"', en))) for name, it, en, _r in calls}
    private = {name for name, _it, _en, rest in calls if "user=False" in rest}
    for path in sorted((SHARE / "i18n").glob("*.json")):
        table = json.loads(path.read_text(encoding="utf-8"))
        for name, (it, en) in joined.items():
            assert it.count("%s") == en.count("%s"), name
            if name in private:
                continue
            assert en in table, (path.name, name)
            assert table[en].count("%s") == en.count("%s"), (path.name, name)
            if path.name == "it.json":
                assert table[en] == it


def test_the_memory_that_ran_out(machine):
    machine.files["/proc/vmstat"] = "pgfault 12\noom_kill 0\noom_kill_x 9"
    assert ids(machine) == []
    # closed long ago, or the journal cannot be read: only in the report
    machine.files["/proc/vmstat"] = "pgfault 12\noom_kill 8"
    [f] = machine.findings()
    assert f["id"] == "memory-count" and f["values"] == ["8"] and not f["user"]
    for up, shown in (("3600.5 1", True), ("90000.1 1", False)):
        machine.files["/proc/uptime"] = up
        assert (ids(machine, user=True) == ["memory-count"]) is shown
    machine.said["journalctl"] = "\n".join(
        "Out of memory: Killed process %d (%s) total-vm:336404kB, anon-rss:324kB, UID:1001" % (n, name)
        for n, name in enumerate(("heroic", "Web Content (x)", "heroic", "a", "b", "c", "d", "e")))
    [f] = machine.findings()
    assert f["user"] and f["values"] == ["heroic, Web Content (x), a, b, c, d, …"]
