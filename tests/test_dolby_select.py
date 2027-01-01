"""The Dolby output follows the WirePlumber that is installed, and goes off with
one we do not know, instead of holding the updates back."""
import hashlib
import os
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1] / "system"
SELECT = ROOT / "usr/lib/skillfish/skillfish-dolby-select"
OURS = ROOT / "usr/share/skillfish-audio-dolby"

pytestmark = pytest.mark.skipif(os.name == "nt", reason="POSIX shell only")

LINKS = ("usr/local/share/wireplumber/scripts/monitors/alsa.lua",
         "usr/share/wireplumber/wireplumber.conf.d/50-bc250-audio.conf",
         "usr/share/pipewire/pipewire.conf.d/60-bc250-ac3-output.conf")


@pytest.fixture
def box(tmp_path):
    shutil.copytree(OURS, tmp_path / "usr/share/skillfish-audio-dolby")
    stock = tmp_path / "usr/share/wireplumber/scripts/monitors/alsa.lua"
    stock.parent.mkdir(parents=True)

    def wireplumber(text):
        """Install a WirePlumber whose original script is this text, known as 0.5.21."""
        stock.write_text(text)
    table = tmp_path / "usr/share/skillfish-audio-dolby/stock.sha256"
    table.write_text("%s  alsa-0.5.12.lua\n%s  alsa-0.5.21.lua\n"
                     % tuple(hashlib.sha256(t).hexdigest() for t in (b"old", b"new")))

    def run(*args, lang="C"):
        return subprocess.run(["sh", str(SELECT), *args], capture_output=True, text=True,
                              env={**os.environ, "DOLBY_ROOT": str(tmp_path), "LC_ALL": lang})
    return tmp_path, wireplumber, run


def _links(tmp_path):
    return [os.readlink(tmp_path / l) if (tmp_path / l).is_symlink() else None for l in LINKS]


def test_each_wireplumber_gets_its_script(box):
    tmp_path, wireplumber, run = box
    for text, script in (("new", "alsa-0.5.21.lua"), ("old", "alsa-0.5.12.lua")):
        wireplumber(text)
        assert run().returncode == 0
        assert _links(tmp_path) == ["/usr/share/skillfish-audio-dolby/" + f
                                    for f in (script, "wireplumber.conf", "pipewire.conf")]
        assert run("--status").stdout.strip() == "on " + script


def test_an_unknown_wireplumber_switches_it_off_and_does_not_fail(box):
    tmp_path, wireplumber, run = box
    wireplumber("new")
    run()
    wireplumber("from the future")
    assert run("--status").returncode == 1       # dpkg has not told us yet
    r = run()
    assert r.returncode == 0 and "not one we know yet" in r.stderr
    assert _links(tmp_path) == [None, None, None]
    assert run("--status").stdout.strip() == "off"
    wireplumber("new")
    run()
    assert None not in _links(tmp_path)


def test_a_file_of_the_user_is_not_taken_away(box):
    tmp_path, wireplumber, run = box
    mine = tmp_path / LINKS[1]
    mine.parent.mkdir(parents=True)
    mine.write_text("mine")
    wireplumber("unknown")
    run()
    run("--remove")
    assert mine.read_text() == "mine"


def test_the_table_names_scripts_that_exist_and_say_their_version():
    lines = (OURS / "stock.sha256").read_text().splitlines()
    names = {l.split("  ")[1] for l in lines}
    assert names == {f.name for f in OURS.glob("alsa-*.lua")}
    for name in names:
        version = name[len("alsa-"):-len(".lua")]
        text = (OURS / name).read_text(encoding="utf-8")
        assert "Rebased on the stock WirePlumber %s " % version in text
        assert "<<<<<<<" not in text and ">>>>>>>" not in text
