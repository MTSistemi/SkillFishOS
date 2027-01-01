---
title: Storage e snapshot Btrfs
description: "La rete di sicurezza di SkillFishOS: snapshot automatici e rollback dal boot."
group: Sistema
order: 3
---

Una delle idee centrali di SkillFishOS è poter **smanettare senza paura**. Questo è reso possibile dal filesystem **[Btrfs](https://btrfs.readthedocs.io/)** con snapshot automatici: ogni modifica al software installato è fotografata, e se qualcosa si rompe si torna indietro dal Control Center.

## Sottovolumi separati

Il disco ha una sola partizione Btrfs, divisa in sottovolumi distinti:

- **`@`** — il sistema operativo;
- **`@home`** — i dati dell'utente;
- **`@cache`** e **`@log`** — cache e registri, tenuti fuori dagli snapshot così un rollback non si riporta dietro i log di ieri;
- **`@games`** — la libreria dei giochi, che altrimenti renderebbe enorme ogni snapshot;
- **`@swap`** — il file di swap.

Tenerli separati è fondamentale: fare il **rollback del sistema non tocca i file personali**. Si può tornare a un sistema "di ieri" mantenendo documenti, salvataggi e configurazioni di oggi.

## Snapshot automatici con Snapper

SkillFishOS usa **[Snapper](http://snapper.io/)** con una configurazione `root` e degli **hook pre/post su APT**: ogni volta che installi o aggiorni pacchetti, vengono creati automaticamente uno snapshot *prima* e uno *dopo*, e uno in più a ogni accensione. Così, se un aggiornamento causa problemi, lo snapshot "prima" è già lì.

Si gestiscono dalla sezione **Snapshot** del [Control Center](/docs/control-center): l'elenco dice quando è stato fatto ognuno e perché, **Fai uno snapshot adesso** ne aggiunge uno tuo, **Torna a questo** riporta indietro il sistema.

## Quanti se ne tengono

Quelli automatici sono pochi apposta: restano i più recenti, i più vecchi si
cancellano da soli per non riempire il disco. In più c'è il punto
*"SkillFishOS - clean install"*, che non scade mai: la strada per tornare al
sistema com'era appena installato.

La linea temporale oraria è **spenta**. Su una console di casa consuma disco
senza che quegli snapshot li guardi mai nessuno. Gli snapshot che crei **a mano**
non vengono mai cancellati da soli: se l'hai fatto apposta, resta finché non lo
togli tu. Prima di una modifica di cui non sei sicuro, fanne uno.

## Rollback dal menu di avvio

Grazie a **[grub-btrfs](https://github.com/Antynea/grub-btrfs)** gli snapshot
compaiono direttamente nel menu di **GRUB**, sotto la voce *"SkillFishOS
snapshots"*. Riavvii, scegli quello di prima del guaio, e ci sei dentro.

Due cose da sapere prima di contarci:

- **Quello che avvii è in sola lettura.** È un ambiente di soccorso: ci guardi
  dentro, verifichi che lo stato precedente fosse davvero sano, ti porti via i
  file che ti servono. Qualche servizio segnalerà un errore all'avvio, perché non
  riesce a scrivere: è previsto, non è un guasto.
- **Il menu viene rigenerato dopo ogni transazione di `apt`**, così lo snapshot
  fatto *prima* di un aggiornamento è nell'elenco proprio quando serve.

## Rendere permanente il ritorno

La via più semplice è Control Center → **Snapshot** → **Torna a questo**, e poi
riavviare. Da terminale c'è `skillfish-rollback`. Avviare uno snapshot non cambia
niente da solo, e qui `snapper rollback` non serve: cambia il sottovolume
predefinito, mentre la voce di GRUB fissa `subvol=@` e vince lei.

```bash
sudo /usr/local/bin/skillfish-rollback --elenco   # quali snapshot ci sono
sudo /usr/local/bin/skillfish-rollback 12         # lo snapshot 12 diventa il sistema, dal prossimo avvio
```

Sposta da parte il sistema attuale — non lo cancella, diventa
`@-rotto-<data>` — e costruisce un `@` nuovo e scrivibile dallo snapshot scelto,
portandosi dietro tutta la cronologia degli snapshot. Se anche lo stato
precedente non era la risposta, `sudo /usr/local/bin/skillfish-rollback --annulla` rimette
tutto com'era, e `--pulisci` libera lo spazio quando sei sicuro.

Funziona sia dal sistema normale sia da dentro uno snapshot avviato in sola
lettura.

## Riparare un sistema che non parte

Se non partono né il sistema né i suoi snapshot, usa la chiavetta con cui l'hai
installato:

1. avvia la scheda dalla chiavetta, fino al desktop live;
2. apri il Control Center → **Snapshot**: accanto a *Sistema da riparare* scegli il tuo disco;
3. scegli lo snapshot di prima del guaio e premi **Torna a questo**;
4. spegni, togli la chiavetta e accendi la scheda.

Da terminale è lo stesso strumento:

```bash
sudo /usr/local/bin/skillfish-rollback --dischi                    # i sistemi installati che trova
sudo /usr/local/bin/skillfish-rollback --disco /dev/sdX2 --elenco  # i loro snapshot
sudo /usr/local/bin/skillfish-rollback --disco /dev/sdX2 12        # rimette lo snapshot 12
```

> **La cartella personale non viene mai toccata.** `/home` è un sottovolume a
> parte: torna indietro il sistema, i tuoi file restano quelli di adesso. È
> comodo saperlo, ed è bene ricordarlo prima di contare su un ripristino per
> riavere un documento cancellato: quello non torna.

> Questa è la rete di sicurezza che permette anche ai più piccoli di esplorare il
> sistema senza il timore di romperlo in modo irreversibile.

## Perché Btrfs e non Timeshift

SkillFishOS ha scelto **Btrfs + Snapper + grub-btrfs** invece di soluzioni come Timeshift perché:

- l'integrazione con APT è automatica (snapshot a ogni operazione sui pacchetti);
- gli snapshot sono nativi del filesystem (istantanei, *copy-on-write*, poco costosi);
- il ritorno funziona anche se il sistema non si avvia più normalmente: da uno snapshot o dalla chiavetta live.

## Fonti

- [Documentazione Btrfs](https://btrfs.readthedocs.io/)
- [Snapper](http://snapper.io/)
- [grub-btrfs (Antynea)](https://github.com/Antynea/grub-btrfs)
