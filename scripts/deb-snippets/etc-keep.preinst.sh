# --- files in /etc changed by hand (scripts/deb-snippets/etc-keep.*.sh)
# Our packages overwrote them at every update. They are not conffiles, because
# dpkg asks a question about those, and an update started where nobody can answer
# stops there with the package half installed. Instead: what differs from the copy
# the installed package brought is put aside here, and back in place by the postinst.
if [ "$1" = upgrade ] && [ -r /var/lib/dpkg/info/@PKG@.md5sums ]; then
  sf_k=/var/lib/skillfish/etc-keep/@PKG@
  for sf_f in @FILES@; do
    sf_old=$(sed -n "s|^\([0-9a-f]\{32\}\)  $sf_f\$|\1|p" /var/lib/dpkg/info/@PKG@.md5sums)
    # not in the installed version, or put aside by an attempt that did not finish
    [ -n "$sf_old" ] && [ ! -e "$sf_k/$sf_f" ] && [ ! -e "$sf_k/$sf_f.removed" ] || continue
    if [ ! -e "/$sf_f" ]; then
      mkdir -p "$sf_k/$(dirname "$sf_f")" && : > "$sf_k/$sf_f.removed"
    elif [ "$(md5sum < "/$sf_f" | cut -c1-32)" != "$sf_old" ]; then
      mkdir -p "$sf_k/$(dirname "$sf_f")" && cp -aL "/$sf_f" "$sf_k/$sf_f"
    fi
  done
fi
