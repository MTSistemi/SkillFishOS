"""Console: native games stay native under -steamos3.

skillfish-console-native writes a priority-250 CompatToolMapping entry into
Steam's config.vdf for games whose Deck mapping is a Proton that crashes here
(Portal 2). It must never override a mapping already present: that may be the
user's own choice in the game's Properties.
"""
import importlib.machinery
import importlib.util
import pathlib

SCRIPT = (pathlib.Path(__file__).resolve().parents[1]
          / "system" / "usr" / "local" / "bin" / "skillfish-console-native")


def _mod():
    loader = importlib.machinery.SourceFileLoader("console_native", str(SCRIPT))
    spec = importlib.util.spec_from_loader("console_native", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


HEAD = ('"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n'
        '\t\t\t"Steam"\n\t\t\t{\n')
TAIL = '\t\t\t\t"Rate"\t\t"30000"\n\t\t\t}\n\t\t}\n\t}\n}\n'


def _mapping(*entries):
    body = "".join('\t\t\t\t\t"%s"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"%s"\n'
                   '\t\t\t\t\t\t"config"\t\t""\n\t\t\t\t\t\t"priority"\t\t"%s"\n'
                   '\t\t\t\t\t}\n' % e for e in entries)
    return '\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n' + body + '\t\t\t\t}\n'


def test_creates_the_block_when_steam_has_none():
    m = _mod()
    new, added = m.add_mappings(HEAD + TAIL, {"620": "SteamLinuxRuntime_scout"})
    assert added == ["620"]
    assert new == HEAD + _mapping(("620", "SteamLinuxRuntime_scout", "250")) + TAIL


def test_appends_to_an_existing_block():
    m = _mod()
    old = HEAD + _mapping(("0", "proton_experimental", "75")) + TAIL
    new, added = m.add_mappings(old, {"620": "SteamLinuxRuntime_scout"})
    assert added == ["620"]
    assert new == HEAD + _mapping(("0", "proton_experimental", "75"),
                                  ("620", "SteamLinuxRuntime_scout", "250")) + TAIL


def test_a_users_own_choice_is_left_alone():
    m = _mod()
    old = HEAD + _mapping(("620", "proton_experimental", "250")) + TAIL
    new, added = m.add_mappings(old, {"620": "SteamLinuxRuntime_scout"})
    assert added == [] and new == old


def test_an_empty_name_counts_as_unmapped():
    m = _mod()
    old = HEAD + _mapping(("0", "proton_experimental", "75"), ("620", "", "250"),
                          ("440", "proton_9", "250")) + TAIL
    new, added = m.add_mappings(old, {"620": "SteamLinuxRuntime_scout"})
    assert added == ["620"]
    assert new == HEAD + _mapping(("0", "proton_experimental", "75"),
                                  ("620", "SteamLinuxRuntime_scout", "250"),
                                  ("440", "proton_9", "250")) + TAIL


def test_an_entry_without_a_name_key_counts_as_unmapped():
    m = _mod()
    bare = ('\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n\t\t\t\t\t"620"\n\t\t\t\t\t{\n'
            '\t\t\t\t\t\t"priority"\t\t"250"\n\t\t\t\t\t}\n\t\t\t\t}\n')
    new, added = m.add_mappings(HEAD + bare + TAIL, {"620": "SteamLinuxRuntime_scout"})
    assert added == ["620"]
    assert new == HEAD + _mapping(("620", "SteamLinuxRuntime_scout", "250")) + TAIL


def test_empty_and_missing_together():
    m = _mod()
    old = HEAD + _mapping(("620", "", "250")) + TAIL
    new, added = m.add_mappings(old, {"620": "SteamLinuxRuntime_scout", "400": "SteamLinuxRuntime_scout"})
    assert added == ["620", "400"]
    assert new == HEAD + _mapping(("620", "SteamLinuxRuntime_scout", "250"),
                                  ("400", "SteamLinuxRuntime_scout", "250")) + TAIL


def test_idempotent():
    m = _mod()
    once, _ = m.add_mappings(HEAD + TAIL, {"620": "SteamLinuxRuntime_scout"})
    twice, added = m.add_mappings(once, {"620": "SteamLinuxRuntime_scout"})
    assert added == [] and twice == once


def test_nested_appid_keys_elsewhere_do_not_count_as_mapped():
    m = _mod()
    # "620" also appears under ShaderCacheManager etc., at a different depth
    other = '\t\t\t\t"ShaderCacheManager"\n\t\t\t\t{\n\t\t\t\t\t"620"\n\t\t\t\t\t{\n\t\t\t\t\t}\n\t\t\t\t}\n'
    old = HEAD + other + _mapping(("0", "proton_experimental", "75")) + TAIL
    _new, added = m.add_mappings(old, {"620": "SteamLinuxRuntime_scout"})
    assert added == ["620"]


def test_not_a_steam_config_is_refused():
    m = _mod()
    try:
        m.add_mappings('"Something"\n{\n}\n', {"620": "SteamLinuxRuntime_scout"})
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_writes_a_file_and_keeps_a_backup(tmp_path, monkeypatch):
    m = _mod()
    monkeypatch.setattr(m, "steam_running", lambda: False)
    cfg = tmp_path / "config.vdf"
    cfg.write_text(HEAD + TAIL, encoding="utf-8")
    assert m.main(["--config", str(cfg)]) == 0
    assert '"SteamLinuxRuntime_scout"' in cfg.read_text(encoding="utf-8")
    assert (tmp_path / "config.vdf.skillfish-console.bak").read_text(encoding="utf-8") == HEAD + TAIL


def test_steam_running_means_no_write(tmp_path, monkeypatch):
    m = _mod()
    monkeypatch.setattr(m, "steam_running", lambda: True)
    cfg = tmp_path / "config.vdf"
    cfg.write_text(HEAD + TAIL, encoding="utf-8")
    assert m.main(["--config", str(cfg)]) == 0
    assert cfg.read_text(encoding="utf-8") == HEAD + TAIL
