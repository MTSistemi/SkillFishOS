#!/bin/bash
# Builds the SkillFishOS GRUB: a single one, which carries its own configuration
# inside, and which we then sign with our key.
#
# ⚠️ WHY `grub-mkimage -p /boot/grub` IS NOT ENOUGH. Tried: the grub built that
# way reaches the prompt with $prefix and $root EMPTY. On EFI, GRUB has to work
# out which device it was loaded from to turn «/boot/grub» into
# «(something)/boot/grub», and from an image booted via El Torito it cannot.
# Result: it looks for the configuration nowhere and the user ends up at `grub>`.
#
# ⚠️ AND THE DEBIAN GRUB IS NOT ENOUGH EITHER. Theirs, signed and monolithic, has
# «/EFI/debian» written inside, while eggs writes its configuration to
# «(efi.img)/boot/grub/grub.cfg». Two paths that never meet.
#
# THE SOLUTION: EMBED the configuration into grubx64.efi with
# `grub-mkimage -c`. That configuration always runs, whatever GRUB thinks it is
# and whatever medium it comes from. From there we search for the volume and hand
# over to the real ISO menu.
#
# ⚠️ WE SEARCH BY LABEL, not by UUID. eggs writes a marker /.disk/id/<uuid> that
# changes at every build: tying the GRUB image to it would mean rebuilding and
# re-signing it every time. The volume label is «SkillFishOS» and does not
# change, so the same signed binary works for all images. There is still a
# fallback that looks for a file that exists only on ours.
set -euo pipefail
export LC_ALL=C

W=/root/sb-prova
D=/root/.skillfishos-secureboot
OUT="$W/grub-skf.efi"
mkdir -p "$W"

# ⚠️ THIS CONFIGURATION RUNS BEFORE GRUB LOADS ITS INTERPRETER.
# Before `normal`, GRUB only knows the basic commands: no `if`, no `fi`, not
# even # comments. Tried: it printed a cascade of
#     Unknown command `#'.   Unknown command `if'.   Unknown command `fi'.
# and the error message was always printed, even when the medium had been found.
# So write ONLY commands here, one per line.
#
# The two `search` can be chained without a guard: `--set=root` changes root only
# when it finds something, so the second is simply a fallback.
# `normal` at the end reads $prefix/grub.cfg, that is the real ISO menu.
cat > "$W/grub-dentro.cfg" <<'CFG'
search --no-floppy --set=root --label SkillFishOS
search --no-floppy --set=root --file /live/filesystem.squashfs
set prefix=($root)/boot/grub
normal
CFG

# --- SBAT: without it, shim rejects even a valid signature ------------------
# ⚠️ FOUND BY TESTING, and not obvious at all. Our grub, signed with our key
# ALREADY ENROLLED in the firmware of the test machine, was still rejected with
#     Verification failed: (0x1A) Security Violation
# The signature was good: the .sbat section was missing. A modern shim does not
# only look at who signed, it also looks at the revocation metadata, and a binary
# without it does not pass. Debian's monolithic grub has it: that is why that one,
# signed with the same key, worked and ours did not.
#
# We start from Debian's metadata (we are their grub rebuilt) and add our own
# line. Every distribution does this, and it lets us revoke OUR versions without
# touching theirs.
echo "=== SBAT metadata ==="
objcopy -O binary --only-section=.sbat \
    /usr/lib/grub/x86_64-efi/monolithic/grubx64.efi "$W/sbat-debian.csv" 2>/dev/null
tr -d '\000' < "$W/sbat-debian.csv" | grep -E '^[a-z]' > "$W/sbat.csv"
printf 'grub.skillfishos,1,SkillFishOS,grub2,2.14-3,https://skillfishos.com\n' >> "$W/sbat.csv"
sed 's/^/   /' "$W/sbat.csv"

echo
echo "=== building ==="
# ⚠️ NOT all 293 modules. With all of them the image is 15 MB, and the EFI
# partition has 16 in total, which must also hold shim (1 MB) and MokManager
# (0.9 MB). Here is what is really needed: find the medium, draw the menu with
# our theme, boot the kernel.
MODULI="search search_fs_file search_fs_uuid search_label \
part_gpt part_msdos fat iso9660 ext2 udf \
normal configfile echo test sleep true loadenv \
linux chain halt reboot \
all_video video video_fb efi_gop \
gfxterm gfxterm_background gfxmenu font png jpeg tga bitmap bitmap_scale \
terminal terminfo gettext regexp minicmd ls cat help \
gzio xzio boot bufio datetime disk extcmd file fshelp keystatus \
priority_queue trig read serial"
# ⚠️ grub-mkimage -c, NOT grub-mkstandalone. Both tried: grub-mkstandalone pulls
# in ALL the modules whatever you tell it with --modules, and the image is
# 13-15 MB. It does not fit in the 16 MB EFI partition with shim and MokManager.
# `grub-mkimage -c` embeds the configuration the same way but includes only the
# listed modules.
grub-mkimage -O x86_64-efi -o "$OUT" -c "$W/grub-dentro.cfg" -p /boot/grub \
    --sbat "$W/sbat.csv" \
    $MODULI 2>&1 | head -4 | sed 's/^/   /'
ls -sh "$OUT" | sed 's/^/   /'

echo
echo "=== is the configuration really inside? ==="
if strings -a "$OUT" | grep -q 'label SkillFishOS'; then
    echo "   yes, it can be read inside the binary"
else
    echo "   ⚠️ NO: not found, no point in signing it" >&2
    exit 1
fi
strings -a "$OUT" | grep -E '^/boot/grub$' | sort -u | sed 's/^/   prefix: /'
if objdump -h "$OUT" 2>/dev/null | grep -q '\.sbat'; then
    echo "   .sbat section: present"
else
    echo "   ⚠️ .sbat section MISSING: the shim would reject it even if signed" >&2
    exit 1
fi

echo
echo "=== signing ==="
sbattach --remove "$OUT" >/dev/null 2>&1 || true
sbsign --key "$D/SkillFishOS-SB.key" --cert "$D/SkillFishOS-SB.crt" \
       --output "$OUT.firmato" "$OUT" >/dev/null
mv -f "$OUT.firmato" "$OUT"
sbverify --cert "$D/SkillFishOS-SB.crt" "$OUT" 2>&1 | sed 's/^/   /'
