"""The order in which the Hub answers a search."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "system/usr/share/skillfish"))
from hub_search import best, relevance, score                        # noqa: E402

APPS = [
    ("Activity-aware Firefox", "activity-aware-firefox", "Keeps a separate Firefox Profile per each Activity"),
    ("Bookmarks", "bookmarks", "Reads the bookmarks of Firefox"),
    ("Firefox", "app/org.mozilla.firefox/x86_64/stable", "Fast, private web browser"),
    ("Firefox ESR", "firefox-esr", "Web browser"),
    ("Kate", "kate", "Text editor"),
]


def found(words):
    hits = [(relevance(words, *a), a[0]) for a in APPS]
    return [name for rank, name in sorted(h for h in hits if h[0] is not None)]


def test_the_app_itself_comes_first():
    assert found("firefox") == ["Firefox", "Firefox ESR", "Activity-aware Firefox", "Bookmarks"]
    assert found("FIREFOX  esr") == ["Firefox ESR"]


def test_the_words_can_be_anywhere():
    assert found("browser web") == ["Firefox", "Firefox ESR"]
    assert found("editor") == ["Kate"]
    assert found("firefox kate") == []


def test_the_keywords_of_the_author_count():
    assert relevance("image editor", "GIMP", "gimp", "Create images and edit photographs", "editor photo") is not None
    assert relevance("image editor", "GIMP", "gimp", "Create images and edit photographs") is None


@pytest.mark.parametrize("nothing", ["", "   ", None])
def test_nothing_finds_nothing(nothing):
    assert found(nothing) == []


def test_missing_fields_are_no_fault():
    assert relevance("x", None, None, None) is None and relevance("x", "x", None, None) == 0


STORE = [("Steam", "com.valvesoftware.Steam", "Launcher for games", "", 900),
         ("System Monitor", "ksysguard", "Shows the system", "", 30),
         ("RetroArch", "retroarch", "One window for many consoles", "retro emulator", 50),
         ("Chess", "chess", "A game for two, one of the games of the desktop", "", 5),
         ("Mines", "mines", "One of the games of the desktop", "", 80)]


@pytest.mark.parametrize("words, names, closest", [
    ("steam", ["Steam"], False),
    ("stema", ["Steam"], True),                                 # the letters in another order
    ("retroach", ["RetroArch"], True),
    ("retro games", ["RetroArch", "Steam", "Mines", "Chess"], True),   # no app has both: the rarer word wins
    ("system", ["System Monitor"], False),
    ("zzzqqq", [], False),
    ("zz", [], False),
    ("", [], False),
])
def test_the_closest_ones_when_nothing_answers(words, names, closest):
    found, only_close = best(words, STORE, lambda a: a)
    assert ([a[0] for a in found], only_close) == (names, closest)


def test_a_name_almost_right_comes_before_a_word_in_the_middle():
    apps = [*STORE, ("Ecosystema", "eco", "", "", 1000), ("Dark Tema", "dt", "", "", 0)]
    found, only_close = best("stema", apps, lambda a: a)
    assert [a[0] for a in found] == ["Steam", "Dark Tema", "Ecosystema"] and not only_close


def test_one_vote_does_not_win():
    assert score(5, 1) < score(4.6, 400) and score(4.0, 0) == 0 and score(None, None) == 0
