#!/bin/bash
# Looks for credentials in the files about to leave the house.
#
# WHY IT EXISTS
# On 16/08/2026 the container's root password ended up on GitHub, which is a
# PUBLIC repository, inside scripts/sincronizza-ghpages.py. It stayed there four
# days. Nobody saw it because nobody was looking: CodeQL looks for defects in
# code, and GitHub's automatic detection recognizes the known FORMATS of tokens
# (ghp_, AWS keys) — not just any password.
#
# ⚠️ THIS FILE CONTAINS NO SECRET, and must never contain one.
# The detector in slim-iso.sh searched for the real password, so it contained
# it: it was a leak itself, and on top of that would not have found a script
# with a DIFFERENT password. Here we look for the SHAPE of a credential.
#
#   usage:  scripts/controlla-segreti.sh            the whole tracked tree
#           scripts/controlla-segreti.sh --da-spedire   only what is not on origin
set -u
cd "$(dirname "$0")/.."

# The shapes. No values, only structures.
#   password="…"            a hand-written password (with quotes:
#                           password=VARIABILE has no quotes and is fine)
#                           ⚠️ in the example above the dots are ONE character on
#                           purpose: the shape wants at least six characters
#                           between the quotes, so this line does not flag itself.
#                           With «qualcosa» instead of the dots, the hook blocked
#                           the push because of its own documentation.
#   sshpass                 the classic way to pass a password to ssh
#   BEGIN ... PRIVATE KEY   a private key
#   ghp_ / github_pat_      GitHub tokens
#   AKIA...                 AWS keys
# ⚠️ The value must be a LITERAL: a quote right after the equals sign, then
# characters that are NOT $ (a variable), / (a path) or < (a placeholder).
# `password=VARIABILE` has no quotes and is perfectly fine — it is exactly what
# we want the code to do.
FORME='(password|passwd|passphrase)[[:space:]]*=[[:space:]]*["'"'"'][^"'"'"'$/<][^"'"'"']{5,}["'"'"']|sshpass[[:space:]]+-p|BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}'

# What is NOT a secret even if it looks like one: placeholders in help messages,
# and examples in the documentation.
# What is NOT a secret even if it looks like one:
#   - placeholders in help messages
#   - lines that SEARCH for passwords (this file, and the slim-iso filter):
#     a detector that flags the other detectors is useless
#   - /etc/passwd, which is a file
#   - CONCATENATED strings: `"...&password=" + variabile` builds a URL, and the
#     value is not in the file. They are recognized by the + next to a quote
#     (seen in apps/dashboard/web/app.js, which composes the KVM address).
INNOCUI='<la password|<password>|LA-TUA-PASSWORD|esempio|example|xxxxx|\*\*\*\*|grep|etc/passwd|FORME=|INNOCUI=|"[[:space:]]*\+|\+[[:space:]]*"'

# ⚠️ iso/chroot and iso/cache are copies of the built system, not our stuff:
# they hold thousands of third-party files and do not end up in the repository.
ESCLUSI=(':!iso/chroot' ':!iso/cache' ':!*.iso' ':!*.deb' ':!*.png' ':!*.jpg' ':!*.woff2')

if [ "${1:-}" = "--da-spedire" ]; then
    BASE=$(git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}' 2>/dev/null || echo "")
    if [ -z "$BASE" ]; then
        echo "nessun ramo remoto: controllo tutto l'albero"
        TROVATE=$(git grep -nEI "$FORME" -- . "${ESCLUSI[@]}" 2>/dev/null || true)
    else
        echo "controllo solo cio' che non e' ancora su $BASE"
        TROVATE=$(git diff -U0 "$BASE"..HEAD -- . "${ESCLUSI[@]}" 2>/dev/null \
                  | grep '^+' | grep -vE '^\+\+\+' | grep -nEI "$FORME" || true)
    fi
else
    TROVATE=$(git grep -nEI "$FORME" -- . "${ESCLUSI[@]}" 2>/dev/null || true)
fi

# via i segnaposto
TROVATE=$(printf '%s\n' "$TROVATE" | grep -vEi "$INNOCUI" | grep -v '^$' || true)

if [ -n "$TROVATE" ]; then
    echo
    echo "⚠️  CREDENZIALI TROVATE — non spedire:"
    printf '%s\n' "$TROVATE" | cut -c1-140 | sed 's/^/   /'
    echo
    echo "   Le credenziali vanno in ~/.skillfishos/deploy.env, che sta FUORI dal"
    echo "   repository, e si leggono da li' (vedi scripts/sincronizza-ghpages.py)."
    exit 1
fi

echo "nessuna credenziale nei file: si puo' spedire"
exit 0
