"""The release to move to when apt alone cannot bring it: another Debian underneath.

next-release.json says which one, and for each edition where its ISO is, how big it is and
its checksum. It comes with a signed package. The Status page, the Remote Manager and the
notice of the Hub ask here; the download and the move are done by skillfish-install.
"""
import json
import os
import re
import subprocess

FILE = "/usr/share/skillfish/next-release.json"
ROOM = 12 * 10 ** 9          # the new system, next to the present one


def debian():
    try:
        with open("/etc/debian_version", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def edition():
    try:
        return "x64" if subprocess.run(["skillfish-is-bc250"], timeout=10).returncode else "bc250"
    except (OSError, subprocess.TimeoutExpired):
        return "x64"


def offered():
    """{"version", "debian", "urls", "sha256", "size", "name"}, or None: nothing to move to."""
    if os.path.isdir("/run/live/medium"):
        return None
    try:
        with open(FILE, encoding="utf-8") as f:
            data = json.load(f)
        if not data["version"] or re.split(r"[./]", debian())[0] == data["debian"]:
            return None
        iso = data[edition()]
        if not (iso["urls"] and iso["size"] > 0 and re.fullmatch(r"[0-9a-f]{64}", iso["sha256"])
                and all(u.startswith("https://") for u in iso["urls"])):
            return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    name = f"SkillFishOS-{re.sub(r'[^0-9A-Za-z.]', '-', data['version'])}-{edition()}.iso"
    return {"version": data["version"], "debian": data["debian"], "name": name, **iso}
