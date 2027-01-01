# --- what a person turned off stays off (scripts/deb-snippets/enable-units.sh)
# Up to 26.12.7 every update enabled our units again. This is what debhelper does:
# enabled at the first installation, afterwards only what was still enabled. The
# state is kept by deb-systemd-helper, and works in the ISO chroot too (#98).
# 26.12.7 recorded nothing, so coming from it a unit found disabled was turned off
# by hand. From older versions it may simply not have existed yet: it is enabled.
# From 26.12.8 on everything is recorded, and one with no record is a new one.
sf_enable() {
  sf_u=""; [ "$1" != --user ] || { sf_u=--user; shift; }
  for sf_n in "$@"; do
    if [ -n "$SF_OLD" ] && dpkg --compare-versions "$SF_OLD" ge 26.12.7 \
       && dpkg --compare-versions "$SF_OLD" lt 26.12.8~ \
       && ! deb-systemd-helper $sf_u --quiet debian-installed "$sf_n" 2>/dev/null \
       && [ "$(systemctl ${sf_u:+--global} is-enabled "$sf_n" 2>/dev/null)" = disabled ]; then
      deb-systemd-helper $sf_u update-state "$sf_n" >/dev/null 2>&1 || true
    elif deb-systemd-helper $sf_u --quiet was-enabled "$sf_n"; then
      deb-systemd-helper $sf_u enable "$sf_n" >/dev/null 2>&1 || true
    else
      deb-systemd-helper $sf_u update-state "$sf_n" >/dev/null 2>&1 || true
    fi
  done
}
# Start only what is enabled: starting the rest would turn it on until a reboot.
sf_start() {
  for sf_n in "$@"; do
    case "$(systemctl is-enabled "$sf_n" 2>/dev/null)" in
      disabled|masked*) ;;
      *) systemctl start "$sf_n" 2>/dev/null || true ;;
    esac
  done
}
SF_OLD="${2:-}"
