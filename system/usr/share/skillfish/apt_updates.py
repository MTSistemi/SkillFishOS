#!/usr/bin/env python3
"""The Debian packages that have a newer version, for the Hub, its timer and the web panel.

    python3 apt_updates.py          one a line: name, version here, new version
    python3 apt_updates.py --agreed "a b" -- apt-get ... full-upgrade
                                    runs that command, unless it would also remove a
                                    package that is not among the agreed ones: then it
                                    touches nothing and ends with 75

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
       "--assume-no", "-V"]
SECTIONS = ("The following packages will be upgraded:", "The following packages will be DOWNGRADED:")
ROW = re.compile(r"^\s+(\S+) \((\S+) => (\S+)\)$")
GOING = "The following packages will be REMOVED:"
# the star is for a purge
GONE = re.compile(r"^\s+(\S+?)\*? \(\S+\)$")
NOT_AGREED = 75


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


def parse_removed(text):
    """The names of the packages apt would take away."""
    found, inside = set(), False
    for line in text.splitlines():
        if not line.startswith(" "):
            inside = line.strip() == GOING
            continue
        row = GONE.match(line.rstrip()) if inside else None
        if row:
            found.add(row.group(1))
    return sorted(found)


def plan(what=("full-upgrade",), timeout=120):
    """(updates, packages that go away) of an apt command. RuntimeError with the words
    of apt if it cannot say."""
    p = subprocess.run(ASK + list(what), capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, LC_ALL="C", DEBIAN_FRONTEND="noninteractive"))
    found, gone = parse(p.stdout), parse_removed(p.stdout)
    if not found and not gone and p.returncode not in (0, 1):
        raise RuntimeError((p.stderr.strip().splitlines() or ["apt-get: %d" % p.returncode])[-1])
    return found, gone


def updates(timeout=120):
    """What a full upgrade would bring."""
    return plan(timeout=timeout)[0]


def halfway():
    """Whether an installation was cut short (power, a crash) and is waiting to be finished."""
    try:
        return bool(subprocess.run(["dpkg", "--audit"], capture_output=True, text=True, timeout=60).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def look():
    """Everything the page of the updates has to say: {updates, removed, halfway, error}.

    ⚠️ An empty list is good news only without an error and with nothing halfway: after an
    interrupted update apt answers with an error, and that used to be shown as
    "Everything is up to date", with no button to finish it."""
    said = {"updates": [], "removed": [], "halfway": halfway(), "error": ""}
    try:
        said["updates"], said["removed"] = plan()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        said["error"] = str(error) or type(error).__name__
    return said


def not_agreed(agreed, what):
    """What the command would remove and nobody has been told about, for the question
    before it. Without an answer there is nothing to ask: run_agreed() looks again."""
    try:
        return sorted(set(plan(what)[1]) - set(agreed))
    except (OSError, RuntimeError, subprocess.SubprocessError):
        # after an update cut short apt answers only once that has been repaired
        return []


def run_agreed(agreed, command):
    """Runs the command in the place of this program, or ends with NOT_AGREED.

    The list the person said yes to is of a moment ago, and the package lists have just
    been downloaded again: the plan is made anew and compared."""
    first = next(i for i, word in enumerate(command) if word in ("full-upgrade", "install"))
    try:
        extra = sorted(set(plan(command[first:])[1]) - set(agreed))
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        # without a plan nobody knows what would go away, and the command, which waits
        # longer and for the locks, could still go through
        print("Nothing was changed: %s" % error, flush=True)
        return 100
    if extra:
        print("Nothing was changed: this would also remove %s" % " ".join(extra), flush=True)
        return NOT_AGREED
    os.execvp(command[0], command)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--agreed"]:
        sys.exit(run_agreed(sys.argv[2].split(), sys.argv[4:]))
    try:
        for row in updates():
            print("\t".join(row))
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
