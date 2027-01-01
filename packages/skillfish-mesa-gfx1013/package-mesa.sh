#!/bin/bash
# Package our Mesa: the whole driver, not only the Vulkan half.
#
#     package-mesa.sh [package-version] [mesa-version] [llvm-version]
#         example: package-mesa.sh 26.12.5 26.3.3 22
#
# ⚠️ FROM 26.09.4 THIS SHIPS THE WHOLE STACK. Until 26.09.3 the package held one
# file, libvulkan_radeon.so, and the machine kept Debian's Mesa for everything
# else: the desktop, the browsers, every native OpenGL program. Now the tree
# built by build-mesa.sh goes in whole, and /etc/ld.so.conf.d points
# the 64-bit side of the machine at it.
#
# ⚠️ THE TWO VERSIONS ARE TWO DIFFERENT THINGS: the first is the number of our
# package, the second the Mesa we put inside it.
set -u
VER="${1:-$(date +%y.%m).4}"
MESA="${2:-26.3.3}"
LLVM="${3:-22}"
CORTO=$(echo "$MESA" | tr -d .)
ALBERO=~/mesa-completa-$CORTO/opt/skillfish-gfx1013
QUI=$(dirname "$0")

[ -d "$ALBERO/lib/x86_64-linux-gnu" ] || {
    echo "cannot find $ALBERO: run build-mesa.sh $MESA first" >&2; exit 1; }

# ⚠️ Check that the libraries really report that version, instead of trusting the
# folder name.
for f in libvulkan_radeon.so libgallium-$MESA.so; do
    [ -f "$ALBERO/lib/x86_64-linux-gnu/$f" ] || { echo "$f is missing" >&2; exit 1; }
    DENTRO=$(strings "$ALBERO/lib/x86_64-linux-gnu/$f" | grep -oE 'Mesa [0-9]+\.[0-9]+\.[0-9]+' | head -1 | cut -d' ' -f2)
    [ "$DENTRO" = "$MESA" ] || { echo "$f says Mesa $DENTRO, not $MESA" >&2; exit 1; }
done

# ⚠️ AND THAT RADV HAS NOT PULLED IN LLVM. With -Dllvm=enabled for radeonsi,
# libvulkan_radeon.so also ends up linked to libLLVM.so.<n>, which does not exist
# inside the games' flatpak sandbox: the Vulkan loader silently discards our ICD
# and the game starts with the runtime's driver. It only shows by measuring, so
# check it here.
if objdump -p "$ALBERO/lib/x86_64-linux-gnu/libvulkan_radeon.so" | grep -q LLVM; then
    echo "RADV is linked to libLLVM: build again with -Damd-use-llvm=false" >&2; exit 1
fi
# The same trap with any library the sandbox of the games lacks: this one had to be
# copied next to our driver until 26.12.7.
if objdump -p "$ALBERO/lib/x86_64-linux-gnu/libvulkan_radeon.so" | grep -q "NEEDED *libdisplay-info"; then
    echo "RADV is linked to libdisplay-info: build again with -Ddisplay-info=disabled" >&2; exit 1
fi
# One package for sid and for Debian 13, which has glibc 2.41: a build made on sid
# asks for a newer one, and apt refuses it there.
GLIBC=$(find "$ALBERO/lib" -type f -name "*.so*" -exec objdump -T {} + 2>/dev/null | grep -oE "GLIBC_2\.[0-9]+" | sort -uV | tail -1)
if [ "${GLIBC#GLIBC_2.}" -gt 41 ]; then
    echo "the libraries need $GLIBC, Debian 13 has 2.41: build inside Debian 13" >&2; exit 1
fi
# The LLVM the libraries link against must be the one asked for: it decides
# which libllvm the package depends on, and so which one apt keeps installed.
if ! objdump -p "$ALBERO/lib/x86_64-linux-gnu/libgallium-$MESA.so" | grep -q "NEEDED *libLLVM.so.$LLVM\."; then
    echo "libgallium-$MESA.so is not linked against LLVM $LLVM:" >&2
    objdump -p "$ALBERO/lib/x86_64-linux-gnu/libgallium-$MESA.so" | grep -i "NEEDED.*llvm" >&2
    exit 1
fi
echo "package $VER, Mesa $MESA on LLVM $LLVM (checked inside the libraries, RADV without LLVM)"

P=~/pkg-mesa
rm -rf "$P"
install -d "$P/DEBIAN" "$P/opt" "$P/usr/bin" "$P/usr/lib/systemd/system" \
           "$P/usr/share/doc/skillfish-mesa-gfx1013"
cp -a "$ALBERO" "$P/opt/skillfish-gfx1013"
# the headers and pkgconfig files are for building against Mesa: not our job
rm -rf "$P/opt/skillfish-gfx1013/include" "$P/opt/skillfish-gfx1013/lib/x86_64-linux-gnu/pkgconfig"

# ⚠️ THE SANDBOX ICD HAS AN ABSOLUTE PATH, and is only for flatpaks: on the
# system the Debian file (relative path) already resolves to our library through
# the ldconfig cache, and putting a second file in the loader's lists would make
# the same GPU show up twice.
cat > "$P/opt/skillfish-gfx1013/share/vulkan/icd.d/radeon_icd.x86_64.json" <<'JSON'
{
    "ICD": {
        "api_version": "1.4.309",
        "library_path": "/opt/skillfish-gfx1013/lib/x86_64-linux-gnu/libvulkan_radeon.so"
    },
    "file_format_version": "1.0.0"
}
JSON

# Shipped empty: see the postinst.
install -d "$P/opt/skillfish-gfx1013/flatpak-lib"
install -m 0755 "$QUI/skillfish-mesa" "$P/usr/bin/skillfish-mesa" || exit 1
install -m 0644 "$QUI/skillfish-mesa.service" "$P/usr/lib/systemd/system/skillfish-mesa.service" || exit 1

# ⚠️ ISSUE #97: THE REAL DEPENDENCIES. Until 26.09.45 this said "python3" and
# nothing else, so apt did not know our libraries need libLLVM.so.21.1 and the
# rest. When Debian moved its Mesa to LLVM 22, libllvm21 became an orphan and
# autoremove took it: every 64-bit EGL/GBM user broke with it, the desktop
# included. dpkg-shlibdeps reads what the ELF files actually link against.
SHL=$(mktemp -d)
mkdir -p "$SHL/debian"
printf 'Source: skillfish-mesa-gfx1013\n\nPackage: skillfish-mesa-gfx1013\nArchitecture: amd64\n' > "$SHL/debian/control"
ELF=$(find "$P/opt/skillfish-gfx1013/lib" -type f -name '*.so*' \
      -exec sh -c 'head -c4 "$1" | grep -q ELF && echo "$1"' _ {} \; | sort)
(cd "$SHL" && dpkg-shlibdeps -O -l"$P/opt/skillfish-gfx1013/lib/x86_64-linux-gnu" $ELF) \
    > "$SHL/out" 2> "$SHL/err" || { cat "$SHL/err" >&2; exit 1; }
SHLIBS=$(sed -n 's/^shlibs:Depends=//p' "$SHL/out")
# ⚠️ libdrm BY HAND. shlibdeps looks at the functions we import, and they are all old:
# it asks for 2.4.119. But the driver asks libdrm a question that only the version
# Mesa requires can answer (the PRT control bit), and gives up on the GPU when it
# gets an error: the package would install and the board would have no driver.
DRM=$(git -C ~/mesa-fsr4-src show "mesa-$MESA:meson.build" | sed -n "/^  .amdgpu.: {/,/}/s/.*version.: .\([0-9.]*\).*/\1/p")
[ -n "$DRM" ] || { echo "cannot read from Mesa $MESA which libdrm it needs" >&2; exit 1; }
SHLIBS=$(echo "$SHLIBS" | sed -E "s/libdrm-amdgpu1 \(>= [^)]*\)/libdrm-amdgpu1 (>= $DRM)/")
rm -rf "$SHL"
case "$SHLIBS" in
    *"libdrm-amdgpu1 (>= $DRM)"*) ;;
    *) echo "no libdrm-amdgpu1 >= $DRM among the dependencies: '$SHLIBS'" >&2; exit 1 ;;
esac
# Debian 13 gives no minimum version for it, sid does
case "$SHLIBS, " in
    *"libllvm$LLVM "* | *"libllvm$LLVM,"*) ;;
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
# flatpak-lib is the only directory of ours on the LD_LIBRARY_PATH of the flatpaks, for
# what our driver needs and their runtime lacks: nothing since 26.12.8. Until then it
# held a copy of libdisplay-info, and before 26.12.2 the copies sat next to our Mesa.
rm -f /opt/skillfish-gfx1013/flatpak-lib/libdisplay-info.so.* \
      /opt/skillfish-gfx1013/lib/x86_64-linux-gnu/libdisplay-info.so.* \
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
    # older versions filled it from the postinst, and dpkg does not know about it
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
