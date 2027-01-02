"""The second key of an encrypted disk: what GRUB receives from a keyboard that is not
American, and when the installer stops."""
import importlib.machinery
import importlib.util
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = ROOT / "iso/config/includes.chroot/usr/lib/skillfish/calamares/modules/grubpassphrase/main.py"


def load(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


@pytest.fixture
def tool():
    return load(ROOT / "system/usr/local/bin/skillfish-grub-passphrase", "grub_passphrase")


# a few lines of what ckbcomp prints, keypad included
US = """keycode 2 = U+0031 U+0021 U+0031 U+0021
keycode 16 = +U+0071 +U+0051 +U+0071 +U+0051
keycode 18 = +U+0065 +U+0045 +U+0065 +U+0045
keycode 21 = +U+0079 +U+0059 +U+0079 +U+0059
keycode 26 = U+005b U+007b U+005b U+007b
keycode 30 = +U+0061 +U+0041 +U+0061 +U+0041
keycode 39 = U+003b U+003a U+003b U+003a
keycode 44 = +U+007a +U+005a +U+007a +U+005a
keycode 51 = U+002c U+003c U+002c U+003c
keycode 52 = U+002e U+003e U+002e U+003e
keycode 79 = KP_1 U+0031
keycode 86 = U+003c U+003e U+007c U+00a6
"""
IT = """keycode 2 = U+0031 U+0021 U+00b9 U+00a1
keycode 16 = +U+0071 +U+0051 U+0040 +U+03a9
keycode 18 = +U+0065 +U+0045 U+20ac U+00a2
keycode 26 = +U+00e8 +U+00e9 U+005b U+007b
keycode 30 = +U+0061 +U+0041
keycode 39 = +U+00f2 +U+00e7 U+0040 dead_cedilla
keycode 51 = U+002c U+003b dead_acute U+00d7
keycode 52 = U+002e U+003a U+00b7 U+00f7
keycode 86 = U+003c U+003e U+00ab U+00bb
"""
FR = """keycode 2 = U+0026 U+0031 U+00b9 U+00a1
keycode 16 = +U+0061 +U+0041 +U+00e6 +U+00c6
keycode 18 = +U+0065 +U+0045 U+20ac U+00a2
keycode 10 = U+00e7 U+0039 U+005e U+00b1
keycode 26 = dead_circumflex dead_diaeresis
keycode 51 = U+003b U+002e U+2022 U+00d7
"""
DE = """keycode 21 = +U+007a +U+005a U+2190 U+00a5
keycode 44 = +U+0079 +U+0059 U+00bb U+203a
"""
UA = "keycode 16 = +U+0439 +U+0419 +U+0458 +U+0408\n"


@pytest.mark.parametrize("keymaps,typed,read", [
    ([US], "aq1 Z", "aq1 Z"),             # an American keyboard has nothing to change
    ([IT], "qè1", "q[1"),
    ([IT], "éç!", "{:!"),                 # with Shift
    ([IT], "a;:,.", "a<>,."),             # "<" is on the extra key of the American map too
    ([US], "a<>", "a<>"),
    ([FR], ".;^", "<,[ "),                # "^" has a place with AltGr too
    ([DE], "zyZ", "yzY"),
    ([FR], "A1&", "Q!1"),
    ([FR], "êë^", "[e{e[ "),              # dead keys: two presses, and the space bar
    ([US, UA], "йЙ", "qQ"),               # the second layout of a Ukrainian keyboard
])
def test_the_same_keys_read_the_american_way(tool, keymaps, typed, read):
    us = tool.american(tool.parse_keymap(US))
    assert tool.as_grub_reads(typed, [tool.parse_keymap(k) for k in keymaps], us) == (read, "")


def test_what_never_reaches_grub_is_told_and_not_dropped(tool):
    us = tool.american(tool.parse_keymap(US))
    assert tool.as_grub_reads("q@è€<>", [tool.parse_keymap(IT)], us)[1] == "@€<>"       # AltGr and the extra key


LUKS1 = """LUKS header information for /dev/sda2

Version:       \t1
MK salt:       \t11 22
               \t33 44
Key Slot 0: ENABLED
\tIterations:         \t100
\tSalt:               \taa bb cc
\t                      \tdd ee ff
\tKey material offset:\t8
Key Slot 1: DISABLED
Key Slot 2: ENABLED
\tSalt:               \t01 02
\t                      \t03 04
\tKey material offset:\t8
"""
LUKS2 = """LUKS header information
Version:       \t2
Data segments:
  0: crypt
Keyslots:
  0: luks2
\tKey:        512 bits
\tSalt:       aa bb
\t            cc dd
\tAF stripes: 4000
  3: luks2
\tSalt:       01 02
Tokens:
Digests:
  0: pbkdf2
\tSalt:       99 99
"""


def test_an_earlier_key_that_stays_is_told(tool, tmp_path, capsys):
    tool.NOTE = str(tmp_path / "note.json")
    us, it = tool.american(tool.parse_keymap(US)), [tool.parse_keymap(IT)]
    disk = FakeDisk(tool, "qè")
    assert tool.add(disk, "q@", it, us) == 3 and "--remove" not in capsys.readouterr().err
    assert tool.add(disk, "qè", it, us) == 0
    assert tool.add(disk, "q@", it, us) == 3 and "--remove" in capsys.readouterr().err
    assert disk.words() == ["q[", "qè"]


def test_a_slot_is_known_by_its_salt(tool):
    assert tool.slots(LUKS1) == {0: "aabbccddeeff", 2: "01020304"}
    assert tool.slots(LUKS2) == {0: "aabbccdd", 3: "0102"}


class FakeDisk:
    """Key slots in a dictionary: number -> (passphrase, salt)."""
    def __init__(self, tool, *keys):
        self.keys = {i: (k, f"0{i}") for i, k in enumerate(keys)}
        self.drawn = 10
        tool.slots = lambda dump: {n: s for n, (_k, s) in dump.items()}

    def dump(self):
        return dict(self.keys)

    def uuid(self):
        return "u-1"

    def opens(self, p, slot=None):
        return any(k == p for n, (k, _s) in self.keys.items() if slot in (None, n))

    def add(self, p, new, slot):
        assert self.opens(p) and slot not in self.keys
        self.drawn += 1
        self.keys[slot] = (new, str(self.drawn))
        return True

    def kill(self, slot, p):
        if not any(k == p for n, (k, _s) in self.keys.items() if n != slot):
            return False
        del self.keys[slot]
        return True

    def words(self):
        return [k for _n, (k, _s) in sorted(self.keys.items())]


def test_the_second_key_follows_the_passphrase(tool, tmp_path):
    tool.NOTE = str(tmp_path / "state" / "note.json")
    us, it = tool.american(tool.parse_keymap(US)), [tool.parse_keymap(IT)]
    disk = FakeDisk(tool, "qè")
    assert tool.add(disk, "qè", it, us) == 0 and disk.words() == ["q[", "qè"]      # first the one for GRUB
    assert tool.add(disk, "qè", it, us) == 0 and disk.words() == ["q[", "qè"]      # once only
    disk.keys[2] = ("the key file", "50")
    disk.keys[1] = ("aò", "77")                                                   # changed by the owner
    assert tool.add(disk, "aò", it, us) == 0
    assert disk.words() == ["a;", "aò", "the key file"]                           # the old one goes
    assert tool.add(disk, "aò@", it, us) == 3                                     # AltGr: nothing touched
    assert disk.words() == ["a;", "aò", "the key file"]
    disk.keys[1] = ("aq", "78")
    assert tool.add(disk, "aq", it, us) == 0 and disk.words() == ["aq", "the key file"]      # not needed any more


def test_the_passphrase_of_the_owner_is_never_missing(tool, tmp_path):
    tool.NOTE = str(tmp_path / "note.json")
    us, it = tool.american(tool.parse_keymap(US)), [tool.parse_keymap(IT)]
    for stop in range(1, 5):
        disk, left = FakeDisk(tool, "qè", "the key file"), [stop]

        def limited(what):
            def run(*a):
                left[0] -= 1
                return left[0] > 0 and what(*a)
            return run
        disk.add, disk.kill = limited(disk.add), limited(disk.kill)
        code = tool.add(disk, "qè", it, us)
        assert "qè" in disk.words() and "the key file" in disk.words()
        assert (code == 0) == ("q[" in disk.words()) == (stop > 3)


def test_only_our_own_slot_is_removed(tool, tmp_path):
    tool.NOTE = str(tmp_path / "note.json")
    us, it = tool.american(tool.parse_keymap(US)), [tool.parse_keymap(IT)]
    disk = FakeDisk(tool, "qè")
    tool.add(disk, "qè", it, us)
    disk.keys[0] = ("a key of the owner", "55")          # same number, another key
    code = tool.remove(disk, "qè")
    assert code == 0 and "a key of the owner" in disk.words()
    del disk.keys[0]
    (tmp_path / "note.json").unlink()
    tool.add(disk, "qè", it, us)
    code = tool.remove(disk, "qè")
    assert code == 0 and disk.words() == ["qè"]


@pytest.fixture
def step(monkeypatch):
    lib = types.ModuleType("libcalamares")
    lib.globalstorage = {}
    lib.globalstorage = types.SimpleNamespace(data={}, value=lambda k: lib.globalstorage.data.get(k))
    lib.utils = types.SimpleNamespace(debug=lambda *_a: None, warning=lambda *_a: None)
    monkeypatch.setitem(sys.modules, "libcalamares", lib)
    mod = load(MODULE, "grubpassphrase_step")
    mod.calls = []
    mod.answer = types.SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(mod.subprocess, "run", lambda cmd, **k: mod.calls.append((cmd, k)) or mod.answer)
    lib.globalstorage.data.update(
        keyboardLayout="it", keyboardVariant="", rootMountPoint="/tmp/root",
        localeConf={"LANG": "it_IT.UTF-8"},
        partitions=[{"mountPoint": "/boot/efi", "device": "/dev/sda1"},
                    {"mountPoint": "/", "device": "/dev/sda2", "luksMapperName": "luks-1", "luksPassphrase": "qè"}])
    mod.data = lib.globalstorage.data
    return mod


def test_the_installer_hands_over_the_passphrase(step):
    assert step.run() is None
    cmd, k = step.calls[0]
    assert cmd[1:] == ["--installer", "/dev/sda2", "--layout", "it", "--variant", "", "--root", "/tmp/root"]
    assert k["input"] == "qè" and "qè" not in cmd and k["env"]["LANG"] == "it_IT.UTF-8"
    step.data.update(keyboardLayout="us", keyboardAdditionalLayout="ua")
    step.run()
    assert step.calls[1][0][4:7] == ["us,ua", "--variant", ","]


def test_the_installer_stops_for_a_passphrase_grub_would_not_take(step, monkeypatch):
    step.answer.returncode, step.answer.stderr = 3, "AltGr\n"
    assert step.run() == ("GRUB", "AltGr")
    # the key could not be made: the system would be copied, and never open
    step.answer.returncode, step.answer.stderr = 1, "no second key\n"
    title, text = step.run()
    assert title == "GRUB" and text.startswith("no second key\n\nGRUB non potrebbe")
    step.data["localeConf"] = {"LANG": "de_DE.UTF-8"}
    assert "GRUB could not open" in step.run()[1]

    def late(*a, **k):
        raise step.subprocess.TimeoutExpired("x", 300)
    monkeypatch.setattr(step.subprocess, "run", late)
    assert step.run()[1].startswith("GRUB could not open")
    # an American keyboard is what GRUB reads: the second key is not needed
    step.data["keyboardLayout"] = "us"
    assert step.run() is None


def test_nothing_to_do_without_an_encrypted_root(step):
    step.data["partitions"].append({"mountPoint": "/boot", "device": "/dev/sda3"})     # in the clear
    assert step.run() is None
    step.data["partitions"] = [{"mountPoint": "/", "device": "/dev/sda2"}]
    assert step.run() is None
    step.data["partitions"] = None
    assert step.run() is None and step.calls == []


def test_the_step_is_in_the_sequence_before_the_copy():
    t = (ROOT / "iso/config/includes.chroot/etc/calamares/settings.conf").read_text(encoding="utf-8")
    run = [x.strip()[2:] for x in t[t.index("  - exec:"):].splitlines() if x.strip().startswith("- ")]
    assert run.index("mount") < run.index("grubpassphrase") < run.index("unpackfs")
    assert "/usr/lib/skillfish/calamares/modules" in t
