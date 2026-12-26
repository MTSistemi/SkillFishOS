"""An update of skillfish-ai-panel must not switch Unsloth back on."""
import os
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
UPDATER = ROOT / "system" / "usr" / "local" / "bin" / "skillfish-unsloth-update"
UNIT = "skillfish-unsloth"

pytestmark = pytest.mark.skipif(os.name == "nt" or not shutil.which("sh"), reason="needs a POSIX shell")


def fake(folder, name, body):
    f = folder / name
    f.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    f.chmod(0o755)


def run_postinst(tmp_path, *args, booted=True):
    """Run the maintainer script of the build recipe, with every command recorded."""
    recipe = (ROOT / "scripts" / "build-debs-ci.sh").read_text(encoding="utf-8")
    script = re.search(r"<<'POSTINST_AI'\n(.*?)\nPOSTINST_AI\n", recipe, re.S).group(1)
    run = tmp_path / "systemd"
    if booted:
        run.mkdir()
    assert "/run/systemd/system" in script
    script = script.replace("/run/systemd/system", str(run))
    log = tmp_path / "log"
    log.write_text("")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for name in ("systemctl", "update-desktop-database", "gtk-update-icon-cache", "appstreamcli"):
        fake(bin_, name, 'echo "%s $*" >> "%s"\n' % (name, log))
    env = dict(os.environ, PATH="%s:%s" % (bin_, os.environ["PATH"]))
    subprocess.run(["sh", "-c", script, "postinst", *args], env=env, check=True)
    return [x for x in log.read_text().splitlines() if UNIT in x]


def test_first_install_switches_it_on(tmp_path):
    assert run_postinst(tmp_path, "configure", "") == [
        "systemctl enable skillfish-unsloth.service", "systemctl start skillfish-unsloth.service"]


def test_first_install_in_the_iso_chroot_enables_only(tmp_path):
    assert run_postinst(tmp_path, "configure", booted=False) == ["systemctl enable skillfish-unsloth.service"]


def test_upgrade_leaves_it_as_the_user_wants(tmp_path):
    assert run_postinst(tmp_path, "configure", "26.12.7") == []


def run_updater(tmp_path, before, after, active):
    """The updater with a fake engine: `before`/`after` are its versions, "" is no engine."""
    home = tmp_path / "home"
    engine = home / ".unsloth" / "studio" / "unsloth_studio" / "bin"
    engine.mkdir(parents=True)
    if before:
        fake(engine, "unsloth", "echo unsloth %s\n" % before)
    log = tmp_path / "log"
    log.write_text("")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    # sudo -u USER VAR=value... command: runs the engine, and "installs" for the installer
    fake(bin_, "sudo", 'shift 2\ncase "$*" in\n*install.sh*) printf "#!/bin/sh\\necho unsloth %s\\n" > "%s/unsloth"; '
                       'chmod 755 "%s/unsloth";;\n*) exec env "$@";;\nesac\n' % (after, engine, engine))
    fake(bin_, "getent", 'echo "tester:x:1000:1000::%s:/bin/sh"\n' % home)
    fake(bin_, "systemctl", 'case "$*" in *is-active*) exit %d;; esac\necho "$*" >> "%s"\n' % (0 if active else 3, log))
    env = dict(os.environ, PATH="%s:%s" % (bin_, os.environ["PATH"]), SUDO_USER="tester")
    r = subprocess.run(["bash", str(UPDATER)], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return log.read_text().splitlines()


def test_the_first_engine_is_switched_on(tmp_path):
    assert run_updater(tmp_path, "", "2.0", active=False) == ["enable --now skillfish-unsloth"]


def test_a_new_version_leaves_a_stopped_engine_stopped(tmp_path):
    assert run_updater(tmp_path, "1.0", "2.0", active=False) == []


def test_a_new_version_restarts_a_running_engine(tmp_path):
    assert run_updater(tmp_path, "1.0", "2.0", active=True) == ["restart skillfish-unsloth"]
