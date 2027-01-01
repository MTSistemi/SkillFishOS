---
title: Gaming ed emulazione
description: Steam, gamescope, EmuDeck, ES-DE, Heroic, Android e i controller.
group: Uso
order: 1
---

SkillFishOS nasce per giocare. Lo stack di gaming è configurato; al primo avvio una finestra chiede quali programmi vuoi (Steam e Heroic sono già spuntati), e tu aggiungi i **tuoi** giochi e le **tue** ROM.

## La nostra Mesa (driver Vulkan)

Su una BC-250 col kernel di SkillFishOS la nostra build di **Mesa/RADV** è già il driver di tutta la macchina, lanciatori compresi. Apre le code compute che il driver di serie tiene chiuse su questa GPU: misurato **+4% in Cyberpunk 2077**, **+12% con FSR 4 acceso**. La sezione **Giochi** del [Control Center](/docs/control-center) la spegne e la riaccende. Su un kernel diverso quelle code compute piantano la GPU, e lì l'interruttore si rifiuta di partire. I programmi a 32 bit restano sul driver di Debian.

## Steam e Proton

**Steam** (via [Flatpak](https://flatpak.org/)) è integrato con **[gamescope](https://github.com/ValveSoftware/gamescope)** (il micro-compositor di Valve), **[gamemode](https://github.com/FeralInteractive/gamemode)** e **[MangoHud](https://github.com/flightlessmango/MangoHud)**. È disponibile una **sessione console** dedicata (gamescope in stile Big Picture) selezionabile dal login. I giochi Windows girano tramite **Proton**: la sezione Giochi del Control Center elenca le versioni **GE-Proton** del momento, le installa per Steam e Heroic e imposta la predefinita. In alcuni giochi Direct3D 12 le versioni dalla 11-13 alla 11-20 danno disturbi grafici su questa scheda: per la 11-19 e la 11-20 premi **Correggi Direct3D 12** e scegli la copia che finisce in `-SkillFish`.

## Giochi non-Steam: Heroic

**[Heroic Games Launcher](https://heroicgameslauncher.com/)** gestisce i giochi **Epic Games** e **GOG**, e i titoli Windows tramite **GE-Proton**. Con **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** si installano a mano altre versioni di Proton/Wine, oltre a quelle che il Control Center già installa. È possibile aggiungere i giochi Heroic a Steam (con le relative copertine).

## Emulazione: EmuDeck + ES-DE

**[EmuDeck](https://www.emudeck.com/)** installa e configura in pochi clic un set completo di emulatori (Flatpak): **RetroArch, Dolphin, PCSX2, PPSSPP, melonDS, PrimeHack, Ryujinx, ScummVM** e altri. Si avvia dal Control Center → **Emulatori**, da dove si possono installare anche gli emulatori uno per uno. Il frontend è **[ES-DE](https://es-de.org/)** (EmulationStation Desktop Edition).

In SkillFishOS la cartella `~/Emulation` può puntare a un **NAS di rete** (BIOS, ROM e salvataggi condivisi tra più macchine).

> **Attenzione:** ES-DE riscrive il proprio file di impostazioni all'uscita: vanno modificate a programma **chiuso**.
>
> **Attenzione:** Per **Ryujinx** il firmware e le chiavi vanno importati dall'utente: il firmware richiede ogni NCA come directory. **Giochi, ROM, BIOS e chiavi non sono inclusi** nel sistema — è una scelta legale: SkillFishOS offre gli strumenti, i contenuti li metti tu.

## Android e altro

- **[Waydroid](https://waydro.id/)** per le app/giochi Android: non è preinstallato, ma il nostro kernel ha il driver binder di cui ha bisogno;
- **[Sober](https://sober.vinegarhq.org/)** come player per Roblox — non è preinstallato, si prende dal negozio con `flatpak install flathub org.vinegarhq.Sober`. Pesa 18 MB ma si porta dietro 1,1 GB di runtime GNOME: tenerlo fuori dall'immagine è quello che permette alla ISO di restare leggera.

> Nota: l'AI locale e Android non vanno usati insieme ai giochi pesanti, perché condividono la stessa GPU e la stessa memoria.

## Controller

La configurazione consigliata e testata:

- **2× DualShock 4 in Bluetooth** — con giroscopio (utile per il *motion* di giochi come Mario Kart), collegati all'adattatore Realtek integrato;
- **controller via USB** — un cavo **dati** lo fa riconoscere come Xbox 360 (driver `xpad`, XInput), senza giroscopio.

I driver `xpad`, `hid_playstation` e `hid_nintendo` sono inclusi nel kernel. Per ri-accoppiare un DS4: *Share + PS* fino al lampeggio, poi accoppiamento dalla GUI Bluetooth.

## Frame generation

**FreeFG** aggiunge fotogrammi fra quelli che il gioco disegna. Dal Control Center → **Giochi** → **Frame generation**: *Scarica FreeFG*, scegli il gioco, *Installa nel gioco*. L'immagine è più fluida, il gioco non diventa più pronto ai comandi: usalo quando va già a 40 fotogrammi o più.

## Upscaling

La nostra Mesa porta **FSR 4** attraverso **[OptiScaler](https://github.com/optiscaler/OptiScaler)** sul percorso DLSS del gioco: GE-Proton 11 scarica OptiScaler da solo quando trova `PROTON_USE_OPTISCALER=1`, il gioco va messo su DLSS, e la libreria FSR 4 di AMD (`amdxcffx64.dll`, presa dal driver Windows di AMD) va messa accanto al gioco. In alternativa restano l'upscaling di **gamescope** (FSR1/NIS) e XeSS, dove un gioco ce l'ha di suo. Per i titoli *CPU-bound* (es. *Black Myth: Wukong*) abbassare risoluzione o clock GPU non aiuta — vedi [GPU e overclock](/docs/gpu-overclock).

## Fonti

- [Steam](https://store.steampowered.com/) · [gamescope](https://github.com/ValveSoftware/gamescope) · [gamemode](https://github.com/FeralInteractive/gamemode) · [MangoHud](https://github.com/flightlessmango/MangoHud)
- [Heroic](https://heroicgameslauncher.com/) · [ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt) · [Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)
- [EmuDeck](https://www.emudeck.com/) · [ES-DE](https://es-de.org/) · [RetroArch](https://www.retroarch.com/)
- [Waydroid](https://waydro.id/) · [Sober](https://sober.vinegarhq.org/)
