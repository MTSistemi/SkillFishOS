# -*- coding: utf-8 -*-
"""A release check made with nobody at the board leaves things out: it must not open the gate."""
import hashlib
import importlib.util
import json
import pathlib

import pytest

RELEASE = pathlib.Path(__file__).resolve().parent / "release"


@pytest.fixture
def gate(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("gate", RELEASE / "gate.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    monkeypatch.setattr(g, "REPORTS", str(tmp_path))
    monkeypatch.setattr(g, "kinds", lambda: ["bc250"])
    monkeypatch.delenv("SKILLFISH_UNTESTED", raising=False)
    return g


@pytest.mark.parametrize("report, opens", [
    ({"counts": {"fail": 0}}, True), ({"counts": {"fail": 0}, "calm": False}, True),
    ({"counts": {"fail": 0}, "calm": True}, False), ({"counts": {"fail": 1}}, False)])
def test_only_a_whole_check_opens_the_gate(gate, tmp_path, report, opens):
    deb = tmp_path / "skillfish-base_1.0_all.deb"
    deb.write_bytes(b"x")
    (tmp_path / "1.0").mkdir()
    (tmp_path / "1.0" / "debs.sha256").write_text("%s  %s\n" % (hashlib.sha256(b"x").hexdigest(), deb.name))
    (tmp_path / "1.0" / "bc250.json").write_text(json.dumps(report))
    assert (gate.main([str(deb)]) == 0) is opens
