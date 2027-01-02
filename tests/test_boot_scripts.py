"""What decides whether the machine starts tomorrow: the snapshots kept, the menu of
GRUB, the table loaded with the kernel, the service that reboots a hung board."""
import os
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIN = ROOT / "system" / "usr" / "local" / "bin"
UNITS = ROOT / "system" / "etc" / "systemd" / "system"
pytestmark = pytest.mark.skipif(os.name == "nt", reason="shell scripts")


class Box:
    def __init__(self, tmp):
        self.tmp, self.bin, self.log = tmp, tmp / "bin", tmp / "calls"
        self.bin.mkdir()
        self.log.write_text("")

    def fake(self, name, body="exit 0"):
        f = self.bin / name
        f.write_text('#!/bin/bash\necho "%s $*" >> "%s"\n%s\n' % (name, self.log, body))
        f.chmod(0o755)

    def run(self, name, *args, paths=(), env=()):
        text = (BIN / name).read_text(encoding="utf-8")
        for old, new in dict(paths).items():
            assert old in text, old
            text = text.replace(old, str(new))
        f = self.tmp / name
        f.write_text(text, encoding="utf-8")
        f.chmod(0o755)
        shell = "bash" if text.startswith("#!/bin/bash") else "sh"
        return subprocess.run([shell, str(f), *args], capture_output=True, text=True, timeout=60,
                              env=dict(os.environ, PATH="%s:%s" % (self.bin, os.environ["PATH"]), **dict(env)))


@pytest.fixture()
def box(tmp_path):
    return Box(tmp_path)


# ------------------------------------------------- the snapshots of an update --
def package(name, version):
    return "Package: %s\nStatus: install ok installed\nVersion: %s\n\n" % (name, version)


@pytest.mark.parametrize("changed,marked", [("kate", False), ("linux-image-7.4.1-skillfishos", True), ("systemd", True)])
def test_the_way_back_from_a_new_kernel_is_kept(box, changed, marked):
    root = box.tmp / "root"
    names = ("kate", "systemd", "linux-image-7.4.1-skillfishos")
    for where, new in (("var/lib/dpkg", True), (".snapshots/12/snapshot/var/lib/dpkg", False)):
        (root / where).mkdir(parents=True)
        (root / where / "status").write_text("".join(package(n, "2" if new and n == changed else "1") for n in names))
    (root / "var/tmp").mkdir()
    (root / "var/tmp/snapper-apt").write_text("12\n")
    (root / ".snapshots/13").mkdir()
    (root / ".snapshots/13/info.xml").write_text("<type>post</type>\n<pre_num>12</pre_num>\n")
    box.fake("snapper")
    assert box.run("skillfish-snapshot-important", env={"SKILLFISH_ROOT": str(root)}).returncode == 0
    want = ["snapper -c root modify --userdata important=yes 12 13"] if marked else []
    assert box.log.read_text().splitlines() == want


def test_there_is_room_for_whole_updates():
    text = (BIN / "skillfish-firstboot-snapshots.sh").read_text(encoding="utf-8")
    m = re.search(r"NUMBER_LIMIT=(\d+) NUMBER_LIMIT_IMPORTANT=(\d+)", text)
    assert [int(x) for x in m.groups()] == [2 * 3, 2 * 2], "snapper counts pre and post one by one"


# ------------------------------------------------------- the table in the menu --
@pytest.fixture()
def acpi(box):
    boot = box.tmp / "boot"
    boot.mkdir()
    (box.tmp / "grub").write_text('GRUB_EARLY_INITRD_LINUX_CUSTOM="SkillFishOS-acpi.cpio"\n')
    (boot / "SkillFishOS-acpi.cpio").write_text("table")
    (box.tmp / "SSDT-PST.aml").write_text("aml")
    box.fake("id", "echo 0")
    box.fake("update-grub", '[ -e "%s" ] && echo named >> "%s"; exit 0' % (boot / "SkillFishOS-acpi.cpio", box.log))
    box.cpio = boot / "SkillFishOS-acpi.cpio"
    box.acpi = lambda *a: box.run("skillfish-acpi-pstates", *a, paths={
        "/boot/SkillFishOS": boot / "SkillFishOS", "/etc/default/grub": box.tmp / "grub",
        "/usr/share/skillfish/acpi": box.tmp, "sync ": "true ", "/etc/skillfish/": box.tmp / "etc-skillfish",
        "/proc/cpuinfo": box.tmp / "cpuinfo", "/usr/local/bin/skillfish-is-bc250": box.tmp / "none"})
    (box.tmp / "cpuinfo").write_text("model name : AMD BC-250\n")
    return box


def test_the_table_goes_only_when_no_entry_names_it(acpi):
    assert acpi.acpi("disable").returncode == 0 and list(acpi.cpio.parent.iterdir()) == []
    assert "named" not in acpi.log.read_text(), "the fragment in grub.d adds it as long as it is there"


def test_a_menu_that_cannot_be_written_keeps_its_table(acpi):
    acpi.fake("update-grub", "exit 1")
    r = acpi.acpi("disable")
    assert r.returncode == 1 and r.stderr
    assert [f.name for f in acpi.cpio.parent.iterdir()] == ["SkillFishOS-acpi.cpio"]


def test_a_table_turned_off_by_hand_stays_off(acpi):
    acpi.fake("cpio", "printf new")
    assert acpi.acpi("disable").returncode == 0
    assert acpi.acpi("auto").returncode == 0 and not acpi.cpio.exists(), "every update runs auto"
    assert acpi.acpi("enable").returncode == 0 and acpi.cpio.exists()
    # the package going away is not a choice: installed again, the table comes back
    assert acpi.acpi("disable", "--package").returncode == 0 and not acpi.cpio.exists()
    assert acpi.acpi("auto").returncode == 0 and acpi.cpio.exists()


def test_a_full_disk_does_not_cut_the_table_short(acpi):
    acpi.fake("cpio", "printf half; exit 1")
    assert acpi.acpi("enable", "--force").returncode == 1
    assert acpi.cpio.read_text() == "table" and len(list(acpi.cpio.parent.iterdir())) == 1


# ------------------------------------------------------------ /etc/default/grub --
@pytest.mark.parametrize("line,want", [
    ('GRUB_CMDLINE_LINUX="quiet tsc=directsync" # note', 'GRUB_CMDLINE_LINUX="quiet" # note'),
    ("GRUB_CMDLINE_LINUX=tsc=directsync # note", "GRUB_CMDLINE_LINUX= # note"),
    ("GRUB_CMDLINE_LINUX='tsc=directsync quiet'", "GRUB_CMDLINE_LINUX='quiet'"),
])
def test_what_follows_the_quote_stays_where_it_is(box, line, want):
    grub = box.tmp / "etc-grub"
    grub.write_text(line + '\nGRUB_CMDLINE_LINUX_DEFAULT="tsc=directsync"\n')
    r = box.run("skillfish-clean-cmdline", paths={"/etc/default/grub": grub,
                "/sys/devices/virtual/dmi/id/product_name": box.tmp / "none"})
    assert r.returncode == 0 and grub.read_text().splitlines()[0] == want, r.stderr


def test_a_board_from_an_old_image_gets_the_memory_of_a_new_one(box):
    grub, mark, mid = box.tmp / "etc-grub", box.tmp / "state/mark", box.tmp / "machine-id"
    old = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet ttm.pages_limit=1572864 ttm.page_pool_size=1572864 tsc=directsync"\n'
    new = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet tsc=directsync"\n'
    dmi = box.tmp / "dmi"
    dmi.write_text("AMD BC-250\n")
    grub.write_text(old)
    mid.write_text("x")
    clean = lambda *a: box.run("skillfish-clean-cmdline", *a, paths={                       # noqa: E731
        "/etc/default/grub": grub, "/sys/devices/virtual/dmi/id/product_name": dmi,
        "/var/lib/skillfish/ttm-6gib-retired": mark, "/etc/machine-id": mid, "sync ": "true "})
    assert clean("--prova").returncode == 0 and grub.read_text() == old and not mark.exists()
    assert clean().returncode == 0 and grub.read_text() == new and mark.exists()
    grub.write_text(old)                    # chosen afterwards: it is theirs
    clean()
    assert grub.read_text() == old
    # the amount was set by hand after the installation, before this version
    mark.unlink()
    backup = box.tmp / "etc-grub.skf-gtt.bak"
    backup.write_text("x")
    os.utime(mid, (1, 1))
    clean()
    assert grub.read_text() == old


@pytest.mark.parametrize("crypttab,splash", [("", True), ("# only a comment\n", True), ("luks-1 UUID=1 none luks\n", False)])
def test_the_splash_never_covers_the_passphrase(box, crypttab, splash):
    tab = box.tmp / "crypttab"
    tab.write_text(crypttab)
    text = (ROOT / "system/etc/default/grub.d/80-skillfish-boot.cfg").read_text(encoding="utf-8")
    f = box.tmp / "80.cfg"
    f.write_text(text.replace("/etc/crypttab", str(tab)))
    out = subprocess.run(["sh", "-ec", '. "%s"; echo "$GRUB_CMDLINE_LINUX_DEFAULT"' % f], capture_output=True, text=True)
    assert out.returncode == 0 and ("splash" in out.stdout.split()) is splash and "quiet" in out.stdout.split()


# ----------------------------------------------------------------- the heartbeat --
def test_only_a_missed_beat_reboots_the_board():
    text = (UNITS / "skillfish-heartbeat.service").read_text(encoding="utf-8")
    keys = [l for l in text.splitlines() if l and l[0] not in "#["]
    assert "FailureAction=reboot-immediate" in keys and any(k.startswith("WatchdogSec=") for k in keys)
    assert "Type=simple" in keys and "NotifyAccess=main" in keys
    fine = " ".join(k.split("=", 1)[1] for k in keys if k.startswith("SuccessExitStatus=")).split()
    # a python that is gone, one that breaks, one killed for its memory, no state folder
    assert {"EXEC", "1", "SIGKILL", "STATE_DIRECTORY"} <= set(fine)


@pytest.mark.skipif(not shutil.which("systemd-analyze"), reason="needs systemd")
@pytest.mark.parametrize("unit", ["skillfish-heartbeat.service", "skillfish-snapshot-menu.service"])
def test_systemd_understands_the_unit(unit, tmp_path):
    f = tmp_path / unit
    f.write_text(re.sub(r"^ExecStart=.*", "ExecStart=/bin/true", (UNITS / unit).read_text(encoding="utf-8"), flags=re.M))
    r = subprocess.run(["systemd-analyze", "verify", "--man=no", str(f)], capture_output=True, text=True)
    assert not [l for l in r.stderr.splitlines() if unit in l], r.stderr
