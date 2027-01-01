#!/bin/bash
# Removes from the ISO what has nothing to do with SkillFishOS.
#
# WHY
# 26.06.3-rc2 weighs 10.19 GB against 6.66 GB of 26.06. I blamed the flatpaks
# first and then /root: wrong both times. The answer only came by mounting the
# two images and comparing their content:
#
#   +3.10 GB  /var/lib/systemd     <- the cause
#   +0.68 GB  /usr/libexec/gcc
#   +0.19 GB  /usr/lib/jvm
#   +0.15 GB  /var/lib/flatpak     <- it was not them
#
# In /var/lib/systemd/coredump were five core dumps left by our emulator tests:
# 1.6 GB of Ryujinx, 826 and 767 MB of eden, plus python3 and plasmashell. The
# default systemd configuration keeps them up to 10% of the disk with no
# per-file limit, and since the image is built from the live system, those
# gigabytes end up in everyone's ISO.
#
# The real cure is the cap in system/etc/systemd/coredump.conf.d/10-skillfish.conf,
# shipped by skillfish-base, which stops them piling up again. Here we just
# remove them from the image.
#
# THE APT CACHE, WHICH EGGS THINKS IT EXCLUDES AND DOES NOT
# The default eggs exclude.list has this line:
#
#     var/cache/* var/lib/aide/*
#
# two patterns on the same line. mksquashfs reads the file one pattern per line,
# so it looks for a path literally called "var/cache/* var/lib/aide/*" and never
# finds it: /var/cache goes whole into the image, 601 MB of which 509 are apt
# cache. Here we rewrite the entries that matter one per line.
#
# We do not exclude all of /var/cache: swcatalog (47 MB) is the AppStream
# catalogue that fills the software store. Removing it would give an empty store
# to whoever boots the live without network, a visible regression to save 47 MB.
#
# THE /root RULES ARE REDUNDANT, AND STAY ON PURPOSE
# eggs already excludes root/* and root/.* by itself, unless given
# --includeRootHome, and we run `eggs produce -n -N -K ... --basename=...`
# without that flag: verified by mounting the ISO, /root is empty in it. So the
# rules below do not recover a single byte. I leave them as a net: if one day
# someone adds -i to the command line for any reason, without these rules the
# public image would get 5 GB of Unsloth environment, the LLM weights,
# /root/.ssh, the shell history and about twenty test scripts with the board,
# SourceForge and OVH passwords in clear text. They cost nothing and cover a
# mistake that would be serious.
#
# WHAT IS **NOT** TOUCHED
# /root/bc250_smu_oc, /root/bc250_memcfg and /root/bench must NOT be excluded:
# skillfish-tuner-helper and skillfish-thermal-guard look for them there with
# the path written inside. Today the Tuner works on installed systems only
# because /root ends up in the ISO - a fragile dependency to be fixed by moving
# those programs to /opt and packaging them, but that is a separate job: doing
# it here would risk breaking the overclock to gain 6 MB.
#
# Usage:  sudo bash slim-iso.sh          shows and applies
#       sudo bash slim-iso.sh --dry    only shows
set -u

# ⚠️ NOT /etc/penguins-eggs.d/exclude.list: eggs REGENERATES it from its own
# template at every produce, and whatever is added disappears. Verified on
# 16/08/2026 in the worst way: the rules were there, the file looked right, and
# the excluded code was still in the produced ISO. The files in exclude.list.d/
# instead are concatenated by eggs and survive.
EXCL=/etc/penguins-eggs.d/exclude.list.d/skillfish.list
DRY=0
[ "${1:-}" = "--dry" ] && DRY=1

MARK_A="# --- SkillFishOS: fuori dall'immagine (slim-iso.sh) ---"
MARK_B="# --- fine SkillFishOS ---"

# Paths are relative to the root, like all the others in exclude.list.
read -r -d '' RULES <<'EOF'
var/lib/systemd/coredump/*
var/cache/apt/archives/*
var/cache/apt/apt-file/*
var/cache/apt/pkgcache.bin
var/cache/apt/srcpkgcache.bin
var/cache/cups/*
var/cache/man/*
var/cache/snapd/*
root/.unsloth/*
root/.unsloth
root/models/*
root/models
root/.npm/*
root/.bun/*
root/.local/share/uv/*
root/sfx-src/*
root/waydroid_script/*
root/skillfish-apt/*
root/cyan-skillfish-governor/*
root/*.sh
root/*.py
root/*.log
root/*.json
root/.attic/*
root/.ssh/*
root/.gnupg/*
root/.bash_history
root/.python_history
root/.wget-hsts
root/.lesshst
root/.viminfo
home/*/.ssh/*
home/*/.bash_history
home/*/.python_history
# --- Third-party code with no licence: it cannot be in an image we
# --- distribute. In place of bc250_memcfg there is skillfish-memcfg, ours and
# --- GPL-3.0, inside skillfish-base.
opt/bc250_memcfg/*
opt/bc250_memcfg
opt/bc250-cu-ref/*
opt/bc250-cu-ref
root/bc250_memcfg/*
root/bc250_memcfg
# --- My development environment on the board: not product.
opt/aider-venv/*
opt/aider-venv
opt/dockge/*
opt/dockge
opt/realesrgan/*
opt/realesrgan
EOF

echo "=== quello che togliamo DAVVERO dall'immagine ==="
tot=0
for p in /var/lib/systemd/coredump; do
    [ -e "$p" ] || continue
    kb=$(du -sx -k "$p" 2>/dev/null | cut -f1)
    tot=$((tot + kb))
    printf "   %-38s %8s\n" "$p" "$(du -sxh "$p" 2>/dev/null | cut -f1)"
done
printf "   recuperato:                            %s\n" \
    "$(awk -v k=$tot 'BEGIN{printf "%.2f GB", k/1048576}')"

echo
echo "=== e quello che eggs escludeva gia' da solo (regole di scorta) ==="
red=0
for p in /root/.unsloth /root/models /root/.npm /root/.bun \
         /root/sfx-src /root/waydroid_script /root/skillfish-apt /root/cyan-skillfish-governor; do
    [ -e "$p" ] || continue
    red=$((red + $(du -sx -k "$p" 2>/dev/null | cut -f1)))
    printf "   %-38s %8s\n" "$p" "$(du -sxh "$p" 2>/dev/null | cut -f1)"
done
n=$(ls -1 /root/*.sh 2>/dev/null | wc -l)
echo "   script di prova sotto /root:            $n file"
printf "   gia' fuori dall'immagine:              %s (nessun guadagno, e' una rete)\n" \
    "$(awk -v k=$red 'BEGIN{printf "%.1f GB", k/1048576}')"

echo
echo "=== metto al riparo gli script che contengono credenziali ==="
# Moved, not deleted: they are things that might still be useful, and .attic is
# excluded from the image anyway. Deleting is irreversible, moving is not.
mkdir -p /root/.attic
moved=0
for f in /root/*.sh; do
    [ -f "$f" ] || continue
    # ⚠️ Look for the SHAPE of a credential, not its value. The real password
    # used to be written here: a secret detector containing a secret is
    # nonsense - and it ended up in a public repository. Looking for the shape
    # also catches scripts with a DIFFERENT password, which a list of values
    # would never have found.
    if grep -qIE 'password[[:space:]]*=|passwd[[:space:]]*=|sshpass|PRIVATE KEY|github_pat_|ghp_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}' "$f" 2>/dev/null; then
        if [ "$DRY" = 1 ]; then
            echo "   [dry] $(basename "$f") -> /root/.attic/"
        else
            mv -f "$f" /root/.attic/ && echo "   $(basename "$f") -> /root/.attic/"
        fi
        moved=$((moved + 1))
    fi
done
[ "$moved" = 0 ] && echo "   nessuno (gia' fatto)"

echo
echo "=== aggiorno $EXCL ==="
if [ ! -f "$EXCL" ]; then
    echo "FATAL: manca $EXCL - eggs non e' installato?" >&2
    exit 1
fi
if [ "$DRY" = 1 ]; then
    echo "$RULES" | sed 's/^/   [dry] /'
else
    [ -f "$EXCL.pre-slim" ] || cp "$EXCL" "$EXCL.pre-slim"
    # delimited block: rerunning the script does not duplicate the lines
    if grep -qF "$MARK_A" "$EXCL"; then
        sed -i "/$(printf '%s' "$MARK_A" | sed 's/[][\.*^$/]/\\&/g')/,/$(printf '%s' "$MARK_B" | sed 's/[][\.*^$/]/\\&/g')/d" "$EXCL"
    fi
    { echo "$MARK_A"; echo "$RULES"; echo "$MARK_B"; } >> "$EXCL"
    echo "   scritte $(echo "$RULES" | wc -l) regole (backup in $EXCL.pre-slim)"
fi

echo
echo "=== compressione dell'immagine ==="
# CAUTION: the `compression:` key in eggs.yaml does NOT count.
#
# I fell for it: I had set it to "xz -Xbcj x86 -b 1M" and the command eggs
# actually ran was `-comp zstd -b 1M -Xcompression-level 3`. Compression is
# decided by a FLAG of `eggs produce`, not by the configuration file:
#
#   (no flag)       zstd -Xcompression-level 3      fast and large
#   -S --standard   xz -b 1M
#   -p --pendrive   zstd -b 1M -Xcompression-level 15
#   -m --max        xz -Xbcj x86 -b 1M              <- the one we want
#
# So the line that counts is in scripts/build-iso.sh: `eggs produce -n -N -m`.
# We write the value in eggs.yaml anyway, for consistency and in case someone
# runs eggs by hand without flags, but it is not what decides.
#
# The measurement that led to choosing -m, taken on the board on a sample of
# 641 MB of binaries (/usr/bin):
#
#   -comp xz                       190.0 MB   14 s   <- what we do now
#   -comp xz -Xbcj x86             180.0 MB   28 s   -5.5%
#   -comp xz -Xbcj x86 -b 1M       166.0 MB   36 s   -13.0%
#   -comp zstd -Xcompression-level 19 -b 1M  190.0 MB  21 s   -0.2%
#
# The x86 BCJ filter rewrites the relative addresses of jump instructions into
# absolute form before compressing: on machine code the patterns become much
# more repetitive. The 1 MB block gives xz a larger window to find repetitions
# in. Together they are worth 13% on binaries, less on the rest, but they are
# free: the price is only build time.
#
# zstd at the maximum level is no use: it compresses like default xz but not
# like tuned xz. Fine for who wants a faster boot, not for size.
Y=/etc/penguins-eggs.d/eggs.yaml
WANT='compression: xz -Xbcj x86 -b 1M'
if [ -f "$Y" ]; then
    if grep -qF "$WANT" "$Y"; then
        echo "   gia' impostata: $(grep '^compression:' "$Y")"
    elif [ "$DRY" = 1 ]; then
        echo "   [dry] $(grep '^compression:' "$Y")  ->  $WANT"
    else
        [ -f "$Y.pre-comp" ] || cp "$Y" "$Y.pre-comp"
        sed -i "s|^compression:.*|$WANT|" "$Y"
        echo "   impostata: $(grep '^compression:' "$Y")"
    fi
else
    echo "   ATTENZIONE: manca $Y"
fi

echo
echo "=== controllo che le cose che servono NON siano state escluse ==="
for keep in /root/bc250_smu_oc /root/bench; do
    if [ -e "$keep" ]; then
        echo "   $keep resta nell'immagine (serve al Tuner)"
    else
        echo "   ATTENZIONE: $keep non esiste - il Tuner non troverebbe i suoi strumenti"
    fi
done
