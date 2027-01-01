"""skillfish-move: what goes along with the user into the new system, and what does not.

The parts that need a disk (subvolumes, GRUB) are tried in a virtual machine; here are
the decisions, on two small trees."""
import hashlib
import importlib.machinery
import importlib.util
import os
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture
def tool(monkeypatch):
    loader = importlib.machinery.SourceFileLoader("move", str(ROOT / "system/usr/local/bin/skillfish-move"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("move", loader))
    loader.exec_module(mod)
    monkeypatch.setattr(mod.os, "chown", lambda *a, **k: None)      # the tests do not run as root
    return mod


def put(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if text.startswith("->"):
            path.symlink_to(text[2:])
        else:
            path.write_text(text)


def sums(**files):
    return "".join(f" /etc/{n.replace('__', '/')} {hashlib.md5(t.encode()).hexdigest()}\n" for n, t in files.items())


@pytest.fixture
def old(tmp_path):
    root = tmp_path / "old"
    put(root, {
        "etc/os-release": 'PRETTY_NAME="SkillFishOS 26.12.7"\nVERSION_CODENAME=aetherium\n', "etc/debian_version": "aetherium\n",
        "etc/systemd/system/display-manager.service": "->/usr/lib/systemd/system/sddm.service", "etc/systemd/system/nfs.service": "->/dev/null",
        "etc/hostname": "salotto\n", "etc/fstab": "UUID=1 / btrfs subvol=/@,defaults 0 0\nUUID=1 /home btrfs subvol=/@home 0 0\n",
        "etc/passwd": "root:x:0:0:root:/root:/bin/bash\n_apt:x:42:65534::/x:/n\nsddm:x:990:985::/var/lib/sddm:/n\n"
                      "tess:x:991:986::/var/lib/tess:/n\nmattia:x:1000:1000:Mattia,,,:/home/mattia:/usr/bin/fish\n"
                      "nobody:x:65534:65534::/x:/n\n",
        "etc/group": "root:x:0:\nshadow:x:42:\nsddm:x:985:\ntess:x:986:\nrender:x:992:mattia\nsudo:x:27:mattia\n"
                     "docker:x:980:mattia\nmattia:x:1000:\n",
        "etc/shadow": "root:ROOTOLD:1::::::\nsddm:!:1::::::\ntess:!:1::::::\nmattia:SECRET:1::::::\n",
        "etc/gshadow": "sudo:*::mattia\nmattia:!::\n", "etc/subuid": "mattia:100000:65536\nlive:1:2\n",
        "etc/ssh/sshd_config": "Port 2222\n", "etc/ssh/ssh_host_rsa_key": "KEY", "etc/bash.bashrc": "changed\n",
        "etc/pam.conf": "as it came\n", "etc/NetworkManager/system-connections/Casa.nmconnection": "psk=1\n",
        "etc/skillfish/ventola.json": "{}", "etc/sysctl.d/90-mine.conf": "a=1\n", "etc/sysctl.d/README": "as it came\n",
        "etc/sudoers.d/99-eggs-calamares": "live\n", "etc/alternatives/x": "->/usr/bin/x",
        "etc/systemd/system/mine.service": "[Install]\nWantedBy=multi-user.target\n",
        "etc/systemd/system/multi-user.target.wants/mine.service": "->../mine.service",
        "etc/apt/sources.list.d/debian.sources": "Types: deb\nURIs: http://deb.debian.org/debian\nSuites: sid\n",
        "etc/apt/sources.list.d/skillfishos.list": "deb [signed-by=/k.asc] https://mtsistemi.github.io/SkillFishOS/ a main\n",
        "etc/apt/sources.list.d/chrome.list": "deb [arch=amd64 signed-by=/usr/share/keyrings/chrome.gpg] https://dl.google.com/linux stable main\n",
        "usr/share/keyrings/chrome.gpg": "RING",
        "var/lib/bluetooth/AA/BB/info": "pad", "var/lib/tess/data": "x", "var/lib/dpkg/info/skillfish-base.list": "/etc/skillfish\n",
        "var/lib/dpkg/info/chrome.list": "/opt/google\n/opt/google/chrome\n/opt/google/chrome/chrome\n",
        "var/lib/systemd/linger/mattia": "", "var/lib/systemd/catalog/database": "old",
        "opt/google/chrome/chrome": "program", "opt/google/mine": "mine", "opt/gioco/run.sh": "game", "srv/www/index.html": "hi",
        "usr/local/bin/mio": "#!/bin/sh\n", "usr/local/bin/skillfish-info": "old one\n", "root/.bashrc": "mine\n", "dati/foto.jpg": "jpg",
        "var/lib/apt/extended_states": "Package: libx\nArchitecture: amd64\nAuto-Installed: 1\n\n",
        "var/lib/dpkg/status":
            "Package: openssh-server\nStatus: install ok installed\nVersion: 1\nConffiles:\n" + sums(ssh__sshd_config="Port 22\n") + "\n"
            "Package: base-files\nStatus: install ok installed\nPriority: required\nVersion: 14.1\nConffiles:\n"
            + sums(**{"bash.bashrc": "as it came\n", "pam.conf": "as it came\n", "sysctl.d__README": "as it came\n",
                      "debian_version": "forky/sid\n"}) + "\n"
            "Package: libx\nStatus: install ok installed\nVersion: 1\n\nPackage: htop\nStatus: install ok installed\nVersion: 1\n\n"
            "Package: gone\nStatus: deinstall ok config-files\nVersion: 1\n\nPackage: skillfish-hub\nStatus: install ok installed\nVersion: 1\n",
        "var/lib/dpkg/info/skillfish-hub.list": "/usr/local/bin/skillfish-info\n"})
    return root


@pytest.fixture
def new(tmp_path):
    root = tmp_path / "new"
    put(root, {
        "etc/os-release": 'PRETTY_NAME="SkillFishOS 27.01"\n', "etc/debian_version": "13.8\n", "etc/hostname": "skillfishos\n",
        "etc/passwd": "root:x:0:0:root:/root:/bin/bash\n_apt:x:42:65534::/x:/n\nsddm:x:985:982::/var/lib/sddm:/n\n"
                      "fwupd:x:990:989::/var/lib/fwupd:/n\nlive:x:1000:1000::/home/live:/bin/bash\n",
        "etc/group": "root:x:0:\nshadow:x:42:\nsddm:x:982:\nfwupd:x:989:\nrender:x:991:live\nsudo:x:27:live\nlive:x:1000:\n",
        "etc/shadow": "root:!:1::::::\nsddm:!:1::::::\nfwupd:!:1::::::\nlive:LIVE:1::::::\n",
        "etc/ssh/sshd_config": "Port 22\n", "var/lib/sddm/state": "new", "var/lib/systemd/catalog/database": "new",
        "usr/local/bin/skillfish-info": "new one\n", "root/.bashrc": "stock\n", "opt/.keep": "", "var/lib/dpkg/status": ""})
    return root


def moved(tool, old, new):
    packages = tool.Packages(str(old))
    what = tool.plan(str(old), packages)
    tool.merge_accounts(str(old), str(new))
    tool.take_along(str(old), str(new), packages, what)
    return what


def text(root, name):
    return (root / name).read_text()


def test_the_users_come_with_their_passwords_and_groups(tool, old, new):
    tool.merge_accounts(str(old), str(new))
    users, groups, shadow = (tool.table(str(new), n) for n in ("passwd", "group", "shadow"))
    assert users["mattia"][2:4] == ["1000", "1000"] and users["mattia"][6] == "/usr/bin/fish"
    assert shadow["mattia"][1] == "SECRET" and shadow["root"][1] == "ROOTOLD"
    assert "live" not in users and "live" not in groups and "live" not in text(new, "etc/group")
    assert groups["sudo"][3] == groups["render"][3] == groups["docker"][3] == "mattia"
    assert text(new, "etc/subuid") == "mattia:100000:65536\n"


def test_the_old_numbers_win(tool, old, new):
    """The files of /home and of the logs carry them, and there are many more of those."""
    uids, gids = tool.merge_accounts(str(old), str(new))
    users, groups = tool.table(str(new), "passwd"), tool.table(str(new), "group")
    assert users["sddm"][2:4] == ["990", "985"] and users["tess"][2:4] == ["991", "986"]
    assert groups["render"][2] == "992"
    # 990 was the number of fwupd in the new system: it gets one that is free
    assert users["fwupd"][2] not in ("990", "991", "0") and int(users["fwupd"][2]) < 1000
    assert uids[985] == 990 and uids[990] == int(users["fwupd"][2]) and gids[991] == 992
    for table in (users, groups):
        numbers = [e[2] for e in table.values()]
        assert len(numbers) == len(set(numbers))


def test_what_was_written_by_hand_goes_and_the_rest_is_told(tool, old, new):
    what = moved(tool, old, new)
    assert text(new, "etc/hostname") == "salotto\n" and text(new, "etc/ssh/sshd_config") == "Port 2222\n"
    for name in ("etc/ssh/ssh_host_rsa_key", "etc/NetworkManager/system-connections/Casa.nmconnection", "etc/skillfish/ventola.json",
                 "etc/sysctl.d/90-mine.conf", "etc/systemd/system/mine.service"):
        assert (new / name).exists(), name
    assert os.readlink(new / "etc/systemd/system/nfs.service") == "/dev/null"
    # as the package brought it, of the live session, or made by the system
    for name in ("etc/sysctl.d/README", "etc/sudoers.d/99-eggs-calamares", "etc/alternatives/x", "etc/pam.conf",
                 "etc/systemd/system/display-manager.service"):
        assert not os.path.lexists(new / name), name
    assert what["left"] == ["/etc/bash.bashrc"]
    assert text(new, "etc/os-release") == 'PRETTY_NAME="SkillFishOS 27.01"\n'


def test_data_programs_and_games_go_along(tool, old, new):
    moved(tool, old, new)
    for name in ("var/lib/bluetooth/AA/BB/info", "var/lib/tess/data", "var/lib/systemd/linger/mattia", "opt/gioco/run.sh",
                 "opt/google/mine", "srv/www/index.html", "usr/local/bin/mio", "dati/foto.jpg"):
        assert (new / name).exists(), name
    assert text(new, "root/.bashrc") == "mine\n"
    assert text(new, "usr/local/bin/skillfish-info") == "new one\n"
    assert text(new, "var/lib/systemd/catalog/database") == "new" and text(new, "var/lib/sddm/state") == "new"
    # a file of a package comes back with its package, or dpkg would not know about it
    assert not (new / "opt/google/chrome/chrome").exists()


def test_sources_of_others_come_with_their_key_and_debian_sid_does_not(tool, old, new):
    what = moved(tool, old, new)
    assert what["sources"] == ["chrome.list"]
    assert text(new, "usr/share/keyrings/chrome.gpg") == "RING"
    assert not (new / "etc/apt/sources.list.d/debian.sources").exists()


def test_the_packages_to_ask_for_again(tool, old):
    """Not those that came along with others, not ours, not the ones that are gone."""
    what = tool.plan(str(old), tool.Packages(str(old)))
    assert what["packages"] == ["base-files", "htop", "openssh-server"]
    assert what["users"] == ["mattia"] and what["debian"] == "sid"


@pytest.mark.parametrize("name, out", [("linux-image-amd64", True), ("skillfish-hub", True), ("libfoo1", True), ("gcc-15", True),
                                       ("libreoffice-calc", False), ("gimp", False), ("steam-installer", False)])
def test_packages_each_release_has_its_own_of(tool, name, out):
    assert bool(tool.NOT_PACKAGES.match(name)) is out


def test_services_keep_the_state_they_had(tool, old, new):
    service = "[Install]\nWantedBy=multi-user.target\n"
    for root in (old, new):
        put(root, {f"usr/lib/systemd/system/{n}.service": service for n in ("ssh", "cups", "fand", "systemd-x")})
    put(old, {"etc/systemd/system/multi-user.target.wants/ssh.service": "->/x"})
    put(new, {"etc/systemd/system/multi-user.target.wants/cups.service": "->/x",
              "etc/systemd/system/multi-user.target.wants/systemd-x.service": "->/x"})
    calls = []
    on, off = tool.set_units(str(new), tool.enabled_units(str(old)), tool.units(str(old)), lambda *c, check=True: calls.append(c))
    assert (on, off) == (["ssh.service"], ["cups.service"])
    assert calls == [("systemctl", "enable", "ssh.service"), ("systemctl", "disable", "cups.service")]


def test_fstab_takes_the_new_names_and_gives_them_back(tool, old):
    before = text(old, "etc/fstab")
    tool.rename_in_fstab(str(old), {"@": "@-trial"})
    assert "subvol=/@-trial,defaults" in text(old, "etc/fstab") and "subvol=/@home " in text(old, "etc/fstab")
    tool.rename_in_fstab(str(old), {"@-trial": "@"})
    assert text(old, "etc/fstab") == before
    assert tool.subvol("rw,subvolid=256,subvol=/@") == "@" and tool.subvol("defaults") == ""


def test_the_entry_on_trial_comes_and_goes(tool, old):
    menu = old / "boot/grub/custom.cfg"
    tool.trial_in_menu(str(old), "@-trial")
    tool.trial_in_menu(str(old), "@-trial")
    assert menu.read_text().count("menuentry") == 1 and "configfile /@-trial/boot/grub/grub.cfg" in menu.read_text()
    tool.trial_in_menu(str(old))
    assert not menu.exists()
    menu.write_text("# of the user\n")
    tool.trial_in_menu(str(old), "@-trial")
    tool.trial_in_menu(str(old))
    assert menu.read_text() == "# of the user\n"


def test_packages_that_do_not_fit_are_found_with_few_tries(tool, new, monkeypatch):
    wanted = [f"p{n}" for n in range(64)] + ["nowhere"]
    calls = []

    class Answer:
        def __init__(self, code=0, out=""):
            self.returncode, self.stdout = code, out

    def chroot(*c, check=True):
        calls.append(c)
        if c[0] == "apt-cache":
            return Answer(100, "".join(f"Package: {p}\n" for p in c[3:] if p != "nowhere"))
        if "-s" in c:
            return Answer(100) if "p9" in c else Answer(0, "Remv skillfish-base [1]\n") if "p40" in c else Answer()
        return Answer()
    good, bad = tool.add_packages(chroot, str(new), wanted)
    assert bad == ["nowhere", "p40", "p9"] and len(good) == 62
    assert sum("-s" in c for c in calls) < 30
    assert not {"p9", "p40", "nowhere"} & set(calls[-1])


def test_a_system_set_aside_is_not_taken_for_the_one_that_starts(tool, tmp_path, monkeypatch):
    for name in ("@", "@-before-20270102-010101", "@-trial", "@home"):
        put(tmp_path / name, {"etc/fstab": "", "var/lib/dpkg/info/skillfish-base.list": "", "usr/x": ""} if name != "@home" else {"u/x": ""})
    monkeypatch.setattr(tool, "running", lambda: (None, ""))
    assert tool.find_root(str(tmp_path), "/dev/x") == "@"
    # after the swap, and until the restart, the running one has the other name
    for name in ("@-before-20270102-010101", "@-trial", "@"):
        monkeypatch.setattr(tool, "running", lambda name=name: ("/dev/x", name))
        assert tool.find_root(str(tmp_path), "/dev/x") == "@"
    assert tool.aside(str(tmp_path), "@") == ["@-before-20270102-010101"]


def test_subvolumes_inside_the_system(tool, monkeypatch, tmp_path):
    """A snapshot has an empty folder for each, which cannot be moved: seen on a BC-250."""
    held = {"@": ["@/.snapshots", "@/var/lib/docker/btrfs/a"], "@/.snapshots": ["@/.snapshots/1/snapshot"], "@/var/lib/docker/btrfs/a": ["@/var/lib/docker/btrfs/a/in"]}
    for child in sum(held.values(), []):
        (tmp_path / child).mkdir(parents=True)
    for stub in (".snapshots", "var/lib/docker/btrfs/a"):
        (tmp_path / "@-trial" / stub).mkdir(parents=True)
    done = []

    def run(*command, **_more):
        what, rest = command[2], [str(x).replace(f"{tmp_path}/", "") for x in command[3:]]
        out = "".join(f"ID 300 gen 9 top level 256 path {c}\n" for c in held.get(rest[-1], ())) if what == "list" else ""
        if what != "list":
            done.append((what, *rest))
        return subprocess.CompletedProcess(command, 0, out, "")
    monkeypatch.setattr(tool, "run", run)
    tool.snapshot(str(tmp_path), "@", "@-trial")
    assert done == [("snapshot", "@", "@-trial"), ("snapshot", "@/var/lib/docker/btrfs/a", "@-trial/var/lib/docker/btrfs/a"),
                    ("snapshot", "@/var/lib/docker/btrfs/a/in", "@-trial/var/lib/docker/btrfs/a/in")]
    assert not (tmp_path / "@-trial/.snapshots").exists() and not (tmp_path / "@-trial/var/lib/docker/btrfs/a").exists()
    done.clear()
    monkeypatch.setattr(tool, "running", lambda: (None, ""))
    tool.delete_subvolume(f"{tmp_path}/@")
    assert [d[1] for d in done] == ["@/var/lib/docker/btrfs/a/in", "@/var/lib/docker/btrfs/a", "@/.snapshots/1/snapshot", "@/.snapshots", "@"]


@pytest.mark.skipif(not shutil.which("dpkg-deb"), reason="needs dpkg-deb")
def test_a_program_that_came_from_a_file_is_packed_again(tool, tmp_path, new):
    """Sunshine and Minecraft on the BC-250 of the developers: no archive has them."""
    old = tmp_path / "theirs"
    put(old, {"opt/game/run": "#!/bin/sh\n", "usr/lib/game.so": "so", "etc/game.conf": "mine\n", "usr/bin/game": "->../../opt/game/run",
              "var/lib/dpkg/info/game.list": "/.\n/opt\n/opt/game\n/opt/game/run\n/lib\n/lib/game.so\n/usr\n/usr/bin\n/usr/bin/game\n/etc\n/etc/game.conf\n/gone\n",
              "var/lib/dpkg/info/game.postinst": "#!/bin/sh\nexit 0\n",
              "var/lib/dpkg/status": "Package: game\nStatus: install ok installed\nMaintainer: Maker <a@b.c>\nArchitecture: all\nVersion: 2.1\n"
                                     "Conffiles:\n /etc/game.conf 0123\n /etc/old.conf 4567 obsolete\nDescription: a game\n with a second line\n"})
    (old / "lib").symlink_to("usr/lib")
    script = old / "var/lib/dpkg/info/game.postinst"
    script.chmod(script.stat().st_mode | 0o111)
    put(new, {"var/lib/apt/lists/x_Packages": ""})
    calls = []

    def chroot(*c, check=True):
        calls.append(c)
        return subprocess.CompletedProcess(c, 0, "", "")
    (tmp_path / "out").mkdir()
    deb = tool.repack(tool.Packages(str(old)), "game", str(tmp_path / "out"))
    said = subprocess.run(["dpkg-deb", "-f", deb], capture_output=True, text=True, check=True).stdout
    assert "Status" not in said and "Conffiles" not in said and said.endswith("Description: a game\n with a second line\n")
    inside = subprocess.run(["dpkg-deb", "-c", deb], capture_output=True, text=True, check=True).stdout
    assert all(x in inside for x in ("./usr/lib/game.so", "./opt/game/run", "./usr/bin/game -> ../../opt/game/run")) and "./lib" not in inside
    subprocess.run(["dpkg-deb", "-e", deb, str(tmp_path / "control")], check=True)
    assert (tmp_path / "control/conffiles").read_text() == "/etc/game.conf\n" and (tmp_path / "control/postinst").exists()
    assert tool.add_packages(chroot, str(new), ["game", "lost"], tool.Packages(str(old))) == (["game"], ["lost"])
    assert calls[-1][-1] == "/var/cache/skillfish-move/game.deb"
    os.unlink(new / "var/lib/apt/lists/x_Packages")          # no network: nothing is known, and nothing is made up
    assert tool.add_packages(chroot, str(new), ["game"], tool.Packages(str(old))) == ([], ["game"])


def test_the_radios_are_not_left_without_firmware(tool):
    """On a BC-250 the Wi-Fi and the Bluetooth of a USB adapter were gone after the move."""
    assert not tool.NOT_PACKAGES.match("firmware-realtek")
    assert tool.NOT_PACKAGES.match("linux-image-amd64")


def test_the_earlier_system_learns_to_take_the_desktop_back(tool, tmp_path):
    new, old = tmp_path / "new", tmp_path / "old"
    put(new, dict.fromkeys(tool.DESKTOP, "new"))
    put(old, {tool.DESKTOP[0]: "its own"})
    tool.lend(str(new), str(old))
    assert (old / tool.DESKTOP[0]).read_text() == "its own"
    assert (old / tool.DESKTOP[1]).read_text() == "new"


def test_our_extra_package_follows(tool):
    assert not tool.NOT_PACKAGES.match("skillfish-audio-dolby")
    assert tool.NOT_PACKAGES.match("skillfish-hub") and tool.NOT_PACKAGES.match("skillfishos-kernel")


def test_programs_built_for_a_newer_system_are_named(tool, tmp_path):
    put(tmp_path, {"var/lib/dpkg/status": "Package: libc6\nStatus: install ok installed\nVersion: 2.41-12+deb13u1\n"})
    for name, wants in (("opt/llama/build/bin/server", 43), ("opt/fine/tool", 41), ("usr/local/bin/mine", 42)):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\x7fELF....\0GLIBC_2.2.5\0GLIBC_2.%d\0" % wants)
    (tmp_path / "opt/notes.txt").write_text("GLIBC_2.99\0")
    assert tool.too_new(str(tmp_path)) == ["/opt/llama", "/usr/local/bin/mine"]
