SkillFish Steampunk - Kvantum theme (Qt/KDE apps)
=================================================
Base: KvDarkRed by Tsu Jan (Kvantum), recoloured in brass and copper.

INSTALL:
  mkdir -p ~/.config/Kvantum
  cp -r SkillFishSteampunk ~/.config/Kvantum/
  kvantummanager --set SkillFishSteampunk      # or pick the theme in Kvantum Manager

MAKE QT APPS USE KVANTUM (it matters on Wayland/Wayfire):
  - install the engine: package "kvantum" (e.g. kvantum-qt5 / kvantum-qt6)
  - set the variable (in ~/.config/wayfire.ini [env] or in the session profile):
        QT_QPA_PLATFORMTHEME=kvantum
    or use qt5ct/qt6ct and pick the "kvantum" style there.

Kvantum must be installed. All the widget ids are the original ones: only the
colours were changed, so the theme stays fully compatible.
