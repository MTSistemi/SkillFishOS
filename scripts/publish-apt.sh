#!/bin/bash
# Send .deb files to the archive container, sign them into the archive and
# publish, without going through anybody's laptop.
#
#     publish-apt.sh <file.deb> [altri.deb ...]
#     publish-apt.sh --solo-locale <file.deb ...>   add to the archive and stop
#
# ⚠️ THE TWO HALVES ARE SEPARATE ON PURPOSE. `skillfish-rilascio <deb>` signs
# and indexes but keeps everything in the container; `--pubblica` is the action
# that sends it out, to skillfishos.com and the mirror. Whoever wants to look
# before shipping uses --solo-locale.
#
# ⚠️ AND THIS DOES NOT UPDATE GITHUB PAGES. ISOs and installed systems download
# from mtsistemi.github.io: after this, run
# scripts/sync-ghpages.py <versione>.
set -u
CONTAINER="${SKILLFISH_APT:-root@192.168.5.210}"
SOLO_LOCALE=0
if [ "${1:-}" = "--solo-locale" ]; then SOLO_LOCALE=1; shift; fi
[ $# -gt 0 ] || { echo "usage: $0 [--solo-locale] <file.deb> [...]" >&2; exit 2; }

for f in "$@"; do
    [ -f "$f" ] || { echo "cannot find $f" >&2; exit 1; }
done

# Nothing goes out that has not passed the release check on a BC-250 and on an
# x64 install: see tests/release/README.md. --solo-locale only stages inside
# the container, so it may skip the gate; the real publish never does.
if [ "$SOLO_LOCALE" = 0 ]; then
    python3 "$(dirname "$0")/../tests/release/gate.py" "$@" || exit 1
fi

echo ">>> copying $# packages to /srv/incoming"
scp -q -o StrictHostKeyChecking=accept-new "$@" "$CONTAINER:/srv/incoming/" || exit 1

# compare the checksums: a package that arrives half must not get in
IMPRONTE=$(md5sum "$@" | sed 's|[^ ]*/||')
REMOTI=$(ssh -o StrictHostKeyChecking=accept-new "$CONTAINER" "cd /srv/incoming && md5sum $(for f in "$@"; do printf '%q ' "$(basename "$f")"; done)")
if [ "$(printf '%s\n' "$IMPRONTE" | sort)" != "$(printf '%s\n' "$REMOTI" | sort)" ]; then
    echo "the checksums do not match: not publishing" >&2
    exit 1
fi
echo "    checksums match"

NOMI=$(for f in "$@"; do printf '/srv/incoming/%s ' "$(basename "$f")"; done)
# ⚠️ The result is the one of the archive, not of the grep that shortens it.
remote() {
    local filter=$1 rc; shift
    ssh "$CONTAINER" "$@" | grep -E "$filter"
    rc=${PIPESTATUS[0]}
    [ "$rc" = 0 ] || { echo "the archive answered with an error ($rc): stopping here" >&2; exit 1; }
}
remote "added:|put back:|error|ERROR|messo|rimesso|errore|ERRORE" "skillfish-rilascio $NOMI"

if [ "$SOLO_LOCALE" = 1 ]; then
    echo ">>> stays in the container: http://192.168.5.210/apt"
    exit 0
fi
remote "DONE|FATTO|mirror|error|ERROR|errore|ERRORE" "skillfish-rilascio --pubblica"
echo ">>> remember GitHub Pages: scripts/sync-ghpages.py <version>"
