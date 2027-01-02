---
title: Источники и ссылки
description: Все источники, вышестоящие проекты и инструменты, на которых построен SkillFishOS.
group: Справочник
order: 6
---

SkillFishOS — работа по сведению воедино: он собирает труд многих сообществ и проектов с открытым исходным кодом. На этой странице собраны источники, на которые ссылается документация, и проекты, на которых держится система.

## Документация по железу BC-250

- **[bc250.info](https://bc250.info)** — вики сообщества по плате BC-250.
- **[elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)** — подробная техническая документация.

## Проекты, посвящённые BC-250

- **[cyan-skillfish-governor (Magnap)](https://github.com/Magnap/cyan-skillfish-governor)** — регулятор SMU для частот видеоядра, использовался до сентября 2026: сегодня заменён нашим собственным `skillfish-vf-governor`.
- **[bc250_smu_oc (bc250-collective)](https://github.com/bc250-collective/bc250_smu_oc)** — разгон и снижение напряжения через SMU.
- **[bc250-core-unlock (rw-r-r-0644)](https://github.com/rw-r-r-0644/bc250-core-unlock)** — разблокировка 8 ядер процессора.
- **[bc250-40cu-unlock (duggasco)](https://github.com/duggasco/bc250-40cu-unlock)** — разблокировка 40 вычислительных блоков.
- **[bc250_memcfg (fanoush)](https://github.com/fanoush/bc250_memcfg)** — настройка памяти.
- **[bc250 (akandr)](https://github.com/akandr/bc250)** — руководство по настройке платы: вывод с Ollama и Vulkan, генерация изображений.
- **[bc250-rocm (akandr)](https://github.com/akandr/bc250-rocm)** — ROCm/HIP на gfx1013, в сравнении с Vulkan.

## Охлаждение и корпуса для печати на 3D-принтере (бесплатные STL)

- **[Console Style Case (Arthrimus)](https://www.thingiverse.com/thing:7172528)** — корпус с блоком питания и кожухом на 120 мм.
- **[ASRock BC-250 Shell Case (onemorecap)](https://www.printables.com/model/1228207-asrock-amd-bc-250-shell-case)** — защёлкивающийся кожух.
- **[Yet Another BC-250 Fan Shroud (ViRazY)](https://www.printables.com/model/1339540-yet-another-bc-250-fan-shroud)** — на 140 и 120 мм.
- **[Case ATX PSU & Fan Duct (ZMASLO)](https://www.printables.com/model/1616167-amd-bc-250-case-atx-psu-fan-duct)** — воздуховод и блок питания ATX.
- **[ATX PSU case (CatSiewDai)](https://www.thingiverse.com/thing:7269520)** — полный корпус.
- **[OC vRAM Fan Kit (marccyberwiz)](https://www.thingiverse.com/thing:7271946)** — отдельный вентилятор для видеопамяти.
- **[Cooling Solutions — amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs/hardware/cooling/)** · **[mothenjoyer69/bc250-documentation](https://github.com/mothenjoyer69/bc250-documentation)** — руководства по охлаждению.

## Основа системы

- **[Debian](https://www.debian.org/)** — базовый дистрибутив (стабильный выпуск, 13).
- **[KDE Plasma](https://kde.org/plasma-desktop/)** — рабочая среда.
- **[linux-tkg (Frogging-Family)](https://github.com/Frogging-Family/linux-tkg)** — рецепт сборки ядра.
- **[Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html)** — открытые графические драйверы Vulkan.
- **[драйвер amdgpu](https://docs.kernel.org/gpu/amdgpu/)** — драйвер AMD в ядре.

## Хранилище и снимки

- **[Btrfs](https://btrfs.readthedocs.io/)** · **[Snapper](http://snapper.io/)** · **[grub-btrfs (Antynea)](https://github.com/Antynea/grub-btrfs)**

## Рабочий стол, оформление и удалённый доступ

- **[Kvantum](https://github.com/tsujan/Kvantum)** · **[Conky](https://github.com/brndnmtthws/conky)** · **[x11vnc](https://github.com/LibVNC/x11vnc)**
- **[PipeWire](https://pipewire.org/)** · **[SDDM](https://github.com/sddm/sddm)** · **[Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/)** · **[NetworkManager](https://networkmanager.dev/)**

## Игры и эмуляция

- **[Steam](https://store.steampowered.com/)** · **[gamescope](https://github.com/ValveSoftware/gamescope)** · **[gamemode](https://github.com/FeralInteractive/gamemode)** · **[MangoHud](https://github.com/flightlessmango/MangoHud)**
- **[Heroic Games Launcher](https://heroicgameslauncher.com/)** · **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** · **[Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)**
- **[EmuDeck](https://www.emudeck.com/)** · **[ES-DE](https://es-de.org/)** · **[RetroArch](https://www.retroarch.com/)**
- **[Waydroid](https://waydro.id/)** · **[Sober](https://sober.vinegarhq.org/)** · **[OptiScaler](https://github.com/optiscaler/OptiScaler)**

## Локальный ИИ

- **[Unsloth](https://unsloth.ai/)** · **[llama.cpp](https://github.com/ggml-org/llama.cpp)** · **[Hugging Face](https://huggingface.co/)**

## Инструменты и обвязка

- **[Calamares](https://calamares.io/)** — установщик.
- **[balenaEtcher](https://etcher.balena.io/)** · **[Ventoy](https://www.ventoy.net/)** — запись образов.
- **[reprepro](https://salsa.debian.org/debian/reprepro)** — репозиторий APT.
- **[Flatpak](https://flatpak.org/)** — упаковка приложений.
- **[vkpeak](https://github.com/nihui/vkpeak)** · **[clpeak](https://github.com/krrishnarraj/clpeak)** · **[sysbench](https://github.com/akopytov/sysbench)** — измерения.

## Проект

- **Код и документация** — [github.com/MTSistemi/SkillFishOS](https://github.com/MTSistemi/SkillFishOS)
- **Сайт** — [skillfishos.com](https://skillfishos.com)

---

> SkillFishOS не связан с AMD. «AMD», «Ryzen», «RDNA» и связанные с ними товарные знаки принадлежат Advanced Micro Devices, Inc. Все прочие упомянутые знаки принадлежат их владельцам.
