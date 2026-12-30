---
title: Risoluzione problemi
description: I problemi più comuni della BC-250 e come SkillFishOS li affronta.
group: Riferimenti
order: 1
---

Molti "problemi" della BC-250 sono in realtà difetti hardware noti che SkillFishOS aggira automaticamente. Ecco i più comuni.

## Lo schermo resta nero / il monitor non viene rilevato

L'**HPD (Hot-Plug Detect) del DisplayPort è guasto**: la scheda non rileva quando colleghi un monitor. SkillFishOS lo gestisce con il demone `skillfish-dp-hotswap`, che sorveglia il monitor e riaccende l'uscita quando torna.

Cosa controllare:

- usa un **monitor DisplayPort** o un adattatore **passivo** DP→HDMI;
- evita gli adattatori **attivi** DP→HDMI: oltre ai problemi di rilevamento, **rompono l'audio** (vedi sotto);
- se il monitor è cambiato, attendi qualche secondo: il rilevamento è automatico ma non istantaneo.

## La scheda non si risveglia dopo lo standby

La **sospensione è rotta** a livello hardware. SkillFishOS la disabilita completamente proprio per questo (vedi [Desktop](/docs/desktop)). Se la scheda risulta "morta" dopo essere stata inattiva e si era modificata la gestione energetica, l'unica via è il **reset fisico**. Non riabilitare gli stati di sospensione.

## Non c'è audio dal monitor/TV

L'audio del DisplayPort funziona, ma:

- gli **adattatori attivi DP→HDMI** rompono l'audio: usa adattatori passivi, un monitor DP nativo, un **DAC USB** o l'audio **Bluetooth**;
- lo stack audio è **PipeWire**: il sink predefinito si imposta dalle impostazioni audio di KDE.

## I controller non funzionano

- I **DualShock 4** vanno in **Bluetooth** (con giroscopio). Per accoppiarli: tieni *Share + PS* finché lampeggiano, poi accoppia dalla GUI Bluetooth.
- Un controller **via USB** va collegato con un cavo **dati** (non solo di ricarica): viene riconosciuto come Xbox 360.
- I controller clone potrebbero non condividere bene l'adattatore Bluetooth con i DS4: in quel caso usali **via USB**.

## La GPU sembra lenta / temperature alte

- Verifica con il [Tuner](/docs/control-center) che **Governor** sia acceso (su un'installazione nuova è spento) e che siano attive le **40 CU**.
- Ricorda che il raffreddamento è marginale: il governor abbassa la frequenza della GPU da 88 °C. Per benchmark validi, lascia raffreddare la scheda tra una prova e l'altra (vedi [GPU](/docs/gpu-overclock)).
- Per i giochi **CPU-bound** abbassare la risoluzione non aumenta gli FPS.

## La scheda si è bloccata (freeze)

La BC-250 può andare in **hard freeze** (blocco totale), spesso legato a un **undervolt troppo spinto**: l'instabilità colpisce soprattutto negli stati a **basso carico**, quindi a volte il blocco arriva persino da fermi. SkillFishOS lo affronta in più modi:

- **Watchdog hardware** — il timer **SP5100 TCO** del chipset è attivo (`RuntimeWatchdogSec=2min`): se il sistema si pianta del tutto, la scheda si **riavvia da sola** entro due minuti, senza staccare la corrente.
- **Battito del disco** — `skillfish-heartbeat.service` scrive sul disco ogni dieci secondi: se il disco smette di rispondere mentre il resto sembra ancora vivo, la scheda riparte dopo circa tre minuti.
- **Kernel panic** — `skillfish-panic.service` fa ripartire la scheda dopo un errore del kernel invece di lasciarla lì ferma.
- **Rilevatore di freeze** — al boot, un servizio riconosce se lo spegnimento precedente è stato anomalo (nessun marker di shutdown pulito) e lo **registra** in `/var/log/skillfish-freeze.log`, con una notifica sul desktop. L'informazione compare anche nella pagina **Stato** del [Control Center](/docs/control-center).

Se i freeze si ripetono, **abbassa il tetto della curva** (es. da Performance a Balanced o Cautious) col Tuner: il valore meno spinto è quasi sempre la cura. Ogni curva si applica con **test e rollback automatico** — un blocco a metà prova non lascia la scheda su una curva instabile al riavvio. Se persistono anche con Cautious, sospetta l'**alimentatore**.

## Un aggiornamento ha rotto qualcosa

Ogni operazione sui pacchetti fa uno snapshot prima e uno dopo. Gli snapshot del menu **GRUB → "SkillFishOS snapshots"** partono **in sola lettura**: servono per guardare e recuperare file, non per continuare a lavorare. Per tornare indietro davvero, da un terminale o da una console di testo (Ctrl+Alt+F3):

```
sudo /usr/local/bin/skillfish-rollback --elenco
sudo /usr/local/bin/skillfish-rollback <number>
sudo reboot
```

`<number>` è lo snapshot "pre" subito prima dell'aggiornamento sbagliato; `sudo /usr/local/bin/skillfish-rollback --annulla` annulla il ripristino. La cartella personale non viene toccata. Se il desktop funziona ancora, Control Center → **Snapshot** → **Torna a questo** fa la stessa cosa. Vedi [Storage e snapshot](/docs/storage-snapshot).

Se il sistema non parte proprio, usa una **chiavetta live**: vedi [Riparare un sistema che non parte](/docs/storage-snapshot).

## Un aggiornamento ha tolto il desktop

A settembre 2026 Debian stava ricompilando Qt e KDE, e **Discover** ha proposto un aggiornamento che rimuoveva tutto il desktop KDE. Da allora SkillFishOS lo impedisce, e l'Hub ha preso il posto di Discover. Aggiornate sempre dallo **SkillFishOS Hub**.

Se è successo a voi, lo snapshot di prima di quell'aggiornamento è la strada più pulita (vedi sopra). **Senza snapshot**, da una console di testo (Ctrl+Alt+F3):

```
curl -fsSLo repair.sh https://skillfishos.com/repair.sh
sudo bash repair.sh
```

Lo script trova cosa ha rimosso quell'aggiornamento, mostra cosa farà e chiede prima di cambiare qualcosa. Non rimuove niente e non tocca la cartella personale. Riavviate quando scrive *Done*.

## L'AI non parte o dà output strano

- L'AI gira in Vulkan (non ROCm) e **non va usata insieme ai giochi** (stessa GPU/RAM).
- Se l'output è corrotto, lascia la cache KV a **q8_0**, il valore che usa il nostro motore (la `q4_0` corrompe l'output su RADV). Vedi [AI in locale](/docs/ai-locale).

## Fonti

- [bc250.info](https://bc250.info) · [elektricm.github.io/amd-bc250-docs](https://elektricm.github.io/amd-bc250-docs)
- [Arch Wiki — DualShock 4](https://wiki.archlinux.org/title/Gamepad)
- [PipeWire — troubleshooting](https://docs.pipewire.org/)
