#!/bin/bash
# Build the Mesa we ship: the WHOLE driver with our patches, not only RADV.
#
#     build-mesa.sh [version] [llvm version]     example: 26.3.3 22
#
# What we publish is built inside Debian 13: in-debian-13.sh calls this script.
#
# Why: until now we shipped one file, libvulkan_radeon.so, and the rest of the
# machine kept Debian's Mesa. Two drivers on one board, and the desktop never
# saw our work. This builds the full stack (OpenGL, EGL, GBM, Vulkan, VA) into
# /opt/skillfish-gfx1013 so the whole 64-bit system can be pointed at it with a
# single ld.so.conf.d line.
#
# ⚠️ THE PREFIX IS PART OF THE BUILD. The DRI search path is compiled in, so
# our libEGL/libGLX/libgbm look for radeonsi_dri.so under our prefix. Moving the
# tree after the build breaks OpenGL in a way that looks like a driver bug.
#
# ⚠️ -Damd-use-llvm=false IS NOT OPTIONAL. Turning LLVM on for radeonsi also
# links RADV against libLLVM.so.<n>, which does not exist inside the flatpak
# sandbox the games run in: the Vulkan loader then drops our ICD IN SILENCE and
# the game starts on the runtime's driver. It only shows up in a
# measurement. RADV compiles shaders with ACO; LLVM there is
# dead weight.
#
# ⚠️ libdir MUST stay lib/x86_64-linux-gnu. That directory goes into
# /etc/ld.so.conf.d, and ldconfig tags every entry with its architecture: a
# 32-bit process looking for libvulkan_radeon.so skips ours and keeps finding
# Debian's i386 one. That is what lets 32-bit Proton games keep working.
set -u
VER="${1:-26.3.3}"
# ⚠️ THE LLVM IS CHOSEN, NOT FOUND. meson takes whatever `llvm-config` answers,
# and on the build VM that was LLVM 21 while Debian had moved its own Mesa to
# 22 (21/09/2026). Our libraries then pinned libllvm21 on every board, an
# orphan waiting for autoremove (issue #97). The version is passed to meson
# through a native file, so a second LLVM installed for something else cannot
# change what we ship.
LLVM="${2:-22}"
command -v "llvm-config-$LLVM" >/dev/null || { echo "llvm-config-$LLVM missing: apt install llvm-$LLVM-dev"; exit 1; }
CORTO=$(echo "$VER" | tr -d .)
REPO=~/bc250-fsr4
SORG=~/mesa-fsr4-src
BUILD=~/mesa-completa-$CORTO-build
STAGE=~/mesa-completa-$CORTO
PREFISSO=/opt/skillfish-gfx1013
TAG=mesa-$VER
# The FSR4 patch comes from dmorazasanchez/bc250-fsr4 (v3, written on Mesa
# 26.2). When Mesa moves the code around it, we keep a rebased copy next to
# this script, named after the Mesa series, and that copy wins.
FSR4="$REPO/bc250-fsr4-v3.patch"
QUI=$(cd "$(dirname "$0")" && pwd)
[ -f "$QUI/bc250-fsr4-v3-${VER%.*}.patch" ] && FSR4="$QUI/bc250-fsr4-v3-${VER%.*}.patch"
exec > >(tee ~/mesa-completa-$CORTO.log) 2>&1
rm -f ~/mesa-completa-$CORTO.fatto

cd "$SORG" || exit 1
git checkout -q -- .
git checkout -q "$TAG" || { echo "I do not have the tag $TAG: run git fetch --tags"; exit 1; }
echo "=== $(date +%H:%M:%S) source $(git describe --tags 2>/dev/null || echo $TAG), patch FSR4 $(cd $REPO && git log -1 --format=%h), file $(basename "$FSR4")"
git apply --check --exclude=src/amd/common/ac_gpu_info.c "$FSR4" || { echo "the FSR4 patch does not apply: stopping"; exit 1; }
git apply --exclude=src/amd/common/ac_gpu_info.c "$FSR4" && echo "    FSR4 v3 applied (without ac_gpu_info.c)"

# gl_SubgroupID and gl_LocalInvocationIndex on the graphics queue (see the patch
# header): without it FSR 4 can flicker until the next restart. It touches the
# cache key of RADV, so it is kept per Mesa series like the FSR4 one.
WAVE="$QUI/bc250-wave-id-${VER%.*}.patch"
[ -f "$WAVE" ] || { echo "no $(basename "$WAVE"): rebase it on Mesa ${VER%.*} first"; exit 1; }
git apply "$WAVE" || { echo "the wave ID patch does not apply: stopping"; exit 1; }
echo "    wave IDs of compute shaders: $(basename "$WAVE")"

echo "=== $(date +%H:%M:%S) code compute in ac_gpu_info.c"
python3 - <<'PY'
f = "src/amd/common/ac_gpu_info.c"
t = open(f).read()
v1 = """      /* GFX1013 is known to have broken compute queue */
      if (ip_type == AMD_IP_COMPUTE && device_info->family == FAMILY_NV &&
          ASICREV_IS(device_info->external_rev, GFX1013))
         return false;
"""
n1 = """      /* GFX1013: the compute queues are exposed. Needs a kernel with the
       * queue lifecycle fixes (our patches 0130/0131): on a stock kernel they
       * hang the GPU. Fix by DryhoppedIPA/bc250-gfx1013-fix (MIT).
       */
"""
v2 = """   info->has_async_compute_threadgroup_bug = info->family == CHIP_ICELAND ||
                                             info->family == CHIP_TONGA;"""
n2 = """   info->has_async_compute_threadgroup_bug = info->family == CHIP_ICELAND ||
                                             info->family == CHIP_TONGA ||
                                             info->family == CHIP_GFX1013;"""
v3 = """            ASICREV_IS(device_info->external_rev, NAVI14)))
         info->ip[AMD_IP_GFX].ver_minor = info->ip[AMD_IP_COMPUTE].ver_minor = 1;"""
n3 = """            ASICREV_IS(device_info->external_rev, NAVI14) ||
            ASICREV_IS(device_info->external_rev, GFX1013)))
         info->ip[AMD_IP_GFX].ver_minor = info->ip[AMD_IP_COMPUTE].ver_minor = 1;"""
# Upstream took the ver_minor change in Mesa 26.3 (e3ac5454af48), with its own
# indentation: compare without whitespace so it is recognised as already there.
squash = lambda x: "".join(x.split())
for v, n, nome in ((v1, n1, "compute queues exposed"), (v2, n2, "threadgroup bug"), (v3, n3, "GFX10.1 (ver_minor)")):
    if n in t or squash(n) in squash(t):
        print("    %s: already there" % nome)
        continue
    if v not in t:
        raise SystemExit("    %s: context not found, stopping" % nome)
    t = t.replace(v, n, 1)
    print("    %s: applied" % nome)
open(f, "w").write(t)
PY
[ $? -eq 0 ] || exit 1

echo "=== $(date +%H:%M:%S) meson setup, LLVM $("llvm-config-$LLVM" --version)"
rm -rf "$BUILD" "$STAGE"
NATIVE=$(mktemp --suffix=.ini)
printf "[binaries]\nllvm-config = '%s'\n" "$(command -v "llvm-config-$LLVM")" > "$NATIVE"
# ⚠️ -Dlmsensors=disabled, SAID OUT LOUD. meson turns lmsensors on by itself
# whenever libsensors-dev happens to be on the build VM, and 26.12.1 (Mesa
# 26.3.1) shipped that way: libgallium, dri_gbm, libEGL_mesa and libGLX_mesa
# gained NEEDED libsensors.so.5, for nothing but the Gallium HUD's sensor
# graphs. What we ship must not depend on what the build VM had installed that
# day, and anything that loads these libraries where libsensors is absent (the
# freedesktop runtime has none) fails to load them at all.
# -Ddisplay-info=disabled: only Vulkan drawing straight on a screen, with no desktop,
# reads the EDID through it. Its library has a different name in Debian 13 and in sid,
# and the sandbox of the games has none.
meson setup "$BUILD" "$SORG" \
    --native-file "$NATIVE" \
    -Dprefix=$PREFISSO \
    -Dlibdir=lib/x86_64-linux-gnu \
    -Dbuildtype=release \
    -Dwrap_mode=nodownload \
    -Dplatforms=x11,wayland \
    -Dvulkan-drivers=amd \
    -Dgallium-drivers=radeonsi,zink,softpipe,llvmpipe \
    -Dllvm=enabled -Dshared-llvm=enabled -Damd-use-llvm=false \
    -Dglvnd=enabled \
    -Degl=enabled -Dgbm=enabled -Dglx=dri -Dopengl=true -Dgles2=enabled \
    -Dvideo-codecs=all \
    -Dgallium-va=enabled \
    -Dlmsensors=disabled \
    -Ddisplay-info=disabled \
    -Db_ndebug=true || { echo "meson setup failed"; exit 1; }

echo "=== $(date +%H:%M:%S) compiling"
ninja -C "$BUILD" -j 20 || { echo "the build failed"; exit 1; }

echo "=== $(date +%H:%M:%S) installing into the stage"
DESTDIR="$STAGE" ninja -C "$BUILD" install || exit 1

echo "=== $(date +%H:%M:%S) done"
find "$STAGE" -name '*.so*' -printf '%s\t%P\n' | sort -k2 | head -40
echo "--- version inside the libraries:"
strings "$STAGE$PREFISSO/lib/x86_64-linux-gnu/libvulkan_radeon.so" | grep -oE 'Mesa 26[^"]*' | head -1
strings "$STAGE$PREFISSO/lib/x86_64-linux-gnu/dri/radeonsi_dri.so" 2>/dev/null | grep -oE 'Mesa 26[^"]*' | head -1
echo "--- total: $(du -sh "$STAGE" | cut -f1)"
date > ~/mesa-completa-$CORTO.fatto
