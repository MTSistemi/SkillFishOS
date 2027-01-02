---
title: Fontes e referências
description: Todas as fontes, projetos de origem e ferramentas em que o SkillFishOS se apoia.
group: Referência
order: 6
---

O SkillFishOS é um trabalho de integração: reúne o esforço de muitas comunidades e projetos de código aberto. Esta página junta as fontes citadas na documentação e os projetos sobre os quais o sistema se ergue.

## Documentação do hardware BC-250

- **[bc250.info](https://bc250.info)** — wiki da comunidade sobre a placa BC-250.
- **[elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)** — documentação técnica detalhada.

## Projetos específicos da BC-250

- **[cyan-skillfish-governor (Magnap)](https://github.com/Magnap/cyan-skillfish-governor)** — governador SMU para as frequências da GPU, usado até setembro de 2026: hoje substituído pelo nosso `skillfish-vf-governor`.
- **[bc250_smu_oc (bc250-collective)](https://github.com/bc250-collective/bc250_smu_oc)** — overclock e undervolt pela SMU.
- **[bc250-core-unlock (rw-r-r-0644)](https://github.com/rw-r-r-0644/bc250-core-unlock)** — liberação dos 8 núcleos da CPU.
- **[bc250-40cu-unlock (duggasco)](https://github.com/duggasco/bc250-40cu-unlock)** — liberação das 40 unidades de computação.
- **[bc250_memcfg (fanoush)](https://github.com/fanoush/bc250_memcfg)** — configuração da memória.
- **[bc250 (akandr)](https://github.com/akandr/bc250)** — guia de configuração da placa: inferência com Ollama e Vulkan, geração de imagens.
- **[bc250-rocm (akandr)](https://github.com/akandr/bc250-rocm)** — ROCm/HIP no gfx1013, medido em relação ao Vulkan.

## Refrigeração e gabinetes imprimíveis em 3D (STL gratuitos)

- **[Console Style Case (Arthrimus)](https://www.thingiverse.com/thing:7172528)** — gabinete com fonte e capa de 120 mm.
- **[ASRock BC-250 Shell Case (onemorecap)](https://www.printables.com/model/1228207-asrock-amd-bc-250-shell-case)** — casca de encaixe.
- **[Yet Another BC-250 Fan Shroud (ViRazY)](https://www.printables.com/model/1339540-yet-another-bc-250-fan-shroud)** — de 140 e 120 mm.
- **[Case ATX PSU & Fan Duct (ZMASLO)](https://www.printables.com/model/1616167-amd-bc-250-case-atx-psu-fan-duct)** — duto e fonte ATX.
- **[ATX PSU case (CatSiewDai)](https://www.thingiverse.com/thing:7269520)** — gabinete completo.
- **[OC vRAM Fan Kit (marccyberwiz)](https://www.thingiverse.com/thing:7271946)** — ventoinha dedicada à VRAM.
- **[Cooling Solutions — amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs/hardware/cooling/)** · **[mothenjoyer69/bc250-documentation](https://github.com/mothenjoyer69/bc250-documentation)** — guias de refrigeração.

## Base do sistema

- **[Debian](https://www.debian.org/)** — a distribuição base (a versão estável, 13).
- **[KDE Plasma](https://kde.org/plasma-desktop/)** — a área de trabalho.
- **[linux-tkg (Frogging-Family)](https://github.com/Frogging-Family/linux-tkg)** — receita de compilação do kernel.
- **[Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html)** — drivers gráficos Vulkan de código aberto.
- **[driver amdgpu](https://docs.kernel.org/gpu/amdgpu/)** — driver da AMD no kernel.

## Armazenamento e snapshots

- **[Btrfs](https://btrfs.readthedocs.io/)** · **[Snapper](http://snapper.io/)** · **[grub-btrfs (Antynea)](https://github.com/Antynea/grub-btrfs)**

## Área de trabalho, tema e acesso remoto

- **[Kvantum](https://github.com/tsujan/Kvantum)** · **[Conky](https://github.com/brndnmtthws/conky)** · **[x11vnc](https://github.com/LibVNC/x11vnc)**
- **[PipeWire](https://pipewire.org/)** · **[SDDM](https://github.com/sddm/sddm)** · **[Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/)** · **[NetworkManager](https://networkmanager.dev/)**

## Jogos e emulação

- **[Steam](https://store.steampowered.com/)** · **[gamescope](https://github.com/ValveSoftware/gamescope)** · **[gamemode](https://github.com/FeralInteractive/gamemode)** · **[MangoHud](https://github.com/flightlessmango/MangoHud)**
- **[Heroic Games Launcher](https://heroicgameslauncher.com/)** · **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** · **[Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)**
- **[EmuDeck](https://www.emudeck.com/)** · **[ES-DE](https://es-de.org/)** · **[RetroArch](https://www.retroarch.com/)**
- **[Waydroid](https://waydro.id/)** · **[Sober](https://sober.vinegarhq.org/)** · **[OptiScaler](https://github.com/optiscaler/OptiScaler)**

## IA local

- **[Unsloth](https://unsloth.ai/)** · **[llama.cpp](https://github.com/ggml-org/llama.cpp)** · **[Hugging Face](https://huggingface.co/)**

## Ferramentas e infraestrutura

- **[Calamares](https://calamares.io/)** — instalador.
- **[balenaEtcher](https://etcher.balena.io/)** · **[Ventoy](https://www.ventoy.net/)** — gravação da ISO.
- **[reprepro](https://salsa.debian.org/debian/reprepro)** — repositório APT.
- **[Flatpak](https://flatpak.org/)** — empacotamento de aplicativos.
- **[vkpeak](https://github.com/nihui/vkpeak)** · **[clpeak](https://github.com/krrishnarraj/clpeak)** · **[sysbench](https://github.com/akopytov/sysbench)** — medições de desempenho.

## O projeto

- **Código e documentação** — [github.com/MTSistemi/SkillFishOS](https://github.com/MTSistemi/SkillFishOS)
- **Site** — [skillfishos.com](https://skillfishos.com)

---

> O SkillFishOS não é ligado à AMD. “AMD”, “Ryzen”, “RDNA” e as marcas relacionadas pertencem à Advanced Micro Devices, Inc. As demais marcas citadas pertencem aos seus respectivos donos.
