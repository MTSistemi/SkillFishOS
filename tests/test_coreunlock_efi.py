"""The core unlock that runs before GRUB must always end in a start of the system.

It resets the board by itself, before the boot menu: a mistake here is a board that
never starts. The program is compiled for the host with a pretend SMU and pretend
firmware variables (coreunlock_host.c), and each way the hardware can answer is tried.
"""
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "system/usr/share/skillfish/coreunlock"

pytestmark = pytest.mark.skipif(shutil.which("gcc") is None, reason="needs gcc")


@pytest.fixture(scope="module")
def board(tmp_path_factory):
    exe = tmp_path_factory.mktemp("coreunlock") / "host"
    subprocess.run(
        ["gcc", "-O1", "-fshort-wchar", "-fno-builtin", "-DHOST_TEST", "-DEFI_PLATFORM=1",
         "-I", str(SRC), "-I", str(SRC / "yoppeh-efi"), "-o", str(exe),
         str(ROOT / "tests/coreunlock_host.c")], check=True, capture_output=True, text=True)

    def run(mask="77", keeps=1, variables="ok", smu="ok", starts=20):
        out = subprocess.run([str(exe), mask, str(keeps), variables, smu, str(starts)],
                             check=True, capture_output=True, text=True, timeout=20)
        return out.stdout.splitlines()
    return run


def test_a_normal_board_resets_once_and_leaves_no_count_behind(board):
    assert board() == ["reset mask=ff count=1", "goes on mask=ff count=-1 writes=1"]


def test_with_the_cores_already_on_nothing_is_written(board):
    assert board(mask="ff") == ["goes on mask=ff count=-1 writes=0"]


def test_a_board_that_loses_the_mask_starts_after_two_resets(board):
    lines = board(keeps=0)
    assert [x.split()[0] for x in lines] == ["reset", "reset", "goes"]
    # the count stays, so the next start does not try again before GRUB
    assert "count=2" in lines[-1]


@pytest.mark.parametrize("mask", ["3f", "75", "7f", "00"])
def test_another_mask_may_mean_broken_cores_and_is_left_alone(board, mask):
    assert board(mask=mask) == ["goes on mask=%s count=-1 writes=0" % mask]


@pytest.mark.parametrize("variables", ["refused", "lost", "broken"])
def test_without_a_count_there_is_no_reset(board, variables):
    lines = board(keeps=0, variables=variables)
    assert len(lines) == 1 and lines[0].startswith("goes on")


@pytest.mark.parametrize("smu", ["mute", "deaf"])
def test_an_smu_that_does_not_do_it_does_not_reset(board, smu):
    lines = board(smu=smu)
    assert len(lines) == 1 and lines[0].startswith("goes on mask=77 count=-1")


def test_the_program_shipped_is_the_one_in_the_source():
    """The .efi is built by hand and committed: a change to main.c without a new build
    would ship the old program. The text of the new message is only in the new one."""
    binary = (SRC / "bc250-unlock.efi").read_bytes()
    assert "SkillFishUnlockResets".encode("utf-16-le") in binary
    assert "do not stay on after the reset".encode("utf-16-le") in binary
