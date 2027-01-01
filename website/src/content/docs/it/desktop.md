---
title: Desktop, tema e remoto
description: KDE Plasma 6, il tema steampunk, l'HUD di sistema, l'anti-suspend e l'accesso remoto.
group: Sistema
order: 4
---

SkillFishOS usa **[KDE Plasma 6](https://kde.org/plasma-desktop/)** come ambiente desktop, vestito con un tema steampunk coerente e una serie di accorgimenti specifici per la BC-250.

## Sessioni

La schermata di accesso (**SDDM**) chiede la password, a meno che durante l'installazione tu non abbia scelto l'accesso automatico. Sono disponibili più sessioni:

- **KDE Plasma X11** — *predefinita*;
- **KDE Plasma Wayland** — selezionabile;
- **SkillFishOS Console (Big Picture)** — una sessione [gamescope](https://github.com/ValveSoftware/gamescope) pensata per il divano (vedi [Gaming](/docs/gaming)).

## **Attenzione:** Anti-suspend (critico)

La BC-250 ha la **sospensione ACPI rotta**: se si sospende, **non si risveglia** e serve un reset (vedi [hardware](/docs/hardware-bc250)). Per questo SkillFishOS spegne la sospensione a ogni avvio, solo sulla BC-250:

```bash
systemctl status skillfish-no-sleep.service
```

Plasma così non propone più *Sospendi* e non sospende un desktop fermo. È una misura **obbligatoria**: una macchina sospesa è anche irraggiungibile da remoto. Su un PC normale la sospensione funziona come sempre.

## Tema "SkillFish Steampunk"

Il look è coordinato ottone/rame (accento **`#d8a849`**, superfici scure) e coerente dal **boot al desktop**: tema GRUB, splash Plymouth, greeter SDDM, wallpaper a tema pesce. Il pacchetto del tema comprende:

- **icone** (`SkillFishSteampunk`, con `breeze-dark` come fallback) e **cursori** dedicati;
- stile **Kvantum** per le applicazioni Qt e uno **schema colori** KDE;
- **plasma theme**, tema **Konsole**, pulsanti finestra e un **look-and-feel** globale (`org.skillfish.steampunk`);
- avatar utente a tema e una galleria selezionabile.

> I temi predefiniti **Breeze** restano installati come fallback portante (in particolare forniscono la finestra di logout/spegnimento). Non vanno rimossi.

## Il tema SkillFish Abyss

Dalla 26.12.7 c'è un secondo tema: **SkillFish Abyss**, scuro, con la luce dell'acqua profonda e icone semplici per il sistema e per i nostri programmi. Gli altri programmi tengono la loro icona.

Per usarlo: apri il Control Center, pagina **Stato**, e sotto *Azioni* scegli il **Tema**. Oppure apri **Impostazioni di sistema**, poi **Tema globale**, scegli **SkillFish Abyss** e premi **Applica**. **SkillFish Steampunk** resta il predefinito. Sfondo, schermata di blocco, HUD, i nostri programmi e le pagine del Remote Manager seguono il tema scelto. Da terminale:

```bash
skillfish-theme abyss        # steampunk | abyss | coral | medusa | pearl
```

Con la 26.12.8 ce ne sono altri tre, che si scelgono allo stesso modo:

- **SkillFish Coral**: nero carbone e rosso, con la luce della brace;
- **SkillFish Medusa**: indaco e viola, come una medusa di notte;
- **SkillFish Pearl**: chiaro, bianco e blu oceano.

## HUD di sistema (Conky)

In alto a destra c'è un **HUD** in stile ottone realizzato con **[Conky](https://github.com/brndnmtthws/conky)** che mostra in tempo reale: barre per ogni core CPU con MHz/°C/Watt, frequenza/temperatura/VRAM della GPU, RAM, disco, ventola e i **dispositivi Bluetooth collegati** con la relativa carica (gamepad, audio…). I valori arrivano da helper dedicati che leggono direttamente i sensori hardware.

## Accesso remoto

Il desktop si raggiunge dal browser di un altro computer, attraverso il [Remote Manager](/docs/controllo-remoto): accendilo, attiva il modulo **Desktop (KVM)** e apri `https://<ip-della-board>:8443`. Mostra lo schermo reale, senza installare niente dall'altra parte. Sulla rete non ascolta altro: il server VNC che c'è dietro (**[x11vnc](https://github.com/LibVNC/x11vnc)**) risponde solo alla macchina stessa, con una password.

## Rete, audio e applicazioni

- **Rete**: l'ethernet è gestita da **NetworkManager**, quindi visibile e configurabile dalla GUI di Plasma.
- **Audio**: stack **[PipeWire](https://pipewire.org/)** completo (con supporto Bluetooth). Nota: gli adattatori DP→HDMI *attivi* possono rompere l'audio — vedi [Risoluzione problemi](/docs/risoluzione-problemi).
- **Applicazioni di base**: file manager Dolphin, terminale Konsole, PDF Okular, immagini Gwenview, archivi Ark, screenshot Spectacle. Browser, suite per ufficio e lanciatori si scelgono nella finestra che si apre al primo avvio; tutto il resto arriva dallo **SkillFishOS Hub**.
- **App native SkillFishOS** (raggruppate nel menu **"SkillFishOS"**, installabili/aggiornabili come `.deb` dal repo firmato): il **[Control Center](/docs/control-center)** riunisce in una finestra sola Tuner (overclock/undervolt/ventola/CU della BC-250), Ventola, Monitor (grafici live di temperatura/frequenza/tensione/ventola), Giochi, Profili, Kernel (scegli il kernel di avvio e disinstalla quelli vecchi), Snapshot, AI (LLM locale on-demand sulla GPU integrata), Emulatori, Console (la sessione "Big Picture" stile SteamOS, anche dalla schermata di accesso) e ISO; l'**Hub** resta a parte come centro software in stile Discover (APT + Flatpak + Snap) con pagine app, carosello di screenshot e gestione delle sorgenti; **Base** è il watchdog hardware e il rilevatore di blocchi con notifica, sempre attivo in background.
- **Display**: un demone (`skillfish-dp-hotswap`) gestisce il rilevamento del monitor, necessario perché l'HPD del DisplayPort è guasto.

## Fonti

- [KDE Plasma](https://kde.org/plasma-desktop/) · [Kvantum](https://github.com/tsujan/Kvantum)
- [Conky](https://github.com/brndnmtthws/conky) · [x11vnc](https://github.com/LibVNC/x11vnc)
- [PipeWire](https://pipewire.org/) · [SDDM](https://github.com/sddm/sddm)
- [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) · [NetworkManager](https://networkmanager.dev/)
