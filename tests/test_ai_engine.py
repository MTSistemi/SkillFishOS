"""skillfish-llama and skillfish-cluster: who can reach the engine, and what is left in `ps`."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(os.name == "nt", reason="needs Linux")


def text(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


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
    monkeypatch.setattr(m, "engine_knows", lambda u, b, option: True)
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
    unit = text("system/etc/systemd/system/skillfish-llama.service")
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


def test_the_context_is_chosen_or_as_much_as_fits(llama):
    llama.salva(dict(llama.conf(), contesto=32768))
    cmd = llama.riga_comando()[1]
    assert cmd[cmd.index("-c") + 1] == "32768" and "--fit" not in cmd
    llama.salva(dict(llama.conf(), contesto=0))
    cmd = llama.riga_comando()[1]
    assert "-c" not in cmd and cmd[cmd.index("--fit-target") + 1] == str(llama.MEMORY_LEFT)


def test_guessing_ahead_needs_the_choice_and_a_model_that_can(llama):
    model = llama.tmp / "Small-Q4.gguf"
    llama.salva(dict(llama.conf(), code=True))
    assert "draft-mtp" not in llama.riga_comando()[1]
    model.write_bytes(b"GGUF....qwen38.nextn_predict_layers\x04\x00")
    assert "draft-mtp" in llama.riga_comando()[1]
    llama.salva(dict(llama.conf(), code=False))
    assert "draft-mtp" not in llama.riga_comando()[1]


def test_an_older_engine_is_not_given_options_it_does_not_know(llama, monkeypatch):
    monkeypatch.setattr(llama, "engine_knows", lambda u, b, option: False)
    assert "--backend-sampling" not in llama.riga_comando()[1]


@pytest.mark.parametrize("pair", ["contesto=5000", "contesto=x", "parallelo=0", "livello=wrong", "boh=1"])
def test_wrong_settings_are_refused_and_nothing_is_written(llama, monkeypatch, capsys, pair):
    monkeypatch.setattr(sys, "argv", ["skillfish-llama", "imposta", pair])
    assert llama.main() == 2
    assert not (llama.tmp / "ai-mode.json").exists()


def test_the_memory_of_the_conversation_is_kept_at_8_bits_by_both_engines(llama):
    _, cmd = llama.riga_comando()
    for option in ("-ctk", "-ctv"):
        assert cmd[cmd.index(option) + 1] == "q8_0"
    assert cmd[cmd.index("--cache-ram") + 1] == str(llama.PROMPTS_KEPT)
    studio = text("system/usr/local/bin/skillfish-unsloth")
    head = "\n".join(x for x in studio.splitlines() if x.startswith("export LLAMA_ARG_"))
    show = '; echo "$LLAMA_ARG_CACHE_TYPE_K $LLAMA_ARG_CACHE_TYPE_V $LLAMA_ARG_BACKEND_SAMPLING $LLAMA_ARG_CACHE_RAM"'

    def values(**env):
        return subprocess.run(["bash", "-c", head + show], env={"PATH": os.environ["PATH"], **env},
                              capture_output=True, text=True).stdout.split()

    assert values() == ["q8_0", "q8_0", "1", str(llama.PROMPTS_KEPT)]
    # what somebody wrote by hand stays
    assert values(LLAMA_ARG_CACHE_TYPE_K="f16")[0] == "f16"
