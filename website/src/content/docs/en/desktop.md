---
title: Desktop, theme and remote access
description: KDE Plasma 6, the steampunk theme, the system HUD, anti-suspend and remote access.
group: System
order: 4
---

SkillFishOS uses **[KDE Plasma 6](https://kde.org/plasma-desktop/)** as its desktop environment, dressed in a consistent steampunk theme and a set of tweaks specific to the BC-250.

## Sessions

The login screen (**SDDM**) asks for your password, unless you chose automatic login during the installation. Several sessions are available:

- **KDE Plasma X11** — *default*;
- **KDE Plasma Wayland** — selectable;
- **SkillFishOS Console (Big Picture)** — a [gamescope](https://github.com/ValveSoftware/gamescope) session made for the sofa (see [Gaming](/en/docs/gaming)).

## **Warning:** Anti-suspend (critical)

The BC-250 has **broken ACPI suspend**: if it sleeps, it **won't wake up** and needs a reset (see [hardware](/en/docs/hardware-bc250)). For this reason SkillFishOS switches system sleep off at every boot, on the BC-250 only:

```bash
systemctl status skillfish-no-sleep.service
```

Plasma then no longer offers *Sleep* and does not suspend an idle desktop. It is a **mandatory** measure: a suspended machine is also unreachable remotely. On an ordinary PC sleep works as usual.

## "SkillFish Steampunk" theme

The look is a coordinated brass/copper palette (accent **`#d8a849`**, dark surfaces) and consistent from **boot to desktop**: GRUB theme, Plymouth splash, SDDM greeter, fish-themed wallpaper. The theme package includes:

- **icons** (`SkillFishSteampunk`, with `breeze-dark` as a fallback) and dedicated **cursors**;
- a **Kvantum** style for Qt applications and a KDE **color scheme**;
- a **plasma theme**, a **Konsole** theme, window buttons and a global **look-and-feel** (`org.skillfish.steampunk`);
- themed user avatars and a selectable gallery.

> The default **Breeze** themes stay installed as a load-bearing fallback (in particular they provide the logout/shutdown dialog). They must not be removed.

## The SkillFish Abyss theme

Since 26.12.7 there is a second theme: **SkillFish Abyss**, dark, with the light of deep water and simple icons for the system and for our own programs. Other programs keep their own icons.

To use it: open the Control Center, page **Status**, and under *Actions* choose the **Theme**. Or open **System Settings**, then **Global Theme**, pick **SkillFish Abyss** and press **Apply**. **SkillFish Steampunk** stays the default. Wallpaper, lock screen, HUD, our programs and the Remote Manager pages follow the theme you choose. From a terminal:

```bash
skillfish-theme abyss        # steampunk | abyss | coral | medusa | pearl
```

26.12.8 adds three more, chosen the same way:

- **SkillFish Coral**: carbon black and red, with the light of embers;
- **SkillFish Medusa**: indigo and violet, like a jellyfish at night;
- **SkillFish Pearl**: light, white and ocean blue.

## System HUD (Conky)

In the top-right corner there's a brass-styled **HUD** built with **[Conky](https://github.com/brndnmtthws/conky)** showing in real time: per-core CPU bars with MHz/°C/W, GPU MHz/temperature/VRAM, RAM, disk, fan and the **connected Bluetooth devices** with their battery level (gamepads, audio…). The values come from dedicated helpers that read the hardware sensors directly.

## Remote access

The desktop is reached from the browser of another computer, through the [Remote Manager](/en/docs/controllo-remoto): turn it on, enable the **Desktop (KVM)** module and open `https://<board-ip>:8443`. It shows the real screen, with nothing to install on the other side. Nothing else listens on the network: the VNC server behind it (**[x11vnc](https://github.com/LibVNC/x11vnc)**) answers the machine itself only, with a password.

## Network, audio and applications

- **Network**: ethernet is managed by **NetworkManager**, so it's visible and configurable from the Plasma GUI.
- **Audio**: a full **[PipeWire](https://pipewire.org/)** stack (with Bluetooth support). Note: *active* DP→HDMI adapters can break the audio — see [Troubleshooting](/en/docs/risoluzione-problemi).
- **Base apps**: Dolphin file manager, Konsole terminal, Okular PDF viewer, Gwenview image viewer, Ark archiver, Spectacle screenshots. The browser, the office suite and the launchers are chosen in the window that opens at the first start; everything else comes from the **SkillFishOS Hub**.
- **Native SkillFishOS apps** (grouped under the **"SkillFishOS"** menu, installable/updatable as a `.deb` from the signed repo): the **[Control Center](/en/docs/control-center)** brings together in one window Tuner (BC-250 overclock/undervolt/fan/CU control), Fan, Monitor (live temperature/frequency/voltage/fan charts), Games, Profiles, Kernel (pick the boot kernel and uninstall old ones), Snapshots, AI (on-demand local LLM on the integrated GPU), Emulators, Console (the SteamOS-style "Big Picture" session, also from the login screen) and ISO; the **Hub** stays separate as the Discover-style software centre (APT + Flatpak + Snap) with app pages, a screenshot carousel and software-source management; **Base** is the hardware watchdog and freeze detector with desktop notification, always running in the background.
- **Display**: a daemon (`skillfish-dp-hotswap`) handles monitor detection, needed because the DisplayPort HPD is broken.

## Sources

- [KDE Plasma](https://kde.org/plasma-desktop/) · [Kvantum](https://github.com/tsujan/Kvantum)
- [Conky](https://github.com/brndnmtthws/conky) · [x11vnc](https://github.com/LibVNC/x11vnc)
- [PipeWire](https://pipewire.org/) · [SDDM](https://github.com/sddm/sddm)
- [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) · [NetworkManager](https://networkmanager.dev/)
