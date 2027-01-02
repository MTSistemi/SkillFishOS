"""The themes next to the brass one: complete where they must be, and nothing more."""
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
LOOKS = ["Abyss", "Coral", "Medusa", "Pearl"]
HICOLOR = ROOT / "system" / "usr" / "share" / "icons" / "hicolor"
ENV = ROOT / "system" / "etc" / "xdg" / "plasma-workspace" / "env" / "skillfish-qt-style.sh"


def names(folder):
    return {p.stem for p in folder.rglob("*") if p.suffix in (".svg", ".png")}


@pytest.fixture(params=LOOKS)
def icons(request):
    return ROOT / "theme" / "icons" / ("SkillFish" + request.param)


def test_every_app_of_ours_has_its_icon(icons):
    # a missing "skillfish-x" would silently fall back to "skillfish", the fish
    ours = {n for n in names(HICOLOR) if n.startswith("skillfish")}
    assert ours - names(icons) == set()
    assert names(icons / "scalable" / "places") == names(ROOT / "theme/icons/SkillFishAbyss/scalable/places")
    assert names(icons / "22x22" / "places") == names(icons / "scalable" / "places")


def test_an_icon_is_a_drawing_or_a_picture_in_every_size(icons):
    drawn = names(icons / "scalable" / "apps")
    for size in (22, 32, 48, 64, 128, 256):
        pictures = names(icons / f"{size}x{size}" / "apps")
        assert pictures == names(icons / "256x256") and not pictures & drawn


def test_no_other_app_is_overridden(icons):
    apps = names(icons / "scalable" / "apps") | names(icons / "256x256")
    system = {"org.kde.dolphin", "system-file-manager", "preferences-system", "systemsettings", "utilities-terminal"}
    assert {n for n in apps if not n.startswith(("skillfish", "start-here"))} == system


def test_svgs_use_only_what_qt_draws(icons):
    allowed = {"svg", "defs", "style", "linearGradient", "radialGradient", "stop", "path", "rect", "circle"}
    for f in icons.rglob("*.svg"):
        text = f.read_text(encoding="utf-8")
        tags = {e.tag.split("}")[1] for e in ET.fromstring(text).iter()}
        assert tags <= allowed, (f.name, tags - allowed)
        assert set(re.findall(r"url\(#(\w+)\)", text)) <= set(re.findall(r'id="(\w+)"', text)), f.name


def test_index_lists_every_folder(icons):
    index = (icons / "index.theme").read_text(encoding="utf-8")
    listed = set(re.search(r"^Directories=(.*)$", index, re.M).group(1).split(","))
    there = {"/".join(p.relative_to(icons).parts[:2]) for p in icons.rglob("*") if p.suffix in (".svg", ".png")}
    assert listed == there
    assert all(f"[{d}]" in index for d in listed)


@pytest.mark.skipif(os.name == "nt" or not shutil.which("sh"), reason="needs a POSIX shell")
def test_in_plasma_the_theme_decides_and_not_a_variable(tmp_path):
    """A name in those variables beats the theme: Dolphin stayed brown after a change."""
    conf = tmp_path / ".config"
    (conf / "kdedefaults").mkdir(parents=True)

    def session(**env):
        out = subprocess.run(["sh", "-c", f'. "{ENV}"; env'], capture_output=True, text=True, check=True,
                             env={"HOME": str(tmp_path), "PATH": os.environ["PATH"], **env}).stdout
        return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)

    ours = {k: v for k, v in re.findall(r"^(\w+)=(.*)$", (
        ROOT / "system/etc/skel/.config/environment.d/20-theme.conf").read_text(encoding="utf-8"), re.M)}
    assert ours == {"QT_STYLE_OVERRIDE": "kvantum"}
    # a home from before: the GNOME programs look broken even with that variable empty
    old = conf / "environment.d" / "20-theme.conf"
    old.parent.mkdir()
    old.write_text("# ours\nQT_STYLE_OVERRIDE=kvantum\nGTK_THEME=Adwaita-dark\nMINE=1\n")
    ours["GTK_THEME"] = "Adwaita-dark"
    (conf / "kdedefaults" / "kcminputrc").write_text("[Mouse]\ncursorTheme=breeze_cursors\n")
    now = session(**ours)
    assert now["QT_STYLE_OVERRIDE"] == "" and "GTK_THEME" not in now and now["XCURSOR_THEME"] == "breeze_cursors"
    assert old.read_text() == "# ours\nQT_STYLE_OVERRIDE=kvantum\nMINE=1\n"
    (conf / "kcminputrc").write_text("[Keyboard]\ncursorTheme=no\n[Mouse]\ncursorTheme=Mine\n")
    now = session(QT_STYLE_OVERRIDE="Fusion", GTK_THEME="Other")
    assert (now["QT_STYLE_OVERRIDE"], now["GTK_THEME"], now["XCURSOR_THEME"]) == ("Fusion", "Other", "Mine")


def command():
    loader = importlib.machinery.SourceFileLoader("sf_theme", str(ROOT / "system/usr/local/bin/skillfish-theme"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("sf_theme", loader))
    loader.exec_module(module)
    return module


def test_there_and_back_gives_the_same_files():
    """Through all the themes one after the other, and home again."""
    theme = command()
    skel = ROOT / "system" / "etc" / "skel" / ".config"
    for name, colours in (("gtk-3.0/gtk.css", theme.GTK), ("gtk-4.0/gtk.css", theme.GTK), ("conky/skillfish.conf", theme.HUD)):
        brass = (skel / name).read_text(encoding="utf-8")
        text = theme.recolour(brass, colours, "steampunk")
        assert text == brass
        for look in ("abyss", "coral", "medusa", "pearl"):
            text = theme.recolour(text, colours, look)
            assert not re.search("d8a849|216,168,73|1a130a", text, re.I) and theme.recolour(text, colours, look) == text
            assert theme.THEMES[look]["accent"].lstrip("#") in text.lower()
        assert theme.recolour(text, colours, "steampunk").lower() == brass.lower()


def test_a_colour_has_one_place_only():
    """With the same colour in two places there would be no way back."""
    theme = command()
    for colours in (theme.HUD, theme.GTK):
        assert set(colours) == set(theme.THEMES)
        place = {}
        for row in colours.values():
            for n, colour in enumerate(row):
                assert place.setdefault(colour, n) == n, colour
            assert len(set(row)) == len(row)


@pytest.mark.parametrize("look", LOOKS[1:])
def test_what_the_generator_makes_is_what_is_kept(look, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "system/usr/share/skillfish"))
    spec = importlib.util.spec_from_file_location("make_theme", ROOT / "theme" / "make-theme.py")
    make = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make)
    name, palette = look.lower(), make.pal.OWN[look.lower()]
    kept = (ROOT / "theme" / "color-scheme" / f"SkillFish{look}.colors").read_text(encoding="utf-8")
    assert make.scheme(name, palette) == kept
    for file, text in make.look(name).items():
        assert (ROOT / "theme/look-and-feel" / f"org.skillfish.{name}" / file).read_text(encoding="utf-8") == text
    assert command().THEMES[name]["accent"] == palette["accent"]
    # every text of the scheme can be read where it stands
    for block in kept.split("\n\n"):
        row = dict(re.findall(r"^(\w+)=([\d,]+)$", block, re.M))
        if "BackgroundNormal" in row:
            hexa = {k: make.pal.hexa(int(x) for x in v.split(",")) for k, v in row.items()}
            assert make.pal.contrast(hexa["ForegroundNormal"], hexa["BackgroundNormal"]) >= 4.5, block[:30]
            for key in ("ForegroundInactive", "ForegroundLink", "ForegroundNegative", "ForegroundPositive"):
                assert make.pal.contrast(hexa[key], hexa["BackgroundNormal"]) >= 3, (block[:30], key)


def konsole(look):
    text = (ROOT / "theme" / "konsole" / f"SkillFish{look}.colorscheme").read_text(encoding="utf-8")
    return text, {k: "#%02x%02x%02x" % tuple(int(x) for x in v.split(",")) for k, v in re.findall(r"^\[(\w+)\]\nColor=([\d,]+)$", text, re.M)}


@pytest.mark.parametrize("look", LOOKS)
def test_the_terminal_of_a_theme_can_be_read(look, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "system/usr/share/skillfish"))
    spec = importlib.util.spec_from_file_location("make_theme", ROOT / "theme" / "make-theme.py")
    make = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make)
    text, colours = konsole(look)
    assert text == make.terminal(look.lower(), make.pal.OWN[look.lower()])
    assert (ROOT / "theme/konsole" / f"SkillFish{look}.profile").read_text(encoding="utf-8") == make.profile(look.lower())
    for key, colour in colours.items():
        least = 3 if "Faint" in key or key == "Color7" else 4.5
        if not key.startswith(("Background", "Color0")):
            assert make.pal.contrast(colour, colours["Background"]) >= least, key


@pytest.mark.parametrize("written, moves", [
    (None, True), ("[MainWindow]\nState=AAA\n", True), ("[Desktop Entry]\nDefaultProfile=SkillFishSteampunk.profile\n", True),
    ("[Desktop Entry]\nDefaultProfile=Mine.profile\n", False)])
def test_a_terminal_profile_of_the_user_stays(tmp_path, monkeypatch, written, moves):
    theme, ran = command(), []
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(theme, "run", lambda *c: ran.append(c) or 0)
    if written:
        (tmp_path / "konsolerc").write_text(written)
    theme.terminal("coral")
    assert [c[-1] for c in ran] == (["SkillFishCoral.profile"] if moves else [])
    for name in theme.THEMES:
        profile = (ROOT / "theme/konsole" / f"SkillFish{name.capitalize()}.profile").read_text(encoding="utf-8")
        assert (ROOT / "theme/konsole" / (re.search(r"^ColorScheme=(.*)$", profile, re.M).group(1) + ".colorscheme")).is_file()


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
    assert [c[-1] for c in ran if "konsolerc" in c] == ["SkillFishAbyss.profile"]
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


@pytest.mark.parametrize("accepted", [True, False])
def test_the_accent_is_written_before_the_theme(tmp_path, monkeypatch, accepted):
    """The panel of Plasma 6.3 keeps the accent it finds when the theme changes."""
    theme, calls = command(), []
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "kdeglobals").write_text("[KDE]\nLookAndFeelPackage=org.skillfish.abyss\n")
    monkeypatch.setattr(theme.pathlib.Path, "is_dir", lambda self: True)

    def run(*c):
        calls.append(c)
        return int(c[0] == "plasma-apply-lookandfeel" and not accepted)
    monkeypatch.setattr(theme, "run", run)
    assert theme.change("coral") == (0 if accepted else 1)
    applied = next(i for i, c in enumerate(calls) if c[0] == "plasma-apply-lookandfeel")
    accents = [c[-1] for c in calls if "AccentColor" in c]
    assert "AccentColor" in calls[applied - 1] and accents[0] == "255,107,92"
    assert accents[-1] == ("255,107,92" if accepted else "47,184,166")


def login():
    loader = importlib.machinery.SourceFileLoader("sf_login", str(ROOT / "system/usr/local/bin/skillfish-login-theme"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("sf_login", loader))
    loader.exec_module(module)
    return module


BRASS_LOGIN = ROOT / "system/usr/share/sddm/themes/skillfish-brass"


@pytest.mark.skipif(os.name == "nt", reason="needs the users of a Unix system")
def test_the_login_screen_wears_the_theme_of_the_last_user(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "system/usr/share/skillfish"))
    tool = login()
    home, theme = tmp_path / "anna", tmp_path / "login"
    (home / ".config").mkdir(parents=True)
    theme.mkdir()
    people = {"anna": type("P", (), {"pw_dir": str(home), "pw_uid": 1000})}
    monkeypatch.setattr(tool.pwd, "getpwnam", lambda n: people[n])
    monkeypatch.setattr(tool.pwd, "getpwall", lambda: list(people.values()))
    monkeypatch.setattr(tool, "LOGIN", theme)
    monkeypatch.setattr(tool, "STATE", tmp_path / "state.conf")
    monkeypatch.setattr(tool, "WALLPAPERS", tmp_path / "wallpapers")
    for look in LOOKS:
        picture = tmp_path / "wallpapers" / f"SkillFish{look}" / "contents/images/3840x2160.jpg"
        picture.parent.mkdir(parents=True)
        picture.touch()
    user = theme / "theme.conf.user"

    def wears(scheme, last="[Last]\nUser=anna \n"):
        (home / ".config/kdeglobals").write_text(f"[General]\nColorScheme={scheme}\n")
        (tmp_path / "state.conf").write_text(last)
        assert tool.main() == 0
        return user.read_text() if user.exists() else None

    keys = set(re.findall(r"^(\w+)=", (BRASS_LOGIN / "theme.conf").read_text(encoding="utf-8"), re.M))
    for look in LOOKS:
        text = wears("SkillFish" + look)
        assert set(re.findall(r"^(\w+)=", text, re.M)) == keys
        assert f"accent={command().THEMES[look.lower()]['accent']}\n" in text and f"SkillFish{look}/" in text
    assert wears("SkillFishSteampunk") is None
    assert wears("SkillFishCoral", "") is not None          # nobody logged in yet, and there is one user only
    assert wears("SomebodyElse") is None
    people["bob"] = people["anna"]
    assert wears("SkillFishCoral", "[Last]\nUser=gone\n") is None
    user.write_text("[General]\naccent=#123456\n")          # written by hand
    assert wears("SkillFishCoral") == "[General]\naccent=#123456\n"


def test_the_login_screen_speaks_nine_languages():
    text = (BRASS_LOGIN / "Main.qml").read_text(encoding="utf-8")
    for block in re.findall(r"property var txt(\w+): \{(.*?)\}", text, re.S):
        assert set(re.findall(r'"(\w\w)":', block[1])) == {"en", "it", "pl", "uk", "ru", "es", "pt", "de", "fr"}, block[0]
    assert "errata" not in re.sub(r"property var txt\w+: \{.*?\}", "", text, flags=re.S)
    asked = set(re.findall(r'of\("(\w+)"', text))
    assert asked == set(re.findall(r"^(\w+)=", (BRASS_LOGIN / "theme.conf").read_text(encoding="utf-8"), re.M))


def test_from_a_console_the_kde_commands_read_what_the_theme_says(monkeypatch, tmp_path):
    theme = command()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    ours = str(tmp_path / "kdedefaults")
    for before, after in (("", ours + ":/etc/xdg"), ("/etc/xdg:/opt/x", ours + ":/etc/xdg:/opt/x"), (f"{ours}:/etc/xdg", f"{ours}:/etc/xdg")):
        monkeypatch.setenv("XDG_CONFIG_DIRS", before)
        theme.session_settings()
        assert theme.os.environ["XDG_CONFIG_DIRS"] == after


@pytest.mark.parametrize("there", (True, False))
def test_the_panel_is_not_running_while_its_file_changes(tmp_path, monkeypatch, there):
    """Conky rereads the file by itself and can die doing it: seen on the board."""
    theme = command()
    conf = tmp_path / "skillfish.conf"
    conf.write_text("default_color = 'D8A849',\n", encoding="utf-8")
    steps = []

    def run(*c):
        steps.append((c[0], conf.read_text(encoding="utf-8")))
        return 0 if there or c[0] != "pgrep" else 1
    monkeypatch.setattr(theme, "run", run)
    monkeypatch.setattr(theme.os, "getuid", lambda: 1000, raising=False)
    theme.panel(conf, "medusa")
    after = conf.read_text(encoding="utf-8")
    assert "D8A849" not in after
    if there:
        assert [s[0] for s in steps] == ["pgrep", "pkill", "systemd-run"]
        assert "D8A849" in steps[1][1] and steps[2][1] == after
    else:
        assert [s[0] for s in steps] == ["pgrep"]


def test_the_terminals_already_open_take_the_new_colours(monkeypatch):
    theme, said = command(), []
    windows = {"/Sessions/1": "SkillFish Abyss", "/Sessions/2": "My own", "/Sessions/3": "SkillFish Pearl",
               "/Windows/1": "SkillFish Abyss"}

    def answer(speak, service="", path="", method=""):
        if not service:
            return " org.kde.konsole-41\n org.kde.plasmashell\n:1.7"
        assert service == "org.kde.konsole-41"
        return windows[path] if path else "\n".join(["/", "/Sessions", *windows, "/konsole/MainWindow_1"])
    monkeypatch.setattr(theme, "qdbus", lambda: "qdbus6")
    monkeypatch.setattr(theme, "answer", answer)
    monkeypatch.setattr(theme, "run", lambda *c: said.append(c[2:]))
    theme.open_terminals("SkillFish Pearl")
    assert said == [("/Sessions/1", "org.kde.konsole.Session.setProfile", "SkillFish Pearl"),
                    ("/Windows/1", "org.kde.konsole.Window.setDefaultProfile", "SkillFish Pearl")]
    monkeypatch.setattr(theme, "qdbus", lambda: None)
    theme.open_terminals("SkillFish Coral")
    assert len(said) == 2


def test_the_name_of_a_theme_is_the_one_of_its_terminal_profile():
    for key, data in command().THEMES.items():
        text = (ROOT / f"theme/konsole/SkillFish{key.capitalize()}.profile").read_text(encoding="utf-8")
        assert f"\nName={data['name']}\n" in text


def test_the_panel_does_not_reread_its_file():
    made = (ROOT / "system/usr/local/bin/skillfish-hud-config").read_text(encoding="utf-8")
    assert "disable_auto_reload = true," in made


def test_no_property_is_named_like_a_signal_handler():
    """QML reads "onAccent" as what to do at the signal "accent": the colour was never
    there, and the words on the login button were black on blue in the light theme."""
    for file in (ROOT / "system").rglob("*.qml"):
        assert not re.search(r"property\s+\w+\s+on[A-Z]", file.read_text(encoding="utf-8")), file
