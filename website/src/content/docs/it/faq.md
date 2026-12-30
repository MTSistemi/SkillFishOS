---
title: Domande frequenti (FAQ)
description: Le domande più comuni su SkillFishOS e sulla BC-250, con risposte brevi.
group: Riferimenti
order: 2
---

Risposte rapide alle domande più comuni. Per gli approfondimenti, ogni risposta rimanda alla pagina giusta.

## In generale

**Cos'è SkillFishOS?**
Una distribuzione Linux (Debian + KDE Plasma 6) pensata e ottimizzata per la scheda **AMD BC-250**: gaming, emulazione, AI locale e uso desktop, già configurati. Vedi [Introduzione](/docs/introduzione).

**Su quale hardware gira?**
La scheda a cui è dedicato è la **AMD BC-250** (APU Zen 2 + RDNA 2 "gfx1013", 16 GB GDDR6), ed è lì che dà il meglio: 40 Compute Unit, governor V/F, otto core con un clic. Esiste però anche l'edizione **Generic x86-64**, che gira su qualsiasi PC o macchina virtuale — con un kernel normale e senza le parti che riguardano solo quella scheda, che spariscono da sole invece di dare errore. Vedi [Hardware BC-250](/docs/hardware-bc250).

**Quanto costa? È open source?**
È **gratuito**. Integra software open source di tante comunità; il codice del progetto è su [GitHub](https://github.com/MTSistemi/SkillFishOS). Vedi [Fonti](/docs/fonti).

**Include giochi, ROM o BIOS?**
No. SkillFishOS fornisce gli **strumenti** (Steam, EmuDeck, emulatori, frontend); i contenuti li aggiungi tu, legalmente. Vedi [Gaming](/docs/gaming).

## Installazione

**Come si installa?**
Si scrive la ISO su una chiavetta USB e si avvia l'installer grafico **Calamares**. Tutto col mouse. Vedi [Installazione](/docs/installazione).

**Posso provarlo senza installare?**
Sì: la ISO è **live**, puoi esplorare il desktop prima di installare.

**Cancella il mio disco?**
L'installazione automatica ("Cancella disco") sì. Se vuoi conservare dati esistenti, usa il partizionamento manuale. SkillFishOS usa **Btrfs** con sottovolumi separati: `@` per il sistema, `@home` per i tuoi dati, più `@cache`, `@log` e `@games`.

**Serve la connessione a Internet?**
Per installare no; serve poi per Steam, aggiornamenti e AI.

## Prestazioni e overclock

**Perché parte "prudente"?**
Per sicurezza: ogni BC-250 è diversa (*silicon lottery*). Un'installazione nuova parte con la frequenza del driver. Per andare più forte apri il Control Center → **Tuner** e accendi **Governor**: usa la nostra curva con il tetto a 2100 MHz, e ogni curva che cambi viene prima provata sulla tua scheda. Vedi [GPU e overclock](/docs/gpu-overclock).

**L'overclock è pericoloso?**
Il Tuner applica una curva, la **prova** per 25 secondi e torna indietro da solo se la scheda non regge. Mentre lavora, il governor abbassa la frequenza della GPU da 88 °C e non supera 1075 mV. È pensato per essere sicuro, ma nessun overclock è senza rischi.

**Quanti FPS fa nel gioco X?**
Dipende: alcuni giochi sono **CPU-bound** (es. *Black Myth: Wukong*) e non scalano con la GPU. Vedi [Prestazioni e benchmark](/docs/prestazioni).

**Posso usare FSR 4?**
Sì: la nostra Mesa lo porta attraverso OptiScaler sul percorso DLSS del gioco. In alternativa gamescope offre FSR1/NIS. Vedi [Gaming](/docs/gaming).

## Uso quotidiano

**Perché lo schermo a volte resta nero?**
L'**HPD del DisplayPort è guasto** sulla BC-250: SkillFishOS lo aggira con un demone dedicato. Usa un monitor DP o un adattatore **passivo**. Vedi [Risoluzione problemi](/docs/risoluzione-problemi).

**Perché non c'è audio dalla TV?**
Spesso è colpa di un adattatore **attivo** DP→HDMI: usane uno passivo, un monitor DP, un DAC USB o l'audio Bluetooth.

**Posso mettere il PC in standby?**
No. La **sospensione è guasta** a livello hardware e la scheda non si risveglia: SkillFishOS la disabilita di proposito. **Non riattivarla.** Vedi [Desktop](/docs/desktop).

**Posso usarlo da un altro computer?**
Sì, da un browser: accendi il **Remote Manager**, attiva il modulo **Desktop (KVM)** e apri `https://<ip-della-board>:8443`. Vedi [Controllo remoto](/docs/controllo-remoto).

## AI locale

**Che modello AI posso usare?**
Il motore è **Unsloth Studio** su **Vulkan** (non ROCm, non supportato su gfx1013), e i modelli sono GGUF presi da Hugging Face. Misurato sulla scheda: **210,7 tok/s** in generazione contro 41,5 su CPU. Vedi [AI in locale](/docs/ai-locale).

**Posso giocare mentre l'AI è accesa?**
No: AI e giochi pesanti condividono GPU e memoria. Spegni lo stack AI prima di giocare.

## Aggiornamenti

**Come aggiorno il sistema?**
Dallo **SkillFishOS Hub**, con **Aggiorna tutto**, oppure con `sudo apt update && sudo apt full-upgrade`. Prima/dopo ogni aggiornamento parte uno snapshot automatico. Vedi [Aggiornamenti](/docs/aggiornamenti).

**Un aggiornamento ha rotto qualcosa: che faccio?**
Apri il Control Center → **Snapshot**, scegli quello di prima dell'aggiornamento, premi **Torna a questo** e riavvia. Se il desktop non c'è più: `sudo /usr/local/bin/skillfish-rollback --elenco`, poi `sudo /usr/local/bin/skillfish-rollback <numero>`. Vedi [Storage e snapshot](/docs/storage-snapshot).

**Il kernel viene aggiornato da Debian?**
No: il kernel di SkillFishOS è **bloccato** (`apt-mark hold`) e aggiornato solo dal nostro repo testato. Vedi [Kernel](/docs/kernel).

## Progetto

**Posso contribuire o segnalare un bug?**
Sì, tramite le **Issue** su [GitHub](https://github.com/MTSistemi/SkillFishOS/issues).

**Dove scarico la ISO?**
Dalla pagina [Download](/download) (ospitata su SourceForge).
