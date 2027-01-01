"""The release that stands on another Debian: when it is offered, and how the notice says it."""
import importlib.machinery
import importlib.util
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHIPPED = ROOT / "system/usr/share/skillfish/next-release.json"
sys.path.insert(0, str(ROOT / "system/usr/share/skillfish"))
import next_release      # noqa: E402

ISO = {"urls": ["https://one.example/a.iso", "https://two.example/a.iso"], "sha256": "a" * 64, "size": 7 * 10 ** 9}
NEXT = {"version": "27.01", "debian": "13", "bc250": ISO, "x64": dict(ISO, sha256="b" * 64)}


@pytest.fixture
def offer(monkeypatch, tmp_path):
    def build(data, debian="forky/sid", edition="bc250"):
        (tmp_path / "next.json").write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        monkeypatch.setattr(next_release, "FILE", str(tmp_path / "next.json"))
        monkeypatch.setattr(next_release, "debian", lambda: debian)
        monkeypatch.setattr(next_release, "edition", lambda: edition)
        return next_release.offered()
    return build


def test_each_edition_gets_its_own(offer):
    r = offer(NEXT)
    assert r["name"] == "SkillFishOS-27.01-bc250.iso" and r["sha256"] == "a" * 64 and r["debian"] == "13"
    assert offer(NEXT, edition="x64")["sha256"] == "b" * 64


@pytest.mark.parametrize("debian", ["13.3", "13"])
def test_who_is_already_there_is_told_nothing(offer, debian):
    assert offer(NEXT, debian) is None


@pytest.mark.parametrize("wrong", [
    {"version": ""}, {"bc250": {}}, {"bc250": dict(ISO, urls=[])}, {"bc250": dict(ISO, size=0)}, {"bc250": dict(ISO, sha256="")},
    {"bc250": dict(ISO, sha256="a" * 63)}, {"bc250": dict(ISO, urls=["http://one.example/a.iso"])}])
def test_half_filled_it_offers_nothing(offer, wrong):
    assert offer({**NEXT, **wrong}) is None


@pytest.mark.parametrize("text", ["", "[]", "null", "{"])
def test_a_broken_file_offers_nothing(offer, text):
    assert offer(text) is None


def test_a_version_cannot_leave_the_download_folder(offer):
    assert "/" not in offer({**NEXT, "version": "../../x"})["name"]


def test_the_shipped_file_is_empty_or_complete():
    data = json.loads(SHIPPED.read_text(encoding="utf-8"))
    for edition in ("bc250", "x64"):
        iso = data[edition]
        if data["version"]:
            assert iso["urls"] and iso["size"] > 10 ** 9 and re.fullmatch("[0-9a-f]{64}", iso["sha256"])
        else:
            assert not iso["urls"]


def test_the_notice_comes_once_a_week(monkeypatch, tmp_path):
    loader = importlib.machinery.SourceFileLoader("hub_notify", str(ROOT / "apps/hub/skillfish-hub-notify"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("hub_notify", loader))
    loader.exec_module(m)
    monkeypatch.setattr(m, "CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(m, "CONTEGGIO", str(tmp_path / "none.json"))
    said, now = [], [1_800_000_000.0]
    monkeypatch.setattr(m, "avvisa", lambda *a: said.append(a))
    monkeypatch.setattr(m.time, "time", lambda: now[0])
    monkeypatch.setattr(next_release, "offered", lambda: {"version": "27.01"})
    m.main()
    m.main()
    assert len(said) == 1 and "27.01" in said[0][0] and said[0][3] == ("skillfish-install", "--next")
    now[0] += m.RICORDA + 1
    m.main()
    assert len(said) == 2
    monkeypatch.setattr(next_release, "offered", lambda: {"version": "27.02"})
    m.main()
    assert len(said) == 3
    monkeypatch.setattr(next_release, "offered", lambda: 1 / 0)
    m.main()
    assert len(said) == 3
