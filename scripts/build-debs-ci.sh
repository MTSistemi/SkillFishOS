#!/bin/bash
# Build the SkillFishOS app .debs from the repo sources (CI / clean machine).
# Unlike the on-box builders, every input comes from git — this catches the
# "stale binary packaged into a new version" failure mode before publishing.
set -euo pipefail
cd "$(dirname "$0")/.."
VER="${1:-0.0~ci$(date +%Y%m%d)}"
OUT="${OUT:-/tmp/sfx-debs}"
rm -rf "$OUT"; mkdir -p "$OUT/out"

# Ogni put/opt/putdir annota la SORGENTE in .sources. Serve a generare il
# changelog del pacchetto dai commit che toccano davvero i SUOI file, invece di
# un testo generico uguale per tutti.

note_src() { mkdir -p "$OUT/$1"; echo "$2" >> "$OUT/$1/.sources"; }

put() { # put <pkg> <mode> <src> <dest-rel>
  [ -f "$3" ] || { echo "FATAL: missing source file $3" >&2; exit 1; }
  install -D -m "$2" "$3" "$OUT/$1/$4"
  note_src "$1" "$3"
}
opt() { # like put, but optional
  [ -f "$3" ] && { install -D -m "$2" "$3" "$OUT/$1/$4"; note_src "$1" "$3"; } \
               || echo "  (optional, skipped: $3)"
}
putdir() { # putdir <pkg> <src-dir> <dest-rel-dir>: install a whole tree (0644)
  [ -d "$2" ] || { echo "FATAL: missing source dir $2" >&2; exit 1; }
  local f
  while IFS= read -r f; do
    install -D -m 0644 "$2/$f" "$OUT/$1/$3/$f"
  done < <(cd "$2" && find . -type f ! -name 'icon-theme.cache' -printf '%P\n')
  note_src "$1" "$2"
}
# CHANGELOG E COPYRIGHT, che prima non c'erano affatto.
#
# I nostri .deb non avevano nemmeno la cartella /usr/share/doc/<pkg>/. Per la
# Debian Policy changelog.Debian.gz e copyright sono OBBLIGATORI, non un
# optional: senza, chi installa non ha modo di sapere cosa e' cambiato ne' con
# quale licenza sta usando il software. Su un sistema che si scarica da mezzo
# mondo e' una mancanza seria.
#
# Il changelog NON e' un testo di comodo: si genera dai commit git che toccano
# i file di QUEL pacchetto (l'elenco lo ha accumulato note_src). Se un pacchetto
# non e' cambiato, la sua voce lo dice invece di inventare una riga.
docs() { # docs <pkg>
  local p="$1" d="$OUT/$1/usr/share/doc/$1"
  mkdir -p "$d"

  # --- changelog dai commit veri ---
  local righe=""
  if [ -f "$OUT/$p/.sources" ] && git -C . rev-parse >/dev/null 2>&1; then
    # shellcheck disable=SC2046
    righe=$(git log -n 12 --no-merges --pretty=format:'%s' -- \
              $(sort -u "$OUT/$p/.sources" | tr '\n' ' ') 2>/dev/null \
            | sed 's/[[:space:]]*$//' | awk 'NF' | head -8)
  fi
  [ -n "$righe" ] || righe="Nessuna modifica ai file di questo pacchetto in questa versione."

  {
    printf '%s (%s) unstable; urgency=medium\n\n' "$p" "$VER"
    printf '%s\n' "$righe" | sed 's/^/  * /'
    printf '\n -- SkillFishOS <info@skillfishos.com>  %s\n' "$(date -R)"
  } > "$d/changelog.Debian"
  gzip -9n -f "$d/changelog.Debian"

  # --- copyright ---
  cat > "$d/copyright" <<COPY
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: SkillFishOS
Source: https://github.com/skillfishos/SkillFishOS

Files: *
Copyright: 2026 Mattia Tadini e collaboratori SkillFishOS
License: GPL-3+
 Questo programma e' software libero: puoi ridistribuirlo e/o modificarlo nei
 termini della GNU General Public License come pubblicata dalla Free Software
 Foundation, versione 3 o (a tua scelta) una successiva.
 .
 E' distribuito nella speranza che sia utile, ma SENZA ALCUNA GARANZIA, senza
 nemmeno la garanzia implicita di COMMERCIABILITA' o IDONEITA' PER UNO SCOPO
 PARTICOLARE. Vedi la GNU General Public License per i dettagli.
 .
 Su un sistema Debian il testo completo della GPL versione 3 si trova in
 /usr/share/common-licenses/GPL-3.
COPY
}

ctrl() { # ctrl <pkg> <depends> <desc-first-line> [<corpo>]
  mkdir -p "$OUT/$1/DEBIAN"
  docs "$1"
  # ⚠️ IL CORPO DELLA DESCRIZIONE LO LEGGONO L'HUB E `apt show`.
  # Fino al 22/08 qui c'era una riga sola, «built from git by CI»: chi apriva
  # la scheda di un nostro pacchetto leggeva soltanto che era stato compilato.
  # Nel control ogni riga del corpo va rientrata di uno spazio e le righe
  # vuote diventano un punto: sed fa esattamente quello.
  { printf 'Package: %s\nVersion: %s\nArchitecture: all\nMaintainer: SkillFishOS <info@skillfishos.com>\nDepends: %s\nSection: utils\nPriority: optional\nHomepage: https://skillfishos.com\nDescription: %s\n' \
      "$1" "$VER" "$2" "$3"
    if [ -n "${4:-}" ]; then
      printf '%s\n' "$4" | sed 's/^[[:space:]]*$/./; s/^/ /'
      printf ' .\n Part of SkillFishOS.\n'
    else
      printf ' Part of SkillFishOS.\n'
    fi
  } > "$OUT/$1/DEBIAN/control"
  printf '#!/bin/sh\nset -e\nupdate-desktop-database -q 2>/dev/null || true\ngtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\nexit 0\n' > "$OUT/$1/DEBIAN/postinst"
  chmod 0755 "$OUT/$1/DEBIAN/postinst"
}
shot() { # shot <pkg> <metainfo-path>: install metainfo + its referenced screenshots
  put "$1" 0644 "$2" "usr/share/metainfo/$(basename "$2")"
  for s in $(grep -oE 'screenshots/[A-Za-z0-9._-]+' "$2" | sed 's#screenshots/##' | sort -u); do
    opt "$1" 0644 "screenshots/$s" "usr/share/skillfish/screenshots/$s"
  done
}

# Commands a person types after sudo. Since 1.9.17p2-8 Debian's sudo no longer looks
# in /usr/local/bin, so `sudo skillfish-rollback` answered "command not found".
# A link in /usr/bin gives the name back without touching the policy of sudo.
typed() { # typed <pkg> <command>...
  local p="$1" c; shift
  mkdir -p "$OUT/$p/usr/bin"
  for c in "$@"; do
    [ -x "$OUT/$p/usr/local/bin/$c" ] || { echo "typed: $c is not in $p" >&2; exit 1; }
    ln -sf "../local/bin/$c" "$OUT/$p/usr/bin/$c"
  done
}

P=skillfish-tuner
# ⚠️ ISSUE #98: `systemctl enable` GOES OUTSIDE `if [ -d /run/systemd/system ]`.
# Inside the ISO chroot that directory does not exist, so every enable written
# inside the guard was skipped and the image shipped the unit off. Enabling only
# writes symlinks and works without a running systemd; starting does not, and
# that is the half that stays inside the guard. skillfish-cu.service was not
# enabled anywhere at all: on every machine installed from an ISO the 40 CU were
# never switched on at boot, and "keep at boot" in the Tuner saved a file that
# nothing read. tests/release checks every unit we ship with an [Install].
# The window is a section of the Control Center since 26.09: this is the launcher.
put $P 0755 apps/control-center/lanciatori/skillfish-tuner usr/local/bin/skillfish-tuner
put $P 0755 apps/tuner/skillfish-tuner-helper     usr/local/bin/skillfish-tuner-helper
put $P 0755 system/usr/local/bin/skillfish-cu     usr/local/bin/skillfish-cu
# Configurazione della memoria: nostra, GPL-3.0. Prima il Tuner cercava uno
# strumento di terzi in /opt che non e' ridistribuibile e che su una macchina
# installata da apt non esisteva: la voce della VRAM era li' e non funzionava.
put $P 0755 system/usr/local/bin/skillfish-memcfg usr/local/bin/skillfish-memcfg
typed $P skillfish-cu skillfish-memcfg
# I sensori della scheda madre. Sta nel pacchetto del HUD per lo stesso
# motivo degli helper qui sotto: e' cio' che rende visibili le ventole su un
# PC qualunque, dove i chip Super-I/O sono su bus ISA e nessun driver si
# carica da solo. Prima non era in NESSUN pacchetto - stava solo nel git e
# sulla scheda, copiato a mano - quindi su una macchina installata non
# esisteva, e con lui sparivano contagiri, tensioni e i ripieghi del HUD.
put $P 0755 system/usr/local/bin/skillfish-sensori usr/local/bin/skillfish-sensori
put $P 0644 system/etc/systemd/system/skillfish-sensori.service etc/systemd/system/skillfish-sensori.service
put $P 0755 system/usr/local/bin/skillfish-hud-val usr/local/bin/skillfish-hud-val
put $P 0755 system/usr/local/bin/skillfish-hud-config usr/local/bin/skillfish-hud-config
put $P 0755 system/usr/local/bin/skillfish-hud-bt usr/local/bin/skillfish-hud-bt
# ⚠️ Le barre dei thread NON stanno piu' nella configurazione di conky: le
# stampa questo, a ogni giro, cosi' seguono i core che si accendono e si
# spengono. Se manca dal pacchetto, la configurazione chiama un comando che
# non c'e' e al posto delle barre resta una riga vuota.
put $P 0755 system/usr/local/bin/skillfish-hud-cpubars usr/local/bin/skillfish-hud-cpubars
# Il lanciatore del HUD sta qui e non in un pacchetto suo perche' legge i due
# helper qui sopra: separarli permetterebbe di installarlo senza i sensori che
# gli servono. Deve essere un file eseguibile e non un comando dentro il
# .desktop: KDE converte l'autostart in un servizio systemd e in quel passaggio
# $HOME resta letterale, quindi conky non trovava la configurazione.
put $P 0755 system/usr/local/bin/skillfish-hud     usr/local/bin/skillfish-hud
# Il configuratore del HUD. Sta qui e non in un pacchetto suo perche' senza
# skillfish-hud-config e skillfish-hud-val non avrebbe niente da configurare
# ne' da mostrare in anteprima.
put $P 0755 apps/hud/skillfish-hud-editor usr/local/bin/skillfish-hud-editor
put $P 0644 system/usr/share/applications/os.skillfish.hud.desktop usr/share/applications/os.skillfish.hud.desktop
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-hud.png usr/share/icons/hicolor/48x48/apps/skillfish-hud.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-hud.png usr/share/icons/hicolor/128x128/apps/skillfish-hud.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-hud.png usr/share/icons/hicolor/256x256/apps/skillfish-hud.png
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-hud.svg usr/share/icons/hicolor/scalable/apps/skillfish-hud.svg
put $P 0644 system/usr/share/skillfish/tuner-presets.json usr/share/skillfish/tuner-presets.json
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-tuner.svg usr/share/icons/hicolor/scalable/apps/skillfish-tuner.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-tuner.png usr/share/icons/hicolor/48x48/apps/skillfish-tuner.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-tuner.png usr/share/icons/hicolor/128x128/apps/skillfish-tuner.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-tuner.png usr/share/icons/hicolor/256x256/apps/skillfish-tuner.png
put $P 0644 system/etc/systemd/system/skillfish-cu.service etc/systemd/system/skillfish-cu.service
# umr NON e' nostro: e' di AMD, licenza MIT, e senza di lui skillfish-cu non
# instrada niente. Prima non lo spediva nessun pacchetto e stava nelle immagini
# solo perche' la ISO clona la scheda di sviluppo: chi installava i .deb altrove,
# o costruiva la ISO con live-build, si ritrovava il pannello delle CU che
# falliva senza spiegazione. Ricostruito senza LLVM e senza GUI per non
# dipendere da un soname che in sid cambia ogni pochi mesi.
put $P 0755 vendor/umr/umr     usr/local/bin/umr
put $P 0644 vendor/umr/LICENSE usr/share/doc/skillfish-tuner/umr-LICENSE
# Il programma da solo non legge niente: gli serve il database dei registri.
# ⚠️ Mettemmo nel pacchetto umr e ci fermammo li'. Sulla seconda BC-250,
# installata dalla ISO fatta con live-build, il servizio delle CU falliva e
# «Stato sistema» diceva 0/40: «Cannot open pci.did». Le ISO di eggs non lo
# mostravano perche' clonano /opt della scheda di sviluppo.
# Il percorso non e' una scelta nostra: e' quello cotto dentro al binario dal
# CMake di umr (UMR_DB_DIR, prefisso /usr/local). Se si ricompila umr con un
# prefisso diverso, questo va cambiato di conseguenza.
# Solo il pezzo che serve a questa GPU: intero il database pesa 94 MB.
putdir $P vendor/umr/database usr/local/share/umr/database
# La taratura della curva tensione/frequenza della GPU.
# Il verificatore e' compilato, come umr: vuole gli header OpenCL, che non e'
# detto ci siano dove si costruiscono i pacchetti. Il sorgente sta accanto.
put $P 0755 system/usr/local/bin/skillfish-gpu-calibrate usr/local/bin/skillfish-gpu-calibrate
put $P 0755 vendor/gpu-verify/skillfish-gpu-verify       usr/local/bin/skillfish-gpu-verify
put $P 0644 vendor/gpu-verify/skillfish-gpu-verify.c     usr/share/doc/skillfish-tuner/skillfish-gpu-verify.c
put $P 0644 system/etc/systemd/system/skillfish-gpu-calibrate-recovery.service etc/systemd/system/skillfish-gpu-calibrate-recovery.service
opt $P 0644 system/usr/share/polkit-1/actions/os.skillfish.tuner.policy usr/share/polkit-1/actions/os.skillfish.tuner.policy
# Il HUD viaggia dentro a skillfish-tuner, e la sua scheda pure.
shot $P apps/hud/os.skillfish.hud.metainfo.xml
ctrl $P "python3, python3-pyqt6, polkitd | policykit-1, skillfish-base, libncurses6, libtinfo6, libpciaccess0, zlib1g, skillfish-control-center" "SkillFishOS Tuner - BC-250 hardware control GUI" \
  "Sets the CPU and GPU clocks, the voltage offset, how many compute units are
in use and how much memory the graphics take. Presets from quiet to full, and
a wizard that finds what this chip holds. Also brings the HUD configurator."
# ⚠️ Dopo ctrl, non prima: ctrl() scrive un postinst predefinito e lo
# sovrascriverebbe. Qui si aggiunge l'accensione del servizio dei sensori,
# come si fa gia' per skillfish-unsloth.
printf '#!/bin/sh\nset -e\nupdate-desktop-database -q 2>/dev/null || true\ngtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\nsf_enable skillfish-cu.service skillfish-sensori.service skillfish-gpu-calibrate-recovery.service\nif [ -d /run/systemd/system ]; then\n  systemctl daemon-reload || true\n  sf_start skillfish-sensori.service\nfi\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-control-center
# One window for every tool. The old ones (tuner, fan, monitor, kernel-manager,
# ai-panel, snapshots) keep their daemons and helpers and depend on this.
put $P 0755 apps/control-center/skillfish-control-center usr/local/bin/skillfish-control-center
# ⚠️ ONE privileged helper for the whole window, superset of the old tuner
# helper (same JSON-per-line protocol, so the Remote Manager keeps working).
put $P 0755 apps/control-center/skillfish-cc-helper usr/local/bin/skillfish-cc-helper
put $P 0755 apps/control-center/skillfish-freefg usr/local/bin/skillfish-freefg
put $P 0644 apps/control-center/os.skillfish.control-center.policy usr/share/polkit-1/actions/os.skillfish.control-center.policy
# the program itself: a Python package under /usr/share/skillfish/control-center
while IFS= read -r f; do
  put $P 0644 "apps/control-center/sfcc/$f" "usr/share/skillfish/control-center/sfcc/$f"
done < <(cd apps/control-center/sfcc && find . -name '*.py' -printf '%P\n')
# Our d3d12core.dll for the GE-Proton releases with the missing barrier. Built by
# proton/build-d3d12core.sh, which also names the exact sources (LGPL 2.1).
put $P 0644 apps/control-center/proton-fix/GE-Proton11-19.tar.xz usr/share/skillfish/control-center/proton-fix/GE-Proton11-19.tar.xz
put $P 0644 apps/control-center/proton-fix/GE-Proton11-20.tar.xz usr/share/skillfish/control-center/proton-fix/GE-Proton11-20.tar.xz
put $P 0644 apps/control-center/os.skillfish.control-center.desktop usr/share/applications/os.skillfish.control-center.desktop
# the .sfmon recordings of the Monitor open here now
put $P 0644 system/usr/share/mime/packages/os.skillfish.monitor.xml usr/share/mime/packages/os.skillfish.monitor.xml
put $P 0644 apps/control-center/profili.json usr/share/skillfish/profili.json
# the shipped governor curve, for the «Measured» preset: a copy of the
# governor's conffile as it is packaged
put $P 0644 packages/skillfish-vf-governor/etc/skillfish-vf-governor.json usr/share/skillfish/vf-curva-predefinita.json
for n in skillfish-control-center skillfish-giochi skillfish-profili; do
  put $P 0644 system/usr/share/icons/hicolor/scalable/apps/$n.svg usr/share/icons/hicolor/scalable/apps/$n.svg
  for s in 48 128 256; do
    put $P 0644 system/usr/share/icons/hicolor/${s}x${s}/apps/$n.png usr/share/icons/hicolor/${s}x${s}/apps/$n.png
  done
done
shot $P apps/control-center/os.skillfish.control-center.metainfo.xml
ctrl $P "python3, python3-pyqt6, qt6-image-formats-plugins, polkitd | policykit-1, skillfish-base (>= $VER), skillfish-vf-governor, skillfish-smu-oc, sysbench" "SkillFishOS Control Center - every tool in one window" \
  "Status, Tuner, Fan, Monitor, Games, Profiles, Kernel, Snapshots, AI, Emulators,
Console and ISO in one window. The Tuner is built around the V/F governor
curve, with a trial countdown; Games switches our Mesa and installs GE-Proton."
# the daemons and helpers the sections talk to: recommended, not required, so
# a machine that is not a BC-250 can leave the hardware ones out
#
# skillfish-vaapi-encoder is here for the same reason: it only does anything on
# a BC-250, and on anything else it stays installed and switched off (see its
# systemd environment generator), so recommending it costs a non-BC-250 nothing.
#
# skillfish-gddr6 is in here for that reason and one of its own: it writes a
# payload into the SMU's SRAM, and somebody who would rather not have firmware
# modified on their board should be able to take it off without losing the
# window. ONE Recommends field only - a second one is not a longer list, it is
# an invalid control file, and the evdev sed below only ever touches the first.
sed -i 's/^Depends: .*/&\nRecommends: skillfish-tuner, skillfish-fan, skillfish-monitor, skillfish-kernel-manager, skillfish-snapshots, skillfish-ai-panel, skillfish-emulators, skillfish-console, skillfish-iso-mount, skillfish-scx, skillfish-mesa-gfx1013, skillfish-gddr6, skillfish-vaapi-encoder, skillfish-vkpeak, libarchive-tools/' "$OUT/$P/DEBIAN/control"
# the .sfmon mime type moved here from skillfish-monitor: without this dpkg
# refuses to unpack over the old monitor package ("trying to overwrite")
sed -i 's/^Depends: .*/&\nReplaces: skillfish-monitor (<< 26.09)\nBreaks: skillfish-monitor (<< 26.09)/' "$OUT/$P/DEBIAN/control"
# gamepad navigation: optional, the window works without the module
sed -i 's/^Recommends: .*/&, python3-evdev/' "$OUT/$P/DEBIAN/control"
printf '#!/bin/sh\nset -e\nupdate-desktop-database -q 2>/dev/null || true\ngtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true\nupdate-mime-database /usr/share/mime >/dev/null 2>&1 || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-hub
put $P 0755 apps/hub/skillfish-hub        usr/local/bin/skillfish-hub
put $P 0755 apps/hub/skillfish-hub-helper usr/local/bin/skillfish-hub-helper
# La seconda porta e il motore che condividono. ⚠️ Sono programmi separati
# perche' polkit lega l'autorizzazione al percorso: una regola per quello che
# arriva dai nostri repository, una piu' severa per i file presi da fuori.
put $P 0755 apps/hub/skillfish-hub-local usr/local/bin/skillfish-hub-local
put $P 0644 system/usr/local/lib/skillfish/hub-comune.sh usr/local/lib/skillfish/hub-comune.sh
put $P 0755 system/usr/local/lib/skillfish/hub-run usr/local/lib/skillfish/hub-run
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.hub.policy usr/share/polkit-1/actions/os.skillfish.hub.policy
put $P 0644 system/usr/share/applications/os.skillfish.hub.desktop usr/share/applications/os.skillfish.hub.desktop
# L'icona e' la borsa steampunk del NOSTRO tema — quella che SkillFishSteampunk
# usa per Discover, di cui l'Hub prende il posto nella barra — copiata come
# skillfish-hub invece di puntare al nome "plasmadiscover", che appartiene a
# plasma-discover-common: se togliessimo Discover dalla ISO l'Hub resterebbe con
# un quadrato vuoto.
# Qui vanno solo le copie in HICOLOR, che sono l'icona propria dell'Hub e
# funzionano con qualunque tema. La variante steampunk la spedisce
# skillfish-theme insieme al resto del tema: due pacchetti che scrivono nella
# stessa cartella del tema sarebbero un guaio inutile.
# I PNG servono perche' nel codice l'icona della finestra e' un PERCORSO passato
# a QPixmap, non un nome di tema.
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-hub.svg usr/share/icons/hicolor/scalable/apps/skillfish-hub.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-hub.png   usr/share/icons/hicolor/48x48/apps/skillfish-hub.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-hub.png usr/share/icons/hicolor/128x128/apps/skillfish-hub.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-hub.png usr/share/icons/hicolor/256x256/apps/skillfish-hub.png
# L'AVVISATORE E I DUE TIMER.
# ⚠️ Sono la meta' che mancava per fare a meno di Discover. L'Hub gli
# aggiornamenti li vede benissimo — ma solo quando lo apri, e nessuno apre un
# centro software per sapere se ha qualcosa da fare. Senza l'avviso, togliere
# Discover vorrebbe dire togliere l'unica cosa che avvisa l'utente.
# Sono due timer separati perche' fanno due mestieri diversi: contare vuol dire
# prendere il lock di apt (e si fa da root, una volta al giorno), avvisare vuol
# dire parlare col bus della sessione (e si fa da utente, o la notifica non
# arriva da nessuna parte).
# Il blocco che tiene Discover fuori: sta qui perche' e' l'Hub a prenderne il
# posto, e va tolto insieme all'Hub se un giorno si torna indietro.
put $P 0644 system/etc/apt/preferences.d/skillfish-no-discover.pref etc/apt/preferences.d/skillfish-no-discover.pref
put $P 0755 apps/hub/skillfish-hub-notify usr/local/bin/skillfish-hub-notify
put $P 0644 system/etc/systemd/system/skillfish-hub-refresh.service etc/systemd/system/skillfish-hub-refresh.service
put $P 0644 system/etc/systemd/system/skillfish-hub-refresh.timer   etc/systemd/system/skillfish-hub-refresh.timer
put $P 0644 system/usr/lib/systemd/user/skillfish-hub-notify.service usr/lib/systemd/user/skillfish-hub-notify.service
put $P 0644 system/usr/lib/systemd/user/skillfish-hub-notify.timer   usr/lib/systemd/user/skillfish-hub-notify.timer
shot $P apps/hub/os.skillfish.hub.metainfo.xml
ctrl $P "python3, python3-pyqt6, python3-apt, gir1.2-appstream-1.0, appstream, curl, polkitd | policykit-1, fwupd, libnotify-bin, systemd" "SkillFishOS Hub - software centre for APT, Flatpak, Snap and firmware" \
  "One place for apt, Flatpak, Snap and device firmware: search, categories, app
pages, sources. Updates keep running if the window closes, because the work is
handed to systemd. Opens .deb and .flatpakref files, and tells you when
updates are waiting. It takes the place of Discover, which it removes."
# ⚠️ Dopo ctrl, che scrive un postinst suo e lo sovrascriverebbe.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
update-desktop-database -q 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
# Enabling only writes symlinks, so it works in the ISO chroot as well: outside
# the guard, or an image ships these off (see the note on skillfish-cu, #98).
# --global: the notice is for EVERY user, including the ones created later.
sf_enable skillfish-hub-refresh.timer
sf_enable --user skillfish-hub-notify.timer
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  sf_start skillfish-hub-refresh.timer
  # Il primo conteggio subito e in sottofondo, per non far aspettare fino a
  # domani chi ha appena installato.
  systemctl start --no-block skillfish-hub-refresh.service 2>/dev/null || true
fi
exit 0
POSTINST
chmod 0755 "$OUT/$P/DEBIAN/postinst"
# Conflicts, not only the pin above. The pin keeps Discover from being
# installed, but it does nothing to a machine that already has it, and every
# system installed from a 26.06.x ISO does: those images were cloned from a
# board that had it. That is how issue #87 happened: Discover offered to remove
# the whole desktop during a Qt6/KF6 transition and the user pressed Proceed.
# With the conflict, the Hub's full-upgrade removes plasma-discover and its
# backends (nothing else depends on it) when this package is upgraded.
sed -i 's/^Depends: .*/&\nConflicts: plasma-discover/' "$OUT/$P/DEBIAN/control"

P=skillfish-fan
# SkillFishOS Fan Control. Tre programmi, e non e' una complicazione gratuita:
#   skillfish-fand        gira sempre da root e muove la ventola. Il
#                         raffreddamento non puo' dipendere da una finestra
#                         aperta, ed e' anche l'emergenza termica.
#   skillfish-fan         la finestra, che gira da utente e non muove niente.
#   skillfish-fan-helper  l'unico che scrive, e che non si fida di cio' che
#                         gli arriva: rifa' la configurazione campo per campo.
put $P 0755 apps/control-center/lanciatori/skillfish-fan usr/local/bin/skillfish-fan
put $P 0755 apps/fan/skillfish-fand              usr/local/bin/skillfish-fand
put $P 0755 apps/fan/skillfish-fand-restore      usr/local/bin/skillfish-fand-restore
put $P 0755 apps/fan/skillfish-fan-helper        usr/local/bin/skillfish-fan-helper
put $P 0644 system/etc/systemd/system/skillfish-fand.service etc/systemd/system/skillfish-fand.service
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.fan.policy usr/share/polkit-1/actions/os.skillfish.fan.policy
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-fan.png usr/share/icons/hicolor/48x48/apps/skillfish-fan.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-fan.png usr/share/icons/hicolor/128x128/apps/skillfish-fan.png
put $P 0644 system/usr/share/skillfish/ventola-giochi.json usr/share/skillfish/ventola-giochi.json
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-fan.png usr/share/icons/hicolor/256x256/apps/skillfish-fan.png
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-fan.svg usr/share/icons/hicolor/scalable/apps/skillfish-fan.svg
# ⚠️ La dipendenza da skillfish-base non e' decorativa: li' dentro c'e' hwmon.py,
# senza il quale il demone esce al primo giro. Meglio che lo sappia apt.
# ⚠️ La scheda AppStream: senza, nell'Hub questa applicazione mostra solo la
# riga del control, nessuno screenshot e nessuna novita'.
ctrl $P "python3, python3-pyqt6, skillfish-base (>= $VER), polkitd | policykit-1, skillfish-control-center" "SkillFishOS Fan Control - fan curve with anticipation" \
  "The fan curve, applied every second by a controller that runs with or without
the window. It watches how fast the temperature climbs, and the watts on the
BC-250, to start early. The emergency threshold cannot be switched off."
# ⚠️ Dopo ctrl, che scrive un postinst suo e lo sovrascriverebbe.
# Il servizio si accende all'installazione anche se non e' ancora configurato:
# con `attivo` a falso non tocca la ventola, ma pubblica le letture, e senza di
# lui la finestra si aprirebbe vuota con scritto che non gira niente.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTFAN'
#!/bin/sh
set -e
update-desktop-database -q 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
appstreamcli refresh-cache --force >/dev/null 2>&1 || true
if [ -n "${2:-}" ] && dpkg --compare-versions "$2" lt 26.12.8~; then
  # The prerm of those versions disabled the service at every update too, so
  # finding it disabled says nothing about what the person wants.
  systemctl enable skillfish-fand.service 2>/dev/null || true
fi
sf_enable skillfish-fand.service
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  # try-restart: the old program kept the fan while the new one was unpacked
  systemctl try-restart skillfish-fand.service 2>/dev/null || true
  sf_start skillfish-fand.service
fi
exit 0
POSTFAN
chmod 0755 "$OUT/$P/DEBIAN/postinst"
# ⚠️ prerm: disinstallando, la ventola deve tornare al firmware. Senza questo
# resterebbe inchiodata sull'ultimo valore scritto da noi, su una macchina da
# cui il programma e' appena stato tolto — cioe' senza piu' nessuno che la
# guardi. E' il caso peggiore che ci sia.
# Only when it goes away: an update used to disable it too, and to leave the fan to
# the firmware until the new package was configured. Stopped, not disabled: the
# record of what the person chose must survive a removal, as for any package.
printf '#!/bin/sh\nset -e\nif [ "$1" = remove ] && [ -d /run/systemd/system ]; then\n  systemctl stop skillfish-fand.service 2>/dev/null || true\nfi\nexit 0\n' > "$OUT/$P/DEBIAN/prerm"
printf '#!/bin/sh\nset -e\nif [ "$1" = purge ]; then deb-systemd-helper purge skillfish-fand.service >/dev/null 2>&1 || true; fi\nexit 0\n' > "$OUT/$P/DEBIAN/postrm"
chmod 0755 "$OUT/$P/DEBIAN/postrm"
chmod 0755 "$OUT/$P/DEBIAN/prerm"

P=skillfish-monitor
put $P 0755 apps/control-center/lanciatori/skillfish-monitor usr/local/bin/skillfish-monitor
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-monitor.svg usr/share/icons/hicolor/scalable/apps/skillfish-monitor.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-monitor.png usr/share/icons/hicolor/48x48/apps/skillfish-monitor.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-monitor.png usr/share/icons/hicolor/128x128/apps/skillfish-monitor.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-monitor.png usr/share/icons/hicolor/256x256/apps/skillfish-monitor.png
ctrl $P "python3, python3-pyqt6, skillfish-control-center" "SkillFishOS Monitor - live sensor charts + .sfmon benchmark analyzer" \
  "Live charts of temperatures, clocks, voltage, load and fan speed, and three
separate wattages: the whole board, the CPU and the GPU. Every chart keeps an
honest scale, so a fan that is steady looks steady instead of filling its box
with a thirty-RPM wobble. Press record and the session goes to a .sfmon file you
can reopen and walk through second by second."
# monitor ships a MIME type (.sfmon recordings) → also refresh the shared-mime db
printf '#!/bin/sh\nset -e\nupdate-mime-database /usr/share/mime >/dev/null 2>&1 || true\nupdate-desktop-database -q 2>/dev/null || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

# --------------------------------------------------------------- gddr6 ---
# Le temperature dei chip di memoria. Un pacchetto a parte perche' scrive un
# payload nella SRAM della SMU: chi non lo vuole se lo toglie senza perdere
# altro, e il Control Center lo raccomanda invece di dipenderne.
#
# ⚠️ NON si installa bc250-memory.service, l'unita' sempre accesa di monte: da
# noi la lettura si accende a richiesta, e un file di unita' in una cartella
# dove systemd non guarda serve solo a farla abilitare a qualcuno un giorno.
P=skillfish-gddr6
put $P 0755 system/usr/local/bin/skillfish-gddr6-helper usr/local/bin/skillfish-gddr6-helper
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.gddr6.policy usr/share/polkit-1/actions/os.skillfish.gddr6.policy
for f in collector.py patcher.py unlock.py README.md UPSTREAM.md LICENSE LICENSE.upstream; do
  put $P 0644 system/usr/lib/skillfish/gddr6/$f usr/lib/skillfish/gddr6/$f
done
for f in __init__.py api.py errors.py mailbox.py primitives.py transport.py; do
  put $P 0644 system/usr/lib/skillfish/gddr6/bc250_smu/$f usr/lib/skillfish/gddr6/bc250_smu/$f
done
# Il binario che finisce nella SMU, e il sorgente da cui esce: chi lo riceve
# deve poter ricompilare quello che gli gira nel firmware.
for f in SMUPayload.bin SMUPayload.elf main.c Makefile smu3.ld; do
  put $P 0644 system/usr/lib/skillfish/gddr6/payload/$f usr/lib/skillfish/gddr6/payload/$f
done
ctrl $P "python3, polkitd | policykit-1" "SkillFishOS GDDR6 memory temperature - the eight chips, on demand" \
  "Eight sensors inside the memory chips, one per chip, read through the SMU
after a payload is written into its SRAM. Reading starts when you ask for it,
from the Monitor, the Control Center or a browser, and stops when you say so.

Only on a BC-250 with the stock P3.0 BIOS: the payload is pinned to that
firmware and refuses anything else before touching the hardware.

The collector and the payload are BC250-Telemetry by onlinermm and fansteori,
MIT, adapted from pan-Rijovich/bc250-memory-temperature. Our payload counts the
waits the original left unbounded, which is what kept the SMU alive."

P=skillfish-kernel-manager
put $P 0755 apps/control-center/lanciatori/skillfish-kernel-manager usr/local/bin/skillfish-kernel-manager
put $P 0755 apps/kernel-manager/skillfish-kernel-helper  usr/local/bin/skillfish-kernel-helper
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-kernel.svg usr/share/icons/hicolor/scalable/apps/skillfish-kernel.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-kernel.png usr/share/icons/hicolor/48x48/apps/skillfish-kernel.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-kernel.png usr/share/icons/hicolor/128x128/apps/skillfish-kernel.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-kernel.png usr/share/icons/hicolor/256x256/apps/skillfish-kernel.png
ctrl $P "python3, python3-pyqt6, polkitd | policykit-1, skillfish-control-center" "SkillFishOS Kernel Manager" \
  "Shows the kernels installed, which one is running and which one GRUB will pick
next. Choose the next boot, remove the ones you no longer want."

P=skillfish-ai-panel
put $P 0755 apps/control-center/lanciatori/skillfish-ai-panel usr/local/bin/skillfish-ai-panel
put $P 0755 apps/ai-panel/skillfish-gtt      usr/local/bin/skillfish-gtt
typed $P skillfish-gtt
# the setup wizard shells out to this to install the Unsloth engine
put $P 0755 scripts/install-unsloth.sh       usr/local/share/skillfish/install-unsloth.sh
# ⚠️ Il lanciatore del motore AI e la sua unit NON erano in nessun pacchetto:
#    stavano solo sul disco della scheda. Come per lo sfondo, una correzione non
#    poteva arrivare a chi aveva gia' installato. E il lanciatore aveva dentro
#    /root, che nell'immagine non c'e': il motore non partiva per nessuno.
put $P 0755 system/usr/local/bin/skillfish-unsloth        usr/local/bin/skillfish-unsloth
put $P 0755 system/usr/local/bin/skillfish-unsloth-update usr/local/bin/skillfish-unsloth-update
put $P 0644 system/etc/systemd/system/skillfish-unsloth.service etc/systemd/system/skillfish-unsloth.service
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-ai.svg usr/share/icons/hicolor/scalable/apps/skillfish-ai.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-ai.png usr/share/icons/hicolor/48x48/apps/skillfish-ai.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-ai.png usr/share/icons/hicolor/128x128/apps/skillfish-ai.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-ai.png usr/share/icons/hicolor/256x256/apps/skillfish-ai.png
ctrl $P "python3, python3-pyqt6, polkitd | policykit-1, skillfish-base (>= $VER), skillfish-control-center" "SkillFish AI - on-device LLM control panel" \
  "Downloads a language model and runs it on the integrated GPU, about five times
faster than on the processor. Questions and answers stay on this machine."
# The engine's unit is switched on at the FIRST install only. $2 is the version
# configured before: empty on a first install, set on an upgrade. Up to 26.12.7
# this ran on every upgrade, so whoever had switched Unsloth off in the Control
# Center found it running again after an update.
# Starting it is safe without Unsloth: skillfish-unsloth then exits with 0.
# The enable stays outside the /run/systemd/system test, see #98.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST_AI'
#!/bin/sh
set -e
update-desktop-database -q 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
appstreamcli refresh-cache --force >/dev/null 2>&1 || true
if [ "$1" = configure ] && [ -z "$2" ]; then
  systemctl enable skillfish-unsloth.service 2>/dev/null || true
fi
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  if [ "$1" = configure ] && [ -z "$2" ]; then
    systemctl start skillfish-unsloth.service 2>/dev/null || true
  fi
fi
exit 0
POSTINST_AI
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfishos-archive-keyring
# La scheda AppStream: senza, la descrizione esiste solo in inglese,
# perche' apt la tiene nel control e li' la lingua e' una sola.
shot $P apps/keyring/os.skillfish.archive-keyring.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfishos-archive-keyring.svg usr/share/icons/hicolor/scalable/apps/skillfishos-archive-keyring.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfishos-archive-keyring.png usr/share/icons/hicolor/48x48/apps/skillfishos-archive-keyring.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfishos-archive-keyring.png usr/share/icons/hicolor/128x128/apps/skillfishos-archive-keyring.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfishos-archive-keyring.png usr/share/icons/hicolor/256x256/apps/skillfishos-archive-keyring.png
# La sorgente apt e la chiave di firma erano gli ultimi due file di sistema che
# non appartenevano a nessun pacchetto: scritti a mano sulla scheda, copiati
# nella ISO, e da li' in poi immutabili. Se un giorno la chiave scade o cambia
# indirizzo il repository, oggi non avremmo nessun modo di aggiornarli sulle
# macchine gia' installate — proprio lo strumento che serve per rimediare
# passerebbe da un repository che non si riesce piu' a verificare.
#
# Come per debian-archive-keyring: il pacchetto porta chiave e sorgente, e da
# quel momento si aggiornano da soli con un apt upgrade.
put $P 0644 system/usr/share/keyrings/skillfishos-archive-keyring.gpg usr/share/keyrings/skillfishos-archive-keyring.gpg
put $P 0644 system/etc/apt/sources.list.d/skillfishos.sources          etc/apt/sources.list.d/skillfishos.sources
# L'elenco dei mirror, lo script che lo aggiorna e il timer che lo lancia.
# ⚠️ Senza l'elenco la sorgente qui sopra non punta a NIENTE: mirror+file
# legge quel file, e se manca la macchina resta senza archivio.
put $P 0644 system/etc/apt/mirrors/skillfishos.list                    etc/apt/mirrors/skillfishos.list
put $P 0755 system/usr/local/bin/skillfish-aggiorna-mirror             usr/local/bin/skillfish-aggiorna-mirror
put $P 0644 system/usr/lib/systemd/system/skillfish-aggiorna-mirror.service usr/lib/systemd/system/skillfish-aggiorna-mirror.service
put $P 0644 system/usr/lib/systemd/system/skillfish-aggiorna-mirror.timer   usr/lib/systemd/system/skillfish-aggiorna-mirror.timer
ctrl $P "gnupg | gpgv" "SkillFishOS archive keyring and APT source" \
  "The signing key of our archive and the apt source that uses it. Without it apt
cannot check where a SkillFishOS package came from."
# ⚠️ DOPO ctrl, non prima: la cartella DEBIAN/ la crea ctrl, e scrivendoci
# dentro una riga sopra la costruzione moriva con «No such file or directory».
# Con un heredoc invece che con printf, cosi' non ci sono percentuali da
# contare ne' barre da proteggere.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST_KEYRING'
#!/bin/sh
set -e
# Switches on the timer that keeps the mirror list current, the way debhelper
# does it: enabled on the first install, and after that only if it was enabled,
# so a package never switches back on what an administrator turned off.
# ⚠️ Issue #98: this used `deb-systemd-invoke enable`, and deb-systemd-invoke
# only starts and stops: the timer was never enabled on an installed ISO.
# deb-systemd-helper writes the symlinks without a running systemd, chroot too.
if [ "$1" = configure ]; then
  if deb-systemd-helper --quiet was-enabled skillfish-aggiorna-mirror.timer; then
    deb-systemd-helper enable skillfish-aggiorna-mirror.timer >/dev/null 2>&1 || true
  else
    deb-systemd-helper update-state skillfish-aggiorna-mirror.timer >/dev/null 2>&1 || true
  fi
  if [ -d /run/systemd/system ]; then
    systemctl daemon-reload >/dev/null 2>&1 || true
    deb-systemd-invoke start skillfish-aggiorna-mirror.timer >/dev/null 2>&1 || true
  fi
  # The 26.06 ISOs also carried our archive the live-build way:
  # sources.list.d/aetherium.list, a one-line copy of skillfishos.sources with no
  # Signed-By, and trusted.gpg.d/aetherium.key.binary.asc, which makes apt trust
  # our key for EVERY source. Both are moved away, together, only when the list
  # holds nothing but our own line and skillfishos.sources is there to replace it.
  L=/etc/apt/sources.list.d/aetherium.list
  if [ -f "$L" ] && [ -f /etc/apt/sources.list.d/skillfishos.sources ] \
     && [ "$(grep -vE '^[[:space:]]*(#|$)' "$L")" = "deb https://mtsistemi.github.io/SkillFishOS/ aetherium main" ]; then
    mkdir -p /var/backups/skillfish
    mv "$L" /var/backups/skillfish/aetherium.list
    K=/etc/apt/trusted.gpg.d/aetherium.key.binary.asc
    [ -f "$K" ] && mv "$K" /var/backups/skillfish/aetherium.key.binary.asc
  fi
fi
exit 0
POSTINST_KEYRING
chmod 0755 "$OUT/$P/DEBIAN/postinst"


# ============================================================ skillfish-scx
# Lo schedulatore di CachyOS, compilato da noi perche' in Debian non c'e'.
# Misurato sulla scheda: la media non cambia, i minimi all'1% salgono del 20%
# e quelli allo 0,1% del 49%. Cioe' toglie gli scatti. Vedi vendor/scx/README.md.
P=skillfish-audio-dolby
# Real-time Dolby Digital 5.1 over HDMI/DisplayPort (MastaG/bc250-dual-audio):
# a second sink that encodes AC-3 live for receivers that only take Dolby.
# The ALSA monitor override is rebased on WirePlumber 0.5.21 EXACTLY, hence
# the pinned dependency: it replaces the stock monitors/alsa.lua, so a WirePlumber
# that changes that file needs the override rebased first. Moved from 0.5.17 on
# 2026-10-06, when sid dropped 0.5.17 and the package could no longer be
# installed anywhere it was not already; from 0.5.18 to 0.5.21 on 2026-12-29 for the
# same reason. License asked to the author (issue #1,
# 2026-09-11).
put $P 0644 system/etc/alsa/conf.d/61-bc250-a52.conf                          etc/alsa/conf.d/61-bc250-a52.conf
put $P 0644 system/etc/pipewire/pipewire.conf.d/60-bc250-ac3-output.conf      etc/pipewire/pipewire.conf.d/60-bc250-ac3-output.conf
put $P 0644 system/etc/wireplumber/wireplumber.conf.d/50-bc250-audio.conf     etc/wireplumber/wireplumber.conf.d/50-bc250-audio.conf
put $P 0644 system/usr/local/share/wireplumber/scripts/90-bc250-audio-mode.lua usr/local/share/wireplumber/scripts/90-bc250-audio-mode.lua
put $P 0644 system/usr/local/share/wireplumber/scripts/monitors/alsa.lua      usr/local/share/wireplumber/scripts/monitors/alsa.lua
put $P 0644 system/usr/share/doc/skillfish-audio-dolby/README.upstream.md     usr/share/doc/skillfish-audio-dolby/README.upstream.md
put $P 0644 system/usr/share/doc/skillfish-audio-dolby/UPSTREAM-COMMIT        usr/share/doc/skillfish-audio-dolby/UPSTREAM-COMMIT
put $P 0644 system/usr/share/doc/skillfish-audio-dolby/CHANGES.SkillFishOS   usr/share/doc/skillfish-audio-dolby/CHANGES.SkillFishOS
ctrl $P "wireplumber (>= 0.5.21), wireplumber (<< 0.5.22), pipewire-audio, libasound2-plugins" "SkillFishOS Dolby Digital 5.1 - live AC-3 encoding over HDMI/DisplayPort" \
  "Adds a second audio output, Dolby Digital 5.1 (AC3), that encodes the six
channels live at 640 kbps for AV receivers, soundbars and TVs that do not take
multichannel PCM. The normal HDMI/DisplayPort output stays as it is. Pick the
output in the system settings, it applies to every program. Work of MastaG
(bc250-dual-audio), packaged by SkillFishOS. Log out and in once after
installing."

P=skillfish-scx
put $P 0755 vendor/scx/scx_bpfland                        usr/lib/skillfish-scx/scx_bpfland
put $P 0755 system/usr/bin/skillfish-scx                  usr/bin/skillfish-scx
put $P 0755 system/usr/bin/skillfish-gamemode-inizio      usr/bin/skillfish-gamemode-inizio
put $P 0755 system/usr/bin/skillfish-gamemode-fine        usr/bin/skillfish-gamemode-fine
put $P 0644 system/lib/systemd/system/skillfish-scx.path    lib/systemd/system/skillfish-scx.path
put $P 0644 system/lib/systemd/system/skillfish-scx.service lib/systemd/system/skillfish-scx.service
put $P 0644 system/usr/lib/tmpfiles.d/skillfish-scx.conf    usr/lib/tmpfiles.d/skillfish-scx.conf
ctrl $P "systemd, gamemode" "SkillFishOS scheduler - scx_bpfland while a game runs" \
  "A CPU scheduler loaded into the kernel through sched_ext, the one CachyOS
uses. It runs ONLY while a game runs: GameMode raises a flag when the game
starts, a .path unit starts the scheduler, and the flag going away stops it.
If the kernel ejects it twice the service refuses to start again until the
counter is reset, because a scheduler that keeps being ejected wedges the
desktop every forty seconds. Turn it on from the Control Center or from the
Remote Manager."
# ⚠️ I GANCI DI GAMEMODE STANNO IN /etc/gamemode.ini, che non e' di nessun
# pacchetto: Debian ne spedisce solo l'esempio. Quindi il file lo tocchiamo noi,
# aggiungendo le due righe se non ci sono, e le togliamo quando il pacchetto se
# ne va. Senza quelle due righe il pacchetto e' installato e non si accende mai:
# nessun errore, nessun sintomo, solo niente.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTSCX'
#!/bin/sh
set -e
if [ "$1" = configure ]; then
    INI=/etc/gamemode.ini
    [ -f "$INI" ] || { [ -f /usr/share/gamemode/gamemode.ini ] && cp /usr/share/gamemode/gamemode.ini "$INI"; }
    [ -f "$INI" ] || printf '[custom]\n' > "$INI"
    if ! grep -q 'skillfish-gamemode-inizio' "$INI"; then
        if grep -q '^\[custom\]' "$INI"; then
            sed -i 's|^\[custom\]|[custom]\nstart=/usr/bin/skillfish-gamemode-inizio\nend=/usr/bin/skillfish-gamemode-fine|' "$INI"
        else
            printf '\n[custom]\nstart=/usr/bin/skillfish-gamemode-inizio\nend=/usr/bin/skillfish-gamemode-fine\n' >> "$INI"
        fi
    fi
    mkdir -p /var/lib/skillfish
    [ -f /var/lib/skillfish/scx-espulsioni ] || echo 0 > /var/lib/skillfish/scx-espulsioni
    # the folder of the flag, now and not at the next boot
    if [ -d /run/systemd/system ]; then
        systemd-tmpfiles --create /usr/lib/tmpfiles.d/skillfish-scx.conf 2>/dev/null || true
    fi
    # ⚠️ NON si accende da solo: il .path si abilita dal Control Center. Il
    # servizio comunque non parte se il kernel non ha sched_ext.
    systemctl daemon-reload 2>/dev/null || true
fi
exit 0
POSTSCX
chmod 0755 "$OUT/$P/DEBIAN/postinst"
cat > "$OUT/$P/DEBIAN/prerm" <<'PRESCX'
#!/bin/sh
set -e
if [ "$1" = remove ]; then
    systemctl disable --now skillfish-scx.path 2>/dev/null || true
    systemctl stop skillfish-scx.service 2>/dev/null || true
    sed -i '\|^start=/usr/bin/skillfish-gamemode-inizio$|d; \|^end=/usr/bin/skillfish-gamemode-fine$|d' /etc/gamemode.ini 2>/dev/null || true
fi
exit 0
PRESCX
chmod 0755 "$OUT/$P/DEBIAN/prerm"

P=skillfish-base
# La scheda AppStream: senza, la descrizione esiste solo in inglese,
# perche' apt la tiene nel control e li' la lingua e' una sola.
shot $P apps/base/os.skillfish.base.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-base.svg usr/share/icons/hicolor/scalable/apps/skillfish-base.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-base.png usr/share/icons/hicolor/48x48/apps/skillfish-base.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-base.png usr/share/icons/hicolor/128x128/apps/skillfish-base.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-base.png usr/share/icons/hicolor/256x256/apps/skillfish-base.png
# Script nostri che stavano solo dentro l'immagine e non in un pacchetto: una
# correzione a uno di questi non poteva raggiungere chi ha gia' installato.
put $P 0755 system/usr/local/bin/skillfish-dp-hotswap.sh    usr/local/bin/skillfish-dp-hotswap.sh
# ⚠️ Lo script partiva senza la sua unita', quindi nessun sistema installato
# lo ha mai eseguito: con la TV spenta all'avvio lo schermo non veniva mai
# rilevato e restava senza segnale.
put $P 0644 system/etc/systemd/system/skillfish-dp-hotswap.service etc/systemd/system/skillfish-dp-hotswap.service
put $P 0755 system/usr/local/bin/skillfish-thermal-guard.sh usr/local/bin/skillfish-thermal-guard.sh
# Steam as a flatpak leaves its overlay's Vulkan manifests on the old client's
# folder, and every game dies at its first frame. In skillfish-base and not in
# the Console because it hits desktop Steam just the same.
put $P 0755 system/usr/local/bin/skillfish-steam-overlay-fix usr/local/bin/skillfish-steam-overlay-fix
put $P 0644 system/usr/lib/systemd/user/skillfish-steam-overlay-fix.service usr/lib/systemd/user/skillfish-steam-overlay-fix.service
put $P 0644 system/usr/lib/systemd/user/skillfish-steam-overlay-fix.path usr/lib/systemd/user/skillfish-steam-overlay-fix.path
# ⚠️ Non lo citava NESSUN file del repository: viveva solo sulla scheda,
# chiamato dalla configurazione di MangoHud. Serve perche' su gfx1013 il carico
# GPU di MangoHud e' 655%: l'SMU non espone quella metrica e riporta 0xFFFF.
put $P 0755 system/usr/local/bin/skillfish-hud-gpu usr/local/bin/skillfish-hud-gpu
# La modalita' AI: spegne il desktop per lasciare la memoria al modello.
# ⚠️ Sta in skillfish-base e non nel Control Center perche' lo chiamano in due:
# la finestra per accenderla e il Remote Manager per SPEGNERLA. Il secondo e'
# quello che conta: con il desktop fermo il Control Center non esiste piu'.
put $P 0755 system/usr/local/bin/skillfish-ai-mode usr/local/bin/skillfish-ai-mode
# The AI mode marker is removed at boot: after a reboot it is always stale.
put $P 0644 system/usr/lib/tmpfiles.d/skillfish-ai-mode.conf usr/lib/tmpfiles.d/skillfish-ai-mode.conf
# Lo schermo della modalita' AI: il disegno, lo script e l'unita' che lo
# tiene sulla tty1. ⚠️ L'unita' NON si abilita: parte solo quando
# skillfish-ai-mode la chiama, e ha una ConditionPathExists che la ferma se
# il segno della modalita' non c'e'.
put $P 0755 system/usr/local/bin/skillfish-ai-console usr/local/bin/skillfish-ai-console
# Il motore nudo: llama-server senza Unsloth Studio, per i livelli in cui la
# memoria conta piu' di quello che Studio sa fare in piu'.
put $P 0755 system/usr/local/bin/skillfish-llama usr/local/bin/skillfish-llama
put $P 0644 system/etc/systemd/system/skillfish-llama.service etc/systemd/system/skillfish-llama.service
put $P 0644 system/usr/share/skillfish/ai-mode-art.txt usr/share/skillfish/ai-mode-art.txt
put $P 0644 system/etc/systemd/system/skillfish-ai-console.service etc/systemd/system/skillfish-ai-console.service
# Il cluster AI: elenco delle schede, telemetria via ssh, aggiunta di una
# scheda nuova. ⚠️ Vuole sshpass, e SOLO per il primo collegamento: serve a
# posare la chiave, dopo di che la password non si usa e non si salva.
put $P 0755 system/usr/local/bin/skillfish-cluster usr/local/bin/skillfish-cluster
put $P 0644 system/etc/systemd/system/skillfish-cluster.service etc/systemd/system/skillfish-cluster.service
put $P 0755 system/usr/local/bin/skillfish-gpu-util.sh      usr/local/bin/skillfish-gpu-util.sh
put $P 0755 system/usr/local/bin/skillfish-kde-firstrun.sh  usr/local/bin/skillfish-kde-firstrun.sh
put $P 0755 system/usr/local/bin/skillfish-freeze-check.sh  usr/local/bin/skillfish-freeze-check.sh
put $P 0755 system/usr/local/bin/skillfish-freeze-notify.sh usr/local/bin/skillfish-freeze-notify.sh
put $P 0644 system/etc/systemd/system/skillfish-freeze-check.service etc/systemd/system/skillfish-freeze-check.service
put $P 0644 system/etc/xdg/autostart/skillfish-freeze-notify.desktop  etc/xdg/autostart/skillfish-freeze-notify.desktop

# zram: swap compresso in RAM. Il kernel ce l'ha gia' (CONFIG_ZRAM=m, zstd), qui
# arriva il pezzo che crea davvero il dispositivo all'avvio.
# ⚠️ I due sysctl non sono decorativi: senza page-cluster=0 ogni pagina letta ne
# tira dietro altre sette da decomprimere e buttare via.
put $P 0644 system/etc/systemd/zram-generator.conf    etc/systemd/zram-generator.conf
put $P 0644 system/etc/sysctl.d/99-skillfish-zram.conf etc/sysctl.d/99-skillfish-zram.conf
put $P 0644 system/etc/modules-load.d/skillfish-watchdog.conf         etc/modules-load.d/skillfish-watchdog.conf
put $P 0644 system/etc/systemd/system.conf.d/10-skillfish-watchdog.conf etc/systemd/system.conf.d/10-skillfish-watchdog.conf
# The hardware watchdog above only sees PID 1. In a BC-250 GPU/PCIe hang PID 1
# stays alive and keeps petting it while the disk and the network are gone, so
# the board never reset (08/12/2026). The heartbeat writes to the disk and
# reboots when that write hangs; the panic values make a dead kernel reboot.
# Both are BC-250 only (ConditionFirmware in the units).
put $P 0755 system/usr/local/bin/skillfish-heartbeat                  usr/local/bin/skillfish-heartbeat
put $P 0644 system/etc/systemd/system/skillfish-heartbeat.service    etc/systemd/system/skillfish-heartbeat.service
put $P 0644 system/etc/systemd/system/skillfish-panic.service        etc/systemd/system/skillfish-panic.service
put $P 0644 system/usr/local/lib/skillfish/panic.sysctl               usr/local/lib/skillfish/panic.sysctl
# gpu_recovery=0 turns a GPU hang the driver would clear into a power cycle; a
# third-party compute recipe brought it back on the dev board (08/12/2026).
put $P 0644 system/etc/modprobe.d/zz-skillfish-gpu-recovery.conf     etc/modprobe.d/zz-skillfish-gpu-recovery.conf
put $P 0644 system/etc/modules-load.d/skillfish-nct6686.conf          etc/modules-load.d/skillfish-nct6686.conf
put $P 0644 system/etc/systemd/system/skillfish-wol.service          etc/systemd/system/skillfish-wol.service
put $P 0755 system/usr/local/bin/skillfish-wol-arm                    usr/local/bin/skillfish-wol-arm
# The BC-250 never wakes up from sleep: turn sleep off there (discussion #100).
put $P 0644 system/etc/systemd/system/skillfish-no-sleep.service     etc/systemd/system/skillfish-no-sleep.service
put $P 0755 system/usr/local/bin/skillfish-no-sleep                  usr/local/bin/skillfish-no-sleep
# Snapshot Btrfs del primo avvio. Questi due file non appartenevano a NESSUN
# pacchetto: arrivavano solo dentro la ISO, quindi non potevamo correggerli con
# un aggiornamento. E c'era da correggere: il marcatore
# /var/lib/skillfish/.snapshots-setup-done finiva nel squashfs preso dalla
# macchina di build, la condizione della unit lo trovava e il servizio veniva
# saltato su OGNI installazione. Nessun sottovolume /.snapshots, nessun punto di
# ripristino, snapper-boot in failed.
put $P 0755 system/usr/local/bin/skillfish-firstboot-snapshots.sh     usr/local/bin/skillfish-firstboot-snapshots.sh
put $P 0644 system/etc/systemd/system/skillfish-firstboot-snapshots.service etc/systemd/system/skillfish-firstboot-snapshots.service
# The service above restarts snapperd at boot; snapper-boot must wait for it
# or it loses the daemon mid-request (see the comment in the drop-in).
put $P 0644 system/usr/lib/systemd/system/snapper-boot.service.d/10-skillfish-after-snapshots.conf usr/lib/systemd/system/snapper-boot.service.d/10-skillfish-after-snapshots.conf
# Il menu di ripristino: grub-btrfsd non lo aggiorna (durante apt fallisce, a
# riposo non reagisce), quindi lo rigeneriamo noi a fine transazione apt.
put $P 0755 system/usr/local/bin/skillfish-snapshot-menu               usr/local/bin/skillfish-snapshot-menu
put $P 0755 system/usr/local/bin/skillfish-snapshot-important          usr/local/bin/skillfish-snapshot-important
put $P 0644 system/etc/systemd/system/skillfish-snapshot-menu.service etc/systemd/system/skillfish-snapshot-menu.service
put $P 0644 system/usr/lib/systemd/system/snapper-cleanup.service.d/10-skillfish-menu.conf usr/lib/systemd/system/snapper-cleanup.service.d/10-skillfish-menu.conf
put $P 0644 system/etc/apt/apt.conf.d/99-skillfish-snapshots           etc/apt/apt.conf.d/99-skillfish-snapshots
# Tornare a uno snapshot per davvero: dal menu di avvio ci si entra in sola
# lettura, e `snapper rollback` non funziona perche' grub.cfg fissa subvol=@.
put $P 0755 system/usr/local/bin/skillfish-rollback                    usr/local/bin/skillfish-rollback
# The manuals, for the Guide of the Control Center and of the Remote Manager.
put $P 0644 docs/manual/guide.json usr/share/skillfish/guide/guide.json
for l in it en; do
  for f in docs/manual/pictures/$l/*; do
    put $P 0644 "$f" "usr/share/skillfish/guide/pictures/$l/$(basename "$f")"
  done
done
# Puts back a KDE desktop that an updater removed (issue #87). It lives in
# base because base is what survives that removal, and on the website as
# /repair.sh for the machines that were broken before it shipped.
put $P 0755 system/usr/local/bin/skillfish-repair-desktop            usr/local/bin/skillfish-repair-desktop
# Two leftovers of the 26.06 ISOs, found through a review (SYSFORM, 27/10/2026).
# The image carries no apt indices, so `apt install` failed until apt-daily ran
# at some random hour: skillfish-apt-lists fetches them on the first boot with a
# network. And Debian's conky.desktop stayed in the menu, where it starts a
# second conky on top of the HUD: an override in /usr/local/share hides it.
put $P 0644 system/etc/systemd/system/skillfish-apt-lists.service     etc/systemd/system/skillfish-apt-lists.service
put $P 0644 system/usr/local/share/applications/conky.desktop        usr/local/share/applications/conky.desktop
put $P 0644 system/etc/modprobe.d/skillfish-nct6686.conf              etc/modprobe.d/skillfish-nct6686.conf
put $P 0644 system/etc/modules-load.d/skillfish-ntsync.conf           etc/modules-load.d/skillfish-ntsync.conf
put $P 0755 system/usr/local/bin/skillfish-core-unlock                usr/local/bin/skillfish-core-unlock
put $P 0755 system/usr/local/bin/skillfish-fix-boot-extents         usr/local/bin/skillfish-fix-boot-extents
put $P 0755 system/usr/local/bin/skillfish-clean-live-autologin   usr/local/bin/skillfish-clean-live-autologin
put $P 0755 system/usr/local/bin/skillfish-fix-nct6687              usr/local/bin/skillfish-fix-nct6687
put $P 0755 system/usr/local/bin/skillfish-grub-btrfs               usr/local/bin/skillfish-grub-btrfs
put $P 0755 system/usr/local/bin/skillfish-flatpak-rimedi           usr/local/bin/skillfish-flatpak-rimedi
put $P 0755 system/usr/local/bin/skillfish-games-subvolume         usr/local/bin/skillfish-games-subvolume
put $P 0755 system/usr/local/bin/skillfish-live-no-lock             usr/local/bin/skillfish-live-no-lock
put $P 0755 system/usr/local/bin/skillfish-live-polkit              usr/local/bin/skillfish-live-polkit
put $P 0644 system/etc/initramfs-tools/conf.d/skillfish-keymap.conf etc/initramfs-tools/conf.d/skillfish-keymap.conf
# La correzione delle installazioni cifrate. La lancia Calamares a fine
# installazione (shellprocess@cryptofix), ma deve stare anche sul sistema
# installato: serve a chi ha gia una macchina rotta dalla issue #61 e la
# ripara partendo da una live.
put $P 0755 system/usr/local/bin/skillfish-crypto-fix usr/local/bin/skillfish-crypto-fix
# The CPU governor chosen in the Tuner (issue #95): the tool, the boot service
# that puts it back, and the udev rule that puts it back on a CPU that comes
# online again (cores and SMT switched from the Tuner start on the default).
put $P 0755 system/usr/local/bin/skillfish-cpu-governor usr/local/bin/skillfish-cpu-governor
put $P 0644 system/etc/systemd/system/skillfish-cpu-governor.service etc/systemd/system/skillfish-cpu-governor.service
put $P 0644 system/usr/lib/udev/rules.d/60-skillfish-cpu-governor.rules usr/lib/udev/rules.d/60-skillfish-cpu-governor.rules
# Run by the installer after mount: erases a stale LUKS signature next to a
# fresh filesystem, which made the first boot stop in the initramfs (#72).
put $P 0755 system/usr/local/bin/skillfish-wipe-stale-luks usr/local/bin/skillfish-wipe-stale-luks
# Dizionario condiviso delle traduzioni: un file per lingua, comune a tutte le
# app. Serve le lingue NUOVE (ru, es, pt...); italiano, polacco e ucraino
# restano dentro le app, dove hanno le sfumature per contesto.
put $P 0644 system/usr/share/skillfish/i18n.py                       usr/share/skillfish/i18n.py
# the same dictionary for the shell scripts: every one of them works without it, in English
put $P 0644 system/usr/local/lib/skillfish/lang.sh                   usr/local/lib/skillfish/lang.sh
# I dati del HUD, condivisi fra la finestra e il Remote Manager: sta qui per
# lo stesso motivo di i18n.py, ed e' per questo che i due pacchetti che lo
# usano dipendono da skillfish-base.
put $P 0644 system/usr/share/skillfish/hud_dati.py                   usr/share/skillfish/hud_dati.py
# Il pallino «?» condiviso: le spiegazioni stanno dietro, non nella pagina.
# Sta accanto a i18n.py perche' e' la stessa cosa — un modulo che tutte le
# applicazioni importano da /usr/share/skillfish.
put $P 0644 system/usr/share/skillfish/aiuto.py                      usr/share/skillfish/aiuto.py
# The colours of every window, read from the desktop theme in use, and the
# small pictures (tick, arrows) the style sheets draw with.
put $P 0644 system/usr/share/skillfish/palette.py                    usr/share/skillfish/palette.py
# What every window does with an error nobody caught: it says so and stays open.
put $P 0644 system/usr/share/skillfish/last_resort.py                usr/share/skillfish/last_resort.py
# Whose Unsloth Studio is it: asked by the service, the engine and both panels.
put $P 0644 system/usr/share/skillfish/studio_user.py                usr/share/skillfish/studio_user.py
for _u in system/usr/share/skillfish/ui/*.svg; do
  put $P 0644 "$_u" "usr/share/skillfish/ui/$(basename "$_u")"
done
# Il riconoscimento dei sensori veri, condiviso come i due qui sopra: lo usa
# il controllo ventola e sono gli stessi canali che leggono HUD e Monitor.
put $P 0644 system/usr/share/skillfish/hwmon.py                      usr/share/skillfish/hwmon.py
for _l in system/usr/share/skillfish/i18n/*.json; do
  put $P 0644 "$_l" "usr/share/skillfish/i18n/$(basename "$_l")"
done
put $P 0644 system/etc/systemd/system/skillfish-live-no-lock.service etc/systemd/system/skillfish-live-no-lock.service
put $P 0644 system/etc/systemd/system/skillfish-live-polkit.service etc/systemd/system/skillfish-live-polkit.service
# Gancio del kernel: gira PRIMA di dkms (run-parts va in ordine alfabetico e
# il gancio di DKMS si chiama "dkms"), cosi' il sorgente e' gia' a posto
# quando DKMS prova a costruirlo. Con un nome tipo zz- avremmo corretto il
# sorgente subito dopo il fallimento, cioe' mai in tempo.
put $P 0755 system/etc/kernel/postinst.d/00-skillfish-nct6687       etc/kernel/postinst.d/00-skillfish-nct6687
put $P 0755 system/usr/local/bin/skillfish-is-bc250                usr/local/bin/skillfish-is-bc250
# Secure Boot: l'attrezzo che fa registrare la nostra chiave nel firmware,
# e il certificato PUBBLICO che gli serve. Il certificato e' pubblico apposta:
# e' quello che l'utente registra, e permette a chiunque di verificare che un
# kernel di SkillFishOS sia davvero nostro.
put $P 0755 system/usr/local/bin/skillfish-secureboot            usr/local/bin/skillfish-secureboot
put $P 0644 secureboot/SkillFishOS-SB.cer                        usr/share/skillfishos/SkillFishOS-SB.cer
put $P 0644 system/etc/systemd/system/skillfish-sshd-keygen.service etc/systemd/system/skillfish-sshd-keygen.service
put $P 0644 system/etc/ssh/sshd_config.d/10-skillfish.conf        etc/ssh/sshd_config.d/10-skillfish.conf
put $P 0644 system/etc/systemd/coredump.conf.d/10-skillfish.conf  etc/systemd/coredump.conf.d/10-skillfish.conf
# A crash with no desktop to show it must not mark the system as degraded.
put $P 0644 system/usr/lib/systemd/system/drkonqi-coredump-processor@.service.d/10-skillfish-no-desktop.conf usr/lib/systemd/system/drkonqi-coredump-processor@.service.d/10-skillfish-no-desktop.conf
put $P 0644 system/etc/systemd/system/skillfish-core-unlock.service   etc/systemd/system/skillfish-core-unlock.service
put $P 0755 system/usr/local/bin/skillfish-gpu-freq-sampler           usr/local/bin/skillfish-gpu-freq-sampler
put $P 0644 system/etc/systemd/system/skillfish-gpu-freq.service      etc/systemd/system/skillfish-gpu-freq.service
put $P 0644 system/etc/skel/.config/conky/skillfish.conf              etc/skel/.config/conky/skillfish.conf
# L'autostart del HUD viaggia insieme alla configurazione conky qui sopra:
# spedire l'una senza l'altro lascia il HUD che non parte, oppure un autostart
# che punta a un file che non c'e'. Prima non apparteneva a NESSUN pacchetto,
# quindi arrivava solo a chi installava dalla ISO.
put $P 0644 system/etc/skel/.config/autostart/skillfish-conky.desktop etc/skel/.config/autostart/skillfish-conky.desktop
# Spegne l'avvio automatico di Blueman: e' l'applet Bluetooth di GTK e Plasma ha
# gia' il suo, a tema e nel vassoio. Con tutti e due accesi ne compaiono DUE, e
# quello di Blueman passa da xembedsniproxy — fondo scuro quadrato, icona sua.
# ⚠️ Non si disinstalla niente: si scrive Hidden=true in un file dell'utente, che
# ha la precedenza su /etc/xdg/autostart. Chi vuole Blueman toglie quel file.
put $P 0644 system/etc/skel/.config/autostart/blueman.desktop etc/skel/.config/autostart/blueman.desktop
# skillfish-info: fastfetch in un terminale che resta aperto. Anche questi due
# non appartenevano a nessun pacchetto. Il comando sta in uno script perche' nel
# campo Exec di un .desktop "%s" e' un codice di sostituzione riservato e il "$"
# va raddoppiato: desktop-file-validate rifiutava la vecchia riga.
put $P 0755 system/usr/local/bin/skillfish-info                       usr/local/bin/skillfish-info
put $P 0644 system/usr/share/applications/skillfish-info.desktop      usr/share/applications/skillfish-info.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-info.svg usr/share/icons/hicolor/scalable/apps/skillfish-info.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-info.png usr/share/icons/hicolor/48x48/apps/skillfish-info.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-info.png usr/share/icons/hicolor/128x128/apps/skillfish-info.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-info.png usr/share/icons/hicolor/256x256/apps/skillfish-info.png
put $P 0755 system/usr/local/bin/skillfish-acpi-pstates               usr/local/bin/skillfish-acpi-pstates
put $P 0644 system/usr/share/skillfish/acpi/SSDT-PST.aml              usr/share/skillfish/acpi/SSDT-PST.aml
put $P 0644 system/usr/share/skillfish/acpi/SSDT-PST.dsl              usr/share/skillfish/acpi/SSDT-PST.dsl
put $P 0644 system/usr/share/skillfish/acpi/SSDT-CST.aml              usr/share/skillfish/acpi/SSDT-CST.aml
put $P 0644 system/usr/share/skillfish/acpi/SSDT-CST.dsl              usr/share/skillfish/acpi/SSDT-CST.dsl
put $P 0644 system/usr/share/skillfish/acpi/SSDT-STUBS.aml            usr/share/skillfish/acpi/SSDT-STUBS.aml
put $P 0644 system/usr/share/skillfish/acpi/SSDT-STUBS.dsl            usr/share/skillfish/acpi/SSDT-STUBS.dsl
put $P 0644 system/usr/share/skillfish/acpi/LICENSE.SSDT-STUBS        usr/share/skillfish/acpi/LICENSE.SSDT-STUBS
# The shader cache cap and the PipeWire quantum for games: two small files the
# community converged on (2026-09). There was a third one, the unified heap of
# RADV: with it the driver has no cached memory type left, see COMMUNITY.md.
put $P 0644 system/etc/environment.d/50-skillfish-mesa.conf           etc/environment.d/50-skillfish-mesa.conf
put $P 0644 system/etc/pipewire/pipewire.conf.d/50-skillfish-latency.conf etc/pipewire/pipewire.conf.d/50-skillfish-latency.conf
# The 8-core unlock done before GRUB: an EFI program (Hexxeh, MIT) plus the
# script that puts it first in the boot order. Nothing runs at boot unless
# `skillfish-coreunlock-efi installa` was called.
put $P 0644 system/usr/share/skillfish/coreunlock/bc250-unlock.efi    usr/share/skillfish/coreunlock/bc250-unlock.efi
put $P 0644 system/usr/share/skillfish/coreunlock/LICENSE             usr/share/skillfish/coreunlock/LICENSE
put $P 0644 system/usr/share/skillfish/coreunlock/main.c              usr/share/skillfish/coreunlock/main.c
put $P 0644 system/usr/share/skillfish/coreunlock/Makefile            usr/share/skillfish/coreunlock/Makefile
put $P 0755 system/usr/local/bin/skillfish-coreunlock-efi             usr/local/bin/skillfish-coreunlock-efi
typed $P skillfish-coreunlock-efi skillfish-secureboot skillfish-rollback skillfish-repair-desktop skillfish-ai-mode skillfish-llama
# La versione del SISTEMA (26.06.x), che non e' quella dei pacchetti (26.09.x).
# Sta in iso/VERSIONE, cioe' nello stesso posto da cui la prende la ISO: un
# numero solo, un posto solo. Cosi' chi aggiorna i pacchetti vede salire anche
# la versione del sistema, invece di restare per sempre a quella dell'immagine
# da cui aveva installato.
MEDIA=$(tr -d ' \n' < iso/VERSIONE 2>/dev/null)
[ -n "$MEDIA" ] || { echo "manca iso/VERSIONE: non so che versione timbrare" >&2; exit 2; }
# ⚠️ SI METTE IL FILE DEL REPOSITORY, POI SI TIMBRA LA COPIA. Ogni `put`
# annota la sorgente, e `ctrl` piu' avanti costruisce il changelog facendo
# `git log` su ognuna: dandogli un file di /tmp, git usciva 128 e la
# costruzione moriva in silenzio.
put $P 0644 system/usr/lib/os-release usr/lib/os-release

# ⚠️ LA FINESTRA «INFORMAZIONI SUL SISTEMA» NON LEGGE os-release. Legge
# /etc/xdg/kcm-about-distrorc, che diceva «26.06» su tutte e tre le macchine
# mentre os-release diceva gia' 26.06.5. Il file e' di desktop-base, quindi
# viaggia con un divert come gli altri.
install -d "$OUT/$P/etc/xdg"
cat > "$OUT/$P/etc/xdg/kcm-about-distrorc" <<KCM
[General]
LogoPath=skillfishos
Version=${MEDIA} "Aetherium"
KCM
note_src $P system/usr/lib/os-release

# /etc/lsb-release non appartiene a nessun pacchetto: lo scriviamo noi.
cat > "$OUT/$P/etc/lsb-release" <<LSB
DISTRIB_ID=SkillFishOS
DISTRIB_RELEASE=${MEDIA}
DISTRIB_CODENAME=aetherium
DISTRIB_DESCRIPTION="SkillFishOS ${MEDIA} (Aetherium)"
LSB

# /etc/issue e issue.net sono di base-files: divert anche loro.
printf 'SkillFishOS %s "Aetherium" \\n \\l\n\n' "$MEDIA" > "$OUT/$P/etc/issue"
printf 'SkillFishOS %s "Aetherium"\n' "$MEDIA" > "$OUT/$P/etc/issue.net"
echo "    versione anche in kcm-about-distrorc, lsb-release, issue: $MEDIA"
sed -i -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"SkillFishOS ${MEDIA} (Aetherium)\"|" \
       -e "s|^VERSION=.*|VERSION=\"${MEDIA} (Aetherium)\"|" \
       -e "s|^VERSION_ID=.*|VERSION_ID=\"${MEDIA}\"|" \
       "$OUT/$P/usr/lib/os-release"
echo "    os-release timbrato: $MEDIA"

# ⚠️ skillfish-boot E' UNA DIPENDENZA, e la direzione e' voluta.
# Quel pacchetto porta il frammento di /etc/default/grub.d che mette i
# parametri della scheda solo su una BC-250, e skillfish-clean-cmdline che
# li toglie dalle macchine che BC-250 non sono. Fino al 17/09/2026 non
# dipendeva da lui NESSUNO (`apt-cache rdepends skillfish-boot` era vuoto):
# arrivava solo installando da una ISO costruita dopo il 12/09, cioe' da
# nessuna di quelle pubblicate. Al contrario non servirebbe a niente:
# skillfish-boot non se lo installa nessuno per nome, mentre skillfish-base
# ce l'hanno tutti.
# skillfish-desktop-guard for the same reason as skillfish-boot: base is the
# one package every installation already has, so this is how the guard reaches
# machines installed before it existed (issue #87).
# Sound, scanning and printing, from the same review of 26.06.5: the ISO is
# built without Recommends, so alsa-ucm-conf (a Recommends of libasound2) never
# arrived, and without its UCM profiles the SOF audio of modern mini PCs stays
# on "Dummy output". sane-airscan and skanlite give the scanner drivers that
# were there something to scan with; print-manager is the Printers page of the
# KDE settings. Depends, not Recommends: installs from 26.06.5 have Recommends
# switched off until this very version moves 00recommends away.
# usb-modeswitch: common USB Wi-Fi/Bluetooth combo adapters (Realtek RTL8851BU
# and the like) start in CD-ROM installer mode, and only usb-modeswitch with its
# data package flips them to the real device. docs/OPTIMIZATIONS.md promised it,
# but nothing installed it (issue #136).
ctrl $P "systemd, libnotify-bin, python3, cpio, locales, mokutil, systemd-zram-generator, systemd-timesyncd | time-daemon, sshpass, openssh-client, skillfish-boot, skillfish-desktop-guard, fastfetch, alsa-ucm-conf, alsa-topology-conf, sane-airscan, skanlite, print-manager, usb-modeswitch, usb-modeswitch-data" "SkillFishOS base - hardware watchdog + freeze detector + 8-core unlock" \
  "The watchdog that reboots the board if it stops answering, the freeze detector,
the 8-core unlock, the shared translation dictionary and the sensor tables the
applications read. It is also the one place that asks the SMU how much power the
board, the CPU and the GPU are drawing, and publishes the three numbers for
everything else to read. It pulls in skillfish-boot, which keeps the kernel
command line honest: the board's parameters on a board, and off everything else."
# Issue #103: the images carry a kernel but not skillfishos-kernel, the package
# that apt upgrades and that fetches every newer kernel. Without it the Hub never
# offers one: installs from 26.06.5 sat on 7.2.5 while 7.2.6 was out.
# Recommends, not Depends: skillfishos-kernel depends on skillfish-base, and a
# cycle would let dpkg configure the kernel before the base it needs. apt
# installs a Recommends that is new in the upgraded version, so the next update
# brings it in, and it does not put it back on a machine where it was removed.
# nvtop is the lower half of the AI mode screen; without it there is a login prompt.
# figlet writes there the name and the speed of the model; without it, plain letters.
# curl asks llama-server for that speed.
sed -i 's/^Depends: .*/&\nRecommends: skillfishos-kernel, nvtop, figlet, curl/' "$OUT/$P/DEBIAN/control"
# base needs its own postinst: enable the watchdog and the freeze check.
# NOTE: core-unlock is only *enabled* (never --now): it warm-reboots the machine when
# it flips the mask, which must not happen during apt. It fires on the next boot.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
# La regola sudo della sessione live non ha senso su un sistema installato:
# li' l'utente live non esiste piu'. Se resta, e' una riga che aspetta solo
# che qualcuno crei un utente con quel nome.
if [ -f /etc/sudoers.d/99-skillfish-live ] && ! id live >/dev/null 2>&1; then
    rm -f /etc/sudoers.d/99-skillfish-live
fi
# ⚠️ Issue #98: enabling only writes symlinks, so it happens here, outside the
# /run/systemd/system test below, which is false in the ISO chroot. Written
# inside it, none of these reached an image: the live session had its lock
# screen and no snapshot permissions, and only hook 0140 saved the rest.
# sf_enable comes from scripts/deb-snippets: what a person disabled stays so.
sf_enable skillfish-sshd-keygen.service skillfish-live-no-lock.service \
         skillfish-live-polkit.service skillfish-freeze-check.service \
         skillfish-core-unlock.service skillfish-gpu-freq.service \
         skillfish-wol.service skillfish-cpu-governor.service \
         skillfish-firstboot-snapshots.service skillfish-no-sleep.service \
         skillfish-apt-lists.service skillfish-heartbeat.service \
         skillfish-panic.service skillfish-dp-hotswap.service
# amdgpu reads its options from the initramfs too, so the gpu_recovery=-1 of
# zz-skillfish-gpu-recovery.conf only counts at boot once the initramfs has it.
# Rebuilt only where another file asks for gpu_recovery=0, so that an ordinary
# upgrade does not pay for it; inside dpkg, update-initramfs just activates the
# initramfs-tools trigger and the rebuild happens once, at the end.
if grep -lsE '^[[:space:]]*options[[:space:]]+amdgpu[[:space:]].*gpu_recovery=0([[:space:]]|$)' \
     /etc/modprobe.d/*.conf /usr/lib/modprobe.d/*.conf 2>/dev/null \
     | grep -qv '/zz-skillfish-gpu-recovery.conf$' \
   && command -v update-initramfs >/dev/null 2>&1; then
  update-initramfs -u || true
fi
# The 26.06 ISOs left live-build's "no Recommends" in the installed system
# (/etc/apt/apt.conf.d/00recommends): every apt install made there skipped the
# Recommends, which is how alsa-ucm-conf went missing. Moved away only when it is
# exactly live-build's two lines, and never inside a chroot, where it is the ISO
# build that needs it.
F=/etc/apt/apt.conf.d/00recommends
if [ -f "$F" ] && ! systemd-detect-virt --chroot --quiet 2>/dev/null \
   && [ "$(grep -v '^[[:space:]]*$' "$F" | tr -s ' \t' ' ')" = 'APT::Install-Recommends "false";
Aptitude::Recommends-Important "false";' ]; then
  mkdir -p /var/backups/skillfish
  mv "$F" /var/backups/skillfish/00recommends.live-build
fi
# Issue #137: the Recommends on skillfishos-kernel (#103) never reached the
# installs it was written for. It arrived while 00recommends was still switched
# on, so apt skipped it, and apt only installs a Recommends that is new in the
# upgraded version: once skipped, never again. Changing the version constraint
# does not make it new (tried with apt 3.3.7), and an image installed today
# jumps to this version in one upgrade, with 00recommends still read by the apt
# that runs it. So the wrapper is installed here, after that apt lets go of the
# lock, the same way skillfishos-kernel installs its kernel. Only where the
# backup above proves the system came from an image without Recommends, only if
# dpkg has never had the wrapper selected and apt never removed it, and only
# until it worked once: someone who removed it keeps it removed.
KC_DONE=/var/lib/skillfish/kernel-catchup.done
if [ -d /run/systemd/system ] && [ -f /var/backups/skillfish/00recommends.live-build ] \
   && [ ! -e "$KC_DONE" ] && command -v systemd-run >/dev/null 2>&1 \
   && ! systemd-detect-virt --chroot --quiet 2>/dev/null; then
  KC_WANT=$(dpkg-query -W -f='${db:Status-Abbrev}' skillfishos-kernel 2>/dev/null | cut -c1)
  if [ "$KC_WANT" != i ] && [ "$KC_WANT" != h ] \
     && ! zgrep -qE '^(Remove|Purge): .*skillfishos-kernel:' /var/log/apt/history.log* 2>/dev/null; then
    mkdir -p /var/lib/skillfish
    systemd-run --quiet --on-active=30 --unit=skillfish-kernel-catchup \
      --setenv=DEBIAN_FRONTEND=noninteractive \
      /bin/sh -c "apt-get -y -q -o DPkg::Lock::Timeout=3600 install skillfishos-kernel && touch $KC_DONE" \
      >/dev/null 2>&1 || true
  fi
fi
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  # Up to 26.12.7 that unit also started ssh.service at every boot, enabled or
  # not, and some older images had it disabled: without this line, whoever reaches
  # such a machine only over the network would be locked out by the next reboot.
  # Once, and only where SSH is answering now. From here on "disable" holds.
  if [ -n "${2:-}" ] && dpkg --compare-versions "$2" lt 26.12.8 \
     && systemctl is-active --quiet ssh.service \
     && [ "$(systemctl is-enabled ssh.service 2>/dev/null)" = disabled ]; then
    systemctl enable ssh.service >/dev/null 2>&1 || true
  fi
  [ -f /etc/ssh/ssh_host_ed25519_key ] || ssh-keygen -A || true
  sf_start skillfish-freeze-check.service
  # Now, not at the next reboot: the hang they catch does not wait. Both units
  # carry the BC-250 condition, so elsewhere starting them does nothing.
  sf_start skillfish-panic.service skillfish-heartbeat.service
  # Now, not at the next boot: the board that is updating may be the one that
  # goes to sleep in fifteen minutes and never comes back.
  /usr/local/bin/skillfish-no-sleep || true
  # enable --now avvia solo se e' ferma: se era gia' attiva con la vecchia
  # definizione, la nuova (RemainAfterExit + ExecStop) non entrerebbe in vigore
  # fino al riavvio. Il try-restart e' innocuo: scrive il marcatore e lo
  # riconsuma subito.
  systemctl try-restart skillfish-freeze-check.service || true
  # Ritira le righe scritte dal rilevatore di prima del 18/08/2026, quello che
  # chiamava freeze ogni riavvio pulito. Restano in un file accanto, non si
  # cancellano: erano dati sbagliati, non dati di cui disfarsi.
  # ⚠️ Si distingue dal FORMATO: il vecchio scriveva «unclean-shutdown cpu=»,
  # il nuovo scrive «unclean-shutdown profile=». Cosi' chi ha anche piantate
  # vere, registrate dal nuovo, se le tiene.
  # ⚠️ Una volta sola: senza il segno, ogni aggiornamento rifarebbe il lavoro e
  # su una macchina dove qualcuno avesse rimesso il file a mano glielo
  # toglierebbe di nuovo.
  FRZLOG=/var/log/skillfish-freeze.log
  FRZOLD=/var/log/skillfish-freeze.log.vecchio-rilevatore
  FRZMARK=/var/lib/skillfish/freeze-log-ritirato
  if [ ! -e "$FRZMARK" ]; then
    if [ -f "$FRZLOG" ] && grep -q "unclean-shutdown cpu=" "$FRZLOG" 2>/dev/null; then
      grep "unclean-shutdown cpu=" "$FRZLOG" >> "$FRZOLD" 2>/dev/null || true
      grep -v "unclean-shutdown cpu=" "$FRZLOG" > "$FRZLOG.nuovo" 2>/dev/null || true
      mv "$FRZLOG.nuovo" "$FRZLOG" 2>/dev/null || true
      chmod 0644 "$FRZLOG" "$FRZOLD" 2>/dev/null || true
    fi
    mkdir -p /var/lib/skillfish && : > "$FRZMARK"
  fi
  # Ripulisce cio' che la live si lascia dietro su un sistema installato:
  # l'accesso automatico dell'utente 'live' e il generatore di getty orfano.
  # Non fa niente se non c'e' niente da fare, ed e' l'unico modo di arrivare
  # a chi ha installato prima che la correzione esistesse.
  /usr/local/bin/skillfish-clean-live-autologin >/dev/null 2>&1 || true
  # Il gancio del kernel serve ai kernel FUTURI; chi ha gia' installato il
  # 7.2 a mano, o lo installera' nella stessa transazione di questo
  # pacchetto, ha bisogno che il sorgente sia corretto adesso.
  /usr/local/bin/skillfish-fix-nct6687 >/dev/null 2>&1 || true
  # Rimedi ai flatpak che su questo hardware non partono (per ora ProtonUp-Qt,
  # che aborta all'avvio perche' GLX non ha configurazioni a buffer singolo).
  /usr/local/bin/skillfish-flatpak-rimedi >/dev/null 2>&1 || true
  # Lo sblocco degli 8 core dal 16/08/2026 e' A RICHIESTA: il servizio resta
  # abilitato ma non parte senza il segnaposto. Chi aveva gia' gli 8 core li ha
  # perche' il vecchio servizio glieli sbloccava da solo: se al momento
  # dell'aggiornamento la maschera e' gia' 0xFF vuol dire che li stava usando, e
  # non glieli spegniamo sotto il naso. Chi non li aveva resta com'era.
  # ⚠️ Only coming from those versions. Without the check, whoever turned the
  # switch off and updated before the next power off (the 8 cores stay on until
  # then) got it back on.
  if [ -n "${2:-}" ] && dpkg --compare-versions "$2" lt 26.08.27 \
     && [ ! -e /etc/skillfish/core-unlock.abilitato ] \
     && [ "$(/usr/local/bin/skillfish-core-unlock --maschera 2>/dev/null)" = "0xff" ]; then
    mkdir -p /etc/skillfish
    printf '%s\n' \
      "# Creato aggiornando da una versione in cui lo sblocco era automatico:" \
      "# questa macchina aveva gia' gli 8 core attivi, quindi li tiene." \
      "# Si spegne dall'interruttore 8 core in SkillFishOS Tuner." \
      > /etc/skillfish/core-unlock.abilitato
  fi
  # ntsync serve a Proton: caricalo subito, non al prossimo riavvio
  modprobe ntsync 2>/dev/null || true
  # guardia hardware sui servizi specifici della BC-250: senza, su un PC
  # normale ripartono ogni 5 secondi all'infinito
  for u in cyan-skillfish-governor skillfish-core-unlock skillfish-cu            skillfish-gpu-freq skillfish-gpu-util skillfish-thermal-guard            skillfish-dp-hotswap bc250-smu-oc; do
    f=""
    for d in /etc/systemd/system /usr/lib/systemd/system; do
      [ -f "$d/$u.service" ] && { f="$d/$u.service"; break; }
    done
    [ -n "$f" ] || continue
    grep -q 'ExecCondition=/usr/local/bin/skillfish-is-bc250' "$f" && continue
    grep -q '^ExecStart=' "$f" || continue
    # Il ritorno a capo va scritto come \n nella sostituzione. Prima c'era un
    # a capo VERO dentro le virgolette singole, e sed rispondeva
    #   sed: -e expression #1, char 65: unterminated `s' command
    # cioe' non inseriva NIENTE: la guardia hardware non e' mai stata aggiunta a
    # questi servizi, che e' proprio il guasto che doveva evitare.
    sed -i '0,/^ExecStart=/s|^ExecStart=|ExecCondition=/usr/local/bin/skillfish-is-bc250\nExecStart=|' "$f" || true
  done
  systemctl daemon-reload || true
  sf_start skillfish-gpu-freq.service
  # lo stato failed di prima resta appiccicato anche dopo la correzione
  systemctl reset-failed skillfish-wol.service bc250-smu-oc.service 2>/dev/null || true
  sf_start skillfish-wol.service
  udevadm control --reload 2>/dev/null || true
  # Snapshot Btrfs: abilita il servizio e falli adesso, non al prossimo riavvio.
  # Chi ha installato da una ISO precedente non ha /.snapshots come sottovolume e
  # quindi non ha nemmeno un punto di ripristino: con questo aggiornamento lo
  # ottiene subito. Sulla macchina di build lo script vede che c'e' gia' tutto ed
  # esce in un istante.
  if [ -x /usr/local/bin/skillfish-firstboot-snapshots.sh ]; then
    /usr/local/bin/skillfish-firstboot-snapshots.sh || true
  fi
  # Accesso automatico rimasto dalla sessione live. Sul sistema installato punta
  # a un utente che li' non esiste: SDDM ci prova a ogni avvio, fallisce con
  # "could not identify user" e ripiega sulla schermata di accesso. Nessun danno,
  # ma una riga rossa nel journal a ogni avvio.
  # La condizione e' precisa: si tocca il file SOLO se l'utente indicato non
  # esiste. Sulla sessione live l'utente c'e' e il file resta dov'e', che e'
  # esattamente quello che serve perche' la live parta senza chiedere nulla.
  AL=/etc/sddm.conf.d/autologin.conf
  if [ -f "$AL" ]; then
    u=$(sed -n 's/^ *User *= *//p' "$AL" | head -1)
    if [ -n "$u" ] && ! id "$u" >/dev/null 2>&1; then
      rm -f "$AL"
      echo "SkillFishOS: tolto l'accesso automatico dell'utente «$u», che su questo sistema non esiste"
    fi
  fi
  # e le voci di ripristino nel menu, subito
  [ -x /usr/local/bin/skillfish-snapshot-menu ] && /usr/local/bin/skillfish-snapshot-menu || true
  modprobe sp5100_tco 2>/dev/null || true
  modprobe nct6687 force=1 2>/dev/null || true
  systemctl daemon-reexec || true
fi

# ACPI P-states: the BC-250 firmware exposes no _PSS, so Linux has no cpufreq at all.
# The helper injects an SSDT via GRUB's early initrd and no-ops on anything that is
# not a BC-250. It only rewrites the GRUB config — the change lands on next boot.
# "auto", non "enable": su una macchina che non e' una BC-250 la tabella non va
# solo "non attivata", va TOLTA, perche' l'immagine se la porta dietro dalla
# scheda di sviluppo dove era attiva. Con "enable" lo script si limitava a dire
# "non e' una BC-250" e se ne andava, lasciando l'iniezione al suo posto e 32
# errori ACPI a ogni avvio.
/usr/local/bin/skillfish-acpi-pstates auto || true

# HUD: niente piu' migrazione delle barre a mano.
# Serviva quando le barre stavano scritte nella configurazione: passando da 6
# a 8 core andavano riscritte le due righe. Da skillfish-hud-config v11 le
# barre non stanno piu' li' - le stampa skillfish-hud-cpubars a ogni giro di
# conky - e una configurazione piu' vecchia della v11 viene rigenerata da
# skillfish-hud al primo avvio, grazie alla firma del generatore. Riscrivere
# righe che non esistono piu' non farebbe danno, ma direbbe una bugia a chi
# legge il codice.

# Le quattro lingue di SkillFishOS.
#
# Le traduzioni polacche (di cyryllo) sono nelle app da mesi, ma sull'immagine
# risultavano generati solo en_US e it_IT: senza il locale generato, KDE non
# mostra la lingua nel menu delle impostazioni e SDDM non la offre. Il polacco
# era quindi presente nel codice e irraggiungibile per l'utente. Verificato
# sulla scheda con `locale -a`: due voci in tutto.
#
# Qui li abilitiamo tutti e quattro in locale.gen e rigeneriamo, ma solo se
# qualcosa e' davvero cambiato: locale-gen ci mette parecchio e non ha senso
# rifarlo a ogni aggiornamento del pacchetto.
if [ -f /etc/locale.gen ]; then
  need=0
  for l in en_US.UTF-8 it_IT.UTF-8 pl_PL.UTF-8 uk_UA.UTF-8; do
    if grep -qE "^${l} UTF-8" /etc/locale.gen; then
      continue
    elif grep -qE "^[#[:space:]]*${l} UTF-8" /etc/locale.gen; then
      sed -i "s|^[#[:space:]]*\(${l} UTF-8\)|\1|" /etc/locale.gen
      need=1
    else
      echo "${l} UTF-8" >> /etc/locale.gen
      need=1
    fi
  done
  if [ "$need" = 1 ]; then
    echo "skillfish-base: genero i locale it/en/pl/uk (ci vuole qualche secondo)"
    locale-gen >/dev/null 2>&1 || true
  fi
fi

# La guardia termica legge da qui la temperatura oltre la quale rallenta la
# CPU. ⚠️ Prima quel limite stava scritto DENTRO lo script della guardia, e il
# Tuner riscriveva l'intero script a ogni modifica: due copie della stessa
# logica, e una correzione fatta nel file del pacchetto spariva alla prima
# modifica dal Tuner. Ora lo script e' uno solo e il limite sta qui.
# Chi aggiorna da una versione vecchia riparte dal predefinito: il valore che
# aveva scelto vive comunque nel profilo del Tuner e torna da solo appena
# riapplica il profilo.
if [ ! -f /etc/skillfish/thermal-guard.conf ]; then
  mkdir -p /etc/skillfish
  {
    echo '# Temperatura oltre la quale la CPU viene rallentata di 100 MHz.'
    echo 'LIMITE=95'
  } > /etc/skillfish/thermal-guard.conf
fi

# Migration to the 95 C thermal limit, for machines already installed.
#
# Until now we shipped 85, and that number reaches the silicon:
# bc250-smu-oc.service applies /etc/bc250-smu-oc.conf at every boot and pushes
# it into the SMU with messages 0x8b and 0x8c. So our 85 was overwriting the
# firmware's own value - 95 for the CPU zone, 100 for the GPU zone - on every
# machine. A fresh install now gets 95 from the block above; one that is
# already out there keeps its own file, so it gets moved here.
#
# Only an untouched 85 is moved, and only once. The stamp is what makes it
# once: a user who puts 85 back afterwards keeps it. Any other value is a
# choice somebody made and is left alone.
#
# The guard is restarted so its half takes effect immediately. The firmware
# half waits for the next boot, or for the first time the guard steps in,
# because it applies through the same bc250_apply.py. Nothing talks to the SMU
# from inside an apt transaction on purpose: the user may be in a game.
if [ "$1" = configure ] && [ ! -e /var/lib/skillfish/limite-95-migrato ]; then
  mosso=0
  if [ -f /etc/skillfish/thermal-guard.conf ] &&
     grep -q '^LIMITE=85[[:space:]]*$' /etc/skillfish/thermal-guard.conf; then
    sed -i 's/^LIMITE=85[[:space:]]*$/LIMITE=95/' /etc/skillfish/thermal-guard.conf
    mosso=1
  fi
  if [ -f /etc/bc250-smu-oc.conf ] &&
     grep -q '^max_temperature[[:space:]]*=[[:space:]]*85[[:space:]]*$' /etc/bc250-smu-oc.conf; then
    sed -i 's/^max_temperature[[:space:]]*=[[:space:]]*85[[:space:]]*$/max_temperature = 95/' /etc/bc250-smu-oc.conf
    mosso=1
  fi
  mkdir -p /var/lib/skillfish
  : > /var/lib/skillfish/limite-95-migrato
  if [ "$mosso" = 1 ]; then
    echo "skillfish-base: thermal limit moved from 85 to 95 C, the firmware's own value"
    systemctl try-restart skillfish-thermal-guard.service >/dev/null 2>&1 || true
  fi
fi

# The 8-core unlock done BEFORE the bootloader (Hexxeh's EFI program, MIT):
# only on a BC-250, only where the user opted into the unlock, only with an
# ESP. Verified with a cold boot on the dev board (BIOS P3.00): one OS boot
# instead of two. The in-OS service stays as the fallback and does nothing
# when it finds the mask already at 0xFF.
if [ "$1" = configure ] && [ -x /usr/local/bin/skillfish-is-bc250 ] && /usr/local/bin/skillfish-is-bc250 >/dev/null 2>&1 \
   && [ -e /etc/skillfish/core-unlock.abilitato ] && [ ! -e /etc/skillfish/core-unlock-efi.off ] && [ -d /boot/efi/EFI ]; then
  /usr/local/bin/skillfish-coreunlock-efi installa >/dev/null 2>&1 || true
fi

# The Steam overlay fix is a user unit: --global covers every user, later ones
# included. Who is logged in now gets it straight away, without logging out.
if [ "$1" = configure ]; then
  sf_enable --user skillfish-steam-overlay-fix.service skillfish-steam-overlay-fix.path
  if [ -d /run/systemd/system ]; then
    for _run in /run/user/[0-9]*; do
      _uid=${_run##*/}
      [ "$_uid" -ge 1000 ] 2>/dev/null || continue
      timeout 10 systemctl --user -M "$_uid@" daemon-reload >/dev/null 2>&1 || continue
      timeout 10 systemctl --user -M "$_uid@" start --no-block \
        skillfish-steam-overlay-fix.service skillfish-steam-overlay-fix.path >/dev/null 2>&1 || true
    done
  fi
fi
exit 0
POSTINST
# On removal the SSDT would vanish while GRUB still referenced it, so undo the
# bootloader change before the files go away.
cat > "$OUT/$P/DEBIAN/prerm" <<'PRERM'
#!/bin/sh
set -e
if [ "$1" = remove ] || [ "$1" = purge ]; then
  [ -x /usr/local/bin/skillfish-acpi-pstates ] && /usr/local/bin/skillfish-acpi-pstates disable || true
  # the entry of the 8-core unlock is in the firmware: nothing else would take it out
  [ -x /usr/local/bin/skillfish-coreunlock-efi ] && /usr/local/bin/skillfish-coreunlock-efi togli >/dev/null 2>&1 || true
fi
exit 0
PRERM
# ⚠️ IL DIVERT VA MESSO PRIMA CHE IL FILE ARRIVI. /usr/lib/os-release e' di
# base-files: senza deviarlo, dpkg si rifiuta di scompattare skillfish-base e
# lascia il sistema a meta' (e' successo il 13/09 con /etc/skel/.face). Il
# divert serve anche dopo: senza, il primo aggiornamento di base-files si
# riprende il file e la versione torna quella di Debian.
cat > "$OUT/$P/DEBIAN/preinst" <<'PREINST'
#!/bin/sh
set -e

# ⚠️ NON SI DECIDE SUL CASO PULITO, SI DECIDE SU QUELLO CHE SI TROVA.
# Su una macchina dove qualcuno ha lanciato a mano fix-osrelease-branding.sh
# esiste gia' una deviazione LOCALE, che non appartiene a nessun pacchetto.
# Aggiungerne una nostra sopra fa uscire dpkg-divert con 2: il preinst
# fallisce, dpkg annulla l'aggiornamento, e chi aggiorna non capisce perche'.
# Provato sulla scheda di sviluppo il 13/09/2026, ed e' andata esattamente
# cosi'.
# ⚠️ TRE FILE IN PIU', STESSA STORIA. kcm-about-distrorc e' di desktop-base,
# issue e issue.net di base-files: senza deviarli dpkg rifiuta di scompattare e
# lascia il sistema a meta'. lsb-release non e' di nessuno e non si devia.
for F in /etc/xdg/kcm-about-distrorc /etc/issue /etc/issue.net; do
    Q=$(dpkg-divert --listpackage "$F" 2>/dev/null || true)
    if [ "$Q" != "skillfish-base" ]; then
        if [ "$Q" = LOCAL ]; then
            dpkg-divert --local --no-rename --remove "$F"
        elif [ -n "$Q" ]; then
            dpkg-divert --package "$Q" --no-rename --remove "$F"
        fi
        if [ -e "$F.debian" ]; then
            dpkg-divert --package skillfish-base --divert "$F.debian" \
                --no-rename --add "$F"
        else
            dpkg-divert --package skillfish-base --divert "$F.debian" \
                --rename --add "$F"
        fi
    fi
done

CHI=$(dpkg-divert --listpackage /usr/lib/os-release 2>/dev/null || true)

if [ "$CHI" != "skillfish-base" ]; then
    # ⚠️ SI TOGLIE SENZA RINOMINARE. Rinominare vuol dire rimettere
    # /usr/lib/os-release.debian al posto di /usr/lib/os-release, dove un file
    # c'e' gia': il comando fallisce, e se l'errore si ingoia l'aggiunta dopo
    # sbatte contro la deviazione ancora presente (uscita 2, aggiornamento
    # annullato). Misurato sulla scheda di sviluppo il 13/09/2026.
    # ⚠️ DI CHI E' LA DEVIAZIONE VA DETTO PER ESTESO. Dentro un maintainer
    # script dpkg esporta DPKG_MAINTSCRIPT_PACKAGE e dpkg-divert lo assume come
    # --package: un --remove nudo chiede di togliere la deviazione DI
    # skillfish-base, e se quella presente e' locale le due non combaciano
    # («corrispondenza errata sul pacchetto», uscita 2, aggiornamento
    # annullato). A mano, in una shell, le stesse righe riuscivano: li' quella
    # variabile non c'e'.
    if [ "$CHI" = LOCAL ]; then
        dpkg-divert --local --no-rename --remove /usr/lib/os-release
    elif [ -n "$CHI" ]; then
        dpkg-divert --package "$CHI" --no-rename --remove /usr/lib/os-release
    fi

    # ⚠️ E QUI --rename SERVE, ma solo se il file di Debian non e' gia' da
    # parte: sul caso pulito sposta quello di base-files in .debian invece di
    # lasciarlo sotto il nostro. Se .debian c'e' gia', rinominare lo
    # sovrascriverebbe.
    if [ -e /usr/lib/os-release.debian ]; then
        dpkg-divert --package skillfish-base --divert /usr/lib/os-release.debian \
            --no-rename --add /usr/lib/os-release
    else
        dpkg-divert --package skillfish-base --divert /usr/lib/os-release.debian \
            --rename --add /usr/lib/os-release
    fi
fi
# se era gia' nostra non si tocca niente

exit 0
PREINST

# E quando il pacchetto se ne va, il file di Debian torna al suo posto.
cat > "$OUT/$P/DEBIAN/postrm" <<'POSTRM'
#!/bin/sh
set -e
# abort-install: the preinst put Debian's files aside and the unpacking then failed (a
# full disk), so nobody would bring them back and the machine had no os-release.
if [ "$1" = remove ] || [ "$1" = purge ] || [ "$1" = abort-install ]; then
    dpkg-divert --package skillfish-base --divert /usr/lib/os-release.debian \
        --rename --remove /usr/lib/os-release || true
    for F in /etc/xdg/kcm-about-distrorc /etc/issue /etc/issue.net; do
        dpkg-divert --package skillfish-base --divert "$F.debian" \
            --rename --remove "$F" || true
    done
fi
exit 0
POSTRM

chmod 0755 "$OUT/$P/DEBIAN/postinst" "$OUT/$P/DEBIAN/prerm" \
           "$OUT/$P/DEBIAN/preinst" "$OUT/$P/DEBIAN/postrm"

P=skillfish-console
# La scheda AppStream: senza, la descrizione esiste solo in inglese,
# perche' apt la tiene nel control e li' la lingua e' una sola.
shot $P apps/console/os.skillfish.console.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-console.svg usr/share/icons/hicolor/scalable/apps/skillfish-console.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-console.png usr/share/icons/hicolor/48x48/apps/skillfish-console.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-console.png usr/share/icons/hicolor/128x128/apps/skillfish-console.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-console.png usr/share/icons/hicolor/256x256/apps/skillfish-console.png
put $P 0755 system/usr/local/bin/skillfish-gaming-mode usr/local/bin/skillfish-gaming-mode
# Le mappe Deck di Steam mandano alcuni giochi nativi (Portal 2) su Proton, dove
# crollano: la console li riporta al runtime nativo prima di avviare Steam.
put $P 0755 system/usr/local/bin/skillfish-console-native usr/local/bin/skillfish-console-native
put $P 0644 system/usr/share/wayland-sessions/skillfish-gaming.desktop usr/share/wayland-sessions/skillfish-gaming.desktop
# Il comando che permette di USCIRE dalla console. Con -steamos3 Steam crede di
# essere su SteamOS e per tornare al desktop esegue `steamos-session-select
# desktop`: da noi non esisteva, quindi restava per sempre su "passaggio al
# desktop in corso".
#
# Due copie: una sull'host, una in /opt perche' Steam e' un flatpak e lo esegue
# DENTRO il sandbox. Non puo' stare sotto /usr — li' il sandbox ha gia' il
# proprio runtime e flatpak si rifiuta di montarci sopra il percorso dell'host.
put $P 0755 system/usr/local/bin/steamos-session-select usr/local/bin/steamos-session-select
put $P 0755 system/usr/local/bin/steamos-session-select opt/skillfish/steam-bin/steamos-session-select
put $P 0755 system/usr/local/bin/skillfish-console-permessi usr/local/bin/skillfish-console-permessi
ctrl $P "gamescope, flatpak" "SkillFishOS Console - SteamOS-style Big Picture session" \
  "A session that opens straight into a full-screen interface driven with a
controller. Separate from the desktop session, chosen at login."
# Steam deve poter trovare ed eseguire quel comando, e poter spegnere la
# macchina: i permessi stanno tutti in skillfish-console-permessi, che il
# postinst chiama qui e skillfish-giochi-cartella di nuovo al primo avvio
# (l'immagine perde le righe filesystems= quando viene ripulita).
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTCONS'
#!/bin/sh
set -e
if command -v flatpak >/dev/null 2>&1; then
  /usr/local/bin/skillfish-console-permessi 2>/dev/null || true
  # I lanciatori devono vedere /games appena installati. L'installatore crea
  # il sottovolume @games (compress=zstd:1, copy-on-write disattivato) ma i
  # flatpak vedono solo cio' che gli concediamo: senza questo, Steam non puo'
  # scrivere nella cartella dei giochi e l'utente deve scoprirselo da solo.
  for _app in com.valvesoftware.Steam com.heroicgameslauncher.hgl               io.github.ryubing.Ryujinx org.vinegarhq.Sober; do
    flatpak override --system --filesystem=/games "$_app" 2>/dev/null || true
  done
  # ⚠️ MANGOHUD=1 NON si spedisce: accenderebbe la sovrimpressione su ogni
  # gioco, sempre. La accende skillfish-banco quando c'e' da misurare.
fi
exit 0
POSTCONS
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-dashboard
put $P 0755 apps/dashboard/skillfish-dashboardd      usr/local/bin/skillfish-dashboardd
put $P 0755 apps/dashboard/skillfish-remote-manager  usr/local/bin/skillfish-remote-manager
put $P 0755 apps/dashboard/skillfish-remote-ctl      usr/local/bin/skillfish-remote-ctl
# the public key of ZeroTier's archive, for who installs it from the panel
put $P 0644 system/usr/share/skillfish/zerotier.asc  usr/share/skillfish/zerotier.asc
typed $P skillfish-remote-ctl
put $P 0755 system/usr/local/bin/skillfish-dashboard-stop usr/local/bin/skillfish-dashboard-stop
put $P 0755 apps/dashboard/skillfish-hub-catalog     usr/local/bin/skillfish-hub-catalog
put $P 0644 apps/dashboard/web/index.html  usr/share/skillfish/dashboard/index.html
put $P 0644 apps/dashboard/web/app.js      usr/share/skillfish/dashboard/app.js
put $P 0644 apps/dashboard/web/theme.css   usr/share/skillfish/dashboard/theme.css
put $P 0644 apps/dashboard/web/theme.js    usr/share/skillfish/dashboard/theme.js
put $P 0644 apps/dashboard/web/icons.js    usr/share/skillfish/dashboard/icons.js
# ⚠️ telem.js PRIMA di tutto: contiene i grafici e la tabella TELEM che
# app.js usa. Se manca, la dashboard resta a schermo bianco.
put $P 0644 apps/dashboard/web/telem.js    usr/share/skillfish/dashboard/telem.js
put $P 0644 apps/dashboard/web/telemetria.html usr/share/skillfish/dashboard/telemetria.html
# i18n.js e' il dizionario condiviso delle pagine che NON caricano app.js
# (tuner, hub, aichat). Se non viaggia nel pacchetto quelle tre pagine lo
# chiedono, ricevono un 404 e restano senza traduzioni: il difetto sarebbe
# passato inosservato perche' il testo statico resta comunque leggibile.
put $P 0644 apps/dashboard/web/i18n.js     usr/share/skillfish/dashboard/i18n.js
put $P 0644 apps/dashboard/web/aichat.html usr/share/skillfish/dashboard/aichat.html
put $P 0644 apps/dashboard/web/tuner.html  usr/share/skillfish/dashboard/tuner.html
# the Control Center sections, mirrored on the web
put $P 0644 apps/dashboard/web/giochi.html usr/share/skillfish/dashboard/giochi.html
put $P 0644 apps/dashboard/web/profili.html usr/share/skillfish/dashboard/profili.html
put $P 0644 apps/dashboard/web/hub.html    usr/share/skillfish/dashboard/hub.html
put $P 0644 apps/dashboard/web/hud.html    usr/share/skillfish/dashboard/hud.html
put $P 0644 apps/dashboard/web/guide.html  usr/share/skillfish/dashboard/guide.html
put $P 0644 apps/dashboard/web/snapshots.html usr/share/skillfish/dashboard/snapshots.html
# Il modulo Ventola del Remote Manager. ⚠️ Non rifa' il controllo: legge
# quello che skillfish-fand pubblica e scrive dal suo helper. Due controllori
# sullo stesso PWM li abbiamo gia' avuti una volta, e si vedeva.
put $P 0644 apps/dashboard/web/ventola.html usr/share/skillfish/dashboard/ventola.html
# La favicon delle pagine della dashboard: la stessa del sito. Senza questa
# riga la pagina la chiede e prende un 404, che nella scheda del browser si
# vede come icona vuota — cioe' come prima.
put $P 0644 apps/dashboard/web/badge.png   usr/share/skillfish/dashboard/badge.png
put $P 0644 system/etc/skillfish/dashboard.json usr/share/skillfish/dashboard-default.json
put $P 0644 system/etc/systemd/system/skillfish-dashboard.service etc/systemd/system/skillfish-dashboard.service
shot $P apps/dashboard/os.skillfish.remote-manager.metainfo.xml
put $P 0644 system/usr/share/applications/os.skillfish.remote-manager.desktop usr/share/applications/os.skillfish.remote-manager.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-remote.svg usr/share/icons/hicolor/scalable/apps/skillfish-remote.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-remote.png usr/share/icons/hicolor/48x48/apps/skillfish-remote.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-remote.png usr/share/icons/hicolor/128x128/apps/skillfish-remote.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-remote.png usr/share/icons/hicolor/256x256/apps/skillfish-remote.png
opt $P 0644 system/usr/share/polkit-1/actions/os.skillfish.remote-manager.policy usr/share/polkit-1/actions/os.skillfish.remote-manager.policy
mkdir -p "$OUT/$P/DEBIAN"
# Questo pacchetto scrive il proprio control a mano invece di usare ctrl(),
# quindi va chiamata docs() esplicitamente: senza, era l'unico a restare senza
# changelog e copyright.
docs $P
cat > "$OUT/$P/DEBIAN/control" <<EOF
Package: skillfish-dashboard
Version: $VER
Architecture: all
Maintainer: SkillFishOS <info@skillfishos.com>
Depends: python3, python3-pyqt6, python3-apt, gir1.2-appstream-1.0, appstream, curl, openssl, polkitd | policykit-1, skillfish-base (>= $VER), sysbench
Recommends: ttyd, novnc, websockify, x11vnc, ethtool, wakeonlan, flatpak, snapd
Suggests: zerotier-one, docker.io
Section: utils
Priority: optional
Homepage: https://skillfishos.com
Description: SkillFishOS Remote Manager - web control dashboard for the BC-250
 A modular, self-hosted web dashboard (PAM login over HTTPS) to control the
 board remotely: live telemetry, software KVM (noVNC), web terminal (ttyd),
 the Tuner (CPU/GPU/compute-unit control), a full Hub app store, AI/OpenWebUI,
 logs, Wake-on-LAN and ZeroTier. Ships the always-available daemon plus the
 native Remote Manager toggle app.
EOF
# ⚠️ Si MASCHERA ttyd.service, non lo si disabilita soltanto.
# Il pacchetto Debian ttyd porta una sua unita' abilitata, che parte con le
# opzioni di /etc/default/ttyd (-W -i lo -p 7681 -O login) e occupa la porta
# 7681 SENZA il percorso base /terminal. La dashboard inoltra /terminal/...
# senza togliere il prefisso, perche' si aspetta il ttyd che avvia lei con
# -b /terminal: con quello di systemd in mezzo, il terminale rispondeva 404.
# Disabilitarla non basta: ha Restart=, e un aggiornamento di ttyd la
# rimetterebbe in piedi. Con `-O login` per giunta il terminale richiedeva di
# nuovo utente e password, buttando via il single sign-on della dashboard.
printf '#!/bin/sh\nset -e\nmkdir -p /etc/skillfish\n[ -f /etc/skillfish/dashboard.json ] || cp /usr/share/skillfish/dashboard-default.json /etc/skillfish/dashboard.json\nsystemctl disable ttyd.service >/dev/null 2>&1 || true\nsystemctl mask ttyd.service >/dev/null 2>&1 || true\nif [ -d /run/systemd/system ]; then\n  systemctl daemon-reload || true\n  systemctl stop ttyd.service 2>/dev/null || true\n  systemctl try-restart skillfish-dashboard.service 2>/dev/null || true\nfi\nupdate-desktop-database -q 2>/dev/null || true\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
printf '#!/bin/sh\nset -e\nif [ "$1" = remove ] || [ "$1" = purge ]; then systemctl disable --now skillfish-dashboard.service 2>/dev/null || true; fi\nexit 0\n' > "$OUT/$P/DEBIAN/prerm"
chmod 0755 "$OUT/$P/DEBIAN/postinst" "$OUT/$P/DEBIAN/prerm"

P=skillfish-primo-avvio
# La finestra che chiede cosa installare, e quello che serve a installarlo.
#
# ⚠️ LA FINESTRA NON INSTALLA NIENTE. Passa le scelte all'helper via pkexec, e
# l'helper fa partire il servizio. Un programma che l'utente puo' chiudere non
# deve mai essere quello che decide se il sistema finisce di prepararsi.
put $P 0755 apps/primo-avvio/skillfish-primo-avvio usr/local/bin/skillfish-primo-avvio
put $P 0755 system/usr/local/bin/skillfish-primo-avvio-helper usr/local/bin/skillfish-primo-avvio-helper
put $P 0755 system/usr/local/bin/skillfish-install-flatpaks usr/local/bin/skillfish-install-flatpaks
put $P 0755 system/usr/local/bin/skillfish-giochi-cartella usr/local/bin/skillfish-giochi-cartella
# ⚠️ L'elenco sta in un file, non nel codice: cambiare cosa proponiamo non deve
# voler dire toccare un'applicazione. E ogni id va verificato su Flathub prima
# di metterlo dentro: org.ryujinx.Ryujinx non esiste piu' da quando quel
# progetto ha chiuso, e l'installazione falliva in silenzio.
put $P 0644 system/usr/share/skillfish/primo-avvio-catalogo.json usr/share/skillfish/primo-avvio-catalogo.json
put $P 0644 apps/primo-avvio/os.skillfish.primo-avvio.policy usr/share/polkit-1/actions/os.skillfish.primo-avvio.policy
put $P 0644 system/etc/systemd/system/skillfish-firstboot-flatpaks.service etc/systemd/system/skillfish-firstboot-flatpaks.service
put $P 0644 system/etc/skel/.config/autostart/skillfish-primo-avvio.desktop etc/skel/.config/autostart/skillfish-primo-avvio.desktop
ctrl $P "flatpak, polkitd | policykit-1, python3-pyqt6" \
  "SkillFishOS first boot - choose what to install" \
  "Asks which applications to install on a freshly installed system, then shows
them being downloaded with a bar each. Nothing is preinstalled and nothing is
decided for you: the browser included."
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTPA'
#!/bin/sh
set -e
# outside the guard: the ISO chroot has no /run/systemd/system (issue #98)
sf_enable skillfish-firstboot-flatpaks.service
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
fi
exit 0
POSTPA
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-boot
# Come si presenta e come parte la macchina: il tema del menu di avvio e il
# frammento di configurazione.
#
# ⚠️ NON c'e' dentro nessun GRUB. Quello che usiamo e' il binario di Debian
# firmato dalla loro CA (stesso md5 di grubx64.efi.signed), e LUKS ce l'ha gia'
# dentro: cryptodisk, luks, luks2, argon2. Compilarne uno nostro vorrebbe dire
# perdere quella firma e doverlo firmare con la nostra MOK.
putdir $P theme/grub/skillfish boot/grub/themes/skillfish
put $P 0644 system/etc/default/grub.d/80-skillfish-boot.cfg etc/default/grub.d/80-skillfish-boot.cfg
put $P 0755 system/usr/local/bin/skillfish-sessione-x11 usr/local/bin/skillfish-sessione-x11
# ⚠️ La pulizia della riga di comando. Il frammento qui sopra AGGIUNGE i
# parametri della scheda solo su una BC-250, ed e' giusto, ma non toglie
# quelli che le immagini pubblicate hanno gia' scritto in /etc/default/grub
# clonandolo da una scheda. Provato il 17/09/2026: su un'installazione
# Generic il solo frammento lasciava la riga identica.
put $P 0755 system/usr/local/bin/skillfish-clean-cmdline usr/local/bin/skillfish-clean-cmdline
# ⚠️ shim-signed E grub-efi-amd64-signed SONO LA PARTE CHE CONTA.
# Nel chroot dell'immagine c'era solo grub-efi-amd64-unsigned: firmavamo i
# kernel e non spedivamo la catena che li verifica, quindi su una scheda col
# BIOS di serie e Secure Boot acceso l'installazione non avviava.
ctrl $P "grub2-common, grub-efi-amd64-signed, shim-signed, mokutil" \
  "SkillFishOS boot look and kernel command line" \
  "The GRUB theme, the boot-time kernel parameters for the BC-250 and the
signed shim chain, so an installed system boots with Secure Boot on."
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTBOOT'
#!/bin/sh
set -e
# ⚠️ Solo su un sistema vivo. Dentro un chroot update-grub non trova il disco e
# scriverebbe un menu che punta a niente, e skillfish-acpi-pstates non ha un
# /boot vero su cui lavorare.
if [ -d /run/systemd/system ]; then
  # La tabella ACPI delle frequenze: "auto" la mette su una BC-250 e la TOGLIE
  # altrove, che e' il caso che conta davvero (su una Generic la tabella
  # dichiarerebbe frequenze di un'altra CPU).
  if command -v skillfish-acpi-pstates >/dev/null 2>&1; then
    skillfish-acpi-pstates auto >/dev/null 2>&1 || true
  fi
  # ⚠️ PRIMA di update-grub, non dopo: cosi' il menu si rigenera una volta
  # sola, dal file gia' ripulito. Su una BC-250 vera lo script esce subito
  # senza toccare niente.
  if [ -x /usr/local/bin/skillfish-clean-cmdline ]; then
    /usr/local/bin/skillfish-clean-cmdline || true
  fi
  if command -v update-grub >/dev/null 2>&1; then
    update-grub >/dev/null 2>&1 || true
  fi
  # ⚠️ THE SPARE GRUB. Many BC-250 boards start from \EFI\BOOT\BOOTX64.EFI, because the
  # firmware forgets the other entries. The installer writes it once, and an update of
  # GRUB renews the modules in /boot/grub but not that copy, unless it is told to: an
  # old core with new modules stops at "grub rescue>". Only where that file is a GRUB
  # already: on a PC with Windows it may be the one of Windows. And only where nobody
  # else has a folder of its own there: with a second Linux it may be the one of that.
  _altri=$(ls /boot/efi/EFI 2>/dev/null | grep -vicx 'BOOT' || true)
  if { [ "$_altri" = 1 ] || /usr/local/bin/skillfish-is-bc250 2>/dev/null; } &&
     grep -qsa 'grub' /boot/efi/EFI/BOOT/BOOTX64.EFI && command -v debconf-set-selections >/dev/null 2>&1; then
    echo "grub-efi-amd64 grub2/force_efi_extra_removable boolean true" |
      timeout 20 debconf-set-selections >/dev/null 2>&1 || true
  fi
  # La sessione proposta al primo accesso: Plasma su X11, non Wayland.
  [ -x /usr/local/bin/skillfish-sessione-x11 ] && /usr/local/bin/skillfish-sessione-x11 || true
fi
exit 0
POSTBOOT
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-theme
# La scheda AppStream: senza, la descrizione esiste solo in inglese,
# perche' apt la tiene nel control e li' la lingua e' una sola.
shot $P apps/theme/os.skillfish.theme.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-theme.svg usr/share/icons/hicolor/scalable/apps/skillfish-theme.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-theme.png usr/share/icons/hicolor/48x48/apps/skillfish-theme.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-theme.png usr/share/icons/hicolor/128x128/apps/skillfish-theme.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-theme.png usr/share/icons/hicolor/256x256/apps/skillfish-theme.png
# L'icona dell'installatore. Il .desktop lo scrive un hook della ISO, ma
# l'immagine deve arrivare da un pacchetto, altrimenti vive solo dentro
# l'immagine e una correzione non raggiunge chi ha gia' installato.
for m in 48x48 128x128 256x256; do
  put $P 0644 "system/usr/share/icons/hicolor/$m/apps/skillfish-installer.png" \
      "usr/share/icons/hicolor/$m/apps/skillfish-installer.png"
done
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-installer.svg usr/share/icons/hicolor/scalable/apps/skillfish-installer.svg
# The steampunk look used to be baked into the ISO filesystem only (no package
# owned it), so a fix could not reach installed systems through apt. It ships
# as a package now — same paths, so it simply takes ownership of the files.
putdir $P theme/icons/SkillFishSteampunk              usr/share/icons/SkillFishSteampunk
# Nine emulator icons are looked up under two names that differ only in case
# (Cemu and cemu, Xenia and xenia, ...): the launchers EmuDeck and ES-DE write
# at runtime use the capitalised one. The repository keeps only the lowercase
# file, because two paths that differ only in case break a checkout on Windows
# and macOS. The capitalised copy is made here, so the package is unchanged.
EMU_ICON_ALIASES="Cemu DuckStation ES-DE Model2 PCSX2 RPCS3 shadPS4 Vita3K Xenia"
for n in $EMU_ICON_ALIASES; do
  lc=$(printf '%s' "$n" | tr '[:upper:]' '[:lower:]')
  put $P 0644 "theme/icons/SkillFishSteampunk/scalable/apps/$lc.svg" \
      "usr/share/icons/SkillFishSteampunk/scalable/apps/$n.svg"
done
# ⚠️ La riparazione del pulsante del menu, per chi AGGIORNA.
# La configurazione del pannello sta nella home dell'utente e un pacchetto
# non tocca le home: /etc/skel vale solo per chi arriva nuovo. Senza questo,
# aggiornare il tema significa consegnare a tutti un menu con l'icona
# sbagliata — e nessun modo, per loro, di capire perche'.
put $P 0755 system/usr/local/bin/skillfish-menu-icon-fix usr/local/bin/skillfish-menu-icon-fix
putdir $P theme/cursors/SkillFish-Steampunk-Cursors   usr/share/icons/SkillFish-Steampunk-Cursors
putdir $P theme/plasma-theme/SkillFishSteampunk       usr/share/plasma/desktoptheme/SkillFishSteampunk
putdir $P theme/look-and-feel/org.skillfish.steampunk usr/share/plasma/look-and-feel/org.skillfish.steampunk
putdir $P theme/Kvantum/SkillFishSteampunk            usr/share/Kvantum/SkillFishSteampunk
put $P 0644 theme/color-scheme/SkillFishSteampunk.colors usr/share/color-schemes/SkillFishSteampunk.colors
# SkillFish Abyss: the dark theme, chosen by the user in System Settings. It is
# next to the brass one, which stays the default. The icons are drawn by
# theme/abyss/make-icons.py, which is not shipped.
putdir $P theme/icons/SkillFishAbyss                  usr/share/icons/SkillFishAbyss
putdir $P theme/look-and-feel/org.skillfish.abyss     usr/share/plasma/look-and-feel/org.skillfish.abyss
putdir $P theme/wallpapers-abyss/SkillFishAbyss       usr/share/wallpapers/SkillFishAbyss
put $P 0644 theme/color-scheme/SkillFishAbyss.colors  usr/share/color-schemes/SkillFishAbyss.colors
put $P 0644 system/etc/xdg/plasma-workspace/env/skillfish-qt-style.sh etc/xdg/plasma-workspace/env/skillfish-qt-style.sh
# What Plasma does not change with the theme (wallpaper, lock screen, HUD, GTK).
put $P 0755 system/usr/local/bin/skillfish-theme usr/local/bin/skillfish-theme
put $P 0644 system/etc/xdg/autostart/skillfish-theme-sync.desktop etc/xdg/autostart/skillfish-theme-sync.desktop
# Lo sfondo come vero PACCHETTO wallpaper, non come PNG sciolto.
# Plasma, nella chiave Image= del look-and-feel, si aspetta una cartella con
# metadata.json e contents/images/: davanti a un file singolo non lo risolve e
# ricade sullo sfondo predefinito. Ecco perche' nessuno vedeva il nostro sfondo
# ne' nella live ne' dopo l'installazione. Il percorso e' dichiarato in
# theme/look-and-feel/org.skillfish.steampunk/contents/defaults.
#
# Queste righe stavano piu' in basso, in mezzo ai controlli: giravano dopo
# dpkg-deb e i file non entravano mai nel pacchetto.
put $P 0644 system/usr/share/wallpapers/SkillFishOS/metadata.json \
    usr/share/wallpapers/SkillFishOS/metadata.json
put $P 0644 system/usr/share/wallpapers/SkillFishOS/contents/images/3840x2160.png \
    usr/share/wallpapers/SkillFishOS/contents/images/3840x2160.png
# Il desktop preconfigurato che ogni nuovo utente eredita. Era un file orfano
# sul disco della scheda, come lo sfondo: nessun pacchetto lo possedeva, quindi
# una correzione non poteva raggiungere chi aveva gia' installato.
#
# La sua chiave Image= vince su quella del look-and-feel, ed e' il motivo per
# cui il pacchetto wallpaper da solo non bastava: puntava ancora al PNG grezzo
# e Plasma, davanti a un file singolo, ricade sul proprio sfondo predefinito.
put $P 0644 system/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc     etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc
# La finestra di benvenuto di KDE: la spegniamo per la live e per l'utente
# creato dall'installatore. Plasma la apre da solo su un profilo nuovo, non
# c'e' un autostart da togliere.
put $P 0644 system/etc/skel/.config/plasma-welcomerc                      etc/skel/.config/plasma-welcomerc
# Lo sfondo va IMPOSTATO, non solo dichiarato: Plasma riscrive appletsrc al
# primo accesso e butta via la nostra riga. Questo lo applica dopo.
put $P 0755 system/usr/local/bin/skillfish-first-login-wallpaper usr/local/bin/skillfish-first-login-wallpaper
# Il tema della schermata di accesso non apparteneva a NESSUN pacchetto: viveva
# solo nel filesystem della ISO, quindi una correzione non poteva raggiungere
# via apt chi aveva gia' installato. E ce n'era una da fare: le scritte erano
# cablate in italiano ("Accedi") anche in polacco e ucraino — la primissima cosa
# che si vede del sistema, nella lingua sbagliata.
putdir $P system/usr/share/sddm/themes/skillfish-brass usr/share/sddm/themes/skillfish-brass
put $P 0644 system/etc/skel/.config/autostart/skillfish-wallpaper.desktop etc/skel/.config/autostart/skillfish-wallpaper.desktop

# ⚠️ IL TEMA INSTALLATO NON E' IL TEMA APPLICATO.
# Fino alla 26.09.6 /etc/skel aveva solo il pannello e lo sfondo: un utente
# nuovo apriva la sessione con Breeze addosso e il nostro sfondo dietro. Si
# vede benissimo nella live, ed e' esattamente quello che ottiene chi installa.
# Questi sono i file che plasma-apply-lookandfeel scrive quando il tema lo si
# applica a mano; messi qui, la sessione li trova gia' pronti al primo accesso.
for f in plasmarc kcminputrc ksplashrc ksmserverrc kwalletrc mimeapps.list \
         plasmashellrc Kvantum/kvantum.kvconfig \
         gtk-3.0/settings.ini gtk-3.0/gtk.css \
         gtk-4.0/settings.ini gtk-4.0/gtk.css \
         environment.d/20-theme.conf environment.d/30-cursor.conf \
         kdedefaults/package kdedefaults/kdeglobals kdedefaults/plasmarc \
         kdedefaults/kcminputrc kdedefaults/ksplashrc kdedefaults/kwinrc; do
  put $P 0644 "system/etc/skel/.config/$f" "etc/skel/.config/$f"
done
# Lo schema colori di Konsole: il terminale e' l'unica finestra che resta
# aperta per ore, e con i colori di serie stona con tutto il resto.
put $P 0644 system/etc/skel/.local/share/konsole/SkillFishSteampunk.colorscheme \
    etc/skel/.local/share/konsole/SkillFishSteampunk.colorscheme

# ⚠️ /etc/xdg VALE ANCHE PER CHI HA GIA' UNA HOME.
# /etc/skel serve solo agli utenti creati dopo l'installazione del pacchetto:
# chi ha gia' il suo profilo non lo vede mai. Questa riga invece la legge KDE
# per tutti, come valore di partenza.
put $P 0644 system/etc/xdg/kdeglobals etc/xdg/kdeglobals

# Le icone che sulla .40 non appartenevano a nessun pacchetto. Erano nelle ISO
# solo perche' eggs fotocopiava la scheda.
for i in 128x128/apps/skillfishos.png 256x256/apps/skillfishos.png \
         512x512/apps/skillfishos.png scalable/apps/skillfishos.svg \
         32x32/apps/skillfish-ai.png 64x64/apps/skillfish-ai.png \
         32x32/apps/skillfish-tuner.png 64x64/apps/skillfish-tuner.png \
         256x256/apps/emudeck.png; do
  put $P 0644 "system/usr/share/icons/hicolor/$i" "usr/share/icons/hicolor/$i"
done

# I COLORI vanno dentro kdeglobals, non basta il nome dello schema: KDE legge
# le tinte da li', e il file .colors serve solo alla pagina delle impostazioni
# per farlo scegliere. Si genera dallo stesso .colors che spediamo, cosi' i
# valori stanno scritti in un posto solo.
install -d "$OUT/$P/etc/skel/.config"
{
  cat theme/color-scheme/SkillFishSteampunk.colors
  printf '\n[General]\nAccentColor=216,168,73\n\n[Icons]\nTheme=SkillFishSteampunk\n\n[KDE]\nwidgetStyle=kvantum\nLookAndFeel=org.skillfish.steampunk\ncontrast=7\nframeContrast=0.2\n'
} > "$OUT/$P/etc/skel/.config/kdeglobals"
chmod 0644 "$OUT/$P/etc/skel/.config/kdeglobals"

# ⚠️ IL TEMA DI AVVIO NON APPARTENEVA A NESSUN PACCHETTO.
# Su entrambe le schede /usr/share/plymouth/themes/skillfish-brass esiste da
# giugno, ma `dpkg -S` su quella cartella non risponde: qualcuno (io) ce l'ha
# messo a mano. Fuori da quelle due schede non esisteva, quindi l'avvio di chi
# installa era la parete di testo di systemd. Adesso viaggia nel pacchetto.
putdir $P system/usr/share/plymouth/themes/skillfish-brass usr/share/plymouth/themes/skillfish-brass
# L'avatar dell'utente e lo sfondo della schermata di blocco.
# ⚠️ .face.icon lo legge KDE (KUser::faceIconPath), .face lo legge
# accountsservice: sono due strade diverse per la stessa immagine e conviene
# coprirle tutte e due, perche' quale delle due venga usata dipende da chi
# disegna la schermata.
# ⚠️ E kscreenlockerrc NON e' lo stesso file dello sfondo della scrivania: senza
# la sua sezione [Greeter][Wallpaper] il blocco schermo mostra lo sfondo
# predefinito di Debian, come e' successo sull'installazione di prova del
# 13/09/2026.
put $P 0644 system/usr/share/skillfish/avatar-fish.png usr/share/skillfish/avatar-fish.png
# ⚠️ NON si spedisce /etc/skel/.face ne' .face.icon: sono di desktop-base, e
# dpkg rifiuta l'aggiornamento con "trying to overwrite ... which is also in
# package desktop-base" lasciando mezzo sistema scompattato e non configurato
# (successo davvero con la 26.09.12). L'avatar lo mette skillfish-first-login-
# wallpaper al primo accesso, copiandolo da /usr/share/skillfish.
put $P 0644 system/etc/skel/.config/kscreenlockerrc    etc/skel/.config/kscreenlockerrc

for a in theme/avatars/steampunk-*.png; do
  put $P 0644 "$a" "usr/share/plasma/avatars/$(basename "$a")"
done
ctrl $P "hicolor-icon-theme, plymouth, plymouth-label" "SkillFishOS themes - Steampunk (default) and Abyss: icons, cursors, Plasma theme and colours" \
  "Icons, cursors, Plasma theme, colours and panel layout. Also puts the menu
button back if an update changed it."
# NON generare una icon-theme.cache per i nostri temi: TOGLIERLA.
#
# Qui c'era `gtk-update-icon-cache -f` sul tema, con `|| rm -f` come ripiego.
# L'intenzione era "costruisci la cache, e se non ci riesci togli quella
# vecchia". Ma il comando RIESCE, e la cache che produce Qt non la sa usare:
# risultato, tutti i lanciatori della barra diventano fogli bianchi. Successo
# davvero l'11/08/2026 sulla scheda, e sarebbe ricapitato su OGNI macchina a
# ogni aggiornamento del pacchetto.
#
# Senza cache Qt legge direttamente le cartelle del tema, che funziona sempre.
# La cache di hicolor invece va aggiornata, e la fa gia' ctrl().
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTTHEME'
#!/bin/sh
set -e
for t in SkillFishSteampunk SkillFish-Steampunk-Cursors; do
  rm -f "/usr/share/icons/$t/icon-theme.cache" 2>/dev/null || true
done
[ -x /usr/local/bin/skillfish-menu-icon-fix ] && /usr/local/bin/skillfish-menu-icon-fix || true

# Il tema di avvio. plymouth-set-default-theme cambia solo il collegamento:
# il tema entra davvero nell'initramfs quando lo si rigenera.
#
# ⚠️ La rigenerazione si fa SOLO su un sistema vivo. Dentro il chroot di
# live-build /run/systemd/system non esiste, e li' ci pensa gia' l'hook che
# costruisce l'initramfs dopo di noi: farlo qui vorrebbe dire generarlo due
# volte, la seconda contro il kernel sbagliato.
if [ -x /usr/sbin/plymouth-set-default-theme ] || command -v plymouth-set-default-theme >/dev/null 2>&1; then
  # On an update a boot theme that is not ours was chosen by the user: it stays,
  # and there is nothing to rebuild.
  now=$(plymouth-set-default-theme 2>/dev/null || true)
  ours=1
  if [ -n "${2:-}" ]; then
    case "$now" in ""|skillfish*) ;; *) ours=0 ;; esac
  fi
  if [ "$ours" = 1 ]; then
    plymouth-set-default-theme skillfish-brass >/dev/null 2>&1 || true
  fi
  if [ "$ours" = 1 ] && [ -d /run/systemd/system ]; then
    if command -v update-initramfs >/dev/null 2>&1; then
      update-initramfs -u >/dev/null 2>&1 || true
    elif command -v dracut >/dev/null 2>&1; then
      dracut --force >/dev/null 2>&1 || true
    fi
  fi
fi
exit 0
POSTTHEME
chmod 0755 "$OUT/$P/DEBIAN/postinst"


# ⚠️ COMPILARE NON E' AVVIARE. Il pannello AI della 26.08.37 compilava e non si
# apriva: una costante chiamava L() venti righe prima che L() esistesse, cioe'
# un errore di esecuzione che py_compile e i controlli sul testo non vedono.
#
# Qui il corpo del modulo viene ESEGUITO davvero (import, costanti, classi) con
# un nome diverso da __main__, quindi main() non parte: niente finestre, niente
# password, nessun demone. Serve solo a rispondere alla domanda "si apre?".
#
# ⚠️⚠️ E QUESTO NON BASTA. NON CONFONDERE QUESTA PROVA CON UNA PROVA.
# Il 22/08/2026 questo passo era verde mentre l'Hub, gia' nelle mani degli
# utenti, non mostrava NESSUN flatpak installato (mai, su nessuna macchina) e
# moriva di SIGSEGV al primo cambio di filtro. Nessuna delle due cose si vede
# eseguendo il corpo del modulo: vivono dietro un clic.
#
# Prima di pubblicare un'applicazione la si apre sulla BC-250 e si tocca OGNI
# scheda, OGNI filtro, OGNI tendina, OGNI pulsante, guardando il risultato con
# una schermata. Anche il caso vuoto. E si guarda coredumpctl dopo, perche' un
# crash nativo non stampa niente in Python.
avvia() { # avvia <sorgente-python>
  # I moduli condivisi (hud_dati, aiuto, i18n) su una macchina vera stanno in
  # /usr/share/skillfish, messi li' da skillfish-base. Qui quel pacchetto non
  # e' installato: si indica la stessa cartella dentro al sorgente, altrimenti
  # la prova boccia l'app per un file che nella CI non c'e' mai stato.
  if QT_QPA_PLATFORM=offscreen \
     PYTHONPATH="$PWD/system/usr/share/skillfish:${PYTHONPATH:-}" \
     python3 - "$1" <<'PYAVVIO' >/tmp/avvio.$$ 2>&1
import runpy, sys
runpy.run_path(sys.argv[1], run_name="prova_di_avvio")
PYAVVIO
  then
    echo "OK  si avvia: $1"
  else
    echo "FAIL non si avvia: $1"
    sed 's/^/     /' /tmp/avvio.$$ | tail -12
    rm -f /tmp/avvio.$$
    exit 1
  fi
  rm -f /tmp/avvio.$$
}

echo "== building =="
P=skillfish-iso-mount
# La scheda AppStream: senza, la descrizione esiste solo in inglese,
# perche' apt la tiene nel control e li' la lingua e' una sola.
shot $P apps/iso-mount/os.skillfish.iso-mount.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-iso-mount.svg usr/share/icons/hicolor/scalable/apps/skillfish-iso-mount.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-iso-mount.png usr/share/icons/hicolor/48x48/apps/skillfish-iso-mount.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-iso-mount.png usr/share/icons/hicolor/128x128/apps/skillfish-iso-mount.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-iso-mount.png usr/share/icons/hicolor/256x256/apps/skillfish-iso-mount.png
# Era rimasto nel vecchio apps/build-debs.sh, che prende i file dal disco della
# scheda: fuori dalla catena automatica, quindi fermo a 26.06 mentre tutto il
# resto avanzava, e una correzione qui non sarebbe mai arrivata a nessuno.
put $P 0755 system/usr/local/bin/skillfish-iso-mount usr/local/bin/skillfish-iso-mount
put $P 0644 system/usr/share/kio/servicemenus/skillfish-iso.desktop usr/share/kio/servicemenus/skillfish-iso.desktop
put $P 0644 system/etc/polkit-1/rules.d/49-skillfish-udisks.rules etc/polkit-1/rules.d/49-skillfish-udisks.rules
ctrl $P "udisks2, polkitd | policykit-1" "SkillFishOS native ISO mounting for KDE" \
  "Mounts an ISO from the file manager and releases it from the same menu,
through udisks. No terminal, no root."
P=skillfish-snapshots
# «SkillFishOS Snapshot»: gli snapshot in una finestra, senza terminale e senza
# il vocabolario del filesystem. Risponde a tre domande e basta: che snapshot
# ho, fammene uno adesso, riportami li'.
# ⚠️ Btrfs Assistant NON e' piu' installato: tolto il 20/08/2026, perche'
# questa applicazione non si appoggia a lui in nessun punto e due porte per la
# stessa cosa sono una scelta in piu' da spiegare all'utente.
#
# Tre file e non uno perche' /.snapshots e' leggibile solo da root: anche solo
# per MOSTRARE l'elenco serve passare da pkexec, e polkit lega l'autorizzazione
# al percorso del programma. Separando la lettura dalla modifica si puo' dare
# l'elenco senza password e chiedere la password per cancellare o ripristinare.
# Se fossero un programma solo, o si chiede la password ogni volta che si apre
# la finestra, o non la si chiede mai, nemmeno per cancellare.
put $P 0755 apps/control-center/lanciatori/skillfish-snapshots usr/local/bin/skillfish-snapshots
put $P 0755 apps/snapshots/skillfish-snapshots-read   usr/local/bin/skillfish-snapshots-read
put $P 0755 apps/snapshots/skillfish-snapshots-helper usr/local/bin/skillfish-snapshots-helper
# La manutenzione programmata: la chiamano sia il programma di lettura (per
# lo stato) sia l'aiutante (per impostarla), e cosi' non serve una terza
# autorizzazione polkit.
put $P 0755 apps/snapshots/skillfish-btrfs-manutenzione usr/local/bin/skillfish-btrfs-manutenzione
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.snapshots.policy usr/share/polkit-1/actions/os.skillfish.snapshots.policy
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-snapshots.svg usr/share/icons/hicolor/scalable/apps/skillfish-snapshots.svg
# L'icona: il tema la porta gia' dentro skillfish-theme (tutto l'albero),
# ma serve anche in hicolor, per chi cambia tema e per la finestra stessa.
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-snapshots.png usr/share/icons/hicolor/48x48/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/64x64/apps/skillfish-snapshots.png usr/share/icons/hicolor/64x64/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-snapshots.png usr/share/icons/hicolor/128x128/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-snapshots.png usr/share/icons/hicolor/256x256/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/512x512/apps/skillfish-snapshots.png usr/share/icons/hicolor/512x512/apps/skillfish-snapshots.png
ctrl $P "python3-pyqt6, snapper, btrfs-progs, btrfsmaintenance, polkitd | policykit-1, skillfish-base, skillfish-control-center" "SkillFishOS Snapshots - system snapshots and scheduled btrfs maintenance" \
  "Snapshots before and after every apt operation, restored in seconds because
btrfs swaps the subvolume. The second tab keeps btrfs in shape on a schedule."


P=skillfish-menu
# La scheda AppStream: senza, la descrizione esiste solo in inglese,
# perche' apt la tiene nel control e li' la lingua e' una sola.
shot $P apps/menu/os.skillfish.menu.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-menu.svg usr/share/icons/hicolor/scalable/apps/skillfish-menu.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-menu.png usr/share/icons/hicolor/48x48/apps/skillfish-menu.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-menu.png usr/share/icons/hicolor/128x128/apps/skillfish-menu.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-menu.png usr/share/icons/hicolor/256x256/apps/skillfish-menu.png
# Questo non stava in NESSUNO script: esisteva solo come .deb costruito a mano
# chissa' quando. Definisce la categoria "SkillFishOS" nel menu delle
# applicazioni — i due .menu (uno per il menu XDG, uno per quello di Plasma) e
# la voce di categoria con nome e descrizione.
put $P 0644 system/etc/xdg/menus/applications-merged/skillfishos.menu etc/xdg/menus/applications-merged/skillfishos.menu
put $P 0644 system/etc/xdg/menus/plasma-applications-merged/skillfishos.menu etc/xdg/menus/plasma-applications-merged/skillfishos.menu
put $P 0644 system/usr/share/desktop-directories/skillfishos.directory usr/share/desktop-directories/skillfishos.directory

ctrl $P "" "SkillFishOS application menu group" \
  "One group in the application menu holding the SkillFishOS tools, instead of
leaving them among the system entries."

P=skillfish-emulators
# La scheda AppStream: senza, la descrizione esiste solo in inglese,
# perche' apt la tiene nel control e li' la lingua e' una sola.
shot $P apps/emulators/os.skillfish.emulators.metainfo.xml
# Gli emulatori NON possono viaggiare nella ISO: EmuDeck installa tutto nella
# home dell'utente (flatpak --user e AppImage in ~/Applications), e la ISO
# replica /etc/skel, non la home di chi ha costruito il sistema. Vanno quindi
# reinstallati su ogni macchina, e servono due voci nel menu GIOCHI — che e'
# esattamente dove si va a cercarli e non si trovava niente.
# Due voci e non una perche' fanno cose diverse: EmuDeck configura anche
# cartelle ROM, BIOS e controlli ma nasce per Steam Deck; l'altro prende singoli
# emulatori da Flathub e basta.
put $P 0755 scripts/install-emudeck.sh    usr/local/share/skillfish/install-emudeck.sh
put $P 0755 scripts/install-emulators.sh  usr/local/share/skillfish/install-emulators.sh
put $P 0644 system/usr/share/applications/os.skillfish.emudeck.desktop   usr/share/applications/os.skillfish.emudeck.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-emudeck.svg usr/share/icons/hicolor/scalable/apps/skillfish-emudeck.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-emudeck.png usr/share/icons/hicolor/48x48/apps/skillfish-emudeck.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-emudeck.png usr/share/icons/hicolor/128x128/apps/skillfish-emudeck.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-emudeck.png usr/share/icons/hicolor/256x256/apps/skillfish-emudeck.png
put $P 0644 system/usr/share/applications/os.skillfish.emulators.desktop usr/share/applications/os.skillfish.emulators.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-emulators.svg usr/share/icons/hicolor/scalable/apps/skillfish-emulators.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-emulators.png usr/share/icons/hicolor/48x48/apps/skillfish-emulators.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-emulators.png usr/share/icons/hicolor/128x128/apps/skillfish-emulators.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-emulators.png usr/share/icons/hicolor/256x256/apps/skillfish-emulators.png
ctrl $P "flatpak, curl" "SkillFishOS Emulators - install emulators after the installation" \
  "Installs console emulators after the system is in place: the whole EmuDeck set
or one at a time. Upstream installers, nothing repackaged."

P=skillfish-desktop-guard
# Issue #87, 21/09/2026: during a Qt6/KF6 transition in sid, Discover
# (PackageKit) offered an "update" that removed 170 packages, Plasma, KWin,
# Dolphin and Konsole among them, and a user pressed Proceed. apt on the same
# machine only keeps those packages back; PackageKit's resolver removes them.
# This package has no files. It depends on the desktop and is Protected: apt
# refuses to remove it without --allow-remove-essential, and PackageKit stops
# with "unmet dependencies" instead of offering the removal. Verified on the x64
# test VM: apt full-upgrade identical with and without it, PackageKit no longer
# lists a single desktop package for removal.
# ⚠️ Only packages every install has: the ISO list has kwin-x11 and pulls
# kwin-wayland through kde-plasma-desktop, hence the alternative.
ctrl $P "plasma-desktop, plasma-workspace, kwin-wayland | kwin-x11, sddm, systemsettings, konsole, dolphin" "SkillFishOS desktop guard - keeps updates from removing KDE Plasma" \
  "Holds the KDE Plasma desktop in place. When Debian is in the middle of
rebuilding Qt and KDE, a graphical updater can offer to remove the whole desktop
to finish an update. With this package installed that update is refused, and
the desktop stays until the new packages are all there.
To remove KDE on purpose, remove this package first with
apt remove --allow-remove-essential skillfish-desktop-guard."
sed -i 's/^Priority: optional$/Priority: important\nProtected: yes/' "$OUT/$P/DEBIAN/control"
# nothing to refresh: no desktop files, icons or metainfo in here
rm -f "$OUT/$P/DEBIAN/postinst"

P=skillfish-smu-oc
# The CPU clock/undervolt backend for the BC-250 (bc250-collective/bc250_smu_oc,
# MIT) in /opt/bc250_smu_oc, where the Control Center, the Remote Manager,
# bc250-smu-oc.service and the thermal guard all look for it (issue #96). The ISO
# used to pipx-install it into /opt/pipx, best effort, so on a normal install
# Tuner > CPU > Apply answered that bc250_apply.py was missing.
for f in bc250_apply.py bc250_detect.py bc250_limits.py stress_helper.py; do
  put $P 0644 system/opt/bc250_smu_oc/$f opt/bc250_smu_oc/$f
done
chmod 0755 "$OUT/$P/opt/bc250_smu_oc/bc250_detect.py"
for f in vendor/bc250_smu_oc/bc250_smu/*.py; do
  put $P 0644 "$f" "opt/bc250_smu_oc/bc250_smu/$(basename "$f")"
done
put $P 0644 vendor/bc250_smu_oc/LICENSE opt/bc250_smu_oc/LICENSE
put $P 0644 vendor/bc250_smu_oc/UPSTREAM.md opt/bc250_smu_oc/UPSTREAM.md
# ⚠️ The unit is ours, with ExecCondition=skillfish-is-bc250: upstream's
# `bc250_apply.py --install` writes one without it. It is NOT enabled here:
# "Save at boot" in the Tuner enables it, after writing /etc/bc250-smu-oc.conf.
# ⚠️ And that conf file is not shipped: the one in system/etc is a dev board's
# overclock (3900 MHz, -24). The Control Center writes it with the user's values.
put $P 0644 system/etc/systemd/system/bc250-smu-oc.service etc/systemd/system/bc250-smu-oc.service
ctrl $P "python3" "SkillFishOS SMU backend - CPU clock and undervolt for the BC-250" \
  "bc250_smu_oc by bc250-collective (MIT), the tool that sets the BC-250's CPU
clock, voltage offset and thermal limit through the SMU. The Tuner's CPU panel,
the Remote Manager and the thermal guard use it. On any other machine it stays
installed and does nothing: its boot service checks for a BC-250 first."
printf '#!/bin/sh\nset -e\nif [ -d /run/systemd/system ]; then systemctl daemon-reload || true; fi\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

# ⚠️ OGNI PACCHETTO NUOVO VA AGGIUNTO QUI, o si stagiona in $OUT e non
# diventa mai un .deb. Succede senza un rumore: i file ci sono, il control
# c'e', e alla fine manca solo l'archivio.
for P in skillfish-primo-avvio skillfish-boot skillfish-control-center skillfish-audio-dolby skillfish-tuner skillfish-fan skillfish-hub skillfish-monitor skillfish-kernel-manager skillfish-ai-panel skillfish-base skillfish-console skillfish-dashboard skillfish-theme skillfish-emulators skillfish-iso-mount skillfish-snapshots skillfish-menu skillfish-scx skillfish-gddr6 skillfish-desktop-guard skillfish-smu-oc skillfishos-archive-keyring; do
  find "$OUT/$P" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
  # .sources e' l'elenco di lavoro usato per generare il changelog: sta nella
  # radice del pacchetto, quindi finirebbe dentro il .deb come file spurio.
  rm -f "$OUT/$P/.sources"
  # settings changed by hand and units turned off by hand survive an update
  bash scripts/deb-snippets/apply.sh "$P" "$OUT/$P"
  dpkg-deb --root-owner-group --build "$OUT/$P" "$OUT/out/${P}_${VER}_all.deb" >/dev/null
done
ls -l "$OUT/out"

echo "== ogni pacchetto ha changelog e copyright? =="
# Debian Policy li rende obbligatori, e fino a oggi NON c'erano: i nostri .deb
# non avevano nemmeno /usr/share/doc/<pkg>/. Qui si verifica che ci siano tutti,
# perche' e' il tipo di cosa che si dimentica al primo pacchetto nuovo.
manca=0
for d in "$OUT"/out/*.deb; do
  p=$(dpkg-deb -f "$d" Package)
  # l'elenco si scrive su file: con `dpkg-deb -c | grep -q` grep esce al primo
  # riscontro, chiude la pipe e dpkg-deb muore di SIGPIPE — con pipefail attivo
  # il risultato e' un falso negativo su un pacchetto perfettamente a posto
  # (successo davvero con skillfish-theme, 839 file).
  dpkg-deb -c "$d" > /tmp/elenco.$$ 2>/dev/null || true
  for f in "usr/share/doc/$p/changelog.Debian.gz" "usr/share/doc/$p/copyright"; do
    grep -qF "$f" /tmp/elenco.$$ || { echo "FAIL $p: manca $f" >&2; manca=1; }
  done
  grep -qF '/.sources' /tmp/elenco.$$ && { echo "FAIL $p: .sources finito dentro il pacchetto" >&2; manca=1; }
  rm -f /tmp/elenco.$$
done
[ "$manca" = 0 ] && echo "OK  tutti i pacchetti hanno changelog e copyright" || exit 1

echo "== content verification (the bogus-deb guard) =="
notcheck() { # come check, ma FALLISCE se il testo e' presente
  dpkg-deb --fsys-tarfile "$OUT/out/$1" | tar -xO "$2" | grep -F "$3" >/dev/null   && { echo "FAIL $1: $2 contiene '$3' e non dovrebbe" >&2; exit 1; }   || echo "OK  $1: $2 non contiene '$3'"; }
# Come check(), ma per un file che deve ESISTERE nella cartella di preparazione
# invece che per una stringa dentro a un file.
deve_esserci() { [ -s "$1" ] && echo "OK  $2" || { echo "FAIL manca: $2 ($1)" >&2; exit 1; }; }
check() { dpkg-deb --fsys-tarfile "$OUT/out/$1" | tar -xO "$2" | grep "$3" >/dev/null \
  && echo "OK  $1: $2 contains '$3'" || { echo "FAIL $1: $2 missing '$3'" >&2; exit 1; }; }
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-tuner-helper  gov-mode
check skillfish-hub_${VER}_all.deb           ./usr/local/bin/skillfish-hub           "return None"
# L'ambito dei flatpak va detto sempre: senza --system, con flathub configurato
# sia a sistema sia per utente, ogni installazione dall'Hub falliva con
# "Remote flathub found in multiple installations".
check skillfish-hub_${VER}_all.deb           ./usr/local/bin/skillfish-hub           '"--system", "flathub"' 
# Il portachiavi deve contenere la chiave GIUSTA: nel repository ne girava una
# RSA che NON firma l'archivio, e chi l'avesse usata si sarebbe trovato apt che
# rifiuta il repository senza capire perche'. L'impronta e' quella della ed25519
# con cui reprepro firma davvero.
# Il portachiavi deve contenere la chiave GIUSTA: nel repository ne girava una
# RSA che NON firma l'archivio, e chi l'avesse usata si sarebbe trovato apt che
# rifiuta il repository senza capire perche'.
#
# Due trappole, in cui sono cascato scrivendo questo controllo:
#  - con pipefail, `... | grep -q` esce al primo riscontro e fa morire dpkg-deb
#    di SIGPIPE: falso negativo su un pacchetto perfetto (la stessa cosa gia'
#    documentata piu' sopra per `dpkg-deb -c`). Si passa da un file temporaneo.
#  - gpg, in forma leggibile a occhio, stampa l'impronta a gruppi di quattro:
#    il confronto non tornerebbe mai. Serve --with-colons.
dpkg-deb --fsys-tarfile "$OUT/out/skillfishos-archive-keyring_${VER}_all.deb" > /tmp/kr.$$ 2>/dev/null || true
tar -xOf /tmp/kr.$$ ./usr/share/keyrings/skillfishos-archive-keyring.gpg > /tmp/krg.$$ 2>/dev/null || true
gpg --show-keys --with-colons /tmp/krg.$$ 2>/dev/null | grep "^fpr" > /tmp/krf.$$ || true
if grep -q "AD1BF591E4DF48164D93BF8A567685099ACF0C94" /tmp/krf.$$; then
  echo "OK  keyring: contiene la chiave che firma davvero l archivio"
else
  echo "FAIL keyring: la chiave non e quella che firma l archivio" >&2
  cat /tmp/krf.$$ >&2 || true
  rm -f /tmp/kr.$$ /tmp/krg.$$ /tmp/krf.$$; exit 1
fi
rm -f /tmp/kr.$$ /tmp/krg.$$ /tmp/krf.$$
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/sources.list.d/skillfishos.sources 'Signed-By: /usr/share/keyrings/skillfishos-archive-keyring.gpg'
# ⚠️ Se questi due non ci sono, la sorgente punta a un elenco che non
# viene spedito e la macchina resta senza archivio: si controlla.
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/sources.list.d/skillfishos.sources 'URIs: mirror+file:/etc/apt/mirrors/skillfishos.list'
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/mirrors/skillfishos.list 'https://mtsistemi.github.io/SkillFishOS'
deve_esserci "$OUT/skillfishos-archive-keyring/usr/local/bin/skillfish-aggiorna-mirror" "keyring: lo script che aggiorna i mirror"
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/sources.list.d/skillfishos.sources 'Suites: aetherium'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-dp-hotswap.sh compositore
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-dp-hotswap.sh 'card0-DP-1/status'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-dp-hotswap.service 'ExecCondition=/usr/local/bin/skillfish-is-bc250'
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-gaming-mode    have_screen
# Il nome del sottovolume di sistema NON si ricava da findmnt: dopo un
# ripristino quello risponde col nome del sistema messo da parte, e
# --annulla non trova piu' niente da recuperare (visto sulla Generic).
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'sottovol_da_fstab'
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-repair-desktop 'zz-skillfish-repair-testing'
# The leftovers of the 26.06 ISOs found by the SYSFORM review (27/10/2026):
# empty apt indices, Debian's conky launcher in the menu, no Recommends.
check skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-apt-lists.service 'ConditionPathExistsGlob=!/var/lib/apt/lists/\*_Packages'
check skillfish-base_${VER}_all.deb ./usr/local/share/applications/conky.desktop '^NoDisplay=true$'
grep -q '^Depends:.*alsa-ucm-conf' "$OUT/skillfish-base/DEBIAN/control" \
  && echo "OK  skillfish-base: depends on alsa-ucm-conf" \
  || { echo "FAIL skillfish-base: alsa-ucm-conf missing from Depends" >&2; exit 1; }
grep -q '^Depends:.*usb-modeswitch-data' "$OUT/skillfish-base/DEBIAN/control" \
  && echo "OK  skillfish-base: depends on usb-modeswitch-data (#136)" \
  || { echo "FAIL skillfish-base: usb-modeswitch-data missing from Depends" >&2; exit 1; }
grep -q 'unit=skillfish-kernel-catchup' "$OUT/skillfish-base/DEBIAN/postinst" \
  && echo "OK  skillfish-base: postinst catches up skillfishos-kernel (#137)" \
  || { echo "FAIL skillfish-base: kernel catch-up missing from postinst" >&2; exit 1; }
while read -r leftover_pkg leftover_file; do
  grep -q "$leftover_file" "$OUT/$leftover_pkg/DEBIAN/postinst" \
    && echo "OK  $leftover_pkg: postinst moves the 26.06 leftover $leftover_file" \
    || { echo "FAIL $leftover_pkg: postinst does not handle $leftover_file" >&2; exit 1; }
done <<'LEFTOVERS'
skillfish-base 00recommends.live-build
skillfishos-archive-keyring aetherium.key.binary.asc
LEFTOVERS
check skillfish-smu-oc_${VER}_all.deb ./opt/bc250_smu_oc/bc250_smu/api.py 'class'
check skillfish-smu-oc_${VER}_all.deb ./etc/systemd/system/bc250-smu-oc.service 'ExecCondition=/usr/local/bin/skillfish-is-bc250'
notcheck skillfish-smu-oc_${VER}_all.deb ./opt/bc250_smu_oc/bc250_apply.py 'sudo rm'
check skillfish-base_${VER}_all.deb ./usr/lib/udev/rules.d/60-skillfish-cpu-governor.rules 'skillfish-cpu-governor apply'
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-cpu-governor 'GOVERNOR='
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-snapshot-menu 'GRUB_BTRFS_DISABLE'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-freeze-check.sh unclean-shutdown
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-no-sleep 'AllowSuspend=no'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-no-sleep.service 'WantedBy=sysinit.target'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-heartbeat.service 'FailureAction=reboot-immediate'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-heartbeat.service 'product_name = "AMD BC-250"'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-panic.service 'product_name = "AMD BC-250"'
check skillfish-base_${VER}_all.deb          ./usr/local/lib/skillfish/panic.sysctl 'kernel.panic_on_oops = 1'
check skillfish-base_${VER}_all.deb          ./etc/modprobe.d/zz-skillfish-gpu-recovery.conf 'options amdgpu gpu_recovery=-1'
# Il rilevatore di blocchi decide guardando un marcatore che scrive LUI stesso
# allo spegnimento. Le due righe qui sotto sono quelle che lo rendono possibile:
# senza RemainAfterExit systemd non esegue mai ExecStop, il marcatore non viene
# scritto e ogni avvio denuncia un blocco che non c'e' stato.
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-freeze-check.service RemainAfterExit=yes
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-freeze-check.service 'ExecStop=/usr/local/bin/skillfish-freeze-check.sh shutdown'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-core-unlock     0x5A870
check skillfish-base_${VER}_all.deb          ./etc/modules-load.d/skillfish-ntsync.conf ntsync
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-fix-boot-extents sparse=never
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-clean-live-autologin '\[Autologin\]'
# Lo stesso script maschera anche il generatore di getty che live-config-systemd
# si lascia dietro: senza, l'errore compariva 32 volte per avvio su una BC-250
# installata. Il controllo serve perche' e' una riga sola, facile da perdere.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-clean-live-autologin live-config-getty-generator
# Il gancio DEVE chiamarsi 00-: e' l'unica cosa che lo fa girare prima di dkms.
check skillfish-base_${VER}_all.deb          ./etc/kernel/postinst.d/00-skillfish-nct6687 skillfish-fix-nct6687
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-fix-nct6687 'strscpy(valcp, val, sizeof(valcp))'
# Il rilevatore di snapshot va sospeso durante l'installazione: con snapshot
# gia' presenti sul bersaglio, grub-mkconfig muore con uscita 32 dentro il
# chroot, dove /dev/disk/by-uuid non c'e'. Segnalato da Cyryl Sochacki.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-grub-btrfs GRUB_BTRFS_DISABLE
# chattr +C su /games vale solo finche' e' vuota: il flag non converte i file
# gia' scritti. Se sparisce quella riga, i giochi finiscono in copy-on-write
# e nessuno se ne accorge, perche' tutto continua a funzionare - piano.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-games-subvolume 'chattr +C'
# Prendere "il primo uid >= 1000" durante l'installazione significa prendere
# l'utente della live, che poi viene cancellato: /games resta di un uid orfano.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-games-subvolume 'nessuna password: e. la live'
# La condizione e' quello che tiene la correzione fuori dal sistema installato:
# senza, si consegnerebbe a tutti un sistema senza blocco schermo.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-live-no-lock 'run/live/medium'
# Stessa ragione per il permesso degli snapshot: e' la condizione sulla live
# a tenerlo fuori dal sistema installato. Senza, si consegnerebbe a tutti un
# sistema in cui riportare indietro il sistema non chiede piu' niente.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-live-polkit 'run/live'
# Senza questo file umr non legge un registro e le CU restano 0/40. Si
# controlla proprio il registro che skillfish-cu scrive per instradarle:
# cosi' se un domani il sottoinsieme del database viene sfoltito troppo, la
# build si ferma qui invece di far scoprire il buco a chi installa.
check skillfish-tuner_${VER}_all.deb         ./usr/local/share/umr/database/ip/gc_10_1_0.reg 'SPI_PG_ENABLE_STATIC_WGP_MASK'
# La rete di sicurezza della taratura e' il segnaposto: senza, una taratura
# interrotta da una piantata lascerebbe applicata proprio la curva che ha appena
# steso la macchina. Se sparisce dal programma, la build si ferma qui.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-gpu-calibrate 'gpu-calibrazione-in-corso'
# idleTime=0 per powerdevil vuol dire SUBITO, non mai: con lo zero la live
# spegne lo schermo appena resta ferma. Il controllo pretende il valore lungo.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-live-no-lock 'idleTime=86400'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n.py 'def traduttore'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n.py '__main__'
check skillfish-base_${VER}_all.deb          ./usr/local/lib/skillfish/lang.sh 'SF_LANG'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/aiuto.py 'class Aiuto'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/palette.py 'def restyle'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/last_resort.py 'def install'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/ui/check-dark.svg '<svg'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/hwmon.py 'def scopri'
# La ventola. Il demone deve contenere i suoi freni: l'emergenza che non
# passa dalla curva, e il ripristino chiamato da ExecStopPost. Sono le due
# righe fra cui sta la differenza tra una ventola e una scheda cotta.
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand 'emergency'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand 'ripristina_da_fuori'
check skillfish-fan_${VER}_all.deb           ./etc/systemd/system/skillfish-fand.service 'ExecStopPost'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand-restore 'ventola-originale.txt'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand 'blocca_in_memoria'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fan-helper 'MINIMO_ASSOLUTO'
# La soglia decide se la spiegazione esce come bollicina o come riquadro:
# se sparisse, i testi lunghi del Tuner tornerebbero in una bollicina che si
# chiude al primo movimento del mouse.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/aiuto.py 'SOGLIA'
# ⚠️ Le tre applicazioni devono reggere l'assenza del modulo: base e le app
# sono pacchetti diversi. Senza il try, un aggiornamento a meta' spegnerebbe
# tre finestre invece di togliere tre pallini.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/ru.json 'Телеметрия'
# ⚠️ it.json NON serve alle app — per loro l'italiano sta nel codice, e i18n.py
# lo esclude apposta. Serve alle PAGINE WEB della dashboard, che leggono un
# dizionario e basta: senza, un utente italiano vedrebbe le categorie dell'Hub
# in inglese. Ed e' generato dai sorgenti, quindi se qualcuno lo cancella non
# se ne accorge nessuno: l'inglese e' anche il ripiego buono.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/it.json 'Giochi da tavolo'
# ⚠️ Tutte le lingue, sempre: e' una regola del progetto, e finora stava
# solo nella testa di chi scriveva. Qui la costruzione si ferma se anche
# una sola delle otto non ha le frasi dell'applicazione degli snapshot.
# Una traduzione che manca non da' nessun segno: l'app ripiega
# sull'inglese e sembra tutto a posto.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/de.json 'Jetzt einen Schnappschuss machen'
# e le frasi della manutenzione, che sono arrivate dopo
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/de.json 'Datenprüfung'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/fr.json 'Vérification des données'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pl.json 'Sprawdzenie danych'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/uk.json 'Перевірка даних'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/ru.json 'Проверка данных'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/es.json 'Comprobación de los datos'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pt.json 'Verificação dos dados'
# e l'italiano, che ora dice «snapshot» e non piu' «fotografie»
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/it.json 'Fai uno snapshot adesso'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/es.json 'Hacer una instantánea ahora'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/fr.json 'Prendre un instantané maintenant'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pl.json 'Zrób migawkę teraz'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pt.json 'Tirar um snapshot agora'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/ru.json 'Сделать снимок сейчас'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/uk.json 'Зробити знімок зараз'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-live-no-lock.service 'ConditionPathExists=/run/live/medium'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-live-no-lock.service 'Before=sddm.service'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-is-bc250        0x13fe
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-sshd-keygen.service ssh-keygen
check skillfish-base_${VER}_all.deb          ./etc/ssh/sshd_config.d/10-skillfish.conf PasswordAuthentication
check skillfish-base_${VER}_all.deb          ./etc/systemd/coredump.conf.d/10-skillfish.conf ExternalSizeMax
check skillfish-base_${VER}_all.deb          ./usr/lib/systemd/system/drkonqi-coredump-processor@.service.d/10-skillfish-no-desktop.conf ConditionPathExistsGlob
# I tre guasti trovati installando la 26.06.4 in macchina virtuale.
# 1. Il servizio degli snapshot deve decidere guardando il filesystem: se torna a
#    fidarsi del solo marcatore, la ISO se lo porta dietro dalla macchina di
#    build e nessuno ha piu' i punti di ripristino.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-firstboot-snapshots.sh 'btrfs subvolume show /.snapshots'
notcheck skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-firstboot-snapshots.service 'ConditionPathExists=!/var/lib/skillfish/.snapshots-setup-done'
# 2. Il Wake-on-LAN non deve stare dentro la unit: systemd si mangia \K e \S.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-wol-arm 'Supports Wake-on'
check    skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-wol.service '/usr/local/bin/skillfish-wol-arm'
notcheck skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-wol.service 'grep -oP'
# 9. Lo sblocco degli otto core deve chiedere il riavvio SENZA restare in attesa:
#    con `systemctl reboot` e basta, il servizio aspetta systemd e systemd aspetta
#    il servizio — 90 secondi di stallo per avvio, misurati, e un riavvio sporco
#    che non conservava la maschera (quindi due giri invece di uno).
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-core-unlock 'systemctl --no-block reboot'
# Le guardie che impediscono alla scheda di riavviarsi durante l'installazione
# (issue #31). Senza queste tre righe basta una modifica distratta per
# rimettere in circolo il difetto piu' grave che abbiamo avuto: una ISO che non
# si riesce a installare su hardware vero.
check    skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-core-unlock.service 'ConditionKernelCommandLine=!boot=live'
check    skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-core-unlock.service 'ConditionPathExists=/etc/skillfish/core-unlock.abilitato'
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-core-unlock 'core-unlock.abilitato'
# E l'interruttore nel Tuner, che e' l'unico modo che ha l'utente di accenderlo.
notcheck skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-core-unlock 'os.system("systemctl reboot")'
# 7. Il menu di ripristino non deve dipendere da grub-btrfsd, che non lo aggiorna.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-snapshot-menu 'grub-mkconfig'
check    skillfish-base_${VER}_all.deb ./etc/apt/apt.conf.d/99-skillfish-snapshots 'DPkg::Post-Invoke'
# 8. Il ripristino permanente: deve spostare anche il sottovolume .snapshots,
#    altrimenti si torna indietro buttando via tutta la cronologia.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'btrfs subvolume snapshot'
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'mv "$DAPARTE/.snapshots"'
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'annulla|--undo)'
# 4. Lo spegnimento della dashboard non deve stare dentro la unit: il pkill
#    trovava la propria shell e si ammazzava, lasciando il servizio in failed.
check    skillfish-dashboard_${VER}_all.deb ./usr/local/bin/skillfish-dashboard-stop 'ttyd -i lo'
# Il terminale rispondeva 404 perche' il ttyd del pacchetto Debian teneva la
# porta senza -b /terminal. Il postinst lo deve mascherare: se questa riga
# sparisce, il guasto torna e nessuno lo collega alla causa.
grep -q 'mask ttyd.service' "$OUT/skillfish-dashboard/DEBIAN/postinst" \
  && echo "OK  postinst della dashboard: ttyd.service mascherato" \
  || { echo "FATAL: il postinst non maschera ttyd.service" >&2; exit 1; }
check    skillfish-dashboard_${VER}_all.deb ./etc/systemd/system/skillfish-dashboard.service 'ExecStopPost=/usr/local/bin/skillfish-dashboard-stop'
notcheck skillfish-dashboard_${VER}_all.deb ./etc/systemd/system/skillfish-dashboard.service 'ExecStopPost=/bin/sh'
# la pagina della ventola, e che parli col demone e non col PWM
check skillfish-dashboard_${VER}_all.deb  ./usr/share/skillfish/dashboard/ventola.html '/api/ventola'
check skillfish-dashboard_${VER}_all.deb  ./usr/local/bin/skillfish-dashboardd 'ventola_demone'
# 5. La tabella ACPI della BC-250 va TOLTA sulle macchine che non lo sono, non
#    solo "non attivata": l'immagine se la porta dietro gia' attiva.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-acpi-pstates '  auto)'
# 6. Categorie dei menu: una sola categoria principale, o la voce compare piu' volte.
notcheck skillfish-dashboard_${VER}_all.deb ./usr/share/applications/os.skillfish.remote-manager.desktop 'Categories=System;Settings;Network'
# 3. La guardia hardware deve coprire anche bc250-smu-oc, l'ottavo servizio.
#    Sta nel postinst, che vive nell'archivio di controllo e non in quello dei
#    dati: --fsys-tarfile non lo vedrebbe, serve `dpkg-deb -I`.
if dpkg-deb -I "$OUT/out/skillfish-base_${VER}_all.deb" postinst 2>/dev/null | grep -q 'bc250-smu-oc'; then
  echo "OK  skillfish-base: la guardia hardware copre anche bc250-smu-oc"
else
  echo "FAIL skillfish-base: bc250-smu-oc non e' nell'elenco della guardia hardware" >&2; exit 1
fi
check skillfish-console_${VER}_all.deb       ./opt/skillfish/steam-bin/steamos-session-select flatpak-spawn
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-gaming-mode    /usr/games
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-gaming-mode    skillfish-console-native
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-console-native steamlinuxruntime
# Spegni / Riavvia / Sospendi dal menu di Steam nella console: Steam chiama
# logind dal sandbox, e senza il permesso resta uno schermo vuoto a macchina
# accesa. I permessi della console stanno in skillfish-console-permessi, che
# deve girare sia dal postinst sia al primo avvio (la pulizia dell'immagine
# toglie le righe filesystems=).
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-console-permessi 'system-talk-name=org.freedesktop.login1'
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-console-permessi '/opt/skillfish/steam-bin:ro'
if dpkg-deb -I "$OUT/out/skillfish-console_${VER}_all.deb" postinst 2>/dev/null | grep -q 'skillfish-console-permessi'; then
  echo "OK  skillfish-console: il postinst applica i permessi della console"
else
  echo "FAIL skillfish-console: il postinst non chiama skillfish-console-permessi" >&2; exit 1
fi
check skillfish-primo-avvio_${VER}_all.deb     ./usr/local/bin/skillfish-giochi-cartella 'skillfish-console-permessi'
# e che il primo avvio AGGIUNGA agli override invece di riscriverli: riscritti,
# cancellavano i permessi messi dagli altri pacchetti.
notcheck skillfish-primo-avvio_${VER}_all.deb  ./usr/local/bin/skillfish-giochi-cartella '> "/var/lib/flatpak/overrides'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd     "SkillFish Remote"
# Il motore AI non deve piu' puntare a /root: nell'immagine non esiste, e il
# risultato era che su un'installazione fresca non partiva per nessuno.
# ⚠️ Si guarda il CODICE, non i commenti: lo script SPIEGA il vecchio difetto e
#    quindi la stringa /root compare, giustamente, in un commento.
dpkg-deb --fsys-tarfile "$OUT/out/skillfish-ai-panel_${VER}_all.deb"   | tar -xO ./usr/local/bin/skillfish-unsloth 2>/dev/null   | grep -vE '^[[:space:]]*#' | grep -qE '/root/\.unsloth|HOME=/root'   && { echo "FATAL: skillfish-unsloth punta ancora a /root nel codice" >&2; exit 1; }   || echo "OK  skillfish-unsloth: il codice non punta piu' a /root"
check    skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-unsloth '127.0.0.1'
dpkg-deb --control "$OUT/out/skillfish-ai-panel_${VER}_all.deb" "$OUT/.ctrl-ai" >/dev/null 2>&1
grep -q 'systemctl enable skillfish-unsloth' "$OUT/.ctrl-ai/postinst" \
  && echo "OK  skillfish-ai-panel: the postinst enables skillfish-unsloth.service" \
  || { echo "FATAL: the postinst does not enable skillfish-unsloth.service" >&2; exit 1; }
grep -q 'exit 0' "$OUT/../sfx-src/system/usr/local/bin/skillfish-unsloth" 2>/dev/null || true
rm -rf "$OUT/.ctrl-ai"
check    skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-unsloth-update 'install.unsloth.ai'
check    skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-unsloth-update 'Desktop/unsloth-studio.desktop'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-hub-catalog    AppStream
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/hub.html "SkillFishOS Hub"
# La dashboard web dev'essere in quattro lingue: il dizionario condiviso c'e', e
# le pagine lo agganciano. Senza i18n.js le tre pagine che non caricano app.js
# resterebbero in inglese fisso.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/i18n.js  'uk:'
# Il dizionario condiviso arriva alle pagine dalla rotta /api/i18n del server, e
# sfC() e' la funzione che lo consulta. Se salta uno dei due, le categorie
# dell'Hub restano in inglese in tutte le lingue — senza errori a video.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/i18n.js  'function sfC'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd      '/api/i18n'
# Le tabelle delle categorie devono portare i nomi INGLESI: sono le chiavi del
# dizionario condiviso. Se qualcuno ci rimette l'italiano, la traduzione non
# aggancia piu' niente.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/hub.html  '"Word processors"'
# La tendina delle lingue e la favicon: se saltano, la pagina funziona lo
# stesso e nessuno se ne accorge — una fila di nove bottoni e un'icona vuota
# non sono un errore, sono solo brutte.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/index.html '<details class="langmenu"'
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/tuner.html data-i18n
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/app.js   'pl:'
# app.js NON deve contenere S("...": la funzione di traduzione si chiama T().
# I miei script ne avevano scritte 52, ReferenceError alla prima scheda e
# dashboard con la pagina vuota. `node --check` non lo vede: e' sintassi valida.
notcheck skillfish-dashboard_${VER}_all.deb  ./usr/share/skillfish/dashboard/app.js   'S("'
# Il HUD: il lanciatore deve esserci E deve contenere il controllo
# sull'hardware, altrimenti partirebbe su PC dove la finestra collassa a 15x15.
# Il HUD non si tira piu' indietro fuori dalla BC-250: genera la configurazione
# dai sensori che la macchina espone. Qui si controlla che i due pezzi di quel
# meccanismo ci siano davvero nel pacchetto - senza il generatore, skillfish-hud
# ripiegherebbe sulla configurazione di /etc/skel, cablata sulla scheda, e su un
# PC qualunque conky tornerebbe a rimpicciolirsi fino a sparire.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud            skillfish-hud-config
# e il pezzo che disegna le barre: la configurazione lo chiama per nome, quindi
# deve esserci, ed e' l'unico posto dove il numero di thread viene deciso.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-cpubars    cpubar
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     skillfish-hud-cpubars
# e che i ripieghi generici dei sensori non vengano persi in una riscrittura
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-val        cpu_temp_generico
# Il payload che va nella SMU, e l'indirizzo a cui punta la coda 3: se il
# binario e patcher.py si separano, la coda salta in mezzo a una costante.
check skillfish-gddr6_${VER}_all.deb         ./usr/lib/skillfish/gddr6/patcher.py    0x3AACC
check skillfish-gddr6_${VER}_all.deb         ./usr/local/bin/skillfish-gddr6-helper  systemd-run
# I sensori della scheda madre: lo script E l'unita' che lo fa partire.
# Questo file e' rimasto per mesi nel repository senza essere in nessun
# pacchetto e senza che lo lanciasse nessuno, e non se n'e' accorto nessuno
# perche' un file fuori da ogni elenco non manca a nessuno. Ora manca qui.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-sensori        modprobe
# Il configuratore del HUD e il generatore devono restare d'accordo: le
# chiavi dei blocchi sono le stesse scritte nelle preferenze, e se una delle
# due parti le rinomina l'ordine salvato non viene piu' capito — in silenzio.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-editor     'ORDINE_PREDEFINITO'
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     'ORDINE_PREDEFINITO'
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     'if_existing /sys/class/bluetooth/hci0'
# e che il generatore non esegua una voce inventata nel file delle preferenze
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     'type "b_\$voce"'
check skillfish-tuner_${VER}_all.deb         ./etc/systemd/system/skillfish-sensori.service  ExecStart=/usr/local/bin/skillfish-sensori
# L'autostart deve chiamare il percorso assoluto: con "sh -c" e le virgolette,
# KDE lo converte in servizio systemd e $HOME resta letterale.
check skillfish-base_${VER}_all.deb          ./etc/skel/.config/autostart/skillfish-conky.desktop "Exec=/usr/local/bin/skillfish-hud"
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-info           fastfetch
check skillfish-base_${VER}_all.deb          ./etc/skel/.config/autostart/blueman.desktop 'Hidden=true'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-kde-firstrun.sh 'blueman'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-steam-overlay-fix 'steamrt'
check skillfish-base_${VER}_all.deb          ./usr/lib/systemd/user/skillfish-steam-overlay-fix.path 'steamoverlayvulkanlayer.so'
grep -q -- 'sf_enable --user skillfish-steam-overlay-fix' "$OUT/skillfish-base/DEBIAN/postinst" \
  || { echo "FAIL skillfish-base: the postinst does not enable the Steam overlay fix" >&2; exit 1; }
# L'icona dell'Hub: che sia davvero un'immagine e non un file vuoto.
check skillfish-hub_${VER}_all.deb           ./usr/share/icons/hicolor/scalable/apps/skillfish-hub.svg "svg"
# Gli emulatori: il repository giusto e' emudeck-electron, non dragoonDorise —
# quest'ultimo non ha allegati nelle release e lo scaricamento fallirebbe.
check skillfish-emulators_${VER}_all.deb     ./usr/local/share/skillfish/install-emudeck.sh   emudeck-electron
check skillfish-emulators_${VER}_all.deb     ./usr/local/share/skillfish/install-emulators.sh flathub
# I due pacchetti rientrati oggi nella catena automatica: erano fermi a 26.06
# perche' uno stava nel vecchio script e l'altro in nessuno.
check skillfish-iso-mount_${VER}_all.deb    ./usr/local/bin/skillfish-iso-mount              udisks
# Si cerca il TESTO polacco, non la chiave "Comment[pl]": quella passa a grep
# come espressione regolare, dove [pl] vale "un carattere fra p e l" e non
# combacia mai. Cercare la traduzione vera verifica anche di piu'.
check skillfish-menu_${VER}_all.deb         ./usr/share/desktop-directories/skillfishos.directory "Narzędzia SkillFishOS"
# Le tre cose che, se saltano, non si vedono finche' non serve il ripristino:
# l'applicazione senza la voce di menu, la voce fuori dal nostro gruppo, e
# soprattutto la regola polkit senza la quale l'elenco chiede la password a
# ogni apertura (o peggio, la cancellazione non la chiede piu').
check skillfish-snapshots_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.snapshots.policy '<allow_active>yes</allow_active>'
check skillfish-snapshots_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.snapshots.policy 'auth_admin_keep'
# L'aiutante NON deve accettare un numero qualunque: lo snapshot 0 e' il
# sistema in funzione, e cancellarlo non ha senso.
# L'aiutante parla inglese con un'etichetta davanti: e' la finestra a
# tradurre. Si controlla l'ETICHETTA, che e' cio' che l'applicazione
# riconosce; il testo inglese puo' cambiare senza rompere la costruzione.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots-helper 'ERR:zero'
# E il programma di sola lettura non deve accettare argomenti: e' quello che
# gira senza password.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots-read 'ERR:argomenti'
# Il drop-in DEVE chiamarsi zz-...: systemd legge i drop-in in ordine
# alfabetico, e questo deve venire dopo schedule.conf, che btrfsmaintenance
# rigenera con la sola periodicita'. Rinominarlo vorrebbe dire che l'ora
# scelta non ha piu' effetto, e nessuno se ne accorgerebbe.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-btrfs-manutenzione 'zz-skillfish.conf'
# Il refresh dei timer lo chiamiamo NOI: il .path che dovrebbe farlo e'
# spento, e senza questa riga la configurazione cambierebbe a vuoto.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-btrfs-manutenzione 'btrfsmaintenance-refresh-cron.sh'
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots-read 'skillfish-btrfs-manutenzione stato'
# Le spiegazioni stanno dietro a un «?», non nella pagina: e' lo standard
# delle applicazioni nuove (come su PrintFlow). Se qualcuno rimettesse i
# paragrafi nella finestra, questo controllo non se ne accorgerebbe, ma
# almeno il pallino deve esserci.
# Nella barra deve esserci il NOSTRO Hub. Il collegamento a Discover era rimasto
# solo nello skel, quindi non si vedeva sulla board — dove il pannello era gia'
# stato sistemato a mano — ma lo ereditava chiunque installasse da ISO.
check skillfish-theme_${VER}_all.deb         ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc os.skillfish.hub.desktop
# L'ICONA DEL MENU VA PER PERCORSO, E IL FILE DEVE ESSERE NEL TEMA.
# Qui c'era scritto il contrario — «va per nome, un percorso assoluto lascia il
# pulsante vuoto» — e il 22/08 la prova sulla scheda ha detto un'altra cosa:
# col NOME il pannello disegna l'icona piu' piccola delle altre e slavata,
# perche' la tratta come icona di tema (margini e ricolorazione); col PERCORSO
# esce identica a com'era. Il pulsante vuoto di allora si spiega col file
# puntato che non era dentro a nessun pacchetto: adesso il percorso punta al
# tema, che quel file lo installa, e la riga sotto lo verifica.
# ⚠️ Non e' piu' «skillfish-tuner»: quello era un nome di applicazione con
# dentro il logo, e il giorno in cui il Tuner ha avuto la sua icona il menu si
# e' ritrovato i cursori.
check skillfish-theme_${VER}_all.deb         ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc '^icon=skillfish-menu-button$'
# ...e l'icona con quel nome deve stare DENTRO al nostro tema. Se manca, KDE
# taglia dopo il trattino, trova "skillfish" nel tema e disegna il pesce
# stilizzato al posto di quello di ottone, senza dire niente a nessuno.
deve_esserci "$OUT/skillfish-theme/usr/share/icons/SkillFishSteampunk/256x256/apps/skillfish-tuner.png" "skillfish-theme: l icona del Tuner e dentro al tema"
# Both spellings of every emulator icon must be in the package: the repository
# only carries the lowercase one, the capitalised one is made at build time.
for n in $EMU_ICON_ALIASES; do
  lc=$(printf '%s' "$n" | tr '[:upper:]' '[:lower:]')
  for f in "$n" "$lc"; do
    deve_esserci "$OUT/skillfish-theme/usr/share/icons/SkillFishSteampunk/scalable/apps/$f.svg" "skillfish-theme: emulator icon $f.svg"
  done
done
# La schermata di accesso non deve piu' dire "Accedi" a un polacco: si controlla
# che il testo passi dalla funzione di traduzione e non sia piu' una costante.
check skillfish-theme_${VER}_all.deb         ./usr/share/sddm/themes/skillfish-brass/Main.qml "root.tr(root.txtLogin)"
# I diacritici polacchi nei preset: "Wydajnosc" non esiste, si scrive
# "Wydajnosc" con la n accentata. Senza questo controllo tornerebbero a perdersi.
check skillfish-tuner_${VER}_all.deb         ./usr/share/skillfish/tuner-presets.json "Wydajność"
check skillfish-theme_${VER}_all.deb         ./usr/share/icons/SkillFishSteampunk/index.theme        SkillFish
check skillfish-theme_${VER}_all.deb ./usr/share/icons/SkillFishAbyss/index.theme "Inherits=breeze-dark,hicolor"
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.abyss/contents/defaults ColorScheme=SkillFishAbyss
check skillfish-theme_${VER}_all.deb ./usr/share/wallpapers/SkillFishAbyss/metadata.json SkillFishAbyss
check skillfish-theme_${VER}_all.deb ./etc/xdg/plasma-workspace/env/skillfish-qt-style.sh QT_STYLE_OVERRIDE
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.steampunk/contents/previews/preview.png PNG
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.abyss/contents/previews/preview.png PNG
check skillfish-theme_${VER}_all.deb ./usr/local/bin/skillfish-theme take_along
check skillfish-theme_${VER}_all.deb ./etc/xdg/autostart/skillfish-theme-sync.desktop "skillfish-theme --sync"
# guard: the icon must paint with its OWN gradient — a dangling cross-icon ref
# renders as an empty frame on qt6-svg >= 6.10.2-9 (see fix-icon-gradient-refs.py)
check skillfish-theme_${VER}_all.deb ./usr/share/icons/SkillFishSteampunk/scalable/actions/document-open.svg document_open_copper
check skillfish-theme_${VER}_all.deb ./usr/share/wallpapers/SkillFishOS/metadata.json SkillFishOS
check skillfish-theme_${VER}_all.deb ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc usr/share/wallpapers/SkillFishOS
check skillfish-theme_${VER}_all.deb ./usr/local/bin/skillfish-first-login-wallpaper plasma-apply-wallpaperimage
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.steampunk/contents/defaults usr/share/wallpapers/SkillFishOS

# Le applicazioni con la finestra: si controlla che si APRANO, non solo che
# compilino. E' il controllo che mancava quando il pannello AI e' uscito rotto.
avvia apps/fan/skillfish-fan
avvia apps/hud/skillfish-hud-editor

# ⚠️ Ogni finestra deve dire a KDE qual e' il suo file .desktop, o la barra
# delle applicazioni scrive «python3» e perde anche l'icona. Sette app su otto
# lo facevano gia': la ottava se n'e' accorta solo passandoci sopra col mouse.
# ⚠️ apps/monitor/skillfish-monitor non e' piu' in questo elenco perche' non
# esiste piu': dal 26.09 il Monitor e' una pagina del Control Center, il .deb
# installa un lanciatore, e quel sorgente era rimasto indietro a farsi
# migliorare da chi non sapeva che nessuno lo installa.
for _app in apps/fan/skillfish-fan apps/hud/skillfish-hud-editor \
            apps/hub/skillfish-hub \
            apps/snapshots/skillfish-snapshots apps/ai-panel/skillfish-ai-panel \
            apps/kernel-manager/skillfish-kernel-manager \
            apps/dashboard/skillfish-remote-manager; do
  if grep -q 'setDesktopFileName' "$_app"; then
    echo "OK  dice il suo .desktop: $_app"
  else
    echo "FAIL $_app non chiama setDesktopFileName: nella barra si chiamera' python3" >&2
    exit 1
  fi
done

avvia apps/fan/skillfish-fand
avvia apps/fan/skillfish-fan-helper
avvia apps/ai-panel/skillfish-ai-panel
avvia apps/snapshots/skillfish-snapshots
avvia apps/kernel-manager/skillfish-kernel-manager


# LE ICONE DELLE APPLICAZIONI.
# Ogni applicazione ha la sua: fino al 21/08 AI, Tuner e Info mostravano lo
# stesso identico file e nel menu non si distinguevano. Qui si verifica sia
# che il disegno viaggi dentro al pacchetto, sia che il .desktop lo chiami
# PER NOME — col percorso di un PNG il tema non puo' sostituirlo e KDE non
# puo' scegliere la misura.
check skillfish-monitor_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-monitor.svg "<svg"
check skillfish-tuner_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-tuner.svg "<svg"
check skillfish-fan_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-fan.svg "<svg"
check skillfish-tuner_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-hud.svg "<svg"
check skillfish-tuner_${VER}_all.deb ./usr/share/applications/os.skillfish.hud.desktop "Icon=skillfish-hud"
check skillfish-kernel-manager_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-kernel.svg "<svg"
check skillfish-dashboard_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-remote.svg "<svg"
check skillfish-dashboard_${VER}_all.deb ./usr/share/applications/os.skillfish.remote-manager.desktop "Icon=skillfish-remote"
check skillfish-snapshots_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-snapshots.svg "<svg"
check skillfish-ai-panel_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-ai.svg "<svg"
check skillfish-base_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-info.svg "<svg"
check skillfish-base_${VER}_all.deb ./usr/share/applications/skillfish-info.desktop "Icon=skillfish-info"
check skillfish-emulators_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-emudeck.svg "<svg"
check skillfish-emulators_${VER}_all.deb ./usr/share/applications/os.skillfish.emudeck.desktop "Icon=skillfish-emudeck"
check skillfish-emulators_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-emulators.svg "<svg"
check skillfish-emulators_${VER}_all.deb ./usr/share/applications/os.skillfish.emulators.desktop "Icon=skillfish-emulators"


# L'HUB SENZA DISCOVER.
# ⚠️ La transazione deve partire STACCATA (systemd-run): se torna a essere un
# processo figlio della finestra, il primo aggiornamento che sostituisce le Qt
# la uccide a meta' e lascia dpkg da riparare a mano.
check skillfish-hub_${VER}_all.deb ./usr/local/lib/skillfish/hub-comune.sh "systemd-run"
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-helper "tx-start"
# Il firmware c'e', e NON viene portato via da «Aggiorna tutto».
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-helper "fw-list"
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub "def firmware"
# L'avviso e i suoi due timer.
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-notify "notify-send"
check skillfish-hub_${VER}_all.deb ./etc/systemd/system/skillfish-hub-refresh.timer "OnCalendar=hourly"
check skillfish-hub_${VER}_all.deb ./usr/lib/systemd/user/skillfish-hub-notify.timer "OnUnitActiveSec"
check skillfish-hub_${VER}_all.deb ./usr/lib/systemd/user/skillfish-hub-notify.service "ConditionUser=!@system"


# IL CONFIGURATORE DEL HUD, ANCHE DAL WEB.
# ⚠️ La finestra e la pagina devono dire la STESSA cosa su quali voci la
# macchina puo' dare: la logica sta in hud_dati.py e le due strade la
# importano. Se qualcuno ne rimettesse una copia dentro all'applicazione,
# al primo sensore nuovo le due direbbero cose diverse.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/hud_dati.py 'def disponibili'
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-editor 'import hud_dati'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd 'import hud_dati'
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/hud.html 'api/hud/conf'
# ⚠️ Il HUD e' dell'utente del desktop: il demone gira da root e se scrivesse
# nella home di root non cambierebbe niente sullo schermo di nessuno.
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd 'def hud_utente'

# L'HUB APRE I FILE CHE APRIVA DISCOVER.
# .deb, .flatpakref, .flatpakrepo e i link appstream:// e apt://. Senza
# queste tre righe si puo' togliere Discover e scoprire dopo che il doppio
# clic su un pacchetto scaricato non apre piu' niente.
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub "def bersaglio"
check skillfish-hub_${VER}_all.deb ./usr/share/applications/os.skillfish.hub.desktop 'application/vnd.flatpak.ref'
# ⚠️ L'helper gira da root: ogni percorso che arriva da fuori si controlla.
check skillfish-hub_${VER}_all.deb ./usr/local/lib/skillfish/hub-comune.sh 'percorso_sicuro'

# IL PULSANTE DEL MENU.
# ⚠️ Il pesce del pannello sta nel tema col nome del logo, e il pannello lo
# chiede per PERCORSO: col nome Plasma lo ricolora e lo rimpicciolisce.
# Prima stava in un file chiamato «skillfish-tuner» — un nome di
# applicazione con dentro il logo — e il giorno in cui il Tuner ha avuto la
# sua icona il menu si e' ritrovato i cursori.
deve_esserci "$OUT/skillfish-theme/usr/share/icons/SkillFishSteampunk/256x256/apps/skillfish-menu-button.png" "skillfish-theme: il pesce del pannello"
check skillfish-theme_${VER}_all.deb ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc 'customButtonImage=skillfish-menu-button$'
check skillfish-theme_${VER}_all.deb ./usr/local/bin/skillfish-menu-icon-fix 'org.kde.plasma.kickoff'


# LE ICONE DEI PACCHETTI DI SERVIZIO.
# ⚠️ Il nome del file DEVE essere il nome del pacchetto: l'Hub cerca
# quello, esatto, e una lettera sbagliata riporta il riquadro grigio
# senza dire niente a nessuno.
check skillfish-base_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-base.svg '<svg'
check skillfish-console_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-console.svg '<svg'
check skillfish-iso-mount_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-iso-mount.svg '<svg'
check skillfish-menu_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-menu.svg '<svg'
check skillfish-theme_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-theme.svg '<svg'
check skillfishos-archive-keyring_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfishos-archive-keyring.svg '<svg'


# ⚠️ IL TUNER DEVE CHIEDERE LA PASSWORD.
# Fino al 22/08 la sua politica diceva <allow_any>yes</allow_any>: l'helper
# che cambia frequenze e tensioni partiva senza autenticazione, anche da una
# sessione remota. Se qualcuno rimette 'yes', questa riga lo ferma.
check skillfish-tuner_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.tuner.policy '<allow_active>auth_admin_keep</allow_active>'
notcheck skillfish-tuner_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.tuner.policy '<allow_any>yes</allow_any>'


check skillfish-hub_${VER}_all.deb ./etc/apt/preferences.d/skillfish-no-discover.pref 'Pin-Priority: -1'
dpkg-deb -f "$OUT/out/skillfish-hub_${VER}_all.deb" Conflicts | grep -qx 'plasma-discover'   && echo "OK  skillfish-hub: Conflicts plasma-discover"   || { echo "FAIL skillfish-hub: the Conflicts on plasma-discover is gone" >&2; exit 1; }


# LE DUE PORTE DELL'HUB.
# ⚠️ La differenza fra le due regole vive nel fatto che l'helper comodo NON
# sappia fare le azioni dell'altro. Se qualcuno gli aggiunge «deb», la
# password una volta per sessione varrebbe anche per un pacchetto che
# nessuno ha firmato, e la divisione non servirebbe piu' a niente.
check skillfish-hub_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.hub.policy 'os.skillfish.hub.local'
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-local 'flatpakbundle'
notcheck skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-helper 'flatpakbundle'
check skillfish-hub_${VER}_all.deb ./usr/local/lib/skillfish/hub-comune.sh 'systemd-run'

# THE CONTROL CENTER. The helper must ask for the password like the Tuner did,
# the trial must exist (a curve applied without one hangs boards), and the
# system Mesa must be switched through skillfish-mesa and not by the helper
# itself: two implementations of that would sooner or later disagree about what
# is installed.
check skillfish-control-center_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.control-center.policy '<allow_active>auth_admin_keep</allow_active>'
check skillfish-audio-dolby_${VER}_all.deb ./usr/local/share/wireplumber/scripts/monitors/alsa.lua 'bc250'
notcheck skillfish-control-center_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.control-center.policy '<allow_any>yes</allow_any>'
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-cc-helper 'gov-prova'
# FreeFG: the pinned release with its hash, and the command the page and the terminal use
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/sfcc/freefg.py 'SHA256 = "6fa3a44d'
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-freefg 'freefg.main'
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/sfcc/protonfix.py 'def make_copy'
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/proton-fix/GE-Proton11-19.tar.xz 7zXZ
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/proton-fix/GE-Proton11-20.tar.xz 7zXZ
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-cc-helper 'reset-failed'
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-cc-helper '/usr/bin/skillfish-mesa'
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/sfcc/pagine/tuner.py 'ProvaCurva'
check skillfish-control-center_${VER}_all.deb ./usr/share/applications/os.skillfish.control-center.desktop 'StartupWMClass=os.skillfish.control-center'
check skillfish-control-center_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-control-center.svg '<svg'
# the old commands still work: they open the right section
check skillfish-tuner_${VER}_all.deb ./usr/local/bin/skillfish-tuner 'pagina tuner'
check skillfish-fan_${VER}_all.deb ./usr/local/bin/skillfish-fan 'pagina ventola'
check skillfish-monitor_${VER}_all.deb ./usr/local/bin/skillfish-monitor 'pagina monitor'
check skillfish-kernel-manager_${VER}_all.deb ./usr/local/bin/skillfish-kernel-manager 'pagina kernel'
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots 'pagina snapshots'
check skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-ai-panel 'pagina ai'

echo "
ALL DEBS VERIFIED"
