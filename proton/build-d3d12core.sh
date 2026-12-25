#!/bin/bash
# build-d3d12core.sh GE-TAG [OUT] : rebuild d3d12core.dll of a GE-Proton release
# with our fix, from the same vkd3d-proton commit and with the same patches of GE.
#
# Needs git, meson, ninja, glslang-tools and mingw-w64 (posix threads).
# With TESTS=1 the test program is built too (OUT/d3d12-test.exe).
set -euo pipefail
TAG=${1:?usage: build-d3d12core.sh GE-TAG [OUT]}
OUT=$(realpath -m "${2:-d3d12core-$TAG}")
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=/tmp/skillfish-d3d12core; rm -rf "$WORK"; mkdir "$WORK"      # fixed: the path ends up in the library
trap 'rm -rf "$WORK"' EXIT

git clone -q --depth 1 -b "$TAG" https://github.com/GloriousEggroll/proton-ge-custom "$WORK/ge"
COMMIT=$(git -C "$WORK/ge" ls-tree HEAD vkd3d-proton | awk '{print $3}')
[ -n "$COMMIT" ] || { echo "no vkd3d-proton in $TAG" >&2; exit 1; }
git clone -q https://github.com/HansKristian-Work/vkd3d-proton "$WORK/src"
cd "$WORK/src"
git checkout -q "$COMMIT"
git submodule update -q --init --recursive
for p in "$WORK"/ge/patches/vkd3d-proton/*.patch "$HERE"/patches/*.patch; do
    echo "== ${p##*/}"
    patch -p1 --no-backup-if-mismatch < "$p"
done
for a in 64 32; do
    meson setup --cross-file "build-win$a.txt" --buildtype release --strip --prefix "$WORK/i$a" \
        -Denable_tests="$([ "${TESTS:-0}" = 1 ] && [ $a = 64 ] && echo true || echo false)" "$WORK/b$a" > /dev/null
    ninja -C "$WORK/b$a" install | tail -n 1
    install -D -m 644 "$WORK/i$a/bin/d3d12core.dll" "$OUT/$a/d3d12core.dll"
done
[ "${TESTS:-0}" != 1 ] || install -m 755 "$WORK/b64/tests/d3d12.exe" "$OUT/d3d12-test.exe"
echo "$TAG vkd3d-proton $COMMIT" > "$OUT/source.txt"
(cd "$OUT" && sha256sum 64/d3d12core.dll 32/d3d12core.dll | tee SHA256SUMS)
# what the Control Center carries (apps/control-center/sfcc/protonfix)
tar -C "$OUT" --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -cJf "$OUT/$TAG.tar.xz" \
    64/d3d12core.dll 32/d3d12core.dll source.txt
ls -l "$OUT/$TAG.tar.xz"
