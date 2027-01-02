"""The window that follows a transaction must notice when the work has died."""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "system/usr/share/skillfish"))
import palette                                                  # noqa: E402


@pytest.fixture(scope="module")
def hub():
    loader = importlib.machinery.SourceFileLoader("hub_window", str(ROOT / "apps/hub/skillfish-hub"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("hub_window", loader))
    loader.exec_module(mod)
    return mod


@pytest.fixture
def state(hub, tmp_path, monkeypatch):
    f = tmp_path / "tx.json"
    monkeypatch.setattr(hub, "TX_JSON", str(f))
    real = os.path.isdir                         # os.path is everybody's: only this path is made up
    monkeypatch.setattr(hub.os.path, "isdir", lambda p: p == "/run/systemd/system" or real(p))

    def write(age, unit, **more):
        f.write_text(json.dumps(dict({"stato": "in-corso", "rc": None, "azione": "aggiorna",
                                      "quando": int(time.time() - age)}, **more)))
        monkeypatch.setattr(hub, "run", lambda cmd, t=0: (0 if unit == "active" else 3, unit + "\n", ""))
    return write


@pytest.mark.parametrize("age,unit,running", [
    (3600, "active", True), (3600, "inactive", False), (3600, "failed", False),
    (2, "inactive", True),            # just written: the unit may still have to start
    (3600, "", True)])                # systemctl says nothing: no verdict
def test_a_dead_transaction_is_not_running(hub, state, age, unit, running):
    state(age, unit)
    assert hub.tx_in_corso() is running


def test_a_finished_one_is_neither(hub, state):
    state(3600, "inactive", stato="finita", rc=0)
    assert hub.tx_in_corso() is False and hub.tx_interrotta(hub.tx_stato()) is False


def test_the_window_ends_when_the_work_has_died(hub, state, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(hub, "TX_LOG", str(tmp_path / "none.log"))
    state(3600, "inactive")
    ended = []
    w = hub.SeguiTransazione(None, "x", alla_fine=ended.append)
    for _ in range(12):
        w._giro()
    assert ended == [None] and not w._timer.isActive()
    assert w.log.toPlainText().strip()
    w.deleteLater()
    app.processEvents()


def test_the_key_address_never_goes_through_a_shell():
    source = (ROOT / "apps/hub/skillfish-hub").read_text(encoding="utf-8")
    assert '["bash", "-c"' not in source


def test_an_open_window_takes_the_colours_of_another_theme(hub):
    from PyQt6.QtWidgets import QApplication, QLabel
    app = QApplication.instance() or QApplication([])
    before, sheet = dict(palette.PALETTE), app.styleSheet()

    class Window:
        rebuilt = 0

        def _build_categories(self):
            self.rebuilt += 1

    window, label = Window(), QLabel("x")
    try:
        palette.adopt(palette.BRASS)
        label.setStyleSheet("color:#d8a849;")
        assert "#d8a849" in label.styleSheet()
        hub._new_theme(app, window, dict(palette.ABYSS))
        assert palette.ABYSS["accent"] in label.styleSheet() and window.rebuilt == 1
        hub._new_theme(app, window, dict(palette.BRASS))
        assert "#d8a849" in label.styleSheet()
    finally:
        palette.adopt(before)
        app.setStyleSheet(sheet)
        label.deleteLater()


# ------------------------------------------------------------- the whole window --
def spin(until, seconds=8):
    from PyQt6.QtWidgets import QApplication
    end = time.time() + seconds
    while time.time() < end and not until():
        QApplication.processEvents()
        time.sleep(0.01)
    assert until()


@pytest.fixture(scope="module")
def qapp():
    # held here: without a reference Python throws it away at once
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


def offline(*a, **k):
    raise OSError("no network in the tests")


@pytest.fixture
def window(hub, qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(hub, "CFG_DIR", str(tmp_path / "conf"))
    monkeypatch.setattr(hub, "CFG_FILE", str(tmp_path / "conf/hub.json"))
    monkeypatch.setattr(hub.urllib.request, "urlopen", offline)
    monkeypatch.setattr(hub.Loader, "start", lambda self: None)       # no catalogue of this machine
    monkeypatch.setattr(hub, "run", lambda cmd, t=0: (1, "", ""))
    monkeypatch.setattr(hub, "tx_in_corso", lambda: False)
    monkeypatch.setattr(hub, "arrival", lambda pkgid: [])
    said = []
    for how in ("information", "warning"):
        monkeypatch.setattr(hub.QMessageBox, how, lambda *a, _h=how: said.append((_h, a[2])))
    w = hub.Hub()
    w.said = said
    w.on_loaded(catalogue(hub))
    yield w
    spin(lambda: not hub.Thread.alive)
    w.deleteLater()


def catalogue(hub, installed=False):
    c = hub.Catalog()
    for name in ("vlc", "gimp"):
        a = hub.App("apt", "org.%s.desktop" % name, name, name.upper(), summary="x", installed=installed)
        c.apps[a.key] = a
    c.updates = lambda: []
    return c


def test_a_worker_replaced_while_it_runs_does_not_end_the_program(hub, qapp):
    box, answers = {}, []
    for i in range(10):
        box["w"] = hub.Worker(lambda i=i: time.sleep(0.05) or i)
        box["w"].done.connect(answers.append)
        box["w"].start()
        qapp.processEvents()
    spin(lambda: not hub.Thread.alive)
    assert sorted(answers) == list(range(10))


def test_a_request_while_another_runs_is_not_called_done(hub, window, monkeypatch):
    followed = []
    monkeypatch.setattr(window, "_segui", followed.append)
    monkeypatch.setattr(hub, "run", lambda cmd, t=0: (3, "una transazione e' gia' in corso", ""))
    app = window.cat.apps["apt:org.vlc.desktop"]
    window.do_op(app, "install")
    spin(lambda: followed)
    assert window.said and window.said[0][0] == "information"
    assert "VLC" not in followed[0]


def test_a_request_that_starts_is_followed(hub, window, monkeypatch):
    followed = []
    monkeypatch.setattr(window, "_segui", followed.append)
    monkeypatch.setattr(hub, "run", lambda cmd, t=0: (0, "", ""))
    window.do_op(window.cat.apps["apt:org.vlc.desktop"], "install")
    spin(lambda: followed)
    assert "VLC" in followed[0] and not window.said


def test_packages_that_go_away_are_said_before(hub, window, monkeypatch):
    started = []
    monkeypatch.setattr(window, "_avvia_transazione", lambda action, args, title: started.append((action, args)))
    monkeypatch.setattr(hub, "arrival", lambda pkgid: ["kate", "okular"])
    app = window.cat.apps["apt:org.vlc.desktop"]
    window.cat.apt = {"removed": ["konsole"], "halfway": False, "error": ""}
    window.do_op(app, "install")
    spin(lambda: window.said)
    assert "kate, okular" in window.said[0][1]
    window.update_all()
    assert "konsole" in window.said[1][1] and not started, "nobody said yes"
    monkeypatch.setattr(hub.QMessageBox, "warning", lambda *a: hub.QMessageBox.StandardButton.Yes)
    window.do_op(app, "install")
    spin(lambda: started)
    window.update_all()
    assert started == [("installa", ["vlc", "--agreed", "kate", "okular"]), ("aggiorna", ["--agreed", "konsole"])]


def test_an_update_cut_short_can_be_finished_from_the_window(hub, window):
    from PyQt6.QtWidgets import QLabel, QPushButton

    def page(**apt):
        window.cat.apt = dict({"removed": [], "halfway": False, "error": ""}, **apt)
        window._updates_done([], window._vtok)
        return (" ".join(x.text() for x in window.p_host.findChildren(QLabel)),
                [b for b in window.p_host.findChildren(QPushButton) if b.text() in ("Update all", "Aggiorna tutto")])
    text, button = page()
    assert "\N{CHECK MARK}" in text and not button
    hub.QApplication.sendPostedEvents(None, 52)          # the page before is really gone
    for trouble in ({"halfway": True}, {"error": "E: Unmet <dependencies>"}):
        text, button = page(**trouble)
        assert "\N{CHECK MARK}" not in text and button, trouble
        assert trouble.get("error", "") in text
        hub.QApplication.sendPostedEvents(None, 52)


def test_the_search_shows_what_was_just_installed(hub, window):
    window._search_done(list(window.cat.apps.values()), False, "v", window._vtok)
    assert not window._hist[-1][1][0].installed
    window._reloaded(catalogue(hub, installed=True))
    assert all(a.installed for a in window._hist[-1][1])


def test_late_reviews_do_not_land_on_another_app(hub, window, monkeypatch):
    from PyQt6.QtWidgets import QLabel
    monkeypatch.setattr(window, "_load_reviews", lambda app: None)
    vlc, gimp = window.cat.apps.values()
    window.open_app(vlc)
    first = window._scheda
    window.open_app(gimp)
    review = [{"summary": "It's great", "description": "<b>a & b</b>", "rating": 80, "user_display": "c'è"}]
    texts = lambda: [x.text() for x in window.fr_scroll.widget().findChildren(QLabel)]      # noqa: E731
    window._show_reviews(review, first)
    assert not [t for t in texts() if "great" in t]
    window._show_reviews(review, window._scheda)
    assert [t for t in texts() if t.endswith("It's great")] and "<b>a & b</b>" in texts() and "— c'è" in texts()


def test_a_switch_refused_goes_back(hub, window, monkeypatch):
    reloads = []
    monkeypatch.setattr(window, "reload_catalog", lambda: reloads.append(1))
    window.repo_enable("debian", False)
    spin(lambda: reloads)
    assert window.said[-1][0] == "warning"


def test_back_leaves_the_installed_page(hub, window):
    window.go("installed")
    window.go("installed")
    assert window._hist == [("home",), ("installed",)]
    window.go_back()
    assert window._hist == [("home",)]


def test_a_search_is_not_hidden_by_the_open_app(hub, window, monkeypatch):
    monkeypatch.setattr(window, "_load_reviews", lambda app: None)
    window.show()
    window.open_app(window.cat.apps["apt:org.vlc.desktop"])
    assert window._fr_app.isVisible()
    window.search.setText("gimp")
    window.do_search()
    assert not window._fr_app.isVisible()
    spin(lambda: window._hist[-1][0] == "search")
    assert [a.pkgid for a in window._hist[-1][1]] == ["gimp"]
    window.hide()


def test_it_searches_when_the_typing_stops(hub, window):
    window.go("home")
    steps = len(window._hist)
    for words in ("gi", "gimp", "gmip"):
        window.search.setText(words)
        window._typed()
        spin(lambda w=words: window._hist[-1][0] == "search" and window._hist[-1][2].endswith(" " + w))
    assert len(window._hist) == steps + 1               # one search, one step back
    assert window._hist[-1][1][0].pkgid == "gimp" and window._hist[-1][3] is True
    window.search.clear()
    window._typed()
    assert window._hist[-1][0] != "search"


def test_a_page_chosen_by_hand_wins_over_a_search_half_typed(hub, window):
    window.go("home")
    for choose in (lambda: window.go("installed"), lambda: window.show_category("Graphics"),
                   lambda: window.open_app(window.cat.apps[next(iter(window.cat.apps))]), window.go_back):
        window._typing.start()
        choose()
        assert not window._typing.isActive()
    # a page that is only drawn again is nobody's choice
    window._typing.start()
    window._refresh_current()
    assert window._typing.isActive()
    window._typing.stop()


def test_a_box_emptied_before_the_answer_goes_back_at_once(hub, window):
    window.go("home")
    steps = list(window._hist)
    window.search.setText("gimp")
    window._typed()
    window.search.clear()
    window._typed()
    window._sw.wait()
    later = time.time() + 0.3
    spin(lambda: time.time() > later)
    assert window._hist == steps


class Answer:
    status = 200

    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self.data).encode()


def test_the_reviews_of_an_app_without_a_version_are_asked_for_and_shown(hub, window, monkeypatch):
    asked = []

    def service(req, timeout=0):
        body = json.loads(req.data)
        asked.append(body)
        if not body["version"]:         # what the real one does
            return Answer({"success": False, "msg": "missing data, expected version"})
        return Answer([{"summary": "Good", "description": "", "rating": 80, "user_skey": "k1"}])

    monkeypatch.setattr(hub.urllib.request, "urlopen", service)
    app = hub.App("flatpak", "app/org.x.Y/x86_64/stable", "app/org.x.Y/x86_64/stable", "Y", odrs_id="org.x.Y")
    window.open_app(app)
    spin(lambda: window._rev_box.count())
    assert asked[0]["version"] == "unknown" and len(asked[0]["user_hash"]) == 40
    assert window._odrs_keys == {app.key: "k1"}
    app.releases = [("2.5", "")]
    window.open_app(app)
    spin(lambda: len(asked) == 2)
    assert asked[1]["version"] == "2.5" and asked[1]["user_hash"] == asked[0]["user_hash"]
    window._show_reviews({"success": False, "msg": "no"}, window._scheda)      # said no: nothing shown, no error


def test_a_closed_password_window_is_not_an_error(hub, window, monkeypatch):
    monkeypatch.setattr(hub, "run", lambda cmd, t=0: (126, "", "Error executing command as another user: Request dismissed"))
    window.do_op(window.cat.apps["apt:org.vlc.desktop"], "install")
    spin(lambda: not window._avviando)
    assert not window.said


def test_show_more_adds_the_rest_once(hub, window, qapp):
    from PyQt6.QtWidgets import QPushButton
    apps = [hub.App("apt", "a%d" % i, "a%d" % i, "A%03d" % i) for i in range(130)]
    window._search_done(apps, False, "a", window._vtok)
    more = [b for b in window.p_host.findChildren(QPushButton) if "30" in b.text()][0]
    more.click()
    more.click()
    qapp.processEvents()
    assert window._page_shown == 130
    assert sum(isinstance(window.p_lay.itemAt(i).widget(), hub.ListCard) for i in range(window.p_lay.count())) == 130


def test_the_badge_counts_what_the_page_shows(hub, window):
    window.cfg["flatpak"] = False
    window._badge([("apt", "a", "", "", ""), ("flatpak", "b", "", "", ""), ("firmware", "c", "", "", "")])
    assert window.nav["updates"].text().endswith("(2)")


SIMULATED = """NOTE: This is only a simulation!
The following packages will be REMOVED:
  kate* kde-standard* okular*
Purg kde-standard [5:173]
Purg kate [4:26.04]
Purg okular [4:26.04]
"""


def test_what_goes_away_with_a_package_is_said_before(hub, window, monkeypatch):
    asked, done = [], []
    monkeypatch.setattr(hub.QMessageBox, "question",
                        lambda *a: asked.append(a[2]) or hub.QMessageBox.StandardButton.No)
    monkeypatch.setattr(window, "do_op", lambda *a: done.append(a))
    monkeypatch.setattr(hub, "run", lambda cmd, t=0: (0, SIMULATED, ""))
    app = hub.App("apt", "org.kde.kate.desktop", "kate", "Kate")
    window.card_remove(app)
    spin(lambda: asked)
    assert "kde-standard, okular" in asked[0] and "(2)" in asked[0] and not done

    monkeypatch.setattr(hub, "run", lambda cmd, t=0: (
        0, "WARNING: The following essential packages will be removed.\nPurg kate [1]\n", ""))
    window.card_remove(app)
    spin(lambda: window.said)
    assert window.said[-1][0] == "warning" and len(asked) == 1 and not done


def test_a_repository_never_takes_the_place_of_another(hub, window, monkeypatch):
    ran = []
    monkeypatch.setattr(window, "_list_apt_repos", lambda: [("debian", "", True, None)])
    monkeypatch.setattr(window, "_run_op", lambda *a: ran.append(a))

    def fill(dialog):
        name, uri = dialog.findChildren(hub.QLineEdit)[:2]
        name.setText("debian")
        uri.setText("https://example.org")
        return hub.QDialog.DialogCode.Accepted

    monkeypatch.setattr(hub.QDialog, "exec", fill)
    window.add_repo_dialog()
    assert window.said[-1][0] == "warning" and not ran


LONG = "Vulkan/OpenGL overlay for monitoring FPS, temperatures, CPU/GPU load and much more than that"


@pytest.mark.parametrize("lines", [1, 2])
def test_a_long_summary_ends_with_an_ellipsis(hub, lines):
    """It was cut in the middle of a letter."""
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    label = hub.Brief(LONG, "font-size:13px;", lines)
    label.resize(200, 60)
    label.show()
    app.processEvents()
    assert label.text().endswith("…") and LONG.startswith(label.text()[:20])
    assert label.toolTip() == LONG
    per_line = label.fontMetrics().horizontalAdvance(label.text()) / lines
    assert per_line <= label.contentsRect().width()
    label.resize(2000, 60)                   # the window was made larger: the words come back
    app.processEvents()
    assert label.text() == LONG and label.toolTip() == ""
    label.close()


def test_a_summary_is_never_html(hub):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    label = hub.Brief("<img src=x> & " + "word " * 40, "font-size:13px;")
    label.resize(100, 30)
    label.show()
    app.processEvents()
    assert label.textFormat() == Qt.TextFormat.PlainText and label.text().startswith("<img")
    assert label.toolTip().startswith("&lt;img")
    label.close()


def test_the_showcase_opens_with_what_you_can_open(hub):
    """The keyring and the base of the system came first."""
    def app(name, pkg, cats=(), backend="apt", appid=None):
        return hub.App(backend, appid or "os.skillfish." + pkg, "skillfishos-" + pkg, name, cats=list(cats))
    apps = [app("SkillFishOS archive keyring", "archive-keyring"), app("SkillFishOS base", "base"),
            app("SkillFishOS Snapshots", "snapshots", ["System"]), app("SkillFishOS Control Center", "control-center", ["System"]),
            hub.App("apt", "org.kde.kate", "kate", "Kate", cats=["Utility"]),
            app("SkillFishOS zzz", "zzz", ["Game"], backend="flatpak")]
    first, parts = hub.showcase(apps)
    assert [a.name for a in first] == ["SkillFishOS Control Center", "SkillFishOS Snapshots"]
    assert [a.name for a in parts] == ["SkillFishOS archive keyring", "SkillFishOS base"]


def test_every_package_of_ours_has_a_name_and_a_card(hub):
    """The Control Center did not say its package: the Hub showed «skillfish-control-center»."""
    import re
    recipe = (ROOT / "scripts/build-debs-ci.sh").read_text(encoding="utf-8")
    packages = set(re.findall(r"^\s*P=(skillfish[\w-]*)$", recipe, re.M)) | {
        "skillfish-mesa-gfx1013", "skillfish-vaapi-encoder", "skillfish-vf-governor", "skillfish-vkpeak"}
    assert len(packages) > 20
    described = set()
    for f in ROOT.glob("**/os.skillfish.*.metainfo.xml"):
        name = re.search(r"<pkgname>([^<]+)</pkgname>", f.read_text(encoding="utf-8"))
        assert name, "%s does not say which package it belongs to" % f.name
        described.add(name.group(1))
    assert not packages - described - set(hub.PARTS)


def test_a_search_keeps_its_order_until_another_is_chosen(hub, monkeypatch):
    def app(name, rating=0.0, votes=0, installed=False):
        a = hub.App("apt", name.lower(), name.lower(), name, installed=installed)
        a.rating, a.rating_n = rating, votes
        return a
    class Window:
        cfg = {"sort": "name"}
        _hist = [("home",), ("search", [], "")]
        backend_on = staticmethod(lambda b: True)
        _refresh_current = staticmethod(lambda: None)
        _searching, _sorting, _sort_by, _visible = (
            hub.Hub._searching, hub.Hub._sorting, hub.Hub._sort_by, hub.Hub._visible)
    saved = []
    monkeypatch.setattr(hub, "save_cfg", lambda c: saved.append(dict(c)))
    w, apps = Window(), [app("Steam", 4.0, 900), app("Aaa", 5.0, 1, True), app("Game")]
    assert [a.name for a in w._visible(apps)] == ["Steam", "Aaa", "Game"]
    w._sort_by("name")
    assert [a.name for a in w._visible(apps)] == ["Aaa", "Game", "Steam"] and not saved   # only for this search
    w._hist = [("installed",)]
    w._sort_by("rating")
    assert [a.name for a in w._visible(apps)] == ["Steam", "Aaa", "Game"] and saved[-1]["sort"] == "rating"
