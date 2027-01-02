#!/usr/bin/env python3
"""The pictures of the manuals: our own windows, photographed while they run.

    shots.py PROGRAM LANG OUTDIR [NAME...]      cc, monitor, first, install, hud, hub or remote; it or en

It runs on a BC-250 with SkillFishOS, as an ordinary user, and needs no screen:
Qt draws off screen. The programs are the ones of this source tree, the readings
are the ones of the machine. What belongs to the machine of the developers only
(its address, its key, its test kernels, its crash count) is replaced, and what a
page needs to show something is in demo.py.

guide.json says which control every step talks about ("mark"): its place in the
picture is written to marks.json, and the frame is drawn around it when the
manual is built. A control that is not found is an error, so a step can never
talk about a button that is not in the picture. With CONTROLS=1 in the environment
the file lists the controls of every picture too; with LOOK=pearl (or another of our
themes) the windows wear that one, to look at them before a release.
"""
import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
VERSION = "26.12.8"
KERNEL = "7.4.1-skillfishos"
ADDRESS = "192.168.1.50"

program, lang, out = sys.argv[1:4]
wanted = sys.argv[4:]
os.makedirs(out, exist_ok=True)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["LANG"] = os.environ["LC_ALL"] = {"it": "it_IT.UTF-8", "en": "en_US.UTF-8"}[lang]
os.environ["LANGUAGE"] = lang
os.environ["SKILLFISH_GUIDE"] = HERE
config = os.path.join(out, ".config")          # the settings of a new user, with our default theme
os.makedirs(config, exist_ok=True)
with open(config + "/kdeglobals", "w") as f:
    look = os.environ.get("LOOK", "steampunk")
    f.write(f"[KDE]\nLookAndFeelPackage=org.skillfish.{look}\n[General]\nColorScheme=SkillFish{look.capitalize()}\n")
os.makedirs(config + "/Kvantum", exist_ok=True)
with open(config + "/Kvantum/kvantum.kvconfig", "w") as f:
    f.write("[General]\ntheme=SkillFishSteampunk\n")
os.environ["XDG_CONFIG_HOME"] = config
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, ROOT + "/apps/control-center", ROOT + "/system/usr/share/skillfish"]

import demo                                                                       # noqa: E402
from PyQt6.QtCore import QPoint                                                   # noqa: E402
from PyQt6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QComboBox, QLabel,  # noqa: E402
                             QLineEdit, QScrollArea, QTabBar, QWidget)

for module in ("i18n", "palette"):      # the ones of this tree, before a program puts the installed ones in front
    importlib.import_module(module)
app = QApplication(["manual"])


def spin(seconds, until=None):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if until and until():
            return True
        time.sleep(0.01)
    return until is None


def load(path):
    """A program that is a script, without its .py."""
    loader = importlib.machinery.SourceFileLoader("program", os.path.join(ROOT, path))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("program", loader))
    loader.exec_module(m)
    return m


# ---------------------------------------------------------------- the frames --
def said(w):
    """What is written on a control, or next to it."""
    if isinstance(w, QLineEdit):
        return w.placeholderText()
    if isinstance(w, QComboBox):
        return w.currentText()
    if isinstance(w, (QAbstractButton, QLabel)):
        return re.sub(r"<[^>]+>", "", w.text()).replace("&&", "&")
    return ""


def place(top, mark):
    """[x, y, w, h] of the control whose text is `mark`, in the picture of `top`.

    "@name" looks for the attribute of a page instead, "text#2" for the second
    one with that text, "text>" for the control that follows the text.
    """
    if mark.startswith("@"):
        w = top
        for part in mark[1:].split("."):
            w = w[part] if isinstance(w, dict) else getattr(w, part)
    else:
        text, _h, n = mark.partition("#")
        after = text.endswith(">")
        text = text.rstrip(">").strip()
        seen = [w for w in top.findChildren(QWidget) if w.isVisible()]
        found = [w for w in seen if " ".join(said(w).split()) == text]
        for bar in top.findChildren(QTabBar) if not found else ():
            for i in range(bar.count()):
                if bar.isVisible() and bar.tabText(i) == text:
                    p = bar.mapTo(top, bar.tabRect(i).topLeft())
                    return [p.x(), p.y(), bar.tabRect(i).width(), bar.tabRect(i).height()]
        if len(found) < int(n or 1):
            raise LookupError(mark)
        w = found[int(n or 1) - 1]
        if after:
            y, x = w.mapTo(top, w.rect().center()).y(), w.mapTo(top, QPoint(0, 0)).x()
            row = [c for c in seen if isinstance(c, (QAbstractButton, QComboBox, QLineEdit)) or hasattr(c, "stepUp")]
            row = [c for c in row if c.mapTo(top, QPoint(0, 0)).x() > x and abs(c.mapTo(top, c.rect().center()).y() - y) < 14]
            w = min(row, key=lambda c: c.mapTo(top, QPoint(0, 0)).x())
    p = w.mapTo(top, QPoint(0, 0))
    wide = w.width()
    if isinstance(w, QCheckBox):
        wide = min(wide, w.sizeHint().width())
    return [p.x(), p.y(), wide, w.height()]


def marks_wanted():
    """{picture: set of marks} from the text of the manual, in this language."""
    asked = {}

    def walk(x):
        if isinstance(x, dict):
            if "shot" in x and "mark" in x:
                m = x["mark"]
                asked.setdefault(x["shot"], set()).add(m[lang] if isinstance(m, dict) else m)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    path = os.path.join(HERE, "guide.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            walk(json.load(f))
    return asked


asked, marks, failed = marks_wanted(), {}, []


def photo(name, w):
    """Save the widget, and where its marks are."""
    if wanted and name not in wanted:
        return
    spin(0.3)
    pix = w.grab()
    pix.save(os.path.join(out, name + ".png"))
    marks[name] = {"size": [w.width(), w.height()], "marks": {}}
    if os.environ.get("CONTROLS"):       # what a mark can be, for who writes the manual
        seen = [c for c in w.findChildren(QWidget) if c.isVisible() and not isinstance(c, QLabel)]
        marks[name]["controls"] = sorted({said(c).strip() for c in seen} - {""})
    for m in sorted(asked.get(name, ())):
        try:
            marks[name]["marks"][m] = place(w, m)
        except (LookupError, AttributeError, ValueError, TypeError):
            failed.append("%s: %r is not in the picture" % (name, m))


def problem_report(kernel):
    """What skillfish-report says on this machine, with the versions of the release."""
    script = os.path.join(ROOT, "system/usr/local/bin/skillfish-report")
    with open(script, encoding="utf-8") as f:
        source = f.read().replace('"/usr/share/skillfish"', repr(os.path.join(ROOT, "system/usr/share/skillfish")))
    text = subprocess.run([sys.executable, "-B", "-"], input=source, capture_output=True, text=True, timeout=90).stdout
    text = re.sub(r"(?s)(### Worth a look\n).*?(?=\n### )", r"\1Nothing out of place was found.\n", text)
    return re.sub(r"\b\d+\.\d+\.\d+~dev\d+", VERSION, text.replace(kernel, KERNEL))


# --------------------------------------------------------------- the programs --
def control_center():
    from sfcc import common, helper as cc_helper, style, window as cc_window
    from sfcc.pages import ai, games, iso, kernel, monitor, snapshots, status
    style.applica(app)
    cc_window.VERSIONE = VERSION
    real_text = common.leggi_testo
    status.leggi_testo = lambda p: "" if p == common.FREEZE_LOG else real_text(p)
    real_exists = os.path.exists
    os.path.exists = lambda p: False if p == common.FREEZE_FLAG else real_exists(p)

    # the kernels a user would have: the one in use and the one before
    kernel.installati = lambda: [KERNEL, "7.4.0-skillfishos"]
    kernel.dimensione_mb = lambda kv: 315.0
    kernel.grub_default = lambda: KERNEL
    release = os.uname()

    class Uname:
        def __getattr__(self, n):
            return KERNEL if n == "release" else getattr(release, n)
    os.uname = Uname
    # the reader of the snapshots wants the password: this is what it would say
    real_run = subprocess.run

    def run(cmd, *a, **k):
        if cmd == ["pkexec", snapshots.LEGGI]:
            return subprocess.CompletedProcess(cmd, 0, demo.snapshots(lang == "it"), "")
        return real_run(cmd, *a, **k)
    snapshots.subprocess = type("S", (), {"run": staticmethod(run)})
    ai.ip_locale = lambda: ADDRESS
    ai.chiave = lambda: "sk-unsloth-example"
    ai.studio, ai.sh, ai.CLUSTER_STATO = demo.studio(lang == "it"), demo.engine_on(ai.sh), demo.cluster()
    games.freefg = demo.freefg(lang == "it")
    ge = "GE-Proton11-20-SkillFish"
    games.proton_installati = lambda: {"steam": ["GE-Proton11-20", ge], "heroic": [ge]}
    games.steam_default = games.heroic_default = lambda: ge
    games.nome_interno = lambda folder, name: name
    iso.montate = lambda: [("/home/user/Games.iso", "/dev/loop0", "/media/user/GAMES")]
    # the helper asks for the password: its answers were read before, by replies.py
    with open(os.path.join(HERE, "replies.json"), encoding="utf-8") as f:
        replies = json.load(f)
    cc_helper.Demone.cmd = lambda self, insisti=True, **kw: replies.get(kw.get("cmd"), {"ok": False, "err": "?"})

    # the themes of this tree
    common.CMD_TEMA = ROOT + "/system/usr/local/bin/skillfish-theme"
    for look in (common.temi_installati, common.theme_picture):
        look.__defaults__ = (ROOT + "/theme/look-and-feel",)

    # nor of what is out of place on the machine of the developers
    status.health.findings = lambda: []

    def versions(s):
        s.r_kernel.setText(KERNEL)
        s.r_cc.setText(VERSION)
        s.r_governor.setText("skillfish-vf-governor " + VERSION)
        s.timer.stop()

    if program == "cc" and (not wanted or "status-next" in wanted):
        status.next_release.offered = lambda: demo.RELEASE
        w = cc_window.Finestra("stato")
        w.resize(1280, 860)
        w.show()
        spin(4)
        versions(w.pagine["stato"])
        photo("status-next", w)
        w.close()
    status.next_release.offered = lambda: None
    w = cc_window.Finestra("stato")
    w.resize(1280, 860)
    w.show()
    page = None

    def go(name, seconds=2.5, high=860):
        nonlocal page
        w.resize(1280, high)
        w.mostra(name)
        w.bottoni[name].setFocus()
        spin(seconds)
        page = w.pagine[name]
        w.page = page                    # "@page.b_salva" in a mark
        return page

    if program == "monitor":             # 40 seconds of charts, on their own
        go("monitor", 40)
        photo("monitor", w)
        monitor.GDDR6_SNAPSHOT, reading = demo.gddr6()
        monitor.gddr6_stato = lambda: reading
        spin(8)
        photo("monitor-memory", w)
        return

    go("stato", 4)
    s = page
    versions(s)
    photo("status", w)
    if not wanted or "status-theme" in wanted:
        bar = s.findChild(QScrollArea).verticalScrollBar()
        bar.setValue(bar.maximum())
        spin(1)
        photo("status-theme", w)
        bar.setValue(0)

    if not wanted or "report" in wanted:
        replies["report"] = {"ok": True, "text": problem_report(release.release)}
        s._report()
        report = next(d for d in app.topLevelWidgets() if type(d).__name__ == "ReportWindow")
        spin(5, report.b_copy.isEnabled)
        photo("report", report)
        report.close()

    if not wanted or "guide" in wanted:  # the manual inside the window, with what is in the repository
        go("guida", 1)
        page.go("snapshots", "snap-back")
        spin(1)
        photo("guide", w)

    go("tuner", 3)
    photo("tuner", w)
    for key in ("cpu", "core", "cu", "vram", "avanzate", "test"):
        if wanted and "tuner-" + key not in wanted:
            continue
        b = next(b for b in page.findChildren(QAbstractButton)
                 if b.text() == {"core": common.L("Core", "Cores"), "avanzate": common.L("Avanzate", "Advanced"),
                                 "test": "Test"}.get(key, key.upper()) and b.isVisible())
        b.click()
        spin(1.5)
        photo("tuner-" + key, page.pannelli[key])
        page.pannelli[key].hide()

    if not wanted or "tuner-trial" in wanted:
        from sfcc.pages import tuner
        trial = tuner.ProvaCurva(25, w)
        trial.show()
        spin(7)
        photo("tuner-trial", trial)
        trial.t.stop()
        trial.hide()

    go("ventola", 3)
    photo("fan", w)
    for i, key in enumerate(list(page.pannelli)):
        page.pannelli[key].mostra()
        spin(0.5)
        photo("fan-%d" % (i + 1), page.pannelli[key])
        page.pannelli[key].hide()

    go("giochi", 5, 1038)
    photo("games", w)
    go("profili")
    photo("profiles", w)
    go("kernel")
    photo("kernel", w)
    go("snapshots", 3)
    photo("snapshots", w)
    page.schede.setCurrentIndex(1)
    photo("maintenance", w)
    go("ai", 6, 1220)
    page.domanda.setText(common.L("Cos'è la BC-250, in due righe?", "What is the BC-250, in two lines?"))
    page._invia()
    spin(4)
    photo("ai", w)
    # the same page before the engine is there, and the first time it is on
    page.chiave = ""
    here, real_sh, answers = ai.UNSLOTH_BIN, ai.sh, ai.studio
    ai.bootstrap_password = lambda: "example"
    ai.studio = lambda path, *a, **k: ({"default_username": "unsloth", "requires_password_change": True}
                                       if path == "/api/auth/status" else answers(path, *a, **k))
    page.aggiorna()
    photo("ai-first", w)
    ai.UNSLOTH_BIN, ai.sh = "/nonexistent", lambda cmd, *a, **k: (3, "inactive\ndisabled\n", "")
    page.aggiorna()
    photo("ai-install", w)
    ai.UNSLOTH_BIN, ai.sh, ai.studio = here, real_sh, answers
    go("emulatori")
    photo("emulators", w)
    go("console")
    photo("console", w)
    go("iso")
    photo("iso", w)


def first_start():
    m = load("apps/first-boot/skillfish-primo-avvio")
    if getattr(m, "qt_palette", None):
        app.setPalette(m.qt_palette())
    m.governor_is_off = lambda: True
    m.THEME, m.LOOKS = ROOT + "/system/usr/local/bin/skillfish-theme", ROOT + "/theme/look-and-feel/org.skillfish.%s/contents/previews/preview.png"
    m.IN_USE = m.IN_USE or "steampunk"
    f = m.Finestra()
    f.show()
    spin(1.5)
    photo("first-start", f)
    f.pile.setCurrentWidget(f.avanz)
    for name, state, done in (("Steam", "fatta", 100), ("Firefox", "corso", 45), ("Heroic", "attesa", 0)):
        r = m.Riga(name)
        r.aggiorna(state, done)
        f.avanz.contenitore.addWidget(r)
    spin(0.5)
    photo("first-start-progress", f)


def install():
    """The window of the stick, on a computer that has a SkillFishOS. Nothing is asked to
    the disks: the answers are the ones skillfish-move gives for such a computer."""
    m = load("apps/first-boot/skillfish-install")
    if getattr(m, "qt_palette", None):
        app.setPalette(m.qt_palette())
    app.setStyleSheet(m.QSS)
    m.LIVE, m.network = True, lambda: True
    people = ["mario", "giulia"] if lang == "it" else ["alex", "emma"]
    s = {"device": "/dev/nvme0n1p2", "subvolume": "@", "name": "SkillFishOS 26.12.7 (Aetherium)", "debian": "sid", "users": people}
    f = m.Window("live", start_installer=lambda: None)
    f.ask = lambda *a, **k: None
    f.found(0, json.dumps([s]))
    spin(0.5)
    photo("install-choose", f)
    f.system = s
    f.reviewed(0, json.dumps({"users": people, "packages": ["p"] * 6, "left": [], "etc": []}))
    photo("install-ready", f)
    f.go()
    for n, it, en in ((2, "guardo che cosa c'è da portare", "looking at what there is to take along"),
                      (5, "copio il sistema nuovo", "copying the new system"),
                      (40, "porto utenti, impostazioni, programmi e giochi", "taking users, settings, programs and games along")):
        f.line("[%3d%%] %s" % (n, it if lang == "it" else en))
    photo("install-working", f)
    f.finished(0, "")
    photo("install-done", f)

    m.next_release.offered = lambda: demo.RELEASE
    m.QStandardPaths.writableLocation = lambda _where: "/home/%s/%s" % (people[0], "Scaricati" if lang == "it" else "Downloads")
    m.os.makedirs = lambda *a, **k: None
    m.shutil.disk_usage = lambda _folder: type("Disk", (), {"free": 180 * 10 ** 9})
    f = m.Window(demo.RELEASE["name"])
    f.show()
    f.offer()
    photo("install-next", f)
    f.run_tool = lambda *a: None
    f.download()
    real = os.path.exists, os.path.getsize
    os.path.exists = lambda p: str(p).endswith(".part") or real[0](p)
    os.path.getsize = lambda p: 2_310_000_000 if str(p).endswith(".part") else real[1](p)
    spin(1)
    photo("install-download", f)
    os.path.exists, os.path.getsize = real


def hud():
    m = load("apps/hud/skillfish-hud-editor")
    if getattr(m, "qt_palette", None):
        app.setPalette(m.qt_palette())
    f = m.Finestra()
    f.show()
    spin(3)
    for w in f.findChildren(QWidget):
        if isinstance(getattr(w, "dati", None), dict) and w.dati.get("kernel"):
            w.dati["kernel"] = KERNEL
            w.update()
    photo("hud", f)


def remote():
    m = load("apps/dashboard/skillfish-remote-manager")
    status = {"active": "active", "enabled": "enabled", "host": "skillfish", "ip": ADDRESS, "port": 8443, "user": "mario" if lang == "it" else "alex",
              "modules": {k: k not in ("hud", "logs", "gamestream", "aiops", "wol") for k, *_ in m.MODULES}}
    m.ctl = lambda args, privileged=False: (True, json.dumps(status))
    f = m.Manager()
    f.show()
    spin(1)
    photo("remote", f)
    status.update(active="inactive", enabled="disabled")
    f.refresh()
    photo("remote-off", f)


def hub():
    m = load("apps/hub/skillfish-hub")
    if getattr(m, "qt_palette", None):
        app.setPalette(m.qt_palette())
    app.setStyleSheet(m.restyle(m.STILE_APP))
    m.Catalog.updates = lambda self: list(demo.UPDATES)
    f = m.Hub()
    f.resize(1180, 780)
    f.show()
    if not spin(90, lambda: f.cat is not None and f.nav["home"].isEnabled()):
        failed.append("the catalogue of the Hub did not load")
        return
    spin(4)
    photo("hub", f)
    f.search.setText("supertuxkart")
    f.do_search()
    spin(12)
    photo("hub-search", f)
    found = [a for a in f.cat.apps.values() if a.name == "SuperTuxKart"]
    f.open_app(sorted(found, key=lambda a: a.backend != "flatpak")[0])
    spin(10)
    photo("hub-app", f)
    f.chiudi_riquadro_app()
    f.search.clear()
    f.go("updates")
    spin(25, lambda: any(isinstance(b, QAbstractButton) and b.text() == m.L("Aggiorna tutto", "Update all")
                         for b in f.p_host.findChildren(QAbstractButton)))
    photo("hub-updates", f)
    f.go("installed")
    spin(3)
    photo("hub-installed", f)
    f.go("sources")
    spin(3)
    photo("hub-sources", f)


{"cc": control_center, "monitor": control_center, "first": first_start, "install": install, "hud": hud, "remote": remote, "hub": hub}[program]()
with open(os.path.join(out, "marks-%s.json" % program), "w", encoding="utf-8") as f:
    json.dump(marks, f, ensure_ascii=False, indent=1, sort_keys=True)
demo.clean()
print("%s %s: %d pictures" % (program, lang, len(marks)))
for line in failed:
    print("FAILED", line)
sys.stdout.flush()
os._exit(1 if failed else 0)       # the threads of the windows are not waited for
