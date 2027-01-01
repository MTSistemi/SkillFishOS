"""Every sentence of the other applications is in the shared dictionaries too.

test_cc_strings.py looks at the Control Center; here are the windows of their
own, the commands for the terminal, and the list of emulators, which is data.
"""
import ast
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DICTIONARIES = ROOT / "system" / "usr" / "share" / "skillfish" / "i18n"
LANGUAGES = ["de", "es", "fr", "pl", "pt", "ru", "uk"]
APPS = [
    "apps/hub/skillfish-hub",
    "apps/hud/skillfish-hud-editor",
    "apps/dashboard/skillfish-remote-manager",
    "apps/first-boot/skillfish-install",
    "apps/first-boot/skillfish-primo-avvio",
    "system/usr/share/skillfish/last_resort.py",
    "system/usr/local/bin/skillfish-memcfg",
    "system/usr/local/bin/skillfish-theme",
    "system/usr/local/bin/skillfish-grub-passphrase",
    "system/usr/local/bin/skillfish-move",
    "packages/skillfish-mesa-gfx1013/skillfish-mesa",
]
SCRIPTS = [
    "system/usr/bin/skillfish-scx",
    "system/usr/local/bin/skillfish-acpi-pstates",
    "system/usr/local/bin/skillfish-coreunlock-efi",
    "system/usr/local/bin/skillfish-cu",
    "system/usr/local/bin/skillfish-freeze-notify.sh",
    "system/usr/local/bin/skillfish-hud-bt",
    "system/usr/local/bin/skillfish-hud-val",
    "system/usr/local/bin/skillfish-info",
    "system/usr/local/bin/skillfish-iso-mount",
    "system/usr/local/bin/skillfish-rollback",
    "system/usr/local/bin/skillfish-unsloth-update",
    "scripts/install-emudeck.sh",
    "scripts/install-emulators.sh",
]
WORD = r"""(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|([\w.:]+))"""
PAIR = re.compile(r"\bLf? " + WORD + r"\s+(?:\\\n\s*)?" + WORD)
HOLDERS = re.compile(r"%(?:%|[-0-9.]*[sdfgx])")


def sentences(name):
    out = {}
    for n in ast.walk(ast.parse((ROOT / name).read_text(encoding="utf-8"))):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "L" and len(n.args) == 2
                and all(isinstance(a, ast.Constant) for a in n.args)):
            out[n.args[1].value] = n.lineno
    return out


def table(lang):
    return json.loads((DICTIONARIES / (lang + ".json")).read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("name", APPS)
def test_the_window_speaks_the_language(name, lang):
    known, words = sentences(name), table(lang)
    assert known
    assert {line: s for s, line in known.items() if s not in words} == {}
    assert [s for s in known if HOLDERS.findall(s) != HOLDERS.findall(words[s])] == []


@pytest.mark.parametrize("name", SCRIPTS)
def test_the_command_speaks_every_language(name):
    said = [m.group(4) or m.group(5) or m.group(6) or "" for m in PAIR.finditer((ROOT / name).read_text(encoding="utf-8"))]
    # not the list of the emulators, which is below, nor the letters of an answer
    said = [s for s in said if s != "$desc_en" and len(s) > 1]
    assert said
    # the dictionary is looked up by the sentence: a value goes in with %s and Lf
    assert [s for s in said if "$" in s] == []
    for lang in LANGUAGES:
        words = table(lang)
        assert [s for s in said if s not in words] == [], lang
        assert [s for s in said if HOLDERS.findall(s) != HOLDERS.findall(words[s])] == [], lang


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_emulators_are_described_in_the_language(lang):
    text = (ROOT / "scripts/install-emulators.sh").read_text(encoding="utf-8")
    rows = [r.split("|") for r in re.search(r'^EMU="\n(.*?)^"', text, re.M | re.S).group(1).splitlines()]
    assert len(rows) > 8
    # a console with the same name everywhere needs no entry
    assert [r[4] for r in rows if r[3] != r[4] and r[4] not in table(lang)] == []


def test_the_dictionaries_have_the_same_entries():
    keys = {lang: set(table(lang)) for lang in LANGUAGES}
    assert {lang: sorted(keys["de"] ^ k) for lang, k in keys.items() if k != keys["de"]} == {}


def test_the_web_pages_have_their_italian():
    """In the windows the Italian is in the code; a page has it from the dictionary, and
    the whole panel page was half in English."""
    italian, known = table("it"), table("de")
    missing = set()
    for page in sorted((ROOT / "apps/dashboard/web").glob("*.html")):
        text = page.read_text(encoding="utf-8")
        words = set(re.findall(r'data-i18n-c="([^"]*)"', text))
        for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', text):
            try:
                s = json.loads('"%s"' % m.group(1).replace("\\'", "'"))
            except ValueError:
                continue
            words |= {s, re.sub(r"^\w+:(?=[A-Z])", "", s)}
        missing |= {(page.name, s) for s in words if s in known and s not in italian}
    assert missing == set()
