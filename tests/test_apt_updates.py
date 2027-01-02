"""The list of Debian updates, out of what apt writes before asking."""
import os
import pathlib
import subprocess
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


# --- what goes away, and what was cut short ----------------------------------------------

LOSING = PLAN.replace("The following packages will be upgraded:",
                      "The following packages will be REMOVED:\n   kde-standard* (5:170)\n   libold1:i386 (1.0-1)\n"
                      "The following packages will be upgraded:")


@pytest.fixture()
def apt(tmp_path, monkeypatch):
    """apt-get and dpkg of this test: apt(plan, rc, audit)."""
    def says(plan="", rc=1, audit="", error=""):
        (tmp_path / "plan").write_text(plan)
        for name, body in (("apt-get", 'case "$*" in *--assume-no*) cat %s/plan; echo "%s" >&2; exit %d;; esac\necho "$*" >> %s/done\n'
                            % (tmp_path, error, rc, tmp_path)),
                           ("dpkg", "printf '%s'\n" % audit)):
            (tmp_path / name).write_text("#!/bin/sh\n" + body, encoding="utf-8")
            (tmp_path / name).chmod(0o755)
        return tmp_path / "done"
    monkeypatch.setenv("PATH", "%s:%s" % (tmp_path, os.environ["PATH"]))
    return says


posix = pytest.mark.skipif(os.name == "nt", reason="needs a POSIX shell")


def test_what_goes_away_is_told_from_what_is_upgraded():
    assert apt_updates.parse_removed(LOSING) == ["kde-standard", "libold1:i386"]
    assert apt_updates.parse(LOSING) == ROWS
    assert apt_updates.parse_removed(PLAN) == []           # no longer required is not removed


@posix
def test_an_update_cut_short_is_not_everything_up_to_date(apt):
    apt("", 0)
    assert apt_updates.look() == {"updates": [], "removed": [], "halfway": False, "error": ""}
    apt("", 100, audit="The following packages are only half configured", error="E: Unmet dependencies.")
    said = apt_updates.look()
    assert said["halfway"] and "Unmet" in said["error"] and not said["updates"]


@posix
@pytest.mark.parametrize("agreed,runs", [("", False), ("kde-standard", False), ("kde-standard libold1:i386", True)])
def test_nothing_is_removed_that_was_not_agreed(apt, agreed, runs):
    done = apt(LOSING)
    r = subprocess.run([sys.executable, apt_updates.__file__, "--agreed", agreed, "--",
                        "apt-get", "-y", "-o", "Dpkg::Use-Pty=0", "full-upgrade"], capture_output=True, text=True)
    assert done.exists() is runs
    if runs:
        assert r.returncode == 0 and done.read_text() == "-y -o Dpkg::Use-Pty=0 full-upgrade\n"
    else:
        assert r.returncode == apt_updates.NOT_AGREED and "libold1:i386" in r.stdout


@pytest.mark.parametrize("error", [RuntimeError("E: no lists"), subprocess.TimeoutExpired("apt-get", 120)])
def test_without_a_plan_nothing_runs(monkeypatch, capsys, error):
    """The command itself has no time limit and waits for the locks: it could go through,
    and remove what nobody was shown."""
    def plan(*a, **k):
        raise error
    monkeypatch.setattr(apt_updates, "plan", plan)
    monkeypatch.setattr(apt_updates.os, "execvp", lambda *a: pytest.fail("it ran"))
    assert apt_updates.run_agreed(["a"], ["apt-get", "-y", "install", "b"]) == 100
    assert "Nothing was changed" in capsys.readouterr().out
