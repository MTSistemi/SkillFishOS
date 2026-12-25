# -*- coding: utf-8 -*-
"""A copy of a GE-Proton release with our corrected d3d12core.dll.

GE-Proton11-13 to 11-19 carry a vkd3d-proton that does not synchronize a
dispatch with the clear of a buffer right before it (proton/patches/0001 in the
repository, with the test that shows it). We do not redistribute Proton: the
release already installed is copied next to itself, under a name of its own, and
only d3d12core.dll is changed. The original stays as it was.

The copy costs almost no space: its files are hard links to those of the
original. That is why the four files that differ are never written through:
each one is made aside and then takes the place of the link.

No Qt in here. The Games page and the Remote Manager both run this file as a
separate process, as the desktop user:

    protonfix.py stato           JSON: what can be corrected, what already is
    protonfix.py correggi NAME   make the corrected copy where NAME is installed
"""
import json
import os
import re
import shutil
import sys
import tarfile
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
TOOLS = {
    "steam": HOME / ".var/app/com.valvesoftware.Steam/data/Steam/compatibilitytools.d",
    "heroic": HOME / ".var/app/com.heroicgameslauncher.hgl/config/heroic/tools/proton",
}
DATA = Path(__file__).resolve().parents[1] / "proton-fix"
SUFFIX = "-SkillFish"
DLL = {"64/d3d12core.dll": "files/lib/wine/vkd3d-proton/x86_64-windows/d3d12core.dll",
       "32/d3d12core.dll": "files/lib/wine/vkd3d-proton/i386-windows/d3d12core.dll"}


def release(folder):
    """GE-Proton11-19 for GE-Proton11-19 and GE-Proton11-19-x86_64, else None."""
    m = re.fullmatch(r"(GE-Proton\d+-\d+)(-x86_64)?", folder)
    return m.group(1) if m else None


def archive(folder):
    """Our library for this release, or None: it must be of the same release."""
    name = release(folder)
    path = DATA / (name + ".tar.xz") if name else None
    return path if path and path.is_file() else None


def folders(tools):
    try:
        return sorted(d.name for d in tools.iterdir() if d.is_dir())
    except OSError:
        return []


def status():
    can, done = set(), set()
    for tools in TOOLS.values():
        there = folders(tools)
        for name in there:
            if name.endswith(SUFFIX) and release(name[:-len(SUFFIX)]):
                done.add(name)
            elif archive(name) and release(name) + SUFFIX not in there:
                can.add(name)
    return {"ok": True, "correggibili": sorted(can), "corrette": sorted(done)}


def replace(path, data, mode):
    """New contents under the same name, without touching the linked original."""
    aside = path.with_name(path.name + ".new")
    aside.write_bytes(data)
    os.chmod(aside, mode)
    os.replace(aside, path)


def link(source, target):
    try:
        os.link(source, target, follow_symlinks=False)
    except OSError:                      # a file system without hard links
        shutil.copy2(source, target, follow_symlinks=False)


def make_copy(tools, folder):
    """Build the copy aside and give it its name only when it is complete."""
    source, name = tools / folder, release(folder) + SUFFIX
    target, aside = tools / name, tools / ("." + name + ".new")
    if target.is_dir():
        return name
    shutil.rmtree(aside, ignore_errors=True)
    try:
        shutil.copytree(source, aside, symlinks=True, copy_function=link)
        with tarfile.open(archive(folder), "r:xz") as tar:
            for member, inside in DLL.items():
                if not (aside / inside).is_file():
                    raise FileNotFoundError(inside)
                replace(aside / inside, tar.extractfile(member).read(), 0o555)
        # Steam knows a tool by the name in here, and two tools cannot share it
        vdf = aside / "compatibilitytool.vdf"
        text = vdf.read_text(encoding="utf-8")
        renamed = re.sub(r'"GE-Proton\d+-\d+(-x86_64)?"', '"%s"' % name, text)
        if renamed == text:
            raise ValueError("compatibilitytool.vdf")
        replace(vdf, renamed.encode("utf-8"), 0o644)
        version = aside / "version"
        stamp = version.read_text(encoding="utf-8").split()[0]
        replace(version, ("%s %s\n" % (stamp, name)).encode("utf-8"), 0o644)
        os.rename(aside, target)
    finally:
        shutil.rmtree(aside, ignore_errors=True)
    return name


def correct(folder):
    if not archive(folder):
        return {"ok": False, "errore": "no correction for %s" % folder}
    where = [k for k, tools in TOOLS.items() if folder in folders(tools)]
    if not where:
        return {"ok": False, "errore": "%s is not installed" % folder}
    try:
        for k in where:
            name = make_copy(TOOLS[k], folder)
    except (OSError, ValueError, KeyError, IndexError, tarfile.TarError) as e:
        return {"ok": False, "errore": "%s: %s" % (type(e).__name__, e)}
    return {"ok": True, "nome": name, "dove": where}


def main(argv):
    if argv[1:] == ["stato"]:
        out = status()
    elif len(argv) == 3 and argv[1] == "correggi":
        out = correct(argv[2])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    print(json.dumps(out))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
