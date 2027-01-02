"""The recipe of the two images, read without building them: what a review of
December 2026 found missing must not go missing again."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
ISO = ROOT / "iso"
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


def test_the_base_is_debian_13_with_its_updates():
    conf = (ISO / "auto" / "config").read_text(encoding="utf-8")
    assert "--distribution trixie" in conf
    for pocket in ("security", "updates", "backports"):
        assert f"--{pocket} true" in conf, pocket


def test_the_priorities_of_the_backports_are_those_we_ship():
    # live-build needs them while it installs, before skillfish-base brings them
    ours = ISO.parent / "system" / "etc" / "apt" / "preferences.d" / "skillfishos-backports.pref"
    assert ours.exists()
    build = (ISO / "build.sh").read_text(encoding="utf-8")
    assert build.index("preferences.d/skillfishos-backports.pref") < build.index("bash auto/config")


def test_what_debian_13_lacks_is_made_by_us():
    build = (ISO / "build.sh").read_text(encoding="utf-8")
    extra = (ISO.parent / "packages" / "debian-13" / "extra.sh").read_text(encoding="utf-8")
    asked = re.search(r"for ATTESO in (ttyd [a-z0-9 ]+); do", build).group(1).split()
    assert asked == ["ttyd", "libdrm2", "calamares"]
    for name in asked:
        assert f"make_{name.rstrip('2')}()" in extra


def test_every_step_with_its_own_settings_is_declared():
    # Calamares runs one that is not with no settings at all: the boot image was not
    # made again after the disk was encrypted
    text = (MODULES.parent / "settings.conf").read_text(encoding="utf-8")
    used = re.findall(r"^    - (\w+)@([\w-]+)$", text, re.M)
    declared = re.findall(r"^  - id: ([\w-]+)\n    module: (\w+)\n    config: (\S+)$", text, re.M)
    assert used
    for module, name in used:
        assert (name, module, f"{module}@{name}.conf") in declared, name
        assert (MODULES / f"{module}@{name}.conf").exists()


def test_a_new_user_has_favourites_in_the_menu():
    root = ISO.parent
    skel = (root / "system" / "etc" / "skel" / ".config" / "plasma-org.kde.plasma.desktop-appletsrc").read_text(encoding="utf-8")
    # true means "already taken from the list", and the list was never looked at
    assert "favoritesPortedToKAstats=false" in skel
    listed = re.search(r"^favorites=(.+)$", skel, re.M).group(1).split(",")
    ours = [x for x in listed if x.startswith("os.skillfish.")]
    shipped = {p.name for p in root.rglob("os.skillfish.*.desktop")}
    assert len(ours) >= 4 and set(ours) <= shipped


def test_the_checks_before_a_build_are_about_this_tree():
    """One of them asked a hook for a line that had moved to a package: no build could start."""
    text = (ROOT / "scripts/build-live-iso.sh").read_text(encoding="utf-8")
    checks = re.findall(r"^controlla \"[^\"]+\" \\\n\s+'?([^'\s]+)'? '([^']+)'", text, re.M)
    assert len(checks) == text.count("\ncontrolla ")
    for path, wanted in checks:
        assert wanted in (ROOT / "iso" / path).read_text(encoding="utf-8"), path


def test_the_fan_driver_is_forced_on_the_board_only():
    conf = (ROOT / "system/etc/modprobe.d/skillfish-nct6686.conf").read_text(encoding="utf-8")
    lines = [x for x in conf.splitlines() if x and x[0] != "#"]
    assert lines[0] == "blacklist nct6683" and len(lines) == 2
    assert lines[1].startswith("install nct6687 if /usr/local/bin/skillfish-is-bc250; then ")
    assert lines[1].split(" else ")[0].count("force=1") == 1 and "force" not in lines[1].split(" else ")[1]
    hook = (ROOT / "iso/config/hooks/normal/0050-nct6687.hook.chroot").read_text(encoding="utf-8")
    assert "options nct6687" not in hook and "/etc/modules" not in hook


def test_an_old_image_never_gets_the_name_of_the_new_one(tmp_path):
    import os
    import subprocess
    text = (ROOT / "iso/build.sh").read_text(encoding="utf-8")
    part = text[text.index('LB_ISO="'):]
    (tmp_path / "bin").mkdir()
    lb = tmp_path / "bin/lb"
    env = dict(os.environ, PATH="%s:%s" % (tmp_path / "bin", os.environ["PATH"]), ISO_FINALE="SkillFishOS-2-Generic-amd64.iso")
    (tmp_path / "SkillFishOS-1-BC250-amd64.iso").write_text("the other edition")
    (tmp_path / "SkillFishOS-amd64.hybrid.iso").write_text("left behind")
    for body, good in (("exit 1", False), ("exit 0", False), ("echo new > SkillFishOS-amd64.hybrid.iso", True)):
        lb.write_text("#!/bin/sh\n%s\n" % body)
        lb.chmod(0o755)
        r = subprocess.run(["bash", "-ec", part], cwd=tmp_path, env=env, capture_output=True, text=True)
        assert (r.returncode == 0) is good, r.stderr
        assert (tmp_path / env["ISO_FINALE"]).exists() is good
    assert (tmp_path / env["ISO_FINALE"]).read_text() == "new\n"
    assert (tmp_path / "SkillFishOS-1-BC250-amd64.iso").read_text() == "the other edition"
