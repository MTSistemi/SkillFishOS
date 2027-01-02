---
title: Źródła i odnośniki
description: Wszystkie źródła, projekty i narzędzia, na których zbudowany jest SkillFishOS.
group: Materiały
order: 6
---

SkillFishOS to praca integracyjna: łączy dorobek wielu społeczności i projektów otwartoźródłowych. Ta strona zbiera źródła cytowane w dokumentacji oraz projekty, na których stoi system.

## Dokumentacja sprzętu BC-250

- **[bc250.info](https://bc250.info)** — wiki społeczności o płycie BC-250.
- **[elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)** — szczegółowa dokumentacja techniczna.

## Projekty pisane pod BC-250

- **[cyan-skillfish-governor (Magnap)](https://github.com/Magnap/cyan-skillfish-governor)** — zarządca SMU dla częstotliwości grafiki, używany do września 2026: dziś zastąpiony naszym własnym `skillfish-vf-governor`.
- **[bc250_smu_oc (bc250-collective)](https://github.com/bc250-collective/bc250_smu_oc)** — podkręcanie i obniżanie napięcia przez SMU.
- **[bc250-core-unlock (rw-r-r-0644)](https://github.com/rw-r-r-0644/bc250-core-unlock)** — odblokowanie 8 rdzeni procesora.
- **[bc250-40cu-unlock (duggasco)](https://github.com/duggasco/bc250-40cu-unlock)** — odblokowanie 40 jednostek obliczeniowych.
- **[bc250_memcfg (fanoush)](https://github.com/fanoush/bc250_memcfg)** — konfiguracja pamięci.
- **[bc250 (akandr)](https://github.com/akandr/bc250)** — przewodnik po uruchomieniu płyty: wnioskowanie z Ollamą i Vulkanem, generowanie obrazów.
- **[bc250-rocm (akandr)](https://github.com/akandr/bc250-rocm)** — ROCm/HIP na gfx1013, zmierzone względem Vulkana.

## Chłodzenie i obudowy do druku 3D (darmowe pliki STL)

- **[Console Style Case (Arthrimus)](https://www.thingiverse.com/thing:7172528)** — obudowa + zasilacz, tunel na 120 mm.
- **[ASRock BC-250 Shell Case (onemorecap)](https://www.printables.com/model/1228207-asrock-amd-bc-250-shell-case)** — zatrzaskowa skorupa.
- **[Yet Another BC-250 Fan Shroud (ViRazY)](https://www.printables.com/model/1339540-yet-another-bc-250-fan-shroud)** — 140 + 120 mm.
- **[Case ATX PSU & Fan Duct (ZMASLO)](https://www.printables.com/model/1616167-amd-bc-250-case-atx-psu-fan-duct)** — tunel + zasilacz ATX.
- **[ATX PSU case (CatSiewDai)](https://www.thingiverse.com/thing:7269520)** — pełna obudowa.
- **[OC vRAM Fan Kit (marccyberwiz)](https://www.thingiverse.com/thing:7271946)** — wentylator dedykowany pamięci VRAM.
- **[Cooling Solutions — amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs/hardware/cooling/)** · **[mothenjoyer69/bc250-documentation](https://github.com/mothenjoyer69/bc250-documentation)** — przewodniki po chłodzeniu.

## Podstawa systemu

- **[Debian](https://www.debian.org/)** — dystrybucja bazowa (wydanie stabilne, 13).
- **[KDE Plasma](https://kde.org/plasma-desktop/)** — środowisko pulpitu.
- **[linux-tkg (Frogging-Family)](https://github.com/Frogging-Family/linux-tkg)** — przepis na budowanie jądra.
- **[Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html)** — otwarte sterowniki graficzne Vulkana.
- **[sterownik amdgpu](https://docs.kernel.org/gpu/amdgpu/)** — sterownik jądra od AMD.

## Dyski i migawki

- **[Btrfs](https://btrfs.readthedocs.io/)** · **[Snapper](http://snapper.io/)** · **[grub-btrfs (Antynea)](https://github.com/Antynea/grub-btrfs)**

## Pulpit, motyw i dostęp zdalny

- **[Kvantum](https://github.com/tsujan/Kvantum)** · **[Conky](https://github.com/brndnmtthws/conky)** · **[x11vnc](https://github.com/LibVNC/x11vnc)**
- **[PipeWire](https://pipewire.org/)** · **[SDDM](https://github.com/sddm/sddm)** · **[Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/)** · **[NetworkManager](https://networkmanager.dev/)**

## Granie i emulacja

- **[Steam](https://store.steampowered.com/)** · **[gamescope](https://github.com/ValveSoftware/gamescope)** · **[gamemode](https://github.com/FeralInteractive/gamemode)** · **[MangoHud](https://github.com/flightlessmango/MangoHud)**
- **[Heroic Games Launcher](https://heroicgameslauncher.com/)** · **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** · **[Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)**
- **[EmuDeck](https://www.emudeck.com/)** · **[ES-DE](https://es-de.org/)** · **[RetroArch](https://www.retroarch.com/)**
- **[Waydroid](https://waydro.id/)** · **[Sober](https://sober.vinegarhq.org/)** · **[OptiScaler](https://github.com/optiscaler/OptiScaler)**

## Lokalna AI

- **[Unsloth](https://unsloth.ai/)** · **[llama.cpp](https://github.com/ggml-org/llama.cpp)** · **[Hugging Face](https://huggingface.co/)**

## Narzędzia i infrastruktura

- **[Calamares](https://calamares.io/)** — instalator.
- **[balenaEtcher](https://etcher.balena.io/)** · **[Ventoy](https://www.ventoy.net/)** — wypalanie obrazów ISO.
- **[reprepro](https://salsa.debian.org/debian/reprepro)** — repozytorium APT.
- **[Flatpak](https://flatpak.org/)** — pakowanie aplikacji.
- **[vkpeak](https://github.com/nihui/vkpeak)** · **[clpeak](https://github.com/krrishnarraj/clpeak)** · **[sysbench](https://github.com/akopytov/sysbench)** — testy wydajności.

## Projekt

- **Kod i dokumentacja** — [github.com/MTSistemi/SkillFishOS](https://github.com/MTSistemi/SkillFishOS)
- **Strona** — [skillfishos.com](https://skillfishos.com)

---

> SkillFishOS nie jest powiązany z AMD. „AMD”, „Ryzen”, „RDNA” i znaki pokrewne należą do Advanced Micro Devices, Inc. Wszystkie inne wymienione znaki towarowe należą do ich właścicieli.
