#!/bin/bash
# Build the BC-250 VA-API encoder from our fork.
#
#     build-encoder.sh [ramo]
#         esempio: build-encoder.sh fix/hevc-rate-control
#
# The driver encodes H.264 and HEVC with Vulkan compute shaders on the 40 CUs,
# because the BC-250 has no usable video engine. Upstream is simpmix's
# bc250-encoding-decoding-fix (GPL-3.0-only); we build our fork, which carries
# nine fixes sent back as pull requests 21 and 22 - without them HEVC segfaults
# on the first frame and, once it stops crashing, produces a picture no decoder
# reproduces.
#
# ⚠️ THE PREFIX IS NOT A DETAIL. The shaders are looked up at a path compiled
# into the library, which CMake derives from CMAKE_INSTALL_PREFIX. With the
# default they would end up in /usr/local/share, where a Debian package does not
# write: we build with prefix /usr and the shaders go to
# /usr/share/bc250/shaders, where the library finds them on its own.
#
# ⚠️ Tests are deliberately not built: on some versions they miss some includes
# and make the whole build fail, while the library is perfectly fine.
set -eu
RAMO="${1:-fix/hevc-rate-control}"
ORIGINE=https://github.com/MTSistemi/bc250-encoding-decoding-fix.git
LAVORO=~/encoder-bc250
ALBERO=$LAVORO/costruito

for c in cmake glslangValidator pkg-config; do
    command -v "$c" >/dev/null || { echo "$c is missing" >&2; exit 1; }
done
for l in libva libdrm vulkan; do
    pkg-config --exists "$l" || { echo "the development package $l is missing" >&2; exit 1; }
done

if [ -d "$LAVORO/sorgente/.git" ]; then
    git -C "$LAVORO/sorgente" fetch --depth 1 origin "$RAMO"
    git -C "$LAVORO/sorgente" checkout -q FETCH_HEAD
else
    rm -rf "$LAVORO/sorgente"
    mkdir -p "$LAVORO"
    git clone --depth 1 --branch "$RAMO" "$ORIGINE" "$LAVORO/sorgente"
fi

COMMIT=$(git -C "$LAVORO/sorgente" rev-parse --short HEAD)
echo ">>> branch $RAMO, commit $COMMIT"

rm -rf "$ALBERO"
cmake -S "$LAVORO/sorgente/approach1-compute-encoder" -B "$ALBERO" \
      -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr >/dev/null
cmake --build "$ALBERO" -j"$(nproc)" --target bc250_drv_video compile_shaders

[ -f "$ALBERO/bc250_drv_video.so" ] || { echo "the library was not built" >&2; exit 1; }
N=$(ls "$ALBERO"/*.spv 2>/dev/null | wc -l)
[ "$N" -ge 9 ] || { echo "only $N shaders compiled, 9 are needed" >&2; exit 1; }

echo "$COMMIT" > "$LAVORO/commit.txt"
echo ">>> ready: $ALBERO ($(stat -c %s "$ALBERO/bc250_drv_video.so") bytes, $N shaders)"
echo ">>> next: package-encoder.sh"
