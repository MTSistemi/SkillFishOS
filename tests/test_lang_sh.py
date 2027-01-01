"""The shell scripts speak the language of the person, and English when they cannot."""
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYSTEM = ROOT / "system"
LANG_SH = SYSTEM / "usr/local/lib/skillfish/lang.sh"

SPEAKING = [
    "usr/local/bin/skillfish-rollback",
    "usr/local/bin/skillfish-iso-mount",
    "usr/local/bin/skillfish-unsloth-update",
    "usr/local/bin/skillfish-freeze-notify.sh",
    "usr/local/bin/skillfish-coreunlock-efi",
    "usr/local/bin/skillfish-acpi-pstates",
    "usr/local/bin/skillfish-cu",
    "usr/bin/skillfish-scx",
    "usr/local/share/skillfish/install-emudeck.sh",
    "usr/local/share/skillfish/install-emulators.sh",
]


@pytest.fixture
def here(tmp_path):
    """The scripts with the paths of this repository instead of the installed ones."""
    lib = tmp_path / "lang.sh"
    lib.write_text(LANG_SH.read_text(encoding="utf-8").replace(
        "/usr/share/skillfish/i18n.py", str(tmp_path / "i18n.py")), encoding="utf-8")
    (tmp_path / "i18n.py").write_text(
        (SYSTEM / "usr/share/skillfish/i18n.py").read_text(encoding="utf-8").replace(
            '"/usr/share/skillfish/i18n"', repr(str(SYSTEM / "usr/share/skillfish/i18n"))), encoding="utf-8")

    def copy(name):
        out = tmp_path / os.path.basename(name)
        out.write_text((SYSTEM / name).read_text(encoding="utf-8").replace(
            "/usr/local/lib/skillfish/lang.sh", str(lib)), encoding="utf-8")
        return out
    copy.lib = lib
    return copy


def run(cmd, lang, **k):
    env = {"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/"), "LANG": lang}
    env.update(k.pop("env", {}))
    return subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", **k)


@pytest.mark.parametrize("shell", ["sh", "bash"])
@pytest.mark.parametrize("lang,said", [
    ("it_IT.UTF-8", "Immagine smontata."), ("en_GB.UTF-8", "Image unmounted."),
    ("de_DE.UTF-8", "Abbild ausgehängt."), ("uk_UA.UTF-8", "Образ відмонтовано."),
    ("sv_SE.UTF-8", "Image unmounted."), ("", "Image unmounted."), ("C.UTF-8", "Image unmounted.")])
def test_a_sentence_in_every_language(here, shell, lang, said):
    r = run([shell, "-c", '. "$0"; L "Immagine smontata." "Image unmounted."', str(here.lib)], lang)
    assert r.stdout == said and not r.stderr


@pytest.mark.parametrize("shell", ["sh", "bash"])
def test_values_go_into_the_translated_sentence(here, shell):
    say = '. "$0"; Lf "Montata in: %s\\n" "Mounted in: %s\\n" "/run/50% d\'oro"'
    assert run([shell, "-c", say, str(here.lib)], "it_IT.UTF-8").stdout == "Montata in: /run/50% d'oro\n"
    # a format with a new line is not in the dictionary: English, with the value in its place
    assert run([shell, "-c", say, str(here.lib)], "de_DE.UTF-8").stdout == "Mounted in: /run/50% d'oro\n"
    say = say.replace("\\n", "")
    assert run([shell, "-c", say, str(here.lib)], "de_DE.UTF-8").stdout == "Eingehängt in: /run/50% d'oro"


def test_the_language_is_the_one_from_before_the_script_changes_it(here):
    say = '. "$0"; export LC_ALL=C; L "Immagine smontata." "Image unmounted."'
    assert run(["bash", "-c", say, str(here.lib)], "fr_FR.UTF-8").stdout == "Image démontée."


def test_without_the_dictionary_it_is_english(here, tmp_path):
    (tmp_path / "i18n.py").unlink()
    assert run(["sh", "-c", '. "$0"; L "a" "Image unmounted."', str(here.lib)], "de_DE.UTF-8").stdout == "Image unmounted."


@pytest.mark.parametrize("name", SPEAKING)
def test_every_script_works_without_the_shared_file(name):
    text = (SYSTEM / name).read_text(encoding="utf-8")
    first = text.index("L() { printf '%s' \"$2\"; }")
    source = text.index("[ -r /usr/local/lib/skillfish/lang.sh ] && . /usr/local/lib/skillfish/lang.sh")
    assert first < source
    code = [l for l in text[:first].splitlines() if not l.lstrip().startswith("#")]
    assert not re.search(r"\$\(Lf? ", "\n".join(code)), "a sentence before L is defined"
    if re.search(r"\$\(Lf ", text):
        assert "Lf() { shift;" in text[:source]
    shell = "bash" if "bash" in text.splitlines()[0] else "sh"
    assert subprocess.run([shell, "-n", str(SYSTEM / name)]).returncode == 0


def test_every_sentence_has_the_same_values_in_both_languages():
    pair = re.compile(r"""\bLf? (?:"((?:[^"\\]|\\.)*)"|'([^']*)')\s+(?:\\\n\s*)?(?:"((?:[^"\\]|\\.)*)"|'([^']*)')""")
    seen = 0
    for name in SPEAKING:
        for m in pair.finditer((SYSTEM / name).read_text(encoding="utf-8")):
            it, en = m.group(1) or m.group(2) or "", m.group(3) or m.group(4) or ""
            assert re.findall(r"%[sd]", it) == re.findall(r"%[sd]", en), (name, it, en)
            seen += 1
    assert seen > 100


def test_the_help_of_a_restore(here):
    tool = here("usr/local/bin/skillfish-rollback")
    assert "take the system back" in run(["bash", str(tool), "--help"], "en_US.UTF-8").stdout
    assert "riporta il sistema" in run(["bash", str(tool), "--help"], "it_IT.UTF-8").stdout


def test_the_notice_after_a_freeze(here, tmp_path):
    tool = here("usr/local/bin/skillfish-freeze-notify.sh")
    flag = tmp_path / "flag"
    flag.write_text("3\ngeneric\n")
    tool.write_text(tool.read_text(encoding="utf-8").replace("/run/skillfish-freeze-detected", str(flag)), encoding="utf-8")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    fake = bin_ / "notify-send"
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    fake.chmod(0o755)
    for lang, title, part in (("es_ES.UTF-8", "SkillFishOS — apagado incorrecto", "(suceso n.º 3).\nPuede"),
                              ("pl_PL.UTF-8", "SkillFishOS — nieprawidłowe wyłączenie", "(zdarzenie nr 3).\nMog"),
                              ("ja_JP.UTF-8", "SkillFishOS — unclean shutdown", "(event #3).\nIt may")):
        shutil.rmtree(tmp_path / "cache", ignore_errors=True)
        out = run(["bash", str(tool)], lang, env={"PATH": "%s:%s" % (bin_, os.environ["PATH"]),
                                                  "XDG_CACHE_HOME": str(tmp_path / "cache")}).stdout
        assert title in out and part in out, out


def test_the_list_of_the_emulators(here):
    tool = here("usr/local/share/skillfish/install-emulators.sh")
    out = run(["bash", str(tool)], "en_US.UTF-8", input="\n").stdout
    assert "RECOMMENDED" in out and "GameCube and Wii" in out and "Nothing to do." in out
    out = run(["bash", str(tool)], "it_IT.UTF-8", input="\n").stdout
    assert "CONSIGLIATO" in out and "GameCube e Wii" in out and "Niente da fare." in out


def test_the_memory_tool_speaks_both(tmp_path):
    tool = SYSTEM / "usr/local/bin/skillfish-memcfg"
    text = tool.read_text(encoding="utf-8").replace('"/usr/share/skillfish"', repr(str(SYSTEM / "usr/share/skillfish")))
    copy = tmp_path / "memcfg"
    copy.write_text(text, encoding="utf-8")
    assert "set aside for the GPU" in run([sys.executable, str(copy), "--help"], "en_US.UTF-8").stdout
    assert "riservata alla GPU" in run([sys.executable, str(copy), "--help"], "it_IT.UTF-8").stdout
    r = run([sys.executable, str(copy), "set", "--force", "99999"], "en_US.UTF-8")
    assert r.returncode and r.stderr.startswith("skillfish-memcfg: ")
