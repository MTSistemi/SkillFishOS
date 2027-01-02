# -*- coding: utf-8 -*-
"""The system set aside by a restore: skillfish-rollback and its reader, with plain
folders in the place of the btrfs subvolumes and stand-ins for the disk commands."""
import os
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "system", "usr", "local", "bin", "skillfish-rollback")
READER = os.path.join(HERE, "..", "apps", "snapshots", "skillfish-snapshots-read")

STUBS = {
    "id": "echo 0",
    # --fstab says what boots next, the plain question says what is mounted now
    "findmnt": 'case "$*" in *--fstab*) echo "subvol=${FSTAB_IS:-@}" ;; *FSTYPE*) echo btrfs ;; '
               '*) echo "/dev/fake[/$RUNNING]" ;; esac',
    "mount": 'for last; do :; done; rmdir "$last"; ln -s "$DISK" "$last"',
    "umount": 'rm "$1"',
    "df": "echo avail size; echo 10 20",
    "btrfs": 'case "$*" in "subvolume delete"*) case " $STUCK " in *" $(basename "$3") "*) exit 1 ;; esac; '
             'echo "$(basename "$3")" >> "$DISK/deleted" ;; esac',
}


@pytest.fixture
def disk(tmp_path, monkeypatch):
    fake = tmp_path / "bin"
    fake.mkdir()
    for name, body in STUBS.items():
        p = fake / name
        p.write_text("#!/bin/bash\n" + body + "\n")
        p.chmod(0o755)
    root = tmp_path / "disk"
    root.mkdir()
    (root / "@").mkdir()
    monkeypatch.setenv("PATH", str(fake) + ":" + os.environ["PATH"])
    monkeypatch.setenv("DISK", str(root))
    monkeypatch.setenv("RUNNING", "@")
    monkeypatch.setenv("STUCK", "")
    return root


def run(*cmd):
    return subprocess.run(["bash", *cmd], capture_output=True, text=True, timeout=30)


def deleted(disk):
    f = disk / "deleted"
    return f.read_text().split() if f.exists() else []


def test_the_running_system_is_never_deleted(disk, monkeypatch):
    # just restored, not restarted yet: the system set aside is the one in use
    (disk / "@-rotto-20261229-200000").mkdir()
    (disk / "@-rotto-20261201-100000").mkdir()
    monkeypatch.setenv("RUNNING", "@-rotto-20261229-200000")
    r = run(TOOL, "--pulisci")
    assert r.returncode == 1 and "ERR:sistema-in-uso" in r.stderr
    assert deleted(disk) == ["@-rotto-20261201-100000"]


def test_after_the_restart_it_can_go(disk):
    (disk / "@-rotto-20261229-200000").mkdir()
    (disk / "@-annullato-20261229-210000").mkdir()
    r = run(TOOL, "--pulisci")
    assert r.returncode == 0, r.stderr
    assert sorted(deleted(disk)) == ["@-annullato-20261229-210000", "@-rotto-20261229-200000"]


def test_a_delete_that_fails_is_told(disk, monkeypatch):
    (disk / "@-rotto-20261229-200000").mkdir()
    monkeypatch.setenv("STUCK", "@-rotto-20261229-200000")
    r = run(TOOL, "--pulisci")
    assert r.returncode == 1 and "ERR:da-parte" in r.stderr


def test_going_back_needs_a_restore(disk):
    # what an earlier "go back" left is not a system to go back to
    (disk / "@-annullato-20261229-210000").mkdir()
    r = run(TOOL, "--annulla")
    assert r.returncode == 1 and "ERR:niente-da-parte" in r.stderr
    assert (disk / "@").is_dir()


@pytest.fixture
def esp(tmp_path, monkeypatch):
    """What grub-install writes while the system set aside is the one running."""
    f = tmp_path / "efi/EFI/debian/grub.cfg"
    f.parent.mkdir(parents=True)
    f.write_text("search.fs_uuid 1234 root\nset prefix=($root)'/%s/boot/grub'\nconfigfile $prefix/grub.cfg\n" % NAME)
    monkeypatch.setenv("SKF_ESP", str(tmp_path / "efi"))
    return f


def test_grub_updated_before_the_restart_still_starts_the_system_restored(disk, esp, monkeypatch):
    monkeypatch.setenv("RUNNING", NAME)
    assert run(TOOL, "--after-apt").returncode == 0
    assert "'/@/boot/grub'" in esp.read_text()


def test_an_ordinary_update_leaves_the_efi_partition_alone(disk, esp):
    before = esp.read_text()
    assert run(TOOL, "--after-apt").returncode == 0
    assert esp.read_text() == before


def test_what_is_discarded_is_not_what_starts(disk, esp):
    (disk / NAME).mkdir()
    assert run(TOOL, "--pulisci").returncode == 0
    assert NAME not in esp.read_text() and deleted(disk) == [NAME]


def test_an_encrypted_disk_still_closed_is_said(disk, tmp_path):
    fake = tmp_path / "bin"
    (fake / "blkid").write_text('#!/bin/bash\ncase "$*" in *LUKS*) echo /dev/sda3; echo /dev/sdb3 ;; esac\n')
    (fake / "lsblk").write_text('#!/bin/bash\necho part\n[ "${!#}" = /dev/sdb3 ] && echo crypt\nexit 0\n')
    for name in ("blkid", "lsblk"):
        (fake / name).chmod(0o755)
    said = run(TOOL, "--dischi").stdout
    assert "/dev/sda3" in said and "/dev/sdb3" not in said and "cryptsetup" in said


def test_a_root_without_snapshots_is_said(disk, tmp_path):
    (tmp_path / "bin/findmnt").write_text("#!/bin/bash\ncase \"$*\" in *FSTYPE*) echo ext4 ;; *) echo /dev/fake ;; esac\n")
    assert "SENZA\text4" in run(READER).stdout.splitlines()


def test_going_back_swaps_the_two(disk):
    (disk / "@" / "new").write_text("")
    (disk / "@-rotto-20261229-200000").mkdir()
    (disk / "@-rotto-20261229-200000" / "old").write_text("")
    r = run(TOOL, "--annulla")
    assert r.returncode == 0, r.stderr
    assert (disk / "@" / "old").exists()
    assert len(list(disk.glob("@-annullato-*/new"))) == 1


def test_going_back_that_fails_leaves_a_system_to_boot(disk, tmp_path):
    (disk / "@" / "new").write_text("")
    (disk / "@" / ".snapshots").mkdir()
    (disk / "@-rotto-20261229-200000").mkdir()
    # the second of the two renames fails
    mv = tmp_path / "bin" / "mv"
    mv.write_text('#!/bin/bash\ncase "$(basename "$1")" in *-rotto-*) exit 1 ;; esac\nexec /bin/mv "$@"\n')
    mv.chmod(0o755)
    r = run(TOOL, "--annulla")
    assert r.returncode == 1
    assert (disk / "@" / "new").exists() and (disk / "@" / ".snapshots").is_dir()


def test_the_reader_marks_the_one_in_use(disk, monkeypatch):
    (disk / "@-rotto-20261229-200000").mkdir()
    (disk / "@-annullato-20261201-100000").mkdir()
    monkeypatch.setenv("RUNNING", "@-rotto-20261229-200000")
    rows = [x.split("\t") for x in run(READER).stdout.splitlines() if x.startswith("DAPARTE\t")]
    assert ["DAPARTE", "@-rotto-20261229-200000", "in-uso"] in rows
    assert ["DAPARTE", "@-annullato-20261201-100000", ""] in rows


NAME = "@-rotto-20261229-200000"


def test_going_back_mends_a_menu_written_in_between(disk, monkeypatch):
    # restored, not restarted, and update-grub ran: it saw the name of that moment
    grub = disk / NAME / "boot" / "grub"
    grub.mkdir(parents=True)
    (grub / "grub.cfg").write_text("linux /%s/boot/vmlinuz root=UUID=1 rootflags=subvol=%s\n" % (NAME, NAME))
    monkeypatch.setenv("RUNNING", NAME)
    assert run(TOOL, "--annulla").returncode == 0
    assert (disk / "@/boot/grub/grub.cfg").read_text() == "linux /@/boot/vmlinuz root=UUID=1 rootflags=subvol=@\n"


def restore(disk, tmp_path):
    (disk / "@/.snapshots/4/snapshot").mkdir(parents=True)
    btrfs = tmp_path / "bin" / "btrfs"
    btrfs.write_text('#!/bin/bash\n[ "$2" = snapshot ] && cp -a "$3" "$4"\n')
    r = run(TOOL, "4", "--yes")
    assert r.returncode == 0, r.stderr


def test_a_restored_system_does_not_look_hung(disk, tmp_path):
    restore(disk, tmp_path)
    assert (disk / "@/var/lib/skillfish/clean-shutdown").exists()


def test_a_kernel_waiting_does_not_enter_the_restored_system(disk, tmp_path):
    cache = disk / "@cache" / "skillfishos-kernel"
    cache.mkdir(parents=True)
    (cache / "pending").write_text("KVER=x\n")
    restore(disk, tmp_path)
    assert not (cache / "pending").exists()
    assert run(TOOL, "--annulla").returncode == 0
    assert (cache / "pending").exists(), "going back brings back what was waiting"


@pytest.mark.parametrize("then, waits", [("7.4.1-1", True), ("7.4.0-1", False)])
def test_a_kernel_the_restored_system_asked_for_too_still_comes(disk, tmp_path, then, waits):
    cache = disk / "@cache" / "skillfishos-kernel"
    cache.mkdir(parents=True)
    (cache / "pending").write_text("KVER=x\n")
    status = "Package: base-files\nVersion: 14\n\nPackage: skillfishos-kernel\nStatus: install ok installed\nVersion: %s\n"
    for root, version in (("@", "7.4.1-1"), ("@/.snapshots/4/snapshot", then)):
        (disk / root / "var/lib/dpkg").mkdir(parents=True)
        (disk / root / "var/lib/dpkg/status").write_text(status % version)
    (disk / "@/.snapshots/4").mkdir(exist_ok=True)
    btrfs = tmp_path / "bin" / "btrfs"
    btrfs.write_text('#!/bin/bash\n[ "$2" = snapshot ] && cp -a "$3" "$4"\n')
    r = run(TOOL, "4", "--yes")
    assert r.returncode == 0, r.stderr
    assert (cache / "pending").exists() is waits


def test_the_hour_is_the_one_of_the_clock_on_the_wall(disk):
    # snapper writes UTC: the list and the question show the time zone of that system
    one = disk / "@" / ".snapshots" / "7"
    (one / "snapshot").mkdir(parents=True)
    info = one / "info.xml"
    info.write_text("<snapshot>\n<type>pre</type>\n<date>2026-07-01 22:30:00</date>\n</snapshot>\n")
    (disk / "@" / "etc").mkdir()
    (disk / "@" / "etc" / "localtime").symlink_to("/usr/share/zoneinfo/Europe/Rome")
    assert "2026-07-02 00:30:00" in run(TOOL, "--list").stdout
    # a date nobody can read is shown as it is
    info.write_text("<date>yesterday, more or less</date>\n")
    assert "yesterday, more or less" in run(TOOL, "--list").stdout


@pytest.mark.parametrize("name, now", [("@-trial", "@"), ("@-before-20270102-010101", "@"), ("@", "@-trial")])
def test_a_snapshot_made_under_another_name_starts_too(disk, tmp_path, monkeypatch, name, now):
    """One of a system that was on trial: skillfish-move has given it its real name since.
    And the other way round: one from before, for a system that is still on trial."""
    monkeypatch.setenv("FSTAB_IS", now)
    cache, cache_now = name.replace("@", "@cache"), now.replace("@", "@cache")
    (disk / "@/etc").mkdir(exist_ok=True)
    (disk / "@/etc/fstab").write_text("UUID=1 / btrfs subvol=/%s 0 0\nUUID=1 /var/cache btrfs subvol=/%s 0 0\n" % (now, cache_now))
    if now != "@":
        (disk / "@").rename(disk / now)
        box = disk / now
    else:
        box = disk / "@"
    one = box / ".snapshots/4/snapshot"
    (one / "boot/grub").mkdir(parents=True)
    (one / "etc").mkdir()
    (one / "etc/fstab").write_text("UUID=1 / btrfs noatime,subvol=/%s 0 0\nUUID=1 /home btrfs subvol=/@home 0 0\n"
                                   "UUID=1 /var/cache btrfs subvol=%s,noatime 0 0\n" % (name, cache))
    (one / "boot/grub/grub.cfg").write_text("linux /%s/boot/vmlinuz rootflags=subvol=%s\nlinux /@-before-20260101-010101/boot/vmlinuz\n" % (name, name))
    btrfs = tmp_path / "bin" / "btrfs"
    btrfs.write_text('#!/bin/bash\n[ "$2" = snapshot ] && cp -a "$3" "$4"\n')
    r = run(TOOL, "4", "--yes")
    assert r.returncode == 0, r.stderr
    assert (box / "etc/fstab").read_text() == ("UUID=1 / btrfs noatime,subvol=/%s 0 0\nUUID=1 /home btrfs subvol=/@home 0 0\n"
                                               "UUID=1 /var/cache btrfs subvol=%s,noatime 0 0\n" % (now, cache_now))
    assert (box / "boot/grub/grub.cfg").read_text() == ("linux /%s/boot/vmlinuz rootflags=subvol=%s\nlinux /@-before-20260101-010101/boot/vmlinuz\n" % (now, now))


def test_apt_on_another_filesystem_hears_nothing(disk, tmp_path, monkeypatch):
    fake = tmp_path / "ext4"
    fake.mkdir()
    (fake / "findmnt").write_text("#!/bin/sh\ncase \"$*\" in *FSTYPE*) echo ext4;; *) echo /dev/sda2;; esac\n")
    (fake / "findmnt").chmod(0o755)
    monkeypatch.setenv("PATH", "%s:%s" % (fake, os.environ["PATH"]))
    r = run(TOOL, "--after-apt")
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")
