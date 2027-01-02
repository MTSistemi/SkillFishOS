"""The list of Debian updates, out of what apt writes before asking."""
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "system" / "usr" / "share" / "skillfish"))
import apt_updates  # noqa: E402

PLAN = """Reading package lists...
The following packages were automatically installed and are no longer required:
   libold1 (1.0-1)
Use 'apt autoremove' to remove them.
The following NEW packages will be installed:
   libboost-chrono1.93.0 (1.93.0-1)
The following packages have been kept back:
   held (1.0-1 => 2.0-1)
The following packages will be upgraded:
   bash (5.3-4+b1 => 5.3-4+b2)
   libc6:i386 (2.44-1 => 2.44-2)
   wpasupplicant (2:2.12.2+git20261219-1 => 2:2.12.2+git20261219-1+b1)
The following packages will be DOWNGRADED:
   back (3.0 => 2.9)
4 upgraded, 1 newly installed, 0 to remove and 1 not upgraded.
Do you want to continue? [Y/n] N
Abort.
"""
ROWS = [("back", "3.0", "2.9"), ("bash", "5.3-4+b1", "5.3-4+b2"), ("libc6:i386", "2.44-1", "2.44-2"),
        ("wpasupplicant", "2:2.12.2+git20261219-1", "2:2.12.2+git20261219-1+b1")]


def test_only_what_is_upgraded_is_listed():
    assert apt_updates.parse(PLAN) == ROWS
    assert apt_updates.parse("0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n") == []


@pytest.mark.skipif(os.name == "nt", reason="needs a POSIX shell")
def test_apt_is_asked_and_never_told_yes(tmp_path, monkeypatch):
    fake = tmp_path / "apt-get"

    def says(body):
        fake.write_text("#!/bin/sh\necho \"$*\" > %s/asked\n%s" % (tmp_path, body), encoding="utf-8")
        fake.chmod(0o755)
    monkeypatch.setenv("PATH", "%s:%s" % (tmp_path, os.environ["PATH"]))
    says('[ "$LC_ALL" = C ] || exit 9\ncat <<"EOF"\n%sEOF\nexit 1\n' % PLAN)
    assert apt_updates.updates() == ROWS
    asked = (tmp_path / "asked").read_text()
    assert "--assume-no" in asked and "APT::Get::Assume-Yes=false" in asked and " -y" not in asked
    says("echo 'E: Unmet dependencies.' >&2\nexit 100\n")
    with pytest.raises(RuntimeError, match="Unmet"):
        apt_updates.updates()
