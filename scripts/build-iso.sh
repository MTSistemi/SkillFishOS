#!/bin/bash
# Builds a SkillFishOS ISO and verifies it.
#
# It lived only in /root on the development board, so nobody else could repeat it
# and it had no history. Now it is in the repo.
#
# COMPRESSION IS DECIDED BY THE FLAG, NOT BY eggs.yaml
# This is the detail that costs an hour of build if you get it wrong. I had set
# `compression: xz -Xbcj x86 -b 1M` in /etc/penguins-eggs.d/eggs.yaml and the
# command actually run was `-comp zstd -b 1M -Xcompression-level 3`.
# eggs chooses based on a flag of `produce`:
#
#   (none)          zstd -Xcompression-level 3      fast, big image
#   -S --standard   xz -b 1M
#   -p --pendrive   zstd -b 1M -Xcompression-level 15
#   -m --max        xz -Xbcj x86 -b 1M
#
# Measured on 641 MB of binaries, -m is 13% smaller than plain -comp xz: the x86
# BCJ filter rewrites jump addresses before compressing and the 1 MB block widens
# the window searched for repetitions. The price is build time, which for an ISO
# downloaded thousands of times is an excellent trade.
#
# The other flags: -n no interaction, -N no eggs icon on the desktop, -K the
# kernel to put in the image. Do NOT use -i: it would include /root, that is our
# workbench, in the public image.
#
# Usage:  sudo bash build-iso.sh 7.1.7-skillfishos-generic SkillFishOS-26.06.3-Aetherium-Generic-amd64.iso
set -u

KVER="${1:-}"
FINAL="${2:-}"
if [ -z "$KVER" ] || [ -z "$FINAL" ]; then
    echo "uso: $0 <versione-kernel> <nome-finale.iso>" >&2
    exit 2
fi

BASE="${FINAL%-amd64.iso}"
OUT=/home/iso-out
LOG="$OUT/build-$BASE.log"
ST="$OUT/$BASE.status"
mkdir -p "$OUT"

{
echo "==== BUILD $BASE (kernel $KVER) inizio: $(date) ===="
echo "RUNNING" > "$ST"

if [ ! -f "/boot/vmlinuz-$KVER" ]; then
    echo "FATAL: /boot/vmlinuz-$KVER non esiste"
    echo "FAIL-NOKERNEL" > "$ST"; exit 1
fi

# --- the package that brings newer kernels (#103) -----------------------------
# eggs clones this board, packages included. 26.06.5 came from a board without
# skillfishos-kernel, so no install made from it ever got a newer kernel. On a
# running board its postinst only downloads a kernel that is missing.
if ! dpkg-query -W -f='${Status}' skillfishos-kernel 2>/dev/null | grep -q " ok installed$"; then
    echo "skillfishos-kernel is not installed on this board: installing it"
    apt-get install -y skillfishos-kernel || { echo "FAIL-NOKERNELPKG" > "$ST"; exit 1; }
fi
# And the kernel in the image must be the one it names: an older one would sit
# there until the next kernel release.
KCONF=/usr/share/skillfishos-kernel/kernel.conf
if [ -r "$KCONF" ]; then
    KPKG=$( . "$KCONF"; echo "$KVER" )
    if [ "${KVER%%-*}" != "${KPKG%%-*}" ]; then
        echo "FATAL: the image would carry $KVER, skillfishos-kernel brings $KPKG"
        echo "FAIL-KERNELMISMATCH" > "$ST"; exit 1
    fi
    echo "kernel $KVER, the one skillfishos-kernel brings"
else
    echo "FATAL: skillfishos-kernel older than 7.2.6-2, it does not say which kernel it brings"
    echo "FAIL-KERNELPKGOLD" > "$ST"; exit 1
fi

# --- safe overclock profile, for the duration of the build ----------------
# The image is built from the live system, so /etc/bc250-smu-oc.conf goes in AS
# IS. The development board has Mattia's profile, tuned on THIS unit: shipping
# it would apply his overclock to the board of whoever installs, and you cannot
# win the silicon lottery by proxy. ISO 26.06.3, built without this precaution,
# shipped frequency = 3600.
#
# The trap restores even if the build fails halfway or is interrupted: without
# it the board would stay at 3500 and we would find out late.
OCF=/etc/bc250-smu-oc.conf
OCBAK=/root/oc.conf.user
GOVF=/etc/cyan-skillfish-governor/config.toml
GOVBAK=/root/governor.conf.user

# --- and the image's default language -------------------------------------
# Same story: /etc/default/locale ends up in the image as is, and on the
# development board it says it_IT. That is why the live started in Italian even
# for people who do not live in Italy. The ISO must start in ENGLISH and let the
# language be chosen at installation: that is what we agreed after the review,
# and it is also the sensible choice for a distro downloaded from half the world.
LOCF=/etc/default/locale
LOCBAK=/root/locale.user

# --- and the BC-250 ACPI table --------------------------------------------
# Same story once more, and this one did real damage. The board has the SSDT with
# the P-states injected via GRUB (GRUB_EARLY_INITRD_LINUX_CUSTOM +
# /boot/SkillFishOS-acpi.cpio). Both end up in the image, so the GENERIC edition
# reached anyone's PC with the BC-250 table already enabled. The table attaches
# to \_PR.P000..P00F, which do not exist on another machine: 32 lines of
# "ACPI BIOS Error (bug): Could not resolve symbol" measured at every boot,
# installing Generic in a virtual machine.
# The guard inside skillfish-acpi-pstates was no use here: it prevents ENABLING
# the table, but the image carried it already enabled.
ACPIMARK=/root/acpi-da-riattivare

# --- and the keyboard, which goes into the image as set on the board ---------
# ⚠️ FOUND TESTING THE LIVE on 26/08/2026: typing a colon in the terminal gave
# «ç» and the pipe gave «§». The development board has an Italian keyboard, and
# /etc/default/keyboard goes into the image unchanged — so a Polish or Brazilian
# user gets an Italian keyboard. Same story as the language, same fix: the image
# ships with «us», then the installer asks the user which one they want.
KBDF=/etc/default/keyboard
KBDBAK=/root/keyboard.user

# --- the machine name ------------------------------------------------------
# The Generic image was called «BC-250» even on a normal PC, because eggs clones
# this board. It shows in the terminal prompt and on the network.
HOSTF=/etc/hostname
HOSTBAK=/root/hostname.user

# --- and the kernel command line --------------------------------------------
# ⚠️ FOUND ON 01/09/2026. /etc/default/grub goes into the image as is, and
# Calamares generates the installed system's grub.cfg from it: any parameter we
# keep on the board for testing would reach everyone's PC. The case at hand is
# amdgpu.gpu_recovery=0, which we are testing here because on this hardware a
# GPU reset takes the machine down - but the kernel flags itself
# («Setting dangerous option») and the test is not over.
#
# ONLY what is in this list is removed. tsc=directsync stays: it is a decision
# taken, not an experiment. And the bc250_* parameters are needed by the BC-250
# edition.
GRUBF=/etc/default/grub
GRUBBAK=/root/grub.default.user
# These NEVER leave the board.
PARAMETRI_FUORI_DALLA_ISO="amdgpu.gpu_recovery="

# ⚠️ AND THESE LEAVE ONLY IN THE BC-250 EDITION. Found on 01/09/2026 looking at
# the command line of a Generic INSTALLED in a virtual machine: it carried the
# board's parameters.
# amdgpu.bc250_cc_write_mode is ignored on a normal PC, but ttm.pages_limit FIXES
# the limit at 6 GB whatever the machine's RAM: on a 4 GB PC that is too much,
# on a 64 GB one too little.
# Same family as the BC-250 ACPI table we shipped to everyone for months.
PARAMETRI_SOLO_BC250="amdgpu.bc250_cc_write_mode= ttm.pages_limit= ttm.page_pool_size="
case "$FINAL" in
    *BC250*) ;;
    *) PARAMETRI_FUORI_DALLA_ISO="$PARAMETRI_FUORI_DALLA_ISO $PARAMETRI_SOLO_BC250" ;;
esac

# ⚠️ A BACKUP LEFT BY AN INTERRUPTED BUILD PUTS OLD VALUES BACK OVER THE LIVE
# ONES. The `[ -f "$X" ] || cp ...` lines below save only if the file is not
# already there: this avoids overwriting the good backup if the same build goes
# through again. But if a PREVIOUS build died before restoring, that file stays -
# and at the end of THIS build it is put in place of the current configuration.
# It really happened on 31/08/2026: with the ISO done, the board found itself
# with the overclock at 3900, a value from an old session, instead of the user's
# 3700. And the build had written «profilo overclock dell'utente ripristinato»,
# so everything looked fine.
# Here leftovers are set aside with the date: the LIVE configuration is the only
# truth, and that one is saved now.
for _vecchio in "$OCBAK" "$GOVBAK" "$LOCBAK" "$KBDBAK" "$HOSTBAK" "$GRUBBAK"; do
    if [ -f "$_vecchio" ]; then
        mv -f "$_vecchio" "$_vecchio.interrotta-$(date +%Y%m%d-%H%M%S)"
        echo "ATTENZIONE: backup di una build interrotta messo da parte: $_vecchio"
    fi
done

# --- sudo in the live -------------------------------------------------------
# ⚠️ IN THE LIVE ONE COULD NOT BECOME ROOT. The `live` user is in the sudo group,
# but its password is EMPTY and sudo does not accept empty passwords: it printed
# «sudo: 3 incorrect password attempts». The only passwordless rule was for
# /usr/bin/calamares, so the installer started and nothing else did.
#
# ⚠️ AND GIVING IT A PASSWORD IS NOT THE FIX. With a known password (eggs says
# «live/evolution») sshd would accept it and anyone on the same network could
# get into someone else's live session. With an empty password sshd refuses,
# which is fine: leave it empty and grant the permission via sudoers, as Debian
# Live does.
SUDOF=/etc/sudoers.d/99-skillfish-live
SUDOMARK=/root/sudoers-live-da-togliere

restore_build_env() {
    if [ -f "$KBDBAK" ]; then
        mv -f "$KBDBAK" "$KBDF"
        echo "tastiera della scheda ripristinata: $(grep -h '^XKBLAYOUT' "$KBDF" 2>/dev/null | tr -d ' ')"
    fi
    if [ -f "$HOSTBAK.hosts" ]; then
        mv -f "$HOSTBAK.hosts" /etc/hosts
    fi
    if [ -f "$HOSTBAK" ]; then
        mv -f "$HOSTBAK" "$HOSTF"
        echo "nome della scheda ripristinato: $(cat "$HOSTF" 2>/dev/null)"
    fi
    if [ -f "$SUDOMARK" ]; then
        rm -f "$SUDOF" "$SUDOMARK"
        echo "regola sudo della live tolta dalla scheda"
    fi
    if [ -f "$GOVBAK" ]; then
        mv -f "$GOVBAK" "$GOVF"
        echo "curva GPU della scheda ripristinata: punta $(grep -h voltage "$GOVF" 2>/dev/null | tail -1 | tr -dc 0-9) mV"
    fi
    if [ -f "$OCBAK" ]; then
        mv -f "$OCBAK" "$OCF"
        echo "profilo overclock dell'utente ripristinato: $(grep -h frequency "$OCF" 2>/dev/null | tr -d ' ')"
    fi
    if [ -f "$LOCBAK" ]; then
        mv -f "$LOCBAK" "$LOCF"
        echo "lingua della scheda ripristinata: $(grep -h '^LANG=' "$LOCF" 2>/dev/null)"
    fi
    if [ -f "$GRUBBAK" ]; then
        mv -f "$GRUBBAK" "$GRUBF"
        echo "riga di comando del kernel ripristinata sulla scheda"
    fi
    if [ -f "$ACPIMARK" ]; then
        rm -f "$ACPIMARK"
        /usr/local/bin/skillfish-acpi-pstates enable >/dev/null 2>&1 \
            && echo "tabella ACPI rimessa sulla scheda" \
            || echo "ATTENZIONE: non sono riuscito a rimettere la tabella ACPI sulla scheda"
    fi
}
trap restore_build_env EXIT INT TERM

# ⚠️ Do NOT overwrite a backup that is already there. On 19/08/2026 two builds in
# a row lost Mattia's profile: the first had not restored it, the second saved
# as "the user's profile" the safe 3500 it found, and 3700/-16 survived only in
# the btrfs snapshots.
if [ -f "$OCF" ]; then
    [ -f "$OCBAK" ] || cp -f "$OCF" "$OCBAK"
    printf '[overclock]\nfrequency = 3500\nscale = 0\nmax_temperature = 95\n' > "$OCF"
    echo "profilo overclock: messo quello di sicurezza (3500) per la durata della build"
fi

# The kernel command line. Saved as is, then the parameters that must not leave
# the board are removed. The trap puts it back even if the build dies.
if [ -f "$GRUBF" ]; then
    [ -f "$GRUBBAK" ] || cp -f "$GRUBF" "$GRUBBAK"
    for _p in $PARAMETRI_FUORI_DALLA_ISO; do
        grep -q -- "$_p" "$GRUBF" || continue
        # ⚠️ NO ESCAPE BUILT WITH sed. Tried on 01/09/2026: going through the
        # shell the backslash got lost, the substitution removed nothing, and the
        # parameter stayed in the image WITHOUT AN ERROR. The parameters here are
        # simple words (letters, digits, dot, underscore, equals) and are removed
        # as they are.
        # Entries ending with «=» are removed WITH THE VALUE: so the cleanup
        # still works if that value changes one day.
        sed -i "s| *$_p[^ \"]*||g" "$GRUBF"
        # ⚠️ AND CHECK IT. A cleanup that fails silently ships to everyone what
        # we wanted to keep: better to stop the build.
        if grep -q -- "$_p" "$GRUBF"; then
            echo "FAIL: «$_p» è ancora nella riga di comando del kernel"
            exit 1
        fi
        echo "riga di comando: tolto «$_p», non esce dalla scheda"
    done
fi

# The GPU voltage/frequency curve. Same story as the overclock: the image clones
# the board, so without this step we would ship everyone this board's PERSONAL
# curve instead of the stock one.
# ⚠️ And the stock curve is now the one peaking at 1080 mV: the 1000 one makes
# less tolerant boards compute WRONG, silently (GPU issue 29/08).
if [ -f "$GOVF" ]; then
    [ -f "$GOVBAK" ] || cp -f "$GOVF" "$GOVBAK"
    python3 - "$GOVF" <<'FINEGOV'
import io, re, sys
p = sys.argv[1]
t = io.open(p, encoding="utf-8").read()
t = re.sub(r'(\[\[safe-points\]\]\s*\nfrequency[^\n]*\nvoltage[^\n]*\n?)+', '', t).rstrip() + "\n"
for f, v in ((350,700),(600,872),(800,898),(1000,924),(1200,950),
             (1400,976),(1600,1002),(1800,1028),(2000,1054),(2200,1080)):
    t += "[[safe-points]]\nfrequency = %d\nvoltage = %d\n" % (f, v)
io.open(p, "w", encoding="utf-8", newline="\n").write(t)
FINEGOV
    echo "curva GPU: messa quella di serie (punta 1080 mV) per la durata della build"
fi
if [ -f "$LOCF" ]; then
    cp -f "$LOCF" "$LOCBAK"
    printf '#  File generated by update-locale\nLANG=en_US.UTF-8\n' > "$LOCF"
    echo "lingua: l'immagine partira' in inglese"
fi
if [ -f "$KBDF" ]; then
    cp -f "$KBDF" "$KBDBAK"
    printf '%s\n' \
        '# Tastiera dell immagine SkillFishOS: si parte da "us" e la sceglie' \
        '# l utente durante l installazione. La scheda che costruisce le' \
        '# immagini ha la tastiera italiana, e senza questo finiva addosso a' \
        '# chiunque scaricasse la ISO.' \
        'XKBMODEL="pc105"' \
        'XKBLAYOUT="us"' \
        'XKBVARIANT=""' \
        'XKBOPTIONS=""' \
        'BACKSPACE="guess"' > "$KBDF"
    echo "tastiera: l'immagine partira' con la disposizione us"
fi
if [ ! -f "$SUDOF" ]; then
    # ⚠️ The file is created HERE, not shipped in a package: it applies only to
    # the live session. skillfish-base removes it from installed systems, where
    # the `live` user does not exist.
    printf '%s\n' \
        '# Solo per la sessione live di SkillFishOS.' \
        '# L utente live ha la password vuota (cosi sshd rifiuta gli accessi da' \
        '# rete) e senza questa riga non potrebbe fare NIENTE da amministratore:' \
        '# nemmeno registrare la chiave Secure Boot. E quello che fa Debian Live.' \
        'live ALL=(ALL:ALL) NOPASSWD: ALL' > "$SUDOF"
    chmod 0440 "$SUDOF"
    touch "$SUDOMARK"
    echo "sudo: nella live l'utente potra' fare l'amministratore"
fi

# Which machine this image is for. The ISO name says it, the only place where
# the edition was really decided by someone.
#
# ⚠️ THIS BLOCK USED TO BE FURTHER DOWN; it was moved here because the decision
# about the ACPI table, below, needs it.
case "$FINAL" in
  *Generic*|*generic*) EDIZIONE=generic ;;
  *BC250*|*bc250*)     EDIZIONE=bc250 ;;
  *)
    echo "FAIL-EDIZIONE" > "$ST"
    echo "==== FALLITA: dal nome $FINAL non capisco l'edizione ===="
    echo "     il nome deve contenere BC250 oppure Generic"
    exit 1
    ;;
esac

# The machine name in the live. On the Generic edition it said «BC-250» even on a
# normal PC, because eggs clones this board: it showed in the terminal prompt and
# on the network. On the BC-250 edition it is correct and stays.
# The installer asks for the final name anyway.
if [ "$EDIZIONE" = generic ] && [ -f "$HOSTF" ]; then
    cp -f "$HOSTF" "$HOSTBAK"
    VECCHIO_HOST=$(cat "$HOSTF")
    printf 'skillfishos\n' > "$HOSTF"
    # /etc/hosts names the machine: if the old name stays, every command that
    # resolves the hostname waits for the DNS timeout before giving up.
    if [ -n "$VECCHIO_HOST" ] && grep -q "$VECCHIO_HOST" /etc/hosts 2>/dev/null; then
        cp -f /etc/hosts "$HOSTBAK.hosts"
        sed -i "s/\b$VECCHIO_HOST\b/skillfishos/g" /etc/hosts
    fi
    echo "nome: nell'immagine la macchina si chiamera' skillfishos (era $VECCHIO_HOST)"
fi

# The Generic edition must not carry the BC-250 ACPI table. The BC-250 one keeps
# it: there it is the very reason it exists.
#
# ⚠️ LOOK AT THE EDITION, NOT AT THE KERNEL NAME. There used to be
#     case "$KVER" in *generic*)
# and it stopped working the day the kernel for normal PCs was named -x64
# instead of -generic: that line fell into the «BC-250» branch and the board's
# ACPI table would have ended up in an image for normal PCs, with no error and
# no warning. Deducing the edition from the kernel's name was convenient as long
# as the two names matched.
if [ "$EDIZIONE" = generic ]; then
    if [ -f /boot/SkillFishOS-acpi.cpio ] || grep -q '^GRUB_EARLY_INITRD_LINUX_CUSTOM=' /etc/default/grub 2>/dev/null; then
        touch "$ACPIMARK"
        /usr/local/bin/skillfish-acpi-pstates disable >/dev/null 2>&1
        echo "ACPI: tabella della BC-250 tolta per la durata della build Generic"
    fi
else
    echo "ACPI: edizione BC-250, la tabella resta"
fi

# --- GRUB fix before every produce (issue #12 and #20) ------------------------
# eggs regenerates /etc/calamares from its templates at EVERY produce, so the fix
# (second grub-install plus update-grub after the bootloader module, and repair
# of the extents of the kernel written by unpackfs) must be reapplied each time,
# not just the first. An update of the penguins-eggs package can even overwrite
# the templates themselves: it has already happened to show.qml and
# customize-partitions.js.
#
# This step used to be remembered by hand. If someone forgets it, the ISO ships
# with a broken GRUB and nobody notices until they try to install it: better to
# stop the build. Reported by Cyryl Sochacki (cyryllo) in PR #26.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# The version shown by the installer. The script had existed for months but
# NOTHING CALLED IT: it had been run by hand once and then forgotten, so the
# number stayed at that release. 26.06.5 of 19/08/2026 presented the installer
# as "SkillFishOS 26.06.4 Aetherium".
# The number is taken from the .iso file name, the only place where we already
# write it.
# ⚠️ No sed here: the previous line was
#      sed -n "s/^SkillFishOS-\([0-9.]*\)-.*//p"
#    that is with an EMPTY replacement, because the double quotes had eaten the
#    \1 when it was written. It always returned an empty string, the fallback
#    kicked in, and every ISO kept presenting the installer as "26.06": the fix
#    never fixed anything.
#    Two shell cuts do the same job and have nothing to protect: drop the
#    prefix, then drop everything from the first hyphen.
VERSIONE_ISO="${FINAL#SkillFishOS-}"
VERSIONE_ISO="${VERSIONE_ISO%%-*}"
python3 "$SCRIPT_DIR/fix-eggs-calamares-version.py" "${VERSIONE_ISO:-26.06}"

# The version declared by the system, which ends up in neofetch, in the HUD and
# in every bug report.
# ⚠️ Before, nothing touched it: it was cloned from the board, so the ISO reported
# the number of the LAST image built, not its own. Last night's 26.06.5 presented
# itself as 26.06.6. Now the file name decides it, as for the installer, and the
# two numbers can no longer diverge.
# ⚠️ There are TWO files because of the dpkg-divert on /usr/lib/os-release:
# writing only one leaves two different answers to the same question.
for OSREL in /usr/lib/os-release /etc/os-release; do
    [ -f "$OSREL" ] || continue
    sed -i \
        -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"SkillFishOS ${VERSIONE_ISO} (Aetherium)\"|" \
        -e "s|^VERSION=.*|VERSION=\"${VERSIONE_ISO} (Aetherium)\"|" \
        -e "s|^VERSION_ID=.*|VERSION_ID=\"${VERSIONE_ISO}\"|" \
        "$OSREL"
done
LETTO=$(sed -n 's/^VERSION_ID="\(.*\)"/\1/p' /etc/os-release | head -1)
if [ "$LETTO" = "$VERSIONE_ISO" ]; then
    echo "OK  : os-release dichiara $LETTO"
else
    echo "FAIL: os-release dice «$LETTO» invece di «$VERSIONE_ISO»"
    echo "FAIL-OSRELEASE" > "$ST"
    exit 1
fi

python3 "$SCRIPT_DIR/fix-eggs-calamares-boot.py"
# The boot menu: title in English, and Safe/Text Mode that really do something
# instead of being copies of the normal entry. It is here because the files
# belong to the penguins-eggs package and an update of it rewrites them.
# Which machine this image is for. Both editions were called
# "SkillFishOS Live/Installation": whoever downloaded the BC-250 one and put it
# in a normal PC saw the menu and then a black screen, without ever reading
# anywhere that this kernel is made for that board and does not boot elsewhere
# (issue #53). The menu is the last place where we can tell them.
python3 "$SCRIPT_DIR/fix-eggs-menu-avvio.py" "$EDIZIONE"
RC=$?
echo "fix GRUB rc=$RC"
if [ $RC -ne 0 ]; then
    echo "FAIL-BOOTFIX rc=$RC" > "$ST"
    echo "==== FALLITA (la correzione di GRUB non regge) ===="
    exit 1
fi

# --- firmware: Generic goes on laptops, and it is needed there ---------------
# ⚠️ FOUND ON 23/08/2026 BY OPENING THE PUBLISHED IMAGE, not by reading a list.
# Generic 26.06.5 had TWO firmware packages: firmware-amd-graphics and
# firmware-realtek. No iwlwifi, no atheros, no brcm80211, no mediatek. On a
# recent laptop the Wi-Fi is almost always Intel: without firmware-iwlwifi the
# adapter does not show up at all, and nothing on screen says a file is
# missing. It looks like broken networking rather than a missing one. Jim had
# reported it on 25/06/2026 and we had answered "a new version is out".
#
# ⚠️ DO NOT LOOK FOR THE ANSWER IN iso/config/package-lists: that is the
# live-build tree, which with --firmware-chroot true pulls in 34 firmware
# packages. The published images, though, are made by eggs CLONING THIS BOARD,
# so only what is installed here counts. The two trees tell different stories,
# and the first time I believed the wrong one.
#
# Both editions come from the same clone, so the difference is made here: they
# are installed for Generic and removed for BC-250. Idempotent both ways, so the
# order in which the two images are built does not matter.
#
# ⚠️ firmware-realtek and firmware-amd-graphics are NOT touched: the first serves
# this board's wired network, the second its GPU.
#
# Their weight, measured on 23/08/2026 with the same compression eggs uses (xz,
# x86 BCJ filter, 1 MB blocks): 679 MB on disk, 293 MB inside the ISO. The bulk
# is nvidia-graphics (102 MB), iwlwifi (63), atheros (42) and mediatek (35).
# Compressing them all together gains half a MB over the sum of the single ones:
# there is no hidden discount to hope for.
#
# firmware-nvidia-graphics alone is a third of the total, and had been left out
# for that reason. It goes in because hybrid graphics laptops are exactly the
# case this fix started from, and on a recent NVIDIA without that firmware
# nouveau does not light up the screen.
#
# ⚠️ If one day the ISO gets too big, this is the first place to look, but remove
# knowing what is lost, not at random.
# ⚠️ ISSUE #102: THE NVIDIA DRIVER STACK HAS NO BUSINESS ON A BC-250.
# The 26.06.5 image carried nvidia-tesla-470-kernel-support and what it drags
# in (nvidia-kernel-common, nvidia-modprobe, nvidia-installer-cleanup,
# glx-alternative-nvidia, glx-diversions). None of it comes from our package
# lists: it was installed by hand on the board this image is cloned from, and
# the clone handed it to every user. On a board with an AMD APU and no slot for
# a card it does nothing except move libGL behind the alternatives system and
# make Steam look for libnvidia-ml.so.1, which it then reports as a failed
# assertion in the log of every game.
# Kept on the Generic edition: there a laptop really can have an NVIDIA chip.
NVIDIA_INUTILE="nvidia-tesla-470-kernel-support nvidia-tesla-470-alternative nvidia-kernel-common nvidia-modprobe nvidia-installer-cleanup glx-alternative-nvidia glx-alternative-mesa glx-diversions"
FW_PORTATILI="firmware-iwlwifi firmware-atheros firmware-brcm80211 firmware-mediatek firmware-ti-connectivity firmware-libertas firmware-misc-nonfree firmware-intel-misc firmware-intel-sound firmware-sof-signed firmware-intel-graphics firmware-nvidia-graphics"
if [ "$EDIZIONE" = "generic" ]; then
    echo "firmware: installo quelli dei portatili (Wi-Fi, Bluetooth, audio, grafica Intel)"
    if ! DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $FW_PORTATILI; then
        # Stop here: a Generic image without Wi-Fi firmware is exactly the defect
        # we are closing, and whoever downloads it has no way to understand why
        # there is no network.
        echo "FAIL-FIRMWARE" > "$ST"
        echo "==== FALLITA: i firmware non si sono installati ===="
        echo "     serve rete su questa scheda al momento della build"
        exit 1
    fi
else
    echo "firmware: edizione BC-250, tolgo quelli dei portatili se ci sono"
    DA_TOGLIERE=""
    for f in $FW_PORTATILI $NVIDIA_INUTILE; do
        if dpkg-query -W -f='${Status}' "$f" 2>/dev/null | grep -q " ok installed$"; then
            DA_TOGLIERE="$DA_TOGLIERE $f"
        fi
    done
    if [ -n "$DA_TOGLIERE" ]; then
        # If they do not go away it is no disaster: the BC-250 image comes out
        # 191 MB bigger, not broken. So warn and carry on.
        DEBIAN_FRONTEND=noninteractive apt-get purge -y $DA_TOGLIERE \
            || echo "ATTENZIONE: non tolti, l'immagine BC-250 sara' piu' pesante"
    else
        echo "   non ce n'erano"
    fi
fi

rm -f /home/eggs/mnt/*.iso 2>/dev/null

# --- the build machine's identity stays out of the image ---------------------
# eggs clones this board, and with it would carry the dashboard's private key, its
# certificate and the session secret: every install from that ISO would have the
# SAME ones. Same problem as the ssh host keys, which we have always excluded;
# nobody had thought of these, and they are also in the 26.06.x ISOs already
# published.
#
# Plus the two placeholders, which are lies: they tell every machine installing
# the image that a job has already been done when it has not.
# core-unlock.abilitato in particular TURNS ON the unlock of the 8 cores, that is
# issue #31 again from the opposite side.
#
# ⚠️ No exclude.list rule, because it does not bite on a single FILE: eggs rules
# work only if they end with /*. The proof is that .snapshots-setup-done had been
# excluded for months and was in the image anyway.
# Here they are moved away and put back: deterministic, and the trap guarantees it
# even if the build fails halfway.
DAPARTE=/root/.identita-macchina

# Folders that must not leave the house, for two different reasons.
#
# Licence: bc250-cu-ref derives from a project with no licence and nothing is lost
# by removing it here, because skillfish-cu is ours and works with umr.
#
# ⚠️ bc250_memcfg is NOT in this list, on purpose. It has no licence - we asked
# for one and are waiting - but it is the only way there is today to change the
# RAM split, that is to give memory to AI. skillfish-memcfg, which we wrote to
# replace it, WRITES the CMOS block correctly but the firmware puts it back
# unchanged at reboot (measured on 15/08): that block is where the firmware
# WRITES, not where it reads from. Removing a feature that works to replace it
# with one that does not would be a regression with a good excuse. The way out is
# to write something of our own that really works, not just to remove.
#
# Development environment: aider-venv, dockge, realesrgan belong to the board,
# not to the product.
#
# ⚠️ Why exclusion rules are not enough: mksquashfs gets a single file
# (-ef /etc/penguins-eggs.d/exclude.list) and eggs regenerates that file from its
# own template at every produce; exclude.list.d/ is not concatenated, it is just
# the folder eggs copies the templates from at installation. Tried: with the
# rules written in both places, /opt/bc250_memcfg in the ISO still had 48 files.
FUORI_IMMAGINE="
/opt/bc250-cu-ref
/opt/aider-venv
/opt/dockge
/opt/realesrgan
"

IDENTITA="
/etc/skillfish/core-unlock.abilitato
/etc/skillfish/dashboard-key.pem
/etc/skillfish/dashboard-cert.pem
/etc/skillfish/dashboard.secret
/etc/skillfish/dashboard.json.pre-key
/var/lib/skillfish/.snapshots-setup-done
"


# --- the kernels that do not belong to THIS edition ------------------------
# ⚠️ VERIFIED BY OPENING THE ISOS: the Generic edition has always carried the
# BC-250 kernel too, published 26.06.4 included. The live boots the right one,
# but the INSTALLED system finds both in /boot and GRUB lists both. The board's
# kernel is built with -march=znver2: on an Intel that menu entry may not boot at
# all. A kernel that sometimes boots is worse than one that is not there.
#
# ⚠️ MOVE ONLY /boot, NOT /lib/modules. The modules of the RUNNING kernel are
# needed while the build runs: taking them away would break the machine halfway
# through production. Without vmlinuz and initrd in /boot, though, the installed
# system's GRUB has nothing to list, and that is the dangerous part. The leftover
# modules are wasted space, not a risk, and show up in the final check.
ALTRI_KERNEL=/root/.kernel-da-parte

# --- the workshop is not shipped --------------------------------------------
# ⚠️ FOUND ON 01/09/2026 COMPARING TWO IMAGES. 26.06.4 weighed 4.8 GB and
# 26.06.5 weighed 6.0. Both opened and compared file by file, the 7.65 GB of
# unpacked difference were not new features: it was OUR workshop, cloned into the
# public image.
#
#   mingw-w64 and libwine   from the FSR4 experiment, closed on 22/08   1.3 GB
#   llvm/clang dev          from our own Mesa, which we had dropped     0.7 GB
#   rustc, cargo, rustlib   since we built scx_lavd                     0.2 GB
#   valgrind, headers of four kernels, /opt/bc250-fsr4                  0.4 GB
#   qBittorrent             a 21 MB app that dragged in 1.06 GB
#                           of KDE runtime, used only by it
#
# We noticed AFTERWARDS, with the image made, and not for the first time. Now the
# build stops BEFORE producing and says what is too much: the cleanup is a
# decision to take here, not a round of touch-ups later.
#
# ⚠️ The lists get longer, they are not bypassed. If something really has to ship,
# put it in FLATPAK_SPEDITI; if only we need it, remove it from the board.
# The system compiler is NOT in this list: since the BC-250 kernel is built on
# the board, gcc-16 and the running kernel's headers must stay.
PACCHETTI_VIETATI="mingw-w64 mingw-w64-common mingw-w64-tools gcc-mingw-w64-base binutils-mingw-w64-x86-64 binutils-mingw-w64-i686 libwine wine wine64 wine64-tools libwine-dev llvm-21-dev libclang-21-dev libclang-dev clang clang-21 rustc cargo libstd-rust-dev valgrind bindgen"
FLATPAK_SPEDITI="com.valvesoftware.Steam com.heroicgameslauncher.hgl io.github.ryubing.Ryujinx net.davidotek.pupgui2 org.onlyoffice.desktopeditors org.vinegarhq.Sober"

officina_pulita() {
    _guai=0
    for _p in $PACCHETTI_VIETATI; do
        if dpkg -l "$_p" 2>/dev/null | grep -q "^ii  $_p "; then
            _kb=$(dpkg-query -Wf '${Installed-Size}' "$_p" 2>/dev/null)
            echo "OFFICINA: «$_p» e' installato e finirebbe nell'immagine (${_kb:-?} KB)"
            _guai=1
        fi
    done
    for _a in $(flatpak list --app --columns=application 2>/dev/null); do
        case " $FLATPAK_SPEDITI " in
            *" $_a "*) ;;
            *) echo "OFFICINA: il flatpak «$_a» non e' fra quelli che spediamo"; _guai=1 ;;
        esac
    done
    if [ "$_guai" = 1 ]; then
        echo "FAIL-OFFICINA" > "$ST"
        echo "==== FALLITA: c'e' roba nostra che finirebbe nell'immagine ===="
        echo "     Toglila dalla scheda, oppure aggiungila all'elenco se va spedita."
        exit 1
    fi
    echo "officina: niente di nostro finirebbe nell'immagine"
}


kernel_estranei() {
    mkdir -p "$ALTRI_KERNEL/boot" "$ALTRI_KERNEL/modules" "$ALTRI_KERNEL/src"
    local f base
    for f in /boot/vmlinuz-* /boot/initrd.img-* /boot/System.map-* /boot/config-*; do
        [ -e "$f" ] || continue
        case "$f" in *"$KVER") continue ;; esac
        base=$(basename "$f")
        mv -f "$f" "$ALTRI_KERNEL/boot/$base" && echo "   messo da parte $base (non e' di questa edizione)"
    done
    # ⚠️ AND THE MODULES, which stayed until 01/09/2026. /boot had a single kernel
    # and the checks passed, but usr/lib/modules held them all: every image
    # carried 194 MB of the other edition's modules.
    for f in /usr/lib/modules/*; do
        [ -d "$f" ] || continue
        base=$(basename "$f")
        [ "$base" = "$KVER" ] && continue
        mv -f "$f" "$ALTRI_KERNEL/modules/$base" && echo "   messi da parte i moduli di $base"
    done
    for f in /usr/src/linux-headers-*; do
        [ -e "$f" ] || continue
        base=$(basename "$f")
        case "$base" in *"$KVER") continue ;; esac
        mv -f "$f" "$ALTRI_KERNEL/src/$base" && echo "   messe da parte le intestazioni di $base"
    done
}

# --- the compiler is not shipped --------------------------------------------
# The board needs it to build the BC-250 kernels, and nobody else does: inside the
# image it is 800 MB that no one opens. It is moved aside for the duration of the
# produce. Nothing running in the meantime compiles.
OFFICINA_DAPARTE=/root/.officina-da-parte
OFFICINA_CARTELLE="/usr/libexec/gcc /usr/lib/gcc"

officina_fuori() {
    mkdir -p "$OFFICINA_DAPARTE"
    local d base
    for d in $OFFICINA_CARTELLE; do
        [ -d "$d" ] || continue
        base=$(printf '%s' "$d" | tr / _)
        mv -f "$d" "$OFFICINA_DAPARTE/$base" \
            && echo "   messo da parte $d ($(du -sh "$OFFICINA_DAPARTE/$base" 2>/dev/null | cut -f1))"
    done
    apt-get clean >/dev/null 2>&1 && echo "   svuotata la cache dei pacchetti"
}

rimetti_officina() {
    [ -d "$OFFICINA_DAPARTE" ] || return 0
    local f d
    for f in "$OFFICINA_DAPARTE"/*; do
        [ -e "$f" ] || continue
        d=$(basename "$f" | tr _ /)
        mkdir -p "$(dirname "$d")"
        mv -f "$f" "$d" && echo "   rimesso $d"
    done
    rmdir "$OFFICINA_DAPARTE" 2>/dev/null
}
rimetti_kernel_estranei() {
    [ -d "$ALTRI_KERNEL" ] || return 0
    local f
    for f in "$ALTRI_KERNEL"/boot/*; do
        [ -e "$f" ] || continue
        mv -f "$f" /boot/ && echo "   rimesso $(basename "$f")"
    done
    for f in "$ALTRI_KERNEL"/modules/*; do
        [ -e "$f" ] || continue
        mv -f "$f" /usr/lib/modules/ && echo "   rimessi i moduli di $(basename "$f")"
    done
    for f in "$ALTRI_KERNEL"/src/*; do
        [ -e "$f" ] || continue
        mv -f "$f" /usr/src/ && echo "   rimesse le intestazioni $(basename "$f")"
    done
    rmdir "$ALTRI_KERNEL"/boot "$ALTRI_KERNEL"/modules "$ALTRI_KERNEL"/src "$ALTRI_KERNEL" 2>/dev/null
}

rimetti_identita() {
    # ⚠️ The hygiene step FIRST: it is what holds aside the ZeroTier identity, the
    # Bluetooth keys, the DKMS signing key and Mattia's root hash. If the produce
    # dies halfway and this does not run, the board is left maimed.
    # ⚠️ Take the script FROM WHERE IT IS. /root/sfx-src is in the list of what
    # the hygiene step sets aside, so applying it the script moves away the
    # folder holding the script itself: calling it by the old path gave
    # "No such file or directory" and the restore did not start. On 19/08/2026
    # the board was left without its ZeroTier identity, with root locked, with
    # the safe overclock profile instead of Mattia's and without the flatpak
    # shared folders. Now the hygiene script drops a copy of itself, and that
    # one is used here if the original is gone.
    IGIENE="$SCRIPT_DIR/igienizza-immagine.sh"
    [ -x "$IGIENE" ] || IGIENE=/root/.igiene-immagine/igienizza-immagine.sh
    if [ -x "$IGIENE" ]; then
        bash "$IGIENE" ripristina 2>&1 | sed 's/^/   /'
    else
        echo "   ATTENZIONE: non trovo l'igienizzatore, la scheda resta IGIENIZZATA"
    fi
    # ⚠️ These lines were INSIDE the else branch, so they ran only when the
    # sanitizer was not found: on the normal path they never ran, and twice the
    # board was left with the safe profile. They go outside the if, always.
    # ⚠️ AFTER the hygiene step, not before. It restores
    # /etc/bc250-smu-oc.conf as it was when it applied, that is with the SAFE
    # profile this script had just written. Relying on the EXIT trap alone is
    # not enough: on 19/08/2026 the board stayed at 3500/0 instead of 3700/-16
    # and I only noticed by checking by hand.
    rimetti_kernel_estranei
    rimetti_officina
    restore_build_env  # explicit, after the cleaning
    # The snapshot detector had been suspended BEFORE producing, because the image
    # inherits it switched off. On the board it must be turned back on, or the
    # snapshot menu disappears for whoever works there every day.
    [ -x /usr/local/bin/skillfish-grub-btrfs ] && \
        /usr/local/bin/skillfish-grub-btrfs riaccendi >/dev/null 2>&1 || true
    for f in $IDENTITA $FUORI_IMMAGINE; do
        [ -e "$DAPARTE/$(basename "$f")" ] || continue
        mkdir -p "$(dirname "$f")"
        mv -f "$DAPARTE/$(basename "$f")" "$f"
    done
    rmdir "$DAPARTE" 2>/dev/null || true
}
trap rimetti_identita EXIT INT TERM

mkdir -p "$DAPARTE"
tolti=0
for f in $IDENTITA $FUORI_IMMAGINE; do
    [ -e "$f" ] || continue
    mv -f "$f" "$DAPARTE/$(basename "$f")"
    tolti=$((tolti + 1))
done
echo "messi da parte prima del produce: $tolti fra file e cartelle"
echo "   (identita' della macchina, codice di terzi senza licenza, ambiente di sviluppo)"

# --- our backups do not travel ----------------------------------------------
# Our scripts save a copy before rewriting a system file (.skfbak). They are
# useful on the development board; not inside the image. And one of them is worse
# than useless: skillfish-core-unlock.service.skfbak keeps the unit from BEFORE
# the guards, the one that rebooted the board during installation. The old broken
# file next to the fixed one is the best way to make whoever works on it lose
# half a day.
# They are all copies of files kept in git: deleting them loses nothing.
# --- hygiene: out with everything that belongs to THIS machine --------------
# igienizza-immagine.sh now handles the .skfbak files with all the rest, and
# MOVES them instead of deleting: nothing is lost and the board goes back as it was.
#
# What it covers, and why it exists (16/08/2026, opening images already made):
#   ZeroTier private identity    whoever installed became a node of Mattia's
#                                private network, with his key
#   Unsloth API key              inside dashboard.json, real, published
#   DKMS signing key             the same for everyone: signs modules that
#                                anyone's Secure Boot accepts
#   Bluetooth keys               pairings and MACs of his devices
#   root password hash           of the development board
#   800 MB of journal            his machine's logs
# The same files are also in the published 26.06.3: not a regression, nobody had
# ever looked.
bash "$SCRIPT_DIR/igienizza-immagine.sh" applica 2>&1 | sed 's/^/   /'

# cross-check before compressing: if a secret is still there, do not produce
resti=0
for s in /var/lib/zerotier-one/identity.secret /var/lib/dkms/mok.key \
         /var/lib/bluetooth /var/log/journal; do
    [ -e "$s" ] && { echo "IGIENE FALLITA: $s e' ancora al suo posto"; resti=1; }
done
grep -q '^root:[^!*]' /etc/shadow && { echo "IGIENE FALLITA: root ha ancora una password"; resti=1; }
grep -q 'unsloth_api_key": ""' /etc/skillfish/dashboard.json 2>/dev/null || {
    echo "IGIENE FALLITA: dashboard.json ha ancora una chiave API"; resti=1; }
if [ "$resti" = 1 ]; then
    echo "FAIL-IGIENE" > "$ST"
    echo "==== FALLITA: non produco un'immagine con dentro roba della scheda ===="
    exit 1
fi
echo "igiene: controprova superata, nessun segreto della scheda nell'immagine"

officina_pulita
kernel_estranei
officina_fuori
eggs produce -n -N -m -K "$KVER" --basename="$BASE"
RC=$?
echo "produce rc=$RC"
[ $RC -ne 0 ] && { echo "FAIL rc=$RC" > "$ST"; echo "==== FALLITA ===="; exit 1; }

ISO=$(ls -t /home/eggs/mnt/*.iso 2>/dev/null | head -1)
[ -f "$ISO" ] || { echo "FAIL-NOISO" > "$ST"; exit 1; }
mv -f "$ISO" "$OUT/$FINAL"
( cd "$OUT" && sha256sum "$FINAL" > "$FINAL.sha256" )
SZ=$(du -h "$OUT/$FINAL" | cut -f1)

# --- check of what ended up inside ------------------------------------------
# Do not trust it: the ISO is built from the live system and one badly written
# exclusion is enough to lose pieces. Here we check the things that have already
# gone wrong at least once.
M=/mnt/verif-$BASE; mkdir -p "$M"; mount -o loop,ro "$OUT/$FINAL" "$M" 2>/dev/null
VK=$(ls "$M"/live/vmlinuz* 2>/dev/null; ls "$M"/boot/vmlinuz* 2>/dev/null)
SQ=$(find "$M" -name '*.squashfs' | head -1)
L=$(unsquashfs -l "$SQ" 2>/dev/null)
APPS=$(echo "$L" | grep -cE 'usr/local/bin/skillfish-(tuner|hub|monitor)$')
MENU=$(echo "$L" | grep -cE 'desktop-directories/skillfishos.directory|applications-merged/skillfishos.menu')
WALL=$(echo "$L" | grep -c 'usr/share/wallpapers/SkillFishOS/metadata.json')
ROOTH=$(echo "$L" | grep -cE '^squashfs-root/root/.')
DUMPS=$(echo "$L" | grep -c 'var/lib/systemd/coredump/core')
COMP=$(unsquashfs -s "$SQ" 2>/dev/null | grep -i '^Compression' | awk '{print $2}')
unsquashfs -n -d /tmp/ocheck-$$ -f "$SQ" etc/bc250-smu-oc.conf >/dev/null 2>&1
OCFREQ=$(grep -h 'frequency' /tmp/ocheck-$$/etc/bc250-smu-oc.conf 2>/dev/null | tr -d ' ')
rm -rf /tmp/ocheck-$$
umount "$M" 2>/dev/null; rmdir "$M" 2>/dev/null

echo "size=$SZ  compressione=$COMP  kernel=[$VK]"
echo "app=$APPS  menu=$MENU  wallpaper=$WALL  file-in-root=$ROOTH  coredump=$DUMPS"
echo "overclock spedito: $OCFREQ"
case "$OCFREQ" in
    *3500*) ;;
    *) echo "ATTENZIONE: l'immagine NON ha il profilo di sicurezza 3500 ma [$OCFREQ]" ;;
esac
[ "$WALL" -lt 1 ]  && echo "ATTENZIONE: manca il pacchetto wallpaper"
[ "$ROOTH" -gt 0 ] && echo "ATTENZIONE: dentro /root ci sono $ROOTH file, non dovrebbe essercene nessuno"
[ "$DUMPS" -gt 0 ] && echo "ATTENZIONE: ci sono $DUMPS core dump nell'immagine"

echo "DONE size=$SZ comp=$COMP apps=$APPS menu=$MENU wall=$WALL" > "$ST"
echo "==== BUILD $BASE finita: $(date) ===="
} >> "$LOG" 2>&1
