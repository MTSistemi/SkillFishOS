"""The Steam overlay's Vulkan manifests follow the installed client.

ValveSoftware/steam-for-linux#13921: as a flatpak, the steamrt64 client leaves
the manifests on ubuntu12_64/ and every Vulkan game dies at its first frame.
"""
import os
import pathlib
import shutil
import subprocess

import pytest

SCRIPT = (pathlib.Path(__file__).resolve().parents[1]
          / "system" / "usr" / "local" / "bin" / "skillfish-steam-overlay-fix")
SHARE = ".var/app/com.valvesoftware.Steam/.local/share"

pytestmark = pytest.mark.skipif(os.name == "nt" or not shutil.which("sh"),
                                reason="POSIX shell only")


def _home(tmp_path, folders=("64", "32"), new_client=True):
    layers = tmp_path / SHARE / "vulkan" / "implicit_layer.d"
    layers.mkdir(parents=True)
    for bits, arch in (("64", "x86_64"), ("32", "i386")):
        (layers / f"steamoverlay_{arch}.json").write_text(
            '{\n\t"layer":\n\t{\n\t\t"library_path": "%s/%s/Steam/ubuntu12_%s/'
            'steamoverlayvulkanlayer.so",\n\t\t"note": "/ubuntu12_64/ stays"\n\t}\n}\n'
            % (tmp_path, SHARE, bits))
        if new_client and bits in folders:
            lib = tmp_path / SHARE / "Steam" / f"steamrt{bits}"
            lib.mkdir(parents=True)
            (lib / "steamoverlayvulkanlayer.so").write_text("")
    return layers


def _run(tmp_path, *args):
    return subprocess.run(["sh", str(SCRIPT), *args], capture_output=True, text=True,
                          env={**os.environ, "HOME": str(tmp_path)})


def test_moves_both_manifests_and_nothing_else(tmp_path):
    layers = _home(tmp_path)
    r = _run(tmp_path)
    assert r.returncode == 0 and r.stderr == ""
    for bits, arch in (("64", "x86_64"), ("32", "i386")):
        text = (layers / f"steamoverlay_{arch}.json").read_text()
        assert f"/steamrt{bits}/steamoverlayvulkanlayer.so" in text
        assert '"note": "/ubuntu12_64/ stays"' in text
    assert sorted(p.name for p in layers.iterdir()) == [
        "steamoverlay_i386.json", "steamoverlay_x86_64.json"]


def test_second_run_changes_nothing(tmp_path):
    layers = _home(tmp_path)
    _run(tmp_path)
    f = layers / "steamoverlay_x86_64.json"
    before = (f.stat().st_mtime_ns, f.stat().st_ino)
    r = _run(tmp_path)
    assert r.stdout == ""
    assert (f.stat().st_mtime_ns, f.stat().st_ino) == before


def test_old_client_is_left_alone(tmp_path):
    layers = _home(tmp_path, new_client=False)
    before = (layers / "steamoverlay_x86_64.json").read_text()
    assert _run(tmp_path).stdout == ""
    assert (layers / "steamoverlay_x86_64.json").read_text() == before


def test_only_the_manifest_whose_library_exists(tmp_path):
    layers = _home(tmp_path, folders=("64",))
    _run(tmp_path)
    assert "/steamrt64/" in (layers / "steamoverlay_x86_64.json").read_text()
    assert "/Steam/ubuntu12_32/" in (layers / "steamoverlay_i386.json").read_text()


def test_dry_run_only_talks(tmp_path):
    layers = _home(tmp_path)
    r = _run(tmp_path, "--dry-run")
    assert "would point" in r.stdout
    assert "/Steam/ubuntu12_64/" in (layers / "steamoverlay_x86_64.json").read_text()


def test_no_steam_is_fine(tmp_path):
    r = _run(tmp_path)
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")
