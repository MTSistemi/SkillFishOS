#!/bin/bash
# Package our Mesa: the whole driver, not only the Vulkan half.
#
#     pacchetto-mesa.sh [versione-pacchetto] [versione-mesa] [versione-llvm]
#         esempio: pacchetto-mesa.sh 26.12.5 26.3.3 22
#
# ⚠️ FROM 26.09.4 THIS SHIPS THE WHOLE STACK. Until 26.09.3 the package held one
# file, libvulkan_radeon.so, and the machine kept Debian's Mesa for everything
# else: the desktop, the browsers, every native OpenGL program. Now the tree
# built by compila-mesa-pubblica.sh goes in whole, and /etc/ld.so.conf.d points
# the 64-bit side of the machine at it.
#
# ⚠️ LE DUE VERSIONI SONO DUE COSE DIVERSE: la prima e' il numero del nostro
# pacchetto, la seconda la Mesa che ci mettiamo dentro.
set -u
VER="${1:-$(date +%y.%m).4}"
MESA="${2:-26.3.3}"
LLVM="${3:-22}"
CORTO=$(echo "$MESA" | tr -d .)
ALBERO=~/mesa-completa-$CORTO/opt/skillfish-gfx1013
QUI=$(dirname "$0")

[ -d "$ALBERO/lib/x86_64-linux-gnu" ] || {
    echo "non trovo $ALBERO: prima compila-mesa-pubblica.sh $MESA" >&2; exit 1; }

# ⚠️ Si controlla che le librerie dicano davvero quella versione, invece di
# fidarsi del nome della cartella.
for f in libvulkan_radeon.so libgallium-$MESA.so; do
    [ -f "$ALBERO/lib/x86_64-linux-gnu/$f" ] || { echo "manca $f" >&2; exit 1; }
    DENTRO=$(strings "$ALBERO/lib/x86_64-linux-gnu/$f" | grep -oE 'Mesa [0-9]+\.[0-9]+\.[0-9]+' | head -1 | cut -d' ' -f2)
    [ "$DENTRO" = "$MESA" ] || { echo "$f dice Mesa $DENTRO, non $MESA" >&2; exit 1; }
done

# ⚠️ E CHE RADV NON SI SIA PORTATO DIETRO LLVM. Con -Dllvm=enabled per radeonsi,
# anche libvulkan_radeon.so finisce legata a libLLVM.so.<n>, che dentro il
# sandbox flatpak dei giochi non esiste: il caricatore Vulkan scarta il nostro
# ICD in silenzio e il gioco parte con il driver del runtime. Si vede solo
# misurando, quindi si controlla qui.
if objdump -p "$ALBERO/lib/x86_64-linux-gnu/libvulkan_radeon.so" | grep -q LLVM; then
    echo "RADV e' legata a libLLVM: ricompila con -Damd-use-llvm=false" >&2; exit 1
fi
# The LLVM the libraries link against must be the one asked for: it decides
# which libllvm the package depends on, and so which one apt keeps installed.
if ! objdump -p "$ALBERO/lib/x86_64-linux-gnu/libgallium-$MESA.so" | grep -q "NEEDED *libLLVM.so.$LLVM\."; then
    echo "libgallium-$MESA.so is not linked against LLVM $LLVM:" >&2
    objdump -p "$ALBERO/lib/x86_64-linux-gnu/libgallium-$MESA.so" | grep -i "NEEDED.*llvm" >&2
    exit 1
fi
echo "pacchetto $VER, Mesa $MESA su LLVM $LLVM (verificata dentro le librerie, RADV senza LLVM)"

P=~/pkg-mesa
rm -rf "$P"
install -d "$P/DEBIAN" "$P/opt" "$P/usr/bin" "$P/usr/lib/systemd/system" \
           "$P/usr/share/doc/skillfish-mesa-gfx1013"
cp -a "$ALBERO" "$P/opt/skillfish-gfx1013"
# the headers and pkgconfig files are for building against Mesa: not our job
rm -rf "$P/opt/skillfish-gfx1013/include" "$P/opt/skillfish-gfx1013/lib/x86_64-linux-gnu/pkgconfig"

# ⚠️ L'ICD DEL SANDBOX HA IL PERCORSO ASSOLUTO, e serve solo ai flatpak: sul
# sistema il file di Debian (percorso relativo) risolve gia' alla nostra
# libreria attraverso la cache di ldconfig, e mettere un secondo file negli
# elenchi del caricatore farebbe comparire la stessa GPU due volte.
cat > "$P/opt/skillfish-gfx1013/share/vulkan/icd.d/radeon_icd.x86_64.json" <<'JSON'
{
    "ICD": {
        "api_version": "1.4.309",
        "library_path": "/opt/skillfish-gfx1013/lib/x86_64-linux-gnu/libvulkan_radeon.so"
    },
    "file_format_version": "1.0.0"
}
JSON

# Shipped empty and filled by the postinst, so that dpkg knows whose it is.
install -d "$P/opt/skillfish-gfx1013/flatpak-lib"
install -m 0755 "$QUI/skillfish-mesa" "$P/usr/bin/skillfish-mesa" || exit 1
install -m 0644 "$QUI/skillfish-mesa.service" "$P/usr/lib/systemd/system/skillfish-mesa.service" || exit 1

# ⚠️ ISSUE #97: THE REAL DEPENDENCIES. Until 26.09.45 this said "python3" and
# nothing else, so apt did not know our libraries need libLLVM.so.21.1 and the
# rest. When Debian moved its Mesa to LLVM 22, libllvm21 became an orphan and
# autoremove took it: every 64-bit EGL/GBM user broke with it, the desktop
# included. dpkg-shlibdeps reads what the ELF files actually link against.
# libdisplay-info is left out: the postinst copies the system one next to ours.
SHL=$(mktemp -d)
mkdir -p "$SHL/debian"
printf 'Source: skillfish-mesa-gfx1013\n\nPackage: skillfish-mesa-gfx1013\nArchitecture: amd64\n' > "$SHL/debian/control"
ELF=$(find "$P/opt/skillfish-gfx1013/lib" -type f -name '*.so*' ! -name 'libdisplay-info*' \
      -exec sh -c 'head -c4 "$1" | grep -q ELF && echo "$1"' _ {} \; | sort)
(cd "$SHL" && dpkg-shlibdeps -O -l"$P/opt/skillfish-gfx1013/lib/x86_64-linux-gnu" $ELF) \
    > "$SHL/out" 2> "$SHL/err" || { cat "$SHL/err" >&2; exit 1; }
SHLIBS=$(sed -n 's/^shlibs:Depends=//p' "$SHL/out")
rm -rf "$SHL"
case "$SHLIBS" in
    *"libllvm$LLVM "*) ;;
    *) echo "dpkg-shlibdeps did not find libllvm$LLVM: '$SHLIBS'" >&2; exit 1 ;;
esac
echo "Depends: python3, $SHLIBS"

cat > "$P/DEBIAN/control" <<CTRL
Package: skillfish-mesa-gfx1013
Version: $VER
Section: libs
Priority: optional
Architecture: amd64
Depends: python3, $SHLIBS
Recommends: skillfishos-kernel
Maintainer: SkillFishOS <info@skillfishos.com>
Description: SkillFishOS - our Mesa for the BC-250, the whole driver
 Mesa ${MESA} built for the BC-250 with two changes the stock driver does not
 carry: on GFX1013 it exposes the dedicated compute queues, and it lowers FSR 4
 to INT8 so the upscaler runs on a chip AMD never shipped it for. Measured on a
 board: about 4 per cent in Cyberpunk 2077 from the queues, about 12 per cent
 more with FSR 4 on through OptiScaler.
 .
 From 26.09.4 this is the whole driver and not only the Vulkan half: OpenGL,
 EGL, GBM and Vulkan. On a BC-250 running our kernel it becomes the driver of
 the machine at boot, desktop included, through one line in /etc/ld.so.conf.d,
 and the flatpak overrides for Steam and Heroic point the games at it. On
 anything else the boot service leaves Debian's Mesa exactly where it is: the
 machine is recognised by its DMI, and the running kernel is checked at every
 boot rather than once at installation.
 .
 Debian's Mesa stays installed and untouched. The 32-bit side keeps using it on
 purpose, which is what lets 32-bit Proton games keep working.
 .
 WARNING: this driver needs a kernel carrying the BC-250 compute-queue lifecycle
 repair, which ours does. On a stock kernel those queues wedge the GPU, which is
 exactly why the stock driver keeps them closed. That is what the gate is for.
 .
 The compute-queue fix is the work of DryhoppedIPA (bc250-gfx1013-fix) and the
 FSR 4 lowering of dmorazasanchez (bc250-fsr4), both MIT; Mesa is MIT. See
 /usr/share/doc/skillfish-mesa-gfx1013/copyright.
 .
 Part of SkillFishOS.
CTRL

# A file trigger on the library directory: whenever a package puts files in it
# or takes them out, the switch checks again that our libraries still load, and
# gives the machine back to Debian's Mesa if they do not (issue #97). Without it
# the check would only run at the next boot, with the desktop already broken.
echo "interest-noawait /usr/lib/x86_64-linux-gnu" > "$P/DEBIAN/triggers"

cat > "$P/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
if [ "$1" = "triggered" ]; then
    /usr/bin/skillfish-mesa avvio || true
    exit 0
fi
# ⚠️ libdisplay-info: la nostra .so e' compilata su sid e la chiede, ma il
# runtime flatpak dei giochi non ce l'ha. Si copia quella del sistema accanto
# alla nostra invece di spedirne una copia nostra: cosi' resta allineata agli
# aggiornamenti e non ridistribuiamo il binario di qualcun altro.
# ⚠️ It goes in flatpak-lib, the only directory on the flatpaks' LD_LIBRARY_PATH,
# NOT next to our Mesa: see "LD_LIBRARY_PATH POINTS AT DIPENDENZE" in
# skillfish-mesa. Copies left in the Mesa directory by older versions (and the
# libsensors copy from the 26.12.1 workaround) are taken out.
mkdir -p /opt/skillfish-gfx1013/flatpak-lib
for f in /usr/lib/x86_64-linux-gnu/libdisplay-info.so.*; do
    [ -e "$f" ] || continue
    cp -a "$f" /opt/skillfish-gfx1013/flatpak-lib/ 2>/dev/null || true
done
rm -f /opt/skillfish-gfx1013/lib/x86_64-linux-gnu/libdisplay-info.so.* \
      /opt/skillfish-gfx1013/lib/x86_64-linux-gnu/libsensors.so.*

if [ -d /run/systemd/system ]; then
    systemctl daemon-reload >/dev/null 2>&1 || true
fi
deb-systemd-helper enable skillfish-mesa.service >/dev/null 2>&1 || true

# The switch decides for itself whether this machine may have our driver: a
# BC-250 on our kernel gets it now, anything else is left alone.
/usr/bin/skillfish-mesa avvio >/dev/null 2>&1 || true
/usr/bin/skillfish-mesa stato || true
exit 0
POST
chmod 755 "$P/DEBIAN/postinst"

cat > "$P/DEBIAN/prerm" <<'PRE'
#!/bin/sh
set -e
# Going away means giving the machine back to Debian's Mesa: the line in
# ld.so.conf.d and the flatpak overrides point at files that are about to
# disappear, and a Vulkan loader with a dangling ICD starts nothing at all.
if [ "$1" = "remove" ] || [ "$1" = "deconfigure" ]; then
    # "off" also remembers that a person asked for it: that is not the case here,
    # so what was remembered before stays as it was.
    [ -e /etc/skillfish/mesa-off ] && SCELTA=1 || SCELTA=
    /usr/bin/skillfish-mesa off >/dev/null 2>&1 || true
    [ -n "$SCELTA" ] || rm -f /etc/skillfish/mesa-off
    deb-systemd-invoke stop skillfish-mesa.service >/dev/null 2>&1 || true
    deb-systemd-helper disable skillfish-mesa.service >/dev/null 2>&1 || true
    # made by the postinst, so dpkg does not know about it
    rm -rf /opt/skillfish-gfx1013/flatpak-lib
fi
exit 0
PRE
chmod 755 "$P/DEBIAN/prerm"

cat > "$P/usr/share/doc/skillfish-mesa-gfx1013/copyright" <<'COPY'
Upstream: Mesa (https://gitlab.freedesktop.org/mesa/mesa), tag mesa-@MESA@
License: MIT

The GFX1013 compute-queue change carried on top of it comes from
  DryhoppedIPA, bc250-gfx1013-fix — Copyright (c) 2026 DryhoppedIPA
  https://github.com/DryhoppedIPA/bc250-gfx1013-fix
  License: MIT

The FSR 4 INT8 lowering for GFX1013 (V3) comes from
  David Moraza Sanchez, bc250-fsr4 — Copyright (c) 2026 dmorazasanchez
  https://github.com/dmorazasanchez/bc250-fsr4 (branch v3, rebased onto Mesa 26.3 by SkillFishOS)
  License: MIT (added upstream on 2026-09-11)
COPY
sed -i "s/@MESA@/$MESA/" "$P/usr/share/doc/skillfish-mesa-gfx1013/copyright"

dpkg-deb --root-owner-group --build "$P" ~/skillfish-mesa-gfx1013_${VER}_amd64.deb
ls -la ~/skillfish-mesa-gfx1013_${VER}_amd64.deb | awk '{print $5, $9}'
