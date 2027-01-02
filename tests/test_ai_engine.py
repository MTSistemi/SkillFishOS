"""skillfish-llama and skillfish-cluster: who can reach the engine, and what is left in `ps`."""
import importlib.machinery
import importlib.util
import os
import struct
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
    shared = os.path.join(ROOT, "system/usr/share/skillfish")
    if shared not in sys.path:
        sys.path.append(shared)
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


@pytest.mark.parametrize("pair", ["contesto=100", "contesto=-1", "contesto=x", "kv=q3", "parallelo=0", "livello=wrong", "boh=1"])
def test_wrong_settings_are_refused_and_nothing_is_written(llama, monkeypatch, capsys, pair):
    monkeypatch.setattr(sys, "argv", ["skillfish-llama", "imposta", pair])
    assert llama.main() == 2
    assert not (llama.tmp / "ai-mode.json").exists()


def gguf(**settings):
    """The start of a model file. The first setting is a list, as in the real ones."""
    def text(s):
        return struct.pack("<Q", len(s)) + s.encode()
    out = struct.pack("<4sIQQ", b"GGUF", 3, 0, len(settings) + 3)
    out += text("general.tags") + struct.pack("<IIQ", 9, 8, 2) + text("chat") + text("small")
    out += text("general.sizes") + struct.pack("<IIQ", 9, 4, 3) + struct.pack("<3I", 1, 2, 3)
    out += text("general.architecture") + struct.pack("<I", 8) + text("arch")
    for key, value in settings.items():
        out += text("arch." + key.replace("__", ".")) + struct.pack("<II", 4, value)
    return out


@pytest.mark.parametrize("settings, kv", [
    ({"embedding_length": 2560, "attention__head_count": 32}, "f16"),         # Phi-2: heads of 80
    ({"embedding_length": 2560, "attention__head_count": 40}, "q8_0"),
    ({"embedding_length": 2560, "attention__head_count": 32, "attention__key_length": 128,
      "attention__value_length": 128}, "q8_0"),                               # Qwen3-4B
    ({}, "q8_0"),
])
def test_a_model_that_cannot_keep_8_bits_gets_16(llama, settings, kv):
    (llama.tmp / "Small-Q4.gguf").write_bytes(gguf(**settings))
    _, cmd = llama.riga_comando()
    assert cmd[cmd.index("-ctk") + 1] == cmd[cmd.index("-ctv") + 1] == kv


def test_the_type_written_by_hand_wins(llama):
    llama.salva(dict(llama.conf(), kv="f16"))
    assert llama.riga_comando()[1].count("f16") == 2


def test_a_broken_model_file_is_read_without_errors(llama):
    model = llama.tmp / "Small-Q4.gguf"
    whole = gguf(embedding_length=2560, attention__head_count=32)
    for cut in range(0, len(whole), 7):
        model.write_bytes(whole[:cut])
        llama.model_settings(str(model))


def test_a_context_written_by_hand_is_used(llama):
    llama.salva(dict(llama.conf(), contesto=40960))
    _, cmd = llama.riga_comando()
    assert cmd[cmd.index("-c") + 1] == "40960"


def test_ai_mode_starts_the_engine_after_too_many_failures():
    script = text("system/usr/local/bin/skillfish-ai-mode")
    assert script.index("reset-failed skillfish-llama") < script.index("start skillfish-llama")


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


def test_conversations_go_to_the_disk_only_when_asked(llama, monkeypatch):
    monkeypatch.setattr(llama, "disk_room", lambda u: 5000)
    monkeypatch.setattr(llama, "make_prompts_dir", lambda u: "/home/someone/prompts")
    assert "--cache-disk" not in llama.riga_comando()[1]
    llama.salva(dict(llama.conf(), remember=True))
    cmd = llama.riga_comando()[1]
    assert cmd[cmd.index("--cache-disk") + 1] == "/home/someone/prompts"
    assert cmd[cmd.index("--cache-disk-max-size") + 1] == "5000"
    monkeypatch.setattr(llama, "disk_room", lambda u: 100)
    assert "--cache-disk" not in llama.riga_comando()[1]
    monkeypatch.setattr(llama, "engine_knows", lambda u, b, option: False)
    monkeypatch.setattr(llama, "disk_room", lambda u: 5000)
    assert "--cache-disk" not in llama.riga_comando()[1]


@pytest.fixture()
def home(llama, monkeypatch):
    class User:
        pw_dir = str(llama.tmp)
    monkeypatch.setattr(llama.pwd, "getpwnam", lambda u: User)
    monkeypatch.setattr(llama, "as_user", lambda u, cmd: cmd)
    return llama


def test_only_the_user_can_open_the_conversations_and_off_deletes_them(home, monkeypatch, capsys):
    folder = home.make_prompts_dir("someone")
    assert os.stat(folder).st_mode & 0o777 == 0o700
    with open(os.path.join(folder, "a"), "wb") as f:
        f.write(b"x")
    monkeypatch.setattr(sys, "argv", ["skillfish-llama", "imposta", "remember=1"])
    assert home.main() == 0 and os.path.exists(folder)
    monkeypatch.setattr(sys, "argv", ["skillfish-llama", "imposta", "remember=0"])
    assert home.main() == 0 and not os.path.exists(folder)
    assert os.path.isdir(os.path.dirname(folder))
    # a running engine makes the folder again while it stops
    os.makedirs(folder)
    monkeypatch.setattr(sys, "argv", ["skillfish-llama", "pulisci"])
    assert home.main() == 0 and not os.path.exists(folder)
    assert "ExecStopPost=-/usr/local/bin/skillfish-llama pulisci" in text("system/etc/systemd/system/skillfish-llama.service")


def test_what_the_engine_writes_is_for_its_user_only(home, monkeypatch):
    ran = []
    monkeypatch.setattr(home.os, "execvp", lambda f, cmd: ran.append(os.umask(0o022)))
    monkeypatch.setattr(sys, "argv", ["skillfish-llama", "avvia"])
    before = os.umask(0o022)
    try:
        assert home.main() == 0
    finally:
        os.umask(before)
    assert ran == [0o077]


def test_a_disk_that_is_nearly_full_is_left_alone(home, monkeypatch):
    class Disk:
        f_frsize = 1 << 20
        f_bavail = home.DISK_LEFT - 1
    monkeypatch.setattr(home.os, "statvfs", lambda p: Disk)
    assert home.disk_room("someone") == 0
    Disk.f_bavail = home.DISK_LEFT + 3000
    assert home.disk_room("someone") == 3000
    Disk.f_bavail = 1 << 20
    assert home.disk_room("someone") == home.PROMPTS_ON_DISK


def test_the_setting_is_offered_only_by_an_engine_that_has_it(llama, monkeypatch):
    monkeypatch.setenv("HOME", str(llama.tmp / "home"))
    engine = llama.tmp / "llama-server"
    engine.write_bytes(b"\x7fELF")
    (llama.tmp / "libempty.so").write_bytes(b"")
    assert not llama.can_remember(str(engine))
    (llama.tmp / "libllama-common.so").write_bytes(b"..--cache-disk-max-size..")
    assert llama.can_remember(str(engine))
    # the files are the same: they are not read again
    look = llama._option_in
    monkeypatch.setattr(llama, "_option_in", lambda files: pytest.fail("read again"))
    assert llama.can_remember(str(engine))
    monkeypatch.setattr(llama, "_option_in", look)
    (llama.tmp / "libllama-common.so").write_bytes(b"an older one")
    assert not llama.can_remember(str(engine))


def test_every_layer_goes_to_the_gpu_on_the_board_and_elsewhere_the_engine_decides(llama, monkeypatch):
    for board, knows, all_layers in ((True, True, True), (False, True, False), (False, False, True)):
        monkeypatch.setattr(llama, "is_bc250", lambda board=board: board)
        monkeypatch.setattr(llama, "engine_knows", lambda u, b, option, knows=knows: knows)
        assert ("-ngl" in llama.riga_comando()[1]) is all_layers


def test_ai_mode_asks_for_a_model_before_it_closes_the_desktop(llama, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["skillfish-llama", "controlla"])
    assert llama.main() == 0
    monkeypatch.setattr(llama, "modelli", lambda u="": [])
    with pytest.raises(SystemExit):
        llama.main()
    said = capsys.readouterr().err.strip()
    # the window looks the sentence up to translate it
    assert '"%s"' % said in text("apps/control-center/skillfish-cc-helper")
    script = text("system/usr/local/bin/skillfish-ai-mode")
    assert script.index("skillfish-llama controlla ||") < script.index("--unit=skillfish-ai-mode-on")


@pytest.fixture()
def people(tmp_path, monkeypatch):
    """Two users with Studio and one without."""
    import pwd
    m = load("skillfish-llama").studio_user
    users = {}
    for i, name in enumerate(("anna", "bruno", "carla")):
        home = tmp_path / name
        (home / ("x" if name == "carla" else ".unsloth")).mkdir(parents=True)
        users[name] = pwd.struct_passwd((name, "x", 1000 + i, 1000, "", str(home), "/bin/sh"))
    monkeypatch.setattr(m.pwd, "getpwnam", lambda n: users[n])
    monkeypatch.setattr(m.pwd, "getpwall", lambda: list(users.values()))
    monkeypatch.setattr(m, "DASHBOARD", str(tmp_path / "dashboard.json"))
    monkeypatch.setattr(m, "LAST", str(tmp_path / "last"))
    seated = []
    monkeypatch.setattr(m.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, 0, "".join("1 1000 %s seat0\n" % s for s in seated), ""))
    m.seated, m.tmp = seated, tmp_path
    return m


def test_the_user_of_studio_is_the_same_with_and_without_the_desktop(people):
    assert people.find() == "anna"
    people.seated.append("bruno")
    assert people.find() == "bruno"
    # skillfish-unsloth writes down who it started for, and AI mode closes the session
    (people.tmp / "last").write_text("bruno\n")
    people.seated.clear()
    assert people.find() == "bruno"
    (people.tmp / "dashboard.json").write_text('{"user": "anna"}')
    assert people.find() == "anna"
    (people.tmp / "dashboard.json").write_text('{"user": "carla"}')
    assert people.find() == "bruno", "a user without Studio cannot be the answer"


def test_nobody_chooses_the_user_of_studio_in_their_own_way():
    for path in ("system/usr/local/bin/skillfish-unsloth", "system/usr/local/bin/skillfish-llama",
                 "apps/control-center/skillfish-cc-helper", "apps/dashboard/skillfish-dashboardd"):
        assert "studio_user" in text(path), path


@pytest.fixture()
def cluster(tmp_path, monkeypatch):
    m = load("skillfish-cluster")
    monkeypatch.setattr(m, "CONF", str(tmp_path / "cluster.json"))
    monkeypatch.setattr(m, "STATO_PUB", str(tmp_path / "public.json"))
    monkeypatch.setattr(m, "CHIAVE", str(tmp_path / "key"))
    monkeypatch.setattr(m, "NODO", str(tmp_path / "node" / "ggml-rpc-server"))
    (tmp_path / "key.pub").write_text("ssh-ed25519 AAAA skillfish-cluster\n")
    m.sent, m.answers, m.units = [], {}, []

    def ssh(ip, user, command, password="", t=25):
        m.sent.append(command)
        for part, answer in m.answers.items():
            if part in command:
                return answer
        return 0, "", ""

    monkeypatch.setattr(m, "ssh", ssh)
    monkeypatch.setattr(m, "telemetria", m.units.append)
    m.ran, real = [], subprocess.run
    monkeypatch.setattr(m.subprocess, "run", lambda c, *a, **k: m.ran.append(list(c)) or (
        subprocess.CompletedProcess(c, 0, "", "") if c[0] in ("ssh-keygen", "runuser") else real(c, *a, **k)))
    m.tmp = tmp_path
    return m


def two_boards(m):
    m.scrivi({"schede": [{"ip": "10.0.0.2", "utente": "root"}, {"ip": "10.0.0.3", "utente": "anna"}]})


def test_a_board_installed_again_can_come_back(cluster):
    two_boards(cluster)
    cluster.answers["echo vivo"] = (255, "", "@@@@@@@@\n@ WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED! @\n"
                                    "Host key verification failed.\n")
    r = cluster.aggiungi("10.0.0.2", "root", "pw")
    assert not r["ok"] and "remove the board and add it again" in r["passi"][0]["nota"]
    cluster.togli("10.0.0.2")
    assert ["ssh-keygen", "-R", "10.0.0.2"] in cluster.ran
    cluster.ran.clear()
    cluster.togli("-f/etc/passwd")
    assert not cluster.ran


def test_root_does_not_load_what_a_user_built(cluster):
    """ldd hands the file to the loader, and a library named inside it can run code."""
    built = cluster.tmp / "ggml-rpc-server"
    built.write_text("")
    built.chmod(0o755)
    assert cluster._parte(str(built), ["runuser", "-u", "anna", "--"])
    assert cluster.ran == [["runuser", "-u", "anna", "--", "ldd", str(built)]]


def test_a_node_that_does_not_start_is_not_a_success(cluster, monkeypatch):
    two_boards(cluster)
    monkeypatch.setattr(cluster, "_nodo_a_posto", lambda ip, u: True)
    cluster.answers["systemd-run"] = (1, "no GPU here", "")
    r = cluster.avvia()
    assert r["ok"] is False
    assert [s["nota"] for s in r["schede"]] == ["no GPU here"] * 2


def test_the_node_has_no_rights_and_answers_this_board_only(cluster):
    for wanted in ("DynamicUser=yes", "IPAddressDeny=any", 'IPAddressAllow="$DA"'):
        assert wanted in cluster.ACCENDI
    two_boards(cluster)
    cluster._nodo_a_posto = lambda ip, u: True
    cluster.avvia()
    # the address is worked out there, from the connection the command came on
    assert cluster.sent[0].startswith("DA=${SSH_CONNECTION%% *}; ")
    assert cluster.sent[0].endswith(' skillfish-cluster 50052 "$DA"')


def test_what_goes_to_the_other_board_is_good_shell(cluster):
    two_boards(cluster)
    cluster._nodo_a_posto = lambda ip, u: True
    cluster.avvia()
    cluster.avvia(False)
    cluster.togli("10.0.0.3")
    cluster.sent.append(cluster._da_root(cluster.METTI))
    for command in cluster.sent + [cluster.ACCENDI, cluster.SPEGNI, cluster.METTI]:
        assert subprocess.run(["sh", "-n", "-c", command]).returncode == 0, command


def test_a_node_of_another_version_is_sent_again(cluster, monkeypatch):
    src = cluster.tmp / "llama.cpp"
    for f in ("ggml/include/ggml-rpc.h", "ggml/src/ggml-rpc/ggml-rpc.cpp", "ggml/include/ggml.h"):
        (src / f).parent.mkdir(parents=True, exist_ok=True)
        (src / f).write_text("one")
    monkeypatch.setattr(cluster, "_dove_llama", lambda: str(src))
    now = cluster._versione(str(src))
    cluster.answers["test -x"] = (0, "si\n%s\n" % now, "")
    assert cluster._nodo_a_posto("10.0.0.2", "root")
    (src / "ggml/include/ggml-rpc.h").write_text("two")
    assert not cluster._nodo_a_posto("10.0.0.2", "root")
    cluster.answers["test -x"] = (0, "si\n", "")
    assert not cluster._nodo_a_posto("10.0.0.2", "root"), "a node of 26.12.7 has no version"
    cluster.answers["test -x"] = (255, "", "no route")
    assert not cluster._nodo_a_posto("10.0.0.2", "root")


def test_the_last_board_out_stops_the_telemetry(cluster):
    two_boards(cluster)
    assert cluster.togli("10.0.0.2") == {"ok": True, "pulita": True}
    assert cluster.units == []
    cluster.answers["ggml-rpc-server"] = (255, "", "no route")
    assert cluster.togli("10.0.0.3") == {"ok": True, "pulita": False}
    assert cluster.units == [False]
    assert cluster.togli("10.0.0.9")["ok"] is False


def test_our_key_leaves_the_other_board_and_the_others_stay(cluster, tmp_path):
    two_boards(cluster)
    cluster.togli("10.0.0.2")
    ssh = tmp_path / "home" / ".ssh"
    ssh.mkdir(parents=True)
    keys = ssh / "authorized_keys"
    for before, after in (("ssh-rsa BBBB me\nssh-ed25519 AAAA skillfish-cluster\n", "ssh-rsa BBBB me\n"),
                          ("ssh-ed25519 AAAA skillfish-cluster\n", ""),
                          ("ssh-rsa BBBB me\n", "ssh-rsa BBBB me\n")):
        keys.write_text(before)
        keys.chmod(0o600)
        r = subprocess.run(["sh", "-c", cluster.sent[-1]], env={**os.environ, "HOME": str(tmp_path / "home")})
        assert r.returncode == 0
        assert keys.read_text() == after
        assert keys.stat().st_mode & 0o777 == 0o600


def test_the_telemetry_does_not_knock_at_the_node():
    """The node serves one client at a time: while a model works, that is the engine."""
    assert "create_connection" not in text("system/usr/local/bin/skillfish-cluster")
    assert ".connect(" not in text("system/usr/local/bin/skillfish-cluster")


def test_a_model_too_large_for_the_board_is_refused_before_the_desktop_closes(llama, monkeypatch, capsys):
    (llama.tmp / "Huge.gguf").write_bytes(b"x")
    huge = {"file": str(llama.tmp / "Huge.gguf"), "nome": "Huge", "byte": 9, "fits": False}
    monkeypatch.setattr(llama, "modelli", lambda u="": [huge])
    with pytest.raises(SystemExit) as stop:
        llama.engine_and_model({"modello": huge["file"]})
    assert stop.value.code == llama.NOTHING_TO_RUN and "too large" in capsys.readouterr().err
    monkeypatch.setattr(llama.ai_fit, "gpu_limited", lambda size: size == 9)
    with pytest.raises(SystemExit):
        llama.engine_and_model({"modello": huge["file"]})
    assert "raise the GTT limit" in capsys.readouterr().err


def test_without_a_choice_the_largest_model_that_fits_is_taken(llama, monkeypatch):
    monkeypatch.undo()
    folder = llama.tmp / "modelli"
    folder.mkdir()
    for name, size in (("Huge", 30), ("Good", 20), ("Small", 10)):
        (folder / (name + ".gguf")).write_bytes(b"x" * size)
    monkeypatch.setattr(llama.pwd, "getpwnam", lambda u: type("P", (), {"pw_dir": str(llama.tmp)}))
    monkeypatch.setattr(llama.ai_fit, "largest", lambda: 25)
    monkeypatch.setattr(llama, "CLUSTER", str(llama.tmp / "cluster.json"))
    assert [(m["nome"], m["fits"]) for m in llama.modelli("x")] == [("Good", True), ("Small", True), ("Huge", False)]
    # more boards share a model: this one alone cannot say what is too large
    (llama.tmp / "cluster.json").write_text('{"schede": [{"locale": true, "ip": "a"}, {"ip": "b"}]}')
    assert [m["nome"] for m in llama.modelli("x") if m["fits"]] == ["Huge", "Good", "Small"]
