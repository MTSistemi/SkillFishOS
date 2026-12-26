"""The AI mode screen: nvtop under the text, and never a way in from the keyboard."""
import os
import pathlib
import re
import select
import shutil
import struct
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "system" / "usr" / "local" / "bin" / "skillfish-ai-console"
needs_linux = pytest.mark.skipif(not sys.platform.startswith("linux") or not shutil.which("tic"),
                                 reason="needs a Linux terminal and ncurses")
FAKE = """#!/bin/bash
echo "ARGS=$* LINES=$LINES COLUMNS=$COLUMNS"
infocmp -1 linux | grep -E '(csr|clear)=' | tr -d '\\t\\n'
read -r -t 1 key; echo " READ=$? KEY=$key"
"""


def run(tmp_path, rows, cols, seconds=6):
    """What the script writes on a terminal of this size, with a stand-in for nvtop."""
    import fcntl
    import pty
    import signal
    import termios
    tool = tmp_path / "nvtop"
    tool.write_text(FAKE)
    tool.chmod(0o700)
    pid, fd = pty.fork()
    if pid == 0:
        time.sleep(0.3)
        os.environ.update(PATH="%s:%s:/usr/sbin:/sbin" % (tmp_path, os.environ["PATH"]), RUNTIME_DIRECTORY=str(tmp_path))
        os.execvp("bash", ["bash", str(SCRIPT)])
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    os.write(fd, b"q\n")
    out, end = b"", time.monotonic() + seconds
    while time.monotonic() < end and b"KEY=" not in out:
        if select.select([fd], [], [], 0.2)[0]:
            try:
                out += os.read(fd, 65536)
            except OSError:
                break
    os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)
    return out.decode("utf-8", "replace")


@needs_linux
def test_nvtop_gets_the_rows_under_the_text(tmp_path):
    out = run(tmp_path, 67, 240)
    top, bottom = map(int, re.search(r"\x1b\[(\d+);(\d+)r\x1b\[\?6h", out).groups())
    assert bottom == 67
    text = out[:out.index("\x1b[%d;" % top)]
    assert text.count("\n") + 1 < top, "the text would run into nvtop"
    assert ":8443" in text and "skillfish-ai-mode off" in text and "Alt+F2" in text
    assert "LINES=%d COLUMNS=240" % (bottom - top + 1) in out


@needs_linux
def test_nvtop_cannot_undo_the_region_and_never_sees_a_key(tmp_path):
    out = run(tmp_path, 67, 240)
    assert "clear=" in out and "csr=" not in out
    assert re.search(r"READ=(\d+) KEY=\r?\n", out).group(1) == "142", "read must time out, not get a key or an end of file"


@needs_linux
def test_a_small_screen_keeps_the_login_prompt(tmp_path):
    out = run(tmp_path, 25, 80, 2)
    assert "skillfish-ai-mode off" in out
    assert "LINES=" not in out and "Alt+F2" not in out


def test_every_language_says_how_to_log_in():
    text = SCRIPT.read_text(encoding="utf-8")
    assert text.count(" T1=") == text.count("Alt+F2") == 9


def test_the_screen_is_given_back_whole():
    mode = (ROOT / "system/usr/local/bin/skillfish-ai-mode").read_text(encoding="utf-8")
    stop = mode.index("systemctl stop skillfish-ai-console.service")
    assert stop < mode.index(r"printf '\ec' > /dev/tty1") < mode.index("start display-manager.service", stop)
