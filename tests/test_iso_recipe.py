"""The recipe of the two images, read without building them: what a review of
December 2026 found missing must not go missing again."""
import pathlib
import re

ISO = pathlib.Path(__file__).resolve().parents[1] / "iso"
LISTS = ISO / "config" / "package-lists"
MODULES = ISO / "config" / "includes.chroot" / "etc" / "calamares" / "modules"
BOARD, PC = "30-hardware-bc250.list.chroot", "31-hardware-pc.list.chroot"


def names(f):
    return [x.strip() for x in f.read_text(encoding="utf-8").splitlines()
            if x.strip() and not x.startswith("#")]


def edition(leaves_out):
    return [n for f in sorted(LISTS.glob("*.list.chroot")) if f.name != leaves_out for n in names(f)]


def test_no_package_is_listed_twice():
    for out in (BOARD, PC):
        every = edition(out)
        assert sorted(set(every)) == sorted(every)


def test_both_editions_have_what_every_machine_needs():
    # Recommends are off in the image, so each of these is there only if it is listed
    for out in (BOARD, PC):
        assert {"mesa-vulkan-drivers", "libvulkan1", "systemd-timesyncd", "rtkit", "nvtop", "figlet",
                "ntfs-3g", "libarchive-tools", "python3-evdev"} <= set(edition(out))


def test_each_edition_has_its_own_hardware_only():
    pc, board = set(edition(BOARD)), set(edition(PC))
    assert {"skillfish-mesa-gfx1013", "skillfish-gddr6", "skillfish-vaapi-encoder", "skillfish-fan"} <= board - pc
    assert "power-profiles-daemon" in pc - board
    build = (ISO / "build.sh").read_text(encoding="utf-8")
    assert BOARD in build and PC in build


def test_the_kernel_is_not_written_by_hand():
    for f in (ISO / "build.sh", ISO / "auto" / "config"):
        assert not re.search(r"\d+\.\d+\.\d+-skillfishos", f.read_text(encoding="utf-8")), f


def test_nothing_is_laid_over_our_own_packages():
    inc = ISO / "config" / "includes.chroot"
    assert not (inc / "etc" / "os-release").exists()
    assert not list((inc / "usr" / "local").rglob("skillfish-*"))


def test_the_board_gets_its_p_states_when_it_is_installed():
    t = (MODULES / "shellprocess@boot_reconfigure.conf").read_text(encoding="utf-8")
    steps = [x for x in t.splitlines() if x.startswith("    - ")]
    acpi = [i for i, x in enumerate(steps) if "skillfish-acpi-pstates auto" in x]
    grub = [i for i, x in enumerate(steps) if "update-grub" in x]
    assert acpi and acpi[0] < grub[0]


def test_the_installer_does_not_stay():
    assert "purge calamares" in (MODULES / "shellprocess@post-install.conf").read_text(encoding="utf-8")
