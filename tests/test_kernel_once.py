"""A kernel to start once must not be tried again at every start: the note is on the EFI
partition, where GRUB can tear it off, and in /boot/grub only without one."""
import os
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HELPER = ROOT / "system" / "usr" / "local" / "bin" / "skillfish-kernel-helper"
SCRIPT = ROOT / "system" / "etc" / "grub.d" / "01_skillfish_once"
CFG = """submenu 'Advanced' $menuentry_id_option 'gnulinux-advanced-U' {
  menuentry 'one' --class x $menuentry_id_option 'gnulinux-7.9.9-t-advanced-U' {
"""


@pytest.fixture
def once(tmp_path):
    boot, esp, tools = tmp_path / "boot", tmp_path / "esp", tmp_path / "bin"
    for d in (boot, esp, tools):
        d.mkdir()
    (boot / "vmlinuz-7.9.9-t").write_text("k")
    for name in ("grub-editenv", "grub-reboot"):
        tool = tools / name
        tool.write_text('#!/bin/sh\necho "%s $*" >> "%s"\n[ "$2" != create ] || echo x > "$1"\n' % (name, tmp_path / "calls"))
        tool.chmod(0o755)
    helper = tmp_path / "helper"
    helper.write_text(HELPER.read_text(encoding="utf-8").replace("/boot/vmlinuz-", f"{boot}/vmlinuz-"), encoding="utf-8")

    def run(menu):
        (tmp_path / "grub.cfg").write_text(menu)
        env = dict(os.environ, PATH=f"{tools}:{os.environ['PATH']}", SKF_ESP=str(esp), SKF_GRUB_CFG=str(tmp_path / "grub.cfg"))
        r = subprocess.run(["bash", str(helper), "once", "7.9.9-t"], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return (tmp_path / "calls").read_text()
    return run


TARGET = "gnulinux-advanced-U>gnulinux-7.9.9-t-advanced-U"


def test_the_note_goes_on_the_efi_partition(once):
    calls = once("load_env skf_once\n" + CFG)
    assert f"skillfish-once.env set skf_once={TARGET}" in calls and "grub-reboot" not in calls


def test_a_menu_that_does_not_read_it_gets_the_old_note(once):
    assert once(CFG) == f"grub-reboot {TARGET}\n"


def test_the_menu_tears_the_note_off_before_following_it():
    out = subprocess.run(["sh", str(SCRIPT)], env=dict(os.environ, SKF_ESP_UUID="AB12-CD34"),
                         capture_output=True, text=True, check=True).stdout
    assert "--set=skf_esp AB12-CD34" in out
    assert out.index("save_env") < out.rindex("load_env") < out.index("set default=")
    if shutil.which("grub-script-check"):
        subprocess.run(["grub-script-check"], input=out, text=True, check=True)
