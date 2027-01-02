---
title: Джерела та посилання
description: Усі джерела, проєкти й засоби, на яких побудовано SkillFishOS.
group: Довідка
order: 6
---

SkillFishOS — це праця з поєднання: він зводить докупи доробок багатьох спільнот і проєктів із відкритим кодом. Ця сторінка збирає джерела, згадані в документації, і проєкти, на яких тримається система.

## Документація щодо заліза BC-250

- **[bc250.info](https://bc250.info)** — вікі спільноти про плату BC-250.
- **[elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)** — докладна технічна документація.

## Проєкти саме під BC-250

- **[cyan-skillfish-governor (Magnap)](https://github.com/Magnap/cyan-skillfish-governor)** — керівник SMU для частот графіки, використовувався до вересня 2026: сьогодні замінений нашим власним `skillfish-vf-governor`.
- **[bc250_smu_oc (bc250-collective)](https://github.com/bc250-collective/bc250_smu_oc)** — розгін і зниження напруги через SMU.
- **[bc250-core-unlock (rw-r-r-0644)](https://github.com/rw-r-r-0644/bc250-core-unlock)** — розблокування 8 ядер процесора.
- **[bc250-40cu-unlock (duggasco)](https://github.com/duggasco/bc250-40cu-unlock)** — розблокування 40 обчислювальних блоків.
- **[bc250_memcfg (fanoush)](https://github.com/fanoush/bc250_memcfg)** — налаштування пам'яті.
- **[bc250 (akandr)](https://github.com/akandr/bc250)** — посібник з налаштування плати: інференс з Ollama та Vulkan, генерація зображень.
- **[bc250-rocm (akandr)](https://github.com/akandr/bc250-rocm)** — ROCm/HIP на gfx1013, у порівнянні з Vulkan.

## Охолодження й корпуси для друку на 3D (безкоштовні STL)

- **[Console Style Case (Arthrimus)](https://www.thingiverse.com/thing:7172528)** — корпус + блок живлення, кожух на 120 мм.
- **[ASRock BC-250 Shell Case (onemorecap)](https://www.printables.com/model/1228207-asrock-amd-bc-250-shell-case)** — оболонка на засувках.
- **[Yet Another BC-250 Fan Shroud (ViRazY)](https://www.printables.com/model/1339540-yet-another-bc-250-fan-shroud)** — 140 + 120 мм.
- **[Case ATX PSU & Fan Duct (ZMASLO)](https://www.printables.com/model/1616167-amd-bc-250-case-atx-psu-fan-duct)** — повітровід + блок живлення ATX.
- **[ATX PSU case (CatSiewDai)](https://www.thingiverse.com/thing:7269520)** — повний корпус.
- **[OC vRAM Fan Kit (marccyberwiz)](https://www.thingiverse.com/thing:7271946)** — вентилятор спеціально для VRAM.
- **[Cooling Solutions — amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs/hardware/cooling/)** · **[mothenjoyer69/bc250-documentation](https://github.com/mothenjoyer69/bc250-documentation)** — посібники з охолодження.

## Основа системи

- **[Debian](https://www.debian.org/)** — базовий дистрибутив (стабільний випуск, 13).
- **[KDE Plasma](https://kde.org/plasma-desktop/)** — середовище стільниці.
- **[linux-tkg (Frogging-Family)](https://github.com/Frogging-Family/linux-tkg)** — рецепт збирання ядра.
- **[Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html)** — відкриті графічні драйвери Vulkan.
- **[драйвер amdgpu](https://docs.kernel.org/gpu/amdgpu/)** — драйвер ядра від AMD.

## Диски та знімки

- **[Btrfs](https://btrfs.readthedocs.io/)** · **[Snapper](http://snapper.io/)** · **[grub-btrfs (Antynea)](https://github.com/Antynea/grub-btrfs)**

## Стільниця, тема й віддалений доступ

- **[Kvantum](https://github.com/tsujan/Kvantum)** · **[Conky](https://github.com/brndnmtthws/conky)** · **[x11vnc](https://github.com/LibVNC/x11vnc)**
- **[PipeWire](https://pipewire.org/)** · **[SDDM](https://github.com/sddm/sddm)** · **[Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/)** · **[NetworkManager](https://networkmanager.dev/)**

## Ігри та емуляція

- **[Steam](https://store.steampowered.com/)** · **[gamescope](https://github.com/ValveSoftware/gamescope)** · **[gamemode](https://github.com/FeralInteractive/gamemode)** · **[MangoHud](https://github.com/flightlessmango/MangoHud)**
- **[Heroic Games Launcher](https://heroicgameslauncher.com/)** · **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** · **[Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)**
- **[EmuDeck](https://www.emudeck.com/)** · **[ES-DE](https://es-de.org/)** · **[RetroArch](https://www.retroarch.com/)**
- **[Waydroid](https://waydro.id/)** · **[Sober](https://sober.vinegarhq.org/)** · **[OptiScaler](https://github.com/optiscaler/OptiScaler)**

## Локальний ШІ

- **[Unsloth](https://unsloth.ai/)** · **[llama.cpp](https://github.com/ggml-org/llama.cpp)** · **[Hugging Face](https://huggingface.co/)**

## Засоби та інфраструктура

- **[Calamares](https://calamares.io/)** — встановлювач.
- **[balenaEtcher](https://etcher.balena.io/)** · **[Ventoy](https://www.ventoy.net/)** — запис образів ISO.
- **[reprepro](https://salsa.debian.org/debian/reprepro)** — репозиторій APT.
- **[Flatpak](https://flatpak.org/)** — пакування програм.
- **[vkpeak](https://github.com/nihui/vkpeak)** · **[clpeak](https://github.com/krrishnarraj/clpeak)** · **[sysbench](https://github.com/akopytov/sysbench)** — тести швидкодії.

## Проєкт

- **Код і документація** — [github.com/MTSistemi/SkillFishOS](https://github.com/MTSistemi/SkillFishOS)
- **Сайт** — [skillfishos.com](https://skillfishos.com)

---

> SkillFishOS не пов'язаний з AMD. «AMD», «Ryzen», «RDNA» та споріднені знаки належать Advanced Micro Devices, Inc. Усі інші згадані торгові марки належать їхнім власникам.
