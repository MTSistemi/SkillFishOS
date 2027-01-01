---
title: Useful commands
description: A terminal cheat-sheet to diagnose and tune SkillFishOS.
group: Reference
order: 4
---

SkillFishOS is designed **not** to require the terminal: the [Tuner](/en/docs/control-center) and the graphical apps are enough for normal use. This page is for those who want to **tinker** or diagnose. Privileged commands use `sudo`.

> Before risky experiments, remember the safety net: Btrfs snapshots and `skillfish-rollback` (see [Storage & snapshots](/en/docs/storage-snapshot)).

## System and kernel

```bash
uname -r                      # running kernel (should end with -skillfishos)
cat /proc/cmdline             # active boot parameters
journalctl -b -p err          # errors from the current boot
sudo skillfish-report         # what is out of place, and a text to paste when you ask for help
inxi -Fxxxz                   # full hardware summary (sudo apt install inxi)
```

## GPU, clocks and temperatures

```bash
# GPU temperature from amdgpu sysfs
cat /sys/class/drm/card*/device/hwmon/hwmon*/temp1_input   # °C ×1000
# V/F GPU governor status
systemctl status skillfish-vf-governor
cat /etc/skillfish-vf-governor.json                         # curve MHz/mV, ceiling, thresholds
# real-time GPU monitoring
nvtop        # or: radeontop
```

> On the BC-250 frequency control does **not** go through standard amdgpu sysfs but through the **V/F governor** (`skillfish-vf-governor`). Change the values from the [Tuner](/en/docs/control-center), not by hand.

## CPU — overclock/undervolt

```bash
systemctl status bc250-smu-oc.service   # off until you press "Save at boot" in the Tuner; then "inactive" is normal (one-shot)
cat /etc/bc250-smu-oc.conf              # saved clock/voltage (the file appears with "Save at boot")
lscpu | grep MHz                        # current core frequencies
sensors                                 # temperatures/voltages/fan (nct6687 driver, k10temp)
```

## Live Compute Units (skillfish-cu)

```bash
skillfish-cu get          # JSON state: active CUs + per-row (SE/SH) mask
sudo skillfish-cu max     # route all CUs (40)
sudo skillfish-cu stock   # back to 24 (driver baseline)
sudo skillfish-cu set 0x1f   # WGP mask for all rows (0x01=8 .. 0x07=24 .. 0x1f=40)
cat /run/skillfish/cu_active # "40/40" (also read by the HUD)
vulkaninfo | grep -i "deviceName\|driverName"   # GPU as seen by Vulkan (RADV)
```

CUs are best managed from the [Tuner](/en/docs/control-center) **grid** (click + presets, with "CU test"): from 8 to 40, and any pair can be switched off. **Keep at boot** keeps your choice after a restart.

Quick benchmarks:

```bash
sudo apt install skillfish-vkpeak clpeak sysbench   # the ones you miss
vkpeak                # FP32 throughput (GFLOPS)
clpeak                # memory bandwidth (GB/s)
sysbench cpu run      # CPU stress/benchmark
```

## Unified memory (VRAM/GTT)

```bash
cat /proc/cmdline | tr ' ' '\n' | grep -E 'ttm\.'   # GTT/TTM params
glxinfo | grep -i "memory"                                 # memory seen by the driver (sudo apt install mesa-utils)
skillfish-memcfg get                                       # memory reserved for the GPU (UMA split)
sudo skillfish-memcfg set 4096                             # change it, in MB: 512, 1024, 2048, 4096, 6144, 8192…; from the next boot
skillfish-memcfg status                                    # whether the firmware accepted the last request
free -h                                                     # shared RAM/GDDR6
```

## Gaming

```bash
flatpak list                         # Flatpak apps (Steam, EmuDeck emulators…)
flatpak update                        # update Flatpak apps
gamescope -- %command%               # (set this in Steam launch options)
# Bluetooth controllers
bluetoothctl                         # scan on / pair / connect / trust
```

## Local AI

```bash
# a single native service — no containers: Docker is not installed
systemctl status skillfish-unsloth   # AI engine status
sudo systemctl start skillfish-unsloth   # start it
sudo systemctl stop skillfish-unsloth    # stop it and free GPU/RAM
curl -s localhost:8888/              # the Unsloth Studio UI (loopback only)
```

## Snapshots and rollback (Btrfs)

```bash
sudo snapper list                    # list snapshots
sudo snapper create -d "before X"    # manual snapshot
sudo btrfs subvolume list /          # subvolumes (@, @home, @log, @cache, @games)

# go back to a snapshot, for real (takes effect at the next reboot)
sudo /usr/local/bin/skillfish-rollback --list       # which snapshots are available
sudo /usr/local/bin/skillfish-rollback 12           # make snapshot 12 the running system
sudo /usr/local/bin/skillfish-rollback --undo       # changed your mind: put the old one back
sudo /usr/local/bin/skillfish-rollback --clean      # drop the systems set aside by past rollbacks

# from the GRUB menu → "SkillFishOS snapshots" you get the same snapshot
# READ-ONLY: good to look around and rescue files, then run the command above

# the system does not start: from a live USB stick
sudo /usr/local/bin/skillfish-rollback --disks                    # the installed systems it finds
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # their snapshots
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # put snapshot 12 back
```

## Updates and repository

```bash
sudo apt update && sudo apt full-upgrade   # update the system
apt-mark showhold                          # held packages (incl. the kernel)
sudo apt install skillfishos-kernel        # install/update the kernel from the repo
apt policy <package>                        # which repo/version a package comes from
```

## Network and remote access

```bash
nmcli device status                  # network interface status
ip a                                 # IP addresses
systemctl status skillfish-dashboard # Remote Manager: https://<ip>:8443 (also the remote desktop)
hostname -I                          # IP to type in the browser
```

## Display (DisplayPort HPD)

```bash
systemctl status skillfish-dp-hotswap   # daemon that works around the broken HPD
xrandr                                   # outputs and resolutions (X11 session)
```

## Sources

- [Btrfs wiki](https://btrfs.readthedocs.io/) · [Snapper](http://snapper.io/)
- [Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html) · [vulkaninfo](https://github.com/KhronosGroup/Vulkan-Tools)
- [Arch Wiki](https://wiki.archlinux.org/) — reference for many Linux commands
