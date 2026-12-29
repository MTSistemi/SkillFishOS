---
title: Guida rapida
description: I primi 10 minuti con SkillFishOS — dal primo avvio al primo gioco.
group: Introduzione
order: 3
---

Hai installato SkillFishOS (vedi [Installazione](/docs/installazione)) e sei al primo avvio. Questa pagina è una **checklist veloce** per partire subito.

## In una riga

> Accendi → scegli i programmi → accendi il governor della GPU → colleghi un controller → aggiungi i tuoi giochi → giochi. Niente terminale.

## 1. Primo avvio

Al primo boot trovi un desktop **KDE Plasma 6** a tema steampunk, con il nostro kernel, il nostro driver grafico, tutte le 40 Compute Unit e gli snapshot **già attivi**. In alto a destra l'**HUD** mostra in tempo reale CPU, GPU, temperature, RAM, ventola e i dispositivi Bluetooth collegati.

Una finestra chiede **quali programmi vuoi**: Steam, Heroic, un browser e qualche altro. I soliti sono già spuntati: guarda l'elenco e conferma. Si scaricano da internet, quindi prima collegati alla rete (passo qui sotto).

## 2. Connettiti alla rete

L'ethernet è gestita da NetworkManager ed è già pronta. Per il Wi-Fi/Bluetooth usa l'icona di rete nel pannello. La connessione serve per Steam, gli aggiornamenti e l'AI locale.

## 3. Collega un controller

| Controller | Come |
|---|---|
| **DualShock 4** | Bluetooth: tieni premuto **Share + PS** finché lampeggia, poi accoppia dall'icona Bluetooth. Ha il **giroscopio**. |
| **Controller generico** | Via **USB** con un cavo **dati** (non solo di ricarica): viene visto come Xbox 360. |

Dettagli e risoluzione problemi → [Gaming](/docs/gaming) e [Risoluzione problemi](/docs/risoluzione-problemi).

## 4. Aggiungi i tuoi giochi

- **Steam** ed **Epic / GOG** (con [Heroic](/docs/gaming)) sono fra i programmi della finestra del primo avvio. Accedi col tuo account e installa i giochi: i titoli Windows girano con **Proton**.
- **Emulazione** → apri il Control Center → **Emulatori**, avvia **EmuDeck**, scegli gli emulatori, poi gioca dal frontend **ES-DE**. ROM, BIOS e chiavi li aggiungi tu (vedi la nota legale in [Gaming](/docs/gaming)).

## 5. Accendi il governor della GPU

Su un'installazione nuova la GPU gira alla frequenza del driver, che va bene su qualunque scheda ma è più lenta di quello che può fare. Apri il **[Tuner](/docs/control-center)** nel Control Center e accendi **Governor**: usa la nostra curva, con il tetto a 2100 MHz. Se il tuo raffreddamento è modesto scegli un preset più basso:

**Cautious → Balanced → Performance**

Quando cambi la curva, il Tuner la **prova sulla tua BC-250** per 25 secondi e **torna indietro da solo** se la scheda non la regge (vedi [GPU e overclock](/docs/gpu-overclock)). Nella stessa pagina, **Core** → **Sblocca gli 8 core** porta la CPU da 6 a 8 core.

## 6. (Opzionale) Accendi l'AI locale

Quando ti serve un assistente AI offline, apri il Control Center → **AI** e premi **Installa**: scarica [Unsloth Studio](/docs/ai-locale). Ricorda: AI e giochi pesanti **non** vanno usati insieme (stessa GPU e memoria). A motore spento la GPU torna tutta al gaming.

## Cose da sapere subito

- **Non riattivare la sospensione**: sulla BC-250 è guasta e la scheda non si risveglia (vedi [Desktop](/docs/desktop)).
- Usa un **monitor DisplayPort** o un adattatore **passivo**; gli adattatori **attivi** DP→HDMI rompono l'audio.
- Hai una **rete di sicurezza**: prima e dopo ogni aggiornamento viene creato uno snapshot Btrfs; in caso di guai apri il Control Center → **Snapshot** e premi **Torna a questo** (vedi [Storage e snapshot](/docs/storage-snapshot)).

## E adesso?

- Vuoi capire **cosa** stai usando? → [Hardware BC-250](/docs/hardware-bc250)
- Vuoi i **numeri** reali di prestazioni? → [Prestazioni e benchmark](/docs/prestazioni)
- Hai una **domanda** veloce? → [FAQ](/docs/faq)
- Un **termine** non chiaro? → [Glossario](/docs/glossario)
