"""The corrected copy of GE-Proton: complete, separate, and the original intact."""
import hashlib
import importlib.util
import io
import os
import pathlib
import tarfile
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "control-center"
SOURCE = APP / "sfcc" / "protonfix.py"


@pytest.fixture
def fix(tmp_path):
    spec = importlib.util.spec_from_file_location("protonfix", SOURCE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.TOOLS = {"steam": tmp_path / "steam", "heroic": tmp_path / "heroic"}
    m.DATA = tmp_path / "data"
    m.DATA.mkdir()
    with tarfile.open(m.DATA / "GE-Proton11-19.tar.xz", "w:xz") as tar:
        for name in m.DLL:
            info = tarfile.TarInfo(name)
            info.size = 5
            tar.addfile(info, io.BytesIO(b"fixed"))
    return m


def install(m, where, folder="GE-Proton11-19-x86_64"):
    base = m.TOOLS[where] / folder
    for inside in m.DLL.values():
        (base / inside).parent.mkdir(parents=True)
        (base / inside).write_bytes(b"original")
        os.chmod(base / inside, 0o500)      # read-only, as GE-Proton ships it
    (base / "proton").write_text("#!/usr/bin/env python3\n")
    (base / "version").write_text("1797275376 GE-Proton11-19\n")
    (base / "compatibilitytool.vdf").write_text(
        '"compatibilitytools"\n{\n "compat_tools"\n {\n  "GE-Proton11-19-x86_64" // Internal name\n  {\n'
        '   "install_path" "."\n   "display_name" "GE-Proton11-19-x86_64"\n  }\n }\n}\n')
    return base


def digest(base):
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest() for p in base.rglob("*") if p.is_file()}


def test_the_copy_is_corrected_and_the_original_is_not_touched(fix):
    base = install(fix, "steam")
    before = digest(base)
    assert fix.status()["correggibili"] == ["GE-Proton11-19-x86_64"]
    assert fix.correct("GE-Proton11-19-x86_64") == {"ok": True, "nome": "GE-Proton11-19-SkillFish", "dove": ["steam"]}
    copy = fix.TOOLS["steam"] / "GE-Proton11-19-SkillFish"
    assert digest(base) == before
    assert digest(copy).keys() == before.keys()
    assert all((copy / f).read_bytes() == b"fixed" for f in fix.DLL.values())
    assert all((copy / f).stat().st_mode == (base / f).stat().st_mode for f in fix.DLL.values())
    vdf = (copy / "compatibilitytool.vdf").read_text()
    assert vdf.count('"GE-Proton11-19-SkillFish"') == 2 and "x86_64" not in vdf
    assert (copy / "version").read_text() == "1797275376 GE-Proton11-19-SkillFish\n"
    assert os.path.samefile(copy / "proton", base / "proton")
    assert fix.status() == {"ok": True, "correggibili": [], "corrette": ["GE-Proton11-19-SkillFish"]}


def test_both_launchers_and_twice(fix):
    install(fix, "steam")
    install(fix, "heroic")
    assert fix.correct("GE-Proton11-19-x86_64")["dove"] == ["steam", "heroic"]
    assert fix.correct("GE-Proton11-19-x86_64")["ok"]


def test_nothing_is_left_when_it_fails(fix):
    base = install(fix, "steam")
    (base / "compatibilitytool.vdf").unlink()
    assert not fix.correct("GE-Proton11-19-x86_64")["ok"]
    assert [p.name for p in fix.TOOLS["steam"].iterdir()] == ["GE-Proton11-19-x86_64"]


@pytest.mark.parametrize("name", ["GE-Proton11-12", "GE-Proton11-19-SkillFish", "../GE-Proton11-19", "", "GE-Proton11-19/..", "Proton 9.0"])
def test_other_names_are_refused(fix, name):
    install(fix, "steam")
    assert not fix.correct(name)["ok"]
    assert [p.name for p in fix.TOOLS["steam"].iterdir()] == ["GE-Proton11-19-x86_64"]


def test_the_libraries_we_carry_are_complete():
    found = sorted((ROOT / "apps" / "control-center" / "proton-fix").glob("*.tar.xz"))
    assert found
    for path in found:
        with tarfile.open(path, "r:xz") as tar:
            assert set(tar.getnames()) == {"64/d3d12core.dll", "32/d3d12core.dll", "source.txt"}
            assert tar.extractfile("source.txt").read().decode().split()[0] == path.name[:-len(".tar.xz")]
            assert tar.extractfile("64/d3d12core.dll").read(2) == b"MZ"


@pytest.mark.parametrize("answer, expected", [
    ({"ok": True, "nome": "GE-Proton11-19-SkillFish"}, "GE-Proton11-19-SkillFish"),
    ({"ok": False, "errore": "no space left"}, "no space left"),
])
def test_the_button_runs_the_program_and_says_how_it_went(monkeypatch, answer, expected):
    """On the board the first press closed the whole Control Center."""
    pytest.importorskip("PyQt6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.syspath_prepend(str(APP))
    monkeypatch.syspath_prepend(str(ROOT / "system" / "usr" / "share" / "skillfish"))
    from PyQt6.QtWidgets import QApplication, QLabel, QListWidget, QListWidgetItem, QPushButton, QWidget
    from sfcc.pagine import giochi
    app = QApplication.instance() or QApplication([])
    asked = []

    def program(*args):
        asked.append(args)
        return {"correggibili": ["GE-Proton11-19-x86_64"]} if args == ("stato",) else answer

    monkeypatch.setattr(giochi, "protonfix", program)
    monkeypatch.setattr(giochi, "proton_installati", lambda: {"steam": ["GE-Proton11-19-x86_64"], "heroic": []})
    page = QWidget()
    page.b_correggi, page.e_proton = QPushButton(page), QLabel(page)
    page.lista = QListWidget(page)
    for name in ("GE-Proton11-19", "GE-Proton11-19-SkillFish"):
        row = QListWidgetItem(name, page.lista)
        row.setData(32, name)
    page.lista.setCurrentRow(0)
    page._scelta, page._proton_elenca = lambda: "GE-Proton11-19", lambda: None
    page._corretta = lambda r: giochi.Pagina._corretta(page, r)
    giochi.Pagina._correggi(page)
    assert not page.b_correggi.isEnabled()
    end = time.monotonic() + 10
    while not page.b_correggi.isEnabled() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert asked == [("stato",), ("correggi", "GE-Proton11-19-x86_64")]
    assert expected in page.e_proton.text()
    assert page.lista.currentRow() == (1 if answer["ok"] else 0)
