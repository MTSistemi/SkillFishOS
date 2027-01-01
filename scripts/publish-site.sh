#!/bin/bash
# Send the built website to OVH.
#
#     publish-site.sh
#
# ⚠️ The same TMPDIR as build-site.sh, or an empty folder gets published:
# publish-site.py looks in os.tmpdir()/skillfishos-website-dist and on this
# machine the temporary directory is in the home, not in /tmp (see
# build-site.sh).
set -u
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TMPDIR="${SKILLFISH_TMPDIR:-$HOME/tmp}"
D="$TMPDIR/skillfishos-website-dist"
[ -d "$D" ] || { echo "non c'e' niente da pubblicare in $D: prima build-site.sh" >&2; exit 1; }
N=$(find "$D" -name '*.html' | wc -l)
[ "$N" -ge 50 ] || { echo "solo $N pagine in $D: non pubblico" >&2; exit 1; }
exec python3 "$SRC/scripts/publish-site.py" "$@"
