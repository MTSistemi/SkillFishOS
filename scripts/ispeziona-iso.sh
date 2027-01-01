#!/bin/bash
# Opens the ISO and checks that today's fixes are INSIDE the image.
# The build script checks size, kernel and the absence of /root files; this one
# looks at the real content of the filesystem the user ends up with.
set -u
ISO=${1:?serve il percorso della ISO}
M=/mnt/ispez-iso
S=/mnt/ispez-squash
PASS=0; FAIL=0
ok() { printf '  \033[32mOK\033[0m   %s\n' "$1"; PASS=$((PASS+1)); }
ko() { printf '  \033[31mNO\033[0m   %s\n' "$1"; FAIL=$((FAIL+1)); }

umount "$S" 2>/dev/null; umount "$M" 2>/dev/null
mkdir -p "$M" "$S"
mount -o loop,ro "$ISO" "$M" || exit 1
mount -o loop,ro "$M/live/filesystem.squashfs" "$S" || { umount "$M"; exit 1; }

echo "=== identita' ==="
grep -m1 PRETTY_NAME "$S/etc/os-release" | sed 's/^/  /'

echo
echo "=== le correzioni di oggi ==="
q=$S/usr/share/sddm/themes/skillfish-brass/Main.qml
grep -q 'root.tr(root.txtLogin)' "$q" 2>/dev/null \
  && ok "SDDM: il testo di accesso passa dalla traduzione" || ko "SDDM: ancora cablato"
for l in it pl uk; do
  grep -q "\"$l\":" "$q" 2>/dev/null && ok "SDDM: lingua $l" || ko "SDDM: manca $l"
done

grep -q 'os.skillfish.hub.desktop' "$S/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc" 2>/dev/null \
  && ok "barra: c'e' il nostro Hub" || ko "barra: manca l'Hub"
grep -q 'discover' "$S/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc" 2>/dev/null \
  && ko "barra: c'e' ANCORA Discover" || ok "barra: nessun Discover"

[ -x "$S/usr/local/bin/skillfish-hud" ] && ok "HUD: lanciatore presente" || ko "HUD: lanciatore assente"
grep -q 'skillfish-is-bc250' "$S/usr/local/bin/skillfish-hud" 2>/dev/null \
  && ok "HUD: protetto fuori dalla BC-250" || ko "HUD: senza guardia hardware"
grep -q '^Exec=/usr/local/bin/skillfish-hud' "$S/etc/skel/.config/autostart/skillfish-conky.desktop" 2>/dev/null \
  && ok "HUD: autostart con percorso assoluto" || ko "HUD: autostart sbagliato"

[ -e "$S/usr/share/icons/SkillFishSteampunk/icon-theme.cache" ] \
  && ko "tema: c'e' la icon-theme.cache (icone della barra vuote!)" \
  || ok "tema: nessuna icon-theme.cache"
[ -f "$S/usr/share/icons/SkillFishSteampunk/scalable/apps/skillfish-hub.svg" ] \
  && ok "icona Hub steampunk presente" || ko "icona Hub steampunk assente"

for f in install-emudeck.sh install-emulators.sh; do
  [ -x "$S/usr/local/share/skillfish/$f" ] && ok "emulatori: $f" || ko "emulatori: manca $f"
done
grep -q 'emudeck-electron' "$S/usr/local/share/skillfish/install-emudeck.sh" 2>/dev/null \
  && ok "emulatori: repository corretto" || ko "emulatori: repository sbagliato"

# THE WEB DASHBOARD INSIDE THE IMAGE.
# Two ISOs carried it BROKEN: the translation scripts had written S("chiave")
# where the function is called T(), hence a ReferenceError on the first tab and
# an empty page. It is syntactically valid, so node --check did not see it and
# I had written "JavaScript valido".
D="$S/usr/share/skillfish/dashboard"
if [ -f "$D/app.js" ]; then
    n=$(grep -cF 'S("' "$D/app.js" 2>/dev/null || true)
    [ "${n:-0}" = "0" ] && ok "dashboard: nessuna chiamata a S() (si chiama T)" \
                        || ko "dashboard: $n chiamate a S() — la pagina restera' VUOTA"
    grep -qF 'pl:' "$D/app.js" && ok "dashboard: app.js tradotto" \
                               || ko "dashboard: app.js senza polacco"
    [ -f "$D/i18n.js" ] && ok "dashboard: i18n.js presente" \
                        || ko "dashboard: i18n.js ASSENTE (404 sulle tre pagine)"
    grep -qF 'data-i18n' "$D/tuner.html" 2>/dev/null \
        && ok "dashboard: tuner.html agganciato al dizionario" \
        || ko "dashboard: tuner.html non tradotto"
else
    ko "dashboard: app.js non trovato nell'immagine"
fi

grep -q 'Wydajność' "$S/usr/share/skillfish/tuner-presets.json" 2>/dev/null \
  && ok "preset: diacritici polacchi" || ko "preset: diacritici persi"

grep -q 'fastfetch' "$S/usr/local/bin/skillfish-info" 2>/dev/null \
  && ok "skillfish-info presente" || ko "skillfish-info assente"

# THE CALAMARES SLIDESHOW, INSIDE THE IMAGE.
# This very check was missing, and it cost two ISOs. I was verifying show.qml on
# the board, but eggs REGENERATES the branding at every produce, taking it from
# its own addons: the image got its Italian version, and a Polish install showed
# the interface in Polish and the slides in Italian.
BR=$(grep -m1 '^branding:' "$S/etc/calamares/settings.conf" | cut -d: -f2 | tr -d ' ')
Q="$S/etc/calamares/branding/$BR/show.qml"
if [ -f "$Q" ] && grep -q 'Qt.locale()' "$Q"; then
  ok "presentazione Calamares multilingua (branding $BR)"
  for l in it pl uk en; do
    grep -q "\"$l\":" "$Q" && ok "  presentazione: $l" || ko "  presentazione: manca $l"
  done
else
  ko "presentazione Calamares A LINGUA FISSA: eggs l'ha rigenerata dai suoi addon"
fi

echo
echo "=== servizi della BC-250: guardia hardware ==="
# The list is explicit, named one by one. The loop used to fish with
# skillfish-*.service and cyan-*.service, so bc250-smu-oc.service was not even
# looked at: the check said "tutti i 7 servizi protetti" while the eighth
# started on every non-BC-250 PC and died with a python traceback.
# A check that does not know what it is missing is not a check.
BC250_UNITS="cyan-skillfish-governor.service skillfish-core-unlock.service
skillfish-cu.service skillfish-gpu-freq.service skillfish-gpu-util.service
skillfish-thermal-guard.service skillfish-dp-hotswap.service bc250-smu-oc.service"
n=0; g=0
for u in $BC250_UNITS; do
  f="$S/etc/systemd/system/$u"
  [ -f "$f" ] || { ko "servizio $u assente dall'immagine"; continue; }
  grep -q '^ExecStart=' "$f" || continue
  n=$((n+1))
  if grep -q 'ExecCondition=/usr/local/bin/skillfish-is-bc250' "$f"; then
    g=$((g+1))
  else
    ko "  $u SENZA guardia hardware"
  fi
done
[ "$n" -gt 0 ] && { [ "$g" = "$n" ] && ok "tutti i $n servizi protetti" || ko "solo $g su $n protetti"; }

echo
echo "=== presentazione Calamares: rilegge la lingua al momento giusto? ==="
# The real cause of it always coming out in English: `property string lang:
# Qt.locale()...` is a binding computed only once, when the component is
# created, that is before the user picks the language. The translations were
# there, nothing read them. Now the language is re-read inside onActivate().
for q in "$S"/etc/calamares/branding/*/show.qml; do
  [ -f "$q" ] || continue
  b=$(basename "$(dirname "$q")")
  grep -q 'presentation.lang = ' "$q" \
    && ok "  $b: rilegge la lingua in onActivate()" \
    || ko "  $b: lingua letta una volta sola, restera' in inglese"
  grep -q 'Qt.uiLanguage' "$q" \
    && ok "  $b: usa Qt.uiLanguage (reattiva)" \
    || ko "  $b: non usa Qt.uiLanguage"
done

echo
echo "=== snapshot Btrfs sul sistema installato ==="
F="$S/usr/local/bin/skillfish-firstboot-snapshots.sh"
U="$S/etc/systemd/system/skillfish-firstboot-snapshots.service"
[ -f "$F" ] && ok "script del primo avvio presente" || ko "script del primo avvio ASSENTE"
grep -q 'btrfs subvolume show /.snapshots' "$F" 2>/dev/null \
  && ok "decide guardando il filesystem, non il marcatore" \
  || ko "si fida ancora del solo marcatore: gli snapshot non partiranno"
grep -q 'ConditionPathExists=!/var/lib/skillfish/.snapshots-setup-done' "$U" 2>/dev/null \
  && ko "la unit ha ancora la condizione sul marcatore: il servizio verra' SALTATO" \
  || ok "unit senza condizione sul marcatore"

echo
echo "=== tabella ACPI della BC-250: solo nell'edizione giusta ==="
# The Generic image must have neither the cpio nor the line in
# /etc/default/grub: the table hooks onto \_PR.P000..P00F, which do not exist on
# an ordinary PC, and gives 32 ACPI errors at every boot.
# The edition is recognised from the kernel that BOOTS the image, in live/ - NOT
# from /boot inside the squashfs: both kernels are there, because both are
# installed on the development board. Looking at /boot the check said "Generic"
# on the BC-250 image too and rejected it for an ACPI table that belongs there.
gen=0
# the kernel for PCs was called -generic, and is -x64 since 26.06.5
ls "$M"/live/vmlinuz-*generic* "$M"/live/vmlinuz-*-x64* 2>/dev/null | grep -q . && gen=1
[ "$gen" = 1 ] && echo "  (edizione riconosciuta: Generic)" || echo "  (edizione riconosciuta: BC-250)"
if [ "$gen" = 1 ]; then
  [ -e "$S/boot/SkillFishOS-acpi.cpio" ] \
    && ko "Generic: c'e' la tabella ACPI della BC-250 dentro l'immagine" \
    || ok "Generic: nessuna tabella ACPI della BC-250"
  grep -q '^GRUB_EARLY_INITRD_LINUX_CUSTOM=' "$S/etc/default/grub" 2>/dev/null \
    && ko "Generic: /etc/default/grub inietta ancora la tabella" \
    || ok "Generic: grub non inietta nulla"
else
  # Not looked for in the image: built on a PC it cannot be there. The installer puts it
  # in on the board, and that is what is looked for.
  grep -q 'skillfish-acpi-pstates auto' "$S/etc/calamares/modules/shellprocess@boot_reconfigure.conf" 2>/dev/null \
    && ok "BC-250: the installer puts the ACPI table in" \
    || ko "BC-250: nothing puts the ACPI table in: no P-states on the installed board"
fi
grep -q '^  auto)' "$S/usr/local/bin/skillfish-acpi-pstates" 2>/dev/null \
  && ok "skillfish-acpi-pstates ha la modalita' auto" \
  || ko "skillfish-acpi-pstates senza modalita' auto"

echo
echo "=== file di scarto che non devono viaggiare ==="
n=$(find "$S/usr/local/bin" "$S/usr/share/skillfish" "$S/etc/calamares" "$S/etc/skillfish" \
     \( -name '*.bak' -o -name '*.bak.*' -o -name '*.bak-*' -o -name '*.skfbak' -o -name '*~' \) \
     2>/dev/null | wc -l)
if [ "$n" = 0 ]; then
  ok "nessun file di scarto nell'immagine"
else
  ko "$n file di scarto dentro l'immagine:"
  find "$S/usr/local/bin" "$S/usr/share/skillfish" "$S/etc/calamares" "$S/etc/skillfish" \
     \( -name '*.bak' -o -name '*.bak.*' -o -name '*.bak-*' -o -name '*.skfbak' -o -name '*~' \) \
     2>/dev/null | sed "s|$S||" | head -12 | sed 's/^/       /'
fi

echo
echo "=== voci di menu: una sola categoria principale ==="
for d in "$S"/usr/share/applications/os.skillfish.*.desktop; do
  [ -f "$d" ] || continue
  # the "Categories=" has to be removed, otherwise the FIRST category is never
  # counted: it said 0 for all, including those with three main categories
  cat=$(grep '^Categories=' "$d" | head -1 | sed 's/^Categories=//')
  n=$(echo "$cat" | tr ';' '\n' | grep -cE '^(AudioVideo|Audio|Video|Development|Education|Game|Graphics|Network|Office|Science|Settings|System|Utility)$')
  [ "${n:-0}" -le 1 ] && ok "  $(basename "$d"): $n categoria principale" \
                      || ko "  $(basename "$d"): $n categorie principali, comparira' piu' volte nel menu"
done

echo
echo "=== spegnimento della dashboard ==="
grep -q 'ExecStopPost=/usr/local/bin/skillfish-dashboard-stop' "$S/etc/systemd/system/skillfish-dashboard.service" 2>/dev/null \
  && ok "spegnimento in uno script (niente pkill che si suicida)" \
  || ko "ExecStopPost ancora dentro la unit: il servizio restera' in failed"

echo
echo "=== Wake-on-LAN ==="
[ -x "$S/usr/local/bin/skillfish-wol-arm" ] && ok "script wol-arm presente" || ko "script wol-arm assente"
grep -q 'grep -oP' "$S/etc/systemd/system/skillfish-wol.service" 2>/dev/null \
  && ko "la regex e' ancora dentro la unit: systemd si mangia \\K e \\S" \
  || ok "niente regex dentro la unit"

echo
echo "=== what must not be in the image ==="
# Issue #102: the NVIDIA driver stack reached users because the image is a
# clone of a board where somebody had installed it once. Nothing in our package
# lists asks for it, so nothing but a check on the finished image finds it.
INTRUSI=$(chroot "$S" dpkg-query -W -f='${Package} ${Status}\n' \
          'nvidia-*' 'glx-alternative-nvidia' 'glx-diversions' 'firmware-nvidia-graphics' 2>/dev/null \
          | awk '/ ok installed$/{printf "%s ", $1}')
if [ -n "$INTRUSI" ]; then
  ko "NVIDIA driver stack in a BC-250 image: $INTRUSI"
else
  ok "no NVIDIA driver stack"
fi

echo
echo "=== the programs and services the image must have ==="
# Issue #101: the menu entry SkillFishOS Info runs fastfetch, which was not in
# the image. The entry opened a terminal saying "fastfetch: not found".
for p in fastfetch alacritty; do
  chroot "$S" dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q " ok installed$" \
    && ok "$p installed" || ko "$p MISSING (SkillFishOS Info needs it)"
done

# Issue #103: the image had a kernel but not skillfishos-kernel, so apt had
# nothing to upgrade and no installation ever got a newer kernel.
chroot "$S" dpkg-query -W -f='${Status}' skillfishos-kernel 2>/dev/null | grep -q " ok installed$" \
  && ok "skillfishos-kernel installed" || ko "skillfishos-kernel MISSING: no newer kernel will ever reach this install"
if [ -r "$S/usr/share/skillfishos-kernel/kernel.conf" ]; then
  KNOMI=$( . "$S/usr/share/skillfishos-kernel/kernel.conf"; echo "$KVER $KVER_X64" )
  KTROVATO=""
  for k in $KNOMI; do [ -e "$S/boot/vmlinuz-$k" ] && KTROVATO="$k"; done
  [ -n "$KTROVATO" ] && ok "kernel $KTROVATO, the one skillfishos-kernel names" \
    || ko "the image boots none of the kernels skillfishos-kernel names ($KNOMI)"
fi

# Issue #98: a unit with an [Install] section that nobody enabled is a feature
# switched off in every installation made from this image. The 40 compute units
# were off for everybody this way.
for u in skillfish-cu.service skillfish-fand.service skillfish-sensori.service \
         skillfish-hub-refresh.timer skillfish-firstboot-flatpaks.service \
         skillfish-cpu-governor.service skillfish-core-unlock.service \
         skillfish-sshd-keygen.service skillfish-wol.service \
         skillfish-no-sleep.service; do
  if ! find "$S/etc/systemd/system" "$S/usr/lib/systemd/system" -maxdepth 1 -name "$u" -type f 2>/dev/null | grep -q .; then
    continue          # a unit from a package this image does not carry
  fi
  if find "$S/etc/systemd/system" -name "$u" -type l 2>/dev/null | grep -q .; then
    ok "$u enabled"
  else
    ko "$u installed but NOT enabled: it will never start"
  fi
done

echo
echo "=== versioni dei nostri pacchetti nell'immagine ==="
chroot "$S" dpkg -l 'skillfish-*' 2>/dev/null | awk '/^ii/{printf "  %-26s %s\n", $2, $3}'

# No package must be left behind. skillfish-iso-mount and skillfish-menu were
# stuck at 26.06 while all the others were at 26.08.13: one was only in the old
# build script, the other in none. I noticed by eyeballing the list, which is no
# way to work - here the script finds the difference, comparing each version
# with the most common one.
COMUNE=$(chroot "$S" dpkg -l 'skillfish-*' 2>/dev/null | awk '/^ii/{print $3}' \
         | sort | uniq -c | sort -rn | head -1 | awk '{print $2}')
INDIETRO=$(chroot "$S" dpkg -l 'skillfish-*' 2>/dev/null \
           | awk -v v="$COMUNE" '
               # these four have a version of their own
               $2 ~ /^skillfish-(mesa-gfx1013|vaapi-encoder|vf-governor|vkpeak)$/ { next }
               /^ii/ && $3 != v {printf "%s(%s) ", $2, $3}')
if [ -n "$INDIETRO" ]; then
  ko "versioni disallineate rispetto a $COMUNE: $INDIETRO"
else
  ok "tutti i pacchetti allineati a $COMUNE"
fi

echo
printf '  superati %d, falliti %d\n' "$PASS" "$FAIL"
umount "$S"; umount "$M"
exit $([ "$FAIL" -eq 0 ] && echo 0 || echo 1)
