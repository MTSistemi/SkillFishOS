#!/bin/bash
# Install Sunshine, the game streaming host. The client is Moonlight, on a phone,
# a TV or another PC.
#
# Sunshine is not in Debian, so the official package comes from the releases of
# the project on GitHub, checked against the digest GitHub publishes with it.
# Capabilities, udev rules and kernel modules are the package's own business.
#
#     sudo bash install-sunshine.sh
#     sudo SUNSHINE_DEB=/path/to/sunshine.deb bash install-sunshine.sh
set -euo pipefail
API=${SUNSHINE_API:-https://api.github.com/repos/LizardByte/Sunshine/releases/latest}
UNIT=app-dev.lizardbyte.app.Sunshine.service

L() { printf '%s' "$2"; }
Lf() { shift; _f="$1"; shift; printf "$_f" "$@"; }
[ -r /usr/local/lib/skillfish/lang.sh ] && . /usr/local/lib/skillfish/lang.sh
stop() { echo "$1" >&2; exit 1; }

fetch() {   # fetch <url> <file> <sha256, or nothing>
    curl -fsSL --retry 3 -o "$2" "$1" ||
        stop "$(L 'Scaricamento non riuscito: controlla la rete.' 'Download failed: check the network.')"
    [ -z "$3" ] || echo "$3  $2" | sha256sum -c --quiet - >/dev/null 2>&1 ||
        stop "$(L "Il file scaricato non è quello pubblicato: non lo installo." 'The downloaded file is not the published one: not installing it.')"
}

# The package is made for Debian trixie, and sid drops an old library as soon as
# its own programs have moved on: libminiupnpc18 became 21, OpenSSL 3 is making
# room for 4. The old ones live beside the new, so what is missing comes from
# trixie, through apt: a private set of lists, checked with Debian's own keys.
missing() {  # missing <deb>: what it depends on and no source here has any more
    dpkg-deb -f "$1" Depends | tr ',' '\n' | sed 's/([^)]*)//g; s/:[a-z0-9]*//g; s/|/ /g' |
        while read -r first others; do
            for p in $first $others; do
                # a real package, or a name another one provides (libcurl4)
                ! LC_ALL=C apt-cache policy "$p" | grep -q 'Candidate: [^(]' || continue 2
                [ -z "$(LC_ALL=C apt-cache showpkg "$p" | sed '1,/^Reverse Provides/d')" ] || continue 2
            done
            [ -z "$first" ] || echo "$first"
        done
}

from_trixie() {  # from_trixie <package>...: the files go in $WORK/trixie
    mkdir -p "$WORK/trixie" "$WORK/apt/lists/partial" "$WORK/apt/cache/archives/partial"
    # apt downloads as its own user. Open to everyone, anyone could add a package.
    chown _apt "$WORK/trixie" 2>/dev/null || true
    echo 'deb [target=Packages lang=none signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://deb.debian.org/debian trixie main' \
        > "$WORK/apt/sources.list"
    # An empty status file: here only trixie counts, not what is installed.
    local opts=(-o Dir::State::status=/dev/null -o "Dir::Etc::SourceList=$WORK/apt/sources.list" -o Dir::Etc::SourceParts=/dev/null \
        -o Dir::Etc::Preferences=/dev/null -o Dir::Etc::PreferencesParts=/dev/null \
        -o "Dir::State::Lists=$WORK/apt/lists" -o "Dir::Cache=$WORK/apt/cache")
    apt-get "${opts[@]}" update && (cd "$WORK/trixie" && apt-get "${opts[@]}" download "$@")
}

[ "$(id -u)" = 0 ] || stop "$(L 'Serve root: usa sudo.' 'This needs root: use sudo.')"
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
chmod 0755 "$WORK"      # apt reads the files as its own user

if [ -n "${SUNSHINE_DEB:-}" ]; then
    DEB=$(readlink -f "$SUNSHINE_DEB")
else
    curl -fsSL --retry 3 -o "$WORK/release.json" "$API" ||
        stop "$(L 'Scaricamento non riuscito: controlla la rete.' 'Download failed: check the network.')"
    # Trixie first, then any Debian, then the newest Ubuntu.
    read -r URL SHA < <(python3 -I - "$WORK/release.json" <<'PY'
import json, sys
best = None
for a in json.load(open(sys.argv[1])).get("assets", []):
    n = a["name"].lower()
    if n.endswith(".deb") and ("amd64" in n or "x86_64" in n):
        rank = ("trixie" in n, "debian" in n, n)
        if best is None or rank > best[0]:
            best = (rank, a)
if best:
    digest = best[1].get("digest") or ""
    print(best[1]["browser_download_url"], digest[7:] if digest.startswith("sha256:") else "")
PY
    ) || true
    [ -n "${URL:-}" ] || stop "$(L 'La versione pubblicata non ha un pacchetto per questo sistema.' 'The published release has no package for this system.')"
    DEB=$WORK/sunshine.deb
    fetch "$URL" "$DEB" "${SHA:-}"
fi

apt-get update
SET=("$DEB")
if ! apt-get install -s "$DEB" >/dev/null 2>&1; then
    mapfile -t OLD < <(missing "$DEB")
    if [ "${#OLD[@]}" -gt 0 ]; then
        from_trixie "${OLD[@]}" ||
            stop "$(L 'Scaricamento non riuscito: controlla la rete.' 'Download failed: check the network.')"
        SET+=("$WORK/trixie/"*.deb)
    fi
fi
apt-get install -y "${SET[@]}"

# Sunshine belongs to the person at the screen: it starts with their desktop.
WHO=${SKILLFISH_USER:-${SUDO_USER:-}}
if [ -n "$WHO" ] && [ "$WHO" != root ] && [ -d "/run/user/$(id -u "$WHO")" ] &&
   runuser -u "$WHO" -- env XDG_RUNTIME_DIR="/run/user/$(id -u "$WHO")" \
       systemctl --user enable --now "$UNIT"; then
    L 'Fatto: Sunshine è acceso e parte da solo con il desktop.' 'Done: Sunshine is running and starts with the desktop.'
else
    L "Fatto. Apri Sunshine dal menu delle applicazioni." 'Done. Open Sunshine from the applications menu.'
fi
echo
Lf 'Apri subito %s e scegli nome utente e password: finché non lo fai, può farlo chiunque nella tua rete.\n' \
   'Open %s now and choose a user name and password: until you do, anyone on your network can.\n' https://localhost:47990
