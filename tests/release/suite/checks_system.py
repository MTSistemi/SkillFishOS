"""The installed system as a whole: packages, dpkg and apt, systemd units,
AppStream cards and menu entries."""
import glob
import json
import os
import pwd
import re
import shutil
import tempfile
import time
import wave

import coverage
from common import Skip, check, files_of, our_packages, read_text, sh

# Packages that carry an upstream version rather than ours (YY.MM.N).
UPSTREAM_VERSIONED = ("skillfish-vkpeak", "skillfish-mesa-gfx1013", "skillfish-vaapi-encoder",
                      "skillfish-vf-governor", "skillfishos-kernel")


def t_versions(ctx):
    pk = our_packages()
    check(pk, "no SkillFishOS package installed")
    ours = {p: v for p, v in pk.items() if not p.startswith(UPSTREAM_VERSIONED)
            and re.fullmatch(r"\d{2}\.\d{2}\.\d+", v)}
    behind = ["%s %s" % (p, v) for p, v in ours.items() if v != ctx.version]
    check(not behind, "not at %s: %s" % (ctx.version, ", ".join(sorted(behind))))
    return "%d packages at %s" % (len(ours), ctx.version)


def t_dpkg_audit(ctx):
    rc, out, err = sh("dpkg --audit", 60)
    check(not out.strip(), "dpkg --audit reports:\n" + out[:1000])
    return "clean"


def t_apt_check(ctx):
    rc, out, err = sh("apt-get check -q", 120)
    check(rc == 0, "apt-get check failed: " + (err or out)[-600:])
    return "ok"


def t_guard(ctx):
    pk = our_packages()
    check("skillfish-desktop-guard" in pk, "skillfish-desktop-guard is not installed (issue #87)")
    rc, out, _ = sh("dpkg-query -W -f='${Protected}' skillfish-desktop-guard", 10)
    check(out.strip() == "yes", "skillfish-desktop-guard is not Protected")
    return "installed and protected"


def t_files_intact(ctx):
    """dpkg -V: a file of ours that differs from the package is either a
    conffile the user may change, or something that should not happen."""
    bad = []
    for p in our_packages():
        rc, out, _ = sh("dpkg -V %s" % p, 120)
        for line in out.splitlines():
            # "??5??????   /usr/..." or "??5?????? c /etc/..." (c = conffile)
            if len(line) > 11 and line[9:12].strip() == "c":
                continue
            if line.strip():
                bad.append("%s: %s" % (p, line.strip()))
    check(not bad, "files that differ from their package:\n" + "\n".join(bad[:40]))
    return "all files match their packages"


def _our_units():
    units = set()
    for p in our_packages():
        for f in files_of(p):
            if re.search(r"/systemd/(system|user)/[^/]+\.(service|timer|path|socket|mount)$", f) \
                    and "/systemd/user/" not in f:
                units.add(os.path.basename(f))
    return sorted(units)


def t_units(ctx):
    """None of our units failed, and every enabled service whose conditions
    hold is running (oneshots count if they exited cleanly)."""
    units = _our_units()
    check(units, "no systemd units found in our packages")
    failed, dead = [], []
    for u in units:
        rc, out, _ = sh("systemctl show %s -p LoadState -p ActiveState -p SubState -p UnitFileState "
                        "-p Type -p ConditionResult -p Result -p RemainAfterExit" % u, 20)
        st = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
        if st.get("LoadState") != "loaded":
            continue
        if st.get("ActiveState") == "failed":
            failed.append("%s (%s)" % (u, st.get("Result")))
            continue
        # A service that chose to exit with success is fine: skillfish-unsloth
        # does exactly that on a machine without Unsloth, on purpose.
        if u.endswith(".service") and st.get("UnitFileState") == "enabled" \
                and st.get("ConditionResult") != "no" and st.get("Type") != "oneshot" \
                and st.get("ActiveState") not in ("active", "activating", "reloading") \
                and st.get("Result") != "success":
            dead.append("%s (%s/%s)" % (u, st.get("ActiveState"), st.get("SubState")))
    check(not failed, "failed units: " + ", ".join(failed))
    check(not dead, "enabled but not running: " + ", ".join(dead))
    return "%d units, none failed" % len(units)


GUARD = re.compile(r"^if \[ -d /run/systemd/system \]")
# sf_enable is the function of scripts/deb-snippets/enable-units.sh
ENABLE = re.compile(r"\b(systemctl( --global)?|deb-systemd-helper) (--\S+ )*enable\b|^sf_enable\b(?!\()")


def _enables_outside_guard(script):
    """Unit names a maintainer script enables where a chroot would too.

    Enabling only writes symlinks and works without a running systemd;
    `[ -d /run/systemd/system ]` is false in the ISO chroot, so an enable
    written inside that test never reaches an image (issue #98)."""
    unit = r"[\w@.-]+\.(?:service|timer|path|socket)"
    found, stack, loop = set(), [], []
    for raw in script.replace("\\\n", " ").splitlines():
        s = raw.strip()
        if s.startswith("#"):
            continue
        one_line = s.startswith("if ") and re.search(r"\bfi\s*$", s)
        if s.startswith("if ") and not one_line:
            stack.append(bool(GUARD.match(s)))
        elif s == "fi" or s.startswith("fi "):
            if stack:
                stack.pop()
        if s.startswith("for "):
            # `for u in a.service b.service; do systemctl enable "$u"; done`
            loop = re.findall(unit, s)
        elif s.startswith("done"):
            loop = []
        if ENABLE.search(s) and not any(stack) and not (one_line and GUARD.match(s)):
            found.update(re.findall(unit, s))
            if '"$' in s or " $" in s:
                found.update(loop)
    return found


def t_units_enabled_by_package(ctx):
    """Every unit we ship with an [Install] section is enabled by its package
    in a way that also works when the ISO is built, or coverage.py says who
    turns it on. The live check (systemctl is-enabled) could not catch #98:
    on both test machines the CU unit had been enabled by hand long ago."""
    bad, n = [], 0
    for p in sorted(our_packages()):
        script = ""
        for name in (p, p + ":amd64"):
            f = "/var/lib/dpkg/info/%s.postinst" % name
            if os.path.exists(f):
                script = read_text(f)
        enabled = _enables_outside_guard(script)
        for f in files_of(p):
            if not re.search(r"/systemd/system/[^/]+\.(service|timer|path|socket)$", f) or not os.path.isfile(f):
                continue
            if not re.search(r"^\[Install\]", read_text(f), re.M):
                continue
            u = os.path.basename(f)
            n += 1
            if u in coverage.UNITS_ON_DEMAND or u in enabled:
                continue
            bad.append("%s (%s)" % (u, p))
    check(not bad, "shipped with [Install] but not enabled by the package outside "
                   "`if [ -d /run/systemd/system ]` (an ISO would ship them off), and not "
                   "listed in coverage.UNITS_ON_DEMAND:\n  " + "\n  ".join(bad))
    return "%d units: each enabled by its package, or on demand for a stated reason" % n


def t_metainfo(ctx):
    if not os.path.exists("/usr/bin/appstreamcli"):
        raise Skip("appstreamcli not installed")
    bad, n = [], 0
    for p in our_packages():
        for f in files_of(p):
            if f.endswith(".metainfo.xml") and os.path.isfile(f):
                n += 1
                rc, out, err = sh("appstreamcli validate --no-net --pedantic=no %s" % f, 60)
                if rc != 0:
                    bad.append("%s: %s" % (f, (out + err).strip()[-300:]))
    check(not bad, "\n".join(bad))
    return "%d AppStream cards valid" % n


def t_desktop_entries(ctx):
    """Every menu entry we ship points at a program that exists."""
    bad, n = [], 0
    for p in our_packages():
        for f in files_of(p):
            if f.endswith(".desktop") and os.path.isfile(f):
                n += 1
                for line in read_text(f).splitlines():
                    if line.startswith(("Exec=", "TryExec=")):
                        prog = line.split("=", 1)[1].strip().split()[0] if line.split("=", 1)[1].strip() else ""
                        prog = prog.strip('"')
                        if prog.startswith("/"):
                            if not os.path.exists(prog):
                                bad.append("%s: %s" % (f, prog))
                        elif prog and sh("command -v %s" % prog, 10)[0] != 0:
                            bad.append("%s: %s not in PATH" % (f, prog))
    check(not bad, "menu entries pointing nowhere:\n" + "\n".join(bad))
    return "%d menu entries point at real programs" % n


def t_update_removes_nothing(ctx):
    """What the Hub would do next must not remove the desktop (issue #87)."""
    rc, out, err = sh("apt-get -s -o Debug::NoLocking=1 full-upgrade", 300)
    removed = re.findall(r"^Remv (\S+)", out, re.M)
    desk = [p for p in removed if re.match(r"(plasma-|kwin|sddm|dolphin|konsole|systemsettings|skillfish-)", p)]
    check(not desk, "a full-upgrade now would remove: " + ", ".join(desk))
    return "a full-upgrade would remove %d packages, none of the desktop or ours" % len(removed)


def t_all_cpus_online(ctx):
    """Nothing left switched off: by the user before the check, or by a test
    that did not put it back (a core stayed off on the x64 VM after the #93
    tests of 21/09, and every later count was off by one)."""
    rc, on, _ = sh("nproc", 10)
    rc, total, _ = sh("nproc --all", 10)
    check(on.strip() == total.strip(), "%s of %s CPUs online" % (on.strip(), total.strip()))
    return "%s of %s CPUs online" % (on.strip(), total.strip())


def t_no_sleep_on_bc250(ctx):
    """An AMD BC-250 does not wake up from s2idle, and Plasma suspends an idle
    desktop after 15 minutes: logind must say no on the board (discussion #100).
    On any other machine sleep stays as Debian ships it."""
    rc, out, _ = sh("busctl call org.freedesktop.login1 /org/freedesktop/login1 "
                    "org.freedesktop.login1.Manager CanSuspend", 15)
    answer = out.split()[-1].strip('"') if out.split() else "?"
    if ctx.kind == "bc250":
        check(answer in ("na", "no"), "logind CanSuspend=%s on a BC-250" % answer)
        return "CanSuspend=%s" % answer
    check(not os.path.exists("/run/systemd/sleep.conf.d/10-skillfish-bc250-no-sleep.conf"),
          "sleep switched off on a machine that is not a BC-250")
    return "not a BC-250, sleep left alone (CanSuspend=%s)" % answer


PANIC = {"kernel.panic": "10", "kernel.panic_on_oops": "1",
         "kernel.softlockup_panic": "1", "kernel.hardlockup_panic": "1"}


def _show(unit, *props):
    rc, out, _ = sh("systemctl show %s %s" % (unit, " ".join("-p " + p for p in props)), 15)
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)


def t_hang_reboot(ctx):
    """On the BC-250 a GPU/PCIe hang leaves PID 1 alive, so the hardware
    watchdog alone never resets the board: the disk heartbeat must be running
    and the panic values set. Elsewhere neither may touch the machine."""
    hb = _show("skillfish-heartbeat.service", "ActiveState", "ConditionResult",
               "WatchdogUSec", "FailureAction")
    pn = _show("skillfish-panic.service", "ActiveState", "ConditionResult")
    if ctx.kind == "bc250":
        check(hb.get("ActiveState") == "active", "skillfish-heartbeat is %s" % hb.get("ActiveState"))
        check(hb.get("FailureAction") == "reboot-immediate",
              "skillfish-heartbeat FailureAction=%s" % hb.get("FailureAction"))
        # OnSuccess/failure split: only a missed beat may reboot, never a missing
        # python or a killed process. systemd prints the statuses it accepts.
        ok = _show("skillfish-heartbeat.service", "Type", "SuccessExitStatus")
        check(ok.get("Type") == "simple" and "KILL" in ok.get("SuccessExitStatus", "").split(),
              "a heartbeat that merely stops would reboot the board: %s" % ok)
        check(hb.get("WatchdogUSec") == "3min", "skillfish-heartbeat WatchdogUSec=%s" % hb.get("WatchdogUSec"))
        check(pn.get("ActiveState") == "active", "skillfish-panic is %s" % pn.get("ActiveState"))
        values = {k: read_text("/proc/sys/" + k.replace(".", "/")).strip() for k in PANIC}
        wrong = ["%s=%s" % (k, v) for k, v in values.items() if v != PANIC[k]]
        check(not wrong, "panic values not set: " + ", ".join(wrong))
        return "heartbeat active (watchdog 3min, reboot-immediate), panic values set"
    check(hb.get("ConditionResult") == "no" and hb.get("ActiveState") != "active",
          "skillfish-heartbeat runs on a machine that is not a BC-250")
    check(pn.get("ConditionResult") == "no" and pn.get("ActiveState") != "active",
          "skillfish-panic ran on a machine that is not a BC-250")
    return "not a BC-250: heartbeat and panic units skipped by their condition"


def t_gpu_recovery(ctx):
    """amdgpu.gpu_recovery=0 turns a GPU hang the driver would clear into a
    power cycle (decided 02/09/2026); third-party compute recipes keep bringing
    it back through /etc/modprobe.d."""
    f = "/sys/module/amdgpu/parameters/gpu_recovery"
    if not os.path.exists(f):
        raise Skip("amdgpu is not loaded here")
    v = read_text(f).strip()
    check(v != "0", "amdgpu gpu_recovery=0: a GPU hang will need a power cycle")
    return "gpu_recovery=%s" % v


def t_governor_reload(ctx):
    """The GPU floor (freq_min) changes with `systemctl reload`: a restart is a
    release, a park and a new start, and bc250-dev hung in that sequence on
    13/12/2026 while the AI cluster script moved the floor."""
    s = _show("skillfish-vf-governor.service", "LoadState", "CanReload")
    if s.get("LoadState") != "loaded":
        raise Skip("skillfish-vf-governor is not installed here")
    check(s.get("CanReload") == "yes", "skillfish-vf-governor cannot reload: the floor needs a restart")
    return "skillfish-vf-governor reloads (SIGHUP) without a restart"


def t_flatpak_one_mesa(ctx):
    """Steam and Heroic must not see our whole Mesa on LD_LIBRARY_PATH: inside
    SteamRT our libgbm met the runtime's dri_gbm.so, and with two different
    versions Steam crashed at login (issue #151). They get flatpak-lib, which
    holds what RADV needs from outside the runtime and nothing of Mesa."""
    libs = "/opt/skillfish-gfx1013/flatpak-lib"
    if not os.path.exists("/opt/skillfish-gfx1013/lib/x86_64-linux-gnu/libvulkan_radeon.so"):
        raise Skip("skillfish-mesa-gfx1013 is not installed here")
    names = os.listdir(libs) if os.path.isdir(libs) else []
    # up to 26.12.7 RADV needed this library, which the runtime lacks
    with open("/opt/skillfish-gfx1013/lib/x86_64-linux-gnu/libvulkan_radeon.so", "rb") as f:
        needed = b"libdisplay-info.so" in f.read()
    check(not needed or any(n.startswith("libdisplay-info.so.") for n in names),
          "%s has no libdisplay-info: RADV would not load in the flatpaks" % libs)
    extra = [n for n in names if not n.startswith("libdisplay-info.so.")]
    check(not extra, "unexpected files in %s: %s" % (libs, ", ".join(extra)))
    dirs = ["/var/lib/flatpak/overrides"] + glob.glob("/home/*/.local/share/flatpak/overrides")
    bad = []
    for d in dirs:
        for app in ("com.valvesoftware.Steam", "com.heroicgameslauncher.hgl"):
            f = os.path.join(d, app)
            if os.path.isfile(f):
                bad += [f for l in read_text(f).splitlines()
                        if l.startswith("LD_LIBRARY_PATH=") and "/opt/skillfish-gfx1013/lib/" in l]
    check(not bad, "our whole Mesa is on LD_LIBRARY_PATH in: " + ", ".join(bad))
    return "flatpaks see %s of ours" % (", ".join(names) or "no library")


def t_kernel_package(ctx):
    """skillfishos-kernel is what apt upgrades to bring a newer kernel; a system
    with a kernel and without it never gets one (issue #103)."""
    rc, out, _ = sh("dpkg-query -W -f='${Status} ${Version}' skillfishos-kernel", 15)
    check(rc == 0 and " ok installed" in out,
          "skillfishos-kernel is not installed: the Hub will never offer a newer kernel")
    rc, rec, _ = sh("dpkg-query -W -f='${Recommends}' skillfish-base", 15)
    check("skillfishos-kernel" in rec, "skillfish-base no longer recommends skillfishos-kernel")
    return "skillfishos-kernel %s, recommended by skillfish-base" % out.split()[-1]


def t_snapper_boot_order(ctx):
    """snapper-boot waits for skillfish-firstboot-snapshots, which may restart
    snapperd at boot: run together, snapper-boot failed with DBus NoReply."""
    rc, out, _ = sh("systemctl show snapper-boot.service -p LoadState -p After", 15)
    if "LoadState=loaded" not in out:
        raise Skip("snapper-boot.service is not installed here")
    check("skillfish-firstboot-snapshots.service" in out,
          "snapper-boot.service is not ordered after skillfish-firstboot-snapshots.service")
    rc, state, _ = sh("systemctl is-failed snapper-boot.service", 15)
    check(state.strip() != "failed", "snapper-boot.service failed on this boot")
    return "ordered after skillfish-firstboot-snapshots, %s" % state.strip()


def t_snapshots(ctx):
    """The limit snapperd really applies (it once kept its own idea of it after
    the file had changed), no snapshot at every start, and a GRUB menu that
    offers only restore points that still exist."""
    if not os.path.exists("/etc/snapper/configs/root"):
        raise Skip("no snapper configuration: / is not btrfs")
    on_disk = dict(re.findall(r'^(NUMBER_LIMIT\w*)="?([^"\n]*)', read_text("/etc/snapper/configs/root"), re.M))
    rc, out, err = sh("snapper -c root --jsonout get-config", 60)
    check(rc == 0, "snapper get-config: " + (err or out)[-300:])
    live = json.loads(out)
    live = live.get("root", live)
    wrong = ["%s: file %s, snapperd %s" % (k, v, live.get(k)) for k, v in on_disk.items() if live.get(k) != v]
    check(not wrong, "snapperd does not apply the file: " + "; ".join(wrong))
    # the user may switch it back on: worth a word, not a failure
    rc, state, _ = sh("systemctl is-enabled snapper-boot.timer", 15)
    every_start = ", one more at every start" if state.strip() == "enabled" else ""
    menu = "/boot/grub/grub-btrfs.cfg"
    offered = set(re.findall(r"\.snapshots/(\d+)/snapshot", read_text(menu))) if os.path.exists(menu) else set()
    there = {n for n in os.listdir("/.snapshots") if n.isdigit()} if os.path.isdir("/.snapshots") else set()
    check(offered <= there, "the boot menu offers restore points that are gone: "
          + ", ".join(sorted(offered - there, key=int)))
    return "limit %s (important %s), %d in the boot menu, all there%s" % (
        live.get("NUMBER_LIMIT"), live.get("NUMBER_LIMIT_IMPORTANT"), len(offered), every_start)


def t_gpu_checker(ctx):
    """The calibration trusts skillfish-gpu-verify: one light round must come out
    right. Exit 2 means it was not carried out (no OpenCL), which the calibration
    must be able to tell from a wrong result."""
    if ctx.kind != "bc250":
        raise Skip("the calibration is offered on the BC-250 only")
    if not os.path.exists("/usr/local/bin/skillfish-gpu-verify"):
        raise Skip("skillfish-tuner is not installed here")
    rc, out, err = sh("/usr/local/bin/skillfish-gpu-verify compute 1 262144 200", 60,
                      env={"RUSTICL_ENABLE": "radeonsi"})
    if rc == 2:
        raise Skip("no OpenCL for the checker: " + (err or out).strip()[-200:])
    check(rc == 0, "skillfish-gpu-verify exit %s: %s" % (rc, (out + err).strip()[-300:]))
    return "one round of compute, results right"


DOLBY_PCM = "/proc/asound/Generic/pcm3p/sub0/status"
DOLBY_MAX_DELAY = 7000      # frames at 48 kHz, 146 ms


def _dolby_delay(seconds):
    """Highest delay, in frames, of the Dolby output over this time."""
    top, end = 0, time.monotonic() + seconds
    while time.monotonic() < end:
        m = re.search(r"^delay\s*:\s*(\d+)", read_text(DOLBY_PCM), re.M)
        top = max(top, int(m.group(1)) if m else 0)
        time.sleep(0.05)
    return top


def t_dolby_delay(ctx):
    """Up to 26.12.7 every sound that started left some 1500 more frames waiting
    in the Dolby output: after nine of them the audio came 337 ms late, and never
    caught up (measured 01/01/2027: 14907-16180 frames, 1088-2514 corrected, 5512
    at most in a game). Nine short silences play here, so nobody hears them."""
    if "skillfish-audio-dolby" not in our_packages():
        raise Skip("skillfish-audio-dolby is not installed here")
    runs = [d for d in glob.glob("/run/user/[0-9]*/pipewire-0") if not d.startswith("/run/user/0/")]
    for sock in runs:
        home = os.path.dirname(sock)
        user = pwd.getpwuid(os.stat(home).st_uid).pw_name
        as_user = "runuser -u %s -- env XDG_RUNTIME_DIR=%s " % (user, home)
        rc, out, _ = sh(as_user + "wpctl inspect @DEFAULT_AUDIO_SINK@", 15)
        if rc == 0 and 'node.name = "bc250_ac3"' in out:
            break
    else:
        raise Skip("Dolby Digital is not the output in use")
    if not os.path.exists(DOLBY_PCM) or "RUNNING" not in read_text(DOLBY_PCM):
        raise Skip("the Dolby output is not open: no screen or receiver with audio")
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        with wave.open(f, "wb") as w:
            w.setparams((2, 2, 48000, 0, "NONE", ""))
            w.writeframes(bytes(4 * 48000))
        f.flush()
        shutil.chown(f.name, user)
        before = _dolby_delay(0.4)
        for _ in range(9):
            rc, _, err = sh(as_user + "timeout 0.8 pw-play --latency=8192 " + f.name, 15)
            check(rc in (0, 124), "pw-play exit %d: %s" % (rc, err.strip()[-300:]))
            time.sleep(0.5)
    after = _dolby_delay(0.8)
    check(after <= DOLBY_MAX_DELAY, "the delay grows at every sound: %d frames before, %d (%d ms) after nine"
          % (before, after, after // 48))
    return "%d ms before, %d ms after nine sounds" % (before // 48, after // 48)


def run(ctx):
    ctx.run("CPUs: all online before the check", t_all_cpus_online, ctx)
    ctx.run("packages: all at the release version", t_versions, ctx)
    ctx.run("dpkg: audit clean", t_dpkg_audit, ctx)
    ctx.run("apt: dependencies consistent", t_apt_check, ctx)
    ctx.run("desktop guard installed and protected", t_guard, ctx)
    ctx.run("packages: files intact (dpkg -V)", t_files_intact, ctx)
    ctx.run("systemd: our units healthy", t_units, ctx)
    ctx.run("systemd: units enabled by their package, ISO included", t_units_enabled_by_package, ctx)
    ctx.run("sleep: off on the BC-250, untouched elsewhere", t_no_sleep_on_bc250, ctx)
    ctx.run("snapper-boot waits for the first-boot snapshot setup", t_snapper_boot_order, ctx)
    ctx.run("snapshots: limits applied, boot menu without dead entries", t_snapshots, ctx)
    ctx.run("GPU checker: one light round", t_gpu_checker, ctx)
    ctx.run("hangs: disk heartbeat and panic reboot on the BC-250 only", t_hang_reboot, ctx)
    ctx.run("amdgpu: GPU recovery not switched off", t_gpu_recovery, ctx)
    ctx.run("V/F governor: floor changes by reload, not restart", t_governor_reload, ctx)
    ctx.run("flatpaks: only one Mesa inside Steam and Heroic", t_flatpak_one_mesa, ctx)
    ctx.run("Dolby Digital: the delay does not grow", t_dolby_delay, ctx)
    ctx.run("kernel: the package that brings new kernels is installed", t_kernel_package, ctx)
    ctx.run("AppStream cards valid", t_metainfo, ctx)
    ctx.run("menu entries point at real programs", t_desktop_entries, ctx)
    ctx.run("next update removes nothing of the desktop", t_update_removes_nothing, ctx)
