"""SkillFish Abyss: complete where it must be, and nothing more than that."""
import os
import pathlib
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ICONS = ROOT / "theme" / "icons" / "SkillFishAbyss"
HICOLOR = ROOT / "system" / "usr" / "share" / "icons" / "hicolor"
ENV = ROOT / "system" / "etc" / "xdg" / "plasma-workspace" / "env" / "skillfish-qt-style.sh"


def names(folder):
    return {p.stem for p in folder.rglob("*") if p.suffix in (".svg", ".png")}


def test_every_app_of_ours_has_its_icon():
    # a missing "skillfish-x" would silently fall back to "skillfish", the fish
    ours = {n for n in names(HICOLOR) if n.startswith("skillfish")}
    assert ours - names(ICONS) == set()


def test_no_other_app_is_overridden():
    apps = names(ICONS / "scalable" / "apps") | names(ICONS / "256x256")
    assert {n for n in apps if not n.startswith(("skillfish", "start-here"))} == set()


def test_svgs_use_only_what_qt_draws():
    allowed = {"svg", "defs", "linearGradient", "radialGradient", "stop", "path", "rect", "circle"}
    for f in ICONS.rglob("*.svg"):
        text = f.read_text(encoding="utf-8")
        tags = {e.tag.split("}")[1] for e in ET.fromstring(text).iter()}
        assert tags <= allowed, (f.name, tags - allowed)
        assert set(re.findall(r"url\(#(\w+)\)", text)) <= set(re.findall(r'id="(\w+)"', text)), f.name


def test_index_lists_every_folder():
    index = (ICONS / "index.theme").read_text(encoding="utf-8")
    listed = set(re.search(r"^Directories=(.*)$", index, re.M).group(1).split(","))
    there = {"/".join(p.relative_to(ICONS).parts[:2]) for p in ICONS.rglob("*") if p.suffix in (".svg", ".png")}
    assert listed == there
    assert all(f"[{d}]" in index for d in listed)


@pytest.mark.skipif(os.name == "nt" or not shutil.which("sh"), reason="needs a POSIX shell")
@pytest.mark.parametrize("user, defaults, expected", [
    ("[KDE]\nwidgetStyle=kvantum\n", None, "kvantum"),
    ("[KDE]\nwidgetStyle=Breeze\n", None, "Breeze"),
    ("[General]\nwidgetStyle=wrong\n[KDE]\ncontrast=4\n", "[KDE]\nwidgetStyle=Breeze\n", "Breeze"),
    (None, None, "kvantum"),
])
def test_the_style_follows_the_theme(tmp_path, user, defaults, expected):
    conf = tmp_path / ".config"
    (conf / "kdedefaults").mkdir(parents=True)
    if user:
        (conf / "kdeglobals").write_text(user)
    if defaults:
        (conf / "kdedefaults" / "kdeglobals").write_text(defaults)
    env = {"HOME": str(tmp_path), "PATH": os.environ["PATH"], "QT_STYLE_OVERRIDE": "kvantum"}
    out = subprocess.run(["sh", "-c", f'. "{ENV}"; printf %s "$QT_STYLE_OVERRIDE"'],
                         env=env, capture_output=True, text=True, check=True).stdout
    assert out == expected
