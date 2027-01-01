# -*- coding: utf-8 -*-
"""Which Proton the launchers use: Steam's config.vdf, and whether one is open.

Shared by the Control Center and by the Remote Manager, which used to hold a
copy each. Only text goes in and out: who reads and writes the file, and as
which user, is the caller's business.
"""
import json
import os
import re

# What the processes of a launcher are called. `flatpak ps` is no good here: it
# looks in the session folder of whoever asks, so for root, which is what the
# Remote Manager is, no launcher was ever open.
PROCESSES = {"steam": ("steam", "steamwebhelper"), "heroic": ("heroic",)}


def launcher_open(which, proc="/proc"):
    """True while Steam ("steam") or Heroic ("heroic") is running, for any user."""
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return False
    for p in pids:
        try:
            with open(os.path.join(proc, p, "comm")) as f:
                if f.read().strip() in PROCESSES[which]:
                    return True
        except OSError:
            # it ended while we were looking
            continue
    return False


def _block(text):
    """Where the inside of CompatToolMapping begins and ends, or None."""
    m = re.search(r'"CompatToolMapping"\s*\{', text)
    if not m:
        return None
    depth = 1
    for t in re.finditer(r'"(?:\\.|[^"\\])*"|[{}]', text[m.end():]):
        depth += {"{": 1, "}": -1}.get(t.group(), 0)
        if not depth:
            return m.end(), m.end() + t.start()
    return None


def _entries(text):
    """[(game id, tool, where the entry begins, where it ends)], "0" being the default."""
    b = _block(text)
    if not b:
        return []
    out = []
    for m in re.finditer(r'"(\d+)"\s*\{([^{}]*)\}', text[b[0]:b[1]]):
        n = re.search(r'"name"\s*"([^"]*)"', m.group(2))
        out.append((m.group(1), n.group(1) if n else "", b[0] + m.start(), b[0] + m.end()))
    return out


def default_tool(text):
    """The tool every game without one of its own starts with, or ""."""
    return next((tool for game, tool, _a, _b in _entries(text) if game == "0"), "")


def games_with(text, *tools):
    """The ids of the games the user gave one of these tools to."""
    return [game for game, tool, _a, _b in _entries(text) if game != "0" and tool in tools]


def with_default(text, tool):
    """The same file with this default tool, or None if it is not a Steam one."""
    entry = ('"0"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"%s"\n\t\t\t\t\t\t"config"\t\t""\n'
             '\t\t\t\t\t\t"priority"\t\t"75"\n\t\t\t\t\t}' % tool)
    old = [(a, b) for game, _t, a, b in _entries(text) if game == "0"]
    if old:
        return text[:old[0][0]] + entry + text[old[0][1]:]
    b = _block(text)
    if b:
        return text[:b[0]] + "\n\t\t\t\t\t" + entry + text[b[0]:]
    s = re.search(r'"Steam"\s*\{', text)
    if not s:
        return None
    return (text[:s.end()] + '\n\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n\t\t\t\t\t' + entry + "\n\t\t\t\t}"
            + text[s.end():])


def heroic_games_with(folder, tool):
    """The games of Heroic set to this version; `folder` is its GamesConfig."""
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for n in names:
        if not n.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                conf = json.load(f).get(n[:-5]) or {}
            if (conf.get("wineVersion") or {}).get("name") == tool:
                out.append(n[:-5])
        except (OSError, ValueError, AttributeError):
            # a file of another kind, or half written: not a game to count
            continue
    return out
