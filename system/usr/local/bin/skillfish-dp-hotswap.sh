#!/bin/bash
# SkillFishOS - monitor hot-swap on the BC-250 (broken hardware HPD).
# The kernel PASSIVELY updates /sys/.../edid on unplug(->0)/replug(->new).
# The daemon reads the EDID SILENTLY (no blink) and forces the compositor to
# re-read (trigger_hotplug = disconnect->connect = 1 blink + resolution change)
# ONLY when the EDID changes towards a monitor that is present. Result: zero blinks
# at rest, one blink only during a real swap.
# (Needs a cmdline WITHOUT the `:e` force, so the trigger makes a real transition.)
# The number of the card: 0 with our kernel, 1 with the one of Debian.
DP=/sys/class/drm/card0-DP-1
for d in /sys/class/drm/card[0-9]-DP-1; do [ -e "$d/edid" ] && { DP=$d; break; }; done
N=${DP##*/card}; N=${N%%-*}
edid_size() { wc -c < "$DP/edid" 2>/dev/null; }
edid_hash() { md5sum "$DP/edid" 2>/dev/null | cut -d' ' -f1; }
TRIG=/sys/kernel/debug/dri/$N/DP-1/trigger_hotplug
do_trig() { [ -e "$TRIG" ] && echo 1 > "$TRIG" 2>/dev/null; }

# BOOT: trigger until the monitor is detected (then stop) -> display ready quickly
for i in $(seq 1 12); do
  s=$(edid_size); [ "${s:-0}" -gt 0 ] && break
  do_trig; sleep 1
done
# a last trigger to make the compositor pick up the right resolution at boot
do_trig
sleep 2
last=$(edid_hash)

# RUNTIME: SILENT EDID poll; trigger only on a change to a present monitor
while true; do
  # Screen switched on AFTER the board (TV off at boot): without the HPD interrupt
  # the kernel no longer looks and the EDID stays empty, so we ask for it as long
  # as nothing is connected. With the screen really off the driver reads the HPD
  # pin, finds nothing and stops there: no blink, no event.
  [ "$(cat "$DP/status" 2>/dev/null)" = connected ] || do_trig
  cur=$(edid_hash)
  if [ "$cur" != "$last" ]; then
    if [ "$(edid_size)" -gt 0 ]; then
      do_trig            # monitor present and different -> 1 blink, the compositor changes resolution
      sleep 1; do_trig   # second trigger: ensures a re-read once the EDID has settled
    fi
    last="$cur"
  fi
  sleep 2
done
