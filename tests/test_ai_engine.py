"""skillfish-llama and skillfish-cluster: who can reach the engine, and what is left in `ps`."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(os.name == "nt", reason="needs Linux")


def load(name):
    path = os.path.join(ROOT, "system/usr/local/bin", name)
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    sys.dont_write_bytecode = True
    loader.exec_module(module)
    return module


@pytest.fixture()
def llama(tmp_path, monkeypatch):
    m = load("skillfish-llama")
    model = tmp_path / "Small-Q4.gguf"
    model.write_bytes(b"x")
    monkeypatch.setattr(m, "CONF", str(tmp_path / "ai-mode.json"))
    monkeypatch.setattr(m, "CHIAVE_DASH", str(tmp_path / "unsloth.key"))
    monkeypatch.setattr(m, "CLUSTER", str(tmp_path / "cluster.json"))
    monkeypatch.setattr(m, "utente", lambda: "someone")
    monkeypatch.setattr(m, "binario", lambda u: "/bin/llama-server")
    monkeypatch.setattr(m, "modelli", lambda u="": [{"file": str(model), "nome": "Small-Q4", "byte": 1}])
    m.tmp = tmp_path
    return m


def test_without_a_key_it_listens_only_here(llama):
    _, cmd = llama.riga_comando()
    assert cmd[cmd.index("--host") + 1] == "127.0.0.1"


def test_with_a_key_it_is_open_to_the_network_and_the_key_is_not_on_the_command_line(llama):
    (llama.tmp / "unsloth.key").write_text("sk-unsloth-abc")
    _, cmd = llama.riga_comando()
    assert cmd[cmd.index("--host") + 1] == "0.0.0.0"
    assert not any("sk-unsloth" in x for x in cmd)


def test_no_model_is_not_a_reason_to_try_again(llama, monkeypatch):
    monkeypatch.setattr(llama, "modelli", lambda u="": [])
    with pytest.raises(SystemExit) as e:
        llama.riga_comando()
    unit = open(os.path.join(ROOT, "system/etc/systemd/system/skillfish-llama.service"), encoding="utf-8").read()
    assert "RestartPreventExitStatus=%d" % e.value.code in unit


def test_the_password_of_a_board_never_reaches_a_command_line(monkeypatch):
    m = load("skillfish-cluster")
    seen = []

    def run(cmd, **kw):
        seen.append((cmd, kw.get("env")))
        return subprocess.CompletedProcess(cmd, 1, "", "refused")

    monkeypatch.setattr(m.subprocess, "run", run)
    monkeypatch.setattr(m, "_ha", lambda x: True)
    r = m.aggiungi("10.0.0.5", "root", "s3cret")
    assert not r["ok"] and seen
    for cmd, env in seen:
        assert "s3cret" not in " ".join(cmd)
    assert seen[0][1]["SSHPASS"] == "s3cret"


@pytest.mark.parametrize("ip,user", [("10.0.0.5", "-oProxyCommand=x"), ("-oProxyCommand=x", "root"),
                                     ("10.0.0.5", "a b"), ("", "root")])
def test_a_user_or_address_cannot_be_an_option_of_ssh(ip, user, monkeypatch):
    m = load("skillfish-cluster")
    monkeypatch.setattr(m.subprocess, "run", lambda *a, **k: pytest.fail("nothing should run"))
    assert m.aggiungi(ip, user, "x")["ok"] is False
