#!/bin/bash
# SkillFishOS first-boot: set up snapper + grub-btrfs on the INSTALLED system.
#
# Calamares installs the root as the btrfs subvolume /@ (+ /@home /@cache /@log)
# but does NOT create a .snapshots subvolume, so snapper has nowhere to store
# snapshots and grub-btrfs lists nothing -> after `apt upgrade` there are no
# restore points in GRUB. This service fixes that once, on the first boot of a
# real install (it is a no-op on the live ISO, whose root is an overlay).
set -uo pipefail
MARK=/var/lib/skillfish/.snapshots-setup-done
mkdir -p /var/lib/skillfish

log(){ echo "[skillfish-firstboot-snapshots] $*"; }

ROOTFS=$(findmnt -no FSTYPE / 2>/dev/null || echo none)
if [ "$ROOTFS" != "btrfs" ]; then
  # live overlay or non-btrfs install: nothing to do
  touch "$MARK"; exit 0
fi

# Il marcatore da solo NON basta come prova che il lavoro sia stato fatto.
# La ISO e' un'istantanea della macchina di build, dove gli snapshot erano gia'
# configurati: il marcatore finiva dentro il squashfs (trovato con data
# 7 giugno su un'installazione dell'11 agosto) e questo servizio veniva saltato
# su OGNI macchina installata. Risultato: /.snapshots restava una cartella
# normale, snapper-boot moriva con ".snapshots is not a btrfs subvolume" e non
# esisteva un solo punto di ripristino - cioe' proprio la rete di sicurezza che
# promettiamo a chi sta su sid.
# Da qui in avanti la verita' e' il filesystem, non il marcatore.
# How many snapshots to keep. Five updates in all, and not out of meanness: on sid
# the updates are large and frequent, and every snapshot holds on to the old blocks.
# With the earlier values (10 numbered + 6 important + 5 hourly + 7 daily) the disk
# filled up quickly.
#   3 ordinary updates    a pre and a post each
#   2 important ones      kernel, systemd, GRUB: marked by skillfish-snapshot-important
#   + point zero          "SkillFishOS - clean install", which never expires
# ⚠️ snapper counts SNAPSHOTS, not pairs. With 3 and 2 there was room for an update
# and a half, and since snapper-boot added one more at every start (see below), three
# starts after an update the way back from it was gone.
# La linea temporale e' spenta: su una console di casa fare uno snapshot ogni
# ora significa solo consumare disco senza che nessuno li guardi mai.
LIMITI="TIMELINE_CREATE=no TIMELINE_CLEANUP=yes NUMBER_CLEANUP=yes
        NUMBER_LIMIT=6 NUMBER_LIMIT_IMPORTANT=4
        EMPTY_PRE_POST_CLEANUP=yes
        TIMELINE_LIMIT_HOURLY=0 TIMELINE_LIMIT_DAILY=0 TIMELINE_LIMIT_WEEKLY=0
        TIMELINE_LIMIT_MONTHLY=0 TIMELINE_LIMIT_YEARLY=0"

# I limiti si riapplicano SEMPRE, anche quando il resto e' gia' a posto: se li
# scrivessimo solo alla prima configurazione, cambiarli in un aggiornamento non
# avrebbe effetto su chi ha gia' installato.
# Si passa dal demone quando c'e', e solo in mancanza si scrive il file a mano.
# Con --no-dbus il file viene scritto bene, ma snapperd, se sta girando, continua
# a usare i valori che ha in memoria: `get-config` racconta i vecchi limiti e
# soprattutto la pulizia automatica continua a lavorare con quelli fino al
# riavvio. Misurato: file NUMBER_LIMIT="3", demone convinto che fosse 10.
applica_limiti() {
  # shellcheck disable=SC2086
  snapper -c root set-config $LIMITI >/dev/null 2>&1 && return 0
  # shellcheck disable=SC2086
  snapper --no-dbus -c root set-config $LIMITI >/dev/null 2>&1 || return 1
  # scritto senza demone: se sta girando, va rimesso in pari
  systemctl try-restart snapperd.service >/dev/null 2>&1 || true
}

# The snapshot at every start took the place of the ones of the updates, and holds
# nothing they do not. Once: whoever turns it back on finds it on.
BOOT_OFF=/var/lib/skillfish/.snapper-boot-off
if [ ! -e "$BOOT_OFF" ] && systemctl disable --now snapper-boot.timer >/dev/null 2>&1; then
  : > "$BOOT_OFF"
fi

# "Start this kernel once" is a note that GRUB tears off as it reads it. On btrfs it
# can from 2.14 on, in a corner of the disk of its own (env_block); on an encrypted
# disk it still cannot, and "once" would mean every time. We got here, so the note has
# been read, unless it was written after this start (this service restarted by hand).
ENV=/boot/grub/grubenv
STARTED=$(awk '/^btime / {print $2}' /proc/stat)
if [ -f "$ENV" ] && [ "$(stat -c %Y "$ENV")" -lt "${STARTED:-0}" ] && command -v grub-editenv >/dev/null 2>&1; then
  NOTE=$(grub-editenv - list 2>/dev/null)
  case "$NOTE" in
    *env_block=*) ;;
    *next_entry=?*) grub-editenv - unset next_entry && log "the kernel to start once has been started" ;;
  esac
fi

if snapper --no-dbus -c root get-config >/dev/null 2>&1; then
  applica_limiti || true
  snapper -c root cleanup number   >/dev/null 2>&1 || true
  snapper -c root cleanup timeline >/dev/null 2>&1 || true
  # The menu of GRUB must not offer the ones just deleted. Later, with the desktop up:
  # it takes ten seconds, and only when something changed.
  systemctl start --no-block skillfish-snapshot-menu.service >/dev/null 2>&1 || true
fi

# grub-btrfsd resta SPENTO, apposta (issue #29).
# Dovrebbe aggiornare da solo le voci di ripristino nel menu di avvio, e non lo
# fa: su una 26.06.3 installata in macchina virtuale scriveva a ogni avvio
#   grub-btrfsd: [!] Error during grub menu creation (grub/ grub-btrfs error)
# e lo snapshot PRE-aggiornamento non compariva nel menu, cioe' mancava proprio
# quando serve. Il menu lo rigeneriamo noi con skillfish-snapshot-menu, chiamato
# dall'hook apt 99-skillfish-snapshots e qui sotto al primo avvio: il generatore
# funziona, il problema era solo chi lo chiamava.
# Lo si maschera invece di limitarsi a disabilitarlo perche' un aggiornamento del
# pacchetto grub-btrfs lo riabiliterebbe, e ci ritroveremmo l'errore a ogni avvio
# senza capire da dove arriva.
systemctl disable --now grub-btrfsd.service >/dev/null 2>&1 || true
systemctl mask grub-btrfsd.service >/dev/null 2>&1 || true
# ⚠️ Sta PRIMA dell'uscita anticipata qui sotto, e non dopo, perche' altrimenti
#    non arriva mai a chi ha gia' fatto il primo avvio - cioe' a ogni 26.06.3
#    installata, cioe' esattamente a chi ha aperto la issue #29. Sono comandi
#    idempotenti: rifarli a ogni avvio non costa niente.
# Anche grub-btrfs.path va spento: sveglia lui il demone, e con il demone
# mascherato l'unico effetto sarebbe cambiare l'errore, non toglierlo.
systemctl disable --now grub-btrfs.path >/dev/null 2>&1 || true
systemctl mask grub-btrfs.path >/dev/null 2>&1 || true

if [ -e "$MARK" ] && btrfs subvolume show /.snapshots >/dev/null 2>&1; then
  exit 0
fi
rm -f "$MARK"

# 1. ensure /.snapshots is a real btrfs subvolume with a valid snapper config
if ! btrfs subvolume show /.snapshots >/dev/null 2>&1; then
  log "creating snapper 'root' config + .snapshots subvolume"
  [ -d /.snapshots ] && rmdir /.snapshots 2>/dev/null || true
  snapper --no-dbus -c root delete-config >/dev/null 2>&1 || true
  if ! snapper --no-dbus -c root create-config / >/dev/null 2>&1; then
    log "create-config failed, creating subvolume manually"
    btrfs subvolume create /.snapshots >/dev/null 2>&1 || true
    chmod 750 /.snapshots 2>/dev/null || true
  fi
fi

# 2. i limiti, sulla configurazione appena creata
# shellcheck disable=SC2086
snapper --no-dbus -c root set-config $LIMITI >/dev/null 2>&1 || true

# 3. enable the snapshot services on the installed system
# Niente snapper-timeline.timer: la linea temporale e' spenta apposta.
systemctl enable --now snapperd.service snapper-cleanup.timer >/dev/null 2>&1 || true
systemctl disable --now snapper-timeline.timer >/dev/null 2>&1 || true

# 4. first restore point + regenerate GRUB so grub-btrfs shows it
snapper --no-dbus -c root create -d "SkillFishOS - clean install" >/dev/null 2>&1 || true
if command -v update-grub >/dev/null 2>&1; then
  update-grub >/dev/null 2>&1 || true
else
  grub-mkconfig -o /boot/grub/grub.cfg >/dev/null 2>&1 || true
fi

# Il marcatore si scrive solo se il lavoro e' RIUSCITO davvero: se lo scrivessimo
# comunque, un errore qui si trasformerebbe in "gia' fatto" per sempre.
if btrfs subvolume show /.snapshots >/dev/null 2>&1; then
  log "done"
  touch "$MARK"
else
  log "WARNING: /.snapshots is not a btrfs subvolume, trying again at the next start"
fi

# Niente `systemctl disable`: il servizio si disabilitava da solo dopo la prima
# riuscita, quindi nell'immagine finiva gia' disabilitato. Adesso resta attivo e
# alla partenza costa una `findmnt` piu' una `btrfs subvolume show`.
exit 0
