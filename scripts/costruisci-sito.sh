#!/bin/bash
# Build the website, and refuse to hand over a broken one.
#
#     costruisci-sito.sh            builds and counts what came out
#     pubblica-sito.sh              sends it to OVH (same TMPDIR, see below)
#
# ⚠️ WHY IT COUNTS FILES. A build ending with "Complete!" can leave a site
# without a single stylesheet: it happened building from the Dropbox copy, where
# line endings had been rewritten. The number of CSS files and images is the
# cheapest check that tells a real site from a maimed one, and it lives here and
# not in the head of whoever publishes.
#
# ⚠️ TMPDIR IS NOT A DETAIL. astro.config.mjs writes into
# os.tmpdir()/skillfishos-website-dist. On the VM /tmp is tmpfs, a different
# filesystem from /home: at the end of the build Astro moves files with rename()
# and rename() does not work across filesystems ("EXDEV: cross-device link not
# permitted"). So here TMPDIR is moved inside home, and whoever publishes must
# use the same one: pubblica-sito.sh, which sits next to this, does.
set -u
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TMPDIR="${SKILLFISH_TMPDIR:-$HOME/tmp}"
mkdir -p "$TMPDIR"
DIST="$TMPDIR/skillfishos-website-dist"

cd "$SRC/website" || exit 1
# ⚠️ node_modules BEING THERE DOES NOT MEAN IT IS THE RIGHT ONE. This used to
# run npm ci only when the folder was missing, so on the VM, where it always
# exists, a Dependabot bump merged into package-lock.json never reached the
# build: on 21/09/2026, after PR #88 (astro 7.3.2 -> 7.3.3), the site was built
# and published with astro 7.3.1. The build said "Complete!" all the same.
#
# So the checksum of the lockfile that node_modules was installed from is kept
# inside node_modules, and npm ci runs again whenever it differs.
#
# No fallback to npm install: npm ci fails only when package-lock.json does not
# match package.json, and npm install would then quietly rewrite the lockfile
# and build something the repository does not describe.
LOCKSUM=$(sha256sum package-lock.json | cut -d' ' -f1)
if [ "$(cat node_modules/.skillfish-lock.sha256 2>/dev/null)" != "$LOCKSUM" ]; then
    echo ">>> npm ci (node_modules missing or installed from another package-lock.json)"
    npm ci --no-audit --no-fund || exit 1
    echo "$LOCKSUM" > node_modules/.skillfish-lock.sha256
fi
echo ">>> astro $(node -p 'require("astro/package.json").version')"

rm -rf "$DIST"
echo ">>> astro build (TMPDIR=$TMPDIR)"
npx astro build || exit 1

# /repair.sh is the same file skillfish-base installs as skillfish-repair-desktop.
# It is copied, not kept in website/public, so there is one copy to maintain:
# the machines it is for (issue #87) lost their desktop and cannot install our
# packages until they are repaired, so the website is how it reaches them.
install -m 0644 "$SRC/system/usr/local/bin/skillfish-repair-desktop" "$DIST/repair.sh" || exit 1

HTML=$(find "$DIST" -name '*.html' | wc -l)
CSS=$(find "$DIST" -name '*.css' | wc -l)
IMG=$(find "$DIST" \( -name '*.png' -o -name '*.jpg' -o -name '*.svg' -o -name '*.webp' \) | wc -l)
printf '[costruisci-sito] %s HTML, %s CSS, %s immagini in %s\n' "$HTML" "$CSS" "$IMG" "$DIST"
if [ "$HTML" -lt 50 ] || [ "$CSS" -lt 1 ] || [ "$IMG" -lt 1 ]; then
    echo "[costruisci-sito] NON pubblicare: il sito e' monco" >&2
    exit 1
fi
echo "[costruisci-sito] ok, si pubblica con scripts/pubblica-sito.sh"
