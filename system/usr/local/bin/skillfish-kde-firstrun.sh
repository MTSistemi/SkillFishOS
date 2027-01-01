#!/bin/bash
sleep 5
plasma-apply-wallpaperimage /usr/share/skillfish/wallpaper_brass.png
plasma-apply-cursortheme SkillFish-Steampunk-Cursors 2>/dev/null

# ⚠️ TWO BLUETOOTH INDICATORS IN THE TRAY.
# Blueman is GTK's Bluetooth applet; Plasma already has its own, which uses the
# icons of our theme. With both on, two show up, and Blueman's goes through
# xembedsniproxy: it comes out with its own dark square background and its own
# icon, which clashes next to ours.
# Found by comparing the two development machines: the theme's bluetooth icons
# were identical byte for byte, yet the trays differed — the difference was not
# the icon, it was that one of them also ran Blueman.
#
# /etc/skel covers NEW users; this line covers those who already have a profile,
# that is, those upgrading from an ISO that included Blueman.
# ⚠️ Nothing is uninstalled and no other package's file is touched: the disabling
# is written in the user's folder, which takes precedence. Whoever wants Blueman
# removes that file and gets things back as before.
if [ -f /etc/xdg/autostart/blueman.desktop ] \
   && [ ! -e "$HOME/.config/autostart/blueman.desktop" ]; then
  mkdir -p "$HOME/.config/autostart"
  if [ -f /etc/skel/.config/autostart/blueman.desktop ]; then
    cp /etc/skel/.config/autostart/blueman.desktop "$HOME/.config/autostart/"
  else
    printf '[Desktop Entry]\nType=Application\nName=Blueman Applet\nHidden=true\n' \
      > "$HOME/.config/autostart/blueman.desktop"
  fi
  pkill -f blueman-applet 2>/dev/null
  pkill -f blueman-tray 2>/dev/null
fi

rm -f "$HOME/.config/autostart/skillfish-kde-firstrun.desktop"
