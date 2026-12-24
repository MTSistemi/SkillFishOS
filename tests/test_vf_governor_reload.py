"""A reload that arrives while the governor is still starting must not kill it."""
import importlib.machinery
import importlib.util
import os
import signal
import sys

import pytest

SRC = os.path.join(os.path.dirname(__file__), "..", "packages",
                   "skillfish-vf-governor", "usr", "bin", "skillfish-vf-governor")

pytestmark = pytest.mark.skipif(not hasattr(signal, "SIGHUP"), reason="needs SIGHUP")


def _run(monkeypatch, tmp_path, during_start, during_run):
    loader = importlib.machinery.SourceFileLoader("vf_governor", SRC)
    gov = importlib.util.module_from_spec(importlib.util.spec_from_loader("vf_governor", loader))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    loader.exec_module(gov)
    seen = []

    class Fake:
        def __init__(self, *_):
            self.ricaricare = False
            self.segnale = None
            if during_start:
                os.kill(os.getpid(), signal.SIGHUP)

        def corri(self, _path):
            if during_run:
                os.kill(os.getpid(), signal.SIGHUP)
            seen.append(self.ricaricare)

        def libera(self):
            pass

    monkeypatch.setattr(gov, "Governor", Fake)
    monkeypatch.setattr(sys, "argv", ["g", "--dry-run", "--config", str(tmp_path / "none.json")])
    old = {s: signal.getsignal(s) for s in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT)}
    try:
        gov.main()
    finally:
        for s, h in old.items():
            signal.signal(s, h)
    return seen


@pytest.mark.parametrize("start,run,expected", [
    (True, False, True), (False, True, True), (False, False, False)])
def test_reload_is_kept(monkeypatch, tmp_path, start, run, expected):
    assert _run(monkeypatch, tmp_path, start, run) == [expected]
