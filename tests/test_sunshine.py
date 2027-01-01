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
    monkeypatch.setenv("XDG_CONFIG_HOME", str(box.tmp / "config"))

    def go(bc250=True, desktop="kwin_x11", version="one", addresses=""):
        program.write_text('#!/bin/sh\necho "%s $0 $*"\n' % version)
        program.chmod(0o755)
        box.fake("is-bc250", "exit %d" % (0 if bc250 else 1))
        box.fake("pgrep", 'case "$*" in *"-x %s") exit 0;; esac; exit 1' % desktop)
        box.fake("hostname", '[ -z "$1" ] && echo board || echo "%s"' % addresses if addresses else "exit 1")
        s = box.script(PACKAGE / "skillfish-sunshine", **{
            "/usr/bin/sunshine": program, "/usr/local/bin/skillfish-is-bc250": box.bin / "is-bc250"})
        return box.run("sh", s, "a b", "c")
    go.program, go.copy = program, box.tmp / "cache/skillfish/sunshine"
    return go


def test_on_the_board_desktop_it_runs_from_a_plain_copy(start):
    r = start()
    assert r.stdout == "one %s a b c capture=x11\n" % start.copy
    assert start.copy.stat().st_mode & 0o777 == 0o700
    assert start.copy.name == "sunshine"            # the driver knows Sunshine by this name


@pytest.mark.parametrize("line, added", [
    ("capture = kms", False), ("capture=x11", False), ("# capture = kms", True), ("encoder = vaapi", True)])
def test_the_capture_the_user_chose_is_kept(start, box, line, added):  # noqa: F811
    conf = box.tmp / "config/sunshine/sunshine.conf"
    conf.parent.mkdir(parents=True)
    conf.write_text("fps = 60\n%s\n" % line)
    assert start().stdout.endswith("capture=x11\n") is added


@pytest.mark.parametrize("conf, added", [
    (None, 47990), ("port = 48100\n", 48101), ("port = abc\n", 47990), ("csrf_allowed_origins = https://mine\n", None)])
def test_the_settings_page_answers_from_another_computer(start, box, conf, added):  # noqa: F811
    if conf:
        path = box.tmp / "config/sunshine/sunshine.conf"
        path.parent.mkdir(parents=True)
        path.write_text(conf)
    for where in ({}, {"bc250": False}):
        out = start(addresses="192.168.1.9 fd00::9 ", **where).stdout
        if added is None:
            assert "csrf" not in out                # the list of the user is not touched
        else:
            hosts = ("192.168.1.9", "[fd00::9]", "board", "board.local")
            assert "csrf_allowed_origins=" + ",".join("https://%s:%d" % (h, added) for h in hosts) in out.split()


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

    def go(names, digest=good, needs="libc6, libminiupnpc18 (>= 2.2.8)", installs=False, gone=("libminiupnpc18",), trixie=True):
        release = box.tmp / "release"
        release.write_text(json.dumps({"assets": [
            {"name": n, "browser_download_url": "https://x/" + n, "digest": digest} for n in names]}))
        box.fake("id", "echo 0")
        box.fake("curl", 'while [ "$1" != -o ]; do shift; done\n'
                 'case "$3" in *releases/latest) cat "%s" > "$2";; *) printf sunshine > "$2";; esac' % release)
        box.fake("apt-get", 'case "$*" in "install -s"*) exit %d;; *" download "*) ;; *) exit 0;; esac\n'
                 'while [ "$1" != download ]; do shift; done; shift\n'
                 'for p; do : > "$p.deb"; done; exit %d' % (0 if installs else 100, 0 if trixie else 100))
        box.fake("apt-cache", 'case "$*" in\n"showpkg libcurl4") printf "Provides: \\nReverse Provides: \\nlibcurl4t64 8\\n";;\n'
                 'showpkg*) printf "Provides: \\nReverse Provides: \\n";;\n%s) echo "  Candidate: (none)";;\n'
                 '*) echo "  Candidate: 1";;\nesac' % "|".join('"policy %s"' % g for g in gone))
        box.fake("dpkg-deb", "echo '%s'" % needs)
        r = box.run("bash", box.script(INSTALLER))
        return r, [c for c in box.called("apt-get install -y")]
    return go


NAMES = ["sunshine-ubuntu26.10_amd64.deb", "sunshine-debiantrixie_arm64.deb", "sunshine-debianbookworm_amd64.deb",
         "sunshine-debiantrixie_amd64.deb", "sunshine.AppImage"]


def test_the_trixie_package_with_the_libraries_sid_lost(install, box):  # noqa: F811
    r, done = install(NAMES, needs="openssl | libssl3, libcurl4, libminiupnpc18 (>= 2.2.8), libssl3t64:amd64 (>= 3.0.0), libc6",
                      gone=("libminiupnpc18", "libssl3", "libssl3t64", "libcurl4"))
    assert r.returncode == 0, r.stderr
    asked = [c for c in box.called("apt-get") if " download " in c]
    assert len(asked) == 1 and asked[0].endswith(" download libminiupnpc18 libssl3t64")    # openssl is still there
    assert "SourceParts=/dev/null" in asked[0]          # trixie never enters the lists of the system
    assert box.called("curl")[1].endswith("https://x/sunshine-debiantrixie_amd64.deb")
    assert len(done) == 1 and "sunshine.deb" in done[0] and "libminiupnpc18.deb" in done[0] and "libssl3t64.deb" in done[0]
    assert "https://localhost:47990" in r.stdout


@pytest.mark.parametrize("case", [{"installs": True}, {"gone": ("libnothing",)}])
def test_the_library_is_added_only_when_missing(install, case):
    r, done = install(NAMES, **case)
    assert r.returncode == 0 and "libminiupnpc18" not in done[0]


def test_a_file_that_is_not_the_published_one_is_refused(install):
    r, done = install(NAMES, digest="sha256:" + "0" * 64)
    assert r.returncode == 1 and not done and "not the published one" in r.stderr


def test_without_trixie_nothing_is_installed(install):
    r, done = install(NAMES, trixie=False)
    assert r.returncode == 1 and not done and "check the network" in r.stderr


def test_a_release_without_a_package_for_us(install):
    r, done = install(["sunshine-debiantrixie_arm64.deb"])
    assert r.returncode == 1 and not done and "no package for this system" in r.stderr
