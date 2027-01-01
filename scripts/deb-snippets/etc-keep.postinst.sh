# --- the files put aside by the preinst (scripts/deb-snippets/etc-keep.*.sh)
if [ "$1" = configure ] && [ -d /var/lib/skillfish/etc-keep/@PKG@ ]; then
  sf_k=/var/lib/skillfish/etc-keep/@PKG@
  for sf_f in @FILES@; do
    if [ -e "$sf_k/$sf_f.removed" ]; then
      rm -f "/$sf_f"
    elif [ -e "$sf_k/$sf_f" ] && ! cmp -s "$sf_k/$sf_f" "/$sf_f"; then
      mv -f "/$sf_f" "/$sf_f.dpkg-dist"
      cp -a "$sf_k/$sf_f" "/$sf_f"
      echo "@PKG@: /$sf_f was changed here and stays as it is; ours is in /$sf_f.dpkg-dist"
    fi
  done
  rm -rf /var/lib/skillfish/etc-keep/@PKG@
fi
