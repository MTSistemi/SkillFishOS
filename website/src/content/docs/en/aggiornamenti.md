---
title: Updates and repository
description: How SkillFishOS updates safely, without being broken by an update.
group: Usage
order: 4
---

SkillFishOS is based on **Debian 13** (*stable*), with its security updates and, for graphics and audio, the newer packages of its *backports*. Images up to 26.06.5 were built on Debian sid, the development branch: the **Status** page of the Control Center tells which base you are on and offers the move. On "exotic" hardware like the BC-250, a bad update (of Mesa, firmware or the kernel) can still break the system. SkillFishOS addresses this with two tools.

## 1. Our own components, from a dedicated repository

The most critical parts are built and distributed by **us**, from our **own, signed APT repository**:

- the optimized **[kernel](/en/docs/kernel)** (image + headers);
- the **V/F governor** and the overclock tools;
- the [Control Center](/en/docs/control-center) **native apps**;
- the **steampunk theme** and the **branding**;
- the system configuration.

Publishing a component from our own repo means we can **test it first** on the real hardware and update it **only when it brings benefits** — not whenever upstream happens to change.

## 2. The fragile parts do not move on their own

Some packages that come from Debian are delicate on this hardware. Each one is protected in its own way:

- **the kernel**: ours is held (`apt-mark hold`) and changes only when we publish a new one (see [kernel](/en/docs/kernel));
- **Mesa / Vulkan drivers (RADV)**: ours lives in a folder of its own, `/opt/skillfish-gfx1013`, so an update of Debian's Mesa does not replace it;
- **KDE Plasma**: an update that would remove the desktop is refused;
- **Discover**: it stays out (**APT pinning**, priority -1), because it offered exactly that kind of update. The Hub took its place.

Everything else keeps arriving from Debian as usual.

## How to update

Open the **SkillFishOS Hub** and press **Update all**: it takes care of **APT, Flatpak, Snap and firmware** in one place. From a terminal, like on any Debian system:

```bash
sudo apt update && sudo apt full-upgrade
```

Thanks to the [Snapper](/en/docs/storage-snapshot) hooks, a Btrfs snapshot is created **before and after** every update. If something goes wrong, open Control Center → **Snapshots**, pick the one from before the update and press **Go back to this one**.

> In short: **we** give you a tested kernel, driver, apps and themes; **Debian** gives you the rest of the updated software; the fragile parts are protected one by one; **Btrfs** is the safety net.

## The official repository

The SkillFishOS APT repo is **live**, GPG-signed and hosted on **GitHub Pages** (suite `aetherium`):

```bash
# 1. import the signing key
sudo curl -fsSL https://mtsistemi.github.io/SkillFishOS/skillfishos-archive-keyring.gpg \
  -o /usr/share/keyrings/skillfishos-archive-keyring.gpg
# 2. add the repo
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.gpg] \
https://mtsistemi.github.io/SkillFishOS aetherium main" \
  | sudo tee /etc/apt/sources.list.d/skillfishos.list
# 3. install/update the kernel via apt
sudo apt update && sudo apt install skillfishos-kernel
```

Recent SkillFishOS builds ship it **pre-configured**; otherwise the commands above set it up. The [kernel](/en/docs/kernel)
(152 MB image) is published as a GitHub *release asset*: the tiny `skillfishos-kernel`
package downloads and installs it automatically, so the update still goes through `apt`. The
repo is managed with **[reprepro](https://salsa.debian.org/debian/reprepro)** and the client
verifies the signature via the dedicated *keyring*.

## Sources

- [Debian 13 (trixie)](https://www.debian.org/releases/trixie/)
- [APT pinning — Debian manual](https://wiki.debian.org/AptConfiguration)
- [reprepro](https://salsa.debian.org/debian/reprepro) — APT repository management
- [Snapper](http://snapper.io/) — pre/post APT snapshots
