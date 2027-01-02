#!/usr/bin/env python3
"""The Debian packages that have a newer version, for the Hub, its timer and the web panel.

    python3 apt_updates.py          one a line: name, version here, new version

Not with "apt-get -s": the simulation goes through every known package once for each one it
installs. With 400 updates on a BC-250 that is 21 seconds of a full core against 2 (every
hour, by the timer, in the middle of a game too), and with a thousand it went over our
timeout, which looks like "nothing to update". Here apt makes its plan, writes it down and
is answered no.
"""
import os
import re
import subprocess
import sys

# ⚠️ Assume-Yes comes back to false here: apt looks at it before --assume-no, and with "true"
# in the settings of the machine this question would install everything.
ASK = ["apt-get", "-o", "Debug::NoLocking=1", "-o", "APT::Get::Assume-Yes=false", "-o", "APT::Get::force-yes=false",
       "--assume-no", "-V", "full-upgrade"]
SECTIONS = ("The following packages will be upgraded:", "The following packages will be DOWNGRADED:")
ROW = re.compile(r"^\s+(\S+) \((\S+) => (\S+)\)$")


def parse(text):
    """[(name, version here, new version)] out of what apt writes."""
    found, inside = [], False
    for line in text.splitlines():
        if not line.startswith(" "):
            inside = line.strip() in SECTIONS
            continue
        row = ROW.match(line.rstrip()) if inside else None
        if row:
            found.append(row.groups())
    return sorted(set(found))


def updates(timeout=120):
    """What a full upgrade would bring. RuntimeError with the words of apt if it cannot say."""
    p = subprocess.run(ASK, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, LC_ALL="C", DEBIAN_FRONTEND="noninteractive"))
    found = parse(p.stdout)
    if not found and p.returncode not in (0, 1):
        raise RuntimeError((p.stderr.strip().splitlines() or ["apt-get: %d" % p.returncode])[-1])
    return found


if __name__ == "__main__":
    try:
        for row in updates():
            print("\t".join(row))
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
