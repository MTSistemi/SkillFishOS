# -*- coding: utf-8 -*-
"""The driver of the voltage regulators (kernel patch 0329) against a made-up chip."""
import os
import re
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
KERNEL = os.path.join(os.path.dirname(HERE), "kernel-build")
PATCH = os.path.join(KERNEL, "userpatches-350", "0329-bc250-vrm-sensors.mypatch")


def driver():
    """The source of the driver, out of the patch that adds it."""
    with open(PATCH, encoding="utf-8") as f:
        text = f.read()
    part = text.split("+++ b/drivers/hwmon/bc250_vrm.c\n", 1)[1].split("\n--- ", 1)[0]
    head, _, body = part.partition("\n")
    lines = [line[1:] for line in body.split("\n") if line.startswith("+")]
    assert head == "@@ -0,0 +1,%d @@" % len(lines)
    return "\n".join(lines) + "\n"


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs a C compiler")
def test_the_driver_reads_a_made_up_regulator(tmp_path):
    source = driver()
    (tmp_path / "bc250_vrm.c").write_text(source, encoding="utf-8")
    (tmp_path / "linux").mkdir()
    for name in re.findall(r"#include <linux/(\w+\.h)>", source):
        (tmp_path / "linux" / name).write_text("", encoding="utf-8")
    for name in ("chip.c", "kernel.h"):
        shutil.copy(os.path.join(HERE, "vrm", name), tmp_path)
    program = str(tmp_path / "chip")
    made = subprocess.run(["gcc", "-I", str(tmp_path), "-Wall", "-Werror", "-Wno-unused-function",
                           "-Wno-unused-variable", "-o", program, str(tmp_path / "chip.c")],
                          capture_output=True, text=True)
    assert made.returncode == 0, made.stderr
    run = subprocess.run([program], capture_output=True, text=True, timeout=20)
    assert run.returncode == 0 and run.stdout == "GOOD\n", run.stdout


def test_it_cannot_take_the_ports_away_from_the_fan():
    # an nct6687 that loads later must still find them free
    source = driver()
    assert "request_region(vrm_base" not in source and "devm_request_region" not in source
    assert "platform_device_register_simple(DRVNAME, -1, NULL, 0)" in source


def test_it_loads_on_this_board_only_and_the_build_includes_it():
    source = driver()
    assert source.count("DMI_MATCH(") == 1 and 'DMI_MATCH(DMI_BOARD_NAME, "AMD BC-250")' in source
    with open(os.path.join(KERNEL, "config-fragments", "skillfish-hwmon.myfrag"), encoding="utf-8") as f:
        assert "CONFIG_SENSORS_BC250_VRM=m" in f.read().split("\n")
