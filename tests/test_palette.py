"""The shared palette: the right theme is recognised, and every text can be read."""
import importlib.util
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "system" / "usr" / "share" / "skillfish" / "palette.py"
SHEETS = [ROOT / "system/usr/local/bin" / n for n in
          ("skillfish-hub", "skillfish-kernel-manager", "skillfish-ai-panel")] + [
    ROOT / "apps/dashboard/skillfish-remote-manager", ROOT / "apps/primo-avvio/skillfish-primo-avvio"]

LIGHT = """[Colors:Window]
BackgroundNormal=239,240,241
ForegroundNormal=35,38,41
[Colors:View]
BackgroundNormal=255,255,255
ForegroundNormal=35,38,41
DecorationFocus=61,174,233
[Colors:Button]
BackgroundNormal=252,252,252
[Colors:Selection]
BackgroundNormal=61,174,233
"""
DARK = LIGHT.replace("239,240,241", "32,35,38").replace("255,255,255", "20,22,24") \
    .replace("35,38,41", "252,252,252").replace("BackgroundNormal=252,252,252", "BackgroundNormal=41,44,48")
# somebody's own scheme, with text that is too faint and a pale yellow accent
FAINT = LIGHT.replace("35,38,41", "150,150,150").replace("61,174,233", "255,240,120")


def load(tmp_path, monkeypatch, user="", defaults=""):
    home = tmp_path / "config"
    (home / "kdedefaults").mkdir(parents=True)
    (home / "kdeglobals").write_text(user, encoding="utf-8")
    (home / "kdedefaults" / "kdeglobals").write_text(defaults, encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    spec = importlib.util.spec_from_file_location("palette_under_test", SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("user, defaults, name", [
    ("[KDE]\nLookAndFeelPackage=org.skillfish.abyss\n", "[General]\nColorScheme=SkillFishAbyss\n", "abyss"),
    ("", "[General]\nColorScheme=SkillFishSteampunk\n", "steampunk"),
    ("[KDE]\nLookAndFeelPackage=org.skillfish.abyss\n", "", "abyss"),
    # our theme, but the user has chosen other colours: the colours win
    ("[General]\nColorScheme=Mine\n[KDE]\nLookAndFeelPackage=org.skillfish.abyss\n" + LIGHT, "", "system"),
    ("[KDE]\nLookAndFeelPackage=org.kde.breeze.desktop\n" + LIGHT, "", "system"),
    ("[Broken\n=;;", "", "steampunk"),
])
def test_theme_is_recognised(tmp_path, monkeypatch, user, defaults, name):
    assert load(tmp_path, monkeypatch, user, defaults).PALETTE["name"] == name


@pytest.mark.parametrize("scheme", ["brass", "abyss", LIGHT, DARK, FAINT])
def test_every_text_can_be_read(tmp_path, monkeypatch, scheme):
    m = load(tmp_path, monkeypatch, "[General]\nColorScheme=Mine\n" + scheme if "[" in scheme else "")
    p = {"brass": m.BRASS, "abyss": m.ABYSS}.get(scheme, m.PALETTE)
    assert set(p) == set(m.BRASS)
    for role, least in (("text", 7), ("text2", 4.5), ("text3", 3), ("accent", 3), ("accent_hi", 4.5)):
        assert m.contrast(p[role], p["card"]) >= least, (role, p[role], p["card"])
        assert m.contrast(p[role], p["bg"]) >= least * 0.9, (role, "on the window")
    assert m.contrast(p["primary_text"], p["primary"]) >= 4.5
    assert m.contrast(p["text"], p["button"]) >= 4.5
    assert m.contrast(p["accent"], p["selected"]) >= 2.8
    assert m.contrast(p["on_accent"], p["accent"]) >= 4.5 or p["name"] == "system"
    for role in m.HUES:
        assert m.contrast(p[role], p["card"]) >= 3, (role, p[role])


def test_restyle_leaves_brass_alone_and_knows_every_colour(tmp_path, monkeypatch):
    m = load(tmp_path, monkeypatch, "[General]\nColorScheme=Mine\n" + LIGHT)
    unknown = set()
    for path in SHEETS:
        text = path.read_text(encoding="utf-8")
        assert m.restyle(text, m.BRASS) == text
        # the constants at the top of the first-run window are the fallback without palette.py
        text = re.sub(r"(?m)^[A-Z_0-9]+ = \"#\w+\"$", "", text)
        for c in set(re.findall(r"#[0-9a-fA-F]{6}\b", m.restyle(text, dict(m.ABYSS, name="other")))):
            if c.lower() not in {v for v in m.ABYSS.values() if isinstance(v, str)} | {"#ffffff", "#101010"}:
                unknown.add((path.name, c))
    assert unknown == set()
