"""Whether an AI model fits in the memory of the board.

On the BC-250 the GPU and the programs share the same 16 GB, and the kernel does not
count what the GPU holds against the engine. So a model that is too large did not stop
the engine: on 02/01/2027 a 20 GB one, picked in the chat, made the kernel close the
desktop, one program after the other. The two panels ask here before loading one.

Only on the BC-250. On a card with memory of its own the engine leaves on the
processor what does not fit, and how much such a card has is not always readable.
"""
import glob
import json
import os
import subprocess

import hwmon

LLAMA = "/usr/local/bin/skillfish-llama"
MIB = 1 << 20
SYSTEM = 1024 * MIB             # what the system needs with the desktop closed
WORK = 512 * MIB                # the conversation and the sums of the engine


def _number(path):
    try:
        with open(path, encoding="ascii") as f:
            return int(f.read())
    except (OSError, ValueError):
        return 0


def _ram():
    """The memory of the processor in bytes: (all of it, what can be had now)."""
    rows = {}
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            for line in f:
                name, _, value = line.partition(":")
                rows[name] = int(value.split()[0]) * 1024
    except (OSError, ValueError, IndexError):
        return 0, 0
    return rows.get("MemTotal", 0), rows.get("MemAvailable", 0)


def _gpu():
    """The memory of the GPU in bytes: (its own, its own in use, what it may borrow)."""
    for total in glob.glob("/sys/class/drm/card[0-9]*/device/mem_info_vram_total"):
        d = os.path.dirname(total)
        return tuple(_number(os.path.join(d, "mem_info_" + n)) for n in ("vram_total", "vram_used", "gtt_total"))
    return 0, 0, 0


def _engines():
    """The engines that are running: [(pid, command line)]."""
    found = []
    for path in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            with open(path, "rb") as f:
                args = f.read().decode("utf-8", "replace").split("\0")
        except OSError:
            continue
        if os.path.basename(args[0]) == "llama-server":
            found.append((path.split("/")[2], args))
    return found


def _held(pid):
    """What a process holds on the GPU, in bytes: it comes back when it changes model."""
    clients = {}
    for path in glob.glob("/proc/%s/fdinfo/*" % pid):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                rows = dict(line.split(":", 1) for line in f if ":" in line)
            # one client can have many open files, and each one tells the whole sum
            clients[rows["drm-client-id"].strip()] = sum(
                int(rows[k].split()[0]) * 1024 for k in ("drm-memory-vram", "drm-memory-gtt"))
        except (OSError, KeyError, ValueError, IndexError):
            continue
    return sum(clients.values())


def largest():
    """The largest model this board can hold with the desktop closed, in bytes; 0 = no limit known."""
    total, _ = _ram()
    own, _, borrowed = _gpu()
    if not hwmon.is_bc250() or not total or not borrowed:
        return 0
    return max(0, min(total + own - SYSTEM, own + borrowed) - WORK)


def gpu_limited(size):
    """Whether a model over the limit would fit if the GPU were allowed to borrow more:
    how much it may is a choice, the GTT limit of the AI page."""
    return 0 < largest() < size <= _ram()[0] + _gpu()[0] - SYSTEM - WORK


def room():
    """The largest model that fits as things are now, in bytes."""
    own, used, _ = _gpu()
    free = _ram()[1] + max(0, own - used) + sum(_held(pid) for pid, _ in _engines())
    return max(0, min(largest(), free - WORK))


def on_disk():
    """The models on the disk, as skillfish-llama lists them."""
    try:
        r = subprocess.run([LLAMA, "modelli"], capture_output=True, text=True, timeout=30)
        return json.loads(r.stdout or "{}").get("modelli") or []
    except (ValueError, OSError, subprocess.SubprocessError):
        return []


def find(name, models):
    """The file behind a name of Studio: the one of a file, or "owner/repository",
    with ":quantization" at times. Of more than one file, the smallest."""
    repo, _, quant = name.partition(":")
    folder = "models--" + repo.replace("/", "--")
    found = [m for m in models if m["nome"] == name]
    found = found or [m for m in models if "/" in repo and folder in m["file"].split("/")
                      and quant.lower() in m["nome"].lower()]
    return min(found, key=lambda m: m["byte"]) if found else None


def too_large(name):
    """None when this model can be loaded, or when nothing is known about it. Otherwise
    {"size", "room", "never", "gpu"}: the two sizes in bytes, whether it is too large even
    with everything else closed, and whether that is only the limit of the GPU."""
    limit = largest()
    model = find(name or "", on_disk()) if limit else None
    if not model:
        return None
    for _, args in _engines():
        if any(os.path.basename(a) == os.path.basename(model["file"]) for a in args):
            return None                 # it is there already
    now = room()
    if model["byte"] <= now:
        return None
    return {"size": model["byte"], "room": now, "never": model["byte"] > limit, "gpu": gpu_limited(model["byte"])}


NEVER = "This model is too large for this board: it takes %s GB, and at most %s GB fit. Choose a smaller one."
MORE_GPU = ("This model takes %s GB, and with the present limit of the GPU at most %s GB fit. Raise the GTT limit "
            "in the AI section of the Control Center and restart, or choose a smaller one.")
NOT_NOW = ("There is no room for this model now: it takes %s GB and %s GB are free. Close the other "
           "programs, turn on AI mode, or choose a smaller one.")


def refusal(name):
    """(sentence, size, limit) in English, or None. The numbers are text, in GB of a thousand million like
    the ones of the two panels."""
    bad = too_large(name)
    if not bad:
        return None
    limit = largest() if bad["never"] else bad["room"]
    return (MORE_GPU if bad["gpu"] else NEVER if bad["never"] else NOT_NOW, *("%.1f" % (n / 1e9) for n in (bad["size"], limit)))
