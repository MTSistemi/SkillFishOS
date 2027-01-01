"""The archive: a package that is refused leaves the old one in place and stops the
publication, and a copy that does not match its indexes is never pushed."""
import ast
import hashlib
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(os.name == "nt", reason="needs Linux")


def text(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def deb(folder, version, section="misc"):
    tree = folder / ("t" + version)
    (tree / "DEBIAN").mkdir(parents=True)
    (tree / "DEBIAN/control").write_text(
        "Package: demo\nVersion: %s\nArchitecture: all\nMaintainer: x <x@example.org>\n"
        "%sPriority: optional\nDescription: x\n" % (version, "Section: %s\n" % section if section else ""))
    out = folder / ("demo_%s_all.deb" % version)
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(tree), str(out)], check=True, capture_output=True)
    return out


@pytest.mark.skipif(not shutil.which("reprepro"), reason="needs reprepro")
def test_a_refused_package_leaves_the_old_one_and_nothing_goes_out(tmp_path):
    archive = tmp_path / "apt"
    (archive / "conf").mkdir(parents=True)
    (archive / "conf/distributions").write_text(
        "Codename: aetherium\nComponents: main\nArchitectures: amd64\n")
    tools = tmp_path / "bin"
    tools.mkdir()
    for name, body in (("gpg", "exit 0"), ("mirror", "touch %s/published" % tmp_path)):
        (tools / name).write_text("#!/bin/sh\n%s\n" % body)
        (tools / name).chmod(0o755)
    script = tmp_path / "rilascio"
    script.write_text(text("repo-server/bin/skillfish-rilascio")
                      .replace("ARCHIVIO=/srv/apt", "ARCHIVIO=%s" % archive)
                      .replace("/usr/local/bin/skillfish-sincronizza-mirror", str(tools / "mirror")))
    env = dict(os.environ, PATH="%s:%s" % (tools, os.environ["PATH"]))

    def run(*args):
        r = subprocess.run(["bash", str(script)] + [str(a) for a in args], capture_output=True, text=True, env=env)
        listed = subprocess.run(["reprepro", "-b", str(archive), "list", "aetherium"], capture_output=True, text=True)
        return r, listed.stdout

    r, listed = run(deb(tmp_path, "1.0"))
    assert r.returncode == 0 and "demo 1.0" in listed, r.stdout + r.stderr

    r, listed = run(deb(tmp_path, "2.0", section=""), "--pubblica")      # reprepro wants a section
    assert r.returncode == 1 and "ERROR" in r.stdout, r.stdout
    assert "demo 1.0" in listed, r.stdout
    assert not (tmp_path / "published").exists()

    broken = tmp_path / "broken.deb"
    broken.write_bytes(b"half a package")
    r, listed = run(broken, "--pubblica")
    assert r.returncode == 1 and "demo 1.0" in listed and not (tmp_path / "published").exists()

    r, listed = run(deb(tmp_path, "3.0"), "--pubblica")
    assert r.returncode == 0 and "demo 3.0" in listed and "demo 1.0" not in listed, r.stdout
    assert (tmp_path / "published").exists()


def test_a_copy_that_does_not_match_its_indexes_is_seen(tmp_path):
    import io
    source = text("scripts/sync-ghpages.py")
    node = next(n for n in ast.parse(source).body if getattr(n, "name", "") == "not_matching")
    scope = {"os": os, "io": io, "hashlib": hashlib}
    exec(compile(ast.Module([node], []), "x", "exec"), scope)
    check = scope["not_matching"]

    package = tmp_path / "pool/main/d/demo.deb"
    package.parent.mkdir(parents=True)
    package.write_bytes(b"whole")
    index = tmp_path / "dists/a/main/binary-amd64/Packages"
    index.parent.mkdir(parents=True)

    def write():
        index.write_text("Package: demo\nFilename: pool/main/d/demo.deb\nSHA256: %s\n\n"
                         % hashlib.sha256(b"whole").hexdigest())
        release = "Suite: a\nSHA256:\n %s 1 main/binary-amd64/Packages\n %s 1 main/binary-amd64/Packages.xz\n" % (
            hashlib.sha256(index.read_bytes()).hexdigest(), "0" * 64)
        (tmp_path / "dists/a/Release").write_text(release)
        (tmp_path / "dists/a/InRelease").write_text(release)

    write()
    assert check(str(tmp_path)) == []
    package.write_bytes(b"who")
    assert check(str(tmp_path)) == ["pool/main/d/demo.deb"]
    package.unlink()
    assert check(str(tmp_path)) == ["pool/main/d/demo.deb"]
    package.write_bytes(b"whole")
    index.write_text(index.read_text() + "\n")
    assert check(str(tmp_path)) == ["main/binary-amd64/Packages"]


def test_no_script_leaves_a_windows_checkout_with_windows_line_endings():
    """Maintainer scripts and tools without an extension used to be left out."""
    with open(os.path.join(ROOT, ".gitattributes"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    rules = [line.split() for line in lines
             if line.strip() and not line.startswith("#")]
    assert rules[0] == ["*", "text=auto", "eol=lf"]
    assert not [rule for rule in rules[1:] if "eol=crlf" in rule or "-eol" in rule]


def test_an_archive_that_does_not_answer_says_nothing_about_the_texts(monkeypatch, capsys):
    """The weekly check used to open an issue about stale texts when it could
    not even read the archive."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "check_staleness", os.path.join(ROOT, "scripts", "check-staleness.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "versioni_pubblicate", lambda: None)
    assert m.main() == 3
    assert "check skipped" in capsys.readouterr().out
