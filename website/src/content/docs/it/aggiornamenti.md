---
title: Aggiornamenti e repository
description: Come SkillFishOS si aggiorna in sicurezza, senza farsi rompere da un aggiornamento.
group: Uso
order: 4
---

SkillFishOS è basato su **Debian 13** (*stable*), con i suoi aggiornamenti di sicurezza e, per la parte grafica e l'audio, i pacchetti più recenti dei *backports*. Le immagini fino alla 26.06.5 erano costruite su Debian sid, il ramo di sviluppo: la pagina **Stato** del Control Center dice su quale base sei e propone il passaggio. Su hardware "esotico" come la BC-250, un aggiornamento sbagliato (di Mesa, del firmware o del kernel) può comunque rompere il sistema. SkillFishOS affronta questo problema con due strumenti.

## 1. Componenti nostri, da un repository dedicato

Le parti più critiche le costruiamo e distribuiamo **noi**, da un **repository APT proprio e firmato**:

- il **[kernel](/docs/kernel)** ottimizzato (immagine + headers);
- il **governor V/F** e gli strumenti di overclock;
- le **app native** [Control Center](/docs/control-center);
- il **tema steampunk** e il **branding**;
- la configurazione di sistema.

Pubblicare un componente da un nostro repo significa poterlo **testare prima** sul ferro reale e aggiornarlo **solo quando porta benefici** — non quando capita a monte.

## 2. Le parti fragili non si muovono da sole

Alcuni pacchetti che vengono da Debian su questo hardware sono delicati. Ognuno è protetto a modo suo:

- **il kernel**: il nostro è bloccato (`apt-mark hold`) e cambia solo quando ne pubblichiamo uno nuovo (vedi [kernel](/docs/kernel));
- **Mesa / driver Vulkan (RADV)**: la nostra sta in una cartella sua, `/opt/skillfish-gfx1013`, quindi un aggiornamento della Mesa di Debian non la sostituisce;
- **KDE Plasma**: un aggiornamento che toglierebbe il desktop viene rifiutato;
- **Discover**: resta fuori (**APT pinning**, priorità -1), perché proponeva proprio quel tipo di aggiornamento. Al suo posto c'è l'Hub.

Tutto il resto continua ad arrivare da Debian come sempre.

## Come si aggiorna

Apri lo **SkillFishOS Hub** e premi **Aggiorna tutto**: pensa a **APT, Flatpak, Snap e firmware** in un posto solo. Da terminale, come su ogni Debian:

```bash
sudo apt update && sudo apt full-upgrade
```

Grazie agli hook di [Snapper](/docs/storage-snapshot), **prima e dopo** ogni aggiornamento viene creato uno snapshot Btrfs. Se qualcosa va storto apri il Control Center → **Snapshot**, scegli quello di prima dell'aggiornamento e premi **Torna a questo**.

> In sintesi: **noi** ti diamo kernel, driver, app e temi provati; **Debian** ti dà il resto del software aggiornato; le parti fragili sono protette una per una; **Btrfs** è la rete di sicurezza.

## Il repository ufficiale

Il repo APT di SkillFishOS è **live**, firmato GPG e ospitato su **GitHub Pages** (suite `aetherium`):

```bash
# 1. importa la chiave di firma
sudo curl -fsSL https://mtsistemi.github.io/SkillFishOS/skillfishos-archive-keyring.gpg \
  -o /usr/share/keyrings/skillfishos-archive-keyring.gpg
# 2. aggiungi il repo
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.gpg] \
https://mtsistemi.github.io/SkillFishOS aetherium main" \
  | sudo tee /etc/apt/sources.list.d/skillfishos.list
# 3. installa/aggiorna il kernel via apt
sudo apt update && sudo apt install skillfishos-kernel
```

Sulle build SkillFishOS più recenti arriva **già configurato**; in ogni caso i comandi qui sopra lo impostano. Il [kernel](/docs/kernel) (immagine da 152 MB) è pubblicato come *release asset* su GitHub: il pacchetto `skillfishos-kernel` (pochi KB) lo scarica e installa automaticamente, così l'aggiornamento passa comunque da `apt`. Il repo è gestito con **[reprepro](https://salsa.debian.org/debian/reprepro)** e il client verifica la firma con il *keyring* dedicato.

## Fonti

- [Debian 13 (trixie)](https://www.debian.org/releases/trixie/)
- [APT pinning — manuale Debian](https://wiki.debian.org/AptConfiguration)
- [reprepro](https://salsa.debian.org/debian/reprepro) — gestione di repository APT
- [Snapper](http://snapper.io/) — snapshot pre/post APT
