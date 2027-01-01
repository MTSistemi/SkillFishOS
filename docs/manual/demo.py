"""What the machine of the pictures has on it: invented, but as it would be.

The windows are the real ones. The board they are photographed on has no games and
its AI engine is off, and a page with nothing in it explains nothing: here is what
those pages would read on the machine of somebody who uses it.
"""
import json
import os
import shutil
import tempfile
import time

GB = 1 << 30
MODELS = {"Qwen3.6-14B-Instruct-Q4_K_M": 8.9, "gemma-4-12b-it-Q5_K_M": 8.4, "Qwen3-1.7B-Q8_0": 1.8}
RELEASE = {"version": "27.01.1", "debian": "13", "name": "SkillFishOS-27.01.1-bc250.iso", "size": 7_640_000_000,
           "sha256": "0" * 64, "urls": ["https://example.org/SkillFishOS-27.01.1-bc250.iso"]}


FOLDERS = []


def clean():
    while FOLDERS:
        shutil.rmtree(FOLDERS.pop(), ignore_errors=True)


def in_file(name, text):
    FOLDERS.append(tempfile.mkdtemp(prefix="skf-demo-"))
    path = os.path.join(FOLDERS[-1], name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def snapshots(it):
    """The answer of skillfish-snapshots-read on a machine three weeks old."""
    def ago(hours):
        return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - hours * 3600))

    def night(days):
        return time.strftime("%Y-%m-%d 03:00:12", time.localtime(time.time() + days * 86400))
    lines = [("SPAZIO", 412 * GB, 931 * GB), ("DISCO", 412 * GB, 519 * GB, 498 * GB),
             ("SNAP", 1, ago(21 * 24), "single", "", "SkillFishOS - clean install"),
             ("SNAP", 14, ago(9 * 24), "pre", "", "apt"), ("SNAP", 15, ago(9 * 24 - .1), "post", 14, "apt"),
             ("SNAP", 18, ago(52), "single", "", "prima di provare un mod" if it else "before trying a mod"),
             ("SNAP", 19, ago(3), "pre", "", "apt"), ("SNAP", 20, ago(2.9), "post", 19, "apt")]
    for job in ("verifica", "spazio", "trim"):
        lines.append(("LAVORO", job, "settimana", "03:00", "enabled", night(4), night(-3), "success"))
    lines.append(("LAVORO", "deframmenta", "mai", "", "disabled", "", "", "success"))
    lines.append(("VERIFICA", night(-3), "0:01:29", "no errors found", "finished"))
    return "\n".join("\t".join(str(x) for x in line) for line in lines)


def studio(it):
    """The answers of Unsloth Studio, by address."""
    reply = ("Una scheda madre che era nata per minare criptovalute: ha dentro lo stesso processore grafico di una "
             "console, 16 GB di memoria velocissima, e con SkillFishOS diventa un PC da gioco."
             if it else
             "A motherboard born to mine cryptocurrency: it carries the graphics of a console, 16 GB of very fast "
             "memory, and with SkillFishOS it becomes a gaming PC.")
    answers = {
        "/api/auth/status": {"default_username": "unsloth", "requires_password_change": False},
        "/api/studio/update-status": {"current_version": "2026.12.3", "update_available": False},
        "/api/llama/backend": {"backend": "vulkan", "installed_tag": "b7611"},
        "/v1/models": {"data": [{"id": m, "loaded": i == 0} for i, m in enumerate(MODELS)]},
        "/api/hub/cached-gguf": {"cached": [{"repo_id": m, "size_bytes": int(g * GB)} for m, g in MODELS.items()]},
        "/v1/chat/completions": {"choices": [{"message": {"content": reply}}], "usage": {"completion_tokens": 62}},
    }

    def ask(path, dati=None, key=None, t=8, metodo=None):
        if path == "/v1/chat/completions":
            time.sleep(2)
        return answers.get(path.split("?")[0])
    return ask


def engine_on(real):
    def sh(cmd, *a, **k):
        return (0, "active\nenabled\n", "") if "is-active" in cmd else real(cmd, *a, **k)
    return sh


def cluster():
    def board(name, here, used, load, watts, clock, temp):
        return {"nome": name, "ip": "192.168.1.%d" % (50 if here else 51), "locale": here, "nodo": True, "carico": load,
                "watt": watts, "clock": clock, "temp": temp, "vram_totale": GB // 2, "vram_usata": GB // 3,
                "gtt_totale": int(14.5 * GB), "gtt_usata": int(used * GB)}
    boards = [board("skillfish", True, 9.6, 97, 118, 1650, 68), board("skillfish-2", False, 3.1, 0, 36, 350, 44)]
    return in_file("cluster.json", json.dumps({
        "schede": boards, "aggiornato": time.time() + 3600, "memoria_totale": 30 * GB, "memoria_usata": int(13.4 * GB),
        "watt_totali": 154}))


def freefg(it):
    fits = "si installa" if it else "can be installed"
    games = [{"nome": n, "store": s, "exe": "/games/x.exe", "dentro": inside, "blocca": stop, "breve": why}
             for n, s, inside, stop, why in (
                 ("Cyberpunk 2077", "steam", True, None, "DLSS, FSR, XeSS"), ("The Witcher 3", "steam", False, None, fits),
                 ("Control", "heroic", False, None, fits),
                 ("Counter-Strike 2", "steam", False, "anticheat", "anti-cheat"))]

    def ask(*args, **_k):
        return {"ok": True, "scaricato": True, "versione": "1.4.0"} if args[0] == "stato" else {"ok": True, "giochi": games}
    return ask


def gddr6():
    """(file of the readings, state of the reader): eight chips under a game."""
    words = " ".join(str((c + 40) // 2) for c in (72, 74, 78, 76, 70, 68, 74, 80))
    return in_file("memory", "BC250_MEMORY_V1\n0\nok\n%s\n\n" % words), {"attiva": True, "da": 312}


UPDATES = [("apt", "skillfish-base", "26.12.7", "26.12.8", ""), ("apt", "skillfish-control-center", "26.12.7", "26.12.8", ""),
           ("apt", "skillfish-mesa-gfx1013", "26.12.5", "26.12.8", ""), ("apt", "firefox", "146.0-1", "146.0.1-1", ""),
           ("apt", "vlc", "3.0.21-10", "3.0.22-1", ""), ("flatpak", "com.valvesoftware.Steam (stable)", "", "1.0.0.85", ""),
           ("flatpak", "com.heroicgameslauncher.hgl (stable)", "", "2.19.1", "")]
