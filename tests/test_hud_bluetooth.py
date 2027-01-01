"""The Bluetooth line of the desktop panel must answer even when Bluetooth does not:
conky draws nothing at all until every command has come back."""
import os
import pathlib
import subprocess
import sys
import time

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "system/usr/local/bin/skillfish-hud-bt"


@pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
def test_a_bluetoothctl_that_never_answers_does_not_hold_the_panel(tmp_path):
    stuck = tmp_path / "bluetoothctl"
    stuck.write_text("#!/bin/sh\nexec sleep 60\n")
    stuck.chmod(0o755)
    env = dict(os.environ, PATH="%s:%s" % (tmp_path, os.environ["PATH"]), LANG="C", LC_ALL="C")
    start = time.monotonic()
    out = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=20)
    assert out.stdout.strip() == "(none connected)"
    assert time.monotonic() - start < 8
