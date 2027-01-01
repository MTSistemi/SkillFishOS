---
title: Comandi utili
description: Cheat-sheet dei comandi da terminale per diagnosticare e regolare SkillFishOS.
group: Riferimenti
order: 4
---

SkillFishOS è pensato per **non** richiedere il terminale: il [Tuner](/docs/control-center) e le app grafiche bastano per l'uso normale. Questa pagina è per chi vuole **smanettare** o diagnosticare. Comandi privilegiati = con `sudo`.

> Prima di esperimenti rischiosi, ricorda la rete di sicurezza: snapshot Btrfs e `skillfish-rollback` (vedi [Storage e snapshot](/docs/storage-snapshot)).

## Sistema e kernel

```bash
uname -r                      # versione kernel in uso (deve finire con -skillfishos)
cat /proc/cmdline             # parametri di avvio attivi
journalctl -b -p err          # errori dell'avvio corrente
sudo skillfish-report         # che cosa c'è fuori posto, e un testo da incollare quando chiedi aiuto
inxi -Fxxxz                   # riepilogo hardware completo (sudo apt install inxi)
```

## GPU, frequenze e temperature

```bash
# frequenza/temperatura GPU dal sysfs amdgpu
cat /sys/class/drm/card*/device/hwmon/hwmon*/temp1_input   # °C ×1000
# stato del governor V/F della GPU
systemctl status skillfish-vf-governor
cat /etc/skillfish-vf-governor.json                         # curva MHz/mV, tetto, soglie
# monitoraggio GPU in tempo reale
nvtop        # oppure: radeontop
```

> Sulla BC-250 il controllo frequenze **non** passa dal sysfs amdgpu standard ma dal **governor V/F** (`skillfish-vf-governor`). Modifica i valori dal [Tuner](/docs/control-center), non a mano.

## CPU — overclock/undervolt

```bash
systemctl status bc250-smu-oc.service   # spento finché non premi «Salva al boot» nel Tuner; poi "inactive" è normale (one-shot)
cat /etc/bc250-smu-oc.conf              # clock/tensione salvati (il file compare con «Salva al boot»)
lscpu | grep MHz                        # frequenze correnti dei core
sensors                                 # temperature/tensioni/ventola (driver nct6687, k10temp)
```

## Compute Unit a caldo (skillfish-cu)

```bash
skillfish-cu get          # stato JSON: CU attive + mask per fila (SE/SH)
sudo skillfish-cu max     # instrada tutte le CU (40)
sudo skillfish-cu stock   # torna a 24 (baseline driver)
sudo skillfish-cu set 0x1f   # mask WGP per tutte le file (0x01=8 .. 0x07=24 .. 0x1f=40)
cat /run/skillfish/cu_active # "40/40" (lo legge anche l'HUD)
vulkaninfo | grep -i "deviceName\|driverName"   # GPU vista da Vulkan (RADV)
```

Le CU si gestiscono comodamente dalla **griglia** del [Tuner](/docs/control-center) (clic + preset, con «Test CU»): da 8 a 40, e ogni coppia si può spegnere. **Mantieni all'avvio** conserva la scelta dopo un riavvio.

Benchmark rapidi:

```bash
sudo apt install skillfish-vkpeak clpeak sysbench   # quelli che ti mancano
vkpeak                # throughput FP32 (GFLOPS)
clpeak                # banda memoria (GB/s)
sysbench cpu run      # stress/benchmark CPU
```

## Memoria unificata (VRAM/GTT)

```bash
cat /proc/cmdline | tr ' ' '\n' | grep -E 'ttm\.'   # parametri GTT/TTM
glxinfo | grep -i "memory"                                 # memoria vista dal driver (sudo apt install mesa-utils)
skillfish-memcfg get                                       # memoria riservata alla GPU (divisione UMA)
sudo skillfish-memcfg set 4096                             # la cambia, in MB: 512, 1024, 2048, 4096, 6144, 8192…; dal prossimo avvio
skillfish-memcfg status                                    # se il firmware ha accettato l'ultima richiesta
free -h                                                     # RAM/GDDR6 condivisa
```

## Gaming

```bash
flatpak list                         # app Flatpak (Steam, emulatori EmuDeck…)
flatpak update                        # aggiorna le app Flatpak
gamescope -- %command%               # (da impostare nelle opzioni di avvio di Steam)
# Bluetooth controller
bluetoothctl                         # scan on / pair / connect / trust
```

## AI locale

```bash
# un solo servizio nativo: niente container, Docker non e' installato
systemctl status skillfish-unsloth   # stato del motore AI
sudo systemctl start skillfish-unsloth   # avvialo
sudo systemctl stop skillfish-unsloth    # fermalo e libera GPU/RAM
curl -s localhost:8888/              # l’interfaccia di Unsloth Studio (solo da locale)
```

## Snapshot e rollback (Btrfs)

```bash
sudo snapper list                    # elenco snapshot
sudo snapper create -d "prima di X"  # snapshot manuale
sudo btrfs subvolume list /          # sottovolumi (@, @home, @log, @cache, @games)

# tornare a uno snapshot davvero (ha effetto al riavvio successivo)
sudo /usr/local/bin/skillfish-rollback --elenco     # quali snapshot ci sono
sudo /usr/local/bin/skillfish-rollback 12           # fai diventare lo snapshot 12 il sistema
sudo /usr/local/bin/skillfish-rollback --annulla    # ci hai ripensato: rimetti quello di prima
sudo /usr/local/bin/skillfish-rollback --pulisci    # butta i sistemi messi da parte dai ripristini

# dal menu GRUB → "SkillFishOS snapshots" entri nello stesso snapshot ma in
# SOLA LETTURA: serve a guardare e recuperare file, poi usi il comando qui sopra

# il sistema non parte: da una chiavetta live
sudo /usr/local/bin/skillfish-rollback --dischi                    # i sistemi installati che trova
sudo /usr/local/bin/skillfish-rollback --disco /dev/sdX2 --elenco  # i loro snapshot
sudo /usr/local/bin/skillfish-rollback --disco /dev/sdX2 12        # rimette lo snapshot 12
```

## Aggiornamenti e repository

```bash
sudo apt update && sudo apt full-upgrade   # aggiorna il sistema
apt-mark showhold                          # pacchetti bloccati (incl. il kernel)
sudo apt install skillfishos-kernel        # installa/aggiorna il kernel dal repo
apt policy <pacchetto>                      # da quale repo/versione viene un pacchetto
```

## Rete e accesso remoto

```bash
nmcli device status                  # stato interfacce di rete
ip a                                 # indirizzi IP
systemctl status skillfish-dashboard # Remote Manager: https://<ip>:8443 (anche il desktop remoto)
hostname -I                          # IP da scrivere nel browser
```

## Display (HPD DisplayPort)

```bash
systemctl status skillfish-dp-hotswap   # demone che aggira l'HPD rotto
xrandr                                   # uscite e risoluzioni (sessione X11)
```

## Fonti

- [Wiki Btrfs](https://btrfs.readthedocs.io/) · [Snapper](http://snapper.io/)
- [Mesa / RADV](https://docs.mesa3d.org/drivers/radv.html) · [vulkaninfo](https://github.com/KhronosGroup/Vulkan-Tools)
- [Arch Wiki](https://wiki.archlinux.org/) — riferimento per molti comandi Linux
