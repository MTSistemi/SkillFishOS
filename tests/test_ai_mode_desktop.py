"""Turning the AI mode on closes Plasma before the display manager goes away.

Without this the session's units abort, systemd restarts them without a screen,
and the failed crash handlers leave the system "degraded" (23/12/2026).
"""
import os
import pathlib
import re
import shutil
import subprocess

import pytest

SCRIPT = (pathlib.Path(__file__).resolve().parents[1]
          / "system" / "usr" / "local" / "bin" / "skillfish-ai-mode")

pytestmark = pytest.mark.skipif(os.name == "nt" or not shutil.which("bash"),
                                reason="POSIX shell only")

# Records its arguments, and answers the queries the way systemd does: escaped
# unit names come quoted and with doubled backslashes.
SYSTEMCTL = r'''#!/bin/sh
case "$*" in
    "is-active display-manager.service") echo "$FAKE_ACTIVE" ;;
    "show -P Job display-manager.service") echo "$FAKE_JOB" ;;
    *"show -P ConsistsOf"*)
        printf '%s\n' 'plasma-kded6.service "app-hplip\\x2dsystray@autostart.service"' ;;
    *) for a in "$@"; do printf '%s\n' "$a"; done >> "$FAKE_LOG" ;;
esac
'''


def _function(name):
    text = SCRIPT.read_text(encoding="utf-8")
    return re.search(rf"^{name}\(\) \{{.*?^\}}$", text, re.S | re.M).group(0)


def _bash(tmp_path, code, **env):
    fake = tmp_path / "systemctl"
    fake.write_text(SYSTEMCTL)
    fake.chmod(0o755)
    return subprocess.run(
        ["bash", "-uc", code], capture_output=True, text=True,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}",
             "FAKE_LOG": str(tmp_path / "log"), "FAKE_ACTIVE": "", "FAKE_JOB": "", **env})


@pytest.mark.parametrize("active,job,expected", [
    ("active", "", 0),       # turned on from the desktop
    ("inactive", "123", 0),  # at boot: the start is queued behind our unit
    ("inactive", "", 1),     # no desktop on this machine
    ("inactive", "0", 1),
])
def test_when_the_desktop_has_to_be_stopped(tmp_path, active, job, expected):
    code = _function("desktop_da_fermare") + "\ndesktop_da_fermare"
    assert _bash(tmp_path, code, FAKE_ACTIVE=active, FAKE_JOB=job).returncode == expected


def test_session_units_are_stopped_by_their_real_names(tmp_path):
    inner = re.search(r"sh -fc '(.*?)'", _function("chiudi_sessioni_grafiche"), re.S).group(1)
    assert _bash(tmp_path, inner).returncode == 0
    assert (tmp_path / "log").read_text().split("\n")[:-1] == [
        "--user", "stop", "graphical-session.target", "plasma-kded6.service",
        r"app-hplip\x2dsystray@autostart.service"]


def test_the_session_is_closed_before_the_display_manager():
    text = SCRIPT.read_text(encoding="utf-8")
    assert (text.index("\n        chiudi_sessioni_grafiche\n")
            < text.index("systemctl stop display-manager.service"))


def test_crash_handlers_without_a_desktop_are_stopped():
    """Heroic, open when the desktop closes, crashes with it: the KDE service that
    passes the crash on waited five minutes, failed, and left the system degraded."""
    text = SCRIPT.read_text(encoding="utf-8")
    assert (text.index("systemctl stop display-manager.service")
            < text.index('systemctl stop "drkonqi-coredump-processor@*.service"')
            < text.index("\noff)"))
