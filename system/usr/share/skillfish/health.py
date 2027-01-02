# -*- coding: utf-8 -*-
"""What is out of place on this machine, in words.

One list for three readers: the Status page of the Control Center, the System card
of the web panel, and skillfish-report. Each finding is a thing that has already
been the cause of a report: a new kernel that is installed and not running, a disk
that is full, an update interrupted in the middle, a service of ours that failed.

Nothing here needs root, and nothing is changed. A check that cannot be done says
nothing: a false alarm every day is how people learn to ignore the real one.
"""
import os
import re
import subprocess

FREEZE_FLAG = "/run/skillfish-freeze-detected"
DPKG_LOCKS = ("/var/lib/dpkg/lock-frontend", "/var/lib/dpkg/lock")
FULL = 95           # per cent
MANY = 6            # names in one line


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def run(*argv, seconds=10):
    """What a command prints, "" when it is missing, too slow or unhappy."""
    try:
        return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace",
                              timeout=seconds, env=dict(os.environ, LC_ALL="C.UTF-8", SYSTEMD_PAGER="", COLUMNS="160")
                              ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def is_bc250():
    return "AMD BC-250" in read("/proc/cpuinfo")


def numbers(release):
    return [int(x) for x in re.findall(r"\d+", release.split("-")[0])]


def our_kernels():
    """The releases of our kernels that are installed, packages removed and not purged left out."""
    found = []
    for line in run("dpkg-query", "-W", "-f", "${db:Status-Status} ${Package}\n", "linux-image-*").splitlines():
        status, _, name = line.partition(" ")
        if status == "installed" and re.match(r"linux-image-\d.*skillfishos", name):
            found.append(name[len("linux-image-"):])
    return found


def chosen(running, newest):
    """Whether the kernel in use was picked by hand when the newer one was already
    there: then it is a choice. Picked before, it is an old choice that keeps every
    later update from being used, and who made it has usually forgotten."""
    path = "/etc/default/grub"
    entry = re.findall(r"^GRUB_DEFAULT=(.*)", read(path), re.M)[-1:]
    if entry and entry[0].strip("\"'") == "saved":
        path = "/boot/grub/grubenv"
        entry = re.findall(r"^saved_entry=(.*)", read(path), re.M)
    if not entry or "gnulinux-%s-" % running not in entry[0]:
        return False
    try:
        return os.stat(path).st_mtime > os.stat("/var/lib/dpkg/info/linux-image-%s.list" % newest).st_mtime
    except OSError:
        return False


def updating():
    """Somebody is installing packages right now: half installed is then normal."""
    held = set()
    for line in read("/proc/locks").splitlines():
        m = re.search(r"\s[0-9a-f]+:[0-9a-f]+:(\d+)\s", line)
        if m:
            held.add(int(m.group(1)))
    for path in DPKG_LOCKS:
        try:
            if os.stat(path).st_ino in held:
                return True
        except OSError:
            # no such file on this system: nobody holds it
            pass
    return False


def finding(name, it, en, *values, page="", user=True):
    """page: where in the Control Center it can be dealt with. user=False: only
    for the report, because for who uses the machine it is a choice or is said
    elsewhere."""
    return {"id": name, "it": it, "en": en, "values": [str(v) for v in values], "page": page, "user": user}


def findings():
    out = []
    running, ours = os.uname().release, our_kernels()
    newest = max(ours, key=numbers, default="")
    if "skillfishos" not in running:
        out.append(finding("other-kernel", "Il kernel in uso non è uno dei nostri: %s.",
                           "The kernel in use is not one of ours: %s.", running, page="kernel", user=False))
    elif newest and numbers(newest) > numbers(running):
        out.append(finding("newer-kernel", "Il kernel %s è installato ma la macchina usa ancora il %s: riavvia. Se non cambia, "
                           "sceglilo nella pagina Kernel.",
                           "Kernel %s is installed, but the machine still runs %s: restart it. If that does not change "
                           "it, choose it in the Kernel page.", newest, running, page="kernel",
                           user=not chosen(running, newest)))
    if os.path.exists(FREEZE_FLAG):
        out.append(finding("unclean", "L'ultima volta la macchina è andata giù da sola.",
                           "The last time the machine went down by itself.", user=False))
    failed = [x.split()[0] for x in run("systemctl", "--failed", "--no-legend", "--plain").splitlines() if x.split()]
    if is_bc250():
        # it has its own line further down, with the page where it is dealt with
        failed = [x for x in failed if x != "skillfish-vf-governor.service"]
    mine = [x for x in failed if x.startswith(("skillfish", "bc250"))]
    others = [x for x in failed if x not in mine]
    if mine:
        out.append(finding("service", "Un servizio di SkillFishOS si è fermato per un errore: %s.",
                           "A service of SkillFishOS stopped with an error: %s.", ", ".join(mine)))
    if others:
        out.append(finding("other-service", "Altri servizi fermi per un errore: %s.",
                           "Other services that stopped with an error: %s.", ", ".join(others), user=False))
    out += disks() + memory()
    if not updating() and run("dpkg", "--audit"):
        out.append(finding("halfway", "Un aggiornamento è rimasto a metà. Finiscilo nel Hub, alla voce Aggiornamenti, oppure da un terminale con: %s",
                           "An update was left halfway. Finish it in the Hub, under Updates, or from a terminal with: %s",
                           "sudo dpkg --configure -a"))
    # our kernels are kept on purpose, so that an update never takes away one that starts
    held = [x for x in run("apt-mark", "showhold").split() if "skillfishos" not in x]
    if held:
        out.append(finding("held", "Pacchetti esclusi dagli aggiornamenti: %s.", "Packages kept back from updates: %s.",
                           ", ".join(held), user=False))
    if is_bc250():
        if run("systemctl", "is-enabled", "skillfish-vf-governor") != "enabled":
            out.append(finding("governor-off", "Il governor della GPU è spento.", "The GPU governor is off.",
                               page="tuner", user=False))
        elif run("systemctl", "is-active", "skillfish-vf-governor") in ("inactive", "failed"):
            out.append(finding("governor-down", "Il governor della GPU dovrebbe essere in funzione e non lo è.",
                               "The GPU governor should be running and is not.", page="tuner"))
    return out


def disks():
    mounts = [line.split() for line in read("/proc/mounts").splitlines()]
    mounts = [(m[1].replace("\\040", " "), m[3].split(",")) for m in mounts if len(m) > 3]
    # a disc, or a program in one file (AppImage): always full, and nobody writes there
    closed = {where for where, how in mounts if "ro" in how}
    out, seen = [], set()
    for line in run("df", "--output=source,pcent,target", "-x", "tmpfs", "-x", "devtmpfs", "-x", "efivarfs", "-x",
                    "overlay", "-x", "squashfs", "-x", "iso9660").splitlines()[1:]:
        source, used, target = (line.split(None, 2) + ["", "", ""])[:3]
        # the subvolumes of a btrfs disk are the same disk
        if source in seen or not used.rstrip("%").isdigit() or target.strip() in closed:
            continue
        seen.add(source)
        if int(used.rstrip("%")) >= FULL:
            out.append(finding("full", "Il disco %s è pieno al %s: giochi e aggiornamenti possono fallire.",
                               "The disk %s is full at %s: games and updates may fail.", target.strip(), used,
                               page="snapshots" if target == "/" else ""))
    if "/" in closed:
        out.append(finding("read-only", "Il disco di sistema è in sola lettura: il file system ha trovato un errore. "
                           "Salva altrove quello che conta prima di riavviare.",
                           "The system disk is read-only: the file system found an error. Save what matters "
                           "somewhere else before restarting."))
    return out


def memory():
    """The memory ran out and the kernel closed programs. A game or a model that
    disappears without a word is asked about everywhere but here. The names are in
    the journal, which not everybody may read; the count is for everybody, and says
    nothing of when. After a day it is old news for who uses the machine, and stays
    in the report."""
    out, count = [], re.search(r"^oom_kill (\d+)", read("/proc/vmstat"), re.M)
    if not count or count.group(1) == "0":
        return out
    lines = run("journalctl", "-k", "-b", "--since", "-24h", "-g", "Out of memory: Killed", "--case-sensitive=yes",
                "-o", "cat", "--no-pager", "-q")
    names = list(dict.fromkeys(re.findall(r"Killed process \d+ \((.*?)\) total-vm", lines)))
    if names:
        out.append(finding("memory", "Nell'ultimo giorno la memoria è finita e il sistema ha chiuso dei programmi: %s.",
                           "In the last day the memory ran out and the system closed programs: %s.",
                           ", ".join(names[:MANY]) + (", …" if len(names) > MANY else "")))
    else:
        out.append(finding("memory-count", "Programmi chiusi perché la memoria era finita, dall'ultimo avvio: %s.",
                           "Programs closed because the memory ran out, since the last start: %s.",
                           count.group(1), user=float((read("/proc/uptime") or "1e9").split()[0]) < 86400))
    return out


def english(f):
    return f["en"] % tuple(f["values"]) if f["values"] else f["en"]
