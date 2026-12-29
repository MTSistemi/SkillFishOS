---
title: Gaming and emulation
description: Steam, gamescope, EmuDeck, ES-DE, Heroic, Android and controllers.
group: Usage
order: 1
---

SkillFishOS was born to play. The gaming stack is configured; at the first start a window asks which programs you want (Steam and Heroic are already ticked), and you add **your** games and **your** ROMs.

## Our Mesa (Vulkan driver)

On a BC-250 with the SkillFishOS kernel our **Mesa/RADV** build is already the driver of the whole machine, launchers included. It opens the compute queues the stock driver keeps closed on this GPU: measured **+4% in Cyberpunk 2077**, **+12% with FSR 4 on**. The **Games** section of the [Control Center](/en/docs/control-center) turns it off and on. On a different kernel those compute queues wedge the GPU, and there the switch refuses to start. 32-bit programs stay on Debian's driver.

## Steam and Proton

**Steam** (via [Flatpak](https://flatpak.org/)) is integrated with **[gamescope](https://github.com/ValveSoftware/gamescope)** (Valve's micro-compositor), **[gamemode](https://github.com/FeralInteractive/gamemode)** and **[MangoHud](https://github.com/flightlessmango/MangoHud)**. A dedicated **console session** (gamescope, Big Picture style) is selectable at login. Windows games run through **Proton**: the Control Center's Games section lists the current **GE-Proton** releases, installs them for Steam and Heroic and sets the default one. In some Direct3D 12 games 11-13 to 11-20 show glitches on this board: for 11-19 and 11-20 press **Fix Direct3D 12** and pick the copy ending in `-SkillFish`.

## Non-Steam games: Heroic

**[Heroic Games Launcher](https://heroicgameslauncher.com/)** manages **Epic Games** and **GOG** titles, and Windows games via **GE-Proton**. With **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** you can install other Proton/Wine versions by hand, on top of the ones the Control Center already installs. Heroic games can be added to Steam (with their cover art).

## Emulation: EmuDeck + ES-DE

**[EmuDeck](https://www.emudeck.com/)** installs and configures, in a few clicks, a complete set of emulators (Flatpak): **RetroArch, Dolphin, PCSX2, PPSSPP, melonDS, PrimeHack, Ryujinx, ScummVM** and more. You start it from Control Center → **Emulators**, where single emulators can be installed too. The frontend is **[ES-DE](https://es-de.org/)** (EmulationStation Desktop Edition).

On SkillFishOS the `~/Emulation` folder can point to a network **NAS** (BIOS, ROMs and saves shared across machines).

> **Warning:** ES-DE rewrites its settings file on exit: edit them while the program is **closed**.
>
> **Warning:** For **Ryujinx**, firmware and keys must be imported by the user: the firmware expects each NCA as a directory. **Games, ROMs, BIOS and keys are not included** in the system — a deliberate legal choice: SkillFishOS provides the tools, you supply the content.

## Android and more

- **[Waydroid](https://waydro.id/)** for Android apps/games: not preinstalled, but our kernel has the binder driver it needs;
- **[Sober](https://sober.vinegarhq.org/)** as a Roblox player — not preinstalled, grab it from the store with `flatpak install flathub org.vinegarhq.Sober`. It is an 18 MB app that drags in 1.1 GB of GNOME runtime: keeping it out of the image is what keeps the ISO small.

> Note: local AI and Android should not be used together with heavy games, because they share the same GPU and memory.

## Controllers

The recommended, tested configuration:

- **2× DualShock 4 over Bluetooth** — with gyroscope (useful for *motion* in games like Mario Kart), connected to the integrated Realtek adapter;
- **controller over USB** — a **data** cable makes it appear as an Xbox 360 (`xpad` driver, XInput), without a gyroscope.

The `xpad`, `hid_playstation` and `hid_nintendo` drivers are included in the kernel. To re-pair a DS4: hold *Share + PS* until it blinks, then pair from the Bluetooth GUI.

## Frame generation

**FreeFG** adds frames between the ones the game draws. From Control Center → **Games** → **Frame generation**: *Download FreeFG*, pick the game, *Install in the game*. It makes the picture smoother, not the game more responsive: use it when the game already runs at 40 frames or more.

## Upscaling

Our Mesa carries **FSR 4** through **[OptiScaler](https://github.com/optiscaler/OptiScaler)** on the game's DLSS path: GE-Proton 11 downloads OptiScaler by itself when it finds `PROTON_USE_OPTISCALER=1`, the game must be set to DLSS, and AMD's FSR 4 library (`amdxcffx64.dll`, from AMD's Windows driver) goes next to the game. The alternatives are **gamescope** upscaling (FSR1/NIS) and XeSS, where a game has it built in. For *CPU-bound* titles (e.g. *Black Myth: Wukong*), lowering resolution or GPU clock won't help — see [GPU and overclock](/en/docs/gpu-overclock).

## Sources

- [Steam](https://store.steampowered.com/) · [gamescope](https://github.com/ValveSoftware/gamescope) · [gamemode](https://github.com/FeralInteractive/gamemode) · [MangoHud](https://github.com/flightlessmango/MangoHud)
- [Heroic](https://heroicgameslauncher.com/) · [ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt) · [Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)
- [EmuDeck](https://www.emudeck.com/) · [ES-DE](https://es-de.org/) · [RetroArch](https://www.retroarch.com/)
- [Waydroid](https://waydro.id/) · [Sober](https://sober.vinegarhq.org/)
