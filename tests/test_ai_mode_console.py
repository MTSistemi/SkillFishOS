"""The AI mode screen: nvtop under the text, and never a way in from the keyboard."""
import os
import pathlib
import re
import select
import shutil
import struct
import subprocess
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


def functions():
    """The part of the script that finds, names and draws the model."""
    text = SCRIPT.read_text(encoding="utf-8")
    return text[text.index("model_running() {"):text.index("# --- nvtop in the lower part")]


def bash(tmp_path, code, processes=""):
    """Run code after those functions, with a made-up list of processes."""
    ps = tmp_path / "ps"
    ps.write_text('#!/bin/bash\ncat "%s/processes"\n' % tmp_path)
    ps.chmod(0o700)
    (tmp_path / "processes").write_text(processes)
    head = "PATH='%s':$PATH; T9=IN_USE; T10=NO_MODEL; COLS=240; P='%s/processes'\n" % (tmp_path, tmp_path)
    return subprocess.run(["bash", "-c", head + functions() + code], capture_output=True, text=True,
                          encoding="utf-8", timeout=30).stdout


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


@pytest.mark.parametrize("path,name,quant", [
    ("/m/z_image_turbo-Q8_0.gguf", "Z Image Turbo", "Q8_0"),
    ("/m/Qwen-Image-2.1-Turbo-AD-Q5_K.gguf", "Qwen-Image-2.1-Turbo-AD", "Q5_K"),
    ("/m/Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf", "Qwen4-35B-A3B", "UD-IQ2_XXS"),
    ("/m/plain.safetensors", "Plain", ""),
    ("/m/Bad\x1b[2J\x07Name-Q4_K_M.gguf", "Bad2JName", "Q4_K_M"),
])
@needs_linux
def test_the_name_of_a_model_comes_from_its_file(tmp_path, path, name, quant):
    out = bash(tmp_path, 'model_name "$(cat "$P")"; printf "%s|%s" "$NAME" "$QUANT"', path)
    assert out == "%s|%s" % (name, quant)


@needs_linux
def test_the_youngest_model_wins_and_other_programs_do_not_count(tmp_path):
    out = bash(tmp_path, "model_running", (
        " 900 /opt/llama-server -m /m/Chat-Q4_K_M.gguf --port 8888\n"
        "  12 /opt/sd-cli --diffusion-model /my models/Image-Q8_0.gguf -p a cat\n"
        "   1 python3 -m http.server\n"
        "   2 grep Other-Q8_0.gguf\n"))
    assert out.strip() == "12 /my models/Image-Q8_0.gguf"


@needs_linux
def test_the_name_follows_the_model(tmp_path):
    out = bash(tmp_path, """
        step() { SECONDS=$1; echo "$2" > "$P"; model_update && echo "$1 changed" || echo "$1 same"; echo "[$NAME]"; }
        step 100 "5 sd-cli --diffusion-model /m/One-Q8_0.gguf"
        step 105 "10 sd-cli --diffusion-model /m/One-Q8_0.gguf"
        step 110 ""
        step 115 "2 sd-cli --diffusion-model /m/Two-Q8_0.gguf"
        step 150 ""
        step 180 ""
    """)
    assert out.split("\n")[:-1] == ["100 changed", "[One]", "105 same", "[One]", "110 same", "[One]",
                                    "115 changed", "[Two]", "150 same", "[Two]", "180 changed", "[]"]


@needs_linux
def test_each_row_is_complete_in_itself_and_above_nvtop(tmp_path):
    out = bash(tmp_path, 'NAME="Some Model"; QUANT=Q8_0; model_draw 1; NAME=""; QUANT=""; model_draw 1')
    rows = re.findall(r"\x1b7\x1b\[\?6l\x1b\[(\d);48H\x1b\[K[^\n]*?\x1b\[\?6h\x1b8", out)
    assert rows == list("1234567") * 2
    assert "\n" not in out and out.count("\x1b7") == 14
    assert "IN_USE  ·  Q8_0" in out and "NO_MODEL" in out


@pytest.mark.parametrize("lang", ["it", "pl", "uk", "ru", "es", "pt", "de", "fr", "en"])
@needs_linux
def test_the_values_share_a_column_in_every_language(lang):
    """Labels of any length and alphabet: same column, no overlap, and it fits in 80."""
    text = SCRIPT.read_text(encoding="utf-8")
    code = "L=%s; IP=192.168.100.100; S=; C=; O=; Z=; PULISCI=; ARTE=/none\n" % lang
    code += text[text.index('case "$L" in'):text.index("# \u26a0\ufe0f Niente `clear`")]
    code += text[text.index("value_column() {"):text.index("memory_line() {")]
    code += 'header; row "$T7" "$C" "$T8"\n'
    out = subprocess.run(["bash", "-c", code], capture_output=True, text=True, encoding="utf-8",
                         timeout=30, env={"PATH": os.environ["PATH"], "LC_ALL": "C"}).stdout
    rows = re.findall(r"^(  .*?)\x1b\[(\d+)G(.*)$", out, re.M)
    assert len(rows) == 5 and rows[3][0].strip() == ""
    assert len({column for _, column, _ in rows}) == 1
    column = int(rows[0][1])
    assert max(len(label) for label, _, _ in rows) == column - 3
    assert max(column - 1 + len(value) for _, _, value in rows) <= 80
