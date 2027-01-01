"""Steam's config.vdf and the open launchers, as both panels read them."""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "system" / "usr" / "share" / "skillfish"))
import steamconf  # noqa: E402

T = "\t" * 5


def entry(game, tool):
    return f'{T}"{game}"\n{T}{{\n{T}\t"name"\t\t"{tool}"\n{T}\t"config"\t\t""\n{T}\t"priority"\t\t"250"\n{T}}}\n'


def config(*entries, after=""):
    block = '\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n' + "".join(entry(*e) for e in entries) + "\t\t\t\t}\n"
    return '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n' \
        + (block if entries else "") + after + '\t\t\t}\n\t\t}\n\t}\n}\n'


def test_the_default_is_replaced_wherever_it_is():
    """It used to be looked for in the first 400 letters: after five games it
    was not found and a second default was added in front."""
    games = [(str(n), "proton_9") for n in range(100, 110)]
    old = config(*games, ("0", "GE-Proton11-6"))
    new = steamconf.with_default(old, "GE-Proton11-12-x86_64")
    assert new.count('"0"\n') == 1 and steamconf.default_tool(new) == "GE-Proton11-12-x86_64"
    assert steamconf.games_with(new, "proton_9") == [g for g, _ in games]


def test_a_zero_of_another_section_is_left_alone():
    other = '\t\t\t\t"depots"\n\t\t\t\t{\n\t\t\t\t\t"0"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"x"\n\t\t\t\t\t}\n\t\t\t\t}\n'
    old = config(("620", "proton_9"), after=other)
    assert steamconf.default_tool(old) == ""
    new = steamconf.with_default(old, "GE")
    assert other in new and steamconf.default_tool(new) == "GE" and steamconf.games_with(new, "proton_9") == ["620"]


def test_the_section_is_made_when_it_is_missing():
    assert steamconf.default_tool(steamconf.with_default(config(), "GE")) == "GE"
    assert steamconf.with_default("something else", "GE") is None
    # cut short, with no end of the section: nothing is taken for an entry
    assert steamconf.default_tool(config(("0", "GE"))[:150]) == ""


@pytest.mark.parametrize("name, which", [("steam", "steam"), ("steamwebhelper", "steam"), ("heroic", "heroic")])
def test_an_open_launcher_is_seen_by_root_too(tmp_path, name, which):
    for pid, comm in (("10", "bash"), ("20", name)):
        (tmp_path / pid).mkdir()
        (tmp_path / pid / "comm").write_text(comm + "\n")
    (tmp_path / "30").mkdir()                      # gone while we look
    (tmp_path / "self").mkdir()
    assert steamconf.launcher_open(which, str(tmp_path))
    assert not steamconf.launcher_open({"steam": "heroic", "heroic": "steam"}[which], str(tmp_path))


def test_the_games_of_heroic_on_a_version(tmp_path):
    for name, tool in (("a", "GE-1"), ("b", "GE-2"), ("c", "GE-1")):
        (tmp_path / (name + ".json")).write_text(json.dumps({name: {"wineVersion": {"name": tool}}, "version": "v0"}))
    (tmp_path / "d.json").write_text("{ half")
    (tmp_path / "e.json").write_text("[]")
    assert steamconf.heroic_games_with(str(tmp_path), "GE-1") == ["a", "c"]
    assert steamconf.heroic_games_with(str(tmp_path / "none"), "GE-1") == []
