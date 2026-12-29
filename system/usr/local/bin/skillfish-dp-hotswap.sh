#!/bin/bash
# SkillFishOS - monitor hot-swap on the BC-250 (broken hardware HPD).
# The kernel PASSIVELY updates /sys/.../edid on unplug(->0)/replug(->new).
# The daemon reads the EDID SILENTLY (no blink) and forces the compositor to
# re-read (trigger_hotplug = disconnect->connect = 1 blink + resolution change)
# ONLY when the EDID changes towards a monitor that is present. Result: zero blinks
# at rest, one blink only during a real swap. After the swap it REOPENS the eww HUD
# (the layer-shell window is destroyed when the DRM output is re-created).
# (Needs a cmdline WITHOUT the `:e` force, so the trigger makes a real transition.)
edid_size() { wc -c < /sys/class/drm/card0-DP-1/edid 2>/dev/null; }
edid_hash() { md5sum /sys/class/drm/card0-DP-1/edid 2>/dev/null | cut -d' ' -f1; }
TRIG=/sys/kernel/debug/dri/0/DP-1/trigger_hotplug
do_trig() { [ -e "$TRIG" ] && echo 1 > "$TRIG" 2>/dev/null; }

# reopens the eww HUD in the skillfish session (the daemon runs as root)
reopen_hud() {
  # Wayfire: re-creates the HUD layer-shell window (close+open forces it)
  runuser -u skillfish -- env HOME=/home/skillfish XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus sh -c 'eww daemon >/dev/null 2>&1 & sleep 1; eww close hud >/dev/null 2>&1; eww open hud >/dev/null 2>&1' >/dev/null 2>&1
}

# BOOT: trigger until the monitor is detected (then stop) -> display ready quickly
for i in $(seq 1 12); do
  s=$(edid_size); [ "${s:-0}" -gt 0 ] && break
  do_trig; sleep 1
done
# a last trigger to make the compositor pick up the right resolution at boot
do_trig
sleep 2
last=$(edid_hash)

# RUNTIME: SILENT EDID poll; trigger + reopen HUD only on a change to a present monitor
while true; do
  # Screen switched on AFTER the board (TV off at boot): without the HPD interrupt
  # the kernel no longer looks and the EDID stays empty, so we ask for it as long
  # as nothing is connected. With the screen really off the driver reads the HPD
  # pin, finds nothing and stops there: no blink, no event.
  [ "$(cat /sys/class/drm/card0-DP-1/status 2>/dev/null)" = connected ] || do_trig
  cur=$(edid_hash)
  if [ "$cur" != "$last" ]; then
    if [ "$(edid_size)" -gt 0 ]; then
      do_trig            # monitor present and different -> 1 blink, the compositor changes resolution
      sleep 1; do_trig   # second trigger: ensures a re-read once the EDID has settled
      sleep 3            # let the compositor re-create the output and close the HUD
      reopen_hud         # then reopen the HUD (the swap destroyed the layer-shell window)
    fi
    last="$cur"
  fi
  sleep 2
done
