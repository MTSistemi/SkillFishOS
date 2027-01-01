"""The order in which the Hub answers a search."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "system/usr/share/skillfish"))
from hub_search import relevance, score                        # noqa: E402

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


def test_one_vote_does_not_win():
    assert score(5, 1) < score(4.6, 400) and score(4.0, 0) == 0 and score(None, None) == 0
