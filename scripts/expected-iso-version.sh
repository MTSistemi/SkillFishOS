#!/bin/bash
# Which number the next image must carry.
#
#     expected-iso-version.sh          prints the expected number, e.g. 26.06.5
#     expected-iso-version.sh --ultima prints the last published one, e.g. 26.06.4
#
# ⚠️ THE SOURCE IS SOURCEFORGE, NOT THE DISK. The number of an ISO is +1 on the
# last PUBLISHED one, not on the last one built: test images with high numbers
# remain on the development disk, and picking the first free name makes
# downloaders skip a version and leaves us with two different images of the
# same name.
#
# The comment in iso/build.sh already stated this rule and it was not enough: in
# September 2026 two 26.06.6 images came out while SourceForge had 26.06.4.
# That is why it is now a check and not a sentence.
set -u

RSS="${SKILLFISH_SF_RSS:-https://sourceforge.net/projects/skillfishos/rss?path=/}"

ultima() {
    curl -sfL --max-time 25 "$RSS" \
        | grep -oE 'SkillFishOS-[0-9]+\.[0-9]+\.[0-9]+-Aetherium-' \
        | sed -E 's/^SkillFishOS-//; s/-Aetherium-$//' \
        | sort -V | tail -1
}

U=$(ultima)
if [ -z "$U" ]; then
    echo "non riesco a leggere le versioni pubblicate da $RSS" >&2
    exit 1
fi

if [ "${1:-}" = "--ultima" ]; then
    printf '%s\n' "$U"
    exit 0
fi

# +1 on the last digit. The rest of the number is left alone: 26.06 is the name
# of the release, not a date to update.
TESTA="${U%.*}"
CODA="${U##*.}"
printf '%s.%s\n' "$TESTA" "$((CODA + 1))"
