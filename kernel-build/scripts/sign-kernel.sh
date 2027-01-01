#!/bin/bash
# Signs the vmlinuz inside the kernel packages with the SkillFishOS Secure Boot
# key, and repacks them.
#
#   sign-kernel.sh <linux-image-*.deb> [altri.deb ...]
#   sign-kernel.sh /root/linux-tkg/DEBS/linux-image-*.deb
#
# WHY. With Secure Boot on (how almost every PC ships) a kernel that nobody
# signed is rejected by shim and the machine does not boot: «Verification failed:
# Security Policy Violation». It is report #53. Signed with OUR key, after the
# user has enrolled it just once, the same kernel boots. Tested on 26/08/2026 on
# VM 953 of the Proxmox at 192.168.5.102: same GRUB prompt, the unsigned kernel
# rejected and the signed one loaded without an error.
#
# ⚠️ SIGNING HARMS NOBODY. With Secure Boot off the signature is ignored and the
# kernel boots as always. So we ALWAYS sign, every edition, with no special cases
# to remember.
#
# ⚠️ THE PRIVATE KEY IS NOT IN THE REPOSITORY and must never end up there. It is
# in /root/.skillfishos-secureboot on the signing machine, with 600 permissions,
# and must be kept like the apt archive key: if it is lost, those who enrolled
# our key no longer get kernels their firmware accepts.
set -euo pipefail
export LC_ALL=C

DIR="${SKF_SB_DIR:-/root/.skillfishos-secureboot}"
KEY="$DIR/SkillFishOS-SB.key"
CRT="$DIR/SkillFishOS-SB.crt"

if [ $# -eq 0 ]; then
    echo "usage: $0 <linux-image-*.deb> [more.deb ...]" >&2
    exit 2
fi
for c in sbsign sbverify sbattach dpkg-deb; do
    command -v "$c" >/dev/null 2>&1 || { echo "$c is missing (apt install sbsigntool)" >&2; exit 1; }
done
if [ ! -f "$KEY" ] || [ ! -f "$CRT" ]; then
    echo "the Secure Boot key is not on this machine: $DIR" >&2
    echo "it lives where signing is done, outside the repository. Bring it here, or sign there." >&2
    exit 1
fi

# ⚠️ `sbverify --list` EXITS 0 EVEN WITHOUT A SIGNATURE: it prints «No signature
# table present» and does not complain. A check based on the exit code says
# «signed» for any file. Look at the text.
firmato_da_noi() {
    sbverify --cert "$CRT" "$1" 2>&1 | grep -q 'Signature verification OK'
}

fatti=0; gia=0; saltati=0
for deb in "$@"; do
    nome=$(basename "$deb")
    case "$nome" in
        linux-image-*) ;;
        *) printf '   %-56s is not an image package, skipping it\n' "$nome"; saltati=$((saltati+1)); continue ;;
    esac
    case "$nome" in
        *-dbg_*) printf '   %-56s debug package, skipping it\n' "$nome"; saltati=$((saltati+1)); continue ;;
    esac
    [ -f "$deb" ] || { echo "   $nome: does not exist" >&2; exit 1; }

    tmp=$(mktemp -d)
    # shellcheck disable=SC2064
    trap "rm -rf '$tmp'" EXIT
    dpkg-deb -R "$deb" "$tmp/x"

    k=$(find "$tmp/x/boot" -maxdepth 1 -name 'vmlinuz-*' 2>/dev/null | head -1)
    if [ -z "$k" ]; then
        printf '   %-56s there is no vmlinuz inside\n' "$nome"
        rm -rf "$tmp"; trap - EXIT; saltati=$((saltati+1)); continue
    fi

    if firmato_da_noi "$k"; then
        printf '   %-56s already signed by us\n' "$nome"
        rm -rf "$tmp"; trap - EXIT; gia=$((gia+1)); continue
    fi

    # Someone else's signature (or half of one) must be removed first, or sbsign
    # appends a second one and some firmware only looks at the first.
    sbattach --remove "$k" >/dev/null 2>&1 || true
    sbsign --key "$KEY" --cert "$CRT" --output "$k.firmato" "$k" >/dev/null
    mv -f "$k.firmato" "$k"
    chmod 0644 "$k"

    firmato_da_noi "$k" || { echo "   $nome: the signature does not verify, not repacking it" >&2; exit 1; }

    # ⚠️ md5sums must be redone: the vmlinuz has changed, and without this
    # `dpkg -V` reports the package as tampered with at every check.
    if [ -f "$tmp/x/DEBIAN/md5sums" ]; then
        ( cd "$tmp/x" && find . -path ./DEBIAN -prune -o -type f -print0 \
            | xargs -0 md5sum 2>/dev/null | sed 's| \./| |' > DEBIAN/md5sums.nuovo \
            && mv -f DEBIAN/md5sums.nuovo DEBIAN/md5sums )
    fi

    dpkg-deb --root-owner-group --build "$tmp/x" "$deb" >/dev/null
    printf '   %-56s signed\n' "$nome"
    fatti=$((fatti+1))
    rm -rf "$tmp"; trap - EXIT
done

echo
echo "   signed now: $fatti   already fine: $gia   skipped: $saltati"

# --- counter-check, opening the real packages -------------------------------
echo
echo "   cross-check (opened again from disk):"
for deb in "$@"; do
    nome=$(basename "$deb")
    case "$nome" in linux-image-*) ;; *) continue ;; esac
    case "$nome" in *-dbg_*) continue ;; esac
    tmp=$(mktemp -d)
    dpkg-deb -x "$deb" "$tmp" 2>/dev/null || { rm -rf "$tmp"; continue; }
    k=$(find "$tmp/boot" -maxdepth 1 -name 'vmlinuz-*' 2>/dev/null | head -1)
    if [ -n "$k" ] && firmato_da_noi "$k"; then
        printf '      %-53s valid signature\n' "$nome"
    else
        printf '      %-53s ⚠️ NOT SIGNED\n' "$nome"
        rm -rf "$tmp"; exit 1
    fi
    rm -rf "$tmp"
done
