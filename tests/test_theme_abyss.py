"""SkillFish Abyss: complete where it must be, and nothing more than that."""
import importlib.machinery
import importlib.util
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


def command():
    loader = importlib.machinery.SourceFileLoader("sf_theme", str(ROOT / "system/usr/local/bin/skillfish-theme"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("sf_theme", loader))
    loader.exec_module(module)
    return module


def test_there_and_back_gives_the_same_files():
    theme = command()
    skel = ROOT / "system" / "etc" / "skel" / ".config"
    for name, pairs in (("gtk-3.0/gtk.css", theme.GTK), ("gtk-4.0/gtk.css", theme.GTK)):
        brass = (skel / name).read_text(encoding="utf-8")
        abyss = theme.recolour(brass, pairs, "abyss")
        assert not re.search("d8a849|216,168,73|1a130a", abyss, re.I)
        assert theme.recolour(abyss, pairs, "steampunk") == brass
        assert theme.recolour(abyss, pairs, "abyss") == abyss


def test_only_our_colours_and_pictures_change(tmp_path, monkeypatch):
    theme = command()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    ran = []
    monkeypatch.setattr(theme, "run", lambda *c: ran.append(c) or 0)
    (tmp_path / "conky").mkdir()
    (tmp_path / "conky" / "skillfish.conf").write_text("default_color = 'D8A849', color3 = 'FF00AA'")
    (tmp_path / "plasma-org.kde.plasma.desktop-appletsrc").write_text("Image=file:///home/me/cat.jpg\n")
    (tmp_path / "kscreenlockerrc").write_text("Image=/usr/share/wallpapers/SkillFishOS/contents/images/3840x2160.png\n")
    theme.take_along("abyss")
    assert (tmp_path / "conky" / "skillfish.conf").read_text() == "default_color = '2fb8a6', color3 = 'FF00AA'"
    assert not [c for c in ran if c[0] == "plasma-apply-wallpaperimage"]
    assert [c for c in ran if "kscreenlockerrc" in c and c[-1].endswith("SkillFishAbyss/contents/images/3840x2160.jpg")]


def test_a_change_made_in_system_settings_is_finished_once(tmp_path, monkeypatch):
    theme = command()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    done = []
    monkeypatch.setattr(theme, "take_along", done.append)
    (tmp_path / "kdeglobals").write_text("[KDE]\nLookAndFeelPackage=org.skillfish.steampunk\n")
    theme.sync()
    assert done == []                       # brass is where every home starts
    (tmp_path / "kdeglobals").write_text("[KDE]\nLookAndFeelPackage=org.kde.breeze.desktop\n")
    theme.sync()
    assert done == []                       # not ours, not our business
    (tmp_path / "kdeglobals").write_text("[KDE]\nLookAndFeelPackage=org.skillfish.abyss\n")
    theme.sync()
    assert done == ["abyss"]
    (tmp_path / "skillfish-theme-applied").write_text("abyss\n")
    theme.sync()
    assert done == ["abyss"]


def test_the_pictures_named_are_there():
    theme = command()
    for data in theme.THEMES.values():
        found = [p for p in ROOT.rglob(f"{data['wallpaper']}/contents/images/{data['picture']}") if ".git" not in p.parts]
        assert found, data["wallpaper"]
