# -*- coding: utf-8 -*-
"""Whose Unsloth Studio is it: one answer for every tool of ours.

Studio, its engine and its models live in the home of one user. The service, the
engine alone, the Control Center and the Remote Manager each had their own way of
choosing that user, and on a machine with two of them AI mode could start with the
models of somebody else, and a password reset could change the wrong one.

    python3 /usr/share/skillfish/studio_user.py     prints the name, or nothing

In this order, and only among those who do have ~/.unsloth:
  1. the user of the Remote Manager (/etc/skillfish/dashboard.json);
  2. the last one Studio was started for;
  3. the one sitting at the machine;
  4. the first one.
The second comes before the third because in AI mode nobody is sitting there.
"""
import json
import os
import pwd
import re
import subprocess

DASHBOARD = "/etc/skillfish/dashboard.json"
# Written by skillfish-unsloth, as root, each time it starts Studio.
LAST = "/var/lib/skillfish/unsloth-user"
SETTINGS = "/etc/default/skillfish-unsloth"


def _has_studio(name):
    try:
        p = pwd.getpwnam(name)
    except (KeyError, TypeError):
        return False
    return 1000 <= p.pw_uid < 65534 and os.path.isdir(os.path.join(p.pw_dir, ".unsloth"))


def _candidates():
    try:
        with open(DASHBOARD, encoding="utf-8") as f:
            yield json.load(f).get("user", "")
    except (OSError, ValueError, AttributeError):
        # no Remote Manager, or a file that is not readable: the next one
        pass
    try:
        with open(LAST, encoding="utf-8") as f:
            yield f.read().strip()
    except (OSError, ValueError):
        # Studio never started here
        pass
    try:
        out = subprocess.run(["loginctl", "list-sessions", "--no-legend"],
                             capture_output=True, text=True, timeout=5).stdout
        for line in out.splitlines():
            if len(line.split()) > 2:
                yield line.split()[2]
    except (OSError, subprocess.SubprocessError):
        # no logind to ask
        pass
    for p in pwd.getpwall():
        yield p.pw_name


def find():
    """The name of the user, "" when nobody has Studio."""
    for name in _candidates():
        if name and _has_studio(name):
            return name
    return ""


def port():
    """Where Studio answers: 8888, or UNSLOTH_PORT of the settings of the service."""
    try:
        with open(SETTINGS, encoding="utf-8", errors="replace") as f:
            found = re.findall(r"^\s*UNSLOTH_PORT=[\"']?(\d{1,5})[\"']?\s*$", f.read(), re.M)
    except OSError:
        found = []
    return int(found[-1]) if found and 0 < int(found[-1]) < 65536 else 8888


def listener_uid(number):
    """The account whose program answers on that port of this machine, or None."""
    found = {}
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(name) as f:
                rows = f.read().splitlines()[1:]
        except OSError:
            continue                            # no IPv6 here
        for row in rows:
            c = row.split()
            addr, _, p = c[1].rpartition(":")
            if c[3] == "0A" and int(p, 16) == number:
                found[addr] = int(c[7])
    # the exact address wins over "every address", as it does for the kernel
    for addr in ("0100007F", "0000000000000000FFFF00000100007F", "0" * 8, "0" * 32):
        if addr in found:
            return found[addr]
    return None


if __name__ == "__main__":
    print(find())
