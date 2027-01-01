#!/usr/bin/env python3
"""Repairs orphaned gradient references in the SkillFishSteampunk theme.

Each icon defines its own gradients <prefix>_<suffix> (brass, brassR,
copper, glow, recess, rivet, sh). A generation bug left, in 88 files,
references url(#<OTHER_icon>_<suffix>) that qtsvg >= 6.10.2-9 no longer
resolves -> the element is not painted and the icon looks empty.

Fix: rewrite each orphaned reference using the file's own gradient of the SAME
NAME (same suffix). If the file lacks that suffix, report it and do NOT touch
the file.
"""
import re, sys, pathlib, collections

THEME = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/icons/SkillFishSteampunk"
APPLY = "--apply" in sys.argv

SUFFIXES = ["brassR", "brass", "copper", "glow", "recess", "rivet", "sh"]

def own_prefix(defined):
    """Infers the file's own prefix from the defined ids."""
    cand = collections.Counter()
    for d in defined:
        for s in SUFFIXES:
            if d.endswith("_" + s):
                cand[d[: -(len(s) + 1)]] += 1
                break
    return cand.most_common(1)[0][0] if cand else None

changed = files_changed = skipped = 0
report = []
for f in sorted(pathlib.Path(THEME).rglob("*.svg")):
    txt = f.read_text(encoding="utf-8", errors="replace")
    defined = set(re.findall(r'id="([^"]+)"', txt))
    refs = set(re.findall(r'url\(#([^)]+)\)', txt))
    orphans = sorted(refs - defined)
    if not orphans:
        continue
    prefix = own_prefix(defined)
    if not prefix:
        report.append(f"  SKIP (no prefix can be worked out): {f.name} -> {orphans}")
        skipped += 1
        continue
    new = txt
    local = []
    for o in orphans:
        suf = next((s for s in SUFFIXES if o.endswith("_" + s)), None)
        target = f"{prefix}_{suf}" if suf else None
        if not suf or target not in defined:
            report.append(f"  SKIP ({target or '?'} is not in the file): {f.name} <- #{o}")
            skipped += 1
            continue
        new = new.replace(f"url(#{o})", f"url(#{target})")
        local.append(f"#{o} -> #{target}")
        changed += 1
    if local and new != txt:
        files_changed += 1
        report.append(f"  {f.relative_to(THEME)}: " + ", ".join(local))
        if APPLY:
            f.write_text(new, encoding="utf-8")

print("\n".join(report[:40]))
if len(report) > 40:
    print(f"  ... and {len(report)-40} more lines")
print(f"\n=== {'APPLIED' if APPLY else 'DRY-RUN'}: {files_changed} files, {changed} references rewritten, {skipped} skipped ===")

# Non-zero exit if broken references remain: in dry-run this is the CI guard
# (qtsvg >= 6.10.2-9 does not paint elements with unresolvable paint ->
# empty icons in the menu), with --apply it flags what it could not repair.
if skipped or (files_changed and not APPLY):
    sys.exit(1)
