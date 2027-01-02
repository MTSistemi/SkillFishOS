"""What an update of our packages does to the choices of the person: settings in
/etc changed by hand, units turned off by hand, our Mesa turned off, a downloaded
kernel that a reboot caught before it was installed."""
import hashlib
import importlib.machinery
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SNIPPETS = ROOT / "scripts" / "deb-snippets"
pytestmark = pytest.mark.skipif(os.name == "nt" or not shutil.which("dpkg"), reason="needs dpkg")
CONF = "etc/ssh/sshd_config.d/10-x.conf"


class Machine:
    """A package put together by apply.sh, with the paths of its scripts in a folder."""

    def __init__(self, tmp):
        self.root, self.pkg, self.bin = tmp / "root", tmp / "pkg", tmp / "bin"
        for d in (self.root / "var/lib/dpkg/info", self.pkg / "DEBIAN", self.bin):
            d.mkdir(parents=True)
        self.log = tmp / "log"
        self.log.write_text("")

    def ship(self, files, postinst="exit 0\n"):
        """A new version of the package: its files, its scripts."""
        shutil.rmtree(self.pkg)
        (self.pkg / "DEBIAN").mkdir(parents=True)
        for name, text in files.items():
            f = self.pkg / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
        (self.pkg / "DEBIAN/postinst").write_text("#!/bin/sh\nset -e\n" + postinst)
        subprocess.run(["bash", str(SNIPPETS / "apply.sh"), "pkg", str(self.pkg)], check=True)

    def script(self, name, *args):
        f = self.pkg / "DEBIAN" / name
        if not f.exists():
            return ""
        text = f.read_text()
        for old, new in (('"/$sf_f', '"%s/$sf_f' % self.root), ("/var/lib/", "%s/var/lib/" % self.root)):
            text = text.replace(old, new)
        env = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ["PATH"]))
        r = subprocess.run(["sh", "-c", text, name, *args], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout

    def install(self, old="", stop_before_configure=False):
        """What dpkg does, in its order."""
        self.script("preinst", *(["upgrade", old] if old else ["install"]))
        sums = []
        for f in self.pkg.rglob("*"):
            name = f.relative_to(self.pkg).as_posix()
            if f.is_file() and not name.startswith("DEBIAN"):
                to = self.root / name
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(f, to)
                sums.append("%s  %s" % (hashlib.md5(f.read_bytes()).hexdigest(), name))
        (self.root / "var/lib/dpkg/info/pkg.md5sums").write_text("\n".join(sums) + "\n")
        return "" if stop_before_configure else self.script("postinst", "configure", *([old] if old else []))

    def fake(self, name, body):
        f = self.bin / name
        f.write_text('#!/bin/sh\necho "%s $*" >> "%s"\n%s\n' % (name, self.log, body))
        f.chmod(0o755)


@pytest.fixture()
def machine(tmp_path):
    return Machine(tmp_path)


# ------------------------------------------------------------ settings in /etc --
def test_an_untouched_setting_follows_the_package(machine):
    machine.ship({CONF: "one"})
    machine.install()
    machine.ship({CONF: "two"})
    machine.install("1")
    assert (machine.root / CONF).read_text() == "two"
    assert not list((machine.root / "etc").rglob("*.dpkg-dist"))


def test_a_setting_changed_by_hand_stays_update_after_update(machine):
    machine.ship({CONF: "one"})
    machine.install()
    (machine.root / CONF).write_text("mine")
    for old, text in (("1", "two"), ("2", "two"), ("3", "three")):
        machine.ship({CONF: text})
        said = machine.install(old)
        assert (machine.root / CONF).read_text() == "mine" and CONF in said
        assert (machine.root / (CONF + ".dpkg-dist")).read_text() == text
    assert not (machine.root / "var/lib/skillfish/etc-keep/pkg").exists()


def test_a_setting_removed_by_hand_does_not_come_back(machine):
    machine.ship({CONF: "one", "etc/zram.conf": "z"})
    machine.install()
    (machine.root / CONF).unlink()
    machine.ship({CONF: "two", "etc/zram.conf": "z2", "etc/new.conf": "n"})
    machine.install("1")
    assert not (machine.root / CONF).exists()
    assert (machine.root / "etc/zram.conf").read_text() == "z2" and (machine.root / "etc/new.conf").read_text() == "n"


def test_an_update_cut_short_does_not_lose_the_change(machine):
    machine.ship({CONF: "one"})
    machine.install()
    (machine.root / CONF).write_text("mine")
    machine.ship({CONF: "two"})
    machine.install("1", stop_before_configure=True)
    machine.install("1")            # apt -f install: unpacked and configured again
    assert (machine.root / CONF).read_text() == "mine"


def test_units_and_new_homes_are_always_the_ones_of_the_package(machine):
    unit, skel = "etc/systemd/system/x.service", "etc/skel/.config/x"
    machine.ship({unit: "1", skel: "1", "usr/share/x": "1"})
    assert not (machine.pkg / "DEBIAN/preinst").exists()


# ------------------------------------------------------------------------ units --
HELPER = """case "$*" in
  *debian-installed*) exit %d ;;
  *was-enabled*) exit %d ;;
esac"""


@pytest.mark.parametrize("old,known,was_enabled,now,expected", [
    ("", 1, 0, "disabled", "enable"),                   # first installation
    ("26.12.1", 1, 0, "disabled", "enable"),            # the unit may be new
    ("26.12.7", 1, 0, "disabled", "update-state"),      # turned off by hand
    ("26.12.7", 1, 0, "enabled", "enable"),
    ("26.12.8", 0, 1, "disabled", "update-state"),
    ("26.12.8", 0, 0, "enabled", "enable"),
    ("26.12.8", 1, 0, "disabled", "enable"),            # no record: a new unit
])
def test_a_unit_turned_off_by_hand_stays_off(machine, old, known, was_enabled, now, expected):
    machine.ship({"usr/share/x": "1"}, "sf_enable a.service\nsf_enable --user b.timer\nsf_start a.service\n")
    machine.fake("deb-systemd-helper", HELPER % (known, was_enabled))
    machine.fake("systemctl", 'case "$*" in *is-enabled*) echo %s ;; esac' % now)
    machine.install(old)
    calls = machine.log.read_text().splitlines()
    assert "deb-systemd-helper %s a.service" % expected in calls
    assert "deb-systemd-helper --user %s b.timer" % expected in calls
    other = {"enable": "update-state", "update-state": "enable"}[expected]
    assert "deb-systemd-helper %s a.service" % other not in calls
    assert ("systemctl start a.service" in calls) == (now == "enabled")


def test_the_recipe_no_longer_enables_at_every_update():
    recipe = (ROOT / "scripts/build-debs-ci.sh").read_text(encoding="utf-8")
    left = [ln.strip() for ln in recipe.splitlines()
            if re.search(r"^\s*systemctl (--global )?enable |\\nsystemctl enable", ln)]
    # SSH, once, for who would be locked out; the fan, once, because the old
    # package disabled it; Unsloth, at the first installation only
    assert left == ["systemctl enable skillfish-fand.service 2>/dev/null || true",
                    "systemctl enable skillfish-unsloth.service 2>/dev/null || true",
                    "systemctl enable ssh.service >/dev/null 2>&1 || true"]


@pytest.mark.parametrize("old,active,state,saved", [
    ("26.12.7", True, "disabled", True),         # only our unit started it: the reboot locks out
    ("26.12.8~dev5", True, "disabled", True),
    ("26.12.7", False, "disabled", False),       # off, and wanted off
    ("26.12.7", True, "enabled", False),
    ("26.12.8", True, "disabled", False),        # from here on "disable" holds
    ("", True, "disabled", False),               # a first installation is not an update
])
def test_ssh_that_answers_now_answers_after_the_reboot_too(tmp_path, old, active, state, saved):
    recipe = (ROOT / "scripts/build-debs-ci.sh").read_text(encoding="utf-8")
    end = recipe.index("systemctl enable ssh.service")
    start = recipe.rindex('  if [ -n "${2:-}" ]', 0, end)
    block = recipe[start:recipe.index("\n  fi\n", end) + 6]
    fake = tmp_path / "systemctl"
    fake.write_text('#!/bin/sh\necho "$*" >> "%s/log"\ncase "$1" in\n is-active) exit %d ;;\n'
                    ' is-enabled) echo %s ;;\nesac\n' % (tmp_path, 0 if active else 3, state))
    fake.chmod(0o755)
    env = dict(os.environ, PATH="%s:%s" % (tmp_path, os.environ["PATH"]))
    subprocess.run(["sh", "-ec", block, "postinst", "configure", old], env=env, check=True)
    log = tmp_path / "log"
    assert ("enable ssh.service" in (log.read_text().splitlines() if log.exists() else [])) == saved


# ------------------------------------------------------------------------- Mesa --
@pytest.fixture()
def mesa(monkeypatch, tmp_path):
    path = ROOT / "packages/skillfish-mesa-gfx1013/skillfish-mesa"
    loader = importlib.machinery.SourceFileLoader("sf_mesa", str(path))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("sf_mesa", loader))
    loader.exec_module(m)
    user = tmp_path / "home/me/overrides"
    user.mkdir(parents=True)
    for k, v in {"CONF": tmp_path / "ld.conf", "SPENTA": tmp_path / "etc/mesa-off",
                 "SISTEMA_OVERRIDE": tmp_path / "sys"}.items():
        monkeypatch.setattr(m, k, str(v))
    monkeypatch.setattr(m, "sh", lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(m, "radice", lambda: True)
    monkeypatch.setattr(m, "cartelle_utenti", lambda: [str(user)])
    m.reason = None
    monkeypatch.setattr(m, "perche_no", lambda: m.reason)
    return m


def test_our_mesa_turned_off_stays_off_at_the_next_boot(mesa):
    mesa.avvio()
    assert mesa.host_attivo() and mesa.app_attiva(mesa.APP[0])
    mesa.spento_a_mano()
    mesa.avvio()
    assert not mesa.host_attivo() and not mesa.app_attiva(mesa.APP[0]) and mesa.dati()["spenta_a_mano"]
    mesa.acceso_a_mano()
    mesa.avvio()
    assert mesa.host_attivo() and not mesa.dati()["spenta_a_mano"]


def test_a_single_launcher_passes_the_gate_too(mesa):
    # the two boxes of the Control Center call accendi(app) and nothing else
    mesa.reason = "not a BC-250"
    with pytest.raises(RuntimeError, match="not a BC-250"):
        mesa.accendi(mesa.APP[0])
    assert not mesa.app_attiva(mesa.APP[0])
    mesa.spegni(mesa.APP[0])                 # off always works
    mesa.reason = None
    mesa.accendi(mesa.APP[0])
    assert mesa.app_attiva(mesa.APP[0])


def test_turning_it_off_leaves_what_the_user_wrote(mesa):
    f = pathlib.Path(mesa.cartelle_utenti()[0]) / mesa.APP[0]
    f.write_text("[Context]\nfilesystems=/mnt/games;\n\n[Environment]\nLD_LIBRARY_PATH=/home/me/lib\n")
    before = f.read_text().split()
    f.chmod(0o600)
    mesa.spento_a_mano()
    assert f.read_text().split() == before and f.stat().st_mode & 0o777 == 0o600
    assert [p.name for p in f.parent.iterdir()] == [f.name]         # nothing left beside it


def test_a_pipe_or_a_broken_file_does_not_hold_the_boot(mesa):
    home = pathlib.Path(mesa.cartelle_utenti()[0])
    os.mkfifo(home / mesa.APP[0])
    (home / mesa.APP[1]).write_text("not an ini\n")
    assert not mesa.lanciatori_accesi()


def test_root_writes_in_a_home_as_its_owner(mesa, monkeypatch):
    """A link there can lead anywhere: with the rights of its owner it leads nowhere new."""
    asked = []
    monkeypatch.setattr(mesa, "as_the_owner", lambda folder, work, wait=20: asked.append(folder))
    home = pathlib.Path(mesa.cartelle_utenti()[0])
    (home / mesa.APP[0]).write_text("[Environment]\nLD_LIBRARY_PATH=%s\n" % mesa.LIBS)
    before = (home / mesa.APP[0]).read_text()
    mesa.migra_utenti()
    mesa.spegni_tutto(zitto=True)
    assert asked == [str(home)] * 3 and (home / mesa.APP[0]).read_text() == before


def test_a_stock_kernel_takes_the_launchers_back_too(mesa):
    # only a launcher is on ours: its RADV opens the compute queues just the same
    mesa.spento_a_mano()
    mesa.accendi(mesa.APP[0], mesa.cartelle_utenti()[0])
    mesa.avvio()
    assert mesa.lanciatori_accesi()
    mesa.reason = "stock kernel"
    mesa.avvio()
    assert not mesa.lanciatori_accesi() and not mesa.host_attivo()


# -------------------------------------------------------- the downloaded kernel --
@pytest.fixture()
def kernel(machine, tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "pending").write_text("KVER=7.4.1-skillfishos\nDEBVER=7.4.1-1\n")
    for p in ("image", "headers"):
        (cache / ("linux-%s-7.4.1-skillfishos_7.4.1-1_amd64.deb" % p)).write_text("x")
    for c in ("dpkg", "dpkg-deb", "apt-mark", "update-grub", "apt-get"):
        machine.fake(c, "exit 0")

    def run():
        env = dict(os.environ, PATH="%s:%s" % (machine.bin, os.environ["PATH"]), SKILLFISH_KERNEL_CACHE=str(cache))
        return subprocess.run(["sh", str(ROOT / "kernel-build/pending/install-pending")], env=env).returncode
    machine.cache, machine.go = cache, run
    return machine


def test_a_downloaded_kernel_is_tried_until_it_is_in(kernel):
    kernel.fake("apt-get", "exit 100")
    assert kernel.go() == 1 and (kernel.cache / "pending").exists() and len(list(kernel.cache.glob("*.deb"))) == 2
    kernel.fake("apt-get", "exit 0")
    assert kernel.go() == 0 and not list(kernel.cache.iterdir())
    calls = kernel.log.read_text()
    assert "apt-mark hold linux-image-7.4.1-skillfishos linux-headers-7.4.1-skillfishos" in calls and "update-grub" in calls
    assert kernel.go() == 0             # nothing pending: nothing to do


def test_a_kernel_downloaded_by_halves_is_not_installed(kernel):
    kernel.fake("dpkg-deb", "exit 2")
    assert kernel.go() == 1 and not list(kernel.cache.iterdir())
    assert "apt-get" not in kernel.log.read_text()


SHA = hashlib.sha256(b"x").hexdigest()


def ask(kernel, img=SHA, hdr=SHA, there=False):
    (kernel.cache / "pending").write_text(
        "KVER=7.4.1-skillfishos\nDEBVER=7.4.1-1\nBASE=https://example.test/r\nSHA_IMG=%s\nSHA_HDR=%s\n" % (img, hdr))
    for f in kernel.cache.glob("*.deb"):
        if not there:
            f.unlink()


@pytest.fixture()
def fetching(kernel, monkeypatch):
    monkeypatch.setenv("SKILLFISH_KERNEL_WAIT", "0")
    kernel.fake("curl", 'for f; do :; done; printf x > "$f"')       # curl ... -o FILE
    return kernel


def test_a_kernel_that_did_not_arrive_is_fetched_later(fetching):
    ask(fetching)
    fetching.fake("curl", "exit 6")
    assert fetching.go() == 1 and (fetching.cache / "pending").exists()      # next start again
    assert not (fetching.cache / "attempts").exists(), "no network is not a failed install"
    fetching.fake("curl", 'for f; do :; done; printf x > "$f"')
    assert fetching.go() == 0 and not list(fetching.cache.iterdir())
    assert "https://example.test/r/linux-image-7.4.1-skillfishos_7.4.1-1_amd64.deb" in fetching.log.read_text()


@pytest.mark.parametrize("while_it", ["downloads", "installs"])
def test_a_shutdown_waits_for_the_installation_and_not_for_the_download(fetching, monkeypatch, while_it):
    ask(fetching, there=while_it == "installs")
    monkeypatch.setenv("SKILLFISH_KERNEL_WAIT", "20")
    fetching.fake("curl", "exit 6")
    fetching.fake("apt-get", "sleep 2")
    env = dict(os.environ, PATH="%s:%s" % (fetching.bin, os.environ["PATH"]), SKILLFISH_KERNEL_CACHE=str(fetching.cache))
    p = subprocess.Popen(["sh", str(ROOT / "kernel-build/pending/install-pending")], env=env)
    time.sleep(1)
    p.terminate()                       # what KillMode=mixed does: to the script alone
    if while_it == "installs":
        assert p.wait(20) == 0 and not (fetching.cache / "pending").exists()
    else:
        assert p.wait(5) != 0 and (fetching.cache / "pending").exists()


def test_a_kernel_that_is_not_ours_is_never_installed(fetching):
    ask(fetching, img="0" * 64)
    assert fetching.go() == 1 and not list(fetching.cache.iterdir())
    assert "apt-get" not in fetching.log.read_text()


def test_a_damaged_kernel_on_the_disk_is_fetched_again(fetching):
    ask(fetching, there=True)
    (fetching.cache / "linux-image-7.4.1-skillfishos_7.4.1-1_amd64.deb").write_text("rotten")
    assert fetching.go() == 0
    assert fetching.log.read_text().count("curl ") == 1


def test_a_kernel_that_breaks_apt_is_not_tried_for_ever(kernel):
    kernel.fake("apt-get", "exit 100")
    assert [kernel.go() for _ in range(3)] == [1, 1, 1] and (kernel.cache / "pending").exists()
    assert kernel.go() == 1 and not list(kernel.cache.iterdir())
    assert kernel.log.read_text().count("apt-get") == 3 and kernel.go() == 0


def test_the_wrapper_carries_the_sums_of_the_kernels(tmp_path):
    src = (ROOT / "kernel-build/scripts/build-kernel-wrapper.sh").read_text(encoding="utf-8")
    debs = tmp_path / "debs" / "bc250"
    debs.mkdir(parents=True)
    for v in ("7.4.1-skillfishos", "7.4.1-skillfishos-x64"):
        for p in ("image", "headers"):
            (debs / ("linux-%s-%s_7.4.1-1_amd64.deb" % (p, v))).write_text(p + v)
    out = tmp_path / "wrap"
    script = tmp_path / "w.sh"
    src = src.replace("/root/wrap", str(out)).replace('"/root/skillfishos', '"%s/skillfishos' % tmp_path)
    script.write_text(src.replace("${BASH_SOURCE[0]}", str(ROOT / "kernel-build/scripts/x")))
    cmd = ["bash", str(script), "7.4.1-skillfishos", "7.4.1-1", "kernel-7.4.1", "7.4.1-1", "7.4.1-skillfishos-x64"]
    assert subprocess.run(cmd, capture_output=True).returncode != 0, "without the .deb files there is nothing to vouch for"
    r = subprocess.run(cmd, env=dict(os.environ, DEB_DIR=str(tmp_path / "debs")), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    post = (out / "DEBIAN/postinst").read_text()
    for v in ("7.4.1-skillfishos", "7.4.1-skillfishos-x64"):
        for p in ("image", "headers"):
            assert hashlib.sha256((p + v).encode()).hexdigest() in post
    assert subprocess.run(["sh", "-n", str(out / "DEBIAN/postinst")]).returncode == 0


def test_every_command_we_tell_people_to_run_with_sudo_is_where_sudo_looks():
    """Debian's sudo does not search /usr/local/bin: `sudo skillfish-x` needs the link."""
    build = (ROOT / "scripts/build-debs-ci.sh").read_text(encoding="utf-8")
    linked = {c for line in re.findall(r"^typed \$P (.+)$", build, re.M) for c in line.split()}
    told = set()
    for folder in ("website/src/content", "system", "apps", "docs"):
        for f in (ROOT / folder).rglob("*"):
            if f.suffix in (".png", ".webp", ".jpg", ".svg", ".gz", ".pyc") or not f.is_file():
                continue
            told |= set(re.findall(r"sudo (skillfish-[a-z-]+[a-z])", f.read_text(encoding="utf-8", errors="ignore")))
    assert "skillfish-rollback" in linked
    assert told <= linked, "without a link in /usr/bin: %s" % sorted(told - linked)
