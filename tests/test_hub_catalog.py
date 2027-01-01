"""The catalogue behind the Hub page of the Remote Manager."""
import importlib.machinery
import importlib.util
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATALOG = ROOT / "apps" / "dashboard" / "skillfish-hub-catalog"


def load():
    loader = importlib.machinery.SourceFileLoader("hubcatalog", str(CATALOG))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("hubcatalog", loader))
    loader.exec_module(m)
    return m


def test_a_hidden_menu_entry_is_not_an_application(tmp_path, monkeypatch):
    m = load()
    d = tmp_path / "applications"
    d.mkdir()
    (d / "conky.desktop").write_text("[Desktop Entry]\nName=conky\nNoDisplay=true\n", encoding="utf-8")
    monkeypatch.setattr(m, "run", lambda *a, **k: (0, str(d / "conky.desktop"), ""))
    assert not m._our_app_from_desktop("skillfish-base", None)
    assert not m._shown(str(d / "missing.desktop"))
    (d / "ours.desktop").write_text("[Desktop Entry]\nName=Ours\n", encoding="utf-8")
    assert m._shown(str(d / "ours.desktop"))


def test_the_icons_have_the_names_the_hub_window_uses():
    text = (ROOT / "apps" / "hub" / "skillfish-hub").read_text(encoding="utf-8")
    for package, icon in load().OUR_ICONS.items():
        assert re.search(r'"%s":\s*"%s"' % (package, icon), text), package


def test_the_reviews_are_asked_for_as_the_window_does(monkeypatch):
    m = load()
    asked, answer = [], []

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps(answer[0]).encode()

    def service(req, timeout):
        asked.append(json.loads(req.data.decode()))
        return Reply()

    monkeypatch.setattr(m.urllib.request, "urlopen", service)
    answer[:] = [[{"rating": 80, "summary": "Gut", "description": None}, {"rating": 40, "summary": " "}]]
    assert m.reviews("org.kde.kate", "", "de") == [{"rating": 80, "summary": "Gut", "description": "", "user": "anon"}]
    # an empty version is refused by the service, reading included
    assert asked[0]["locale"] == "de" and asked[0]["version"]
    answer[:] = [{"success": False, "msg": "no"}]
    assert m.reviews("org.kde.kate", "1.0") == [] and asked[1]["locale"] == "en"


def test_the_page_asks_in_its_language(tmp_path):
    text = (ROOT / "apps/dashboard/skillfish-dashboardd").read_text(encoding="utf-8")
    assert "hub_app(key, self._lang())" in text
