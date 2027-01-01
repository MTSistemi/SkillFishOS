#!/bin/bash
# Publishes one or more .deb files to the SkillFishOS repo (codename: skillfishos).
# Installed on the repo host as /opt/skillfishos-repo/publish.sh
set -e
BASE=/srv/skillfishos-repo
CODENAME=skillfishos
if [ $# -eq 0 ]; then echo "usage: $0 file1.deb [file2.deb ...]"; exit 1; fi
for f in "$@"; do
  echo ">> includedeb $f"
  reprepro -b "$BASE" includedeb "$CODENAME" "$f"
done
echo ">> repo contents:"
reprepro -b "$BASE" list "$CODENAME"
