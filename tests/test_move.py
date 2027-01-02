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
        "etc/sudoers.d/README": "", "etc/alternatives/y": "->/usr/bin/y", "etc/apt/sources.list": "", "etc/systemd/system.conf": "",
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
    # one that skillfish-rollback threw away, while the earlier system was running
    put(tmp_path / "@-before-20270102-010101-rotto-20270103-010101", {"usr/x": ""})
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


def test_what_was_written_for_an_added_program_follows(tool, old, new):
    put(old, {"etc/nginx/nginx.conf": "changed\n", "etc/nginx/mime.types": "as it came\n", "etc/nginx/sites/mine": "site\n",
              "etc/nginx/on/mine": "->../sites/mine", "etc/penguins-eggs.d/eggs.yaml": "live\n", "etc/ssh/notes": "mine\n"})
    with (old / "var/lib/dpkg/status").open("a") as f:
        f.write("\nPackage: nginx-common\nStatus: install ok installed\nVersion: 1\nConffiles:\n"
                + sums(nginx__nginx_conf="x").replace("nginx_conf", "nginx.conf") + sums(nginx__mime="as it came\n").replace("mime", "mime.types") + "\n")
    what = moved(tool, old, new)
    assert text(new, "etc/nginx/nginx.conf") == "changed\n" and text(new, "etc/nginx/sites/mine") == "site\n"
    assert os.readlink(new / "etc/nginx/on/mine") == "../sites/mine"
    assert not (new / "etc/nginx/mime.types").exists()                 # the package brings it
    assert not (new / "etc/penguins-eggs.d").exists()
    assert what["left"] == ["/etc/bash.bashrc"] and "nginx/sites/mine" in what["etc"]


def test_two_names_are_exchanged_in_one_go(tool, tmp_path):
    put(tmp_path, {"@/who": "old", "@-trial/who": "new"})
    tool.exchange(tmp_path / "@", tmp_path / "@-trial")
    assert text(tmp_path, "@/who") == "new" and text(tmp_path, "@-trial/who") == "old"
    with pytest.raises(OSError):
        tool.exchange(tmp_path / "@", tmp_path / "nothing")
    assert text(tmp_path, "@/who") == "new"


@pytest.fixture
def disk(tool, tmp_path, monkeypatch):
    """A disk with a system, one on trial and the EFI partition; no real mount."""
    top = tmp_path / "top"
    table = "UUID=1 / btrfs subvol=/{0},defaults 0 0\nUUID=1 /var/cache btrfs subvol=/@cache{1} 0 0\nUUID=2 /boot/efi vfat x 0 0\n"
    put(top, {"@/usr/x": "", "@/etc/fstab": table.format("@", ""), "@/who": "old", "@/boot/grub/x86_64-efi/normal.mod": "old grub",
              "@/var/lib/dpkg/info/skillfish-base.list": "", "@cache/x": "old",
              "@-trial/usr/x": "", "@-trial/etc/fstab": table.format("@-trial", "-trial"), "@-trial/who": "new", "@cache-trial/x": "new",
              "@-trial/boot/grub/grub.cfg": "linux /@-trial/boot/vmlinuz rootflags=subvol=@-trial\n", "@-trial/var/lib/dpkg/info/skillfish-base.list": "",
              "@-trial/var/lib/skillfish/move/report.json": '{"names": {"@": "@-trial", "@cache": "@cache-trial"}, "when": "2027-01-02T01:02:03"}'})
    put(tmp_path / "efi", {"EFI/BOOT/BOOTX64.EFI": "old core"})

    class Mounted:
        def __enter__(self):
            return str(tmp_path / "efi")

        def __exit__(self, *_):
            pass
    monkeypatch.setattr(tool, "mounted", lambda *a, **k: Mounted())
    monkeypatch.setattr(tool, "running", lambda: ("/dev/x", "@"))
    real = tool.run
    monkeypatch.setattr(tool, "run", lambda *c, **k: subprocess.CompletedProcess(c, 0, "1234\n") if c[0] in ("blkid", "btrfs") else real(*c, **k))
    monkeypatch.setattr(tool, "delete_subvolume", shutil.rmtree)
    return top


def test_the_swap_and_the_way_back(tool, disk, monkeypatch):
    monkeypatch.setattr(tool, "start_from", lambda *a: None)
    gone = tool.swap(str(disk), "/dev/x", "@")
    assert text(disk, "@/who") == "new" and text(disk, "@cache/x") == "new" and text(disk, f"{gone}/who") == "old"
    assert "subvol=/@," in text(disk, "@/etc/fstab") and "@-trial" not in text(disk, "@/boot/grub/grub.cfg")
    assert f"subvol=/{gone}," in text(disk, f"{gone}/etc/fstab")
    # with the power off before GRUB is written again, the one that is there finds its modules
    assert text(disk, "@/boot/grub/x86_64-efi/normal.mod") == "old grub"
    left = tool.undo(str(disk), "@")
    assert text(disk, "@/who") == "old" and text(disk, "@cache/x") == "old" and text(disk, f"{left}/who") == "new"
    assert "subvol=/@," in text(disk, "@/etc/fstab")


def test_a_menu_that_cannot_be_written_brings_the_earlier_system_back(tool, disk, tmp_path, monkeypatch):
    def full(*_a):
        (tmp_path / "efi/EFI/BOOT/BOOTX64.EFI").write_text("half a co")
        raise tool.Stop("no space left")
    monkeypatch.setattr(tool, "start_from", full)
    with pytest.raises(tool.Stop):
        tool.swap(str(disk), "/dev/x", "@")
    assert text(disk, "@/who") == "old" and text(disk, "@cache/x") == "old" and "subvol=/@," in text(disk, "@/etc/fstab")
    assert (tmp_path / "efi/EFI/BOOT/BOOTX64.EFI").read_text() == "old core"


def test_a_menu_written_while_it_was_aside_is_right_after_the_way_back(tool, disk, tmp_path, monkeypatch):
    """An update of anything writes the menu again, with the name the system has then."""
    monkeypatch.setattr(tool, "start_from", lambda *a: None)
    gone = tool.swap(str(disk), "/dev/x", "@")
    put(disk, {f"{gone}/boot/grub/grub.cfg": f"linux /{gone}/boot/vmlinuz rootflags=subvol={gone}\n", "@/boot/grub/x86_64-efi/normal.mod": "new grub"})
    seen = []
    monkeypatch.setattr(tool, "start_from", lambda *a: seen.append((a, text(disk, "@/boot/grub/x86_64-efi/normal.mod"))))
    tool.undo(str(disk), "@", "/dev/x")
    assert text(disk, "@/boot/grub/grub.cfg") == "linux /@/boot/vmlinuz rootflags=subvol=@\n"
    # with the power off before GRUB is installed again, its modules are the ones of the one there
    assert seen == [(("/dev/x", "@"), "new grub")] and os.listdir(disk / "@/boot/grub") .count("x86_64-efi.own") == 0


def test_the_way_back_leaves_the_others_on_the_efi_partition_alone(tool, disk, tmp_path, monkeypatch):
    windows = tmp_path / "efi/EFI/Microsoft/Boot/BCD"
    put(tmp_path / "efi", {"EFI/Microsoft/Boot/BCD": "of that day"})
    monkeypatch.setattr(tool, "start_from", lambda *a: None)
    gone = tool.swap(str(disk), "/dev/x", "@")
    assert os.listdir(disk / gone / tool.STATE / "EFI") == ["BOOT"]
    put(disk / gone, {f"{tool.STATE}/EFI/Microsoft/Boot/BCD": "of that day"})          # from a version that kept all of it
    windows.write_text("updated since")
    (tmp_path / "efi/EFI/BOOT/BOOTX64.EFI").write_text("new core")

    def full(*_a):
        raise tool.Stop("no space left")
    monkeypatch.setattr(tool, "start_from", full)
    tool.undo(str(disk), "@", "/dev/x")
    assert windows.read_text() == "updated since" and (tmp_path / "efi/EFI/BOOT/BOOTX64.EFI").read_text() == "old core"
    assert text(disk, "@/boot/grub/x86_64-efi/normal.mod") == "old grub"


def test_grub_never_looks_for_a_name_that_is_gone(tool, disk, tmp_path, monkeypatch):
    """Updated inside the one on trial, or inside the earlier one, it starts from there."""
    path = tmp_path / "efi/EFI/BOOT/grub.cfg"
    put(disk, {"@-trial/boot/grub/x86_64-efi/normal.mod": "its own"})
    path.write_text("set prefix=($root)'/@-trial/boot/grub'\n")
    seen = []
    monkeypatch.setattr(tool, "start_from", lambda *a: seen.append((path.read_text(), text(disk, "@/boot/grub/x86_64-efi/normal.mod"))))
    gone = tool.swap(str(disk), "/dev/x", "@")
    path.write_text(f"set prefix=($root)'/{gone}/boot/grub'\n")
    tool.undo(str(disk), "@", "/dev/x")
    good = "set prefix=($root)'/@/boot/grub'\n"
    assert seen == [(good, "its own"), (good, "old grub")]


def test_programs_kept_on_another_disk(tool, old, new):
    shutil.rmtree(old / "opt")
    (old / "opt").symlink_to("/games/opt")
    moved(tool, old, new)
    assert os.readlink(new / "opt") == "/games/opt"


@pytest.mark.parametrize("breaks", [1, 2])
def test_names_that_cannot_be_exchanged_go_back(tool, disk, monkeypatch, breaks):
    real, calls = tool.exchange, []

    def exchange(a, b):
        calls.append(a)
        if len(calls) == breaks:
            raise OSError("no")
        real(a, b)
    monkeypatch.setattr(tool, "exchange", exchange)
    with pytest.raises(OSError):
        tool.swap(str(disk), "/dev/x", "@")
    assert sorted(os.listdir(disk)) == ["@", "@-trial", "@cache", "@cache-trial"]
    assert text(disk, "@/who") == text(disk, "@cache/x") == "old" and "subvol=/@-trial," in text(disk, "@-trial/etc/fstab")


def test_a_closed_terminal_does_not_stop_the_work(tool, monkeypatch):
    def gone(*_a, **_k):
        raise OSError(5, "Input/output error")
    monkeypatch.setattr("builtins.print", gone)
    tool.say("x")
    tool.step(5, "x")
    import signal
    was = signal.getsignal(signal.SIGHUP)
    with tool.calm():
        os.kill(os.getpid(), signal.SIGHUP)
    assert signal.getsignal(signal.SIGHUP) == was


def test_clean_first_makes_the_computer_start_from_what_stays(tool, disk, tmp_path, monkeypatch):
    done = []
    monkeypatch.setattr(tool, "start_from", lambda *a: done.append(a))
    put(disk, {"@-before-20270102-010101/usr/x": "", "web-trial/x": "of the user"})
    put(tmp_path / "efi", {"EFI/skillfishos/grub.cfg": "set prefix=($root)'/@/boot/grub'\n"})
    assert tool.doomed(str(disk), "@") == ["@-before-20270102-010101", "@-trial", "@cache-trial"]
    with monkeypatch.context() as m:
        m.setattr(tool, "delete_subvolume", lambda path: None)
        tool.clean(str(disk), "@", "/dev/x")
        assert not done
        put(tmp_path / "efi", {"EFI/skillfishos/grub.cfg": "set prefix=($root)'/@-before-20270102-010101/boot/grub'\n"})
        tool.clean(str(disk), "@", "/dev/x")
    assert done == [("/dev/x", "@")]


def test_what_was_kept_elsewhere_or_in_var_follows(tool, old, new):
    put(old, {"var/lib/flatpak": "->/mnt/big/flatpak", "var/opt/program/data": "x", "var/games/scores": "9", "var/mine/x": "x",
              "var/lib/private/thing/x": "x", "var/cache/junk": "x", "boot/grub/custom.cfg": "menuentry Windows {}\n",
              "etc/grub.d/42_mine": "#!/bin/sh\n", "etc/grub.d/13_skillfish_before": "x",
              "etc/keys/games.key": "K", "etc/samba/nas": "user=me"})
    with (old / "etc/fstab").open("a") as f:
        f.write("//nas/x /mnt/nas cifs credentials=/etc/samba/nas,nofail 0 0\n")
    (old / "etc/crypttab").write_text("games UUID=3 /etc/keys/games.key luks\n# old /etc/hostname\n")
    put(new, {"var/lib/flatpak/repo/config": "", "var/lib/private/.x": "", "var/opt/.x": "", "var/games/.x": "", "var/cache/.x": "",
              "etc/grub.d/00_header": ""})
    what = moved(tool, old, new)
    assert os.readlink(new / "var/lib/flatpak") == "/mnt/big/flatpak"
    assert all((new / n).exists() for n in ("var/opt/program/data", "var/games/scores", "var/mine/x", "var/lib/private/thing/x",
                                            "etc/keys/games.key", "etc/samba/nas")) and not (new / "var/cache/junk").exists()
    assert "Windows" in text(new, "boot/grub/custom.cfg")
    assert "/etc/grub.d/42_mine" in what["left"] and "/etc/grub.d/13_skillfish_before" not in what["left"]


def test_a_number_that_disagrees_with_the_name_leaves_fstab(tool, tmp_path):
    put(tmp_path, {"etc/fstab": "UUID=1 / btrfs subvolid=256,subvol=/@,ro 0 0\nUUID=1 /var/cache btrfs subvol=/@cache,subvolid=258 0 0\nUUID=1 /home btrfs subvolid=257,subvol=/@home 0 0\n"})
    tool.rename_in_fstab(str(tmp_path), {"@": "@-trial", "@cache": "@cache-trial"})
    assert text(tmp_path, "etc/fstab") == ("UUID=1 / btrfs subvol=/@-trial,ro 0 0\nUUID=1 /var/cache btrfs subvol=/@cache-trial 0 0\n"
                                           "UUID=1 /home btrfs subvolid=257,subvol=/@home 0 0\n")


def test_who_used_a_shell_that_is_not_there_can_still_log_in(tool, old, new):
    tool.merge_accounts(str(old), str(new))
    put(new, {"bin/bash": ""})
    assert tool.shells(str(new)) == {"mattia": "/usr/bin/fish"}
    users = tool.table(str(new), "passwd")
    assert users["mattia"][6] == "/bin/bash" and users["sddm"][6] == "/n" and users["mattia"][4] == "Mattia,,,"
    assert tool.shells(str(new)) == {}


def test_a_line_for_nis_is_nobody(tool, old):
    with (old / "etc/passwd").open("a") as f:
        f.write("+::::::\n+@team\n")
    assert "+" not in tool.table(str(old), "passwd")
    assert tool.plan(str(old), tool.Packages(str(old)))["users"] == ["mattia"]


def test_home_inside_the_system_is_told(tool, tmp_path):
    put(tmp_path, {"etc/fstab": "UUID=1 / btrfs subvol=/@ 0 0\nUUID=1 /home btrfs subvol=/@home 0 0\n", "home/ann/x": "", "games/x": ""})
    assert tool.inside_the_system(str(tmp_path)) == ["/games"]
    (tmp_path / "etc/fstab").write_text("UUID=1 / btrfs subvol=/@rootfs 0 0\n")
    assert tool.inside_the_system(str(tmp_path)) == ["/home", "/games"]


def test_clean_deletes_what_was_only_tried_but_never_what_is_running(tool, disk, monkeypatch):
    put(disk, {"@-before-20270102-010101/usr/x": "", "@cache-before-20270102-010101/x": ""})
    tool.trial_in_menu(str(disk / "@"), "@-trial")
    for name in ("@-trial", "@-before-20270102-010101"):
        with monkeypatch.context() as m:
            m.setattr(tool, "running", lambda name=name: ("/dev/x", name))
            m.setattr(tool, "delete_subvolume", lambda path: removed.append(os.path.basename(path)))
            removed = []
            tool.clean(str(disk), "@")
            assert len(removed) == 2 and not any(name[1:] in r for r in removed)
    assert tool.clean(str(disk), "@") == 4
    assert sorted(os.listdir(disk)) == ["@", "@cache"] and not (disk / "@/boot/grub/custom.cfg").exists()


def test_a_swap_file_of_the_system_is_made_again(tool, tmp_path, monkeypatch):
    put(tmp_path, {"etc/fstab": "/swapfile none swap sw 0 0\n/swap/swapfile swap swap defaults 0 0\n", "swapfile": "12345"})
    made = []
    monkeypatch.setattr(tool, "run", lambda *c, **k: made.append(c))
    tool.new_swap_files(str(tmp_path))
    assert made == [("btrfs", "filesystem", "mkswapfile", "--size", "5", f"{tmp_path}/swapfile")]
    (tmp_path / "swaps").write_text(f"Filename Type Size Used Priority\n/dev/zram0 partition 1 0 100\n{tmp_path}/gone file 1 0 -1\n{__file__} file 1 0 -1\n")
    monkeypatch.setattr(tool.os, "stat", lambda p, real=os.stat, **k: real(__file__) if p == "/" else real(p, **k))
    assert tool.swap_in_use(str(tmp_path / "swaps")) == [__file__]


NUMBER = "bf7dd6f1b6604137bd90c5dfd8687e89"


@pytest.mark.parametrize("text, name", [
    ("# luks-x UUID=bf7dd6f1-b660-4137-bd90-c5dfd8687e89\nluks-bf UUID=bf7dd6f1-b660-4137-bd90-c5dfd8687e89 /key luks\n", "luks-bf"),
    ("cassa /dev/disk/by-uuid/BF7DD6F1-b660-4137-bd90-c5dfd8687e89 none\n", "cassa"),
    ("other UUID=00000000-b660-4137-bd90-c5dfd8687e89 none luks\n", None), ("", None)])
def test_the_name_an_installed_system_gives_to_its_disk(tool, text, name):
    assert tool.own_name(text, NUMBER) == name


@pytest.mark.parametrize("opened, renamed", [("foo", True), ("luks-bf", False)])
def test_an_encrypted_disk_has_its_own_name_while_we_work(tool, tmp_path, monkeypatch, opened, renamed):
    put(tmp_path, {"@/etc/crypttab": "luks-bf UUID=bf7dd6f1-b660-4137-bd90-c5dfd8687e89 none luks\n"})
    done = []

    def run(*command, **_more):
        done.append(command)
        out = f"{opened} CRYPT-LUKS1-{NUMBER}-{opened}\n" if command[:2] == ("dmsetup", "info") else ""
        return subprocess.CompletedProcess(command, 0, out, "")
    monkeypatch.setattr(tool, "run", run)
    monkeypatch.setattr(tool, "running", lambda: (None, ""))
    monkeypatch.setattr(tool, "find_root", lambda *a: "@")
    monkeypatch.setattr(tool, "mounted", lambda *a, **k: tool.contextlib.nullcontext(str(tmp_path)))
    with pytest.raises(ZeroDivisionError), tool.as_it_calls_it(f"/dev/mapper/{opened}") as device:
        assert device == "/dev/mapper/luks-bf"
        1 / 0
    names = [c[2:] for c in done if c[:2] == ("dmsetup", "rename")]
    assert names == ([("foo", "luks-bf"), ("luks-bf", "foo")] if renamed else [])


def test_a_disk_that_is_not_encrypted_is_left_alone(tool, monkeypatch):
    monkeypatch.setattr(tool, "run", lambda *c, **_k: subprocess.CompletedProcess(c, 1, "", "Device not found"))
    with tool.as_it_calls_it("/dev/sda2") as device:
        assert device == "/dev/sda2"
