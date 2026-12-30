"""Sunshine finds the BC-250 video driver, and its installer takes only what is published."""
import hashlib
import json
import os

import pytest

from test_sys_scripts import ROOT, box  # noqa: F401  (box is a fixture)

pytestmark = pytest.mark.skipif(os.name == "nt", reason="the scripts are for Linux")
PACKAGE = ROOT / "packages/skillfish-vaapi-encoder"
INSTALLER = ROOT / "scripts/install-sunshine.sh"


# --------------------------------------------------------------- the starter --
@pytest.fixture
def start(box, monkeypatch):  # noqa: F811
    program = box.tmp / "usr/sunshine"
    program.parent.mkdir()
    monkeypatch.setenv("XDG_CACHE_HOME", str(box.tmp / "cache"))

    def go(bc250=True, desktop="kwin_x11", version="one"):
        program.write_text('#!/bin/sh\necho "%s $0 $*"\n' % version)
        program.chmod(0o755)
        box.fake("is-bc250", "exit %d" % (0 if bc250 else 1))
        box.fake("pgrep", 'case "$*" in *"-x %s") exit 0;; esac; exit 1' % desktop)
        s = box.script(PACKAGE / "skillfish-sunshine", **{
            "/usr/bin/sunshine": program, "/usr/local/bin/skillfish-is-bc250": box.bin / "is-bc250"})
        return box.run("sh", s, "a b", "c")
    go.program, go.copy = program, box.tmp / "cache/skillfish/sunshine"
    return go


def test_on_the_board_desktop_it_runs_from_a_plain_copy(start):
    r = start()
    assert r.stdout == "one %s a b c\n" % start.copy
    assert start.copy.stat().st_mode & 0o777 == 0o700
    assert start.copy.name == "sunshine"            # the driver knows Sunshine by this name


def test_an_updated_sunshine_replaces_the_old_copy(start):
    start()
    kept = start.copy.stat().st_ino
    start()
    assert start.copy.stat().st_ino == kept         # the same program is not copied again
    assert start(version="two").stdout.startswith("two ")


@pytest.mark.parametrize("where", [{"bc250": False}, {"desktop": "gamescope"}, {"desktop": "kwin_wayland"}])
def test_elsewhere_it_starts_as_its_package_meant(start, where):
    r = start(**where)
    assert r.stdout == "one %s a b c\n" % start.program
    assert not start.copy.exists()


def test_without_room_for_the_copy_sunshine_starts_anyway(start, box):  # noqa: F811
    (box.tmp / "cache").write_text("not a folder")
    r = start()
    assert r.stdout.startswith("one %s" % start.program) and "stays on the processor" in r.stderr


def test_the_unit_runs_the_starter_the_package_installs():
    unit = [x for x in (PACKAGE / "sunshine-dropin.conf").read_text().splitlines() if not x.startswith("#")]
    assert unit == ["[Service]", "ExecStart=", "ExecStart=/usr/lib/skillfish/skillfish-sunshine"]
    recipe = (PACKAGE / "pacchetto-encoder.sh").read_text(encoding="utf-8")
    assert '"$P/usr/lib/skillfish/skillfish-sunshine"' in recipe
    assert "app-dev.lizardbyte.app.Sunshine.service.d/skillfish.conf" in recipe


# ------------------------------------------------------------- the installer --
@pytest.fixture
def install(box, monkeypatch):  # noqa: F811
    for v in ("SUDO_USER", "SKILLFISH_USER", "SUNSHINE_DEB"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("LC_ALL", "C")
    good = "sha256:" + hashlib.sha256(b"sunshine").hexdigest()

    def go(names, digest=good, needs="libc6, libminiupnpc18 (>= 2.2.8)", installs=False, lib="library"):
        release = box.tmp / "release"
        release.write_text(json.dumps({"assets": [
            {"name": n, "browser_download_url": "https://x/" + n, "digest": digest} for n in names]}))
        box.fake("id", "echo 0")
        box.fake("curl", 'while [ "$1" != -o ]; do shift; done\n'
                 'case "$3" in *releases/latest) cat "%s" > "$2";; *miniupnpc*) printf %s > "$2";; '
                 '*) printf sunshine > "$2";; esac' % (release, lib))
        box.fake("apt-get", 'case "$*" in "install -s"*) exit %d;; esac' % (0 if installs else 100))
        box.fake("dpkg-deb", "echo '%s'" % needs)
        text = INSTALLER.read_text(encoding="utf-8")
        sha = text.split("LIB_SHA=")[1].split()[0]
        s = box.script(INSTALLER, **{sha: hashlib.sha256(b"library").hexdigest()})
        r = box.run("bash", s)
        return r, [c for c in box.called("apt-get install -y")]
    return go


NAMES = ["sunshine-ubuntu26.10_amd64.deb", "sunshine-debiantrixie_arm64.deb", "sunshine-debianbookworm_amd64.deb",
         "sunshine-debiantrixie_amd64.deb", "sunshine.AppImage"]


def test_the_trixie_package_with_the_library_sid_lost(install, box):  # noqa: F811
    r, done = install(NAMES)
    assert r.returncode == 0, r.stderr
    assert box.called("curl")[1].endswith("https://x/sunshine-debiantrixie_amd64.deb")
    assert len(done) == 1 and "sunshine.deb" in done[0] and "libminiupnpc18.deb" in done[0]
    assert "https://localhost:47990" in r.stdout


@pytest.mark.parametrize("case", [{"installs": True}, {"needs": "libc6, libminiupnpc21"}])
def test_the_library_is_added_only_when_missing(install, case):
    r, done = install(NAMES, **case)
    assert r.returncode == 0 and "libminiupnpc18" not in done[0]


@pytest.mark.parametrize("case", [{"digest": "sha256:" + "0" * 64}, {"lib": "changed"}])
def test_a_file_that_is_not_the_published_one_is_refused(install, case):
    r, done = install(NAMES, **case)
    assert r.returncode == 1 and not done and "not the published one" in r.stderr


def test_a_release_without_a_package_for_us(install):
    r, done = install(["sunshine-debiantrixie_arm64.deb"])
    assert r.returncode == 1 and not done and "no package for this system" in r.stderr
