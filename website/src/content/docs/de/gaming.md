---
title: Spiele und Emulation
description: Steam, gamescope, EmuDeck, ES-DE, Heroic, Android und Controller.
group: Benutzung
order: 1
---

SkillFishOS ist zum Spielen entstanden. Die Spiele-Ausstattung ist eingerichtet; beim ersten Start fragt ein Fenster, welche Programme du willst (Steam und Heroic sind schon angehakt), und du bringst **deine** Spiele und **deine** ROMs mit.

## Unsere Mesa (Vulkan-Treiber)

Auf einer BC-250 mit dem SkillFishOS-Kernel ist unser **Mesa/RADV**-Build bereits der Treiber der ganzen Maschine, Launcher eingeschlossen. Er öffnet die Compute-Warteschlangen, die der Werkstreiber auf dieser GPU geschlossen hält: gemessen **+4 % in Cyberpunk 2077**, **+12 % mit eingeschaltetem FSR 4**. Der Bereich **Spiele** im [Control Center](/de/docs/control-center) schaltet ihn aus und wieder ein. Auf einem anderen Kernel hängen sich diese Compute-Warteschlangen an der GPU auf, und dort verweigert der Schalter den Start. 32-Bit-Programme bleiben beim Debian-Treiber.

## Steam und Proton

**Steam** (über [Flatpak](https://flatpak.org/)) ist mit **[gamescope](https://github.com/ValveSoftware/gamescope)** (dem Mikro-Compositor von Valve), **[gamemode](https://github.com/FeralInteractive/gamemode)** und **[MangoHud](https://github.com/flightlessmango/MangoHud)** verbunden. Eine eigene **Konsolensitzung** (gamescope, im Stil von Big Picture) lässt sich auf dem Anmeldebildschirm wählen. Windows-Spiele laufen über **Proton**: der Bereich Spiele im Control Center listet die aktuellen **GE-Proton**-Versionen auf, installiert sie für Steam und Heroic und setzt die Vorgabe. In manchen Direct3D-12-Spielen zeigen 11-13 bis 11-20 auf dieser Platine Bildfehler: für 11-19 und 11-20 drücke **Direct3D 12 korrigieren** und wähle die Kopie, die auf `-SkillFish` endet.

## Spiele außerhalb von Steam: Heroic

Der **[Heroic Games Launcher](https://heroicgameslauncher.com/)** verwaltet Titel von **Epic Games** und **GOG** und Windows-Spiele über **GE-Proton**. Mit **[ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt)** installierst du von Hand weitere Proton- und Wine-Fassungen, zusätzlich zu denen, die das Control Center schon installiert. Spiele aus Heroic lassen sich zu Steam hinzufügen (samt Titelbildern).

## Emulation: EmuDeck + ES-DE

**[EmuDeck](https://www.emudeck.com/)** installiert und richtet mit wenigen Klicks eine vollständige Sammlung von Emulatoren (Flatpak) ein: **RetroArch, Dolphin, PCSX2, PPSSPP, melonDS, PrimeHack, Ryujinx, ScummVM** und weitere. Du startest es über Control Center → **Emulatoren**, wo sich auch einzelne Emulatoren installieren lassen. Die Oberfläche ist **[ES-DE](https://es-de.org/)** (EmulationStation Desktop Edition).

Unter SkillFishOS kann der Ordner `~/Emulation` auf einen **NAS** im Netz zeigen (BIOS-Dateien, ROMs und Spielstände über mehrere Rechner hinweg geteilt).

> **Achtung:** ES-DE schreibt seine Einstellungsdatei beim Beenden neu: ändere sie, während das Programm **geschlossen** ist.
>
> **Achtung:** Bei **Ryujinx** bringt der Benutzer Firmware und Schlüssel selbst ein: die Firmware erwartet jedes NCA als Verzeichnis. **Spiele, ROMs, BIOS-Dateien und Schlüssel sind nicht enthalten** — eine bewusste rechtliche Entscheidung: SkillFishOS liefert die Werkzeuge, die Inhalte bringst du mit.

## Android und mehr

- **[Waydroid](https://waydro.id/)** für Android-Anwendungen und -Spiele: nicht vorinstalliert, aber unser Kernel hat den binder-Treiber, den es braucht;
- **[Sober](https://sober.vinegarhq.org/)** als Roblox-Abspieler — nicht vorinstalliert, hol ihn aus der Anwendungsverwaltung mit `flatpak install flathub org.vinegarhq.Sober`. Es ist eine Anwendung von 18 MB, die 1,1 GB GNOME-Bibliotheken nach sich zieht: gerade weil sie draußen bleibt, bleibt die ISO klein.

> Hinweis: Lokale KI und Android sollten nicht zusammen mit anspruchsvollen Spielen laufen, weil sie sich dieselbe GPU und denselben Speicher teilen.

## Controller

Die empfohlene, erprobte Zusammenstellung:

- **2× DualShock 4 über Bluetooth** — mit Lagesensor (nützlich für Bewegungssteuerung, etwa bei Mario Kart), verbunden mit dem eingebauten Realtek-Adapter;
- **Controller über USB** — mit einem **Datenkabel** erscheint er als Xbox 360 (Treiber `xpad`, XInput), ohne Lagesensor.

Die Treiber `xpad`, `hid_playstation` und `hid_nintendo` stecken im Kernel. Um einen DS4 neu zu koppeln: *Share + PS* gedrückt halten, bis er blinkt, dann im Bluetooth-Fenster koppeln.

## Frame Generation

**FreeFG** fügt Bilder zwischen die ein, die das Spiel zeichnet. Über Control Center → **Spiele** → **Frame Generation**: *FreeFG herunterladen*, das Spiel wählen, *Im Spiel installieren*. Es macht das Bild flüssiger, nicht das Spiel reaktionsschneller: benutze es, wenn das Spiel schon mit 40 Bildern oder mehr läuft.

## Hochskalieren

Unsere Mesa bringt **FSR 4** über **[OptiScaler](https://github.com/optiscaler/OptiScaler)** auf dem DLSS-Pfad des Spiels: GE-Proton 11 lädt OptiScaler von selbst herunter, sobald es `PROTON_USE_OPTISCALER=1` findet, das Spiel muss auf DLSS gestellt sein, und AMDs FSR-4-Bibliothek (`amdxcffx64.dll`, aus AMDs Windows-Treiber) muss neben das Spiel gelegt werden. Als Alternativen bleiben das Hochskalieren in **gamescope** (FSR1/NIS) und XeSS, wo ein Spiel es eingebaut hat. Bei Titeln, die an der *CPU* hängen (etwa *Black Myth: Wukong*), hilft weder eine niedrigere Auflösung noch ein niedrigerer GPU-Takt — siehe [GPU und Übertaktung](/de/docs/gpu-overclock).

## Quellen

- [Steam](https://store.steampowered.com/) · [gamescope](https://github.com/ValveSoftware/gamescope) · [gamemode](https://github.com/FeralInteractive/gamemode) · [MangoHud](https://github.com/flightlessmango/MangoHud)
- [Heroic](https://heroicgameslauncher.com/) · [ProtonUp-Qt](https://github.com/DavidoTek/ProtonUp-Qt) · [Proton GE](https://github.com/GloriousEggroll/proton-ge-custom)
- [EmuDeck](https://www.emudeck.com/) · [ES-DE](https://es-de.org/) · [RetroArch](https://www.retroarch.com/)
- [Waydroid](https://waydro.id/) · [Sober](https://sober.vinegarhq.org/)
