"""skillfish-plasma-settings: a home that goes from the Plasma of sid to that of Debian 13."""
import importlib.machinery
import importlib.util
import os
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NEWER = """[ActionPlugins][0]
RightButton;NoModifier=org.kde.contextmenu

[Containments][2]
activityId=
formfactor=2
immutability=1
lastScreen=0
location=3
plugin=org.kde.panel

[Containments][2][Applets][7]
immutability=1
plugin=org.kde.plasma.systemtray

[Containments][2][Applets][7][Applets][10]
immutability=1
plugin=org.kde.plasma.clipboard

[Containments][2][Applets][7][Applets][24][Configuration][General]
showPercentage=true

[Containments][2][Applets][7][General]
hiddenItems=org.kde.plasma.brightness

[Containments][21]
formfactor=0
lastScreen=0
plugin=org.kde.plasma.folder

[Containments][21][Wallpaper][org.kde.image][General]
Image=file:///home/player/photo.jpg

[ScreenMapping]
itemsOnDisabledScreens=
"""


@pytest.fixture
def tool():
    loader = importlib.machinery.SourceFileLoader("settings", str(ROOT / "system/usr/local/bin/skillfish-plasma-settings"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("settings", loader))
    loader.exec_module(mod)
    return mod


def test_the_tray_gets_a_number_of_its_own(tool):
    old = tool.older(NEWER)
    groups = {name: lines for name, lines in tool.read(old)}
    assert "SystrayContainmentId=25" in groups["Containments", "2", "Applets", "7", "Configuration"]
    tray = groups["Containments", "25"]
    assert "plugin=org.kde.plasma.private.systemtray" in tray and "location=3" in tray
    assert "plugin=org.kde.plasma.clipboard" in groups["Containments", "25", "Applets", "10"]
    assert "showPercentage=true" in groups["Containments", "25", "Applets", "24", "Configuration", "General"]
    assert "hiddenItems=org.kde.plasma.brightness" in groups["Containments", "25", "General"]
    assert not any(name[:6] == ("Containments", "2", "Applets", "7", "Applets", "10") for name in groups)


def test_the_desktop_of_the_user_is_not_touched(tool):
    old = tool.older(NEWER)
    assert NEWER[NEWER.index("[Containments][21]"):NEWER.index("[ScreenMapping]")] in old
    assert old.endswith("[ScreenMapping]\nitemsOnDisabledScreens=\n")


def test_what_is_already_so_stays_so(tool):
    assert tool.older(tool.older(NEWER)) is None
    assert tool.older("[Containments][1]\nplugin=org.kde.plasma.folder\n") is None


def test_there_and_back(tool, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    settings, aside = tmp_path / tool.NAME, tmp_path / tool.ASIDE
    settings.write_text(NEWER)
    plugin = tmp_path / "old-plasma.so"
    monkeypatch.setattr(tool, "PLUGINS", str(tmp_path / "old-*.so"))
    assert tool.main() == 0
    assert settings.read_text() == NEWER and not aside.exists()          # the newer Plasma: nothing to do
    plugin.touch()
    tool.main()
    assert "SystrayContainmentId=25" in settings.read_text() and aside.read_text() == NEWER
    plugin.unlink()
    tool.main()
    assert settings.read_text() == NEWER and not aside.exists()          # back again: the desktop as it was


def test_an_old_copy_does_not_come_back_years_later(tool, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(tool, "PLUGINS", str(tmp_path / "old-*.so"))
    settings, aside = tmp_path / tool.NAME, tmp_path / tool.ASIDE
    settings.write_text("[Containments][1]\n")
    aside.write_text(NEWER)
    os.utime(aside, (1, 1))
    tool.main()
    assert settings.read_text() == "[Containments][1]\n" and not aside.exists()
