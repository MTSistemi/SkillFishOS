#!/usr/bin/env python
import configparser
import argparse
import contextlib
import fcntl
import os
import sys
import subprocess
import time
from pathlib import Path
from textwrap import dedent

from bc250_smu import Bc250Smu
import bc250_limits as limits

def get_config(path):
    config = configparser.ConfigParser()
    config.read(path)

    frequency = config.getint("overclock", "frequency")
    scale = config.getint("overclock", "scale")
    max_temp = config.getint("overclock", "max_temperature")

    return frequency, scale, max_temp

def write_config(frequency, scale, max_temp, path):
    config = configparser.ConfigParser()
    config["overclock"] = {
        "frequency": frequency,
        "scale": scale,
        "max_temperature": max_temp
    }

    with open(path, "w") as f:
        config.write(f)

def write_service(service_path, config_path):
    unit = dedent(f"""
    [Unit]
    Description=AMD BC-250 CPU Overclock

    [Service]
    ExecStart={sys.executable} {__file__} --apply {config_path}
    Restart=no

    [Install]
    WantedBy=multi-user.target
    """)

    with open(service_path, "w") as f:
        f.write(unit)


# One writer at a time on the SMU: the V/F governor, its watchdog and the GDDR6
# reader take the same lock around their own transactions.
SMU_LOCK = "/run/skillfish-smu.lock"


@contextlib.contextmanager
def smu_lock(wait=3.0):
    """Hold the shared lock, waiting `wait` seconds at most, then go on anyway."""
    try:
        fd = os.open(SMU_LOCK, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    except OSError:
        yield
        return
    end = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.monotonic() >= end:
                break
            time.sleep(0.005)
    try:
        yield
    finally:
        os.close(fd)


# What the processor is running, as far as we know: written after every success,
# gone at every boot with the rest of /run. The configuration file cannot say it:
# it holds what was chosen, and only "Save at boot" applies it again. The thermal
# guard works from here, and so does the order of the two commands below.
APPLIED = "/run/skillfish-cpu-applied"


def applied_frequency():
    """The clock set since the board was switched on, or None."""
    try:
        with open(APPLIED, encoding="utf-8") as f:
            for line in f:
                if line.startswith("frequency="):
                    return int(line.split("=", 1)[1])
    except (OSError, ValueError):
        # nothing applied yet
        return None
    return None


def write_applied(frequency, scale, max_temp):
    """Written aside and renamed: the guard reads it at any moment."""
    try:
        with open(APPLIED + ".tmp", "w", encoding="utf-8") as f:
            f.write(f"frequency={frequency}\nscale={scale}\n"
                    f"max_temperature={max_temp}\nstamp={time.time_ns()}\n")
        os.replace(APPLIED + ".tmp", APPLIED)
    except OSError as e:
        print(f"could not write {APPLIED}: {e}", file=sys.stderr)


def set_clock(smu, frequency, scale, before):
    """⚠️ Going down, the clock first. A deeper undervolt belongs to the lower clock
    it was asked with: sent before it, the board ran it at the old one."""
    if before is not None and frequency < before:
        smu.q3_0x8f_set_max_cpu_boost_clk(frequency)
        smu.q3_0x50_scale_f_vid_curve(scale)
    else:
        smu.q3_0x50_scale_f_vid_curve(scale)
        smu.q3_0x8f_set_max_cpu_boost_clk(frequency)


def apply_config(path):
    frequency, scale, max_temp = get_config(path)

    if frequency > limits.freq_max or frequency < limits.freq_min:
        raise ValueError("Frequency out of range")

    if scale > limits.scale_max or scale < limits.scale_min:
        raise ValueError("Scale out of range")

    if max_temp > limits.temp_max or max_temp < limits.temp_min:
        raise ValueError("Temperature out of range")

    if os.geteuid() != 0:
        print("Elevating privileges to access PCI config space")
        os.execvp("sudo", ["sudo", sys.executable, __file__, *sys.argv[1:]])

    with smu_lock():
        # The timeout is a number of polls, and the default of 100 is over in about
        # a millisecond: a busy SMU then looked like a refusal ("status 0x00").
        smu = Bc250Smu(use_flock=True, timeout=5000)
        try:
            print("Probing SMU Communication...", end = '')
            smu.check_test_message()
            print(" Test Message OK")

            print(f"Applying {frequency} MHz @ Scale {scale}, {max_temp}°C")

            smu.q3_0x8b_set_cpu_max_temperature(max_temp)
            smu.q3_0x8c_set_gpu_max_temperature(max_temp)

            smu.disable_extra_cpu_gpu_voltage(True)

            set_clock(smu, frequency, scale, applied_frequency())
            write_applied(frequency, scale, max_temp)
        finally:
            smu.close()


config_path = "/etc/bc250-smu-oc.conf"
service_path = "/etc/systemd/system/bc250-smu-oc.service"

def install_config(path):
    if os.geteuid() != 0:
        print("Elevating privileges to install service")
        os.execvp("sudo", ["sudo", sys.executable, __file__, *sys.argv[1:]])

    frequency, scale, max_temp = get_config(path)
    write_config(frequency, scale, max_temp, config_path)
    print(f"written config to {config_path}")

    write_service(service_path, config_path)
    print(f"written service to {service_path}")
    print(f"\nenable using: systemctl enable bc250-smu-oc")

def uninstall_config():
    subprocess.run(["sudo", "rm", "-f", config_path])
    print(f"Deleted {config_path}")
    subprocess.run(["sudo", "rm", "-f", service_path])
    print(f"Deleted {service_path}")


def main() -> None:
    global smu

    parser = argparse.ArgumentParser(description = "Apply CPU overclock settings on AMD BC-250")

    parser.add_argument("-a", "--apply", action="store_true", help="Apply overclock configuration")
    parser.add_argument("-i", "--install", action="store_true", help="Install overclock configuration as service")
    parser.add_argument("-u", "--uninstall", action="store_true", help="Uninstall configuration")
    parser.add_argument("path", type=Path, nargs="?", help="configuration path")

    args = parser.parse_args()

    if args.uninstall:
        uninstall_config()
        return

    if args.path is None:
        parser.error("Path is required!")

    if args.apply:
        apply_config(args.path)

    if args.install:
        install_config(args.path)

if __name__ == "__main__":
    main()
