#!/bin/bash
# SkillFishOS - automatic reconnection of the "Battletron Nero" (Switch Pro
# Controller clone, hid_nintendo). The clone does not page the host again from idle
# and the hid_nintendo init is slow/unstable. PATIENT strategy (like reconnecting
# by hand): ONE connect at a time, then wait for the hid init to complete before
# retrying -> the handshake is not interrupted halfway.
# ⚠️ The MAC used to be written in here, so the script served a single desk. Now
# it goes in /etc/skillfish/battletron.conf:
#
#     MAC=AA:BB:CC:DD:EE:FF
#
# or it is passed from outside:  MAC=AA:BB:... skillfish-battletron-reconnect.sh
[ -r /etc/skillfish/battletron.conf ] && . /etc/skillfish/battletron.conf
MAC="${MAC:-}"
if [ -z "$MAC" ]; then
    echo "skillfish-battletron-reconnect: no controller address configured." >&2
    echo "Put  MAC=AA:BB:CC:DD:EE:FF  in /etc/skillfish/battletron.conf" >&2
    echo "(find it with: bluetoothctl devices)" >&2
    exit 0
fi

have_input() {  # is there a "Pro Controller" joystick that works?
  awk 'BEGIN{RS="";IGNORECASE=1} /Name=.*Pro Controller/ && /Handlers=.*js/ {f=1} END{exit !f}' /proc/bus/input/devices
}
is_connected() {
  bluetoothctl info "$MAC" 2>/dev/null | grep -q 'Connected: yes'
}

while true; do
  if have_input; then
    sleep 6; continue                              # it works already: look again now and then
  fi
  # ONE connection attempt, and WAIT for the result (bluetoothctl connect blocks)
  timeout 20 bluetoothctl connect "$MAC" >/dev/null 2>&1
  # let hid_nintendo finish the handshake (slow clone)
  for _ in 1 2 3 4 5 6; do have_input && break; sleep 2; done   # up to ~12s
  if have_input; then
    continue                                       # done
  fi
  # connected but init failed -> clean up for the next round
  if is_connected; then
    bluetoothctl disconnect "$MAC" >/dev/null 2>&1
    sleep 3
  fi
  sleep 8                                           # gentle pause before retrying
done
