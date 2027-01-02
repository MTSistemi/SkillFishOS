"""Games, storage and first login: what the user has, or has chosen, stays theirs.

The scripts run for real, on copies whose paths point into a temporary folder
(the Box of test_sys_scripts.py).
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess

import pytest

from test_sys_scripts import BIN, ROOT, box, module  # noqa: F401  (box is a fixture)

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the scripts are for Linux")


# ------------------------------------------------------------- the /games folder --
def subvolume(box, games, action="crea"):  # noqa: F811
    box.fake("findmnt", 'case "$*" in *SOURCE*) echo "/dev/sda2[/@]";; *FSTYPE*) echo btrfs;; esac')
    box.fake("mountpoint", "exit 1")
    box.fake("blkid", "echo 1234-abcd")
    for c in ("btrfs", "mount", "umount", "systemctl", "chattr", "chown", "flatpak"):
        box.fake(c)
    fstab = box.tmp / "fstab"
    fstab.write_text("UUID=x / btrfs defaults 0 0\n")
    s = box.script(BIN / "skillfish-games-subvolume", **{"/etc/fstab": fstab, "/games": games})
    return box.run("bash", s, action), fstab


def test_a_library_in_the_plain_folder_is_not_covered(box):  # noqa: F811
    games = box.tmp / "games"
    (games / "SteamLibrary/steamapps").mkdir(parents=True)
    r, fstab = subvolume(box, games)
    assert r.returncode == 0, r.stdout + r.stderr           # empty folders are not a library
    fstab.write_text("UUID=x / btrfs defaults 0 0\n")
    (games / "SteamLibrary/steamapps/game.acf").write_text("x")
    box.calls.write_text("")
    r, fstab = subvolume(box, games)
    assert r.returncode == 1 and "already holds files" in r.stdout
    assert not box.called("mount ") and "@games" not in fstab.read_text()


@pytest.mark.parametrize("uid,taken", [(1000, False), (1001, False), (0, True), (1234, True)])
def test_games_with_an_owner_are_not_given_to_another(box, uid, taken):  # noqa: F811
    root, games = box.tmp / "root", box.tmp / "root/games"
    games.mkdir(parents=True)
    (root / "etc").mkdir()
    (root / "etc/passwd").write_text("root:x:0:0::/root:/bin/sh\nanna:x:1000:1000::/home/anna:/bin/sh\n"
                                     "bob:x:1001:1001::/home/bob:/bin/sh\n")
    (root / "etc/shadow").write_text("anna:$y$a:1::::::\nbob:$y$b:1::::::\n")
    for c in ("mountpoint", "chattr", "chown", "flatpak"):
        box.fake(c)
    box.fake("stat", "echo %d" % uid)
    r = box.run("bash", BIN / "skillfish-games-subvolume", "prepara", root)
    assert r.returncode == 0
    assert bool(box.called("chown bob:bob")) is taken       # an orphan of the live session is nobody


def test_the_games_folder_follows_the_owner_of_games():
    source = (BIN / "skillfish-giochi-cartella").read_text(encoding="utf-8")
    pick = source[source.index("UTENTE=$(stat"):source.index('if [ -z "$UTENTE" ]')]
    pick = pick.replace("/etc/passwd", "<(printf 'root:x:0:0\\nfirst:x:1000:1000\\nsecond:x:1001:1001\\n')")
    for owner, uid, expected in (("second", 1001, "second"), ("root", 0, "first"), ("UNKNOWN", "", "first"),
                                 ("nobody", 65534, "first"), ("", "", "first")):
        out = subprocess.run(["bash", "-c", "stat(){ echo '%s'; }; id(){ echo '%s'; }; GIOCHI=/games\n%s\necho $UTENTE"
                              % (owner, uid, pick)], capture_output=True, text=True).stdout.strip()
        assert out == expected, owner
    assert 'chown -hR "$UTENTE:$GRUPPO" "$GIOCHI' not in source
    assert "net.lutris.Lutris" in source


def test_the_flatpaks_read_our_colors_and_lose_the_old_variable(box):  # noqa: F811
    box.fake("flatpak")
    settings = box.tmp / "global"
    s = box.script(BIN / "skillfish-giochi-cartella", **{"/var/lib/flatpak/overrides/global": settings})
    for before, after in (("[Environment]\nGTK_THEME=Adwaita-dark\nA=b\n", "[Environment]\nA=b\n"),
                          ("[Environment]\nGTK_THEME=Mine\n", "[Environment]\nGTK_THEME=Mine\n"), (None, None)):
        settings.unlink(missing_ok=True)
        if before:
            settings.write_text(before)
        box.calls.write_text("")
        assert box.run("bash", s, "look").returncode == 0
        assert (settings.read_text() if settings.exists() else None) == after
        call, = box.called("flatpak ")
        assert "gtk-3.0:ro" in call and "gtk-4.0:ro" in call and "GTK_THEME" not in call


# --------------------------------------------------------- the first applications --
def install(box, state, broken):  # noqa: F811
    box.fake("df", 'printf "Avail\\n 90000M\\n"')
    box.fake("flatpak", '[ "$1" = info ] && exit 1; [ "$1" = install ] && [ "${@: -1}" = %s ] && exit 1; exit 0' % broken)
    for c in ("runuser", "pgrep", "sleep", "du"):
        box.fake(c, "exit 1")
    box.fake("getent")
    s = box.script(BIN / "skillfish-install-flatpaks", **{
        "/var/lib/skillfish": state, "/var/log/skillfish-flatpaks.log": box.tmp / "log",
        "/usr/local/bin/skillfish-giochi-cartella": box.tmp / "none"})
    box.calls.write_text("")
    box.run("bash", s)
    return {c.split()[-1] for c in box.called("flatpak install")}


def test_what_the_user_removed_does_not_come_back(box):  # noqa: F811
    state = box.tmp / "lib"
    state.mkdir()
    (state / "primo-avvio-scelte.txt").write_text("org.a.A\norg.gone.Gone\n")
    assert install(box, state, "org.gone.Gone") == {"org.a.A", "org.gone.Gone"}
    # flatpak says it is not there any more: the user has taken it out
    for _ in range(3):
        assert install(box, state, "org.gone.Gone") == {"org.gone.Gone"}
        assert not (state / ".flatpaks-installed").exists()
    install(box, state, "org.gone.Gone")
    assert (state / ".flatpaks-installed").exists()         # the fifth start: it is not the network
    assert json.loads((state / "flatpaks-stato.json").read_text())["fase"] == "incompleto"
    assert json.loads((state / "flatpaks-stato.json").read_text())["avvio"] == pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    helper = (BIN / "skillfish-primo-avvio-helper").read_text(encoding="utf-8")
    assert "primo-avvio-fatte.txt" in helper                # and a new choice starts from nothing


# ------------------------------------------------------------ the game scheduler --
def test_the_flag_of_gamemode_has_a_folder_the_user_can_write():
    conf = (ROOT / "system/usr/lib/tmpfiles.d/skillfish-scx.conf").read_text()
    flag = re.search(r"touch (\S+)/", (ROOT / "system/usr/bin/skillfish-gamemode-inizio").read_text()).group(1)
    assert re.search(r"^d %s 1777 root root -$" % re.escape(flag), conf, re.M)
    assert "PathExists=%s/" % flag in (ROOT / "system/lib/systemd/system/skillfish-scx.path").read_text()
    recipe = (ROOT / "scripts/build-debs-ci.sh").read_text(encoding="utf-8")
    assert "systemd-tmpfiles --create /usr/lib/tmpfiles.d/skillfish-scx.conf" in recipe


# ------------------------------------------------------------------- the desktop --
OURS = "Image=file:///usr/share/wallpapers/SkillFishOS/\n"


def desktop(n, body):
    return "[Containments][%d][Wallpaper][org.kde.image][General]\n%s\n" % (n, body)


@pytest.mark.parametrize("config,fine", [
    (desktop(1, OURS), True),
    (desktop(1, OURS + "DynamicMode=2\n"), False),
    (desktop(1, OURS) + desktop(2, "Image=/home/me/a.jpg\nSlidePaths=/home/me/pictures\nDynamicMode=2\n"), True),
    (desktop(1, OURS + "SlidePaths=/x\n") + desktop(2, OURS), False),
    (desktop(1, "Image=/home/me/a.jpg\n"), False),
])
def test_each_desktop_is_judged_on_its_own(tmp_path, config, fine):
    source = (BIN / "skillfish-first-login-wallpaper").read_text(encoding="utf-8")
    body = re.search(r"^messo\(\) \{.*?^\}", source, re.M | re.S).group()
    (tmp_path / "rc").write_text(config)
    r = subprocess.run(["sh", "-c", 'CFG="%s"\n%s\nmesso' % (tmp_path / "rc", body)], capture_output=True, text=True)
    assert (r.returncode == 0) is fine and not r.stderr


@pytest.mark.parametrize("before,set_", [
    (None, True), ("[Daemon]\nTimeout=5\n", True),
    ("[Greeter][Wallpaper][org.kde.image][General]\nImage=/home/anna/foto.jpg\n", False),
    ("[Greeter]\nWallpaperPlugin=org.kde.color\n", False)])
def test_the_lock_screen_of_the_user_stays(box, before, set_):  # noqa: F811
    conf = box.tmp / "home/.config"
    conf.mkdir(parents=True)
    picture = box.tmp / "ours.png"
    picture.write_text("")
    if before:
        (conf / "kscreenlockerrc").write_text(before)
    (conf / "skillfish-wallpaper-applied").write_text("")
    box.fake("kwriteconfig6")
    s = box.script(BIN / "skillfish-first-login-wallpaper",
                   **{"/usr/share/wallpapers/SkillFishOS/contents/images/3840x2160.png": picture})
    for expected in (set_, False):                          # and at the next login nothing more
        box.calls.write_text("")
        r = box.run("env", "-u", "XDG_CONFIG_HOME", "HOME=%s" % (box.tmp / "home"), "sh", s)
        assert r.returncode == 0, r.stderr
        assert bool(box.called("kwriteconfig6")) is expected


def test_a_new_theme_leaves_the_photo_on_the_other_monitor(tmp_path, monkeypatch):
    theme = module(BIN / "skillfish-theme", "sf_theme_games")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    ran = []
    monkeypatch.setattr(theme, "run", lambda *c: ran.append(c) or 0)
    monkeypatch.setattr(theme.shutil, "which", lambda q: "/usr/bin/" + q)
    rc = tmp_path / "plasma-org.kde.plasma.desktop-appletsrc"
    rc.write_text(desktop(1, OURS))
    theme.repaint("/usr/share/wallpapers/SkillFishAbyss")
    assert ran == [("plasma-apply-wallpaperimage", "/usr/share/wallpapers/SkillFishAbyss")]
    ran.clear()
    rc.write_text(desktop(1, OURS) + desktop(2, "Image=/home/me/a.jpg\n"))
    theme.repaint("/usr/share/wallpapers/SkillFishAbyss")
    assert len(ran) == 1 and ran[0][3].endswith("evaluateScript")
    if shutil.which("node"):                                # the script itself, on two pretend desktops
        js = ("function D(i){this.v=i;this.readConfig=()=>this.v;this.writeConfig=(k,v)=>{this.v=v}}"
              "var all=[new D('file:///usr/share/wallpapers/SkillFishOS/'),new D('/home/me/a.jpg')];"
              "function desktops(){return all};%s;console.log(all.map(d=>d.v).join('|'))" % ran[0][4])
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout.strip()
        assert out == "file:///usr/share/wallpapers/SkillFishAbyss/|/home/me/a.jpg"


def test_a_bluetooth_name_cannot_run_a_command(box):  # noqa: F811
    box.fake("upower")
    box.fake("timeout", 'shift 2; [ "$1" = devices ] && echo "Device 00:11 \\${exec touch /tmp/x} Pad #2"; exit 0')
    s = box.script(BIN / "skillfish-hud-bt", **{"/sys/class/bluetooth": box.tmp})
    out = box.run("env", "LANG=en_US.UTF-8", "bash", s).stdout
    assert "{exec touch /tmp/x} Pad 2" in out and "${exec" not in out


# ------------------------------------------------------------- the rescue script --
def test_apt_is_read_in_english_and_for_any_qt():
    source = (BIN / "skillfish-repair-desktop").read_text(encoding="utf-8")
    assert source.index("export LC_ALL=C") < source.index("apt-get")
    prog = re.search(r"awk -v q=\"\$\{QT/\./\[\.\]\}\" '([^']+)'", source).group(1)
    lines = ("libqt6core6t64 6.12.1+dfsg-2 qt6-base libc6\n"
             "kwin 4:6.5 kwin libqt6core6t64, qt6-base-private-abi (= 6.12.1)\n"
             "dolphin 25.8 dolphin qt6-base-private-abi (= 6.11.0)\nold 6.1 old libc6\n")
    out = subprocess.run(["bash", "-c", "QT=6.12; awk -v q=\"${QT/./[.]}\" '%s'" % prog], input=lines,
                         capture_output=True, text=True, check=True).stdout.split()
    assert out == ["libqt6core6t64", "kwin"]


# ------------------------------------------------------------------------ FreeFG --
def freefg(monkeypatch, tmp_path, files, bad=None):
    path = ROOT / "apps/control-center/sfcc/freefg.py"
    spec = importlib.util.spec_from_file_location("cc_freefg_games", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    class Launchers:
        @staticmethod
        def require_stopped(_):
            return None

        @staticmethod
        def discover(_):
            return [{"launcher": "steam", "path": str(f), "id": "7"} for f in files]

        @staticmethod
        def fields(t, data):
            if t["path"] == str(bad):
                raise ValueError("cannot read it")
            return {"LaunchOptions": data.decode()}

        @staticmethod
        def patch(t, data, values):
            return (values["LaunchOptions"] or "").encode()

    monkeypatch.setattr(m, "_freefg", lambda: Launchers)
    monkeypatch.setattr(m, "BASE", tmp_path / "base")
    monkeypatch.setattr(m, "ORIGINALS", tmp_path / "base/originals.json")
    return m


def test_a_second_account_that_fails_gives_the_first_one_back(monkeypatch, tmp_path):
    a, b = tmp_path / "a.vdf", tmp_path / "b.vdf"
    a.write_text("mangohud %command%")
    b.write_text("x")
    a.chmod(0o600)
    m = freefg(monkeypatch, tmp_path, [a, b], bad=b)
    with pytest.raises(ValueError):
        m.install("/games/x.exe")
    assert a.read_text() == "mangohud %command%"
    assert a.stat().st_mode & 0o777 == 0o600


def test_a_full_disk_does_not_cut_a_launcher_file(monkeypatch, tmp_path):
    a = tmp_path / "a.vdf"
    a.write_text("mangohud %command%")
    m = freefg(monkeypatch, tmp_path, [a])

    def full(*_):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(m.os, "fsync", full)
    with pytest.raises(OSError):
        m.neutralize("/games/x.exe")
    assert a.read_text() == "mangohud %command%" and [p.name for p in tmp_path.glob("*tmp*")] == []


def test_the_new_scripts_have_no_trap_of_the_shell():
    for f in ("skillfish-games-subvolume", "skillfish-giochi-cartella", "skillfish-install-flatpaks",
              "skillfish-repair-desktop", "skillfish-hud-bt"):
        subprocess.run(["bash", "-n", str(BIN / f)], check=True)
    assert pathlib.Path(BIN / "steamos-session-select").read_text(encoding="utf-8").count("gamescope(-wl)?") == 1
