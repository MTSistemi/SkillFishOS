---
title: Schreibtisch, Gestaltung und Fernzugriff
description: KDE Plasma 6, die Steampunk-Gestaltung, das System-HUD, die Sperre des Ruhezustands und der Zugriff aus der Ferne.
group: System
order: 4
---

SkillFishOS benutzt **[KDE Plasma 6](https://kde.org/plasma-desktop/)** als Arbeitsumgebung, eingekleidet in eine durchgehende Steampunk-Gestaltung und eine Reihe von Anpassungen speziell für die BC-250.

## Sitzungen

Der Anmeldebildschirm (**SDDM**) fragt nach deinem Passwort, außer du hast bei der Installation die automatische Anmeldung gewählt. Mehrere Sitzungen stehen bereit:

- **KDE Plasma X11** — *Vorgabe*;
- **KDE Plasma Wayland** — wählbar;
- **SkillFishOS Console (Big Picture)** — eine [gamescope](https://github.com/ValveSoftware/gamescope)-Sitzung, gemacht für das Sofa (siehe [Spiele](/de/docs/gaming)).

## **Achtung:** Sperre des Ruhezustands (entscheidend)

Bei der BC-250 ist der **ACPI-Ruhezustand kaputt**: schläft sie ein, **wacht sie nicht wieder auf** und braucht einen Reset (siehe [Hardware](/de/docs/hardware-bc250)). Deshalb schaltet SkillFishOS den Ruhezustand des Systems bei jedem Start ab, nur auf der BC-250:

```bash
systemctl status skillfish-no-sleep.service
```

Plasma bietet dann *Standby* nicht mehr an und versetzt einen unbenutzten Schreibtisch nicht in den Ruhezustand. Das ist eine **zwingende** Maßnahme: eine schlafende Maschine ist obendrein aus der Ferne nicht erreichbar. Auf einem gewöhnlichen PC funktioniert der Ruhezustand wie üblich.

## Gestaltung „SkillFish Steampunk“

Das Erscheinungsbild ist eine abgestimmte Messing- und Kupferpalette (Akzent **`#d8a849`**, dunkle Flächen) und bleibt **vom Start bis zum Schreibtisch** gleich: GRUB-Gestaltung, Plymouth-Startbild, SDDM-Begrüßung, Hintergrundbild mit dem Fisch. Das Gestaltungspaket enthält:

- **Symbole** (`SkillFishSteampunk`, mit `breeze-dark` als Rückfall) und eigene **Mauszeiger**;
- einen **Kvantum**-Stil für Qt-Anwendungen und ein **Farbschema** für KDE;
- ein **Plasma-Design**, ein **Konsole**-Design, Fensterknöpfe und ein gesamtes **Erscheinungsbild** (`org.skillfish.steampunk`);
- passend gestaltete Benutzerbilder und eine Auswahl zum Wechseln.

> Die mitgelieferten **Breeze**-Designs bleiben als tragender Rückfall installiert (sie liefern insbesondere den Dialog zum Abmelden und Ausschalten). Sie dürfen nicht entfernt werden.

## Das Design SkillFish Abyss

Seit 26.12.7 gibt es ein zweites Design: **SkillFish Abyss**, dunkel, mit dem Licht der Tiefsee und schlichten Symbolen für das System und unsere eigenen Programme. Andere Programme behalten ihre Symbole.

So wird es eingeschaltet: das Control Center öffnen, Seite **Status**, und unter *Aktionen* das **Design** wählen. Oder **Systemeinstellungen** öffnen, dann **Globales Design**, **SkillFish Abyss** auswählen und **Anwenden** drücken. **SkillFish Steampunk** bleibt der Standard. Hintergrundbild, Sperrbildschirm, HUD, unsere Programme und die Seiten des Remote Manager folgen dem gewählten Design. Im Terminal:

```bash
skillfish-theme abyss        # steampunk | abyss | coral | medusa | pearl
```

Mit 26.12.8 kommen drei weitere dazu, die genauso gewählt werden:

- **SkillFish Coral**: Kohleschwarz und Rot, mit dem Licht der Glut;
- **SkillFish Medusa**: Indigo und Violett, wie eine Qualle bei Nacht;
- **SkillFish Pearl**: hell, Weiß und Ozeanblau.

## System-HUD (Conky)

Oben rechts sitzt ein messingfarbenes **HUD**, gebaut mit **[Conky](https://github.com/brndnmtthws/conky)**, das in Echtzeit zeigt: CPU-Balken je Kern mit MHz, °C und Watt, Takt, Temperatur und Grafikspeicher der GPU, Arbeitsspeicher, Platte, Lüfter und die **verbundenen Bluetooth-Geräte** mit ihrem Ladestand (Controller, Kopfhörer …). Die Werte kommen von eigenen Helfern, die die Sensoren der Hardware direkt auslesen.

## Zugriff aus der Ferne

Den Schreibtisch erreicht man vom Browser eines anderen Rechners aus, über den [Remote Manager](/de/docs/controllo-remoto): schalte ihn ein, aktiviere den Baustein **Arbeitsfläche (KVM)** und öffne `https://<IP-der-Platine>:8443`. Er zeigt den echten Bildschirm, auf der anderen Seite muss nichts installiert werden. Sonst lauscht nichts im Netz: der VNC-Server dahinter (**[x11vnc](https://github.com/LibVNC/x11vnc)**) antwortet nur der Maschine selbst, mit einem Passwort.

## Netzwerk, Ton und Anwendungen

- **Netzwerk**: um die Kabelverbindung kümmert sich der **NetworkManager**, sie ist also aus den Plasma-Fenstern heraus sichtbar und einstellbar.
- **Ton**: ein vollständiger **[PipeWire](https://pipewire.org/)**-Aufbau (mit Bluetooth-Unterstützung). Achtung: *aktive* DP→HDMI-Adapter können den Ton zerstören — siehe [Fehlersuche](/de/docs/risoluzione-problemi).
- **Grundanwendungen**: Dateiverwaltung Dolphin, Terminal Konsole, PDF-Betrachter Okular, Bildbetrachter Gwenview, Archivprogramm Ark, Bildschirmfotos mit Spectacle. Browser, Büropaket und Launcher wählst du in dem Fenster, das sich beim ersten Start öffnet; alles andere kommt aus dem **SkillFishOS Hub**.
- **Eigene SkillFishOS-Anwendungen** (im Menü **„SkillFishOS“** zusammengefasst, als `.deb` aus der signierten Paketquelle installierbar und aktualisierbar): das **[Control Center](/de/docs/control-center)** bündelt in einem Fenster Tuner (Steuerung von Übertaktung, Undervolting, Lüfter und CU der BC-250), Lüfter, Monitor (Kurven in Echtzeit für Temperatur, Takt, Spannung und Lüfter), Spiele, Profile, Kernel (Startkernel wählen und alte entfernen), Schnappschüsse, KI (lokales Sprachmodell auf der eingebauten GPU, bei Bedarf), Emulatoren, Console (die „Big Picture“-Sitzung im Stil von SteamOS, auch vom Anmeldebildschirm aus) und ISO; der **Hub** bleibt als eigene Anwendungsverwaltung im Stil von Discover (APT + Flatpak + Snap) mit Anwendungsseiten, Bilderkarussell und Verwaltung der Quellen; **Base** ist der Hardware-Wachhund und Einfrier-Melder mit Meldung auf dem Schreibtisch, ständig im Hintergrund aktiv.
- **Bildschirm**: ein Dienst (`skillfish-dp-hotswap`) übernimmt die Erkennung des Bildschirms — nötig, weil das HPD des DisplayPort defekt ist.

## Quellen

- [KDE Plasma](https://kde.org/plasma-desktop/) · [Kvantum](https://github.com/tsujan/Kvantum)
- [Conky](https://github.com/brndnmtthws/conky) · [x11vnc](https://github.com/LibVNC/x11vnc)
- [PipeWire](https://pipewire.org/) · [SDDM](https://github.com/sddm/sddm)
- [Plymouth](https://www.freedesktop.org/wiki/Software/Plymouth/) · [NetworkManager](https://networkmanager.dev/)
