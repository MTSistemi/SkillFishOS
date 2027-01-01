---
title: Comandos úteis
description: Uma cola de terminal para diagnosticar e ajustar o SkillFishOS.
group: Referência
order: 4
---

O SkillFishOS foi feito para **não** exigir o terminal: para o uso normal bastam o [Tuner](/pt/docs/control-center) e os aplicativos gráficos. Esta página é para quem quer **mexer** ou diagnosticar. Os comandos com privilégio usam `sudo`.

> Antes de experiências arriscadas, lembre-se da rede de segurança: snapshots Btrfs e `skillfish-rollback` (veja [Armazenamento e snapshots](/pt/docs/storage-snapshot)).

## Sistema e kernel

```bash
uname -r                      # kernel em execução (deve terminar em -skillfishos)
cat /proc/cmdline             # parâmetros de boot em vigor
journalctl -b -p err          # erros do boot atual
sudo skillfish-report         # o que está fora do lugar, e um texto para colar quando você pede ajuda
inxi -Fxxxz                   # resumo completo do hardware (sudo apt install inxi)
```

## GPU, frequências e temperaturas

```bash
# temperatura da GPU pelo sysfs do amdgpu
cat /sys/class/drm/card*/device/hwmon/hwmon*/temp1_input   # °C ×1000
# estado do governador V/F
systemctl status skillfish-vf-governor
cat /etc/skillfish-vf-governor.json                         # curva MHz/mV, teto, limiares
# acompanhamento da GPU em tempo real
nvtop        # ou: radeontop
```

> Na BC-250 o controle da frequência **não** passa pelo sysfs padrão do amdgpu, e sim pelo **governador V/F** (`skillfish-vf-governor`). Mude os valores pelo [Tuner](/pt/docs/control-center), não na mão.

## CPU — overclock e undervolt

```bash
systemctl status bc250-smu-oc.service   # desligado até você clicar em "Salvar no boot" no Tuner; depois ficar "inactive" é normal (é de uma passada só)
cat /etc/bc250-smu-oc.conf              # frequência e tensão salvas (o arquivo aparece com "Salvar no boot")
lscpu | grep MHz                        # frequências atuais dos núcleos
sensors                                 # temperaturas, tensões e ventoinha (driver nct6687, k10temp)
```

## Unidades de computação em tempo real (skillfish-cu)

```bash
skillfish-cu get          # estado em JSON: CU ativas e máscara por linha (SE/SH)
sudo skillfish-cu max     # colocar todas as CU em uso (40)
sudo skillfish-cu stock   # voltar para 24 (mínimo do driver)
sudo skillfish-cu set 0x1f   # máscara WGP para todas as linhas (0x01=8 .. 0x07=24 .. 0x1f=40)
cat /run/skillfish/cu_active # “40/40” (o HUD lê o mesmo)
vulkaninfo | grep -i "deviceName\|driverName"   # a GPU como o Vulkan a vê (RADV)
```

As CU são mais bem manejadas pela **grade** do [Tuner](/pt/docs/control-center) (clique e perfis, com o “Testar CU”): de 8 a 40, e qualquer par pode ser desligado. **Manter na inicialização** conserva a sua escolha depois de reiniciar.

Medições rápidas:

```bash
sudo apt install skillfish-vkpeak clpeak sysbench   # os que faltarem
vkpeak                # desempenho FP32 (GFLOPS)
clpeak                # banda de memória (GB/s)
sysbench cpu run      # carga e medição da CPU
```

## Memória unificada (VRAM e GTT)

```bash
cat /proc/cmdline | tr ' ' '\n' | grep -E 'ttm\.'   # parâmetros de GTT/TTM
glxinfo | grep -i "memory"                                 # memória vista pelo driver (sudo apt install mesa-utils)
skillfish-memcfg get                                       # memória reservada para a GPU (divisão UMA)
sudo skillfish-memcfg set 4096                             # mudar, em MB: 512, 1024, 2048, 4096, 6144, 8192…; a partir do próximo boot
skillfish-memcfg status                                    # se o firmware aceitou o último pedido
free -h                                                     # RAM/GDDR6 compartilhada
```

## Jogos

```bash
flatpak list                         # aplicativos Flatpak (Steam, emuladores do EmuDeck…)
flatpak update                        # atualizar os aplicativos Flatpak
gamescope -- %command%               # (colocar nas opções de inicialização da Steam)
# controles por Bluetooth
bluetoothctl                         # scan on / pair / connect / trust
```

## IA local

```bash
# um único serviço nativo, sem contêineres: o Docker não está instalado
systemctl status skillfish-unsloth   # estado do motor de IA
sudo systemctl start skillfish-unsloth   # iniciar
sudo systemctl stop skillfish-unsloth    # parar e liberar GPU e memória
curl -s localhost:8888/              # a interface do Unsloth Studio (só loopback)
```

## Snapshots e volta atrás (Btrfs)

```bash
sudo snapper list                    # listar snapshots
sudo snapper create -d "antes de X"  # snapshot manual
sudo btrfs subvolume list /          # subvolumes (@, @home, @log, @cache, @games)

# voltar a um snapshot de verdade (vale a partir do próximo boot)
sudo /usr/local/bin/skillfish-rollback --list       # quais snapshots existem
sudo /usr/local/bin/skillfish-rollback 12           # tornar o snapshot 12 o sistema em uso
sudo /usr/local/bin/skillfish-rollback --undo       # mudou de ideia: devolver o anterior
sudo /usr/local/bin/skillfish-rollback --clean      # descartar os sistemas postos de lado por voltas anteriores

# pelo menu do GRUB → “SkillFishOS snapshots” você chega ao mesmo snapshot
# EM SOMENTE LEITURA: serve para olhar e resgatar arquivos; depois rode o comando acima

# o sistema não sobe: a partir de um pendrive live
sudo /usr/local/bin/skillfish-rollback --disks                    # os sistemas instalados que ele encontra
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # os snapshots deles
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # repor o snapshot 12
```

## Atualizações e repositório

```bash
sudo apt update && sudo apt full-upgrade   # atualizar o sistema
apt-mark showhold                          # pacotes travados (inclusive o kernel)
sudo apt install skillfishos-kernel        # instalar ou atualizar o kernel pelo repositório
apt policy <pacote>                         # de qual repositório e versão vem um pacote
```

## Rede e acesso remoto

```bash
nmcli device status                  # estado das interfaces de rede
ip a                                 # endereços IP
systemctl status skillfish-dashboard # Remote Manager: https://<ip>:8443 (também a área de trabalho remota)
hostname -I                          # IP para digitar no navegador
```

## Vídeo (HPD do DisplayPort)

```bash
systemctl status skillfish-dp-hotswap   # serviço que contorna o HPD defeituoso
xrandr                                   # saídas e resoluções (sessão X11)
```

## Fontes

- [Wiki do Btrfs](https://btrfs.readthedocs.io/) · [Snapper](http://snapper.io/)
- [Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html) · [vulkaninfo](https://github.com/KhronosGroup/Vulkan-Tools)
- [Arch Wiki](https://wiki.archlinux.org/) — referência para muitos comandos do Linux
