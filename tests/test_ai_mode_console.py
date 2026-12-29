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
    return text[text.index("declared() {"):text.index("# --- nvtop in the lower part")]


def bash(tmp_path, code, processes=""):
    """Run code after those functions, with a made-up list of processes."""
    ps = tmp_path / "ps"
    ps.write_text('#!/bin/bash\n[ "$3" = -p ] && exec cat "%s/proc/$4/age"\ncat "%s/processes"\n' % (tmp_path, tmp_path))
    ps.chmod(0o700)
    (tmp_path / "processes").write_text(processes)
    head = "PROC='%s/proc'; KFD='%s/kfd'; " % (tmp_path, tmp_path)
    head += "PATH='%s':$PATH; T9=IN_USE; T13=PROGRAM; T10=NO_MODEL; T11=; T12=; S=; C=; O=; Z=; COLS=240; P='%s/processes'\n" % (tmp_path, tmp_path)
    return subprocess.run(["bash", "-c", head + functions() + code], capture_output=True, text=True,
                          encoding="utf-8", timeout=30).stdout


def run(tmp_path, rows, cols, seconds=20, later=None):
    """What the script writes on a terminal of this size, with a stand-in for nvtop.

    later: the size the terminal takes one second after the first text, as at boot.
    """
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
    out, end, grow = b"", time.monotonic() + seconds, None
    while time.monotonic() < end and not re.search(rb"KEY=[^\n]*\n", out):
        if later and out and grow is None:
            grow = time.monotonic() + 1
        if grow and time.monotonic() >= grow:
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", *later, 0, 0))
            later = grow = None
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
    end = out.index("\x1b[%d;" % top)
    text = out[out.rindex("\x1b[2J", 0, end):end]      # drawn twice: the last one stays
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
    out = run(tmp_path, 25, 80, 14)      # the wait is 5 seconds, and a busy machine takes its time
    assert "skillfish-ai-mode off" in out
    assert "LINES=" not in out and "Alt+F2" not in out
    assert re.search(r"GB / [\d.]+ GB", out), "it must stop waiting for a bigger screen"


@needs_linux
def test_at_boot_it_waits_for_the_real_size_of_the_screen(tmp_path):
    """The kernel shows an 80x25 stand-in until the graphics console takes over."""
    out = run(tmp_path, 25, 80, 9, later=(64, 160))
    top, bottom = map(int, re.search(r"\x1b\[(\d+);(\d+)r\x1b\[\?6h", out).groups())
    assert bottom == 64 and "LINES=%d COLUMNS=160" % (bottom - top + 1) in out
    last = out.rindex("\x1b[2J")
    assert ":8443" in out[last:], "the text is drawn again on the real screen"


@needs_linux
def test_at_boot_udev_does_not_leave_the_screen_in_8_bit_mode(tmp_path):
    """The font script of console-setup, run by udev, switches UTF-8 off."""
    udevadm = tmp_path / "udevadm"
    udevadm.write_text("#!/bin/bash\n[ \"$1\" = settle ] && printf '\\e%%@'\n")
    udevadm.chmod(0o700)
    out = run(tmp_path, 67, 240)
    assert "\x1b%@" in out and out.rindex("\x1b%@") < out.rindex("\x1b%G") < out.index("LINES=")


def test_every_language_says_how_to_log_in():
    text = SCRIPT.read_text(encoding="utf-8")
    assert text.count(" T1=") == text.count("Alt+F2") == text.count(" T12=") == text.count(" T13=") == 9


def test_the_screen_is_given_back_whole():
    mode = (ROOT / "system/usr/local/bin/skillfish-ai-mode").read_text(encoding="utf-8")
    stop = mode.index("systemctl stop skillfish-ai-console.service")
    assert stop < mode.index(r"printf '\ec' > /dev/tty1") < mode.index("start display-manager.service", stop)


@pytest.mark.parametrize("path,name,quant", [
    ("/m/z_image_turbo-Q8_0.gguf", "Z-Image-Turbo", "Q8_0"),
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


def process(tmp_path, pid, age, cmdline, environ=None, maps="", rocm=True, gpu=False):
    """A made-up entry of /proc; rocm: also in the list of the kernel's compute driver."""
    p = tmp_path / "proc" / str(pid)
    (p / "fd").mkdir(parents=True)
    (p / "age").write_text("%d\n" % age)
    (p / "cmdline").write_bytes(b"".join(a.encode() + b"\0" for a in cmdline))
    (p / "environ").write_bytes(b"".join(("%s=%s" % kv).encode() + b"\0" for kv in (environ or {}).items()))
    (p / "maps").write_text(maps)
    (p / "root").symlink_to("/")
    if gpu:
        (p / "fd" / "9").symlink_to("/dev/dri/renderD128")
    if rocm:
        (tmp_path / "kfd" / str(pid)).mkdir(parents=True)


SHOW = 'model_update; model_draw 0 | head -c 60 | tr "\\033" "~"; echo; echo "[$NAME|$QUANT|$MODEL]"'


@needs_linux
def test_a_program_can_say_which_model_it_uses(tmp_path):
    """Dots in the name stay, and a shell that only exports the variable does not count."""
    says = {"SKILLFISH_MODEL": "Qwen/Qwen3-TTS-12Hz-1.7B-Base"}
    process(tmp_path, 50, 1, ["bash", "run.sh"], says, rocm=False)
    process(tmp_path, 51, 9, ["python", "run_board.py"], says)
    assert "[Qwen3-TTS-12Hz-1.7B-Base||" in bash(tmp_path, SHOW)


@needs_linux
def test_a_vulkan_program_can_say_it_too_and_nothing_strange_reaches_the_screen(tmp_path):
    process(tmp_path, 60, 4, ["engine"], {"SKILLFISH_MODEL": "Bad\x1b[2J$(id)Name"}, rocm=False, gpu=True)
    assert "[Bad2JidName||" in bash(tmp_path, SHOW)


@needs_linux
def test_the_name_comes_from_the_hugging_face_files_of_a_rocm_program(tmp_path):
    maps = "7f00-7f01 r--s 0 00:1 2 /root/.cache/huggingface/hub/models--Qwen--Qwen3-TTS-1.7B/snapshots/ab12/model.safetensors\n"
    process(tmp_path, 70, 30, ["python3", "/opt/app.py"], maps=maps)
    out = bash(tmp_path, SHOW)
    assert "[Qwen3-TTS-1.7B||" in out and "IN_USE" in out


@needs_linux
def test_an_unknown_program_on_the_gpu_is_not_no_model(tmp_path):
    process(tmp_path, 80, 30, ["python", "/srv/run_board.py", "--only", "3"])
    out = bash(tmp_path, SHOW)
    assert "PROGRAM" in out and "NO_MODEL" not in out and "[Run-Board|" in out
    # a model known by name comes first, even if it is older
    out = bash(tmp_path, SHOW, " 900 /opt/llama-server -m /m/Chat-Q4_K_M.gguf\n")
    assert "IN_USE" in out and "[Chat|Q4_K_M|" in out


@needs_linux
def test_a_program_can_say_how_fast_it_writes(tmp_path):
    count = tmp_path / "tokens"
    process(tmp_path, 90, 9, ["python", "tts.py"], {"SKILLFISH_MODEL": "A 1.7B", "SKILLFISH_TOKENS": str(count)})
    out = bash(tmp_path, """
        look() { printf "$1" > "%s"; rate_update; echo "$LIVE $MEAN $PID"; }
        model_update
        look "30 10.5"; look "36 11.5"; look "36 11.5"; look "39 12.5"
        SECONDS=$((SECONDS + 20)); look "39 12.5"
        look "4 2"
        look '$(id) 3'; look '99999999999999999999 1'
        rm "%s"; mkfifo "%s"; rate_update; echo "pipe $PID"
    """ % (count, count, count)).splitlines()
    assert out[:4] == ["2.8 2.8 90", "6.0 3.1 90", "6.0 3.1 90", "4.5 3.1 90"]
    assert out[4] == "0 3.1 90", "nothing new for a while: it is not writing"
    assert out[5] == "2.0 2.0 90", "a smaller count is a new start"
    assert [line.split()[-1] for line in out[6:]] == ["90", "90", "90"] and "uid" not in "".join(out)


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


SERVER = """#!%s
import http.server, json, os, sys, time
port = int(sys.argv[sys.argv.index("--port") + 1])
key = os.environ.get("LLAMA_API_KEY") or sys.argv[sys.argv.index("--api-key") + 1]
start = time.monotonic()
end = None
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ok = self.path == "/slots" and self.headers.get("Authorization") == "Bearer " + key
        self.send_response(200 if ok else 401); self.end_headers()
        global end
        if end is None and os.path.exists(sys.argv[0] + ".done"):
            end = time.monotonic()
        t = (end or time.monotonic()) - start
        slots = [{"id": 0, "is_processing": end is None, "id_task": 7, "params": {"lora": [{"id": 3}], "stop": []},
                  "next_token": [{"has_next_token": True, "n_decoded": int(40 * t) + 1}]},
                 {"id": 1, "is_processing": False, "id_task": 3, "next_token": [{"n_decoded": 900}]}]
        self.wfile.write(json.dumps(slots, separators=(",", ":")).encode() if ok else b"")
http.server.HTTPServer(("127.0.0.1", port), H).serve_forever()
"""


@needs_linux
@pytest.mark.skipif(not shutil.which("curl"), reason="needs curl")
@pytest.mark.parametrize("arguments,environment", [(["--api-key", "sk-a_b"], {}), ([], {"LLAMA_API_KEY": "sk-c"})])
def test_the_speed_of_an_answer_now_and_on_average(tmp_path, arguments, environment):
    """40 tokens a second, then silence: the average stays, the live value goes to zero.

    The silence starts when the test says so, not after a fixed time: a slow
    machine could take its last look too late.
    """
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    exe = tmp_path / "llama-server"          # the kernel names a script's process after its file
    exe.write_text(SERVER % sys.executable)
    exe.chmod(0o700)
    model = "/m/A Model %d-Q8_0.gguf" % port  # its own name: two runs at once do not mix
    server = subprocess.Popen([str(exe), "--port", str(port), "-m", model] + arguments,
                              env=dict(os.environ, **environment))
    try:
        time.sleep(1)
        out = bash(tmp_path, """
            MODEL="/m/Another.gguf"; rate_update || echo "other model: nothing"
            MODEL="%s"
            for i in 1 2 3; do rate_update; sleep 0.8; done; echo "writing $LIVE $MEAN $PAUSE"
            touch "%s.done"; rate_update; echo "done $LIVE $MEAN $PAUSE"
            MODEL=""; rate_update && echo "gone [$LIVE$MEAN$PID]"
        """ % (model, exe)).splitlines()
    finally:
        server.kill()
        server.wait()
    assert out[0] == "other model: nothing" and out[3] == "gone []"
    live, mean = map(float, out[1].split()[1:3])
    assert 34 < live < 46 and 34 < mean < 46 and out[1].endswith(" 1")
    assert out[2] == "done 0 %.1f 2" % mean


@needs_linux
def test_the_time_of_day_does_not_change_the_speed(tmp_path):
    """The clock is corrected by the network after the boot: the speed must not notice."""
    out = bash(tmp_path, """
        rate_server() { PID=1; }
        rate_slots() { N=$(($(cat "$P.n") + 40)); echo $N > "$P.n"; echo "7 $N"; }
        echo 0 > "$P.n"
        unset EPOCHREALTIME EPOCHSECONDS; EPOCHREALTIME=9000000000.000000
        rate_update; sleep 1; EPOCHREALTIME=1000.000000; rate_update; echo "$LIVE $MEAN"
    """)
    live, mean = map(float, out.split())
    # one second, or a few on a busy machine: what must not come out is the clock
    assert 5 < live <= 41 and live == mean


@needs_linux
def test_the_speed_is_drawn_above_nvtop_or_not_at_all(tmp_path):
    out = bash(tmp_path, 'T11=NOW; T12=MEAN; PID=1; LIVE=41.2; MEAN=39.8; rate_draw 1; COLS=128; echo; rate_draw 1')
    drawn, small = out.split("\n")
    rows = re.findall(r"\x1b7\x1b\[\?6l\x1b\[(\d+);84H\x1b\[K.*?\x1b\[120G.*?\x1b\[\?6h\x1b8", drawn)
    assert rows == ["9", "10", "11", "12", "13", "14"] and "NOW" in drawn and "MEAN" in drawn
    assert small == ""


def test_the_engine_does_not_show_its_key_on_the_command_line():
    text = (ROOT / "system/usr/local/bin/skillfish-llama").read_text(encoding="utf-8")
    assert "--api-key" not in text and 'os.environ["LLAMA_API_KEY"] = k' in text


@needs_linux
def test_the_engines_reach_the_gpu_without_a_desktop_session():
    """The user may not be in "render": both launchers add the groups of the GPU."""
    import grp
    import importlib.machinery
    import importlib.util
    import pwd
    sys.path.append(str(ROOT / "system/usr/share/skillfish"))
    loader = importlib.machinery.SourceFileLoader("skillfish_llama", str(ROOT / "system/usr/local/bin/skillfish-llama"))
    llama = importlib.util.module_from_spec(importlib.util.spec_from_loader("skillfish_llama", loader))
    sys.dont_write_bytecode = True
    loader.exec_module(llama)
    me = pwd.getpwuid(os.getuid()).pw_name
    cmd = llama.as_user(me, ["llama-server", "-m", "x"])
    groups = {int(g) for a in cmd if a.startswith("--groups=") for g in a[9:].split(",")}
    known = {g.gr_name: g.gr_gid for g in grp.getgrall()}
    assert {known[n] for n in ("render", "video") if n in known} <= groups
    assert set(os.getgrouplist(me, os.getgid())) <= groups
    assert cmd[0] == "setpriv" and cmd[-3:] == ["llama-server", "-m", "x"]
    text = (ROOT / "system/usr/local/bin/skillfish-unsloth").read_text(encoding="utf-8")
    line = re.search(r"^GROUPS_GPU=.*$", text, re.M).group(0)
    out = subprocess.run(["bash", "-c", "U=%s; %s; echo $GROUPS_GPU" % (me, line)], capture_output=True, text=True).stdout
    assert {int(g) for g in out.strip().split(",")} == groups
    assert '--groups="$GROUPS_GPU"' in text and "--init-groups" not in text
