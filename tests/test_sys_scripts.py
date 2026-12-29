"""The system scripts, run for real with fake commands on the PATH.

Their paths are written in full (/etc/fstab, /var/lib/skillfish...), so each test
works on a copy of the script where those paths point into a temporary folder.
"""
import ast
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BIN = ROOT / "system/usr/local/bin"
LIB = ROOT / "system/usr/local/lib/skillfish"
UNITS = ROOT / "system/etc/systemd/system"
pytestmark = pytest.mark.skipif(os.name == "nt", reason="the scripts are for Linux")


def module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


class Box:
    """A folder with fake commands, and scripts whose paths point inside it."""

    def __init__(self, tmp):
        self.tmp, self.bin = tmp, tmp / "bin"
        self.bin.mkdir()
        self.calls = tmp / "calls"
        self.calls.write_text("")

    def fake(self, name, body="exit 0"):
        f = self.bin / name
        f.write_text('#!/bin/bash\necho "%s $*" >> "%s"\n%s\n' % (name, self.calls, body))
        f.chmod(0o755)

    def script(self, source, **paths):
        text = pathlib.Path(source).read_text(encoding="utf-8")
        for old, new in paths.items():
            assert old in text, old
            text = text.replace(old, str(new))
        f = self.tmp / (pathlib.Path(source).name + ".copy")
        f.write_text(text, encoding="utf-8")
        return f

    def run(self, *cmd):
        env = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ["PATH"]))
        return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env, timeout=60)

    def called(self, start):
        return [c for c in self.calls.read_text().splitlines() if c.startswith(start)]


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


# ------------------------------------------------- boot menu, SSD cleanup, fan --
MENU = """menuentry 'SkillFish OS' --class debian $menuentry_id_option 'gnulinux-simple-aa-bb' {
}
submenu '%s' $menuentry_id_option 'gnulinux-advanced-aa-bb' {
\tmenuentry '%s 7.4.0-skillfishos' --class debian $menuentry_id_option 'gnulinux-7.4.0-skillfishos-advanced-aa-bb' {
\t}
\tmenuentry '%s 7.4.0-skillfishos (recovery)' --class debian $menuentry_id_option 'gnulinux-7.4.0-skillfishos-recovery-aa-bb' {
\t}
}
"""


@pytest.mark.parametrize("sub,entry", [
    ("Advanced options for SkillFish OS", "SkillFish OS, with Linux"),
    ("Opzioni avanzate per SkillFish OS", "SkillFish OS, con Linux"),
    ("Расширенные параметры", "SkillFish OS, с Linux"),
])
def test_a_kernel_is_found_in_the_boot_menu_in_any_language(box, sub, entry):
    cfg = box.tmp / "grub.cfg"
    cfg.write_text(MENU % (sub, entry, entry), encoding="utf-8")
    text = (BIN / "skillfish-kernel-helper").read_text(encoding="utf-8")
    body = text[text.index("grub_target() {"):]
    f = box.tmp / "target.sh"
    f.write_text('set -eu\nGCFG="%s"\n%s\ngrub_target "$1"\n' % (cfg, body[:body.index("\n}") + 2]), encoding="utf-8")
    r = box.run("bash", f, "7.4.0-skillfishos")
    assert r.stdout.strip() == "gnulinux-advanced-aa-bb>gnulinux-7.4.0-skillfishos-advanced-aa-bb"
    assert box.run("bash", f, "7.4.0").returncode != 0


@pytest.mark.parametrize("line,expected", [
    ("OnCalendar=*-*-* 04:30:00", "giorno\t04:30"), ("OnCalendar=Mon *-*-* 04:30:00", "settimana\t04:30"),
    ("OnCalendar=*-*-01 04:30:00", "mese\t04:30"), (None, "settimana\t"),
])
def test_the_period_of_the_ssd_cleanup_is_read_back(box, line, expected):
    if line:
        d = box.tmp / "units" / "fstrim.timer.d"
        d.mkdir(parents=True)
        (d / "zz-skillfish.conf").write_text("[Timer]\nOnCalendar=\n%s\n" % line)
    box.fake("systemctl", '[ "$1" = is-enabled ] && echo enabled; exit 0')
    box.fake("btrfs")
    s = box.script(ROOT / "apps/snapshots/skillfish-btrfs-manutenzione", **{"/etc/systemd/system": box.tmp / "units"})
    row = [x for x in box.run("bash", s, "stato").stdout.splitlines() if x.startswith("LAVORO\ttrim")]
    assert row and row[0].startswith("LAVORO\ttrim\t" + expected)


def test_a_fan_curve_too_long_is_refused_not_cut():
    fan = module(ROOT / "apps/fan/skillfish-fan-helper", "sf_fan_helper")
    points = [[30 + 4 * i, 20 + 5 * i] for i in range(fan.PUNTI_MAX + 1)]
    assert len(fan.pulisci({"curva": points[:-1], "sorgenti": ["cpu"]})["curva"]) == fan.PUNTI_MAX
    with pytest.raises(SystemExit):
        fan.pulisci({"curva": points, "sorgenti": ["cpu"]})


# ------------------------------------------------------------------ units --
def test_host_keys_do_not_start_a_disabled_ssh():
    lines = (UNITS / "skillfish-sshd-keygen.service").read_text(encoding="utf-8").splitlines()
    assert not [x for x in lines if x.startswith(("Wants=", "Requires=")) and "ssh" in x]
    assert "Before=ssh.service ssh.socket sshd.service" in lines


def test_first_boot_service_can_be_started_again_in_the_same_boot():
    lines = (UNITS / "skillfish-firstboot-flatpaks.service").read_text(encoding="utf-8").splitlines()
    assert "RemainAfterExit=yes" not in lines


# ---------------------------------------------------- the kernel manager --
@pytest.mark.parametrize("status", ["hold ok installed", "install ok installed"])
def test_a_held_kernel_is_purged_not_deleted_by_hand(box, status):
    boot = box.tmp / "boot"
    boot.mkdir()
    for v in ("1.0-old", "2.0-new"):
        (boot / ("vmlinuz-" + v)).write_text("")
    box.fake("id", "echo 0")
    box.fake("uname", "echo 2.0-new")
    box.fake("dpkg-query", '[[ "$*" == *linux-image-1.0-old ]] && printf "%s"' % status)
    for c in ("apt-get", "apt-mark", "update-grub", "grub-mkconfig"):
        box.fake(c)
    s = box.script(BIN / "skillfish-kernel-helper", **{"/boot": boot})
    r = box.run("bash", s, "uninstall", "1.0-old")
    assert "purging: linux-image-1.0-old" in r.stdout, r.stdout + r.stderr
    assert box.called("apt-get purge -y linux-image-1.0-old")
    assert (boot / "vmlinuz-1.0-old").exists()        # apt's job, not rm's


# --------------------------------------------------- the /games subvolume --
def games(box, mount_ok=True, fstab="UUID=x / btrfs defaults 0 0\n"):
    etc = box.tmp / "fstab"
    etc.write_text(fstab)
    box.fake("findmnt", 'case "$*" in *SOURCE*) echo "/dev/sda2[/@]";; *FSTYPE*) echo btrfs;; '
                        '*OPTIONS*) echo "rw,noatime,compress=zstd:3,ssd,subvolid=256,subvol=/@";; esac')
    box.fake("mountpoint", "exit 1")
    box.fake("btrfs")
    box.fake("umount")
    box.fake("blkid", "echo 1234-abcd")
    box.fake("mount", '[ "$1" = -o ] && exit 0; exit %d' % (0 if mount_ok else 32))
    box.fake("systemctl")
    for c in ("chattr", "chown", "flatpak"):
        box.fake(c)
    s = box.script(BIN / "skillfish-games-subvolume",
                   **{"/etc/fstab": etc, "mkdir -p /games": "mkdir -p %s/games" % box.tmp})
    return box.run("bash", s, "crea"), etc


def test_games_line_mounts_and_never_stops_the_boot(box):
    r, etc = games(box)
    line = etc.read_text().splitlines()[-1]
    assert r.returncode == 0, r.stdout + r.stderr
    assert line == ("UUID=1234-abcd /games btrfs rw,noatime,compress=zstd:3,ssd,nofail,"
                    "subvol=/@games 0 0")


def test_games_line_that_does_not_mount_is_taken_out(box):
    before = "UUID=x / btrfs defaults 0 0"            # and no newline at the end
    r, etc = games(box, mount_ok=False, fstab=before)
    assert r.returncode == 1
    assert etc.read_text().rstrip("\n") == before


# ----------------------------------------------------------- the mirrors --
SIGNED = ("-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA512\n\n# ours\nhttps://good.example/apt\n"
          "-----BEGIN PGP SIGNATURE-----\n\niQabc\n-----END PGP SIGNATURE-----\n")


def test_only_the_signed_text_is_read():
    m = module(BIN / "skillfish-aggiorna-mirror", "mirror")
    good = ["https://good.example/apt"]
    assert m.valida(m.testo_firmato(SIGNED.encode())) == good
    assert m.valida(m.testo_firmato(SIGNED.replace("\n", "\r\n").encode())) == good
    evil = "https://evil.example/apt\n"
    for bad in ("x\n\n" + evil + SIGNED,                              # in front of the block
                SIGNED + evil,                                        # after it
                SIGNED + SIGNED,
                SIGNED.replace("Hash: SHA512\n", "Hash: SHA512\n" + evil),   # among the headers
                "", "https://good.example/apt\n"):
        assert m.testo_firmato(bad.encode()) is None, bad


# ------------------------------------------------------- the Hub's engine --
def engine(box, command, **more):
    for c in ("systemctl", "apt-get", "dpkg", "gpg", "flatpak", "snap", "fwupdmgr"):
        if not (box.bin / c).exists():
            box.fake(c, "exit 1" if c == "systemctl" else "exit 0")
    state, src, keys = box.tmp / "hub", box.tmp / "src", box.tmp / "keys"
    for d in (state, src, keys):
        d.mkdir(exist_ok=True)
    s = box.script(LIB / "hub-comune.sh", **dict({
        "/var/lib/skillfish/hub": state, "/etc/apt/sources.list.d": src,
        "/usr/share/keyrings": keys, "/home/": "%s/home/" % box.tmp}, **more))
    return box.run("bash", "-c", '. "%s"; %s' % (s, command)), state, src, keys


@pytest.mark.parametrize("name,good", [
    ("vlc", 1), ("g++", 1), ("libc6:i386", 1), ("python3.13", 1), ("0ad", 1), ("libstdc++6", 1),
    ("./x.deb", 0), ("/tmp/x.deb", 0), ("-oAPT::Update::Pre-Invoke::=sh", 0), ("--reinstall", 0),
    ("sudo-", 0), ("a b", 0), ("", 0), ("vlc=1.0", 0), ("vlc/sid", 0), ("x;id", 0)])
def test_only_package_names_reach_apt(box, name, good):
    r, *_ = engine(box, "nomi_pacchetto '%s'" % name)
    assert (r.returncode == 0) == bool(good)


def test_a_local_file_does_not_enter_from_the_signed_door(box):
    r, *_ = engine(box, "esegui_azione installa ./x.deb")
    assert r.returncode == 2 and not box.called("apt-get")
    r, *_ = engine(box, "esegui_azione firmware --force")
    assert r.returncode == 2 and not box.called("fwupdmgr")


def test_a_quote_in_a_file_name_keeps_the_state_readable(box):
    _r, state, *_ = engine(box, r"""scrivi_stato finita 1 deb '/tmp/a "b" \c.deb'""")
    d = json.loads((state / "tx.json").read_text())
    assert d["stato"] == "finita" and d["azione"] == 'deb /tmp/a "b" \\c.deb'


def test_a_failed_user_flatpak_update_is_not_a_success(box):
    (box.tmp / "home/anna/.local/share/flatpak/app").mkdir(parents=True)
    box.fake("runuser", '[[ "$*" == *"--user update"* ]] && exit 7; exit 0')
    r, state, *_ = engine(box, "esegui_azione aggiorna")
    assert r.returncode == 7, r.stdout + r.stderr
    assert json.loads((state / "tx.json").read_text())["rc"] == 7
    assert box.called("dpkg --force-confdef --force-confold --configure -a")


def test_a_repository_that_does_not_work_is_not_ok(box):
    box.fake("apt-get", "exit 100")
    r, _s, src, _k = engine(box, "repo_aggiungi prova VHlwZXM6IGRlYgo=")
    assert r.returncode == 100 and "OK" not in r.stdout
    assert sorted(p.name for p in src.iterdir()) == ["prova.sources"]
    r, _s, src, _k = engine(box, "repo_aggiungi altra '%%%'")
    assert r.returncode == 1 and not (src / "altra.sources").exists()


def test_a_page_that_is_not_a_key_does_not_replace_the_good_one(box):
    box.fake("gpg", "exit 2")
    (box.tmp / "keys").mkdir()
    (box.tmp / "keys/prova.gpg").write_text("good")
    r, *_x, keys = engine(box, "chiave_aggiungi prova PGh0bWw+")
    assert r.returncode == 1 and "OK" not in r.stdout
    assert (keys / "prova.gpg").read_text() == "good"


def test_the_notifier_starts_the_hub_in_its_own_unit(monkeypatch):
    m = module(ROOT / "apps/hub/skillfish-hub-notify", "notify")
    seen = []
    monkeypatch.setattr(m.subprocess, "call", lambda c: seen.append(c) or 0)
    monkeypatch.setattr(m.subprocess, "Popen", lambda *a, **k: pytest.fail("child of the service"))
    m.apri_hub()
    assert seen[0][:2] == ["systemd-run", "--user"] and seen[0][-1].endswith("/skillfish-hub")
    assert "--setenv=SFX_HUB_VIEW=updates" in seen[0]


# ------------------------------------------------------- the calibration --
def test_no_calibration_when_nobody_reads_that_curve(monkeypatch, tmp_path):
    m = module(BIN / "skillfish-gpu-calibrate", "calibrate")
    conf = tmp_path / "config.toml"
    conf.write_text("[[safe-points]]\nfrequency = 2000\nvoltage = 1000\n")
    monkeypatch.setattr(m, "GOV", str(conf))
    monkeypatch.setattr(m, "VERIFICA", str(conf))
    monkeypatch.setattr(m, "STATO", str(tmp_path / "state"))
    monkeypatch.setattr(m, "scrivi_curva", lambda _p: pytest.fail("the curve was written"))
    monkeypatch.setattr(m, "segna", lambda _p: pytest.fail("the marker was written"))
    monkeypatch.setattr(m.subprocess, "call", lambda _c: 0)          # the V/F governor is active
    assert m.taratura() == 2
    monkeypatch.setattr(m.subprocess, "call", lambda _c: 3)
    assert m.altro_governor() == ""
    monkeypatch.setattr(m, "GOV", str(tmp_path / "missing"))
    assert m.altro_governor()


# ------------------------------------------------------ the 8-core unlock --
def test_the_unlock_does_not_reboot_for_ever(tmp_path):
    source = (BIN / "skillfish-core-unlock").read_text(encoding="utf-8")
    keep = [n for n in ast.parse(source).body
            if isinstance(n, ast.FunctionDef) and "reboot" in n.name
            or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("COUNTER", "MAX_REBOOTS")]
    space = {"os": os, "sys": __import__("sys")}
    exec(compile(ast.Module(keep, []), "unlock", "exec"), space)
    counter = str(tmp_path / "lib" / "reboots")
    ask = [space["may_reboot"](counter) for _ in range(8)]
    # three reboots, then a boot that goes on with 6 cores, then it tries again
    assert ask == [True, True, True, False, True, True, True, False]
    space["forget_reboots"](counter)                     # the 8 cores are there
    assert space["reboots_so_far"](counter) == 0 and not os.path.exists(counter)
    (tmp_path / "file").write_text("")
    assert space["may_reboot"](str(tmp_path / "file" / "x")) is False      # it cannot be counted
    # the count comes before the write in the SMU, and is dropped when the 8 cores are on
    assert source.index("if not may_reboot():") < source.index("st = send(MSG_WRITE")
    assert "if mask == 0xFF:\n    forget_reboots()" in source


# ---------------------------------------------------------- the first boot --
def first_boot(box, free_mb):
    state = box.tmp / "lib"
    state.mkdir()
    (state / "primo-avvio-scelte.txt").write_text("org.example.App\n")
    box.fake("df", 'printf "Avail\\n %dM\\n"' % free_mb)
    box.fake("flatpak", '[ "$1" = install ] && exit 1; [ "$1" = info ] && exit 1; exit 0')
    for c in ("runuser", "pgrep", "sleep", "du"):
        box.fake(c, "exit 1")
    s = box.script(BIN / "skillfish-install-flatpaks", **{
        "/var/lib/skillfish": state, "/var/log/skillfish-flatpaks.log": box.tmp / "log",
        "/usr/local/bin/skillfish-giochi-cartella": box.tmp / "none"})
    box.run("bash", s)
    return json.loads((state / "flatpaks-stato.json").read_text())


def test_no_space_is_said_to_the_window(box):
    d = first_boot(box, 1200)
    assert d["fase"] == "spazio"
    assert d["app"][0]["stato"] == "attesa" and not box.called("flatpak install")


def test_with_space_it_does_try(box):
    d = first_boot(box, 90000)
    assert d["fase"] == "incompleto" and box.called("flatpak install")


# --------------------------------------------- root in the homes of others --
def test_the_menu_fix_does_not_follow_a_link_as_root():
    source = (BIN / "skillfish-menu-icon-fix").read_text(encoding="utf-8")
    body = source.split("def sistema_da_utente", 1)[1].split("def main", 1)[0]
    assert "os.seteuid(casa.st_uid)" in body
    assert "sistema_da_utente(p)" in source.split("def main", 1)[1]


def test_the_games_folder_writes_the_heroic_file_as_the_user():
    source = (BIN / "skillfish-giochi-cartella").read_text(encoding="utf-8")
    assert 'cat > "$CONF_H"' not in source
    assert 'runuser -u "$UTENTE" -- tee "$CONF_H"' in source
    assert "chown -R" not in source


def test_the_copies_are_the_same():
    for a, b in (("apps/hub/skillfish-hub", "skillfish-hub"),
                 ("apps/hub/skillfish-hub-helper", "skillfish-hub-helper"),
                 ("apps/kernel-manager/skillfish-kernel-helper", "skillfish-kernel-helper")):
        assert (ROOT / a).read_bytes() == (BIN / b).read_bytes(), b


@pytest.mark.parametrize("action,verb", [("apt-install", "install"), ("apt-remove", "purge")])
@pytest.mark.parametrize("copy", [BIN / "skillfish-hub-helper", ROOT / "apps/hub/skillfish-hub-helper"])
def test_the_helper_hands_the_names_to_apt(box, action, verb, copy):
    """The names are arguments of apt, on one command: once a line break here
    made the shell run the first package as if it were a program."""
    box.fake("vlc", 'echo "ran as a program"')
    engine(box, "true")                                   # writes the patched engine
    s = box.script(copy, **{"/usr/local/lib/skillfish/hub-comune.sh": box.tmp / "hub-comune.sh.copy"})
    r = box.run("bash", s, action, "vlc", "mpv")
    assert r.returncode == 0, r.stderr
    line = [c for c in box.called("apt-get") if " %s " % verb in c]
    assert len(line) == 1 and line[0].endswith(" %s vlc mpv" % verb), box.calls.read_text()
    assert not box.called("vlc")
    n = len(box.called("apt-get"))
    assert box.run("bash", s, action, "./x.deb").returncode == 2
    assert len(box.called("apt-get")) == n


def test_every_script_still_parses():
    """bash -n and a compile of everything these fixes touched."""
    for name in ("skillfish-hub-helper", "skillfish-kernel-helper", "skillfish-games-subvolume",
                 "skillfish-giochi-cartella", "skillfish-install-flatpaks",
                 "skillfish-primo-avvio-helper", "skillfish-repair-desktop"):
        subprocess.run(["bash", "-n", str(BIN / name)], check=True)
    subprocess.run(["bash", "-n", str(LIB / "hub-comune.sh")], check=True)
    for name in ("skillfish-core-unlock", "skillfish-gpu-calibrate", "skillfish-menu-icon-fix",
                 "skillfish-aggiorna-mirror", "skillfish-hub"):
        compile((BIN / name).read_text(encoding="utf-8"), name, "exec")
